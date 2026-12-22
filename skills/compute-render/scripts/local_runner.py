"""Stateless headless Blender 5.x local sharded render executor (compute-render).

Consumes ONLY contract artifacts:
  - render-job.json (validated against contracts/schemas/render-job.schema.json)
  - build_bundle.zip (SHA256 verified against render-job.bundle_ref.sha256,
    unpacked into an isolated temp workspace, validated via validate_bundle.py)

Guarantees mandatory try/finally teardown (`auto_teardown: true`) so the
isolated temporary workspace is always deleted even on timeout or failure.

Dual-mode script:
  - Outer mode (standard Python 3.11+): contract validation, bundle verification,
    isolated unpack, shard dispatch, retry/timeout enforcement, and guaranteed teardown.
  - Inner mode (--inner, Blender Python): rebuilds scene via bundle entrypoint,
    sets deterministic studio lighting + orbital turntable camera framed from
    parts.json global_bounds, and renders assigned shard frames.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import inspect
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import shard_planner  # noqa: E402


def find_blender_binary(explicit: str | None = None) -> str | None:
    """Locate headless Blender executable without hardcoding host paths."""
    if explicit:
        p = Path(explicit)
        return str(p) if p.is_file() else shutil.which(explicit)

    env_bin = os.environ.get("BLENDER_BIN")
    if env_bin:
        p = Path(env_bin)
        if p.is_file():
            return str(p)
        resolved = shutil.which(env_bin)
        if resolved:
            return resolved

    on_path = shutil.which("blender")
    if on_path:
        return on_path

    candidates: list[Path] = []
    prog_files = os.environ.get("ProgramFiles")
    if prog_files:
        bf = Path(prog_files) / "Blender Foundation"
        if bf.is_dir():
            for exe in sorted(bf.glob("Blender */blender.exe"), reverse=True):
                candidates.append(exe)

    for mac_linux in (
        Path("/Applications/Blender.app/Contents/MacOS/Blender"),
        Path("/usr/bin/blender"),
        Path("/usr/local/bin/blender"),
        Path("/snap/bin/blender"),
    ):
        candidates.append(mac_linux)

    for cand in candidates:
        if cand.is_file():
            return str(cand)
    return None


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _load_module(name: str, file_path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, str(file_path))
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Failed to load module from {file_path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _safe_extract_zip(zip_path: Path, dest_dir: Path) -> None:
    dest_resolved = dest_dir.resolve()
    with zipfile.ZipFile(zip_path, "r") as zf:
        for member in zf.infolist():
            target = (dest_resolved / member.filename).resolve()
            if dest_resolved != target and dest_resolved not in target.parents:
                raise ValueError(f"Unsafe zip member path traversal detected: {member.filename}")
        zf.extractall(dest_resolved)


def run_local_render(
    job_file: Path,
    *,
    workspace_root: Path | None = None,
    blender_bin: str | None = None,
    skip_existing: bool = False,
    dry_run: bool = False,
    prefer_gpu: bool = False,
    contracts_dir: Path | None = None,
) -> dict[str, Any]:
    """Validate render job + bundle, execute sharded local headless render, and enforce teardown."""
    job_file = job_file.resolve()
    if not job_file.is_file():
        return {"ok": False, "errors": [{"code": "JOB_FILE_NOT_FOUND", "path": str(job_file), "message": "render-job.json not found"}]}

    base_root = (workspace_root or job_file.parent).resolve()
    job_data = json.loads(job_file.read_text(encoding="utf-8"))

    cdir = shard_planner.find_contracts_dir(contracts_dir)
    val_job = _load_module("specbuilder_cr_validate_render_job", cdir / "validators" / "validate_render_job.py")
    val_bundle = _load_module("specbuilder_cr_validate_bundle", cdir / "validators" / "validate_bundle.py")

    job_issues, _ = val_job.validate_render_job_data(job_data)
    if job_issues:
        return {
            "ok": False,
            "stage": "render_job_contract_check",
            "errors": [{"code": i.code, "path": i.path, "message": i.message} for i in job_issues],
            "teardown": {"executed": False, "workspace_cleaned": True},
        }

    adapter = job_data["adapter"]
    if adapter != "local":
        return {
            "ok": False,
            "stage": "adapter_routing",
            "errors": [
                {
                    "code": "ADAPTER_NOT_READY",
                    "path": "$.adapter",
                    "message": f"Adapter '{adapter}' is currently planned and not executable by local_runner.py; only 'local' is ready.",
                }
            ],
            "teardown": {"executed": False, "workspace_cleaned": True},
        }

    bundle_path = (base_root / job_data["bundle_ref"]["path"]).resolve()
    if not bundle_path.is_file():
        return {
            "ok": False,
            "stage": "bundle_verify",
            "errors": [{"code": "BUNDLE_NOT_FOUND", "path": job_data["bundle_ref"]["path"], "message": f"Bundle not found: {bundle_path}"}],
            "teardown": {"executed": False, "workspace_cleaned": True},
        }

    actual_sha = _sha256_file(bundle_path)
    expected_sha = job_data["bundle_ref"]["sha256"]
    if actual_sha != expected_sha:
        return {
            "ok": False,
            "stage": "bundle_verify",
            "errors": [
                {
                    "code": "BUNDLE_SHA256_MISMATCH",
                    "path": "$.bundle_ref.sha256",
                    "message": f"Bundle SHA256 mismatch: actual {actual_sha} != expected {expected_sha}",
                }
            ],
            "teardown": {"executed": False, "workspace_cleaned": True},
        }

    output_dir = (base_root / job_data["output_dir"]).resolve()
    plan = shard_planner.plan_shards(
        job_data,
        skip_existing_dir=output_dir if skip_existing else None,
        contracts_dir=cdir,
    )
    if not plan["ok"]:
        return {
            "ok": False,
            "stage": "shard_planning",
            "errors": plan["errors"],
            "teardown": {"executed": False, "workspace_cleaned": True},
        }

    resolved_blender: str | None = None
    if not dry_run and plan["pending_frames"]:
        resolved_blender = find_blender_binary(blender_bin)
        if not resolved_blender:
            return {
                "ok": False,
                "stage": "engine_lookup",
                "errors": [
                    {
                        "code": "BLENDER_NOT_FOUND",
                        "path": "$.adapter",
                        "message": "No Blender binary found. Pass --blender-bin or set BLENDER_BIN environment variable.",
                    }
                ],
                "teardown": {"executed": False, "workspace_cleaned": True},
            }

    # Isolated temporary unpack workspace with mandatory try/finally teardown
    scratch_dir = Path(tempfile.mkdtemp(prefix="specbuilder_render_"))
    shard_results: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    manifest_summary: dict[str, Any] = {}
    blender_version: str | None = None

    try:
        _safe_extract_zip(bundle_path, scratch_dir)
        manifest_path = scratch_dir / "manifest.json"
        if not manifest_path.is_file():
            errors.append({"code": "MANIFEST_MISSING", "path": "manifest.json", "message": "Unpacked bundle missing manifest.json"})
        else:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            b_issues, b_stats = val_bundle.validate_bundle_data(manifest, bundle_root=scratch_dir)
            if b_issues:
                errors.extend({"code": i.code, "path": i.path, "message": i.message} for i in b_issues)
            else:
                manifest_summary = {
                    "bundle_id": manifest["bundle_id"],
                    "project_id": manifest["project_id"],
                    "entrypoint": manifest["entrypoint"],
                    "deterministic_seed": manifest["deterministic_seed"],
                    "file_count": b_stats["file_count"],
                }

        if not errors and not dry_run:
            output_dir.mkdir(parents=True, exist_ok=True)
            safety = job_data["safety"]
            deadline = time.monotonic() + float(safety["max_wall_time_minutes"]) * 60.0
            retry_limit = int(safety["retry_limit"])

            for shard in plan["shards"]:
                shard_id = shard["shard_id"]
                frames_csv = ",".join(str(f) for f in shard["frames"])
                shard_report_path = scratch_dir / f"{shard_id}_report.json"

                success = False
                attempts = 0
                last_err: dict[str, Any] | None = None

                while attempts <= retry_limit and not success:
                    attempts += 1
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        last_err = {
                            "code": "WALL_TIME_EXCEEDED",
                            "shard_id": shard_id,
                            "message": f"Wall time budget ({safety['max_wall_time_minutes']} min) exceeded before {shard_id}",
                        }
                        break

                    if shard_report_path.exists():
                        shard_report_path.unlink()

                    cmd = [
                        str(resolved_blender),
                        "--background",
                        "--factory-startup",
                        "--python-exit-code",
                        "1",
                        "--python",
                        str(Path(__file__).resolve()),
                        "--",
                        "--inner",
                        "--bundle-root",
                        str(scratch_dir),
                        "--job-file",
                        str(job_file),
                        "--output-dir",
                        str(output_dir),
                        "--frames",
                        frames_csv,
                        "--report-json",
                        str(shard_report_path),
                    ]
                    if prefer_gpu:
                        cmd.append("--prefer-gpu")

                    try:
                        proc = subprocess.run(
                            cmd,
                            capture_output=True,
                            text=True,
                            timeout=remaining,
                            check=False,
                        )
                    except subprocess.TimeoutExpired:
                        last_err = {
                            "code": "SHARD_TIMEOUT",
                            "shard_id": shard_id,
                            "attempt": attempts,
                            "message": f"Shard {shard_id} timed out after wall-time cap",
                        }
                        continue

                    if proc.returncode == 0 and shard_report_path.is_file():
                        inner_rep = json.loads(shard_report_path.read_text(encoding="utf-8"))
                        blender_version = inner_rep.get("blender_version", blender_version)
                        shard_results.append(
                            {
                                "shard_id": shard_id,
                                "attempts": attempts,
                                "ok": True,
                                "frames_rendered": inner_rep.get("frames_rendered", []),
                                "device": inner_rep.get("device"),
                                "duration_seconds": inner_rep.get("duration_seconds"),
                            }
                        )
                        success = True
                    else:
                        last_err = {
                            "code": "SHARD_EXECUTION_FAILED",
                            "shard_id": shard_id,
                            "attempt": attempts,
                            "returncode": proc.returncode,
                            "message": f"Headless Blender failed on {shard_id} (rc={proc.returncode})",
                            "stderr_tail": proc.stderr[-1200:],
                        }

                if not success and last_err is not None:
                    errors.append(last_err)
                    shard_results.append({"shard_id": shard_id, "attempts": attempts, "ok": False, "error": last_err["code"]})
                    break
    except Exception as exc:
        errors.append({"code": "RUNNER_EXCEPTION", "path": str(bundle_path), "message": str(exc)})
    finally:
        if scratch_dir.exists():
            shutil.rmtree(scratch_dir)
        teardown_info = {
            "executed": True,
            "auto_teardown_contract": bool(job_data["safety"]["auto_teardown"]),
            "workspace_cleaned": not scratch_dir.exists(),
            "scratch_dir": str(scratch_dir),
        }

    return {
        "ok": len(errors) == 0 and teardown_info["workspace_cleaned"],
        "job_id": job_data["job_id"],
        "adapter": adapter,
        "dry_run": dry_run,
        "blender_version": blender_version,
        "bundle": manifest_summary,
        "output_dir": str(output_dir),
        "plan": {
            "strategy": plan["strategy"],
            "total_frames": plan["total_frames"],
            "skipped_frames": plan["skipped_frames"],
            "pending_frames": plan["pending_frames"],
            "shard_count": plan["shard_count"],
        },
        "shards": shard_results,
        "teardown": teardown_info,
        "errors": errors,
    }


def _setup_deterministic_studio(parts_spec: dict[str, Any]) -> tuple[Any, Any, float]:
    """Create neutral studio world, 3-point lights, and orbital camera framed to global_bounds."""
    import bpy  # type: ignore
    from mathutils import Vector  # type: ignore

    scene = bpy.context.scene
    gb = parts_spec["global_bounds"]
    bmin = Vector(gb["min"])
    bmax = Vector(gb["max"])
    center = (bmin + bmax) * 0.5
    span = max((bmax - bmin).length, 0.5)

    world = bpy.data.worlds.new("specbuilder_studio_world")
    scene.world = world
    if world.node_tree is None:
        world.use_nodes = True
    tree = world.node_tree
    bg = next((n for n in tree.nodes if n.type == "BACKGROUND"), None)
    if bg is None:
        bg = tree.nodes.new("ShaderNodeBackground")
        out = next((n for n in tree.nodes if n.type == "OUTPUT_WORLD"), None) or tree.nodes.new("ShaderNodeOutputWorld")
        tree.links.new(bg.outputs["Background"], out.inputs["Surface"])
    bg.inputs["Color"].default_value = (0.18, 0.20, 0.23, 1.0)
    bg.inputs["Strength"].default_value = 0.7

    scale = span / 2.5
    for lname, offset, power, lsize in (
        ("sb_key", (2.2, -3.2, 2.6), 900.0, 3.0),
        ("sb_fill", (-2.8, -1.8, 1.2), 350.0, 4.0),
        ("sb_rim", (0.8, 3.4, 2.0), 700.0, 2.5),
    ):
        light_data = bpy.data.lights.new(name=lname, type="AREA")
        light_data.energy = power * scale * scale
        light_data.size = lsize * scale
        light_obj = bpy.data.objects.new(name=lname, object_data=light_data)
        light_obj.location = center + Vector(offset) * scale
        light_obj.rotation_euler = (center - light_obj.location).to_track_quat("-Z", "Y").to_euler()
        scene.collection.objects.link(light_obj)

    cam_data = bpy.data.cameras.new(name="sb_orbital_cam")
    cam_data.lens = 50.0
    cam_data.clip_start = max(span * 0.01, 0.005)
    cam_data.clip_end = span * 50.0
    cam_obj = bpy.data.objects.new(name="sb_orbital_cam", object_data=cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj
    return cam_obj, center, span


def _configure_render_engine(scene: Any, render_config: dict[str, Any], prefer_gpu: bool) -> str:
    """Configure Blender 5.x render engine, resolution, samples, and output format."""
    import bpy  # type: ignore

    renderer = render_config["renderer"]
    device = "CPU"

    if renderer == "cycles":
        scene.render.engine = "CYCLES"
        scene.cycles.samples = int(render_config["samples"])
        scene.cycles.use_adaptive_sampling = True
        scene.cycles.adaptive_threshold = 0.08
        scene.cycles.use_denoising = int(render_config["samples"]) >= 32
        scene.cycles.max_bounces = 4
        scene.cycles.diffuse_bounces = 2
        scene.cycles.glossy_bounces = 2
        scene.cycles.caustics_reflective = False
        scene.cycles.caustics_refractive = False

        if prefer_gpu:
            try:
                prefs = bpy.context.preferences.addons["cycles"].preferences
                for kind in ("OPTIX", "CUDA", "HIP", "ONEAPI", "METAL"):
                    try:
                        prefs.compute_device_type = kind
                        prefs.get_devices()
                        found = [d for d in prefs.devices if d.type == kind]
                        if found:
                            for d in prefs.devices:
                                d.use = d.type == kind
                            scene.cycles.device = "GPU"
                            device = f"GPU:{kind}"
                            break
                    except Exception:
                        continue
            except Exception:
                pass
        if device == "CPU":
            scene.cycles.device = "CPU"
    elif renderer == "workbench":
        scene.render.engine = "BLENDER_WORKBENCH"
    elif renderer == "eevee":
        for candidate in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
            try:
                scene.render.engine = candidate
                break
            except Exception:
                continue
    else:
        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"

    scene.render.resolution_x = int(render_config["width"])
    scene.render.resolution_y = int(render_config["height"])
    scene.render.resolution_percentage = 100

    try:
        scene.render.image_settings.media_type = "IMAGE"
    except Exception:
        pass
    scene.render.image_settings.file_format = render_config["output_format"]
    if render_config["output_format"] in {"PNG", "JPEG"}:
        scene.render.image_settings.color_mode = "RGB"
    scene.render.use_file_extension = False
    return device


def _run_inner_blender_shard(args: argparse.Namespace) -> int:
    """Inner worker executed inside headless Blender Python."""
    import bpy  # type: ignore
    from mathutils import Vector  # type: ignore

    t0 = time.monotonic()
    bundle_root = args.bundle_root.resolve()
    manifest = json.loads((bundle_root / "manifest.json").read_text(encoding="utf-8"))
    parts_spec = json.loads((bundle_root / manifest["parts_spec_path"]).read_text(encoding="utf-8"))
    job_data = json.loads(args.job_file.read_text(encoding="utf-8"))
    render_config = job_data["render_config"]

    entry_path = bundle_root / manifest["entrypoint"]
    if str(bundle_root) not in sys.path:
        sys.path.insert(0, str(bundle_root))
    entry_mod = _load_module("specbuilder_render_entry", entry_path)
    seed = int(manifest["deterministic_seed"])
    params = manifest.get("parameters") or {}
    sig = inspect.signature(entry_mod.build_scene)
    extra_kwargs = {k: v for k, v in params.items() if k in sig.parameters}
    entry_mod.build_scene(parts_spec, seed=seed, **extra_kwargs)

    scene = bpy.context.scene
    cam_obj, center, span = _setup_deterministic_studio(parts_spec)
    device = _configure_render_engine(scene, render_config, prefer_gpu=args.prefer_gpu)

    all_frames = shard_planner.expand_frames(render_config)
    total_frames = max(len(all_frames), 1)
    frame_to_idx = {f: idx for idx, f in enumerate(all_frames)}

    assigned_frames = [int(tok.strip()) for tok in args.frames.split(",") if tok.strip()]
    out_dir = args.output_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    out_fmt = render_config["output_format"]

    dist = span * 1.65
    elev_rad = math.radians(22.0)
    horiz_r = dist * math.cos(elev_rad)
    z_off = dist * math.sin(elev_rad)

    rendered_records: list[dict[str, Any]] = []
    for f in assigned_frames:
        idx = frame_to_idx.get(f, 0)
        azim_deg = -35.0 + (360.0 * idx / total_frames)
        azim_rad = math.radians(azim_deg)
        cam_loc = center + Vector((math.cos(azim_rad) * horiz_r, math.sin(azim_rad) * horiz_r, z_off))
        cam_obj.location = cam_loc
        cam_obj.rotation_euler = (center - cam_loc).to_track_quat("-Z", "Y").to_euler()

        scene.frame_set(f)
        if scene.render.engine == "CYCLES":
            scene.cycles.seed = seed + f

        fname = shard_planner.frame_filename(f, out_fmt)
        out_path = out_dir / fname
        scene.render.filepath = str(out_path)
        ft0 = time.monotonic()
        bpy.ops.render.render(write_still=True)
        rendered_records.append(
            {
                "frame": f,
                "file": fname,
                "size_bytes": out_path.stat().st_size if out_path.is_file() else 0,
                "seconds": round(time.monotonic() - ft0, 3),
            }
        )

    inner_report = {
        "ok": True,
        "blender_version": bpy.app.version_string,
        "device": device,
        "frames_rendered": rendered_records,
        "duration_seconds": round(time.monotonic() - t0, 3),
    }
    args.report_json.write_text(json.dumps(inner_report, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


def main(argv: list[str] | None = None) -> int:
    raw_argv = list(sys.argv[1:]) if argv is None else list(argv)
    if "--" in raw_argv:
        raw_argv = raw_argv[raw_argv.index("--") + 1 :]

    parser = argparse.ArgumentParser(description="Execute a local stateless headless Blender sharded render job.")
    parser.add_argument("--inner", action="store_true", help="Internal flag when executing inside Blender Python")
    parser.add_argument("job_file_pos", nargs="?", type=Path, default=None, help="Path to render-job.json (outer mode)")
    parser.add_argument("--job-file", type=Path, default=None, help="Path to render-job.json")
    parser.add_argument("--workspace-root", type=Path, default=None, help="Base directory for resolving bundle_ref.path and output_dir")
    parser.add_argument("--blender-bin", type=str, default=None, help="Optional explicit Blender binary path")
    parser.add_argument("--skip-existing", action="store_true", help="Skip frames already present and non-empty in output_dir")
    parser.add_argument("--dry-run", action="store_true", help="Validate job, bundle, shard plan, and teardown without rendering")
    parser.add_argument("--prefer-gpu", action="store_true", help="Attempt local Cycles GPU before falling back to CPU")
    parser.add_argument("--contracts-dir", type=Path, default=None, help="Optional explicit contracts/ directory")
    # Inner worker arguments
    parser.add_argument("--bundle-root", type=Path, default=None, help="Unpacked bundle root (inner mode)")
    parser.add_argument("--output-dir", type=Path, default=None, help="Output directory (inner mode)")
    parser.add_argument("--frames", type=str, default="", help="Comma-separated frame numbers (inner mode)")
    parser.add_argument("--report-json", type=Path, default=None, help="Output report JSON path (inner mode)")
    args = parser.parse_args(raw_argv)

    if args.inner:
        if args.bundle_root is None or args.job_file is None or args.output_dir is None or args.report_json is None:
            raise ValueError("--bundle-root, --job-file, --output-dir, and --report-json are required in --inner mode")
        return _run_inner_blender_shard(args)

    job_file = args.job_file or args.job_file_pos
    if job_file is None:
        parser.error("render-job.json path is required")

    report = run_local_render(
        job_file,
        workspace_root=args.workspace_root,
        blender_bin=args.blender_bin,
        skip_existing=args.skip_existing,
        dry_run=args.dry_run,
        prefer_gpu=args.prefer_gpu,
        contracts_dir=args.contracts_dir,
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
