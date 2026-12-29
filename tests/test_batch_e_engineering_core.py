"""Unit tests for Batch E: deterministic engineering core, v1.2 contracts, controlled loops & real-test bug fixes."""

from __future__ import annotations

import copy
import importlib.util
import json
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
JET_ENGINE_DIR = REPO_ROOT / "examples" / "jet-engine"
S1_SCRIPTS = REPO_ROOT / "skills" / "procedural-3d-build" / "scripts"
S2_SCRIPTS = REPO_ROOT / "skills" / "compute-render" / "scripts"
S3_SCRIPTS = REPO_ROOT / "skills" / "asset-realtime-delivery" / "scripts"

from contracts.validators.validate_engineering_review import validate_engineering_review_data  # noqa: E402
from contracts.validators.validate_parts import validate_parts_data  # noqa: E402


def _load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, str(path))
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


resolve_mod = _load("be_resolve", S1_SCRIPTS / "resolve_params.py")
dag_mod = _load("be_dag", S1_SCRIPTS / "dag_impact.py")
agg_mod = _load("be_agg", S1_SCRIPTS / "score_aggregator.py")
orch_mod = _load("be_orch", S1_SCRIPTS / "orchestrator_state.py")
qa_mod = _load("be_qa", S1_SCRIPTS / "l2_5_render_qa.py")
blind_mod = _load("be_blind", S1_SCRIPTS / "make_blind_sheet.py")
pack_mod = _load("be_pack", S1_SCRIPTS / "pack_bundle.py")
init_rj_mod = _load("be_init_rj", S2_SCRIPTS / "init_render_job.py")
init_ds_mod = _load("be_init_ds", S3_SCRIPTS / "init_delivery_spec.py")
verify_glb_mod = _load("be_verify_glb", S3_SCRIPTS / "verify_glb_budget.py")


def _sample_v12_parts() -> dict[str, Any]:
    return {
        "schema_version": "1.2.0",
        "project_id": "param_reactor_test",
        "asset_class": "mechanical_assembly",
        "domain_profile": "heavy_machinery",
        "units": "meters",
        "coordinate_system": {"up_axis": "+Z", "forward_axis": "+X", "handedness": "right"},
        "global_bounds": {"shape": "aabb", "min": [-5.0, -5.0, 0.0], "max": [5.0, 5.0, 6.0]},
        "parameters": [
            {
                "id": "outer_radius",
                "value": 3.0,
                "type": "float",
                "unit": "m",
                "min": 2.0,
                "max": 4.5,
                "step": 0.1,
                "group": "hull",
                "locked": False,
                "affects_parts": ["outer_ring"],
                "ui_widget": "slider",
            },
            {
                "id": "wall_thickness",
                "value": 0.25,
                "type": "float",
                "unit": "m",
                "min": 0.10,
                "max": 0.60,
                "step": 0.05,
                "group": "structure",
                "locked": False,
                "affects_parts": ["outer_ring"],
                "ui_widget": "slider",
            },
            {
                "id": "total_height",
                "value": 5.0,
                "type": "float",
                "unit": "m",
                "min": 3.0,
                "max": 6.0,
                "locked": True,
                "affects_parts": ["core_column"],
                "ui_widget": "number",
            },
        ],
        "datums": [
            {
                "id": "inner_cavity_r",
                "kind": "curve_1d",
                "expression": "outer_radius - wall_thickness",
                "affects_parts": ["outer_ring"],
                "description": "Derived inner cavity radius",
            },
            {
                "id": "spine_profile",
                "kind": "curve_1d",
                "breakpoints": [[0.0, 4.8], [1.5, 4.2], [3.0, 2.0]],
                "affects_parts": ["outer_ring"],
            },
            {
                "id": "buttress_pattern",
                "kind": "radial_pattern",
                "count": 6,
                "offset_deg": 0.0,
                "affects_parts": ["buttress_ribs"],
            },
        ],
        "materials": [
            {
                "id": "steel_s355",
                "name": "Structural Steel S355",
                "finish": "painted_industrial",
                "base_color_hex": "#6E7780",
                "metallic": 0.85,
                "roughness": 0.42,
                "density_kg_m3": 7850.0,
                "youngs_modulus_gpa": 210.0,
                "poisson_ratio": 0.3,
                "yield_strength_mpa": 355.0,
                "thermal_conductivity_w_mk": 50.0,
            }
        ],
        "interfaces": [
            {
                "id": "iface_core_base",
                "position": [0.0, 0.0, 0.0],
                "normal": [0.0, 0.0, 1.0],
                "tolerance": 0.005,
                "interface_type": "structural_mount",
                "mate_type": "coaxial",
                "owner_part_id": "core_column",
                "mating_part_id": "outer_ring",
            }
        ],
        "sections": [
            {
                "id": "10_core",
                "name": "Core Column",
                "script_file": "sections/s10_core.py",
                "envelope": {"shape": "aabb", "min": [-2.0, -2.0, 0.0], "max": [2.0, 2.0, 5.0]},
                "parts": [
                    {
                        "id": "core_column",
                        "name": "Core Column",
                        "bounds": {"shape": "cylinder", "axis": "Z", "center": [0.0, 0.0, 2.5], "radius": 1.2, "length": 5.0},
                        "material_id": "steel_s355",
                        "depends_on": [],
                        "interface_refs": ["iface_core_base"],
                        "structural_role": "ground_base",
                        "param_refs": ["total_height"],
                        "drawing_hints": {"profile_2d": "revolve_rz", "cutaway_hatch": True, "section_plane": "XZ"},
                    }
                ],
            },
            {
                "id": "20_shell",
                "name": "Outer Shell",
                "script_file": "sections/s20_shell.py",
                "envelope": {"shape": "aabb", "min": [-4.0, -4.0, 0.0], "max": [4.0, 4.0, 4.5]},
                "parts": [
                    {
                        "id": "outer_ring",
                        "name": "Outer Hollow Ring",
                        "bounds": {"shape": "cylinder", "axis": "Z", "center": [0.0, 0.0, 2.0], "radius": 3.0, "length": 4.0},
                        "material_id": "steel_s355",
                        "depends_on": ["core_column"],
                        "interface_refs": ["iface_core_base"],
                        "allowed_overlaps": [
                            {
                                "part_id": "core_column",
                                "reason": "concentric_hollow",
                                "r_in": 1.5,
                                "r_out": 3.0,
                                "z_range": [0.0, 4.0],
                                "note": "Outer ring surrounds core column with 0.3m radial gap",
                            }
                        ],
                        "structural_role": "enclosure",
                        "param_refs": ["outer_radius", "wall_thickness"],
                    },
                    {
                        "id": "buttress_ribs",
                        "name": "Radial Buttress Ribs",
                        "bounds": {"shape": "cylinder", "axis": "Z", "center": [0.0, 0.0, 1.5], "radius": 3.8, "length": 3.0},
                        "material_id": "steel_s355",
                        "depends_on": ["outer_ring"],
                        "allowed_overlaps": [
                            {
                                "part_id": "core_column",
                                "reason": "concentric_hollow",
                                "r_in": 1.5,
                                "r_out": 3.8,
                                "z_range": [0.0, 3.0],
                            },
                            {
                                "part_id": "outer_ring",
                                "reason": "angular_interleave",
                                "phase_pitch_deg": 60.0,
                                "phase_offset_deg": 0.0,
                                "z_range": [0.0, 3.0],
                            },
                        ],
                        "structural_role": "frame",
                        "drawing_hints": {"radial_symmetry": 6},
                    },
                ],
            },
        ],
        "quality_gates": {
            "max_blind_rounds": 3,
            "max_subagent_calls": 20,
            "total_triangle_budget": 100000,
        },
    }


def _sample_review(
    reviewer_id: str,
    domain: str,
    score: float,
    verdict: str = "PASS",
    *,
    hard_vetoes: list[dict[str, Any]] | None = None,
    design_patches: list[dict[str, Any]] | None = None,
    spatial_overlays: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    return {
        "schema_version": "1.0.0",
        "review_id": f"rev_{reviewer_id}_r1",
        "project_id": "param_reactor_test",
        "stage": "stage2_geometry",
        "round": 1,
        "reviewer_id": reviewer_id,
        "domain": domain,
        "verdict": verdict,
        "overall_score": score,
        "criteria_scores": {f"{domain}_accuracy": score},
        "hard_vetoes": hard_vetoes or [],
        "spatial_findings": [],
        "design_patches": design_patches or [],
        "spatial_overlays": spatial_overlays or [],
        "evidence_files": ["review/r1_sheet_01.png"],
    }


class TestPartsV12AndEngineeringReviewContracts(unittest.TestCase):
    def test_v12_parts_passes_and_counts_typed_overlaps(self) -> None:
        parts = _sample_v12_parts()
        issues, stats = validate_parts_data(parts)
        self.assertEqual(issues, [], msg=issues)
        self.assertEqual(stats["parameters"], 3)
        self.assertEqual(stats["datums"], 3)
        self.assertEqual(stats["typed_overlaps"], 3)
        self.assertEqual(stats["untyped_overlaps"], 0)

    def test_v12_catches_unsafe_datum_ast_and_invalid_overlap_exemptions(self) -> None:
        # 1. Unsafe AST injection in datum expression blocked
        bad_ast = _sample_v12_parts()
        bad_ast["datums"][0]["expression"] = "__import__('os').system('echo pwned')"
        issues, _ = validate_parts_data(bad_ast)
        self.assertIn("UNSAFE_DATUM_EXPRESSION", {i.code for i in issues})

        # 2. Concentric cavity breach (core_column radius 1.2 -> 1.8 breaches r_in=1.5) caught!
        bad_cav = _sample_v12_parts()
        bad_cav["sections"][0]["parts"][0]["bounds"]["radius"] = 1.8
        issues_cav, _ = validate_parts_data(bad_cav)
        self.assertIn("INVALID_OVERLAP_EXEMPTION", {i.code for i in issues_cav})

        # 3. Angular interleave same-phase collision caught when both declare offset 0.0 deg in same Z range!
        bad_ang = _sample_v12_parts()
        bad_ang["sections"][1]["parts"][0]["allowed_overlaps"].append(
            {
                "part_id": "buttress_ribs",
                "reason": "angular_interleave",
                "phase_pitch_deg": 60.0,
                "phase_offset_deg": 0.0,
                "z_range": [0.0, 3.0],
            }
        )
        issues_ang, _ = validate_parts_data(bad_ang)
        self.assertIn("INVALID_OVERLAP_EXEMPTION", {i.code for i in issues_ang})

        # Changing phase_offset_deg to 30.0 (interleaved halfway) passes cleanly
        bad_ang["sections"][1]["parts"][0]["allowed_overlaps"][-1]["phase_offset_deg"] = 30.0
        issues_ok, _ = validate_parts_data(bad_ang)
        self.assertEqual(issues_ok, [], msg=issues_ok)

    def test_engineering_review_validator_enforces_veto_and_path_safety(self) -> None:
        parts = _sample_v12_parts()
        rev = _sample_review("geom_judge", "geometry", 9.0, "PASS")
        issues, stats = validate_engineering_review_data(rev, parts_data=parts)
        self.assertEqual(issues, [], msg=issues)
        self.assertEqual(stats["verdict"], "PASS")

        # Hard veto with PASS verdict must fail
        bad = copy.deepcopy(rev)
        bad["hard_vetoes"] = [{"code": "COLLISION", "message": "Parts intersect"}]
        bad["evidence_files"] = ["C:\\Users\\secret\\leak.png"]
        issues_bad, _ = validate_engineering_review_data(bad, parts_data=parts)
        codes = {i.code for i in issues_bad}
        self.assertIn("VETO_VERDICT_CONFLICT", codes)
        self.assertIn("UNSAFE_EVIDENCE_PATH", codes)


class TestResolveParamsDagImpactAndScoreAggregator(unittest.TestCase):
    def test_resolve_params_ast_eval_patch_locks_and_bounds(self) -> None:
        parts = _sample_v12_parts()
        res = resolve_mod.resolve_parts_parameters(parts)
        self.assertTrue(res["ok"], msg=res)
        self.assertAlmostEqual(res["resolved_datums"]["inner_cavity_r"]["evaluated_value"], 2.75)
        self.assertEqual(len(res["resolved_datums"]["buttress_pattern"]["angles_deg"]), 6)

        # Apply valid delta patch to wall_thickness
        patched = resolve_mod.resolve_parts_parameters(
            parts,
            patches_input=[
                {"patch_id": "p1", "target_param": "wall_thickness", "operation": "delta", "delta": 0.1, "rationale": "increase stiffness"}
            ],
        )
        self.assertTrue(patched["ok"], msg=patched)
        self.assertAlmostEqual(patched["resolved_parameters"]["wall_thickness"], 0.35)
        self.assertAlmostEqual(patched["resolved_datums"]["inner_cavity_r"]["evaluated_value"], 2.65)

        # Locked parameter rejected
        locked_res = resolve_mod.resolve_parts_parameters(
            parts,
            patches_input=[{"patch_id": "p_lock", "target_param": "total_height", "operation": "set", "new_value": 4.5, "rationale": "try locked"}],
        )
        self.assertFalse(locked_res["ok"])
        self.assertEqual(locked_res["errors"][0]["code"], "PARAM_LOCKED")

        # Out-of-bounds parameter rejected
        oob_res = resolve_mod.resolve_parts_parameters(
            parts,
            patches_input=[{"patch_id": "p_oob", "target_param": "wall_thickness", "operation": "set", "new_value": 2.0, "rationale": "too thick"}],
        )
        self.assertFalse(oob_res["ok"])
        self.assertEqual(oob_res["errors"][0]["code"], "PARAM_OUT_OF_RANGE")

    def test_dag_impact_propagates_parameters_to_sections_and_drawing_sheets(self) -> None:
        parts = _sample_v12_parts()
        imp = dag_mod.analyze_impact(parts, changed_params=["wall_thickness"])
        self.assertTrue(imp["ok"], msg=imp)
        # wall_thickness -> outer_ring -> buttress_ribs (depends on outer_ring), leaving 10_core untouched!
        self.assertEqual(imp["impacted_parts"], ["outer_ring", "buttress_ribs"])
        self.assertEqual([s["section_id"] for s in imp["impacted_sections"]], ["20_shell"])
        self.assertIn("inner_cavity_r", imp["impacted_datums"])
        self.assertIn("sheet_sec_20_shell", imp["impacted_drawing_sheets"])

    def test_score_aggregator_handles_pass_veto_disagreement_and_param_conflict(self) -> None:
        parts = _sample_v12_parts()

        # 1. Clean PASS with deduplicated spatial overlays
        ov = {"kind": "review_pin", "label": "Check flange", "world_xyz": [1.0, 0.0, 2.0], "severity": "info", "part_id": "outer_ring"}
        r1 = _sample_review("geom_r", "geometry", 9.0, "PASS", spatial_overlays=[ov])
        r2 = _sample_review("phys_r", "physics", 8.6, "PASS", spatial_overlays=[ov])
        agg_ok = agg_mod.aggregate_reviews([r1, r2], parts_data=parts)
        self.assertTrue(agg_ok["ok"], msg=agg_ok)
        self.assertEqual(agg_ok["verdict"], "PASS")
        self.assertEqual(len(agg_ok["aggregated_review"]["spatial_overlays"]), 1)

        # 2. Hard Veto overrides high numeric average
        r_veto = _sample_review(
            "fea_r",
            "stress_fea",
            8.8,
            "HARD_VETO",
            hard_vetoes=[{"code": "FOS_BELOW_TARGET", "part_id": "outer_ring", "message": "FoS 1.1 < 1.5"}],
        )
        agg_veto = agg_mod.aggregate_reviews([r1, r_veto], parts_data=parts)
        self.assertTrue(agg_veto["ok"])
        self.assertEqual(agg_veto["verdict"], "HARD_VETO")

        # 3. Score spread > 1.5 triggers ARBITRATION_REQUIRED
        r_low = _sample_review("mat_r", "material", 7.0, "REVISE")
        agg_dis = agg_mod.aggregate_reviews([r1, r_low], parts_data=parts)
        self.assertTrue(agg_dis["ok"])
        self.assertEqual(agg_dis["verdict"], "ARBITRATION_REQUIRED")
        self.assertEqual(agg_dis["disagreement_count"], 1)

        # 4. Competing patches on same parameter trigger PARAMETER_CONFLICT -> ARBITRATION_REQUIRED
        ra = _sample_review(
            "fea_r",
            "stress_fea",
            8.6,
            "REVISE",
            design_patches=[{"patch_id": "pa", "target_param": "wall_thickness", "operation": "delta", "delta": 0.15, "rationale": "thicker for FoS"}],
        )
        rb = _sample_review(
            "contour_r",
            "contour",
            8.7,
            "REVISE",
            design_patches=[{"patch_id": "pb", "target_param": "wall_thickness", "operation": "delta", "delta": -0.05, "rationale": "slimmer silhouette"}],
        )
        agg_conf = agg_mod.aggregate_reviews([ra, rb], parts_data=parts)
        self.assertTrue(agg_conf["ok"])
        self.assertEqual(agg_conf["verdict"], "ARBITRATION_REQUIRED")
        self.assertGreaterEqual(agg_conf["parameter_conflict_count"], 1)


class TestOrchestratorV11LoopsConcurrentFenceAndRewind(unittest.TestCase):
    def test_concurrent_fences_cli_record_review_patch_and_rewind(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            proj = root / "proj"
            shutil.copytree(JET_ENGINE_DIR, proj)
            # Add v1.2 parameter into copied jet-engine parts.json for patch/rewind test
            pfile = proj / "parts.json"
            pdata = json.loads(pfile.read_text(encoding="utf-8"))
            pdata["schema_version"] = "1.2.0"
            pdata["parameters"] = [
                {
                    "id": "shroud_thickness",
                    "value": 0.02,
                    "type": "float",
                    "min": 0.01,
                    "max": 0.08,
                    "locked": False,
                    "affects_parts": ["bypass_shroud"],
                }
            ]
            pfile.write_text(json.dumps(pdata, indent=2), encoding="utf-8")

            ledger_path = root / ".run_state" / "ledger.json"
            init_rep = orch_mod.init_ledger(pfile, ledger_path)
            self.assertTrue(init_rep["ok"])
            self.assertEqual(len(init_rep["ledger"]["parallel_build_wave"]), 4)
            self.assertIn("L0_VISUAL_LOCK", init_rep["ledger"]["loops"])

            # Concurrent multi-slot fences for 10_core AND 20_frame simultaneously
            orch_mod.open_builder_fence(ledger_path, project_dir=proj, section_id="10_core", allowed_script_file="sections/s10_core.py")
            orch_mod.open_builder_fence(ledger_path, project_dir=proj, section_id="20_frame", allowed_script_file="sections/s20_frame.py")
            with (proj / "sections" / "s10_core.py").open("a", encoding="utf-8") as f:
                f.write("\n# parallel edit 10\n")
            with (proj / "sections" / "s20_frame.py").open("a", encoding="utf-8") as f:
                f.write("\n# parallel edit 20\n")
            v10 = orch_mod.verify_builder_fence(ledger_path, project_dir=proj, section_id="10_core")
            self.assertTrue(v10["ok"], msg=v10)
            self.assertIn("sections/s20_frame.py", v10["concurrent_sibling_changes"])

            # Editing an un-opened sibling (s30_tubes.py) STILL triggers BUILDER_SCOPE_VIOLATION
            with (proj / "sections" / "s30_tubes.py").open("a", encoding="utf-8") as f:
                f.write("\n# unauthorized edit 30\n")
            v10_bad = orch_mod.verify_builder_fence(ledger_path, project_dir=proj, section_id="10_core")
            self.assertFalse(v10_bad["ok"])
            self.assertIn("sections/s30_tubes.py", v10_bad["violations"])

            # CLI `record-review` subcommand now wired and works!
            rc_rev = subprocess.run(
                [
                    sys.executable,
                    str(S1_SCRIPTS / "orchestrator_state.py"),
                    "record-review",
                    "--ledger",
                    str(ledger_path),
                    "--round",
                    "1",
                    "--score",
                    "8.8",
                    "--verdict",
                    "PASS",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(rc_rev.returncode, 0, msg=rc_rev.stderr + rc_rev.stdout)

            # Loop mode, gate approval, lock-param, apply-patch & rewind
            self.assertTrue(orch_mod.set_loop_mode(ledger_path, loop_id="L3_SIM_REVISE", gate_mode="auto_until_pass", max_rounds=4)["ok"])
            self.assertTrue(orch_mod.approve_gate(ledger_path, loop_id="L1_BLUEPRINT", note="user approved")["ok"])
            self.assertTrue(orch_mod.toggle_reviewer(ledger_path, reviewer_id="lighting", enabled=False)["ok"])

            patch_rep = orch_mod.apply_design_patch(
                ledger_path,
                patches_input=[{"patch_id": "p_shroud", "target_param": "shroud_thickness", "operation": "set", "new_value": 0.04, "rationale": "stiffen"}],
            )
            self.assertTrue(patch_rep["ok"], msg=patch_rep)
            self.assertEqual(patch_rep["revision_id"], "rev_0001")
            self.assertAlmostEqual(json.loads(pfile.read_text(encoding="utf-8"))["parameters"][0]["value"], 0.04)

            # Rewind back to rev_0000 restores shroud_thickness == 0.02
            rw_rep = orch_mod.rewind_revision(ledger_path, revision_id="rev_0000")
            self.assertTrue(rw_rep["ok"], msg=rw_rep)
            self.assertAlmostEqual(json.loads(pfile.read_text(encoding="utf-8"))["parameters"][0]["value"], 0.02)

            # Verify append-only events.jsonl recorded transitions
            events_file = ledger_path.parent / "events.jsonl"
            self.assertTrue(events_file.is_file())
            event_types = [json.loads(line)["event"] for line in events_file.read_text(encoding="utf-8").splitlines() if line.strip()]
            self.assertIn("ledger_init", event_types)
            self.assertIn("review_recorded", event_types)
            self.assertIn("patch_applied", event_types)
            self.assertIn("revision_rewound", event_types)


class TestRealTestBugFixes(unittest.TestCase):
    @staticmethod
    def _make_rect_png(path: Path, w: int, h: int, bg: tuple[int, int, int], fg: tuple[int, int, int], rect: tuple[int, int, int, int]) -> None:
        rgb = bytearray(bg * (w * h))
        x0, y0, x1, y1 = rect
        for y in range(max(0, y0), min(h, y1)):
            for x in range(max(0, x0), min(w, x1)):
                i = (y * w + x) * 3
                rgb[i : i + 3] = bytes(fg)
        blind_mod.write_png_rgb(path, w, h, rgb)

    def test_l2_5_adaptive_coverage_accepts_wide_orthographic_and_catches_tiny(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # 3.2:1 low-slung vehicle silhouette covering 5.2% inside 200x200 frame (104x20 -> 2080/40000 = 5.2%)
            wide_png = root / "wide_hauler.png"
            self._make_rect_png(wide_png, 200, 200, (60, 65, 70), (190, 195, 200), (48, 90, 152, 110))
            rep_wide = qa_mod.inspect_render_png(wide_png)
            self.assertTrue(rep_wide["ok"], msg=rep_wide)
            self.assertGreaterEqual(rep_wide["metrics"]["subject_aspect_ratio"], 3.0)

            # Truly tiny square subject (20x20 -> 1% coverage) STILL fails SUBJECT_TOO_SMALL
            tiny_sq = root / "tiny_sq.png"
            self._make_rect_png(tiny_sq, 200, 200, (60, 65, 70), (190, 195, 200), (90, 90, 110, 110))
            rep_tiny = qa_mod.inspect_render_png(tiny_sq)
            self.assertFalse(rep_tiny["ok"])
            self.assertIn("SUBJECT_TOO_SMALL", {i["code"] for i in rep_tiny["issues"]})

            # Truly tiny wide sliver (60x10 -> 1.5% < 2.5% floor) STILL fails SUBJECT_TOO_SMALL
            tiny_wide = root / "tiny_wide.png"
            self._make_rect_png(tiny_wide, 200, 200, (60, 65, 70), (190, 195, 200), (70, 95, 130, 105))
            rep_tw = qa_mod.inspect_render_png(tiny_wide)
            self.assertFalse(rep_tw["ok"])
            self.assertIn("SUBJECT_TOO_SMALL", {i["code"] for i in rep_tw["issues"]})

    def test_smart_workspace_root_and_draw_call_estimation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bundles_dir = root / "bundles"
            jobs_dir = root / "jobs"
            bundles_dir.mkdir()
            jobs_dir.mkdir()
            z = bundles_dir / "jet.zip"
            pack_rep = pack_mod.pack_project_bundle(JET_ENGINE_DIR, output_zip=z, bundle_id="smart_root_v1")
            self.assertTrue(pack_rep["ok"])

            # init_render_job with bundle & output in sibling directories succeeds without explicit --workspace-root
            rj_rep = init_rj_mod.init_render_job(
                bundle_zip=z,
                output_job_file=jobs_dir / "render-job.json",
                job_id="smart_root_rj",
            )
            self.assertTrue(rj_rep["ok"], msg=rj_rep)
            self.assertEqual(Path(rj_rep["workspace_root"]).resolve(), root.resolve())

            # Explicit wrong --workspace-root STILL strictly rejects
            rj_bad = init_rj_mod.init_render_job(
                bundle_zip=z,
                output_job_file=jobs_dir / "render-job-bad.json",
                job_id="smart_root_rj_bad",
                workspace_root=jobs_dir,
            )
            self.assertFalse(rj_bad["ok"])
            self.assertEqual(rj_bad["errors"][0]["code"], "BUNDLE_OUTSIDE_WORKSPACE")

            # init_delivery_spec estimates draw calls and supports auto-headroom bump
            ds_dir = root / "deliver"
            ds_dir.mkdir()
            parts_copy = root / "specs" / "parts.json"
            parts_copy.parent.mkdir()
            pdata = json.loads((JET_ENGINE_DIR / "parts.json").read_text(encoding="utf-8"))
            # Add extra material slots so estimated draw calls > mobile max_draw_calls (25)
            mat_ids = [m["id"] for m in pdata["materials"]]
            for sec in pdata["sections"]:
                for p in sec["parts"]:
                    p["material_slots"] = list(mat_ids)
            parts_copy.write_text(json.dumps(pdata), encoding="utf-8")

            ds_warn = init_ds_mod.init_delivery_spec(
                source_path=z,
                output_spec_file=ds_dir / "delivery-warn.json",
                delivery_id="smart_ds_warn",
                parts_spec_file=parts_copy,
                preset="mobile",
            )
            self.assertTrue(ds_warn["ok"], msg=ds_warn)
            self.assertGreater(ds_warn["estimated_draw_calls"], 25)
            self.assertIn("DRAW_CALL_ESTIMATE_EXCEEDS_PRESET", {w["code"] for w in ds_warn["warnings"]})

            ds_bump = init_ds_mod.init_delivery_spec(
                source_path=z,
                output_spec_file=ds_dir / "delivery-bump.json",
                delivery_id="smart_ds_bump",
                parts_spec_file=parts_copy,
                preset="mobile",
                auto_draw_call_headroom=True,
            )
            self.assertTrue(ds_bump["ok"], msg=ds_bump)
            self.assertGreaterEqual(ds_bump["max_draw_calls"], ds_bump["estimated_draw_calls"])

    def test_verify_glb_budget_catches_zeroed_pivot_translation_regression(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            parts_data = json.loads((JET_ENGINE_DIR / "parts.json").read_text(encoding="utf-8"))
            # Declare a non-zero pivot on bypass_shroud in Blender +Z up: [1.2, 0.5, 2.0] -> glTF +Y up [1.2, 2.0, -0.5]
            parts_data["sections"][1]["parts"][0]["pivot"] = [1.2, 0.5, 2.0]
            (root / "parts.json").write_text(json.dumps(parts_data), encoding="utf-8")

            def _build_glb(glb_path: Path, pivot_translation: list[float] | None) -> None:
                nodes: list[dict[str, Any]] = []
                meshes: list[dict[str, Any]] = []
                roots: list[int] = []
                accessors = [{"type": "SCALAR", "componentType": 5125, "count": 30}]
                for sec in parts_data["sections"]:
                    c_idxs: list[int] = []
                    for part in sec["parts"]:
                        midx = len(meshes)
                        meshes.append({"name": part["id"], "primitives": [{"mode": 4, "indices": 0, "attributes": {"POSITION": 0}}]})
                        node: dict[str, Any] = {"name": part["id"], "mesh": midx}
                        if part["id"] == "bypass_shroud" and pivot_translation is not None:
                            node["translation"] = pivot_translation
                        c_idxs.append(len(nodes))
                        nodes.append(node)
                    roots.append(len(nodes))
                    nodes.append({"name": sec["id"], "children": c_idxs})
                gltf = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": roots}], "nodes": nodes, "meshes": meshes, "accessors": accessors}
                jb = json.dumps(gltf).encode("utf-8")
                jb += b" " * ((4 - (len(jb) % 4)) % 4)
                chunk = struct.pack("<II", len(jb), 0x4E4F534A) + jb
                glb_path.parent.mkdir(parents=True, exist_ok=True)
                glb_path.write_bytes(struct.pack("<4sII", b"glTF", 2, 12 + len(chunk)) + chunk)

            spec = {
                "schema_version": "1.0.0",
                "delivery_id": "pivot_check_v1",
                "source_ref": {"type": "build_bundle", "path": "bundle.zip", "sha256": "a" * 64},
                "parts_spec_path": "parts.json",
                "target": "threejs_glb",
                "budgets": {"max_triangles": 5000, "max_file_size_mb": 2.0, "max_draw_calls": 20, "max_texture_size": 1024},
                "semantic_tree": {"preserve_section_nodes": True, "preserve_part_nodes": True, "required_node_ids": ["bypass_shroud"]},
                "output_path": "out/model.glb",
            }
            sf = root / "delivery-spec.json"
            sf.write_text(json.dumps(spec), encoding="utf-8")

            # 1. Zeroed pivot translation [0,0,0] must FAIL with PIVOT_TRANSLATION_MISMATCH
            _build_glb(root / "out" / "model.glb", [0.0, 0.0, 0.0])
            rep_bad = verify_glb_mod.verify_glb_against_spec(sf)
            self.assertFalse(rep_bad["ok"])
            self.assertIn("PIVOT_TRANSLATION_MISMATCH", {e["code"] for e in rep_bad["errors"]})

            # 2. Correct glTF +Y up translation [1.2, 2.0, -0.5] PASSES
            _build_glb(root / "out" / "model.glb", [1.2, 2.0, -0.5])
            rep_ok = verify_glb_mod.verify_glb_against_spec(sf)
            self.assertTrue(rep_ok["ok"], msg=rep_ok)
            self.assertEqual(rep_ok["semantic_tree"]["pivots_checked"], 1)
            self.assertEqual(rep_ok["semantic_tree"]["pivot_mismatches"], [])


if __name__ == "__main__":
    unittest.main()
