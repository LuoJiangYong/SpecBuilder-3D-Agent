"""Unit & headless Blender integration tests for Skill 1 (procedural-3d-build)."""

from __future__ import annotations

import copy
import importlib.util
import json
import shutil
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
SKILL_SCRIPTS = REPO_ROOT / "skills" / "procedural-3d-build" / "scripts"
JET_ENGINE_DIR = REPO_ROOT / "examples" / "jet-engine"

from contracts.validators.validate_bundle import validate_bundle_data  # noqa: E402
from contracts.validators.validate_parts import validate_parts_data  # noqa: E402


def _load_script(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, str(path))
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


dag_impact = _load_script("skill1_dag_impact", SKILL_SCRIPTS / "dag_impact.py")
pack_bundle = _load_script("skill1_pack_bundle", SKILL_SCRIPTS / "pack_bundle.py")
l2_check = _load_script("skill1_l2_geometry_check", SKILL_SCRIPTS / "l2_geometry_check.py")

BLENDER_BIN = l2_check.find_blender_binary()


class TestJetEnginePartsContract(unittest.TestCase):
    def test_jet_engine_parts_passes_l1_gate(self) -> None:
        data = json.loads((JET_ENGINE_DIR / "parts.json").read_text(encoding="utf-8"))
        issues, stats = validate_parts_data(data)
        self.assertEqual(issues, [], msg=f"Jet engine L1 issues: {issues}")
        self.assertEqual(stats["sections"], 4)
        self.assertEqual(stats["parts"], 10)
        self.assertEqual(stats["interfaces"], 3)


class TestDagImpact(unittest.TestCase):
    def setUp(self) -> None:
        self.parts_data = json.loads((JET_ENGINE_DIR / "parts.json").read_text(encoding="utf-8"))

    def test_localized_part_change_returns_minimal_subgraph(self) -> None:
        report = dag_impact.analyze_impact(self.parts_data, changed_parts=["exhaust_diffuser"])
        self.assertTrue(report["ok"])
        self.assertEqual(report["impacted_parts"], ["exhaust_diffuser", "nozzle_petals_ring"])
        self.assertEqual([s["section_id"] for s in report["impacted_sections"]], ["40_nozzle"])
        self.assertFalse(report["full_collision_recheck_required"])

    def test_mid_graph_part_change_propagates_transitively(self) -> None:
        report = dag_impact.analyze_impact(self.parts_data, changed_parts=["bypass_shroud"])
        self.assertTrue(report["ok"])
        self.assertEqual(
            set(report["impacted_parts"]),
            {"bypass_shroud", "upper_mount_pylon", "lower_keel_beam", "fuel_manifold_port", "bleed_duct_starboard"},
        )
        self.assertEqual([s["section_id"] for s in report["impacted_sections"]], ["20_frame", "30_tubes"])
        self.assertEqual(report["rebuild_order"][0], "bypass_shroud")
        self.assertFalse(report["full_collision_recheck_required"])

    def test_interface_change_triggers_full_collision_recheck(self) -> None:
        report = dag_impact.analyze_impact(self.parts_data, changed_interfaces=["iface_core_to_nozzle"])
        self.assertTrue(report["ok"])
        self.assertEqual(
            report["impacted_parts"],
            ["combustor_core", "exhaust_diffuser", "nozzle_petals_ring"],
        )
        self.assertTrue(report["full_collision_recheck_required"])

    def test_diff_mode_detects_interface_and_global_changes(self) -> None:
        modified = copy.deepcopy(self.parts_data)
        modified["interfaces"][1]["tolerance"] = 0.003
        diff = dag_impact.diff_parts_specs(self.parts_data, modified)
        self.assertEqual(diff["changed_interfaces"], ["iface_frame_to_tubes"])
        self.assertFalse(diff["global_changed"])

        report = dag_impact.analyze_impact(
            modified,
            changed_parts=diff["changed_parts"],
            changed_interfaces=diff["changed_interfaces"],
            global_changed=diff["global_changed"],
        )
        self.assertTrue(report["ok"])
        self.assertTrue(report["full_collision_recheck_required"])
        self.assertIn("fuel_manifold_port", report["impacted_parts"])
        self.assertIn("bleed_duct_starboard", report["impacted_parts"])

    def test_unknown_part_id_rejected(self) -> None:
        report = dag_impact.analyze_impact(self.parts_data, changed_parts=["ghost_part"])
        self.assertFalse(report["ok"])
        self.assertEqual(report["errors"][0]["code"], "UNKNOWN_PART_ID")


class TestPackBundle(unittest.TestCase):
    def test_deterministic_pack_and_contract_validation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            zip1 = root / "b1.zip"
            zip2 = root / "b2.zip"
            man1 = root / "manifest.json"

            r1 = pack_bundle.pack_project_bundle(
                JET_ENGINE_DIR,
                output_zip=zip1,
                output_manifest=man1,
                bundle_id="jet_engine_proto_v1",
                deterministic_seed=42,
            )
            r2 = pack_bundle.pack_project_bundle(
                JET_ENGINE_DIR,
                output_zip=zip2,
                bundle_id="jet_engine_proto_v1",
                deterministic_seed=42,
            )
            self.assertTrue(r1["ok"], msg=r1)
            self.assertTrue(r2["ok"], msg=r2)
            # Byte-for-byte deterministic zip archive
            self.assertEqual(r1["zip_sha256"], r2["zip_sha256"])
            # KB-sized Code-as-Asset bundle
            self.assertLess(r1["zip_size_bytes"], 64 * 1024)

            # Unpack into an isolated directory and validate manifest + files
            unpacked = root / "unpacked"
            with zipfile.ZipFile(zip1, "r") as zf:
                zf.extractall(unpacked)
            manifest_data = json.loads((unpacked / "manifest.json").read_text(encoding="utf-8"))
            issues, stats = validate_bundle_data(manifest_data, bundle_root=unpacked)
            self.assertEqual(issues, [], msg=issues)
            self.assertEqual(stats["disk_checked_files"], r1["file_count"])

    def test_host_absolute_path_leak_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            proj = root / "proj"
            shutil.copytree(JET_ENGINE_DIR, proj)
            # Construct a host absolute path dynamically to avoid leaking a literal in tests
            fake_path = "C:" + "\\" + "Users" + "\\" + "dev" + "\\" + "secret.blend"
            with (proj / "build.py").open("a", encoding="utf-8") as f:
                f.write(f'\n# leaked path: "{fake_path}"\n')

            rep = pack_bundle.pack_project_bundle(
                proj,
                output_zip=root / "bad.zip",
                bundle_id="leak_test",
            )
            self.assertFalse(rep["ok"])
            self.assertIn("ABSOLUTE_PATH_LEAK", {e["code"] for e in rep["errors"]})

    def test_missing_section_script_and_oversized_bundle_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            proj = root / "proj"
            shutil.copytree(JET_ENGINE_DIR, proj)
            (proj / "sections" / "s40_nozzle.py").unlink()

            rep_missing = pack_bundle.pack_project_bundle(
                proj,
                output_zip=root / "missing.zip",
                bundle_id="missing_script_test",
            )
            self.assertFalse(rep_missing["ok"])
            self.assertIn("MISSING_SECTION_SCRIPT", {e["code"] for e in rep_missing["errors"]})

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rep_small = pack_bundle.pack_project_bundle(
                JET_ENGINE_DIR,
                output_zip=root / "tiny.zip",
                bundle_id="tiny_limit_test",
                max_bundle_size_bytes=1024,
            )
            self.assertFalse(rep_small["ok"])
            self.assertIn("BUNDLE_TOO_LARGE", {e["code"] for e in rep_small["errors"]})


class TestL2GeometryCheckPure(unittest.TestCase):
    def test_missing_blender_returns_structured_error(self) -> None:
        rep = l2_check.run_l2_check(
            JET_ENGINE_DIR,
            blender_bin="nonexistent_blender_binary_xyz_999",
        )
        self.assertFalse(rep["ok"])
        self.assertEqual(rep["issues"][0]["code"], "BLENDER_NOT_FOUND")

    def test_aabb_containment_helper(self) -> None:
        viols = l2_check.check_aabb_containment([0.0, 0.0, 0.0], [1.0, 1.0, 1.0], [-0.01, 0.1, 0.1], [0.9, 1.05, 0.9], tol=1e-4)
        self.assertEqual(len(viols), 2)


@unittest.skipUnless(BLENDER_BIN is not None, "Headless Blender binary not available in this environment")
class TestHeadlessBlenderEndToEnd(unittest.TestCase):
    def test_pack_unpack_and_real_blender_l2_pass_and_determinism(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bundle_zip = root / "jet_engine_bundle.zip"
            pack_rep = pack_bundle.pack_project_bundle(
                JET_ENGINE_DIR,
                output_zip=bundle_zip,
                bundle_id="jet_engine_l2_e2e",
                deterministic_seed=42,
            )
            self.assertTrue(pack_rep["ok"], msg=pack_rep)

            unpacked = root / "stateless_worker"
            with zipfile.ZipFile(bundle_zip, "r") as zf:
                zf.extractall(unpacked)

            rep1 = l2_check.run_l2_check(unpacked, seed=42, blender_bin=BLENDER_BIN)
            self.assertTrue(rep1["ok"], msg=json.dumps(rep1, indent=2))
            self.assertEqual(rep1["issue_count"], 0)
            self.assertEqual(rep1["stats"]["sections_expected"], 4)
            self.assertEqual(rep1["stats"]["parts_checked"], 10)
            self.assertEqual(rep1["stats"]["bvh_pairs_checked"], 45)
            self.assertLessEqual(rep1["stats"]["total_triangles"], 24000)
            for pid, metrics in rep1["parts"].items():
                self.assertEqual(metrics["non_manifold_edges"], 0, msg=f"{pid} non-manifold")
                self.assertEqual(metrics["degenerate_faces"], 0, msg=f"{pid} degenerate")
                self.assertGreater(metrics["signed_volume"], 0.0, msg=f"{pid} inverted normals")

            # Determinism check: identical seed reproduces identical geometry metrics
            rep2 = l2_check.run_l2_check(unpacked, seed=42, blender_bin=BLENDER_BIN)
            self.assertTrue(rep2["ok"])
            self.assertEqual(rep1["parts"], rep2["parts"])

    def test_real_blender_l2_catches_mesh_collision_and_bounds_overflow(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "broken_jet"
            shutil.copytree(JET_ENGINE_DIR, proj)
            # Deliberately drop upper_mount_pylon downward into bypass_shroud (causes both L2_BOUNDS_EXCEEDED and L2_MESH_COLLISION)
            frame_py = proj / "sections" / "s20_frame.py"
            src = frame_py.read_text(encoding="utf-8")
            mutated = src.replace("center=(0.0, 0.0, 0.378)", "center=(0.0, 0.0, 0.320)")
            self.assertNotEqual(src, mutated)
            frame_py.write_text(mutated, encoding="utf-8")

            rep = l2_check.run_l2_check(proj, seed=42, blender_bin=BLENDER_BIN)
            self.assertFalse(rep["ok"])
            codes = {i["code"] for i in rep["issues"]}
            self.assertIn("L2_BOUNDS_EXCEEDED", codes)
            self.assertIn("L2_MESH_COLLISION", codes)
            collision_issues = [i for i in rep["issues"] if i["code"] == "L2_MESH_COLLISION"]
            pair_ids = {collision_issues[0]["part_id"], collision_issues[0]["other_part_id"]}
            self.assertEqual(pair_ids, {"bypass_shroud", "upper_mount_pylon"})


if __name__ == "__main__":
    unittest.main()
