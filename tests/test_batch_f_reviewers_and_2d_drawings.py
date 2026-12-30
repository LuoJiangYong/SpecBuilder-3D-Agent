"""Unit & headless Blender 5.3 E2E tests for Batch F: reviewers, domain presets, multipage CAD blueprints & 3D->2D HLR drawings."""

from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
JET_ENGINE_DIR = REPO_ROOT / "examples" / "jet-engine"
S1_DIR = REPO_ROOT / "skills" / "procedural-3d-build"
S1_SCRIPTS = S1_DIR / "scripts"


def _load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, str(path))
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


orch_mod = _load("bf_orch", S1_SCRIPTS / "orchestrator_state.py")
bp_mod = _load("bf_bp", S1_SCRIPTS / "render_blueprint_svg.py")
draw_mod = _load("bf_draw", S1_SCRIPTS / "export_2d_drawing_blender.py")
l2_mod = _load("bf_l2", S1_SCRIPTS / "l2_geometry_check.py")

BLENDER_BIN = l2_mod.find_blender_binary()


class TestReviewerPluginsAndDomainPresets(unittest.TestCase):
    def test_reviewer_registry_completeness_and_prompts_exist(self) -> None:
        reg_path = S1_DIR / "reviewers" / "registry.json"
        self.assertTrue(reg_path.is_file())
        reg = json.loads(reg_path.read_text(encoding="utf-8"))
        reviewers = reg.get("reviewers", [])
        self.assertGreaterEqual(len(reviewers), 10)
        ids = {r["id"] for r in reviewers}
        for expected in ("concept_art", "cross_view", "blueprint_cad", "geometry", "contour", "physics", "material", "lighting", "stress_fea", "render_pipeline"):
            self.assertIn(expected, ids)
        for r in reviewers:
            pfile = S1_DIR / "reviewers" / r["prompt_file"]
            self.assertTrue(pfile.is_file(), msg=f"Missing reviewer prompt: {pfile}")
            self.assertGreater(len(r.get("hard_veto_codes", [])), 0)

    def test_domain_presets_json_covers_all_six_profiles(self) -> None:
        presets_path = S1_DIR / "references" / "profiles" / "presets.json"
        self.assertTrue(presets_path.is_file())
        data = json.loads(presets_path.read_text(encoding="utf-8"))
        profiles = data.get("profiles", {})
        for name in (
            "mechanical_assembly",
            "consumer_electronics",
            "computing_hardware",
            "heavy_machinery",
            "industrial_scene",
            "architectural_shell",
        ):
            self.assertIn(name, profiles)
            p = profiles[name]
            self.assertIn(p["units"], {"meters", "millimeters"})
            self.assertGreater(p["default_triangle_budget"], 0)
            self.assertGreater(p["min_fos_target"], 1.0)
            self.assertTrue((S1_DIR / p["profile_doc"]).is_file(), msg=p["profile_doc"])

    def test_pack_envelope_reviewer_isolation_blocks_py_and_keys(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Fake extra files including a forbidden .py build script and an answer key
            bad_py = root / "build.py"
            bad_py.write_text("# secret build script\n", encoding="utf-8")
            bad_key = root / "r1_key.json"
            bad_key.write_text('{"candidate_side": "A"}\n', encoding="utf-8")
            good_img = root / "clay_front.png"
            good_img.write_bytes(b"\x89PNG\r\n\x1a\n")

            out_geom = root / "env_geometry"
            rep_g = orch_mod.build_context_envelope(
                role="reviewer",
                reviewer_id="geometry",
                parts_file=JET_ENGINE_DIR / "parts.json",
                out_dir=out_geom,
                extra_input_files=[bad_py, bad_key, good_img],
            )
            self.assertTrue(rep_g["ok"], msg=rep_g)
            self.assertEqual(rep_g["domain"], "geometry")
            self.assertTrue((out_geom / "REVIEWER_PROMPT.md").is_file())
            self.assertTrue((out_geom / "part_catalog.json").is_file())
            self.assertTrue((out_geom / "inputs" / "clay_front.png").is_file())
            # Must NOT leak .py or answer key or full parts.json
            self.assertFalse(any(p.suffix == ".py" for p in out_geom.rglob("*")))
            self.assertFalse((out_geom / "inputs" / "r1_key.json").exists())
            self.assertFalse((out_geom / "parts.json").exists())

            # blueprint_cad DOES receive parts.json & blueprint_svg, but still zero .py
            bp_svg = root / "bp.svg"
            bp_svg.write_text("<svg/>", encoding="utf-8")
            out_cad = root / "env_cad"
            rep_c = orch_mod.build_context_envelope(
                role="reviewer",
                reviewer_id="blueprint_cad",
                parts_file=JET_ENGINE_DIR / "parts.json",
                out_dir=out_cad,
                blueprint_svg=bp_svg,
                extra_input_files=[bad_py],
            )
            self.assertTrue(rep_c["ok"], msg=rep_c)
            self.assertTrue((out_cad / "parts.json").is_file())
            self.assertTrue((out_cad / "bp.svg").is_file())
            self.assertFalse(any(p.suffix == ".py" for p in out_cad.rglob("*")))


class TestMultipageBlueprintV2(unittest.TestCase):
    def test_multipage_blueprint_renders_datums_bom_params_and_section_sheets(self) -> None:
        parts = json.loads((JET_ENGINE_DIR / "parts.json").read_text(encoding="utf-8"))
        parts["schema_version"] = "1.2.0"
        parts["parameters"] = [
            {
                "id": "shroud_outer_r",
                "value": 0.34,
                "type": "float",
                "unit": "m",
                "min": 0.28,
                "max": 0.42,
                "locked": False,
                "affects_parts": ["bypass_shroud"],
            }
        ]
        parts["datums"] = [
            {
                "id": "shroud_profile",
                "kind": "curve_1d",
                "breakpoints": [[0.0, 0.30], [0.5, 0.34], [1.0, 0.28]],
                "affects_parts": ["bypass_shroud"],
            },
            {
                "id": "petal_symmetry",
                "kind": "radial_pattern",
                "count": 12,
                "offset_deg": 0.0,
            },
        ]
        parts["sections"][0]["parts"][0]["drawing_hints"] = {
            "profile_2d": "revolve_rz",
            "elevation_datums": [0.0, 0.2],
        }

        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "bp_pack"
            rep = bp_mod.render_multipage_blueprint(parts, output_dir=out_dir)
            self.assertTrue(rep["ok"], msg=rep)
            # 3 global sheets + 4 section sheets = 7 sheets
            self.assertEqual(rep["sheet_count"], 7)
            self.assertTrue((out_dir / "blueprint_manifest.json").is_file())

            s1 = (out_dir / "sheet_01_orthographic.svg").read_text(encoding="utf-8")
            self.assertIn("shroud_profile", s1)
            self.assertIn("petal_symmetry: 12x 30.0deg", s1)
            self.assertIn("%H", s1)

            s2 = (out_dir / "sheet_02_section_cutaway.svg").read_text(encoding="utf-8")
            self.assertIn("SECTION A-A", s2)
            self.assertIn("iface_core_to_nozzle", s2)

            s3 = (out_dir / "sheet_03_bom_and_params.svg").read_text(encoding="utf-8")
            self.assertIn("BILL OF MATERIALS", s3)
            self.assertIn("shroud_outer_r", s3)
            self.assertIn("bypass_shroud", s3)


class TestBlender3DTo2DHlrCompactionPure(unittest.TestCase):
    def test_compact_screen_segments_deduplicates_culls_and_caps(self) -> None:
        segs = [
            (0.0, 0.0, 100.0, 0.0),       # long edge
            (100.0, 0.0, 0.0, 0.0),       # exact reversed duplicate -> deduped
            (0.0, 0.0, 0.3, 0.2),         # sub-pixel noise -> culled
            (0.0, 10.0, 50.0, 10.0),      # medium edge
            (0.0, 20.0, 20.0, 20.0),      # shorter edge -> dropped by max_edges=2
        ]
        d, count = draw_mod._compact_screen_segments(
            segs,
            mu=lambda u: u,
            mv=lambda v: v,
            min_edge_px=1.25,
            max_edges=2,
            quantize_px=0.5,
            precision=1,
        )
        self.assertEqual(count, 2)
        self.assertIn("M0,0L100,0", d)
        self.assertIn("M0,10L50,10", d)
        self.assertNotIn("20,20", d)


@unittest.skipUnless(BLENDER_BIN is not None, "Headless Blender binary not available")
class TestBlender3DTo2DHlrAndSectionDrawings(unittest.TestCase):
    def test_jet_engine_real_3d_to_2d_hlr_and_bisect_section_export(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "drawings_2d"
            rep = draw_mod.export_2d_drawings_blender(
                JET_ENGINE_DIR,
                output_dir=out_dir,
                seed=42,
                blender_bin=BLENDER_BIN,
            )
            self.assertTrue(rep["ok"], msg=json.dumps(rep, indent=2))
            self.assertEqual(rep["detail_profile"], "web")
            self.assertTrue((out_dir / "drawing_orthographic.svg").is_file())
            self.assertTrue((out_dir / "drawing_section_aa.svg").is_file())
            self.assertTrue((out_dir / "drawing_manifest.json").is_file())
            self.assertLess((out_dir / "drawing_orthographic.svg").stat().st_size, 800_000)

            # Real HLR extracted both visible and hidden edges across all 4 views
            for vname in ("side_xz", "front_yz", "top_xy", "iso_34"):
                self.assertGreater(rep["views"][vname]["visible_edges"], 20, msg=vname)
                self.assertGreater(rep["views"][vname]["hidden_edges"], 5, msg=vname)
                self.assertGreater(rep["views"][vname]["emitted_visible_edges"], 20, msg=vname)

            # Real bmesh.ops.bisect_plane cut multiple internal & external parts
            self.assertGreater(rep["sections"]["section_aa_xz"]["cut_segments"], 30)
            self.assertGreaterEqual(len(rep["sections"]["section_aa_xz"]["parts_cut"]), 4)
            self.assertGreater(rep["sections"]["section_bb_yz"]["cut_segments"], 10)

            # Verify SVG vector content is non-trivial & contains measured dimensions
            ortho_text = (out_dir / "drawing_orthographic.svg").read_text(encoding="utf-8")
            self.assertIn("<path d=\"M", ortho_text)
            self.assertIn("3D-TO-2D HLR ENGINEERING DRAWING", ortho_text)
            sec_text = (out_dir / "drawing_section_aa.svg").read_text(encoding="utf-8")
            self.assertIn("REAL 3D BISECT CROSS-SECTIONS", sec_text)


if __name__ == "__main__":
    unittest.main()
