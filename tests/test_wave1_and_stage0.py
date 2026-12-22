"""Unit & headless Blender 5.3.1 tests for Batch 5 (Wave 1 + Stage 0 visual/blueprint route)."""

from __future__ import annotations

import importlib.util
import json
import shutil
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


def _load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, str(path))
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


blueprint_mod = _load("w1_blueprint", S1_SCRIPTS / "render_blueprint_svg.py")
pack_mod = _load("w1_pack", S1_SCRIPTS / "pack_bundle.py")
l2_mod = _load("w1_l2", S1_SCRIPTS / "l2_geometry_check.py")
preview_mod = _load("w1_preview", S1_SCRIPTS / "render_preview.py")
blind_mod = _load("w1_blind", S1_SCRIPTS / "make_blind_sheet.py")
init_rj_mod = _load("w1_init_rj", S2_SCRIPTS / "init_render_job.py")
local_runner_mod = _load("w1_local_runner", S2_SCRIPTS / "local_runner.py")
init_ds_mod = _load("w1_init_ds", S3_SCRIPTS / "init_delivery_spec.py")
export_glb_mod = _load("w1_export_glb", S3_SCRIPTS / "blender_export_glb.py")

BLENDER_BIN = l2_mod.find_blender_binary()


class TestStage0BlueprintSvgAndPackHygiene(unittest.TestCase):
    def test_render_blueprint_svg_from_jet_engine_parts(self) -> None:
        parts_data = json.loads((JET_ENGINE_DIR / "parts.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as tmp:
            out_svg = Path(tmp) / "jet_blueprint.svg"
            rep = blueprint_mod.render_blueprint_svg(parts_data, output_svg=out_svg)
            self.assertTrue(rep["ok"], msg=rep)
            self.assertTrue(out_svg.is_file())
            text = out_svg.read_text(encoding="utf-8")
            self.assertIn("<svg", text)
            self.assertIn("SIDE ELEVATION (ORTHOGRAPHIC)", text)
            self.assertIn("FRONT ELEVATION (ORTHOGRAPHIC)", text)
            self.assertIn("TOP PLAN VIEW (ORTHOGRAPHIC)", text)
            self.assertIn("iface_core_to_nozzle", text)
            self.assertIn("cr_shroud_radius", text)

    def test_pack_bundle_excludes_stage0_reference_and_review_dirs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            proj = root / "proj"
            shutil.copytree(JET_ENGINE_DIR, proj)
            # Drop files inside excluded Stage 0 & L3 directories
            for folder in ("concepts", "views", "refs", "review", "blueprints"):
                d = proj / folder
                d.mkdir()
                (d / "notes.md").write_text("local reference only\n", encoding="utf-8")
                (d / "meta.json").write_text('{"secret_key": "none"}\n', encoding="utf-8")

            out_zip = root / "clean.zip"
            out_man = root / "manifest.json"
            rep = pack_mod.pack_project_bundle(proj, output_zip=out_zip, output_manifest=out_man, bundle_id="hygiene_v1")
            self.assertTrue(rep["ok"], msg=rep)
            manifest = json.loads(out_man.read_text(encoding="utf-8"))
            paths = {f["path"] for f in manifest["files"]}
            for folder in ("concepts", "views", "refs", "review", "blueprints"):
                self.assertFalse(any(p.startswith(f"{folder}/") for p in paths), msg=f"Leaked {folder} into bundle!")


class TestMakeBlindSheetPure(unittest.TestCase):
    def test_side_by_side_ab_sheet_and_key_leak_guard(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cand = root / "ours_front.png"
            ref = root / "ref_front.png"
            # Generate two real 64x48 RGB PNGs via pure stdlib encoder
            blind_mod.write_png_rgb(cand, 64, 48, bytearray([40, 120, 200] * (64 * 48)))
            blind_mod.write_png_rgb(ref, 64, 48, bytearray([200, 100, 50] * (64 * 48)))

            # 1. Key inside out_dir must be strictly rejected
            rep_leak = blind_mod.build_blind_sheets(
                candidate_images=[cand],
                reference_images=[ref],
                out_dir=root / "blind",
                key_out=root / "blind" / "key.json",
            )
            self.assertFalse(rep_leak["ok"])
            self.assertEqual(rep_leak["errors"][0]["code"], "KEY_LEAK_PATH")

            # 2. Key outside out_dir succeeds and creates valid 134x48 stitched PNG
            key_path = root / "keys" / "r1_key.json"
            rep_ok = blind_mod.build_blind_sheets(
                candidate_images=[cand],
                reference_images=[ref],
                out_dir=root / "blind",
                key_out=key_path,
                round_name="r1",
                seed=7,
            )
            self.assertTrue(rep_ok["ok"], msg=rep_ok)
            self.assertEqual(rep_ok["sheets"][0]["dimensions"], [134, 48])
            sheet_file = Path(rep_ok["sheets"][0]["path"])
            w, h, _ = blind_mod.read_png_rgb(sheet_file)
            self.assertEqual((w, h), (134, 48))
            key_data = json.loads(key_path.read_text(encoding="utf-8"))
            self.assertIn(key_data["entries"][0]["candidate_side"], {"A", "B"})

    def test_solo_mode_sanitizes_filenames(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cand = root / "ours_secret_name.png"
            blind_mod.write_png_rgb(cand, 32, 32, bytearray([90, 90, 90] * (32 * 32)))
            rep = blind_mod.build_blind_sheets(
                candidate_images=[cand],
                reference_images=None,
                out_dir=root / "solo",
                key_out=root / "solo_key.json",
                round_name="r2",
            )
            self.assertTrue(rep["ok"], msg=rep)
            self.assertEqual(rep["sheets"][0]["sheet"], "r2_view_01.png")


class TestContractInitializers(unittest.TestCase):
    def test_init_render_job_and_delivery_spec_roundtrip_dry_run(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            z = root / "jet.zip"
            pack_rep = pack_mod.pack_project_bundle(JET_ENGINE_DIR, output_zip=z, bundle_id="init_test_v1")
            self.assertTrue(pack_rep["ok"])

            # 1. init_render_job -> local_runner --dry-run
            rj_path = root / "render-job.json"
            rj_rep = init_rj_mod.init_render_job(
                bundle_zip=z,
                output_job_file=rj_path,
                job_id="auto_init_render",
                preset="smoke",
                frame_start=1,
                frame_end=2,
                max_workers=2,
            )
            self.assertTrue(rj_rep["ok"], msg=rj_rep)
            dry_r = local_runner_mod.run_local_render(rj_path, dry_run=True)
            self.assertTrue(dry_r["ok"], msg=dry_r)
            self.assertTrue(dry_r["teardown"]["workspace_cleaned"])

            # 2. init_delivery_spec (reading parts.json directly from zip!) -> blender_export_glb --dry-run
            ds_path = root / "delivery-spec.json"
            ds_rep = init_ds_mod.init_delivery_spec(
                source_path=z,
                output_spec_file=ds_path,
                delivery_id="auto_init_glb",
                preset="mobile",
                max_triangles=4000,
                with_lods=True,
            )
            self.assertTrue(ds_rep["ok"], msg=ds_rep)
            self.assertEqual(ds_rep["required_node_count"], 14)
            dry_d = export_glb_mod.export_glb(ds_path, dry_run=True)
            self.assertTrue(dry_d["ok"], msg=dry_d)
            self.assertTrue(dry_d["teardown"]["workspace_cleaned"])


@unittest.skipUnless(BLENDER_BIN is not None, "Headless Blender binary not available in this environment")
class TestWave1HeadlessBlender(unittest.TestCase):
    def test_l2_floating_check_reports_exact_gaps(self) -> None:
        # Jet-engine v2 has precision 0.001-0.002 m mechanical mates: passes strict 0.004 m floating gate!
        rep_ok = l2_mod.run_l2_check(
            JET_ENGINE_DIR,
            check_floating=True,
            floating_tolerance=0.004,
            blender_bin=BLENDER_BIN,
        )
        self.assertTrue(rep_ok["ok"], msg=rep_ok)
        self.assertEqual(rep_ok["stats"]["floating_parts_count"], 0)
        self.assertLessEqual(rep_ok["parts"]["upper_mount_pylon"]["nearest_neighbor"]["gap"], 0.002)

        # Negative test: detach upper_mount_pylon saddle feet in a temp copy -> must trigger L2_FLOATING_PART
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "floating_jet"
            shutil.copytree(JET_ENGINE_DIR, proj)
            frame_py = proj / "sections" / "s20_frame.py"
            src = frame_py.read_text(encoding="utf-8")
            mutated = src.replace("for x_foot in (-0.20, 0.0, 0.20):\n        kit.add_box(bm, center=(x_foot, 0.0, 0.346), size=(0.056, 0.08, 0.020))", "pass")
            self.assertNotEqual(src, mutated)
            frame_py.write_text(mutated, encoding="utf-8")

            rep_float = l2_mod.run_l2_check(
                proj,
                check_floating=True,
                floating_tolerance=0.004,
                blender_bin=BLENDER_BIN,
            )
            self.assertFalse(rep_float["ok"])
            float_issues = [i for i in rep_float["issues"] if i["code"] == "L2_FLOATING_PART"]
            self.assertTrue(any(i["part_id"] == "upper_mount_pylon" for i in float_issues), msg=rep_float)

    def test_render_preview_and_real_blender_blind_sheet(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p_clay = preview_mod.render_previews(
                JET_ENGINE_DIR,
                output_dir=root / "clay",
                views=["q_front"],
                res=192,
                samples=4,
                clay=True,
                blender_bin=BLENDER_BIN,
            )
            self.assertTrue(p_clay["ok"], msg=p_clay)
            p_sec = preview_mod.render_previews(
                JET_ENGINE_DIR,
                output_dir=root / "sec",
                views=["q_front"],
                res=192,
                samples=4,
                colors="section",
                blender_bin=BLENDER_BIN,
            )
            self.assertTrue(p_sec["ok"], msg=p_sec)

            sheet_rep = blind_mod.build_blind_sheets(
                candidate_images=[root / "clay" / "q_front.png"],
                reference_images=[root / "sec" / "q_front.png"],
                out_dir=root / "blind_out",
                key_out=root / "keys" / "key.json",
                round_name="round1",
                seed=42,
            )
            self.assertTrue(sheet_rep["ok"], msg=sheet_rep)
            self.assertEqual(sheet_rep["sheets"][0]["dimensions"], [390, 192])


if __name__ == "__main__":
    unittest.main()
