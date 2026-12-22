"""End-to-end 3-skill contract chaining & single-skill physical independence tests.

Verifies two core constitutional invariants of SpecBuilder-3D-Agent (AGENTS.md Axiom 5):
1. Single-skill physical independence: deleting any two directories under `skills/`
   still leaves the remaining single Skill 100% runnable using ONLY `contracts/`.
2. End-to-end contract chaining on real headless Blender 5.3.1:
   Skill 1 (L1 -> L2 -> build_bundle.zip)
     -> Skill 2 (render-job.json -> sharded Cycles PNG render -> collect_frames.py)
     -> Skill 3 (delivery-spec.json -> semantic Three.js GLB export -> verify_glb_budget.py)
   communicating exclusively through `contracts/` artifacts with zero internal coupling.
"""

from __future__ import annotations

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


def _find_blender() -> str | None:
    path = REPO_ROOT / "skills" / "procedural-3d-build" / "scripts" / "l2_geometry_check.py"
    spec = importlib.util.spec_from_file_location("e2e_l2_finder", str(path))
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.find_blender_binary()


BLENDER_BIN = _find_blender()


def _run_py(script: Path, args: list[str], cwd: Path | None = None) -> tuple[int, dict[str, Any]]:
    proc = subprocess.run(
        [sys.executable, str(script), *args],
        cwd=str(cwd or REPO_ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise AssertionError(
            f"Script {script.name} did not emit valid JSON (rc={proc.returncode}).\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        ) from exc
    return proc.returncode, payload


def _make_minimal_png(width: int, height: int) -> bytes:
    sig = b"\x89PNG\r\n\x1a\n"
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        sig
        + struct.pack(">I", len(ihdr))
        + b"IHDR"
        + ihdr
        + b"\x00\x00\x00\x00"
        + struct.pack(">I", 0)
        + b"IEND"
        + b"\x00\x00\x00\x00"
    )


def _write_minimal_glb(path: Path, parts_data: dict[str, Any]) -> None:
    nodes: list[dict[str, Any]] = []
    meshes: list[dict[str, Any]] = []
    roots: list[int] = []
    accessors = [{"type": "SCALAR", "componentType": 5125, "count": 300}]
    for sec in parts_data["sections"]:
        child_ids: list[int] = []
        for part in sec["parts"]:
            m_idx = len(meshes)
            meshes.append({"name": part["id"], "primitives": [{"mode": 4, "indices": 0, "attributes": {"POSITION": 0}}]})
            n_idx = len(nodes)
            nodes.append({"name": part["id"], "mesh": m_idx})
            child_ids.append(n_idx)
        s_idx = len(nodes)
        nodes.append({"name": sec["id"], "children": child_ids})
        roots.append(s_idx)

    gltf = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": roots}], "nodes": nodes, "meshes": meshes, "accessors": accessors}
    jbytes = json.dumps(gltf).encode("utf-8")
    jpad = jbytes + (b" " * ((4 - (len(jbytes) % 4)) % 4))
    chunk = struct.pack("<II", len(jpad), 0x4E4F534A) + jpad
    hdr = struct.pack("<4sII", b"glTF", 2, 12 + len(chunk))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(hdr + chunk)


class TestSingleSkillPhysicalIndependence(unittest.TestCase):
    """Simulate deleting any two Skill directories and prove the remaining one runs standalone."""

    def test_skill1_standalone_without_skill2_and_skill3(self) -> None:
        with tempfile.TemporaryDirectory(prefix="sb_iso_s1_") as tmp:
            iso = Path(tmp) / "iso_repo"
            shutil.copytree(REPO_ROOT / "contracts", iso / "contracts")
            shutil.copytree(REPO_ROOT / "skills" / "procedural-3d-build", iso / "skills" / "procedural-3d-build")
            shutil.copytree(JET_ENGINE_DIR, iso / "jet-engine")

            # Verify ONLY skill 1 exists under iso/skills
            self.assertEqual([p.name for p in (iso / "skills").iterdir()], ["procedural-3d-build"])

            rc_l1, rep_l1 = _run_py(iso / "contracts" / "validators" / "validate_parts.py", [str(iso / "jet-engine" / "parts.json")], cwd=iso)
            self.assertEqual(rc_l1, 0, msg=rep_l1)

            rc_dag, rep_dag = _run_py(
                iso / "skills" / "procedural-3d-build" / "scripts" / "dag_impact.py",
                [str(iso / "jet-engine" / "parts.json"), "--changed-parts", "exhaust_diffuser"],
                cwd=iso,
            )
            self.assertEqual(rc_dag, 0, msg=rep_dag)
            self.assertEqual(rep_dag["impacted_parts"], ["exhaust_diffuser", "nozzle_petals_ring"])

            out_zip = Path(tmp) / "bundle.zip"
            rc_pack, rep_pack = _run_py(
                iso / "skills" / "procedural-3d-build" / "scripts" / "pack_bundle.py",
                ["--project-dir", str(iso / "jet-engine"), "--bundle-id", "iso_s1_bundle", "--output-zip", str(out_zip)],
                cwd=iso,
            )
            self.assertEqual(rc_pack, 0, msg=rep_pack)
            self.assertTrue(out_zip.is_file())

    def test_skill2_standalone_without_skill1_and_skill3(self) -> None:
        with tempfile.TemporaryDirectory(prefix="sb_iso_s2_") as tmp:
            root = Path(tmp)
            # Prepare an opaque build_bundle.zip artifact ahead of isolation
            work = root / "work"
            bundle_zip = work / "jet.zip"
            rc_p, rep_p = _run_py(
                REPO_ROOT / "skills" / "procedural-3d-build" / "scripts" / "pack_bundle.py",
                ["--project-dir", str(JET_ENGINE_DIR), "--bundle-id", "iso_s2_bundle", "--output-zip", str(bundle_zip)],
            )
            self.assertEqual(rc_p, 0, msg=rep_p)

            # Build isolated repo with ONLY contracts/ + skills/compute-render/
            iso = root / "iso_repo"
            shutil.copytree(REPO_ROOT / "contracts", iso / "contracts")
            shutil.copytree(REPO_ROOT / "skills" / "compute-render", iso / "skills" / "compute-render")
            self.assertEqual([p.name for p in (iso / "skills").iterdir()], ["compute-render"])

            job = {
                "schema_version": "1.0.0",
                "job_id": "iso_s2_job",
                "bundle_ref": {"path": "jet.zip", "sha256": rep_p["zip_sha256"]},
                "adapter": "local",
                "render_config": {
                    "renderer": "cycles",
                    "width": 160,
                    "height": 90,
                    "samples": 4,
                    "output_format": "PNG",
                    "frame_start": 1,
                    "frame_end": 2,
                    "frame_step": 1,
                },
                "sharding": {"strategy": "frame_range", "max_workers": 2},
                "safety": {
                    "budget_currency": "NONE",
                    "budget_cap": 0,
                    "max_wall_time_minutes": 10,
                    "auto_teardown": True,
                    "retry_limit": 0,
                },
                "output_dir": "frames",
            }
            jf = work / "render-job.json"
            jf.write_text(json.dumps(job), encoding="utf-8")

            rc_sp, rep_sp = _run_py(iso / "skills" / "compute-render" / "scripts" / "shard_planner.py", [str(jf)], cwd=iso)
            self.assertEqual(rc_sp, 0, msg=rep_sp)
            self.assertEqual(rep_sp["shard_count"], 2)

            rc_run, rep_run = _run_py(iso / "skills" / "compute-render" / "scripts" / "local_runner.py", [str(jf), "--dry-run"], cwd=iso)
            self.assertEqual(rc_run, 0, msg=rep_run)
            self.assertTrue(rep_run["teardown"]["workspace_cleaned"])

            # Verify collect_frames standalone on synthetic frames
            (work / "frames").mkdir()
            (work / "frames" / "frame_0001.png").write_bytes(_make_minimal_png(160, 90))
            (work / "frames" / "frame_0002.png").write_bytes(_make_minimal_png(160, 90))
            rc_cf, rep_cf = _run_py(iso / "skills" / "compute-render" / "scripts" / "collect_frames.py", [str(jf)], cwd=iso)
            self.assertEqual(rc_cf, 0, msg=rep_cf)
            self.assertEqual(rep_cf["stats"]["verified_count"], 2)

    def test_skill3_standalone_without_skill1_and_skill2(self) -> None:
        with tempfile.TemporaryDirectory(prefix="sb_iso_s3_") as tmp:
            root = Path(tmp)
            work = root / "work"
            bundle_zip = work / "jet.zip"
            rc_p, rep_p = _run_py(
                REPO_ROOT / "skills" / "procedural-3d-build" / "scripts" / "pack_bundle.py",
                ["--project-dir", str(JET_ENGINE_DIR), "--bundle-id", "iso_s3_bundle", "--output-zip", str(bundle_zip)],
            )
            self.assertEqual(rc_p, 0, msg=rep_p)
            shutil.copy(JET_ENGINE_DIR / "parts.json", work / "parts.json")

            # Build isolated repo with ONLY contracts/ + skills/asset-realtime-delivery/
            iso = root / "iso_repo"
            shutil.copytree(REPO_ROOT / "contracts", iso / "contracts")
            shutil.copytree(REPO_ROOT / "skills" / "asset-realtime-delivery", iso / "skills" / "asset-realtime-delivery")
            self.assertEqual([p.name for p in (iso / "skills").iterdir()], ["asset-realtime-delivery"])

            spec = {
                "schema_version": "1.0.0",
                "delivery_id": "iso_s3_delivery",
                "source_ref": {"type": "build_bundle", "path": "jet.zip", "sha256": rep_p["zip_sha256"]},
                "parts_spec_path": "parts.json",
                "target": "threejs_glb",
                "budgets": {"max_triangles": 4000, "max_file_size_mb": 2.0, "max_draw_calls": 12, "max_texture_size": 1024},
                "semantic_tree": {
                    "preserve_section_nodes": True,
                    "preserve_part_nodes": True,
                    "required_node_ids": ["10_core", "bypass_shroud"],
                },
                "output_path": "out/jet.glb",
            }
            sf = work / "delivery-spec.json"
            sf.write_text(json.dumps(spec), encoding="utf-8")

            rc_exp, rep_exp = _run_py(
                iso / "skills" / "asset-realtime-delivery" / "scripts" / "blender_export_glb.py",
                [str(sf), "--dry-run"],
                cwd=iso,
            )
            self.assertEqual(rc_exp, 0, msg=rep_exp)
            self.assertTrue(rep_exp["teardown"]["workspace_cleaned"])

            parts_data = json.loads((work / "parts.json").read_text(encoding="utf-8"))
            _write_minimal_glb(work / "out" / "jet.glb", parts_data)
            rc_ver, rep_ver = _run_py(
                iso / "skills" / "asset-realtime-delivery" / "scripts" / "verify_glb_budget.py",
                [str(sf)],
                cwd=iso,
            )
            self.assertEqual(rc_ver, 0, msg=rep_ver)
            self.assertEqual(rep_ver["semantic_tree"]["completeness_ratio"], 1.0)


@unittest.skipUnless(BLENDER_BIN is not None, "Headless Blender binary not available in this environment")
class TestThreeSkillContractChainingHeadlessBlender(unittest.TestCase):
    """Full end-to-end jet-engine flow across Skill 1 -> Skill 2 & Skill 3 on real Blender 5.3.1."""

    def test_full_jet_engine_pipeline_via_contracts_only(self) -> None:
        with tempfile.TemporaryDirectory(prefix="sb_e2e_chain_") as tmp:
            work = Path(tmp)

            # === Stage 1 (Skill 1: procedural-3d-build) ===
            rc_l1, rep_l1 = _run_py(
                REPO_ROOT / "contracts" / "validators" / "validate_parts.py",
                [str(JET_ENGINE_DIR / "parts.json")],
            )
            self.assertEqual(rc_l1, 0, msg=rep_l1)

            rc_l2, rep_l2 = _run_py(
                REPO_ROOT / "skills" / "procedural-3d-build" / "scripts" / "l2_geometry_check.py",
                ["--project-dir", str(JET_ENGINE_DIR), "--seed", "42", "--blender-bin", str(BLENDER_BIN)],
            )
            self.assertEqual(rc_l2, 0, msg=rep_l2)
            self.assertEqual(rep_l2["stats"]["parts_checked"], 10)

            bundle_zip = work / "jet_engine_bundle.zip"
            rc_pack, rep_pack = _run_py(
                REPO_ROOT / "skills" / "procedural-3d-build" / "scripts" / "pack_bundle.py",
                ["--project-dir", str(JET_ENGINE_DIR), "--bundle-id", "e2e_jet_v1", "--output-zip", str(bundle_zip)],
            )
            self.assertEqual(rc_pack, 0, msg=rep_pack)
            bundle_sha = rep_pack["zip_sha256"]

            # === Stage 2 (Skill 2: compute-render consuming ONLY bundle_zip + render-job.json) ===
            render_job = {
                "schema_version": "1.0.0",
                "job_id": "e2e_jet_render",
                "bundle_ref": {"path": "jet_engine_bundle.zip", "sha256": bundle_sha},
                "adapter": "local",
                "render_config": {
                    "renderer": "cycles",
                    "width": 256,
                    "height": 144,
                    "samples": 4,
                    "output_format": "PNG",
                    "frame_start": 1,
                    "frame_end": 2,
                    "frame_step": 1,
                },
                "sharding": {"strategy": "frame_range", "max_workers": 2},
                "safety": {
                    "budget_currency": "NONE",
                    "budget_cap": 0,
                    "max_wall_time_minutes": 10,
                    "auto_teardown": True,
                    "retry_limit": 1,
                },
                "output_dir": "renders",
            }
            rjf = work / "render-job.json"
            rjf.write_text(json.dumps(render_job), encoding="utf-8")

            rc_ren, rep_ren = _run_py(
                REPO_ROOT / "skills" / "compute-render" / "scripts" / "local_runner.py",
                [str(rjf), "--blender-bin", str(BLENDER_BIN)],
            )
            self.assertEqual(rc_ren, 0, msg=rep_ren)
            self.assertEqual(rep_ren["plan"]["shard_count"], 2)
            self.assertTrue(rep_ren["teardown"]["workspace_cleaned"])

            rc_cf, rep_cf = _run_py(
                REPO_ROOT / "skills" / "compute-render" / "scripts" / "collect_frames.py",
                [str(rjf)],
            )
            self.assertEqual(rc_cf, 0, msg=rep_cf)
            self.assertEqual(rep_cf["stats"]["verified_count"], 2)
            self.assertEqual(len({f["sha256"] for f in rep_cf["frames"]}), 2)

            # === Stage 3 (Skill 3: asset-realtime-delivery consuming ONLY bundle_zip + parts.json + delivery-spec.json) ===
            shutil.copy(JET_ENGINE_DIR / "parts.json", work / "parts.json")
            delivery_spec = {
                "schema_version": "1.0.0",
                "delivery_id": "e2e_jet_threejs",
                "source_ref": {"type": "build_bundle", "path": "jet_engine_bundle.zip", "sha256": bundle_sha},
                "parts_spec_path": "parts.json",
                "target": "threejs_glb",
                "budgets": {"max_triangles": 4000, "max_file_size_mb": 2.0, "max_draw_calls": 12, "max_texture_size": 1024},
                "semantic_tree": {
                    "preserve_section_nodes": True,
                    "preserve_part_nodes": True,
                    "required_node_ids": ["10_core", "20_frame", "30_tubes", "40_nozzle", "bypass_shroud", "nozzle_petals_ring"],
                },
                "output_path": "deliverables/jet_engine.glb",
            }
            dsf = work / "delivery-spec.json"
            dsf.write_text(json.dumps(delivery_spec), encoding="utf-8")

            rc_exp, rep_exp = _run_py(
                REPO_ROOT / "skills" / "asset-realtime-delivery" / "scripts" / "blender_export_glb.py",
                [str(dsf), "--blender-bin", str(BLENDER_BIN)],
            )
            self.assertEqual(rc_exp, 0, msg=rep_exp)
            self.assertTrue(rep_exp["teardown"]["workspace_cleaned"])

            rc_ver, rep_ver = _run_py(
                REPO_ROOT / "skills" / "asset-realtime-delivery" / "scripts" / "verify_glb_budget.py",
                [str(dsf)],
            )
            self.assertEqual(rc_ver, 0, msg=rep_ver)
            self.assertLessEqual(rep_ver["metrics"]["total_triangles"], 4000)
            self.assertEqual(rep_ver["metrics"]["draw_calls"], 10)
            self.assertEqual(rep_ver["semantic_tree"]["completeness_ratio"], 1.0)
            self.assertEqual(rep_ver["semantic_tree"]["hierarchy_broken"], [])


if __name__ == "__main__":
    unittest.main()
