"""Tests for Batch D: multi-asset scene.schema.json, L1 validator & instanced Blender scene assembly."""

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
SCENE_FILE = REPO_ROOT / "examples" / "automated-factory-cell" / "scene.json"
S1_SCRIPTS = REPO_ROOT / "skills" / "procedural-3d-build" / "scripts"
S3_SCRIPTS = REPO_ROOT / "skills" / "asset-realtime-delivery" / "scripts"

from contracts.validators.validate_scene import validate_scene_data  # noqa: E402


def _load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, str(path))
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


assemble_mod = _load("bd_assemble", S1_SCRIPTS / "assemble_scene.py")
l2_mod = _load("bd_l2", S1_SCRIPTS / "l2_geometry_check.py")
vgb_mod = _load("bd_vgb", S3_SCRIPTS / "verify_glb_budget.py")

BLENDER_BIN = l2_mod.find_blender_binary()


class TestSceneContractValidator(unittest.TestCase):
    def setUp(self) -> None:
        self.scene_data = json.loads(SCENE_FILE.read_text(encoding="utf-8"))

    def test_automated_factory_cell_passes_l1_scene_gate(self) -> None:
        issues, stats = validate_scene_data(self.scene_data)
        self.assertEqual(issues, [], msg=issues)
        self.assertEqual(stats["unique_assets"], 2)
        self.assertEqual(stats["instances"], 5)
        self.assertEqual(stats["corridors"], 1)

    def test_corridor_intrusion_instance_collision_and_ungrounded_caught(self) -> None:
        # 1. Corridor intrusion (push robot_nw_01 into north AGV lane Y in [3.4, 5.4])
        bad_corr = copy.deepcopy(self.scene_data)
        bad_corr["placements"][0]["position"] = [-3.6, 3.6, 0.0]
        issues_c, _ = validate_scene_data(bad_corr)
        self.assertIn("CORRIDOR_INTRUSION", {i.code for i in issues_c})

        # 2. Instance-to-instance collision (overlap robot_nw_01 and robot_sw_02)
        bad_col = copy.deepcopy(self.scene_data)
        bad_col["placements"][1]["position"] = [-3.4, 1.4, 0.0]
        issues_col, _ = validate_scene_data(bad_col)
        self.assertIn("INSTANCE_COLLISION", {i.code for i in issues_col})

        # 3. Grounded equipment floating above floor
        bad_gnd = copy.deepcopy(self.scene_data)
        bad_gnd["placements"][0]["position"] = [-3.6, 1.6, 0.45]
        issues_g, _ = validate_scene_data(bad_gnd)
        self.assertIn("INSTANCE_NOT_GROUNDED", {i.code for i in issues_g})


@unittest.skipUnless(BLENDER_BIN is not None, "Headless Blender binary not available")
class TestInstancedSceneAssemblyHeadlessBlender(unittest.TestCase):
    def test_assemble_factory_cell_with_mesh_instancing_and_glb_export(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_glb = Path(tmp) / "factory_cell.glb"
            rep = assemble_mod.assemble_scene(
                SCENE_FILE,
                export_glb=out_glb,
                seed=42,
                blender_bin=BLENDER_BIN,
            )
            self.assertTrue(rep["ok"], msg=json.dumps(rep, indent=2))
            self.assertTrue(rep["teardown"]["workspace_cleaned"])
            self.assertEqual(rep["unique_assets_built"], 2)
            self.assertEqual(rep["instances_placed"], 5)
            # 4 robot arms (5 parts each = 20 objects sharing 5 meshes) + 1 jet engine (10 parts sharing 10 meshes)
            # Total: 30 mesh objects backed by ONLY 15 unique mesh datablocks -> reuse ratio == 2.0!
            self.assertEqual(rep["unique_mesh_datablocks"], 15)
            self.assertEqual(rep["total_mesh_objects"], 30)
            self.assertGreaterEqual(rep["instancing_reuse_ratio"], 2.0)

            # Parse exported GLB binary to verify instanced nodes and shared glTF mesh reuse
            self.assertTrue(out_glb.is_file())
            gltf, _ = vgb_mod.parse_glb(out_glb)
            node_names = {n.get("name") for n in gltf.get("nodes", [])}
            for iid in ("robot_nw_01", "robot_sw_02", "robot_ne_03", "robot_se_04", "center_turbofan_01"):
                self.assertIn(iid, node_names, msg=f"Missing scene instance node '{iid}' in GLB")
            # True glTF mesh reuse: 30 mesh nodes sharing <= 15 unique glTF meshes!
            self.assertLessEqual(len(gltf.get("meshes", [])), 15)


if __name__ == "__main__":
    unittest.main()
