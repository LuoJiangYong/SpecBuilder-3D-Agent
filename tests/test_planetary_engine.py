"""Tests for the Planetary Engine (Sulawesi 03) flagship benchmark suite.

Covers:
  - L1 contract & heavy-machinery load-path validation for:
      * examples/planetary-engine/parts.json (4 sections, 23 parts, 2 articulations)
      * examples/cn373-ore-hauler/parts.json (3 sections, 8 parts, 1 articulation)
      * examples/permafrost-relay-pylon/parts.json (2 sections, 4 parts)
  - Batch D multi-asset L1 scene contract validation for:
      * examples/planetary-engine-base/scene.json (3 unique assets, 13 instances, 2 corridors)
  - Deterministic build_bundle packaging & zero-absolute-path leak verification
  - Headless Blender L2 geometry, interface, kinematic articulation sweep & instanced base scene assembly
"""

from __future__ import annotations

import importlib.util
import json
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
vgb_mod = _load("pe_vgb", S3_SCRIPTS / "verify_glb_budget.py")

BLENDER_BIN = l2_mod.find_blender_binary()


class TestPlanetaryEngineContracts(unittest.TestCase):
    def test_sulawesi03_passes_l1_and_heavy_machinery_load_path(self) -> None:
        data = json.loads((ENGINE_DIR / "parts.json").read_text(encoding="utf-8"))
        issues, stats = validate_parts_data(data)
        self.assertEqual(issues, [], msg=issues)
        self.assertEqual(stats["sections"], 4)
        self.assertEqual(stats["parts"], 26)
        self.assertEqual(len(data.get("interfaces", [])), 12)
        self.assertEqual(len(data.get("articulations", [])), 4)

    def test_cn373_ore_hauler_passes_l1_and_load_path(self) -> None:
        data = json.loads((HAULER_DIR / "parts.json").read_text(encoding="utf-8"))
        issues, stats = validate_parts_data(data)
        self.assertEqual(issues, [], msg=issues)
        self.assertEqual(stats["sections"], 3)
        self.assertEqual(stats["parts"], 12)
        self.assertEqual(len(data.get("articulations", [])), 3)

    def test_permafrost_relay_pylon_passes_l1_and_load_path(self) -> None:
        data = json.loads((PYLON_DIR / "parts.json").read_text(encoding="utf-8"))
        issues, stats = validate_parts_data(data)
        self.assertEqual(issues, [], msg=issues)
        self.assertEqual(stats["sections"], 2)
        self.assertEqual(stats["parts"], 4)

    def test_ueg_command_crawler_passes_l1_and_load_path(self) -> None:
        data = json.loads((CRAWLER_DIR / "parts.json").read_text(encoding="utf-8"))
        issues, stats = validate_parts_data(data)
        self.assertEqual(issues, [], msg=issues)
        self.assertEqual(stats["sections"], 3)
        self.assertEqual(stats["parts"], 8)
        self.assertEqual(len(data.get("articulations", [])), 2)

    def test_planetary_engine_base_scene_passes_l1_scene_gate(self) -> None:
        data = json.loads(BASE_SCENE_FILE.read_text(encoding="utf-8"))
        issues, stats = validate_scene_data(data)
        self.assertEqual(issues, [], msg=issues)
        self.assertEqual(stats["unique_assets"], 4)
        self.assertEqual(stats["instances"], 16)
        self.assertEqual(stats["corridors"], 2)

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
