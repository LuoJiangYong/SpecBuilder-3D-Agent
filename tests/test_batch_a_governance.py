"""Unit & headless Blender integration tests for Batch A governance, drawing audit & L2/L2.5 QA."""

from __future__ import annotations

import importlib.util
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
JET_ENGINE_DIR = REPO_ROOT / "examples" / "jet-engine"
S1_SCRIPTS = REPO_ROOT / "skills" / "procedural-3d-build" / "scripts"


def _load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, str(path))
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


orch_mod = _load("ba_orchestrator", S1_SCRIPTS / "orchestrator_state.py")
overlay_mod = _load("ba_overlay", S1_SCRIPTS / "audit_blueprint_overlay.py")
qa_mod = _load("ba_render_qa", S1_SCRIPTS / "l2_5_render_qa.py")
blind_mod = _load("ba_blind", S1_SCRIPTS / "make_blind_sheet.py")
l2_mod = _load("ba_l2", S1_SCRIPTS / "l2_geometry_check.py")
preview_mod = _load("ba_preview", S1_SCRIPTS / "render_preview.py")

BLENDER_BIN = l2_mod.find_blender_binary()


def _make_rect_png(path: Path, w: int, h: int, bg: tuple[int, int, int], fg: tuple[int, int, int], rect: tuple[int, int, int, int]) -> None:
    rgb = bytearray(bg * (w * h))
    x0, y0, x1, y1 = rect
    for y in range(max(0, y0), min(h, y1)):
        for x in range(max(0, x0), min(w, x1)):
            i = (y * w + x) * 3
            rgb[i : i + 3] = bytes(fg)
    blind_mod.write_png_rgb(path, w, h, rgb)


class TestOrchestratorStateMachine(unittest.TestCase):
    def test_init_build_waves_and_hard_circuit_breaker(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            parts_copy = root / "parts.json"
            data = json.loads((JET_ENGINE_DIR / "parts.json").read_text(encoding="utf-8"))
            data["quality_gates"]["max_subagent_calls"] = 3
            data["quality_gates"]["max_blind_rounds"] = 2
            parts_copy.write_text(json.dumps(data), encoding="utf-8")

            ledger_path = root / ".run_state" / "ledger.json"
            init_rep = orch_mod.init_ledger(parts_copy, ledger_path)
            self.assertTrue(init_rep["ok"])
            waves = init_rep["ledger"]["build_waves"]
            # Wave 0 starts with 10_core; 20_frame & 40_nozzle depend on 10_core; 30_tubes depends on 20_frame
            self.assertEqual([s["section_id"] for s in waves[0]], ["10_core"])
            self.assertEqual(set(s["section_id"] for s in waves[1]), {"20_frame", "40_nozzle"})
            self.assertEqual([s["section_id"] for s in waves[2]], ["30_tubes"])

            # 3 calls succeed, 4th trips hard circuit breaker
            for idx in range(3):
                r = orch_mod.record_subagent_call(ledger_path, role="builder", target=f"sec_{idx}")
                self.assertTrue(r["ok"], msg=r)
            r_trip = orch_mod.record_subagent_call(ledger_path, role="builder", target="overflow")
            self.assertFalse(r_trip["ok"])
            self.assertTrue(r_trip.get("circuit_breaker_tripped"))
            self.assertEqual(r_trip["errors"][0]["code"], "CIRCUIT_BREAKER_TRIPPED")

    def test_blind_round_limit_and_oscillation_detection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ledger_path = root / "ledger.json"
            orch_mod.init_ledger(JET_ENGINE_DIR / "parts.json", ledger_path)

            # Blind round exceeding max_blind_rounds (3) trips breaker
            r_over = orch_mod.record_subagent_call(ledger_path, role="blind_judge", blind_round=4)
            self.assertFalse(r_over["ok"])
            self.assertEqual(r_over["errors"][0]["code"], "CIRCUIT_BREAKER_TRIPPED")

            # Fresh ledger to test stagnation & oscillation detection
            ledger2 = root / "ledger2.json"
            orch_mod.init_ledger(JET_ENGINE_DIR / "parts.json", ledger2)
            r1 = orch_mod.record_blind_review(
                ledger2,
                round_num=1,
                overall_score=7.5,
                verdict="REVISE",
                defects=[{"part_id": "bypass_shroud", "direction": "thicken", "observation": "lip too thin"}],
            )
            self.assertEqual(r1["warnings"], [])
            r2 = orch_mod.record_blind_review(
                ledger2,
                round_num=2,
                overall_score=7.4,
                verdict="REVISE",
                defects=[{"part_id": "bypass_shroud", "direction": "thin", "observation": "lip too thick"}],
            )
            codes = {w["code"] for w in r2["warnings"]}
            self.assertIn("SCORE_STAGNATION", codes)
            self.assertIn("OSCILLATION_DETECTED", codes)

    def test_builder_write_fence_allows_owned_and_blocks_violation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            proj = root / "proj"
            shutil.copytree(JET_ENGINE_DIR, proj)
            ledger_path = root / "ledger.json"
            orch_mod.init_ledger(proj / "parts.json", ledger_path)

            orch_mod.open_builder_fence(
                ledger_path,
                project_dir=proj,
                section_id="10_core",
                allowed_script_file="sections/s10_core.py",
            )
            # Legal edit to own section script passes
            with (proj / "sections" / "s10_core.py").open("a", encoding="utf-8") as f:
                f.write("\n# authorized builder edit\n")
            v_ok = orch_mod.verify_builder_fence(ledger_path, project_dir=proj, section_id="10_core")
            self.assertTrue(v_ok["ok"], msg=v_ok)

            # Illegal edit to parts.json or sibling section is caught
            with (proj / "sections" / "s20_frame.py").open("a", encoding="utf-8") as f:
                f.write("\n# illegal cross-section edit\n")
            v_bad = orch_mod.verify_builder_fence(ledger_path, project_dir=proj, section_id="10_core")
            self.assertFalse(v_bad["ok"])
            self.assertEqual(v_bad["errors"][0]["code"], "BUILDER_SCOPE_VIOLATION")
            self.assertIn("sections/s20_frame.py", v_bad["violations"])

    def test_context_envelope_isolates_builder_and_blind_judge(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Builder envelope gets only its own section contract
            b_dir = root / "env_builder"
            b_rep = orch_mod.build_context_envelope(
                role="builder",
                parts_file=JET_ENGINE_DIR / "parts.json",
                out_dir=b_dir,
                section_id="40_nozzle",
            )
            self.assertTrue(b_rep["ok"])
            scoped = json.loads((b_dir / "section_contract.json").read_text(encoding="utf-8"))
            self.assertEqual(scoped["section"]["id"], "40_nozzle")
            self.assertEqual([i["id"] for i in scoped["interfaces"]], ["iface_core_to_nozzle"])

            # Blind judge envelope gets zero .py scripts and only catalog + sheets
            sheets_dir = root / "sheets"
            sheets_dir.mkdir()
            _make_rect_png(sheets_dir / "r1_sheet_01.png", 40, 40, (20, 20, 20), (180, 180, 180), (10, 10, 30, 30))
            j_dir = root / "env_judge"
            j_rep = orch_mod.build_context_envelope(
                role="blind_judge",
                parts_file=JET_ENGINE_DIR / "parts.json",
                out_dir=j_dir,
                blind_sheets_dir=sheets_dir,
            )
            self.assertTrue(j_rep["ok"])
            self.assertFalse(any(p.suffix == ".py" for p in j_dir.rglob("*")))
            self.assertTrue((j_dir / "part_catalog.json").is_file())
            self.assertTrue((j_dir / "r1_sheet_01.png").is_file())


class TestDrawingOverlayAndL25RenderQA(unittest.TestCase):
    def test_blueprint_overlay_matches_identical_and_flags_mismatched_silhouette(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ref_png = root / "ref.png"
            good_png = root / "good.png"
            bad_png = root / "bad.png"
            diff_png = root / "diff.png"

            _make_rect_png(ref_png, 100, 100, (10, 10, 10), (200, 200, 200), (20, 30, 80, 70))
            _make_rect_png(good_png, 100, 100, (12, 12, 12), (190, 190, 190), (20, 30, 80, 70))
            # Completely wrong aspect ratio (tall thin bar vs wide box)
            _make_rect_png(bad_png, 100, 100, (10, 10, 10), (200, 200, 200), (45, 5, 55, 95))

            r_ok = overlay_mod.audit_overlay(ref_png, good_png, output_diff_png=diff_png)
            self.assertTrue(r_ok["ok"], msg=r_ok)
            self.assertGreaterEqual(r_ok["metrics"]["silhouette_iou"], 0.99)
            self.assertTrue(diff_png.is_file())

            r_bad = overlay_mod.audit_overlay(ref_png, bad_png)
            self.assertFalse(r_bad["ok"])
            self.assertIn("ASPECT_RATIO_MISMATCH", {i["code"] for i in r_bad["issues"]})

    def test_l2_5_render_qa_detects_dark_clipped_and_generates_callout(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            good_png = root / "good.png"
            dark_png = root / "dark.png"
            clipped_png = root / "clipped.png"

            _make_rect_png(good_png, 128, 128, (60, 65, 70), (185, 190, 195), (24, 24, 104, 104))
            _make_rect_png(dark_png, 64, 64, (2, 2, 2), (4, 4, 4), (10, 10, 50, 50))
            _make_rect_png(clipped_png, 64, 64, (60, 60, 60), (200, 200, 200), (0, 16, 64, 48))

            rep_good = qa_mod.inspect_render_png(good_png)
            self.assertTrue(rep_good["ok"], msg=rep_good)

            rep_dark = qa_mod.inspect_render_png(dark_png)
            self.assertFalse(rep_dark["ok"])
            self.assertIn("DARK_FRAME_EXCEEDED", {i["code"] for i in rep_dark["issues"]})

            rep_clip = qa_mod.inspect_render_png(clipped_png)
            self.assertFalse(rep_clip["ok"])
            self.assertIn("SUBJECT_CLIPPED_AT_BORDER", {i["code"] for i in rep_clip["issues"]})

            callout_png = root / "callout.png"
            legend_json = root / "legend.json"
            c_rep = qa_mod.generate_callout_sheet(
                good_png,
                parts_file=JET_ENGINE_DIR / "parts.json",
                output_png=callout_png,
                output_legend_json=legend_json,
            )
            self.assertTrue(c_rep["ok"])
            self.assertEqual(c_rep["badge_count"], 10)
            self.assertTrue(callout_png.is_file())
            legend = json.loads(legend_json.read_text(encoding="utf-8"))
            self.assertEqual(len(legend["legend"]), 10)


@unittest.skipUnless(BLENDER_BIN is not None, "Headless Blender binary not available")
class TestBatchAHeadlessBlender(unittest.TestCase):
    def test_l2_broad_phase_interfaces_only_section_and_topology_metrics(self) -> None:
        # 1. Full check with interface mating verification + broad-phase stats
        rep = l2_mod.run_l2_check(
            JET_ENGINE_DIR,
            check_floating=True,
            floating_tolerance=0.004,
            check_interfaces=True,
            blender_bin=BLENDER_BIN,
        )
        self.assertTrue(rep["ok"], msg=json.dumps(rep, indent=2))
        self.assertEqual(rep["stats"]["bvh_pairs_checked"], 45)
        self.assertLess(rep["stats"]["bvh_narrow_phase_pairs"], 45)
        self.assertIn("iface_core_to_nozzle", rep["interfaces"])
        self.assertLessEqual(rep["interfaces"]["iface_core_to_nozzle"]["measured_min_gap"], 0.005)
        for pid, m in rep["parts"].items():
            self.assertGreaterEqual(m["connected_components"], 1, msg=pid)
            self.assertIn("sliver_triangles", m)

        # 2. Single-section sandboxed L2 check
        sec_rep = l2_mod.run_l2_check(
            JET_ENGINE_DIR,
            only_section="40_nozzle",
            blender_bin=BLENDER_BIN,
        )
        self.assertTrue(sec_rep["ok"], msg=sec_rep)
        self.assertEqual(sec_rep["stats"]["sections_expected"], 1)
        self.assertEqual(sec_rep["stats"]["parts_checked"], 2)

    def test_real_blender_preview_passes_l2_5_qa_and_self_overlay(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            prev = preview_mod.render_previews(
                JET_ENGINE_DIR,
                output_dir=root / "prev",
                views=["side"],
                res=192,
                samples=4,
                clay=True,
                blender_bin=BLENDER_BIN,
            )
            self.assertTrue(prev["ok"], msg=prev)
            side_png = root / "prev" / "side.png"
            qa_rep = qa_mod.inspect_render_png(side_png)
            self.assertTrue(qa_rep["ok"], msg=qa_rep)
            ov_rep = overlay_mod.audit_overlay(side_png, side_png, output_diff_png=root / "self_diff.png")
            self.assertTrue(ov_rep["ok"], msg=ov_rep)
            self.assertGreaterEqual(ov_rep["metrics"]["silhouette_iou"], 0.99)


if __name__ == "__main__":
    unittest.main()
