"""Unit & headless Blender 5.3.1 Three.js GLB delivery tests for Skill 3 (asset-realtime-delivery)."""

from __future__ import annotations

import importlib.util
import json
import shutil
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
JET_ENGINE_DIR = REPO_ROOT / "examples" / "jet-engine"
BUILD_SCRIPTS = REPO_ROOT / "skills" / "procedural-3d-build" / "scripts"
DELIVER_SCRIPTS = REPO_ROOT / "skills" / "asset-realtime-delivery" / "scripts"


def _load_script(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, str(path))
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


pack_bundle = _load_script("b3_test_pack_bundle", BUILD_SCRIPTS / "pack_bundle.py")
export_glb_mod = _load_script("b3_test_export_glb", DELIVER_SCRIPTS / "blender_export_glb.py")
verify_glb_mod = _load_script("b3_test_verify_glb", DELIVER_SCRIPTS / "verify_glb_budget.py")

BLENDER_BIN = export_glb_mod.find_blender_binary()


def _make_png_header(width: int, height: int) -> bytes:
    sig = b"\x89PNG\r\n\x1a\n"
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return sig + struct.pack(">I", len(ihdr)) + b"IHDR" + ihdr + b"\x00\x00\x00\x00"


def _write_synthetic_glb(
    path: Path,
    parts_data: dict[str, Any],
    *,
    tris_per_part: int = 100,
    omit_nodes: set[str] | None = None,
    flatten_hierarchy: bool = False,
    embedded_png_dims: tuple[int, int] | None = None,
) -> None:
    """Build a valid glTF 2.0 binary (.glb) container for pure-Python verifier testing."""
    omit = omit_nodes or set()
    nodes: list[dict[str, Any]] = []
    meshes: list[dict[str, Any]] = []
    accessors: list[dict[str, Any]] = []
    roots: list[int] = []

    accessors.append({"type": "SCALAR", "componentType": 5125, "count": tris_per_part * 3})

    for sec in parts_data["sections"]:
        sid = sec["id"]
        part_indices: list[int] = []
        for part in sec["parts"]:
            pid = part["id"]
            if pid in omit:
                continue
            mesh_idx = len(meshes)
            meshes.append({"name": pid, "primitives": [{"mode": 4, "indices": 0, "attributes": {"POSITION": 0}}]})
            node_idx = len(nodes)
            nodes.append({"name": pid, "mesh": mesh_idx})
            part_indices.append(node_idx)

        if sid not in omit:
            sec_idx = len(nodes)
            if flatten_hierarchy:
                nodes.append({"name": sid})
                roots.append(sec_idx)
                roots.extend(part_indices)
            else:
                nodes.append({"name": sid, "children": part_indices})
                roots.append(sec_idx)
        else:
            roots.extend(part_indices)

    gltf: dict[str, Any] = {
        "asset": {"version": "2.0"},
        "scene": 0,
        "scenes": [{"nodes": roots}],
        "nodes": nodes,
        "meshes": meshes,
        "accessors": accessors,
    }

    bin_chunk = b""
    if embedded_png_dims is not None:
        png_bytes = _make_png_header(*embedded_png_dims)
        gltf["bufferViews"] = [{"buffer": 0, "byteOffset": 0, "byteLength": len(png_bytes)}]
        gltf["images"] = [{"name": "albedo", "mimeType": "image/png", "bufferView": 0}]
        bin_chunk = png_bytes + (b"\x00" * ((4 - (len(png_bytes) % 4)) % 4))

    json_bytes = json.dumps(gltf).encode("utf-8")
    json_padded = json_bytes + (b" " * ((4 - (len(json_bytes) % 4)) % 4))

    chunks = struct.pack("<II", len(json_padded), 0x4E4F534A) + json_padded
    if bin_chunk:
        chunks += struct.pack("<II", len(bin_chunk), 0x004E4942) + bin_chunk

    header = struct.pack("<4sII", b"glTF", 2, 12 + len(chunks))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(header + chunks)


def _base_delivery_spec(source_rel: str, source_sha: str, **overrides: Any) -> dict[str, Any]:
    spec: dict[str, Any] = {
        "schema_version": "1.0.0",
        "delivery_id": "jet_engine_threejs_v1",
        "source_ref": {
            "type": "build_bundle",
            "path": source_rel,
            "sha256": source_sha,
        },
        "parts_spec_path": "parts.json",
        "target": "threejs_glb",
        "budgets": {
            "max_triangles": 4000,
            "max_file_size_mb": 2.0,
            "max_draw_calls": 12,
            "max_texture_size": 1024,
        },
        "semantic_tree": {
            "preserve_section_nodes": True,
            "preserve_part_nodes": True,
            "required_node_ids": ["10_core", "20_frame", "bypass_shroud", "nozzle_petals_ring"],
        },
        "lod_levels": [
            {"level": 0, "ratio": 1.0, "max_triangles": 4000},
            {"level": 1, "ratio": 0.5, "max_triangles": 2500},
        ],
        "output_path": "out/jet_engine.glb",
    }
    spec.update(overrides)
    return spec


class TestVerifyGlbBudgetPure(unittest.TestCase):
    def setUp(self) -> None:
        self.parts_data = json.loads((JET_ENGINE_DIR / "parts.json").read_text(encoding="utf-8"))

    def test_valid_synthetic_glb_passes_all_checks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copy(JET_ENGINE_DIR / "parts.json", root / "parts.json")
            glb_path = root / "out" / "jet_engine.glb"
            _write_synthetic_glb(glb_path, self.parts_data, tris_per_part=200, embedded_png_dims=(512, 512))

            sf = root / "delivery-spec.json"
            sf.write_text(json.dumps(_base_delivery_spec("bundle.zip", "a" * 64)), encoding="utf-8")

            rep = verify_glb_mod.verify_glb_against_spec(sf)
            self.assertTrue(rep["ok"], msg=rep)
            self.assertEqual(rep["metrics"]["total_triangles"], 2000)
            self.assertEqual(rep["metrics"]["draw_calls"], 10)
            self.assertEqual(rep["metrics"]["max_texture_dimension"], 512)
            self.assertEqual(rep["semantic_tree"]["completeness_ratio"], 1.0)
            self.assertEqual(rep["semantic_tree"]["hierarchy_broken"], [])

    def test_budget_texture_and_semantic_tree_failures_caught(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copy(JET_ENGINE_DIR / "parts.json", root / "parts.json")
            glb_path = root / "out" / "jet_engine.glb"
            # Omit bypass_shroud, flatten hierarchy, exceed triangles (9 * 600 = 5400 > 4000), exceed texture (2048 > 1024)
            _write_synthetic_glb(
                glb_path,
                self.parts_data,
                tris_per_part=600,
                omit_nodes={"bypass_shroud"},
                flatten_hierarchy=True,
                embedded_png_dims=(2048, 2048),
            )
            sf = root / "delivery-spec.json"
            sf.write_text(json.dumps(_base_delivery_spec("bundle.zip", "a" * 64)), encoding="utf-8")

            rep = verify_glb_mod.verify_glb_against_spec(sf)
            self.assertFalse(rep["ok"])
            codes = {e["code"] for e in rep["errors"]}
            self.assertIn("TRIANGLE_BUDGET_EXCEEDED", codes)
            self.assertIn("TEXTURE_SIZE_EXCEEDED", codes)
            self.assertIn("MISSING_SEMANTIC_NODES", codes)
            self.assertIn("SEMANTIC_HIERARCHY_BROKEN", codes)
            self.assertIn("bypass_shroud", rep["semantic_tree"]["missing_nodes"])

    def test_corrupt_glb_header_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copy(JET_ENGINE_DIR / "parts.json", root / "parts.json")
            glb_path = root / "out" / "jet_engine.glb"
            glb_path.parent.mkdir(parents=True)
            glb_path.write_bytes(b"NOT_A_VALID_GLB_FILE_1234567890")
            sf = root / "delivery-spec.json"
            sf.write_text(json.dumps(_base_delivery_spec("bundle.zip", "a" * 64)), encoding="utf-8")

            rep = verify_glb_mod.verify_glb_against_spec(sf)
            self.assertFalse(rep["ok"])
            self.assertEqual(rep["errors"][0]["code"], "INVALID_GLB_HEADER")


class TestBlenderExportGlbPure(unittest.TestCase):
    def test_planned_target_and_sha_mismatch_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copy(JET_ENGINE_DIR / "parts.json", root / "parts.json")
            z = root / "jet.zip"
            pack_rep = pack_bundle.pack_project_bundle(JET_ENGINE_DIR, output_zip=z, bundle_id="jet_b3_pure")
            self.assertTrue(pack_rep["ok"])

            # 1. Planned target honestly rejected
            unity_spec = _base_delivery_spec("jet.zip", pack_rep["zip_sha256"], target="unity_fbx")
            uf = root / "unity.json"
            uf.write_text(json.dumps(unity_spec), encoding="utf-8")
            rep_u = export_glb_mod.export_glb(uf, dry_run=True)
            self.assertFalse(rep_u["ok"])
            self.assertEqual(rep_u["errors"][0]["code"], "TARGET_NOT_READY")

            # 2. Tampered source SHA256 rejected
            bad_spec = _base_delivery_spec("jet.zip", "0" * 64)
            bf = root / "bad.json"
            bf.write_text(json.dumps(bad_spec), encoding="utf-8")
            rep_b = export_glb_mod.export_glb(bf, dry_run=True)
            self.assertFalse(rep_b["ok"])
            self.assertEqual(rep_b["errors"][0]["code"], "SOURCE_SHA256_MISMATCH")

    def test_dry_run_validates_bundle_and_cleans_up_workspace(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copy(JET_ENGINE_DIR / "parts.json", root / "parts.json")
            z = root / "jet.zip"
            pack_rep = pack_bundle.pack_project_bundle(JET_ENGINE_DIR, output_zip=z, bundle_id="jet_b3_dry")
            self.assertTrue(pack_rep["ok"])

            sf = root / "delivery-spec.json"
            sf.write_text(json.dumps(_base_delivery_spec("jet.zip", pack_rep["zip_sha256"])), encoding="utf-8")

            rep = export_glb_mod.export_glb(sf, dry_run=True)
            self.assertTrue(rep["ok"], msg=rep)
            self.assertTrue(rep["teardown"]["executed"])
            self.assertTrue(rep["teardown"]["workspace_cleaned"])
            self.assertFalse(Path(rep["teardown"]["scratch_dir"]).exists())


@unittest.skipUnless(BLENDER_BIN is not None, "Headless Blender binary not available in this environment")
class TestHeadlessBlenderGlbEndToEnd(unittest.TestCase):
    def test_jet_engine_glb_export_decimation_lod_and_semantic_verification(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copy(JET_ENGINE_DIR / "parts.json", root / "parts.json")
            z = root / "jet.zip"
            pack_rep = pack_bundle.pack_project_bundle(JET_ENGINE_DIR, output_zip=z, bundle_id="jet_b3_e2e")
            self.assertTrue(pack_rep["ok"])

            sf = root / "delivery-spec.json"
            sf.write_text(json.dumps(_base_delivery_spec("jet.zip", pack_rep["zip_sha256"])), encoding="utf-8")

            exp_rep = export_glb_mod.export_glb(sf, blender_bin=BLENDER_BIN)
            self.assertTrue(exp_rep["ok"], msg=json.dumps(exp_rep, indent=2))
            self.assertTrue(exp_rep["export"]["decimation"]["decimation_applied"])
            self.assertTrue(exp_rep["teardown"]["workspace_cleaned"])
            self.assertFalse(Path(exp_rep["teardown"]["scratch_dir"]).exists())

            # 1. Verify primary LOD0 GLB
            ver0 = verify_glb_mod.verify_glb_against_spec(sf)
            self.assertTrue(ver0["ok"], msg=json.dumps(ver0, indent=2))
            self.assertLessEqual(ver0["metrics"]["total_triangles"], 4000)
            self.assertEqual(ver0["metrics"]["draw_calls"], 10)
            self.assertEqual(ver0["semantic_tree"]["expected_count"], 14)
            self.assertEqual(ver0["semantic_tree"]["completeness_ratio"], 1.0)
            self.assertEqual(ver0["semantic_tree"]["hierarchy_broken"], [])

            # 2. Verify sibling LOD1 GLB meets lower triangle cap while keeping 100% semantic nodes
            lod1_path = root / "out" / "jet_engine_lod1.glb"
            self.assertTrue(lod1_path.is_file())
            ver1 = verify_glb_mod.verify_glb_against_spec(sf, glb_override=lod1_path)
            self.assertTrue(ver1["ok"], msg=ver1)
            self.assertLessEqual(ver1["metrics"]["total_triangles"], 2500)
            self.assertEqual(ver1["semantic_tree"]["completeness_ratio"], 1.0)

            # 3. Negative budget check against the real exported GLB
            tight_spec = _base_delivery_spec("jet.zip", pack_rep["zip_sha256"])
            tight_spec["budgets"]["max_triangles"] = 500
            tight_spec["lod_levels"] = []
            tsf = root / "tight-spec.json"
            tsf.write_text(json.dumps(tight_spec), encoding="utf-8")
            ver_tight = verify_glb_mod.verify_glb_against_spec(tsf)
            self.assertFalse(ver_tight["ok"])
            self.assertIn("TRIANGLE_BUDGET_EXCEEDED", {e["code"] for e in ver_tight["errors"]})

    def test_section_only_semantic_merge_reduces_draw_calls(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copy(JET_ENGINE_DIR / "parts.json", root / "parts.json")
            z = root / "jet.zip"
            pack_rep = pack_bundle.pack_project_bundle(JET_ENGINE_DIR, output_zip=z, bundle_id="jet_b3_secmerge")
            self.assertTrue(pack_rep["ok"])

            spec = _base_delivery_spec(
                "jet.zip",
                pack_rep["zip_sha256"],
                semantic_tree={
                    "preserve_section_nodes": True,
                    "preserve_part_nodes": False,
                    "required_node_ids": ["10_core", "20_frame", "30_tubes", "40_nozzle"],
                },
                lod_levels=[],
            )
            spec["budgets"]["max_draw_calls"] = 5
            sf = root / "sec-merge-spec.json"
            sf.write_text(json.dumps(spec), encoding="utf-8")

            exp_rep = export_glb_mod.export_glb(sf, blender_bin=BLENDER_BIN)
            self.assertTrue(exp_rep["ok"], msg=exp_rep)
            ver = verify_glb_mod.verify_glb_against_spec(sf)
            self.assertTrue(ver["ok"], msg=ver)
            # 10_core has 2 materials (2 primitives) + 20_frame/30_tubes/40_nozzle (1 each) = 5 draw calls (down from 10)
            self.assertEqual(ver["metrics"]["draw_calls"], 5)
            self.assertEqual(ver["metrics"]["mesh_count"], 4)
            self.assertEqual(ver["semantic_tree"]["expected_count"], 4)
            self.assertEqual(ver["semantic_tree"]["completeness_ratio"], 1.0)

    def test_cycles_material_baking_embeds_textures_verified_by_glb_budget(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copy(JET_ENGINE_DIR / "parts.json", root / "parts.json")
            z = root / "jet.zip"
            pack_rep = pack_bundle.pack_project_bundle(JET_ENGINE_DIR, output_zip=z, bundle_id="jet_b6_bake")
            self.assertTrue(pack_rep["ok"])

            spec = _base_delivery_spec(
                "jet.zip",
                pack_rep["zip_sha256"],
                budgets={"max_triangles": 6500, "max_file_size_mb": 10.0, "max_draw_calls": 12, "max_texture_size": 256},
                lod_levels=[],
                material_baking={"enabled": True, "bake_maps": ["base_color", "roughness"]},
            )
            sf = root / "bake-spec.json"
            sf.write_text(json.dumps(spec), encoding="utf-8")

            exp_rep = export_glb_mod.export_glb(sf, blender_bin=BLENDER_BIN)
            self.assertTrue(exp_rep["ok"], msg=exp_rep)
            self.assertTrue(exp_rep["export"]["material_baking"]["enabled"])
            self.assertEqual(exp_rep["export"]["material_baking"]["objects_baked"], 10)

            ver = verify_glb_mod.verify_glb_against_spec(sf)
            self.assertTrue(ver["ok"], msg=ver)
            self.assertEqual(ver["metrics"]["max_texture_dimension"], 256)
            self.assertEqual(ver["semantic_tree"]["completeness_ratio"], 1.0)
            self.assertEqual(ver["semantic_tree"]["hierarchy_broken"], [])


if __name__ == "__main__":
    unittest.main()
