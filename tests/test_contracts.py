"""Positive and negative unit tests for all four L1 contract validators."""

from __future__ import annotations

import hashlib
import tempfile
import unittest
from pathlib import Path
from typing import Any

from contracts.validators.validate_bundle import validate_bundle_data
from contracts.validators.validate_delivery_spec import validate_delivery_spec_data
from contracts.validators.validate_parts import validate_parts_data
from contracts.validators.validate_render_job import validate_render_job_data


def _valid_parts() -> dict[str, Any]:
    return {
        "schema_version": "1.0.0",
        "project_id": "mini_thruster",
        "asset_class": "mechanical_assembly",
        "units": "meters",
        "coordinate_system": {
            "up_axis": "+Z",
            "forward_axis": "+X",
            "handedness": "right",
        },
        "global_bounds": {
            "shape": "aabb",
            "min": [-0.5, -0.5, -0.5],
            "max": [1.5, 0.5, 0.5],
        },
        "assumptions": ["Axisymmetric nozzle centered along +X."],
        "conflict_resolutions": [
            {
                "id": "cr_01",
                "views_in_conflict": ["side", "top"],
                "decision": "Use side view shroud length 0.60m",
                "rationale": "Matches flange mounting pitch",
            }
        ],
        "materials": [
            {
                "id": "ti_alloy",
                "name": "Brushed Titanium",
                "finish": "anodized_matte",
                "base_color_hex": "#8A929A",
                "metallic": 0.9,
                "roughness": 0.35,
            }
        ],
        "interfaces": [
            {
                "id": "iface_nozzle_mount",
                "position": [0.6, 0.0, 0.0],
                "normal": [1.0, 0.0, 0.0],
                "tolerance": 0.001,
            }
        ],
        "sections": [
            {
                "id": "10_core",
                "name": "Core Housing",
                "script_file": "sections/10_core.py",
                "envelope": {
                    "shape": "cylinder",
                    "axis": "X",
                    "center": [0.3, 0.0, 0.0],
                    "radius": 0.3,
                    "length": 0.6,
                },
                "parts": [
                    {
                        "id": "core_drum",
                        "name": "Core Drum",
                        "bounds": {
                            "shape": "cylinder",
                            "axis": "X",
                            "center": [0.3, 0.0, 0.0],
                            "radius": 0.25,
                            "length": 0.58,
                        },
                        "material_id": "ti_alloy",
                        "depends_on": [],
                        "interface_refs": ["iface_nozzle_mount"],
                        "clearance_min": 0.005,
                        "triangle_budget": 12000,
                    }
                ],
            },
            {
                "id": "20_nozzle",
                "name": "Exhaust Nozzle",
                "script_file": "sections/20_nozzle.py",
                "envelope": {
                    "shape": "cylinder",
                    "axis": "X",
                    "center": [0.9, 0.0, 0.0],
                    "radius": 0.3,
                    "length": 0.6,
                },
                "parts": [
                    {
                        "id": "nozzle_cone",
                        "name": "Nozzle Cone",
                        "bounds": {
                            "shape": "cylinder",
                            "axis": "X",
                            "center": [0.85, 0.0, 0.0],
                            "radius": 0.22,
                            "length": 0.48,
                        },
                        "material_id": "ti_alloy",
                        "depends_on": ["core_drum", "iface_nozzle_mount"],
                        "interface_refs": ["iface_nozzle_mount"],
                        "clearance_min": 0.005,
                        "triangle_budget": 18000,
                    }
                ],
            },
        ],
        "quality_gates": {
            "max_blind_rounds": 2,
            "max_subagent_calls": 40,
            "total_triangle_budget": 100000,
        },
    }


def _valid_render_job() -> dict[str, Any]:
    return {
        "schema_version": "1.0.0",
        "job_id": "render_mini_thruster_turntable",
        "bundle_ref": {
            "path": "dist/mini_thruster_bundle.zip",
            "sha256": "a" * 64,
        },
        "adapter": "local",
        "render_config": {
            "renderer": "cycles",
            "width": 1920,
            "height": 1080,
            "samples": 64,
            "output_format": "PNG",
            "frame_start": 1,
            "frame_end": 24,
            "frame_step": 1,
        },
        "sharding": {
            "strategy": "single_node",
            "max_workers": 1,
        },
        "safety": {
            "budget_currency": "NONE",
            "budget_cap": 0,
            "max_wall_time_minutes": 30,
            "auto_teardown": True,
            "retry_limit": 1,
        },
        "output_dir": "renders/mini_thruster",
    }


def _valid_delivery_spec() -> dict[str, Any]:
    return {
        "schema_version": "1.0.0",
        "delivery_id": "web_mini_thruster_v1",
        "source_ref": {
            "type": "build_bundle",
            "path": "dist/mini_thruster_bundle.zip",
            "sha256": "b" * 64,
        },
        "parts_spec_path": "examples/mini-thruster/parts.json",
        "target": "threejs_glb",
        "budgets": {
            "max_triangles": 50000,
            "max_file_size_mb": 10.0,
            "max_draw_calls": 32,
            "max_texture_size": 2048,
        },
        "semantic_tree": {
            "preserve_section_nodes": True,
            "preserve_part_nodes": True,
            "required_node_ids": ["10_core", "core_drum", "nozzle_cone"],
        },
        "lod_levels": [
            {"level": 0, "ratio": 1.0, "max_triangles": 50000},
            {"level": 1, "ratio": 0.5, "max_triangles": 25000},
        ],
        "material_baking": {
            "enabled": True,
            "bake_maps": ["base_color", "roughness", "metallic"],
        },
        "output_path": "dist/mini_thruster.glb",
    }


class TestPartsValidator(unittest.TestCase):
    def test_valid_parts_passes(self) -> None:
        issues, stats = validate_parts_data(_valid_parts())
        self.assertEqual(issues, [])
        self.assertEqual(stats["parts"], 2)
        self.assertEqual(stats["pairwise_checks"], 1)

    def test_organic_asset_class_rejected(self) -> None:
        data = _valid_parts()
        data["asset_class"] = "organic_character"
        issues, _ = validate_parts_data(data)
        codes = {i.code for i in issues}
        self.assertIn("OUT_OF_SCOPE_ASSET_CLASS", codes)

    def test_part_exceeding_envelope_rejected(self) -> None:
        data = _valid_parts()
        data["sections"][0]["parts"][0]["bounds"]["radius"] = 0.45
        issues, _ = validate_parts_data(data)
        self.assertIn("PART_OUT_OF_ENVELOPE", {i.code for i in issues})

    def test_static_collision_rejected_unless_allowed(self) -> None:
        data = _valid_parts()
        # Move nozzle_cone into core_drum (core_drum ends at x=0.59, nozzle starts at 0.50)
        data["sections"][1]["envelope"]["center"] = [0.75, 0.0, 0.0]
        data["sections"][1]["parts"][0]["bounds"]["center"] = [0.70, 0.0, 0.0]
        issues, _ = validate_parts_data(data)
        self.assertIn("PART_COLLISION", {i.code for i in issues})

        # Explicitly declare allowed_overlaps -> collision cleared
        data["sections"][1]["parts"][0]["allowed_overlaps"] = ["core_drum"]
        issues_allowed, _ = validate_parts_data(data)
        self.assertEqual(issues_allowed, [])

    def test_clearance_violation_rejected(self) -> None:
        data = _valid_parts()
        # core_drum x_max = 0.59; place nozzle_cone x_min = 0.591 (gap 0.001 < required 0.005)
        data["sections"][1]["parts"][0]["bounds"]["center"] = [0.831, 0.0, 0.0]
        issues, _ = validate_parts_data(data)
        self.assertIn("CLEARANCE_VIOLATION", {i.code for i in issues})

    def test_dag_cycle_rejected(self) -> None:
        data = _valid_parts()
        data["sections"][0]["parts"][0]["depends_on"] = ["nozzle_cone"]
        issues, _ = validate_parts_data(data)
        self.assertIn("DAG_CYCLE", {i.code for i in issues})

    def test_triangle_budget_exceeded_rejected(self) -> None:
        data = _valid_parts()
        data["quality_gates"]["total_triangle_budget"] = 20000
        issues, _ = validate_parts_data(data)
        self.assertIn("TRIANGLE_BUDGET_EXCEEDED", {i.code for i in issues})


class TestBundleValidator(unittest.TestCase):
    def _write_sample_bundle(self, root: Path, script_text: str) -> dict[str, Any]:
        build_py = root / "build.py"
        parts_json = root / "parts.json"
        build_py.write_text(script_text, encoding="utf-8")
        parts_json.write_text('{"ok": true}\n', encoding="utf-8")

        b_bytes = build_py.read_bytes()
        p_bytes = parts_json.read_bytes()
        b_sha = hashlib.sha256(b_bytes).hexdigest()
        p_sha = hashlib.sha256(p_bytes).hexdigest()
        return {
            "schema_version": "1.0.0",
            "bundle_id": "mini_thruster_b1",
            "project_id": "mini_thruster",
            "parts_spec_path": "parts.json",
            "parts_spec_sha256": p_sha,
            "engine": {"name": "blender", "version_range": ">=4.2,<6.0"},
            "entrypoint": "build.py",
            "deterministic_seed": 42,
            "files": [
                {"path": "build.py", "sha256": b_sha, "size_bytes": len(b_bytes)},
                {"path": "parts.json", "sha256": p_sha, "size_bytes": len(p_bytes)},
            ],
            "total_size_bytes": len(b_bytes) + len(p_bytes),
            "max_bundle_size_bytes": 1048576,
        }

    def test_valid_bundle_on_disk_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = self._write_sample_bundle(root, "from pathlib import Path\nROOT = Path(__file__).parent\n")
            issues, stats = validate_bundle_data(manifest, bundle_root=root)
            self.assertEqual(issues, [])
            self.assertEqual(stats["disk_checked_files"], 2)

    def test_host_absolute_path_leak_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = self._write_sample_bundle(root, 'BAD = r"D:\\codex workspace\\secret\\asset.blend"\n')
            issues, _ = validate_bundle_data(manifest, bundle_root=root)
            self.assertIn("ABSOLUTE_PATH_LEAK", {i.code for i in issues})

    def test_tampered_file_hash_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = self._write_sample_bundle(root, "print('clean')\n")
            (root / "build.py").write_text("print('tampered')\n", encoding="utf-8")
            issues, _ = validate_bundle_data(manifest, bundle_root=root)
            self.assertIn("BUNDLE_FILE_SHA_MISMATCH", {i.code for i in issues})


class TestRenderJobValidator(unittest.TestCase):
    def test_valid_local_and_cloud_jobs_pass(self) -> None:
        issues_local, stats = validate_render_job_data(_valid_render_job())
        self.assertEqual(issues_local, [])
        self.assertEqual(stats["total_frames"], 24)

        cloud = _valid_render_job()
        cloud["adapter"] = "higgsfield"
        cloud["sharding"] = {"strategy": "frame_range", "max_workers": 4}
        cloud["safety"]["budget_currency"] = "CREDITS"
        cloud["safety"]["budget_cap"] = 500
        issues_cloud, _ = validate_render_job_data(cloud)
        self.assertEqual(issues_cloud, [])

    def test_missing_auto_teardown_rejected(self) -> None:
        job = _valid_render_job()
        job["safety"]["auto_teardown"] = False
        issues, _ = validate_render_job_data(job)
        self.assertIn("AUTO_TEARDOWN_REQUIRED", {i.code for i in issues})

    def test_cloud_without_budget_cap_rejected(self) -> None:
        job = _valid_render_job()
        job["adapter"] = "modal"
        issues, _ = validate_render_job_data(job)
        self.assertIn("CLOUD_BUDGET_CAP_REQUIRED", {i.code for i in issues})

    def test_invalid_frame_range_and_sharding_conflict(self) -> None:
        job = _valid_render_job()
        job["render_config"]["frame_start"] = 30
        job["render_config"]["frame_end"] = 10
        job["sharding"]["max_workers"] = 4
        issues, _ = validate_render_job_data(job)
        codes = {i.code for i in issues}
        self.assertIn("INVALID_FRAME_RANGE", codes)
        self.assertIn("SHARDING_CONFLICT", codes)


class TestDeliverySpecValidator(unittest.TestCase):
    def test_valid_delivery_spec_and_parts_crosscheck_pass(self) -> None:
        issues, _ = validate_delivery_spec_data(_valid_delivery_spec(), parts_data=_valid_parts())
        self.assertEqual(issues, [])

    def test_unknown_semantic_node_rejected(self) -> None:
        spec = _valid_delivery_spec()
        spec["semantic_tree"]["required_node_ids"].append("ghost_part")
        issues, _ = validate_delivery_spec_data(spec, parts_data=_valid_parts())
        self.assertIn("UNKNOWN_SEMANTIC_NODE", {i.code for i in issues})

    def test_bad_lod_and_empty_bake_maps_rejected(self) -> None:
        spec = _valid_delivery_spec()
        spec["lod_levels"][1]["ratio"] = 1.0
        spec["lod_levels"][1]["max_triangles"] = 60000
        spec["material_baking"]["bake_maps"] = []
        issues, _ = validate_delivery_spec_data(spec)
        codes = {i.code for i in issues}
        self.assertIn("LOD_RATIO_NOT_DESCENDING", codes)
        self.assertIn("LOD_EXCEEDS_BUDGET", codes)
        self.assertIn("EMPTY_BAKE_MAPS", codes)


if __name__ == "__main__":
    unittest.main()
