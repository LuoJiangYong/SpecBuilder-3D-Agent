"""Tests for Batch C: heavy machinery profile, load-path connectivity, kinematic sweep & robot arm E2E."""

from __future__ import annotations

import copy
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
ROBOT_DIR = REPO_ROOT / "examples" / "industrial-robot-arm"
S1_SCRIPTS = REPO_ROOT / "skills" / "procedural-3d-build" / "scripts"
S3_SCRIPTS = REPO_ROOT / "skills" / "asset-realtime-delivery" / "scripts"

from contracts.validators.validate_parts import validate_parts_data  # noqa: E402


def _load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, str(path))
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


l2_mod = _load("bc_l2", S1_SCRIPTS / "l2_geometry_check.py")
pack_mod = _load("bc_pack", S1_SCRIPTS / "pack_bundle.py")
init_ds_mod = _load("bc_init_ds", S3_SCRIPTS / "init_delivery_spec.py")
export_glb_mod = _load("bc_export_glb", S3_SCRIPTS / "blender_export_glb.py")
verify_glb_mod = _load("bc_verify_glb", S3_SCRIPTS / "verify_glb_budget.py")

BLENDER_BIN = l2_mod.find_blender_binary()


class TestHeavyMachineryLoadPathAndContract(unittest.TestCase):
    def setUp(self) -> None:
        self.robot_data = json.loads((ROBOT_DIR / "parts.json").read_text(encoding="utf-8"))

    def test_industrial_robot_arm_passes_l1_and_load_path(self) -> None:
        issues, stats = validate_parts_data(self.robot_data)
        self.assertEqual(issues, [], msg=issues)
        self.assertEqual(stats["sections"], 3)
        self.assertEqual(stats["parts"], 5)

    def test_disconnected_load_path_caught_in_heavy_machinery(self) -> None:
        broken = copy.deepcopy(self.robot_data)
        # Detach wrist_gripper from forearm_boom dependencies and interfaces -> floating structural chain
        broken["sections"][2]["parts"][1]["depends_on"] = []
        broken["sections"][2]["parts"][1]["interface_refs"] = []
        issues, _ = validate_parts_data(broken)
        self.assertIn("LOAD_PATH_DISCONNECTED", {i.code for i in issues})


@unittest.skipUnless(BLENDER_BIN is not None, "Headless Blender binary not available")
class TestHeavyMachineryHeadlessBlenderE2E(unittest.TestCase):
    def test_robot_arm_l2_interfaces_articulation_sweep_and_glb_delivery(self) -> None:
        # 1. Full L2 check including floating, interfaces & multi-angle shoulder articulation sweep
        rep = l2_mod.run_l2_check(
            ROBOT_DIR,
            seed=42,
            check_floating=True,
            floating_tolerance=0.008,
            check_interfaces=True,
            check_articulations=True,
            blender_bin=BLENDER_BIN,
        )
        self.assertTrue(rep["ok"], msg=json.dumps(rep, indent=2))
        self.assertEqual(len(rep["articulations"]), 1)
        art = rep["articulations"][0]
        self.assertEqual(art["id"], "shoulder_pitch")
        self.assertEqual(set(art["moving_parts"]), {"lower_arm_boom", "forearm_boom", "wrist_gripper"})
        self.assertEqual(len(art["states_checked"]), 3)
        for st in art["states_checked"]:
            self.assertEqual(st["collisions"], [], msg=f"Unexpected collision at {st}")

        # 2. Negative kinematic sweep test: pitch 90 deg -> boom hits turret deck!
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "robot_collide"
            import shutil

            shutil.copytree(ROBOT_DIR, proj)
            pjson = json.loads((proj / "parts.json").read_text(encoding="utf-8"))
            pjson["articulations"][0]["max_value"] = 120.0
            pjson["articulations"][0]["check_states"] = [0.0, 110.0]
            (proj / "parts.json").write_text(json.dumps(pjson, indent=2), encoding="utf-8")

            bad_rep = l2_mod.run_l2_check(
                proj,
                seed=42,
                check_articulations=True,
                blender_bin=BLENDER_BIN,
            )
            self.assertFalse(bad_rep["ok"])
            self.assertIn("L2_ARTICULATION_COLLISION", {i["code"] for i in bad_rep["issues"]})

        # 3. Pack + export GLB preserving pivots & hierarchy
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            z = root / "robot_bundle.zip"
            p_rep = pack_mod.pack_project_bundle(ROBOT_DIR, output_zip=z, bundle_id="robot_arm_v1")
            self.assertTrue(p_rep["ok"], msg=p_rep)

            ds = root / "delivery-spec.json"
            init_ds_mod.init_delivery_spec(
                source_path=z,
                output_spec_file=ds,
                delivery_id="robot_arm_glb",
                preset="desktop",
                max_triangles=12000,
                with_lods=False,
            )
            exp = export_glb_mod.export_glb(ds, blender_bin=BLENDER_BIN)
            self.assertTrue(exp["ok"], msg=exp)
            ver = verify_glb_mod.verify_glb_against_spec(ds, parts_override=ROBOT_DIR / "parts.json")
            self.assertTrue(ver["ok"], msg=ver)
            self.assertEqual(ver["semantic_tree"]["completeness_ratio"], 1.0)


if __name__ == "__main__":
    unittest.main()
