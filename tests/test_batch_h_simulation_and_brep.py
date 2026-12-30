"""Unit & real-solver E2E tests for Batch H: Skill 4 engineering-simulation, B-Rep/DXF & Gmsh+CalculiX FEA closed loop."""

from __future__ import annotations

import copy
import importlib.util
import json
import math
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
ROBOT_DIR = REPO_ROOT / "examples" / "industrial-robot-arm"
BRACKET_DIR = REPO_ROOT / "examples" / "cantilever-bracket-brep"
S1_SCRIPTS = REPO_ROOT / "skills" / "procedural-3d-build" / "scripts"
S4_SCRIPTS = REPO_ROOT / "skills" / "engineering-simulation" / "scripts"

from contracts.validators.common import load_json_file  # noqa: E402
from contracts.validators.validate_parts import validate_parts_data  # noqa: E402
from contracts.validators.validate_simulation_job import validate_simulation_job_data  # noqa: E402
from contracts.validators.validate_simulation_result import validate_simulation_result_data  # noqa: E402


def _load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, str(path))
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


rb_mod = _load("bh_rb", S4_SCRIPTS / "run_rigid_body_kinematics.py")
fea_mod = _load("bh_fea", S4_SCRIPTS / "run_calculix_fea.py")
brep2d_mod = _load("bh_brep2d", S1_SCRIPTS / "export_2d_drawing_brep.py")
orch_mod = _load("bh_orch", S1_SCRIPTS / "orchestrator_state.py")

BLENDER_BIN = rb_mod.find_blender_binary()
CAD_PY = brep2d_mod.find_cad_python()
GMSH_BIN = fea_mod.find_gmsh_binary()
CCX_BIN = fea_mod.find_ccx_binary()


class TestSimulationContractsAndStrictRealSolve(unittest.TestCase):
    def test_simulation_job_and_result_validators_enforce_strict_real_solve(self) -> None:
        job = {
            "schema_version": "1.0.0",
            "job_id": "bracket_fea_r1",
            "project_id": "cantilever_bracket_brep",
            "study_type": "static_fea",
            "solver_adapter": "gmsh_calculix",
            "source_ref": {"type": "step_file", "path": "out/cantilever_bracket.step"},
            "parts_spec_path": "parts.json",
            "load_cases": [{"id": "tip_load", "fixed_face": "x_min", "load_face": "x_max", "force_n": -1200.0, "load_dof": 3, "target_param_on_fail": "beam_thickness_mm"}],
            "targets": {"min_fos": 2.0, "mesh_size_mm": 5.0},
            "safety": {"max_wall_time_minutes": 10, "auto_teardown": True, "strict_real_solve": True},
            "output_dir": "fea_out",
        }
        issues, _ = validate_simulation_job_data(job)
        self.assertEqual(issues, [], msg=issues)

        bad_job = copy.deepcopy(job)
        bad_job["safety"]["strict_real_solve"] = False
        bad_job["safety"]["auto_teardown"] = False
        b_issues, _ = validate_simulation_job_data(bad_job)
        codes = {i.code for i in b_issues}
        self.assertIn("STRICT_REAL_SOLVE_REQUIRED", codes)
        self.assertIn("AUTO_TEARDOWN_REQUIRED", codes)

        res = {
            "schema_version": "1.0.0",
            "job_id": "bracket_fea_r1",
            "project_id": "cantilever_bracket_brep",
            "study_type": "static_fea",
            "solver_adapter": "gmsh_calculix",
            "solver_version": "gmsh+ccx",
            "strict_real_solve": True,
            "verdict": "PASS",
            "summary": {"min_fos": 2.5},
            "hotspots": [{"label": "Peak", "world_xyz": [10.0, 0.0, 4.0], "metric": "von_mises_mpa", "value": 110.0, "unit": "MPa", "severity": "info"}],
        }
        r_issues, _ = validate_simulation_result_data(res)
        self.assertEqual(r_issues, [], msg=r_issues)

        bad_res = copy.deepcopy(res)
        bad_res["strict_real_solve"] = False
        bad_res["artifacts"] = {"bad": "C:\\Users\\secret\\leak.frd"}
        br_issues, _ = validate_simulation_result_data(bad_res)
        self.assertIn("STRICT_REAL_SOLVE_REQUIRED", {i.code for i in br_issues})
        self.assertIn("UNSAFE_PATH", {i.code for i in br_issues})

    def test_missing_solvers_return_honest_not_ready_and_zero_fabricated_numbers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            step_stub = root / "dummy.step"
            step_stub.write_text("ISO-10303-21;\nEND-ISO-10303-21;\n", encoding="utf-8")
            job = {
                "schema_version": "1.0.0",
                "job_id": "missing_solver_test",
                "project_id": "cantilever_bracket_brep",
                "study_type": "static_fea",
                "solver_adapter": "gmsh_calculix",
                "source_ref": {"type": "step_file", "path": "dummy.step"},
                "parts_spec_path": "parts.json",
                "safety": {"max_wall_time_minutes": 5, "auto_teardown": True, "strict_real_solve": True},
            }
            jf = root / "job.json"
            jf.write_text(json.dumps(job), encoding="utf-8")
            rep = fea_mod.run_calculix_fea(jf, gmsh_bin="/nonexistent/gmsh_missing", ccx_bin="/nonexistent/ccx_missing")
            self.assertFalse(rep["ok"])
            self.assertEqual(rep["verdict"], "SOLVER_NOT_READY")
            self.assertEqual(rep["errors"][0]["code"], "SOLVER_NOT_READY")

            # B-Rep 2D DXF exporter with missing venv returns BREP_KERNEL_NOT_INSTALLED
            rep_dxf = brep2d_mod.export_brep_2d_drawing(step_stub, output_dir=root / "dxf", cad_python="/nonexistent/python_missing")
            self.assertFalse(rep_dxf["ok"])
            self.assertEqual(rep_dxf["errors"][0]["code"], "BREP_KERNEL_NOT_INSTALLED")

    def test_calculix_frd_fixed_width_parser_computes_exact_von_mises(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            frd = Path(tmp) / "sample.frd"
            # Fixed-width Fortran fields (including negative numbers glued with no spaces!)
            frd_text = "\n".join(
                [
                    " -4  DISP        4    1",
                    " -1         1 1.00000E+00-2.00000E+00 2.00000E+00",
                    " -3",
                    " -4  STRESS      6    1",
                    " -1         1 1.00000E+02-5.00000E+01 0.00000E+00 0.00000E+00 0.00000E+00 0.00000E+00",
                    " -3",
                ]
            )
            frd.write_text(frd_text, encoding="utf-8")
            parsed = fea_mod.parse_calculix_frd(frd)
            self.assertIn(1, parsed["displacements"])
            self.assertAlmostEqual(parsed["displacements"][1][1], -2.0, places=5)
            # Analytical von Mises for uniaxial/biaxial (100, -50, 0): sqrt(0.5*((150)^2 + (-50)^2 + (-100)^2)) = sqrt(17500)
            self.assertAlmostEqual(parsed["von_mises"][1], math.sqrt(17500.0), places=3)

    def test_cantilever_bracket_v12_contract_passes_l1(self) -> None:
        pdata = json.loads((BRACKET_DIR / "parts.json").read_text(encoding="utf-8"))
        issues, stats = validate_parts_data(pdata)
        self.assertEqual(issues, [], msg=issues)
        self.assertEqual(stats["parameters"], 5)
        self.assertEqual(stats["datums"], 1)

    def test_utf8_bom_json_loaded_cleanly_by_validators_and_simulation_scripts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            job = {
                "schema_version": "1.0.0",
                "job_id": "bom_compat_test",
                "project_id": "cantilever_bracket_brep",
                "study_type": "rigid_body_kinematics",
                "solver_adapter": "blender_bmesh",
                "source_ref": {"type": "project_dir", "path": "."},
                "parts_spec_path": "parts.json",
                "safety": {"max_wall_time_minutes": 5, "auto_teardown": True, "strict_real_solve": True},
            }
            jf = root / "bom-job.json"
            jf.write_text(json.dumps(job), encoding="utf-8-sig")
            # Confirm BOM prefix exists on disk
            self.assertTrue(jf.read_bytes().startswith(b"\xef\xbb\xbf"))

            loaded, load_issues = load_json_file(jf)
            self.assertEqual(load_issues, [])
            self.assertEqual(loaded["job_id"], "bom_compat_test")

            rep_rb = rb_mod.run_rigid_body_simulation(jf, blender_bin="/nonexistent/blender_missing")
            self.assertEqual(rep_rb["errors"][0]["code"], "SOLVER_NOT_READY")

            fea_job = {**job, "study_type": "static_fea", "solver_adapter": "gmsh_calculix", "source_ref": {"type": "step_file", "path": "dummy.step"}}
            jf_fea = root / "bom-fea-job.json"
            jf_fea.write_text(json.dumps(fea_job), encoding="utf-8-sig")
            rep_fea = fea_mod.run_calculix_fea(jf_fea, gmsh_bin="/nonexistent/gmsh_missing", ccx_bin="/nonexistent/ccx_missing")
            self.assertEqual(rep_fea["verdict"], "SOLVER_NOT_READY")


@unittest.skipUnless(BLENDER_BIN is not None, "Headless Blender binary not available")
class TestTierS1BlenderRigidBodyKinematics(unittest.TestCase):
    def test_robot_arm_tier_s1_rigid_body_mass_stability_and_stl(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            proj = root / "robot"
            shutil.copytree(ROBOT_DIR, proj)
            job = {
                "schema_version": "1.0.0",
                "job_id": "robot_arm_rb_s1",
                "project_id": "industrial_robot_arm",
                "study_type": "rigid_body_kinematics",
                "solver_adapter": "blender_bmesh",
                "source_ref": {"type": "project_dir", "path": "robot"},
                "parts_spec_path": "robot/parts.json",
                "targets": {"min_tip_over_angle_deg": 10.0},
                "safety": {"max_wall_time_minutes": 5, "auto_teardown": True, "strict_real_solve": True},
                "output_dir": "sim_out",
            }
            jf = root / "sim-job.json"
            jf.write_text(json.dumps(job), encoding="utf-8")
            rep = rb_mod.run_rigid_body_simulation(jf, workspace_root=root, blender_bin=BLENDER_BIN)
            self.assertTrue(rep["ok"], msg=json.dumps(rep, indent=2))
            self.assertEqual(rep["verdict"], "PASS")
            summary = rep["result"]["summary"]
            self.assertGreater(summary["mass_kg"], 10.0)
            self.assertGreater(summary["mass_solid_kg"], summary["mass_kg"])
            self.assertIn("Ixx", summary["inertia_diag_kg_m2"])
            self.assertIn("Iyy", summary["inertia_diag_kg_m2"])
            self.assertIn("Izz", summary["inertia_diag_kg_m2"])
            self.assertGreater(summary["ground_bearing_pressure_kpa"], 0.0)
            self.assertEqual(len(summary["bounding_span_m"]), 3)
            self.assertTrue(summary["kinematic_all_clear"])
            sweeps = summary["kinematic_sweeps"]
            self.assertEqual(len(sweeps), 1)
            self.assertGreaterEqual(len(sweeps[0]["samples"]), 3)
            self.assertGreater(sweeps[0]["min_clearance_mm"], 0.0)
            self.assertIsNotNone(sweeps[0]["samples"][0]["nearest_part"])
            self.assertTrue((root / "sim_out" / "simulation-result.json").is_file())
            self.assertTrue((root / "sim_out" / "physics-review.json").is_file())
            self.assertTrue((root / "sim_out" / "industrial_robot_arm_assembly.stl").is_file())


@unittest.skipUnless(
    CAD_PY is not None and GMSH_BIN is not None and CCX_BIN is not None,
    "Optional isolated Build123d/ezdxf venv + Gmsh + CalculiX binaries not all installed",
)
class TestRealBRepDxfAndCalculixFeaClosedLoop(unittest.TestCase):
    def test_real_step_dxf_fea_fail_design_patch_rebuild_fea_pass_closed_loop(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            proj = root / "bracket"
            shutil.copytree(BRACKET_DIR, proj)
            parts_file = proj / "parts.json"
            ledger_file = root / ".run_state" / "ledger.json"

            # 0. Initialize orchestrator ledger (rev_0000, beam_thickness_mm = 4.0 mm)
            init_rep = orch_mod.init_ledger(parts_file, ledger_file, stage="SIMULATION")
            self.assertTrue(init_rep["ok"], msg=init_rep)

            # 1. Build initial under-designed 3D B-Rep (.STEP + .STL) in real Build123d/OCP venv
            build_out_r0 = root / "build_r0"
            p_b0 = subprocess.run(
                [CAD_PY, str(proj / "build_brep.py"), "--parts", str(parts_file), "--output-dir", str(build_out_r0)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(p_b0.returncode, 0, msg=p_b0.stderr + p_b0.stdout)
            b0_rep = json.loads(p_b0.stdout)
            self.assertTrue(b0_rep["ok"] and b0_rep["is_valid"])
            step_r0 = Path(b0_rep["step_path"])
            self.assertTrue(step_r0.is_file())

            # 2. Export real 2D CAD engineering drawing (.DXF + .SVG) via OpenCASCADE HLR + ezdxf
            dxf_r0_dir = root / "drawings_r0"
            dxf_r0 = brep2d_mod.export_brep_2d_drawing(step_r0, output_dir=dxf_r0_dir, title="BRACKET_REV0", cad_python=CAD_PY)
            self.assertTrue(dxf_r0["ok"], msg=dxf_r0)
            self.assertTrue(Path(dxf_r0["dxf_path"]).is_file())
            self.assertTrue(Path(dxf_r0["svg_path"]).is_file())
            self.assertGreater(dxf_r0["views"]["front_xz"]["visible_curves"], 4)
            dxf_text_r0 = Path(dxf_r0["dxf_path"]).read_text(encoding="utf-8", errors="ignore")
            self.assertIn("VISIBLE", dxf_text_r0)
            self.assertIn("DIMENSIONS", dxf_text_r0)

            # 3. Run REAL Gmsh + CalculiX FEA on rev_0000 (4.0 mm thick under -1200 N tip load, target FoS >= 2.0)
            job_r0 = {
                "schema_version": "1.0.0",
                "job_id": "bracket_fea_r0",
                "project_id": "cantilever_bracket_brep",
                "study_type": "static_fea",
                "solver_adapter": "gmsh_calculix",
                "source_ref": {"type": "step_file", "path": step_r0.relative_to(root).as_posix()},
                "parts_spec_path": "bracket/parts.json",
                "load_cases": [
                    {
                        "id": "tip_down_1200n",
                        "fixed_face": "x_min",
                        "load_face": "x_max",
                        "force_n": -1200.0,
                        "load_dof": 3,
                        "target_param_on_fail": "beam_thickness_mm",
                    }
                ],
                "targets": {"min_fos": 2.0, "mesh_size_mm": 6.0},
                "safety": {"max_wall_time_minutes": 5, "auto_teardown": True, "strict_real_solve": True},
                "output_dir": "fea_r0",
            }
            jf_r0 = root / "fea_job_r0.json"
            jf_r0.write_text(json.dumps(job_r0, indent=2), encoding="utf-8")
            fea_r0 = fea_mod.run_calculix_fea(jf_r0, workspace_root=root, gmsh_bin=GMSH_BIN, ccx_bin=CCX_BIN)
            self.assertTrue(fea_r0["ok"], msg=json.dumps(fea_r0, indent=2))
            self.assertEqual(fea_r0["verdict"], "FAIL", msg=fea_r0["result"]["summary"])
            self.assertLess(fea_r0["result"]["summary"]["min_fos"], 2.0)
            self.assertGreater(fea_r0["result"]["summary"]["element_count"], 50)
            self.assertEqual(fea_r0["review"]["verdict"], "HARD_VETO")
            self.assertGreaterEqual(len(fea_r0["review"]["design_patches"]), 1)

            # 4. Apply FEA-generated design_patch deterministically via orchestrator_state (rev_0001)
            patch_rep = orch_mod.apply_design_patch(
                ledger_file,
                patches_input=fea_r0["review"],
                reason="fea_stress_reinforcement",
            )
            self.assertTrue(patch_rep["ok"], msg=patch_rep)
            self.assertEqual(patch_rep["revision_id"], "rev_0001")
            self.assertIn("beam_thickness_mm", patch_rep["changed_params"])
            new_thick = next(p["value"] for p in json.loads(parts_file.read_text(encoding="utf-8"))["parameters"] if p["id"] == "beam_thickness_mm")
            self.assertGreater(new_thick, 4.0)

            # 5. Rebuild 3D B-Rep (.STEP) & 2D CAD (.DXF) from patched rev_0001 parts.json
            build_out_r1 = root / "build_r1"
            p_b1 = subprocess.run(
                [CAD_PY, str(proj / "build_brep.py"), "--parts", str(parts_file), "--output-dir", str(build_out_r1)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(p_b1.returncode, 0, msg=p_b1.stderr + p_b1.stdout)
            b1_rep = json.loads(p_b1.stdout)
            self.assertTrue(b1_rep["ok"] and b1_rep["is_valid"])
            self.assertNotEqual(b1_rep["step_sha256"], b0_rep["step_sha256"])
            self.assertGreater(b1_rep["volume_mm3"], b0_rep["volume_mm3"])
            step_r1 = Path(b1_rep["step_path"])

            dxf_r1 = brep2d_mod.export_brep_2d_drawing(step_r1, output_dir=root / "drawings_r1", title="BRACKET_REV1", cad_python=CAD_PY)
            self.assertTrue(dxf_r1["ok"], msg=dxf_r1)
            self.assertNotEqual(dxf_r1["dxf_sha256"], dxf_r0["dxf_sha256"])

            # 6. Re-run REAL Gmsh + CalculiX FEA on reinforced rev_0001 -> must PASS FoS >= 2.0!
            job_r1 = copy.deepcopy(job_r0)
            job_r1["job_id"] = "bracket_fea_r1"
            job_r1["source_ref"]["path"] = step_r1.relative_to(root).as_posix()
            job_r1["output_dir"] = "fea_r1"
            jf_r1 = root / "fea_job_r1.json"
            jf_r1.write_text(json.dumps(job_r1, indent=2), encoding="utf-8")
            fea_r1 = fea_mod.run_calculix_fea(jf_r1, workspace_root=root, gmsh_bin=GMSH_BIN, ccx_bin=CCX_BIN)
            self.assertTrue(fea_r1["ok"], msg=json.dumps(fea_r1, indent=2))
            self.assertLess(fea_r1["result"]["summary"]["max_von_mises_mpa"], fea_r0["result"]["summary"]["max_von_mises_mpa"])
            self.assertGreaterEqual(fea_r1["result"]["summary"]["min_fos"], 2.0, msg=fea_r1["result"]["summary"])
            self.assertEqual(fea_r1["verdict"], "PASS")
            self.assertEqual(fea_r1["review"]["verdict"], "PASS")


if __name__ == "__main__":
    unittest.main()
