"""Unit & headless Blender 5.3 E2E tests for Batch G: tolerance chains, scene v1.1 dual-scale, dual-pass preview, Hero bake-off, showcase pack & WB-1 viewer."""

from __future__ import annotations

import copy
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
BASE_SCENE_FILE = REPO_ROOT / "examples" / "planetary-engine-base" / "scene.json"
VIEWER_HTML = REPO_ROOT / "workbench" / "index.html"
WORKBENCH_JS_DIR = REPO_ROOT / "workbench" / "js"
LEGACY_VIEWER_STUB = REPO_ROOT / "examples" / "threejs-viewer" / "index.html"
S1_SCRIPTS = REPO_ROOT / "skills" / "procedural-3d-build" / "scripts"
S3_SCRIPTS = REPO_ROOT / "skills" / "asset-realtime-delivery" / "scripts"

from contracts.validators.validate_parts import validate_parts_data  # noqa: E402
from contracts.validators.validate_scene import validate_scene_data  # noqa: E402


def _load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, str(path))
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


orch_mod = _load("bg_orch", S1_SCRIPTS / "orchestrator_state.py")
prev_mod = _load("bg_prev", S1_SCRIPTS / "render_preview.py")
pack_mod = _load("bg_pack", S1_SCRIPTS / "pack_bundle.py")
bp_mod = _load("bg_bp", S1_SCRIPTS / "render_blueprint_svg.py")
l2_mod = _load("bg_l2", S1_SCRIPTS / "l2_geometry_check.py")
showcase_mod = _load("bg_showcase", S3_SCRIPTS / "export_showcase_pack.py")

BLENDER_BIN = l2_mod.find_blender_binary()


class TestToleranceChainsAndDualScaleScene(unittest.TestCase):
    def test_tolerance_chains_worst_case_rss_and_overflow(self) -> None:
        base = json.loads((JET_ENGINE_DIR / "parts.json").read_text(encoding="utf-8"))
        base["schema_version"] = "1.2.0"
        # Add two interfaces with tolerance 0.003 each -> worst_case=0.006, rss=0.004243
        ifaces = base.get("interfaces", [])
        self.assertGreaterEqual(len(ifaces), 1)
        first_id = ifaces[0]["id"]
        ifaces[0]["tolerance"] = 0.003
        ifaces.append(
            {
                "id": "iface_aux_flange",
                "position": [0.2, 0.0, 0.0],
                "normal": [1.0, 0.0, 0.0],
                "tolerance": 0.003,
            }
        )

        # 1. Worst-case 0.006 > nominal_gap 0.005 -> TOLERANCE_STACKUP_OVERFLOW
        wc_fail = copy.deepcopy(base)
        wc_fail["tolerance_chains"] = [
            {"id": "axial_stack", "interface_ids": [first_id, "iface_aux_flange"], "nominal_gap": 0.005, "stackup_mode": "worst_case"}
        ]
        issues, _ = validate_parts_data(wc_fail)
        self.assertIn("TOLERANCE_STACKUP_OVERFLOW", {i.code for i in issues})

        # 2. RSS sqrt(0.003^2 + 0.003^2) = 0.004243 <= 0.005 -> PASSES!
        rss_ok = copy.deepcopy(wc_fail)
        rss_ok["tolerance_chains"][0]["stackup_mode"] = "rss"
        issues_rss, stats_rss = validate_parts_data(rss_ok)
        self.assertEqual(issues_rss, [], msg=issues_rss)
        self.assertEqual(stats_rss["tolerance_chains"], 1)

    def test_scene_v11_dual_scale_modes_and_camera_bookmarks(self) -> None:
        # 1. Automated factory cell is 1:1 physical -> passes explicit true_physical mode
        factory_sc = json.loads((REPO_ROOT / "examples" / "automated-factory-cell" / "scene.json").read_text(encoding="utf-8"))
        factory_sc["schema_version"] = "1.1.0"
        factory_sc["scale_mode"] = "true_physical"
        factory_sc["camera_bookmarks"] = [
            {"id": "bm_cell", "name": "Cell Hero", "position": [8.0, -8.0, 5.0], "target": [0.0, 0.0, 1.0], "scale_mode": "true_physical"}
        ]
        issues_ok, stats_ok = validate_scene_data(factory_sc)
        self.assertEqual(issues_ok, [], msg=issues_ok)
        self.assertEqual(stats_ok["scale_mode"], "true_physical")
        self.assertEqual(stats_ok["diorama_scaled_instances"], 0)
        self.assertEqual(stats_ok["camera_bookmarks"], 1)

        # 2. Planetary base scene has 15 display-scaled units -> fails explicit true_physical, passes showcase_diorama
        base_sc = json.loads(BASE_SCENE_FILE.read_text(encoding="utf-8"))
        base_sc["schema_version"] = "1.1.0"
        base_sc["scale_mode"] = "true_physical"
        issues_bad, _ = validate_scene_data(base_sc)
        self.assertIn("TRUE_PHYSICAL_SCALE_MISMATCH", {i.code for i in issues_bad})

        base_sc["scale_mode"] = "showcase_diorama"
        base_sc["scale_notes"] = "1:1000 engine paired with display-scaled companion vehicles for diorama readability."
        issues_dio, stats_dio = validate_scene_data(base_sc)
        self.assertEqual(issues_dio, [], msg=issues_dio)
        self.assertEqual(stats_dio["scale_mode"], "showcase_diorama")
        self.assertEqual(stats_dio["diorama_scaled_instances"], 15)


class TestHeroBakeoffAndWb1Viewer(unittest.TestCase):
    def test_hero_bakeoff_sandbox_isolation_and_winner_promotion(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            proj = root / "proj"
            shutil.copytree(JET_ENGINE_DIR, proj)
            ledger_path = root / ".run_state" / "ledger.json"
            orch_mod.init_ledger(proj / "parts.json", ledger_path)

            bo = orch_mod.open_hero_bakeoff(
                ledger_path,
                project_dir=proj,
                section_id="40_nozzle",
                candidate_ids=["cand_a", "cand_b"],
            )
            self.assertTrue(bo["ok"], msg=bo)
            script_a = Path(bo["candidates"]["cand_a"]["script_path"])
            script_b = Path(bo["candidates"]["cand_b"]["script_path"])
            self.assertTrue(script_a.is_file())
            self.assertTrue(script_b.is_file())

            # Edit candidate B inside its sandbox without touching live sections/s40_nozzle.py
            live_before = (proj / "sections" / "s40_nozzle.py").read_text(encoding="utf-8")
            script_b.write_text(live_before + "\n# HERO_BAKEOFF_WINNER_CAND_B\n", encoding="utf-8")
            self.assertNotIn("HERO_BAKEOFF_WINNER_CAND_B", (proj / "sections" / "s40_nozzle.py").read_text(encoding="utf-8"))

            win = orch_mod.select_hero_winner(
                ledger_path,
                project_dir=proj,
                section_id="40_nozzle",
                winner_id="cand_b",
                rationale="Higher silhouette score in blind sheet comparison",
            )
            self.assertTrue(win["ok"], msg=win)
            self.assertIn("HERO_BAKEOFF_WINNER_CAND_B", (proj / "sections" / "s40_nozzle.py").read_text(encoding="utf-8"))

            events = [json.loads(line)["event"] for line in (ledger_path.parent / "events.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
            self.assertIn("hero_bakeoff_opened", events)
            self.assertIn("hero_bakeoff_resolved", events)

    def test_wb1_viewer_v35_exposes_contract_kinematics_svg_params_and_pins(self) -> None:
        html_text = VIEWER_HTML.read_text(encoding="utf-8")
        for marker in (
            "Interactive Engineering Workbench",
            'href="./styles/tokens.css"',
            'href="./styles/workbench.css"',
            'src="./js/app.js"',
            'id="overlay-pin-layer"',
            'id="wb-tab-bar"',
            'id="wb-pane-cad"',
            'id="wb-pane-params"',
            'id="wb-pane-review"',
        ):
            self.assertIn(marker, html_text)

        app_js = (WORKBENCH_JS_DIR / "app.js").read_text(encoding="utf-8")
        for marker in (
            "buildContractJointSliders",
            "updateSpatialOverlayPins",
            "applySceneContract",
            "window.__SPECBUILDER_WB__",
        ):
            self.assertIn(marker, app_js)

        # Legacy examples/threejs-viewer/index.html stays as a clean query-preserving redirect stub
        stub_text = LEGACY_VIEWER_STUB.read_text(encoding="utf-8")
        self.assertIn("../../workbench/index.html", stub_text)
        self.assertIn("window.location.search", stub_text)


@unittest.skipUnless(BLENDER_BIN is not None, "Headless Blender binary not available")
class TestBatchGHeadlessBlenderE2E(unittest.TestCase):
    def test_dual_pass_render_geometry_and_lookdev(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            g_rep = prev_mod.render_dual_pass(
                JET_ENGINE_DIR,
                output_dir=root / "geom_pass",
                render_pass="geometry",
                views=["side", "q_front"],
                res=160,
                samples=4,
                blender_bin=BLENDER_BIN,
            )
            self.assertTrue(g_rep["ok"], msg=g_rep)
            self.assertTrue((root / "geom_pass" / "clay" / "side.png").is_file())
            self.assertTrue((root / "geom_pass" / "wire" / "side.png").is_file())

            l_rep = prev_mod.render_dual_pass(
                JET_ENGINE_DIR,
                output_dir=root / "lookdev_pass",
                render_pass="lookdev",
                views=["q_front"],
                res=160,
                samples=4,
                blender_bin=BLENDER_BIN,
            )
            self.assertTrue(l_rep["ok"], msg=l_rep)
            self.assertTrue((root / "lookdev_pass" / "material" / "q_front.png").is_file())

    def test_export_showcase_pack_e2e_produces_wb1_manifest_and_verified_glb(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            z = root / "jet.zip"
            p_rep = pack_mod.pack_project_bundle(JET_ENGINE_DIR, output_zip=z, bundle_id="showcase_e2e_v1")
            self.assertTrue(p_rep["ok"], msg=p_rep)

            bp_svg = root / "jet_bp.svg"
            parts_data = json.loads((JET_ENGINE_DIR / "parts.json").read_text(encoding="utf-8"))
            bp_mod.render_blueprint_svg(parts_data, output_svg=bp_svg)

            rev_json = root / "jet_review.json"
            rev_json.write_text(
                json.dumps(
                    {
                        "schema_version": "1.0.0",
                        "review_id": "rev_jet_demo",
                        "project_id": "jet_engine_demo",
                        "stage": "stage2_geometry",
                        "round": 1,
                        "reviewer_id": "geom_judge",
                        "domain": "geometry",
                        "verdict": "PASS",
                        "overall_score": 9.1,
                        "criteria_scores": {"geometry": 9.1},
                        "spatial_overlays": [
                            {"kind": "review_pin", "label": "Nozzle Mate OK", "world_xyz": [0.85, 0.0, 0.0], "severity": "info", "part_id": "nozzle_petals_ring"}
                        ],
                    }
                ),
                encoding="utf-8",
            )

            out_pack = root / "showcase_out"
            s_rep = showcase_mod.export_showcase_pack(
                assets=[
                    {
                        "asset_id": "jet_engine",
                        "source_path": str(z),
                        "parts_spec_path": str(JET_ENGINE_DIR / "parts.json"),
                        "blueprint_svg": str(bp_svg),
                        "review_json": str(rev_json),
                        "max_triangles": 4500,
                    }
                ],
                output_dir=out_pack,
                preset="desktop",
                blender_bin=BLENDER_BIN,
            )
            self.assertTrue(s_rep["ok"], msg=json.dumps(s_rep, indent=2))
            self.assertTrue((out_pack / "models" / "jet_engine.glb").is_file())
            self.assertTrue((out_pack / "contracts" / "jet_engine_parts.json").is_file())
            self.assertTrue((out_pack / "drawings" / "jet_engine_blueprint.svg").is_file())
            self.assertTrue((out_pack / "reviews" / "jet_engine_review.json").is_file())
            manifest = json.loads((out_pack / "showcase_manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["asset_count"], 1)
            self.assertEqual(manifest["assets"][0]["semantic_tree"]["completeness_ratio"], 1.0)


if __name__ == "__main__":
    unittest.main()
