"""Tests for the Planetary Engine (Sulawesi 03) flagship benchmark suite.

Covers:
  - L1 v1.2.0 contract, material physical properties, parameters/datums/tolerance_chains,
    structured overlap exemptions & heavy-machinery load-path validation for:
      * examples/planetary-engine/parts.json (4 sections, 26 parts, 4 articulations)
      * examples/cn373-ore-hauler/parts.json (3 sections, 12 parts, 3 articulations)
      * examples/permafrost-relay-pylon/parts.json (2 sections, 4 parts)
      * examples/ueg-command-crawler/parts.json (3 sections, 8 parts, 2 articulations)
  - Batch D / Batch G multi-asset L1 scene.schema v1.1.0 validation for:
      * examples/planetary-engine-base/scene.json (4 unique assets, 16 instances, showcase_diorama, 5 bookmarks)
  - Parametric DAG propagation (`dag_impact.py --changed-params`) and WB-3 bridge patch/rewind loop
  - Deterministic build_bundle packaging & zero-absolute-path leak verification
  - Headless Blender L2 geometry, interface, kinematic articulation sweep, Skill 4 Tier S1 exact
    mass/CG/clearance calibration & instanced base scene assembly
"""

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
ENGINE_DIR = REPO_ROOT / "examples" / "planetary-engine"
HAULER_DIR = REPO_ROOT / "examples" / "cn373-ore-hauler"
PYLON_DIR = REPO_ROOT / "examples" / "permafrost-relay-pylon"
CRAWLER_DIR = REPO_ROOT / "examples" / "ueg-command-crawler"
BASE_SCENE_FILE = REPO_ROOT / "examples" / "planetary-engine-base" / "scene.json"

S1_SCRIPTS = REPO_ROOT / "skills" / "procedural-3d-build" / "scripts"
S3_SCRIPTS = REPO_ROOT / "skills" / "asset-realtime-delivery" / "scripts"
S4_SCRIPTS = REPO_ROOT / "skills" / "engineering-simulation" / "scripts"

from contracts.validators.validate_bundle import validate_bundle_data  # noqa: E402
from contracts.validators.validate_parts import validate_parts_data  # noqa: E402
from contracts.validators.validate_scene import validate_scene_data  # noqa: E402


def _load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, str(path))
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


l2_mod = _load("pe_l2", S1_SCRIPTS / "l2_geometry_check.py")
pack_mod = _load("pe_pack", S1_SCRIPTS / "pack_bundle.py")
assemble_mod = _load("pe_assemble", S1_SCRIPTS / "assemble_scene.py")
dag_mod = _load("pe_dag", S1_SCRIPTS / "dag_impact.py")
resolve_mod = _load("pe_resolve", S1_SCRIPTS / "resolve_params.py")
bridge_mod = _load("pe_bridge", S1_SCRIPTS / "workbench_bridge.py")
vgb_mod = _load("pe_vgb", S3_SCRIPTS / "verify_glb_budget.py")
sim_s1_mod = _load("pe_sim_s1", S4_SCRIPTS / "run_rigid_body_kinematics.py")

BLENDER_BIN = l2_mod.find_blender_binary()


class TestPlanetaryEngineContracts(unittest.TestCase):
    def test_sulawesi03_passes_l1_v12_parameters_and_load_path(self) -> None:
        data = json.loads((ENGINE_DIR / "parts.json").read_text(encoding="utf-8-sig"))
        issues, stats = validate_parts_data(data)
        self.assertEqual(issues, [], msg=issues)
        self.assertEqual(data.get("schema_version"), "1.2.0")
        self.assertEqual(stats["sections"], 4)
        self.assertEqual(stats["parts"], 26)
        self.assertEqual(stats["untyped_overlaps"], 0)
        self.assertGreaterEqual(stats["parameters"], 6)
        self.assertGreaterEqual(stats["datums"], 4)
        self.assertGreaterEqual(stats["tolerance_chains"], 2)
        self.assertEqual(len(data.get("interfaces", [])), 12)
        self.assertEqual(len(data.get("articulations", [])), 4)
        for mat in data.get("materials", []):
            self.assertGreater(mat.get("density_kg_m3", 0), 0, msg=f"Missing density on {mat.get('id')}")

        res = resolve_mod.resolve_parts_parameters(data)
        self.assertTrue(res["ok"], msg=res)
        self.assertAlmostEqual(res["resolved_datums"]["leg_knee_z_m"]["evaluated_value"], 3.812868461, places=5)

        impact = dag_mod.analyze_impact(data, changed_params=["leg_upper_slope_deg"])
        self.assertTrue(impact["ok"], msg=impact)
        self.assertIn("leg_knee_z_m", impact["impacted_datums"])
        self.assertIn("seven_arch_buttress_legs", impact["impacted_parts"])
        self.assertIn("leg_conveyor_spines", impact["impacted_parts"])
        self.assertIn("fiber_beacon_lighting_array", impact["impacted_parts"])

    def test_companion_assets_pass_l1_v12_and_physical_materials(self) -> None:
        expectations = (
            (HAULER_DIR, 3, 12, 3),
            (PYLON_DIR, 2, 4, 0),
            (CRAWLER_DIR, 3, 8, 2),
        )
        for proj_dir, exp_sec, exp_parts, exp_arts in expectations:
            data = json.loads((proj_dir / "parts.json").read_text(encoding="utf-8-sig"))
            issues, stats = validate_parts_data(data)
            self.assertEqual(issues, [], msg=f"{proj_dir.name}: {issues}")
            self.assertEqual(data.get("schema_version"), "1.2.0")
            self.assertEqual(stats["sections"], exp_sec)
            self.assertEqual(stats["parts"], exp_parts)
            self.assertEqual(stats["untyped_overlaps"], 0)
            self.assertGreaterEqual(stats["parameters"], 2)
            self.assertGreaterEqual(stats["tolerance_chains"], 1)
            self.assertEqual(len(data.get("articulations", [])), exp_arts)
            for mat in data.get("materials", []):
                self.assertGreater(mat.get("density_kg_m3", 0), 0, msg=f"{proj_dir.name}: {mat.get('id')}")

    def test_planetary_engine_base_scene_passes_l1_v11_diorama_gate(self) -> None:
        data = json.loads(BASE_SCENE_FILE.read_text(encoding="utf-8-sig"))
        issues, stats = validate_scene_data(data)
        self.assertEqual(issues, [], msg=issues)
        self.assertEqual(data.get("schema_version"), "1.1.0")
        self.assertEqual(stats["unique_assets"], 4)
        self.assertEqual(stats["instances"], 16)
        self.assertEqual(stats["corridors"], 2)
        self.assertEqual(stats["scale_mode"], "showcase_diorama")
        self.assertEqual(stats["camera_bookmarks"], 5)

    def test_rubric_archived_and_legacy_physics_script_retired(self) -> None:
        self.assertTrue((ENGINE_DIR / "rubric.md").is_file())
        self.assertFalse((REPO_ROOT / "examples" / "analyze_planetary_physics.py").exists())

    def test_sulawesi03_workbench_bridge_patch_and_rewind(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proj_copy = Path(tmp) / "planetary-engine"
            shutil.copytree(ENGINE_DIR, proj_copy)
            server, ctx = bridge_mod.create_workbench_server(
                project_dir=proj_copy,
                port=0,
                auto_blueprint=True,
            )
            try:
                self.assertEqual(ctx.get_state()["current_revision"], "rev_0000")

                st_p, patched = ctx.apply_patch(
                    {
                        "patches": [
                            {
                                "patch_id": "batch3_slope_check",
                                "target_param": "leg_upper_slope_deg",
                                "operation": "set",
                                "new_value": 22.0,
                                "rationale": "Batch 3 contract parameter bridge verification",
                            }
                        ],
                        "auto_rebuild": False,
                    }
                )
                self.assertEqual(st_p, 200, msg=patched)
                self.assertTrue(patched["ok"], msg=patched)
                self.assertEqual(patched["revision_id"], "rev_0001")
                self.assertTrue(patched["blueprint_updated"])
                self.assertIn("seven_arch_buttress_legs", patched["dag_impact"]["impacted_parts"])

                st_r, rewound = ctx.rewind({"revision_id": "rev_0000", "auto_rebuild": False})
                self.assertEqual(st_r, 200, msg=rewound)
                self.assertTrue(rewound["ok"], msg=rewound)
                self.assertEqual(ctx.get_state()["current_revision"], "rev_0000")
                p_after = {
                    p["id"]: p["value"]
                    for p in json.loads((proj_copy / "parts.json").read_text(encoding="utf-8-sig"))["parameters"]
                }
                self.assertAlmostEqual(p_after["leg_upper_slope_deg"], 20.0)
            finally:
                server.server_close()

    def test_sulawesi03_deterministic_bundle_pack_has_zero_path_leaks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_zip = Path(tmp) / "build_bundle.zip"
            out_manifest = Path(tmp) / "manifest.json"
            rep = pack_mod.pack_project_bundle(
                ENGINE_DIR,
                output_zip=out_zip,
                output_manifest=out_manifest,
                bundle_id="sulawesi03_test_v1",
            )
            self.assertTrue(rep["ok"], msg=rep)
            self.assertLess(rep["zip_size_bytes"], 256 * 1024)
            manifest = json.loads(out_manifest.read_text(encoding="utf-8"))
            m_issues, _ = validate_bundle_data(manifest)
            self.assertEqual(m_issues, [], msg=m_issues)


@unittest.skipUnless(BLENDER_BIN is not None, "Headless Blender binary not available")
class TestPlanetaryEngineHeadlessBlenderE2E(unittest.TestCase):
    def test_sulawesi03_l2_interfaces_and_articulations(self) -> None:
        rep = l2_mod.run_l2_check(
            ENGINE_DIR,
            seed=42,
            check_floating=True,
            floating_tolerance=0.02,
            check_interfaces=True,
            check_articulations=True,
            blender_bin=BLENDER_BIN,
        )
        self.assertTrue(rep["ok"], msg=json.dumps(rep.get("issues", []), indent=2))
        self.assertEqual(rep["stats"]["parts_checked"], 26)
        self.assertEqual(rep["stats"]["floating_parts_count"], 0)
        self.assertEqual(len(rep["articulations"]), 4)
        for art in rep["articulations"]:
            for st in art["states_checked"]:
                self.assertEqual(st["collisions"], [], msg=f"Articulation collision in {art['id']}: {st}")

    def test_sulawesi03_skill4_tier_s1_calibrated_mass_and_clearances(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = Path(tmp)
            proj_copy = tmp_p / "planetary-engine"
            shutil.copytree(ENGINE_DIR, proj_copy)
            job_path = tmp_p / "sim_job.json"
            res_path = tmp_p / "sim_result.json"
            rev_path = tmp_p / "sim_review.json"
            job_doc = {
                "schema_version": "1.0.0",
                "job_id": "sulawesi03_test_s1",
                "project_id": "planetary_engine_sulawesi03",
                "study_type": "rigid_body_kinematics",
                "solver_adapter": "blender_bmesh",
                "source_ref": {"type": "project_dir", "path": "planetary-engine"},
                "parts_spec_path": "planetary-engine/parts.json",
                "output_dir": "sim_out",
                "targets": {"min_tip_over_angle_deg": 25.0},
                "safety": {"max_wall_time_minutes": 5, "auto_teardown": True, "strict_real_solve": True},
            }
            job_path.write_text(json.dumps(job_doc, indent=2), encoding="utf-8")
            rep = sim_s1_mod.run_rigid_body_simulation(
                job_path,
                workspace_root=tmp_p,
                output_result=res_path,
                output_review=rev_path,
                export_stl=False,
                blender_bin=BLENDER_BIN,
            )
            self.assertTrue(rep["ok"], msg=rep)
            s = rep["result"]["summary"]
            self.assertEqual(s["parts_analyzed"], 26)
            self.assertGreaterEqual(s["mass_kg"], 1_900_000.0)
            self.assertLessEqual(s["mass_kg"], 2_050_000.0)
            self.assertGreaterEqual(s["center_of_gravity"][2], 3.15)
            self.assertLessEqual(s["center_of_gravity"][2], 3.35)
            self.assertGreaterEqual(s["static_tip_over_angle_deg"], 70.0)
            self.assertGreater(s["ground_bearing_pressure_kpa"], 20.0)
            self.assertTrue(s["kinematic_all_clear"])
            self.assertEqual(len(s["kinematic_sweeps"]), 4)
            for sw in s["kinematic_sweeps"]:
                self.assertAlmostEqual(sw["min_clearance_mm"], 8.0, places=2)

    def test_companion_assets_l2_and_base_scene_instancing(self) -> None:
        for proj_dir, expected_parts in ((HAULER_DIR, 12), (PYLON_DIR, 4), (CRAWLER_DIR, 8)):
            rep = l2_mod.run_l2_check(
                proj_dir,
                seed=42,
                check_floating=True,
                floating_tolerance=0.02,
                check_interfaces=True,
                check_articulations=True,
                blender_bin=BLENDER_BIN,
            )
            self.assertTrue(rep["ok"], msg=f"{proj_dir.name}: {rep.get('issues', [])}")
            self.assertEqual(rep["stats"]["parts_checked"], expected_parts)

        with tempfile.TemporaryDirectory() as tmp:
            out_glb = Path(tmp) / "sulawesi03_base_scene.glb"
            s_rep = assemble_mod.assemble_scene(
                BASE_SCENE_FILE,
                export_glb=out_glb,
                seed=42,
                blender_bin=BLENDER_BIN,
            )
            self.assertTrue(s_rep["ok"], msg=json.dumps(s_rep, indent=2))
            self.assertEqual(s_rep["unique_assets_built"], 4)
            self.assertEqual(s_rep["instances_placed"], 16)
            self.assertEqual(s_rep["unique_mesh_datablocks"], 50)
            self.assertEqual(s_rep["total_mesh_objects"], 146)
            self.assertGreaterEqual(s_rep["instancing_reuse_ratio"], 2.9)
            gltf, _ = vgb_mod.parse_glb(out_glb)
            self.assertLessEqual(len(gltf.get("meshes", [])), 50)


if __name__ == "__main__":
    unittest.main()
