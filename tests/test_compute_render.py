"""Unit & headless Blender 5.3.1 sharded render tests for Skill 2 (compute-render)."""

from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import struct
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
JET_ENGINE_DIR = REPO_ROOT / "examples" / "jet-engine"
BUILD_SCRIPTS = REPO_ROOT / "skills" / "procedural-3d-build" / "scripts"
RENDER_SCRIPTS = REPO_ROOT / "skills" / "compute-render" / "scripts"


def _load_script(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, str(path))
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


pack_bundle = _load_script("b2_test_pack_bundle", BUILD_SCRIPTS / "pack_bundle.py")
shard_planner = _load_script("b2_test_shard_planner", RENDER_SCRIPTS / "shard_planner.py")
local_runner = _load_script("b2_test_local_runner", RENDER_SCRIPTS / "local_runner.py")
modal_runner = _load_script("b2_test_modal_runner", RENDER_SCRIPTS / "modal_runner.py")
collect_frames = _load_script("b2_test_collect_frames", RENDER_SCRIPTS / "collect_frames.py")
assemble_video = _load_script("b2_test_assemble_video", RENDER_SCRIPTS / "assemble_video.py")

BLENDER_BIN = local_runner.find_blender_binary()


def _make_minimal_png(width: int, height: int) -> bytes:
    """Create a synthetic PNG header + IHDR chunk sufficient for header/dimension tests."""
    sig = b"\x89PNG\r\n\x1a\n"
    ihdr_data = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    ihdr_chunk = struct.pack(">I", len(ihdr_data)) + b"IHDR" + ihdr_data + b"\x00\x00\x00\x00"
    iend_chunk = struct.pack(">I", 0) + b"IEND" + b"\x00\x00\x00\x00"
    return sig + ihdr_chunk + iend_chunk


def _base_local_job(bundle_rel: str, bundle_sha: str, **overrides: Any) -> dict[str, Any]:
    job: dict[str, Any] = {
        "schema_version": "1.0.0",
        "job_id": "jet_engine_render_test",
        "bundle_ref": {
            "path": bundle_rel,
            "sha256": bundle_sha,
        },
        "adapter": "local",
        "render_config": {
            "renderer": "cycles",
            "width": 320,
            "height": 180,
            "samples": 4,
            "output_format": "PNG",
            "frame_start": 1,
            "frame_end": 4,
            "frame_step": 1,
        },
        "sharding": {
            "strategy": "frame_range",
            "max_workers": 2,
        },
        "safety": {
            "budget_currency": "NONE",
            "budget_cap": 0,
            "max_wall_time_minutes": 10,
            "auto_teardown": True,
            "retry_limit": 1,
        },
        "output_dir": "frames",
    }
    job.update(overrides)
    return job


class TestShardPlanner(unittest.TestCase):
    def test_frame_range_balanced_sharding_and_step(self) -> None:
        job = _base_local_job("bundle.zip", "a" * 64)
        job["render_config"]["frame_start"] = 1
        job["render_config"]["frame_end"] = 10
        job["render_config"]["frame_step"] = 2  # frames: 1, 3, 5, 7, 9 (5 frames)
        job["sharding"]["max_workers"] = 3

        plan = shard_planner.plan_shards(job)
        self.assertTrue(plan["ok"], msg=plan)
        self.assertEqual(plan["all_frames"], [1, 3, 5, 7, 9])
        self.assertEqual(plan["shard_count"], 3)
        self.assertEqual([s["frames"] for s in plan["shards"]], [[1, 3], [5, 7], [9]])

    def test_single_node_and_skip_existing_resume(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "frames"
            out_dir.mkdir()
            (out_dir / "frame_0001.png").write_bytes(_make_minimal_png(320, 180))
            (out_dir / "frame_0002.png").write_bytes(_make_minimal_png(320, 180))

            job = _base_local_job("bundle.zip", "a" * 64)
            job["sharding"] = {"strategy": "single_node", "max_workers": 1}

            plan = shard_planner.plan_shards(job, skip_existing_dir=out_dir)
            self.assertTrue(plan["ok"])
            self.assertEqual(plan["skipped_frames"], [1, 2])
            self.assertEqual(plan["pending_frames"], [3, 4])
            self.assertEqual(plan["shard_count"], 1)
            self.assertEqual(plan["shards"][0]["frames"], [3, 4])

    def test_invalid_render_job_missing_teardown_rejected(self) -> None:
        job = _base_local_job("bundle.zip", "a" * 64)
        job["safety"]["auto_teardown"] = False
        plan = shard_planner.plan_shards(job)
        self.assertFalse(plan["ok"])
        self.assertIn("AUTO_TEARDOWN_REQUIRED", {e["code"] for e in plan["errors"]})


class TestCollectFrames(unittest.TestCase):
    def test_valid_frames_pass_and_manifest_written(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            frames_dir = root / "frames"
            frames_dir.mkdir()
            for f in (1, 2, 3, 4):
                (frames_dir / f"frame_{f:04d}.png").write_bytes(_make_minimal_png(320, 180))

            job_file = root / "render-job.json"
            job_file.write_text(json.dumps(_base_local_job("bundle.zip", "a" * 64)), encoding="utf-8")
            manifest_out = root / "frames_manifest.json"

            rep = collect_frames.collect_and_verify_frames(job_file, output_manifest=manifest_out)
            self.assertTrue(rep["ok"], msg=rep)
            self.assertEqual(rep["stats"]["verified_count"], 4)
            self.assertTrue(manifest_out.is_file())

    def test_missing_corrupt_and_resolution_mismatch_detected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            frames_dir = root / "frames"
            frames_dir.mkdir()
            (frames_dir / "frame_0001.png").write_bytes(_make_minimal_png(320, 180))  # ok
            # frame 2 missing
            (frames_dir / "frame_0003.png").write_bytes(b"not a real png file at all 1234567890")  # corrupt
            (frames_dir / "frame_0004.png").write_bytes(_make_minimal_png(640, 360))  # wrong res

            job_file = root / "render-job.json"
            job_file.write_text(json.dumps(_base_local_job("bundle.zip", "a" * 64)), encoding="utf-8")

            rep = collect_frames.collect_and_verify_frames(job_file)
            self.assertFalse(rep["ok"])
            codes = {e["code"] for e in rep["errors"]}
            self.assertEqual(codes, {"MISSING_FRAMES", "CORRUPT_FRAME", "RESOLUTION_MISMATCH"})
            self.assertEqual(rep["missing_frames"], [2])


class TestLocalRunnerPure(unittest.TestCase):
    def test_planned_cloud_adapter_and_sha_mismatch_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bundle_zip = root / "jet.zip"
            pack_rep = pack_bundle.pack_project_bundle(
                JET_ENGINE_DIR,
                output_zip=bundle_zip,
                bundle_id="jet_b2_pure",
                deterministic_seed=42,
            )
            self.assertTrue(pack_rep["ok"])

            # 1. Cloud adapter honestly reported as not ready
            cloud_job = _base_local_job("jet.zip", pack_rep["zip_sha256"])
            cloud_job["adapter"] = "runpod"
            cloud_job["safety"]["budget_currency"] = "USD"
            cloud_job["safety"]["budget_cap"] = 10.0
            cloud_file = root / "cloud_job.json"
            cloud_file.write_text(json.dumps(cloud_job), encoding="utf-8")
            rep_cloud = local_runner.run_local_render(cloud_file, dry_run=True)
            self.assertFalse(rep_cloud["ok"])
            self.assertEqual(rep_cloud["errors"][0]["code"], "ADAPTER_NOT_READY")

            # 2. Tampered bundle SHA256 rejected before unpack
            bad_sha_job = _base_local_job("jet.zip", "0" * 64)
            bad_file = root / "bad_sha.json"
            bad_file.write_text(json.dumps(bad_sha_job), encoding="utf-8")
            rep_sha = local_runner.run_local_render(bad_file, dry_run=True)
            self.assertFalse(rep_sha["ok"])
            self.assertEqual(rep_sha["errors"][0]["code"], "BUNDLE_SHA256_MISMATCH")

    def test_dry_run_validates_bundle_and_executes_teardown(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bundle_zip = root / "jet.zip"
            pack_rep = pack_bundle.pack_project_bundle(
                JET_ENGINE_DIR,
                output_zip=bundle_zip,
                bundle_id="jet_b2_dryrun",
                deterministic_seed=42,
            )
            self.assertTrue(pack_rep["ok"])

            job_file = root / "render-job.json"
            job_file.write_text(json.dumps(_base_local_job("jet.zip", pack_rep["zip_sha256"])), encoding="utf-8")

            rep = local_runner.run_local_render(job_file, dry_run=True)
            self.assertTrue(rep["ok"], msg=rep)
            self.assertTrue(rep["teardown"]["executed"])
            self.assertTrue(rep["teardown"]["workspace_cleaned"])
            self.assertFalse(Path(rep["teardown"]["scratch_dir"]).exists())

    def test_tampered_internal_bundle_file_still_cleans_up_workspace(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            orig_zip = root / "orig.zip"
            pack_rep = pack_bundle.pack_project_bundle(
                JET_ENGINE_DIR,
                output_zip=orig_zip,
                bundle_id="jet_b2_tamper",
                deterministic_seed=42,
            )
            self.assertTrue(pack_rep["ok"])

            # Rebuild zip with a modified build.py while leaving manifest.json untouched
            tampered_zip = root / "tampered.zip"
            with zipfile.ZipFile(orig_zip, "r") as zin, zipfile.ZipFile(tampered_zip, "w") as zout:
                for item in zin.infolist():
                    data = zin.read(item.filename)
                    if item.filename == "build.py":
                        data = data + b"\n# tampered\n"
                    zout.writestr(item, data)

            tampered_sha = hashlib.sha256(tampered_zip.read_bytes()).hexdigest()
            job_file = root / "tamper_job.json"
            job_file.write_text(json.dumps(_base_local_job("tampered.zip", tampered_sha)), encoding="utf-8")

            rep = local_runner.run_local_render(job_file, dry_run=True)
            self.assertFalse(rep["ok"])
            self.assertIn("BUNDLE_FILE_SHA_MISMATCH", {e["code"] for e in rep["errors"]})
            # Crucial safety invariant: try/finally teardown ALWAYS cleaned up scratch_dir
            self.assertTrue(rep["teardown"]["executed"])
            self.assertTrue(rep["teardown"]["workspace_cleaned"])
            self.assertFalse(Path(rep["teardown"]["scratch_dir"]).exists())


@unittest.skipUnless(BLENDER_BIN is not None, "Headless Blender binary not available in this environment")
class TestHeadlessBlenderShardedRender(unittest.TestCase):
    def test_jet_engine_sharded_render_collect_and_skip_existing_resume(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bundle_zip = root / "jet_engine.zip"
            pack_rep = pack_bundle.pack_project_bundle(
                JET_ENGINE_DIR,
                output_zip=bundle_zip,
                bundle_id="jet_engine_b2_e2e",
                deterministic_seed=42,
            )
            self.assertTrue(pack_rep["ok"], msg=pack_rep)

            job_file = root / "render-job.json"
            job_file.write_text(json.dumps(_base_local_job("jet_engine.zip", pack_rep["zip_sha256"])), encoding="utf-8")

            # 1. Full 2-shard headless Blender 5.3.1 render (4 turntable frames)
            render_rep = local_runner.run_local_render(job_file, blender_bin=BLENDER_BIN)
            self.assertTrue(render_rep["ok"], msg=json.dumps(render_rep, indent=2))
            self.assertEqual(render_rep["plan"]["shard_count"], 2)
            self.assertEqual(len(render_rep["shards"]), 2)
            self.assertTrue(render_rep["teardown"]["executed"])
            self.assertTrue(render_rep["teardown"]["workspace_cleaned"])
            self.assertFalse(Path(render_rep["teardown"]["scratch_dir"]).exists())

            # 2. Verify frame completeness, PNG magic header, 320x180 IHDR, and distinct turntable hashes
            manifest_out = root / "frames_manifest.json"
            col_rep = collect_frames.collect_and_verify_frames(job_file, output_manifest=manifest_out)
            self.assertTrue(col_rep["ok"], msg=json.dumps(col_rep, indent=2))
            self.assertEqual(col_rep["stats"]["verified_count"], 4)
            hashes = {f["sha256"] for f in col_rep["frames"]}
            self.assertEqual(len(hashes), 4, msg="Turntable orbital frames should produce 4 distinct images")
            self.assertTrue(manifest_out.is_file())

            # 3. Simulate missing frame 3 and verify --skip-existing re-renders ONLY frame 3
            frame3 = root / "frames" / "frame_0003.png"
            frame3.unlink()
            col_missing = collect_frames.collect_and_verify_frames(job_file)
            self.assertFalse(col_missing["ok"])
            self.assertEqual(col_missing["missing_frames"], [3])

            resume_rep = local_runner.run_local_render(job_file, blender_bin=BLENDER_BIN, skip_existing=True)
            self.assertTrue(resume_rep["ok"], msg=resume_rep)
            self.assertEqual(resume_rep["plan"]["skipped_frames"], [1, 2, 4])
            self.assertEqual(resume_rep["plan"]["pending_frames"], [3])
            self.assertEqual(resume_rep["plan"]["shard_count"], 1)
            self.assertTrue(resume_rep["teardown"]["workspace_cleaned"])

            col_final = collect_frames.collect_and_verify_frames(job_file)
            self.assertTrue(col_final["ok"])
            self.assertEqual(col_final["stats"]["verified_count"], 4)


class TestModalRunnerOffline(unittest.TestCase):
    """Offline deterministic tests for Batch 7 Modal cloud GPU adapter (no cloud credentials needed)."""

    def _base_modal_job(self, bundle_rel: str, bundle_sha: str, **overrides: Any) -> dict[str, Any]:
        job = _base_local_job(bundle_rel, bundle_sha)
        job["job_id"] = "jet_engine_modal_test"
        job["adapter"] = "modal"
        job["render_config"].update({"width": 1920, "height": 1080, "samples": 64, "frame_start": 1, "frame_end": 4})
        job["safety"].update({"budget_currency": "USD", "budget_cap": 2.0, "max_wall_time_minutes": 15, "auto_teardown": True})
        job.update(overrides)
        return job

    def test_windows_proxy_autodetection_and_env_precedence(self) -> None:
        # 1. Parses Windows ProxyServer string when env vars are unset
        env_a: dict[str, str] = {}
        res_a = modal_runner.configure_system_proxy(
            env=env_a,
            win_registry_override={"ProxyEnable": 1, "ProxyServer": "127.0.0.1:7890"},
        )
        self.assertTrue(res_a["detected"])
        self.assertEqual(env_a["HTTP_PROXY"], "http://127.0.0.1:7890")
        self.assertEqual(env_a["HTTPS_PROXY"], "http://127.0.0.1:7890")

        # 2. Respects already-configured env vars without overwriting
        env_b = {"HTTPS_PROXY": "http://custom.proxy:8080"}
        res_b = modal_runner.configure_system_proxy(
            env=env_b,
            win_registry_override={"ProxyEnable": 1, "ProxyServer": "127.0.0.1:7890"},
        )
        self.assertFalse(res_b["detected"])
        self.assertEqual(env_b["HTTPS_PROXY"], "http://custom.proxy:8080")

    def test_estimate_budget_gate_and_dry_run_teardown(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bundle_zip = root / "jet.zip"
            pack_rep = pack_bundle.pack_project_bundle(JET_ENGINE_DIR, output_zip=bundle_zip, bundle_id="modal_dry_v1")
            self.assertTrue(pack_rep["ok"])

            # 1. Tiny budget cap strictly refused before any cloud container provisioning
            tight_job = self._base_modal_job("jet.zip", pack_rep["zip_sha256"])
            tight_job["safety"]["budget_cap"] = 0.001
            tight_file = root / "tight_modal.json"
            tight_file.write_text(json.dumps(tight_job), encoding="utf-8")
            rep_over = modal_runner.run_modal_render(tight_file, gpu="L4", dry_run=True)
            self.assertFalse(rep_over["ok"])
            self.assertEqual(rep_over["stage"], "budget_gate")
            self.assertEqual(rep_over["errors"][0]["code"], "BUDGET_CAP_EXCEEDED")

            # 2. Healthy budget dry-run passes preflight, validates bundle, and cleans scratch dir
            ok_job = self._base_modal_job("jet.zip", pack_rep["zip_sha256"])
            ok_file = root / "ok_modal.json"
            ok_file.write_text(json.dumps(ok_job), encoding="utf-8")
            rep_dry = modal_runner.run_modal_render(ok_file, gpu="L4", dry_run=True)
            self.assertTrue(rep_dry["ok"], msg=rep_dry)
            self.assertTrue(rep_dry["estimate"]["within_budget"])
            self.assertTrue(rep_dry["teardown"]["executed"])
            self.assertTrue(rep_dry["teardown"]["workspace_cleaned"])
            self.assertFalse(Path(rep_dry["teardown"]["scratch_dir"]).exists())

    def test_mocked_cloud_shard_dispatch_collect_and_teardown_on_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bundle_zip = root / "jet.zip"
            pack_rep = pack_bundle.pack_project_bundle(JET_ENGINE_DIR, output_zip=bundle_zip, bundle_id="modal_mock_v1")
            self.assertTrue(pack_rep["ok"])

            job_file = root / "modal_job.json"
            job_file.write_text(json.dumps(self._base_modal_job("jet.zip", pack_rep["zip_sha256"])), encoding="utf-8")

            def _fake_modal_dispatch(**kwargs: Any) -> tuple[list[dict[str, Any]], dict[str, bytes], dict[str, Any]]:
                self.assertEqual(kwargs["bundle_sha256"], pack_rep["zip_sha256"])
                self.assertLess(len(kwargs["bundle_bytes"]), 64 * 1024)
                shards_out: list[dict[str, Any]] = []
                files_out: dict[str, bytes] = {}
                for s in kwargs["shards"]:
                    recs = []
                    for f in s["frames"]:
                        fname = f"frame_{f:04d}.png"
                        files_out[fname] = _make_minimal_png(1920, 1080)
                        recs.append({"frame": f, "file": fname, "size_bytes": len(files_out[fname]), "seconds": 9.5})
                    shards_out.append(
                        {
                            "shard_id": s["shard_id"],
                            "ok": True,
                            "blender_version": "4.5.3",
                            "device": "GPU:OPTIX:NVIDIA L4",
                            "frames_rendered": recs,
                            "render_seconds": 19.0,
                            "container_wall_seconds": 24.0,
                        }
                    )
                return shards_out, files_out, {"ephemeral_app_stopped": True, "containers_dispatched": len(kwargs["shards"])}

            rep = modal_runner.run_modal_render(job_file, gpu="L4", dispatch_fn=_fake_modal_dispatch)
            self.assertTrue(rep["ok"], msg=rep)
            self.assertEqual(len(rep["shards"]), 2)
            self.assertTrue(rep["teardown"]["ephemeral_app_stopped"])
            self.assertTrue(rep["teardown"]["workspace_cleaned"])
            self.assertGreater(rep["billing_summary"]["estimated_actual_cost_usd"], 0.0)

            col = collect_frames.collect_and_verify_frames(job_file)
            self.assertTrue(col["ok"], msg=col)
            self.assertEqual(col["stats"]["verified_count"], 4)

            # Negative: cloud dispatch raises exception -> scratch_dir MUST still be cleaned in finally
            def _failing_dispatch(**kwargs: Any) -> Any:
                raise RuntimeError("simulated cloud network drop")

            rep_fail = modal_runner.run_modal_render(job_file, gpu="L4", dispatch_fn=_failing_dispatch)
            self.assertFalse(rep_fail["ok"])
            self.assertEqual(rep_fail["errors"][0]["code"], "MODAL_DISPATCH_EXCEPTION")
            self.assertTrue(rep_fail["teardown"]["executed"])
            self.assertTrue(rep_fail["teardown"]["workspace_cleaned"])
            self.assertFalse(Path(rep_fail["teardown"]["scratch_dir"]).exists())


class TestAssembleVideo(unittest.TestCase):
    @staticmethod
    def _make_valid_rgb_png(width: int, height: int, rgb: tuple[int, int, int]) -> bytes:
        import zlib

        def _chunk(ctype: bytes, data: bytes) -> bytes:
            crc = zlib.crc32(ctype + data) & 0xFFFFFFFF
            return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", crc)

        ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
        row = b"\x00" + bytes(rgb) * width
        idat = zlib.compress(row * height)
        return b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", idat) + _chunk(b"IEND", b"")

    def test_dry_run_incomplete_rejection_and_real_mp4_encode(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out_dir = root / "frames"
            out_dir.mkdir()
            job = _base_local_job("bundle.zip", "a" * 64)
            job["render_config"].update({"width": 64, "height": 64, "frame_start": 1, "frame_end": 3})
            job_file = root / "render-job.json"
            job_file.write_text(json.dumps(job), encoding="utf-8")

            # Missing frame 3 -> assemble_video MUST refuse via collect_frames gate
            (out_dir / "frame_0001.png").write_bytes(self._make_valid_rgb_png(64, 64, (20, 40, 80)))
            (out_dir / "frame_0002.png").write_bytes(self._make_valid_rgb_png(64, 64, (40, 80, 120)))
            rep_miss = assemble_video.assemble_video(job_file, fps=24.0, dry_run=True)
            self.assertFalse(rep_miss["ok"])
            self.assertEqual(rep_miss["stage"], "collect_frames_gate")

            # Complete 3/3 frames -> dry-run passes and computes exact duration
            (out_dir / "frame_0003.png").write_bytes(self._make_valid_rgb_png(64, 64, (60, 120, 180)))
            rep_dry = assemble_video.assemble_video(job_file, fps=24.0, dry_run=True)
            self.assertTrue(rep_dry["ok"], msg=rep_dry)
            self.assertEqual(rep_dry["frame_count"], 3)
            self.assertEqual(rep_dry["duration_seconds"], 0.125)
            self.assertEqual(rep_dry["resolution"], [64, 64])

            # If local ffmpeg is installed, verify real H.264 MP4 assembly end-to-end
            if assemble_video.discover_ffmpeg():
                mp4_out = root / "out_test.mp4"
                rep_real = assemble_video.assemble_video(job_file, output_mp4=mp4_out, fps=24.0, crf=23, preset="ultrafast")
                self.assertTrue(rep_real["ok"], msg=rep_real)
                self.assertTrue(mp4_out.is_file())
                self.assertGreater(rep_real["size_bytes"], 512)
                self.assertEqual(len(rep_real["sha256"]), 64)
                self.assertTrue(rep_real["workspace_cleaned"])


if __name__ == "__main__":
    unittest.main()
