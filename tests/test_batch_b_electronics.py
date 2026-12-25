"""Tests for Batch B: parts.schema v1.1 (OBB, optics, arrays, articulations), electronics profile & smartphone E2E."""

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
PHONE_DIR = REPO_ROOT / "examples" / "smartphone-flagship"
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


l2_mod = _load("bb_l2", S1_SCRIPTS / "l2_geometry_check.py")
pack_mod = _load("bb_pack", S1_SCRIPTS / "pack_bundle.py")
bp_mod = _load("bb_bp", S1_SCRIPTS / "render_blueprint_svg.py")
init_ds_mod = _load("bb_init_ds", S3_SCRIPTS / "init_delivery_spec.py")
export_glb_mod = _load("bb_export_glb", S3_SCRIPTS / "blender_export_glb.py")
verify_glb_mod = _load("bb_verify_glb", S3_SCRIPTS / "verify_glb_budget.py")

BLENDER_BIN = l2_mod.find_blender_binary()


class TestPartsContractV11Extensions(unittest.TestCase):
    def setUp(self) -> None:
        self.phone_data = json.loads((PHONE_DIR / "parts.json").read_text(encoding="utf-8"))

    def test_smartphone_v11_contract_passes_l1_and_blueprint(self) -> None:
        issues, stats = validate_parts_data(self.phone_data)
        self.assertEqual(issues, [], msg=issues)
        self.assertEqual(stats["sections"], 3)
        self.assertEqual(stats["parts"], 6)
        self.assertEqual(stats["interfaces"], 3)

        with tempfile.TemporaryDirectory() as tmp:
            svg_path = Path(tmp) / "phone_bp.svg"
            bp_rep = bp_mod.render_blueprint_svg(self.phone_data, output_svg=svg_path)
            self.assertTrue(bp_rep["ok"], msg=bp_rep)
            self.assertTrue(svg_path.is_file())

    def test_obb_bounds_optics_and_articulation_validation(self) -> None:
        # 1. Valid OBB part inside envelope passes
        obb_spec = copy.deepcopy(self.phone_data)
        obb_spec["sections"][2]["parts"][0]["bounds"] = {
            "shape": "obb",
            "center": [-14.0, 48.0, -5.4],
            "half_extents": [10.0, 10.0, 0.8],
            "rotation_euler_deg": [0.0, 0.0, 15.0],
        }
        issues_ok, _ = validate_parts_data(obb_spec)
        self.assertEqual(issues_ok, [], msg=issues_ok)

        # 2. Out-of-range articulation check state rejected
        bad_art = copy.deepcopy(self.phone_data)
        bad_art["articulations"][0]["check_states"] = [0.0, 120.0]
        issues_art, _ = validate_parts_data(bad_art)
        self.assertIn("ARTICULATION_STATE_OUT_OF_RANGE", {i.code for i in issues_art})

        # 3. Unknown interface owner_part_id rejected
        bad_iface = copy.deepcopy(self.phone_data)
        bad_iface["interfaces"][0]["owner_part_id"] = "nonexistent_part"
        issues_if, _ = validate_parts_data(bad_iface)
        self.assertIn("UNKNOWN_PART_REF", {i.code for i in issues_if})

        # 4. Out-of-range optical IOR rejected
        bad_opt = copy.deepcopy(self.phone_data)
        bad_opt["materials"][3]["ior"] = 9.5
        issues_opt, _ = validate_parts_data(bad_opt)
        self.assertIn("OUT_OF_RANGE", {i.code for i in issues_opt})


@unittest.skipUnless(BLENDER_BIN is not None, "Headless Blender binary not available")
class TestSmartphoneFlagshipHeadlessBlenderE2E(unittest.TestCase):
    def test_smartphone_l2_pack_and_optical_glb_delivery_chain(self) -> None:
        # 1. L2 full geometry + millimeter floating + interface mating check
        l2_rep = l2_mod.run_l2_check(
            PHONE_DIR,
            seed=42,
            check_floating=True,
            floating_tolerance=0.40,
            check_interfaces=True,
            blender_bin=BLENDER_BIN,
        )
        self.assertTrue(l2_rep["ok"], msg=json.dumps(l2_rep, indent=2))
        self.assertEqual(l2_rep["stats"]["parts_checked"], 6)
        self.assertEqual(l2_rep["stats"]["floating_parts_count"], 0)
        self.assertLessEqual(l2_rep["interfaces"]["iface_frame_to_glass"]["measured_min_gap"], 0.25)
        self.assertLessEqual(l2_rep["interfaces"]["iface_back_to_camera"]["measured_min_gap"], 0.25)

        # 2. Pack portable KB-sized bundle -> Skill 3 GLB export -> binary verify with optical extensions
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            z = root / "smartphone_bundle.zip"
            p_rep = pack_mod.pack_project_bundle(PHONE_DIR, output_zip=z, bundle_id="smartphone_v1")
            self.assertTrue(p_rep["ok"], msg=p_rep)
            self.assertLess(p_rep["zip_size_bytes"], 32 * 1024)

            ds_path = root / "delivery-spec.json"
            ds_rep = init_ds_mod.init_delivery_spec(
                source_path=z,
                output_spec_file=ds_path,
                delivery_id="smartphone_web_glb",
                preset="desktop",
                max_triangles=16000,
                with_lods=False,
            )
            self.assertTrue(ds_rep["ok"], msg=ds_rep)

            exp_rep = export_glb_mod.export_glb(ds_path, blender_bin=BLENDER_BIN)
            self.assertTrue(exp_rep["ok"], msg=exp_rep)
            self.assertTrue(exp_rep["teardown"]["workspace_cleaned"])

            ver_rep = verify_glb_mod.verify_glb_against_spec(
                ds_path,
                parts_override=PHONE_DIR / "parts.json",
            )
            self.assertTrue(ver_rep["ok"], msg=ver_rep)
            self.assertEqual(ver_rep["semantic_tree"]["completeness_ratio"], 1.0)
            self.assertEqual(ver_rep["semantic_tree"]["expected_count"], 9)
            # Confirm Blender glTF exported optical glass / clearcoat extensions
            exts = set(ver_rep["metrics"]["extensions_used"])
            self.assertTrue(
                "KHR_materials_transmission" in exts or "KHR_materials_clearcoat" in exts,
                msg=f"Expected optical glTF extensions in {exts}",
            )


if __name__ == "__main__":
    unittest.main()
