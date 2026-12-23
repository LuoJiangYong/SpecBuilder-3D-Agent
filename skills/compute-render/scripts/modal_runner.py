"""Stateless headless Blender cloud GPU sharded render executor via Modal (compute-render).

Implements the 5-step Cloud GPU Compute Adapter Protocol:
  1. estimate()         — Pre-flight USD cost estimation & hard safety.budget_cap gate
  2. provision()        — Ephemeral Modal GPU container (L4/A10G/L40S/A100/H100) with Blender
  3. dispatch_shard()   — Stateless KB-sized build_bundle.zip offload & Cycles OPTIX/CUDA render
  4. fetch_and_verify() — Stream rendered PNG/EXR/JPEG bytes back to local output_dir
  5. teardown()         — Guaranteed try/finally ephemeral app shutdown & scratch cleanup

Consumes ONLY contract artifacts (`render-job.json` + `build_bundle.zip`).
Zero cross-skill references. Auto-detects Windows system proxy for Modal gRPC when unset.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import shutil
import sys
import tempfile
import time
import zipfile
from pathlib import Path
from typing import Any, Callable

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import shard_planner  # noqa: E402

# Modal published on-demand GPU pricing (USD / second, conservative upper estimates)
MODAL_GPU_USD_PER_SEC: dict[str, float] = {
    "T4": 0.000164,
    "L4": 0.000222,
    "A10G": 0.000306,
    "L40S": 0.000542,
    "A100": 0.000583,
    "A100-40GB": 0.000583,
    "A100-80GB": 0.000694,
    "H100": 0.001097,
}

# Conservative reference seconds for 1920x1080 @ 64 samples Cycles GPU per GPU tier
DEFAULT_BASE_SEC_1080P_64SPP: dict[str, float] = {
    "T4": 26.0,
    "L4": 15.0,
    "A10G": 12.0,
    "L40S": 8.0,
    "A100": 8.0,
    "A100-40GB": 8.0,
    "A100-80GB": 7.5,
    "H100": 5.5,
}

DEFAULT_BLENDER_LINUX_URL = "https://download.blender.org/release/Blender4.5/blender-4.5.3-linux-x64.tar.xz"
CONTAINER_STARTUP_OVERHEAD_SEC = 25.0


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


def _normalize_proxy_url(raw_server: str) -> tuple[str | None, str | None]:
    """Parse Windows Internet Settings ProxyServer value into (http_proxy, https_proxy)."""
    val = raw_server.strip()
    if not val:
        return None, None
    if "=" in val:
        mapping: dict[str, str] = {}
        for item in val.split(";"):
            if "=" in item:
                k, v = item.split("=", 1)
                k_low = k.strip().lower()
                v_clean = v.strip()
                if v_clean:
                    if "://" not in v_clean:
                        scheme = "socks5" if k_low == "socks" else "http"
                        v_clean = f"{scheme}://{v_clean}"
                    mapping[k_low] = v_clean
        http_p = mapping.get("http") or mapping.get("socks")
        https_p = mapping.get("https") or http_p
        return http_p, https_p
    url = val if "://" in val else f"http://{val}"
    return url, url


def configure_system_proxy(
    *,
    env: dict[str, str] | None = None,
    win_registry_override: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Detect active Windows system proxy and populate HTTP_PROXY/HTTPS_PROXY if unset.

    Never hardcodes any host proxy address and never overwrites explicit user env vars.
    """
    target_env = os.environ if env is None else env
    if target_env.get("HTTPS_PROXY") or target_env.get("https_proxy") or target_env.get("HTTP_PROXY") or target_env.get("http_proxy"):
        return {
            "detected": False,
            "source": "existing_env",
            "http_proxy_set": bool(target_env.get("HTTP_PROXY") or target_env.get("http_proxy")),
            "https_proxy_set": bool(target_env.get("HTTPS_PROXY") or target_env.get("https_proxy")),
        }

    proxy_enable = 0
    proxy_server = ""
    if win_registry_override is not None:
        proxy_enable = int(win_registry_override.get("ProxyEnable", 0))
        proxy_server = str(win_registry_override.get("ProxyServer", ""))
    elif sys.platform == "win32":
        try:
            import winreg  # type: ignore

            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Internet Settings") as key:
                proxy_enable, _ = winreg.QueryValueEx(key, "ProxyEnable")
                if proxy_enable:
                    proxy_server, _ = winreg.QueryValueEx(key, "ProxyServer")
        except Exception:
            return {"detected": False, "source": "winreg_unavailable", "http_proxy_set": False, "https_proxy_set": False}
    else:
        return {"detected": False, "source": "non_windows", "http_proxy_set": False, "https_proxy_set": False}

    if not proxy_enable or not proxy_server:
        return {"detected": False, "source": "winreg_disabled", "http_proxy_set": False, "https_proxy_set": False}

    http_p, https_p = _normalize_proxy_url(proxy_server)
    if http_p:
        target_env["HTTP_PROXY"] = http_p
    if https_p:
        target_env["HTTPS_PROXY"] = https_p
    return {
        "detected": bool(http_p or https_p),
        "source": "windows_internet_settings",
        "http_proxy_set": bool(http_p),
        "https_proxy_set": bool(https_p),
    }


def estimate_modal_cost(
    job_data: dict[str, Any],
    *,
    gpu: str = "L4",
    pending_frame_count: int | None = None,
    shard_count: int | None = None,
    est_sec_per_frame: float | None = None,
) -> dict[str, Any]:
    """Step 1 of Cloud Adapter Protocol: deterministic pre-flight USD cost estimate & budget gate."""
    gpu_key = gpu.upper()
    if gpu_key not in MODAL_GPU_USD_PER_SEC:
        return {
            "ok": False,
            "errors": [
                {
                    "code": "UNSUPPORTED_GPU_TYPE",
                    "path": "$.gpu",
                    "message": f"Unsupported Modal GPU '{gpu}'. Allowed: {sorted(MODAL_GPU_USD_PER_SEC.keys())}",
                }
            ],
        }

    rc = job_data["render_config"]
    safety = job_data["safety"]
    total_frames = pending_frame_count if pending_frame_count is not None else len(shard_planner.expand_frames(rc))
    workers = shard_count if shard_count is not None else min(int(job_data["sharding"]["max_workers"]), max(total_frames, 1))

    if est_sec_per_frame is not None and est_sec_per_frame > 0:
        sec_per_frame = float(est_sec_per_frame)
    else:
        pix_ratio = (float(rc["width"]) * float(rc["height"])) / (1920.0 * 1080.0)
        spp_ratio = float(rc["samples"]) / 64.0
        base = DEFAULT_BASE_SEC_1080P_64SPP[gpu_key]
        sec_per_frame = max(2.5, base * max(0.25, pix_ratio) * max(0.25, spp_ratio))

    gpu_compute_sec = total_frames * sec_per_frame + (workers * CONTAINER_STARTUP_OVERHEAD_SEC if total_frames > 0 else 0.0)
    est_wall_sec = (math.ceil(total_frames / max(workers, 1)) * sec_per_frame + CONTAINER_STARTUP_OVERHEAD_SEC) if total_frames > 0 else 0.0
    usd_per_sec = MODAL_GPU_USD_PER_SEC[gpu_key]
    est_cost_usd = round(gpu_compute_sec * usd_per_sec, 4)

    budget_currency = str(safety["budget_currency"])
    budget_cap = float(safety["budget_cap"])
    within_budget = True
    errors: list[dict[str, Any]] = []
    if budget_currency == "USD" and est_cost_usd > budget_cap:
        within_budget = False
        errors.append(
            {
                "code": "BUDGET_CAP_EXCEEDED",
                "path": "$.safety.budget_cap",
                "message": (
                    f"Estimated Modal {gpu_key} cost (${est_cost_usd:.4f} USD for {total_frames} frame(s)) "
                    f"exceeds safety.budget_cap (${budget_cap:.4f} USD). Refusing dispatch."
                ),
            }
        )

    return {
        "ok": within_budget,
        "gpu": gpu_key,
        "usd_per_second": usd_per_sec,
        "usd_per_hour": round(usd_per_sec * 3600.0, 3),
        "pending_frames": total_frames,
        "active_workers": workers,
        "est_seconds_per_frame": round(sec_per_frame, 2),
        "est_total_gpu_seconds": round(gpu_compute_sec, 2),
        "est_wall_seconds": round(est_wall_sec, 2),
        "est_cost_usd": est_cost_usd,
        "budget_currency": budget_currency,
        "budget_cap": budget_cap,
        "within_budget": within_budget,
        "errors": errors,
    }


import math  # noqa: E402


# Embedded stateless Blender inner render script executed inside the Modal GPU container
_REMOTE_BLENDER_INNER_SCRIPT = r'''
import argparse, importlib.util, inspect, json, math, sys, time
from pathlib import Path
import bpy
from mathutils import Vector

def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod

def _enable_cycles_gpu(scene):
    device = "CPU"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for kind in ("OPTIX", "CUDA"):
            try:
                prefs.compute_device_type = kind
                prefs.get_devices()
                found = [d for d in prefs.devices if d.type == kind]
                if found:
                    for d in prefs.devices:
                        d.use = (d.type == kind)
                    scene.cycles.device = "GPU"
                    device = f"GPU:{kind}:{found[0].name}"
                    break
            except Exception:
                continue
    except Exception:
        pass
    if device == "CPU":
        scene.cycles.device = "CPU"
    return device

def _eval_catmull_rom(pts, u):
    """C1-continuous Catmull-Rom spline through 3D waypoints with ZERO mid-path stops."""
    n = len(pts)
    if n == 1:
        return Vector(pts[0])
    if n == 2:
        p0, p1 = Vector(pts[0]), Vector(pts[1])
        return p0.lerp(p1, max(0.0, min(1.0, u)))
    u = max(0.0, min(1.0, u))
    scaled = u * (n - 1)
    idx = min(int(scaled), n - 2)
    t = scaled - idx
    p0 = Vector(pts[max(0, idx - 1)])
    p1 = Vector(pts[idx])
    p2 = Vector(pts[idx + 1])
    p3 = Vector(pts[min(n - 1, idx + 2)])
    t2 = t * t
    t3 = t2 * t
    return 0.5 * (
        (2.0 * p1)
        + (-p0 + p2) * t
        + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
        + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
    )

def _eval_shot_camera_pose(ss, frame_f, idx, total_frames):
    """Evaluate 7-DOF camera pose (loc, rot_euler, lens_mm, focus_dist, dof_fstop) cleanly at any float frame."""
    fps = float(ss.get("fps", 30)) if ss else 30.0
    t = max(0.0, (frame_f - 1.0) / max(fps, 1.0))

    def _curve(k, default):
        ks = (ss or {}).get("curves", {}).get(k)
        if not ks:
            return default
        if t <= ks[0][0]:
            return float(ks[0][1])
        for (t0, v0), (t1, v1) in zip(ks, ks[1:]):
            if t <= t1:
                u = (t - t0) / max(t1 - t0, 1e-9)
                u = u * u * (3.0 - 2.0 * u)
                return float(v0 + (v1 - v0) * u)
        return float(ks[-1][1])

    shots = (ss or {}).get("shots") or []
    active = None
    for sh in shots:
        if float(sh["frame_start"]) <= frame_f <= float(sh["frame_end"]):
            active = sh
            break
    if active is None and shots:
        active = shots[0] if frame_f < float(shots[0]["frame_start"]) else shots[-1]

    if active is not None:
        fs, fe = float(active["frame_start"]), float(active["frame_end"])
        u_raw = max(0.0, min(1.0, (frame_f - fs) / max(fe - fs, 1.0)))
        ease = str(active.get("ease", "linear_soft"))
        if ease == "ease_in_out":
            u = u_raw * u_raw * (3.0 - 2.0 * u_raw)
        elif ease == "ease_out":
            u = 1.0 - (1.0 - u_raw) ** 2.2
        elif ease == "linear_soft":
            u = 0.85 * u_raw + 0.15 * (u_raw * u_raw * (3.0 - 2.0 * u_raw))
        else:
            u = u_raw
        loc = _eval_catmull_rom(active["cam_waypoints"], u)
        tgt = _eval_catmull_rom(active["target_waypoints"], u)
        l_rng = active.get("lens_mm", [50.0, 50.0])
        lens = float(l_rng[0] + (l_rng[1] - l_rng[0]) * u) if isinstance(l_rng, list) else float(l_rng)
        r_rng = active.get("roll_deg", [0.0, 0.0])
        roll_deg = float(r_rng[0] + (r_rng[1] - r_rng[0]) * u) if isinstance(r_rng, list) else float(r_rng)
        dof_fstop = float(active.get("dof_fstop", 4.5))
    else:
        tgt = Vector((0.28, 0.0, -0.22))
        az_deg = _curve("camera_azimuth_deg", -38.0 + (54.0 * idx / max(total_frames - 1, 1)))
        dist = _curve("camera_distance", 4.25)
        elev_deg = _curve("camera_elevation_deg", 16.0)
        az = math.radians(az_deg - 90.0)
        elev = math.radians(elev_deg)
        hr = dist * math.cos(elev)
        loc = tgt + Vector((math.cos(az) * hr, math.sin(az) * hr, dist * math.sin(elev)))
        lens, roll_deg, dof_fstop = 46.0, 0.0, 5.6

    # Deterministic high-frequency engine roar camera shake during afterburner ignition!
    shake = _curve("shake_amp", 0.0)
    if shake > 0.01:
        loc = loc + Vector((
            0.0055 * shake * math.sin(frame_f * 2.13),
            0.0065 * shake * math.cos(frame_f * 2.71),
            0.0055 * shake * math.sin(frame_f * 3.37),
        ))
        roll_deg += 0.24 * shake * math.sin(frame_f * 2.89)

    q = (tgt - loc).to_track_quat("-Z", "Y")
    from mathutils import Quaternion as _Q
    q_roll = _Q((0.0, 0.0, 1.0), math.radians(roll_deg))
    rot = (q @ q_roll).to_euler()
    focus_dist = max(0.3, (tgt - loc).length)
    return loc, rot, lens, focus_dist, dof_fstop, active

def _setup_compositor_bloom(scene):
    """Add Blender 4.5 / 5.x cinema Fog Glow optical bloom + subtle horizontal anamorphic streak."""
    try:
        scene.use_nodes = True
        tree = scene.node_tree
        if tree is None:
            return
        nodes, links = tree.nodes, tree.links
        nodes.clear()
        rl = nodes.new("CompositorNodeRLayers")
        comp = nodes.new("CompositorNodeComposite")

        glow = nodes.new("CompositorNodeGlare")
        glow.glare_type = "FOG_GLOW"
        glow.quality = "HIGH"
        glow.threshold = 2.65
        glow.size = 8
        glow.mix = -0.55

        streak = nodes.new("CompositorNodeGlare")
        streak.glare_type = "STREAKS"
        streak.quality = "MEDIUM"
        streak.streaks = 2
        streak.angle_offset = 0.0
        streak.threshold = 5.5
        streak.fade = 0.86
        streak.mix = -0.85

        links.new(rl.outputs["Image"], glow.inputs["Image"])
        links.new(glow.outputs["Image"], streak.inputs["Image"])
        links.new(streak.outputs["Image"], comp.inputs["Image"])
    except Exception:
        pass

def _setup_lighting_and_camera(scene, parts_spec, shot_mode, frame, idx, total_frames):
    gb = parts_spec["global_bounds"]
    bmin, bmax = Vector(gb["min"]), Vector(gb["max"])
    center = (bmin + bmax) * 0.5
    span = max((bmax - bmin).length, 0.5)
    world = bpy.data.worlds.new("sb_modal_world")
    scene.world = world
    if world.node_tree is None:
        world.use_nodes = True
    bg = next((n for n in world.node_tree.nodes if n.type == "BACKGROUND"), None)
    if shot_mode:
        # Moody dark industrial hangar lighting (film.jpg contrast: deep gunmetal + crisp rim + warm overhead!)
        if bg is not None:
            bg.inputs["Color"].default_value = (0.010, 0.013, 0.022, 1.0)
            bg.inputs["Strength"].default_value = 0.11
        tgt_light = Vector((0.22, 0.0, -0.14))
        for nm, loc, pwr, sz, col in (
            ("hangar_overhead_warm", (0.35, -1.65, 2.55), 760.0, 2.2, (1.0, 0.82, 0.62)),
            ("steel_rim_top_back", (1.65, 2.95, 2.15), 1150.0, 1.8, (0.72, 0.86, 1.0)),
            ("intake_key_cool", (-2.95, -1.55, 0.95), 480.0, 2.4, (0.78, 0.89, 1.0)),
            ("nozzle_rim_low", (2.45, -1.85, 0.45), 260.0, 1.4, (0.90, 0.94, 1.0)),
        ):
            ld = bpy.data.lights.new(nm, "AREA")
            ld.energy, ld.size, ld.color = pwr, sz, col
            lo = bpy.data.objects.new(nm, ld)
            lo.location = Vector(loc)
            lo.rotation_euler = (tgt_light - lo.location).to_track_quat("-Z", "Y").to_euler()
            scene.collection.objects.link(lo)

        cd = bpy.data.cameras.new("sb_modal_cam")
        cd.clip_start, cd.clip_end = 0.01, 120.0
        co = bpy.data.objects.new("sb_modal_cam", cd)
        scene.collection.objects.link(co)
        scene.camera = co

        shot_file = Path(args.bundle_root) / "shot.json"
        ss = json.loads(shot_file.read_text(encoding="utf-8")) if shot_file.is_file() else None
        loc, rot, lens, focus_dist, dof_fstop, active = _eval_shot_camera_pose(ss, float(frame), idx, total_frames)
        co.location = loc
        co.rotation_euler = rot
        cd.lens = lens
        cd.dof.use_dof = True
        cd.dof.focus_distance = focus_dist
        cd.dof.aperture_fstop = dof_fstop

        # Real physical Cycles Motion Blur: keyframe camera + spinning fan across [f-1, f, f+1] clamped inside active shot!
        scene.render.use_motion_blur = True
        scene.render.motion_blur_shutter = 0.45
        scene.render.motion_blur_position = "CENTER"
        fs_bound = float(active["frame_start"]) if active else 1.0
        fe_bound = float(active["frame_end"]) if active else float(max(total_frames, frame + 1))

        fps_s = float((ss or {}).get("fps", 30))
        rad_step = 0.42 * (24.0 / max(fps_s, 1.0))
        sob = bpy.data.objects.get("intake_cone")
        base_spin = sob.rotation_euler.x if sob is not None else 0.0

        def _rpm_at(ff):
            ks = (ss or {}).get("curves", {}).get("rpm_factor")
            if not ks: return 1.0
            tt = max(0.0, (ff - 1.0) / max(fps_s, 1.0))
            if tt <= ks[0][0]: return float(ks[0][1])
            for (t0, v0), (t1, v1) in zip(ks, ks[1:]):
                if tt <= t1:
                    uu = (tt - t0) / max(t1 - t0, 1e-9)
                    uu = uu * uu * (3.0 - 2.0 * uu)
                    return float(v0 + (v1 - v0) * uu)
            return float(ks[-1][1])

        rpm_now = _rpm_at(float(frame))
        for df in (-1, 0, 1):
            kf = frame + df
            cf = max(fs_bound, min(fe_bound, float(kf)))
            kloc, krot, klens, _, _, _ = _eval_shot_camera_pose(ss, cf, idx, total_frames)
            co.location = kloc
            co.rotation_euler = krot
            cd.lens = klens
            co.keyframe_insert(data_path="location", frame=kf)
            co.keyframe_insert(data_path="rotation_euler", frame=kf)
            cd.keyframe_insert(data_path="lens", frame=kf)
            if sob is not None:
                sob.rotation_euler.x = base_spin + df * rpm_now * rad_step
                sob.keyframe_insert(data_path="rotation_euler", index=0, frame=kf)
        scene.frame_set(frame)
        _setup_compositor_bloom(scene)
        return co
    else:
        if bg is not None:
            bg.inputs["Color"].default_value = (0.14, 0.16, 0.19, 1.0)
            bg.inputs["Strength"].default_value = 0.65
        s = span / 2.5
        for nm, off, pwr, sz in (("k",(2.2,-3.2,2.6),950.0,3.0),("f",(-2.8,-1.8,1.2),380.0,4.0),("r",(0.8,3.4,2.0),750.0,2.5)):
            ld = bpy.data.lights.new(nm, "AREA")
            ld.energy, ld.size = pwr * s * s, sz * s
            lo = bpy.data.objects.new(nm, ld)
            lo.location = center + Vector(off) * s
            lo.rotation_euler = (center - lo.location).to_track_quat("-Z", "Y").to_euler()
            scene.collection.objects.link(lo)
        cd = bpy.data.cameras.new("sb_modal_cam")
        cd.lens = 50.0
        cd.clip_start, cd.clip_end = max(span * 0.01, 0.005), span * 50.0
        co = bpy.data.objects.new("sb_modal_cam", cd)
        scene.collection.objects.link(co)
        scene.camera = co
        dist = span * 1.65
        elev = math.radians(22.0)
        az = math.radians(-35.0 + 360.0 * idx / max(total_frames, 1))
        hr = dist * math.cos(elev)
        co.location = center + Vector((math.cos(az) * hr, math.sin(az) * hr, dist * math.sin(elev)))
        co.rotation_euler = (center - co.location).to_track_quat("-Z", "Y").to_euler()
        return co

raw = sys.argv[sys.argv.index("--") + 1:]
ap = argparse.ArgumentParser()
ap.add_argument("--bundle-root", required=True)
ap.add_argument("--job-json", required=True)
ap.add_argument("--frames", required=True)
ap.add_argument("--all-frames", required=True)
ap.add_argument("--out-dir", required=True)
ap.add_argument("--report-json", required=True)
ap.add_argument("--detail-tier", default="hero")
ap.add_argument("--shot-mode", action="store_true")
args = ap.parse_args(raw)

t0 = time.monotonic()
broot = Path(args.bundle_root).resolve()
manifest = json.loads((broot / "manifest.json").read_text(encoding="utf-8"))
parts_spec = json.loads((broot / manifest["parts_spec_path"]).read_text(encoding="utf-8"))
job = json.loads(Path(args.job_json).read_text(encoding="utf-8"))
rc = job["render_config"]
if str(broot) not in sys.path:
    sys.path.insert(0, str(broot))
entry = _load("sb_modal_entry", broot / manifest["entrypoint"])
seed = int(manifest["deterministic_seed"])
sig = inspect.signature(entry.build_scene)

assigned = [int(x) for x in args.frames.split(",") if x.strip()]
all_f = [int(x) for x in args.all_frames.split(",") if x.strip()]
f_to_idx = {f: i for i, f in enumerate(all_f)}
out_dir = Path(args.out_dir).resolve()
out_dir.mkdir(parents=True, exist_ok=True)
ext_map = {"PNG": "png", "OPEN_EXR": "exr", "JPEG": "jpg"}
ext = ext_map.get(rc["output_format"], "png")

records = []
device_used = "CPU"
for f in assigned:
    kwargs = {}
    if "detail_tier" in sig.parameters: kwargs["detail_tier"] = args.detail_tier
    if "shot_mode" in sig.parameters: kwargs["shot_mode"] = bool(args.shot_mode)
    if "frame" in sig.parameters: kwargs["frame"] = f
    entry.build_scene(parts_spec, seed=seed, **kwargs)
    scene = bpy.context.scene
    _setup_lighting_and_camera(scene, parts_spec, bool(args.shot_mode), f, f_to_idx.get(f, 0), len(all_f))
    scene.render.engine = "CYCLES"
    device_used = _enable_cycles_gpu(scene)
    scene.cycles.samples = int(rc["samples"])
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.025
    scene.cycles.use_denoising = int(rc["samples"]) >= 16
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 3
    scene.cycles.volume_bounces = 2
    scene.cycles.seed = seed + f
    scene.render.resolution_x = int(rc["width"])
    scene.render.resolution_y = int(rc["height"])
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = rc["output_format"]
    if rc["output_format"] in {"PNG", "JPEG"}:
        scene.render.image_settings.color_mode = "RGB"
    scene.render.use_file_extension = False
    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    fname = f"frame_{f:04d}.{ext}"
    out_path = out_dir / fname
    scene.render.filepath = str(out_path)
    ft0 = time.monotonic()
    bpy.ops.render.render(write_still=True)
    records.append({
        "frame": f,
        "file": fname,
        "size_bytes": out_path.stat().st_size if out_path.is_file() else 0,
        "seconds": round(time.monotonic() - ft0, 3),
    })

Path(args.report_json).write_text(json.dumps({
    "ok": True,
    "blender_version": bpy.app.version_string,
    "device": device_used,
    "frames_rendered": records,
    "duration_seconds": round(time.monotonic() - t0, 3),
}, indent=2), encoding="utf-8")
'''


def _execute_modal_cloud_shards(
    *,
    bundle_bytes: bytes,
    bundle_sha256: str,
    job_data: dict[str, Any],
    shards: list[dict[str, Any]],
    all_frames: list[int],
    gpu: str,
    detail_tier: str,
    shot_mode: bool,
    blender_linux_url: str,
    timeout_seconds: int,
    show_progress: bool = False,
) -> tuple[list[dict[str, Any]], dict[str, bytes], dict[str, Any]]:
    """Provision ephemeral Modal GPU container(s), dispatch shards in parallel, and auto-teardown."""
    import modal  # type: ignore

    app = modal.App(f"specbuilder-render-{job_data['job_id']}")
    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}"
    image = (
        modal.Image.debian_slim(python_version=py_ver)
        .apt_install(
            "curl",
            "xz-utils",
            "libx11-6",
            "libxi6",
            "libxxf86vm1",
            "libxfixes3",
            "libxrender1",
            "libgl1",
            "libsm6",
            "libxkbcommon0",
            "libgomp1",
            "libegl1",
        )
        .run_commands(
            f"curl -fsSL {blender_linux_url} -o /tmp/blender.tar.xz "
            "&& mkdir -p /opt/blender "
            "&& tar -xf /tmp/blender.tar.xz -C /opt/blender --strip-components=1 "
            "&& ln -sf /opt/blender/blender /usr/local/bin/blender "
            "&& rm -f /tmp/blender.tar.xz "
            "&& blender --version"
        )
    )

    inner_script_src = _REMOTE_BLENDER_INNER_SCRIPT

    @app.function(
        image=image,
        gpu=gpu,
        timeout=max(120, int(timeout_seconds)),
        retries=int(job_data["safety"]["retry_limit"]),
        serialized=True,
    )
    def render_shard_worker(
        b_bytes: bytes,
        expected_sha: str,
        job_payload: dict[str, Any],
        shard_id: str,
        frames_list: list[int],
        all_frames_list: list[int],
        d_tier: str,
        s_mode: bool,
        inner_code: str,
    ) -> dict[str, Any]:
        import hashlib as _hl
        import json as _js
        import shutil as _sh
        import subprocess as _sp
        import tempfile as _tf
        import time as _tm
        import zipfile as _zf
        from pathlib import Path as _P

        wt0 = _tm.monotonic()
        actual_sha = _hl.sha256(b_bytes).hexdigest()
        if actual_sha != expected_sha:
            raise RuntimeError(f"Remote bundle SHA256 mismatch: {actual_sha} != {expected_sha}")

        work = _P(_tf.mkdtemp(prefix=f"sb_modal_{shard_id}_"))
        try:
            zpath = work / "bundle.zip"
            zpath.write_bytes(b_bytes)
            broot = work / "unpacked"
            broot.mkdir()
            with _zf.ZipFile(zpath, "r") as zf:
                zf.extractall(broot)

            jpath = work / "job.json"
            jpath.write_text(_js.dumps(job_payload), encoding="utf-8")
            script_path = work / "inner_render.py"
            script_path.write_text(inner_code, encoding="utf-8")
            out_dir = work / "frames"
            out_dir.mkdir()
            rep_path = work / "report.json"

            cmd = [
                "blender",
                "--background",
                "--factory-startup",
                "--python-exit-code",
                "1",
                "--python",
                str(script_path),
                "--",
                "--bundle-root",
                str(broot),
                "--job-json",
                str(jpath),
                "--frames",
                ",".join(str(f) for f in frames_list),
                "--all-frames",
                ",".join(str(f) for f in all_frames_list),
                "--out-dir",
                str(out_dir),
                "--report-json",
                str(rep_path),
                "--detail-tier",
                d_tier,
            ]
            if s_mode:
                cmd.append("--shot-mode")

            proc = _sp.run(cmd, capture_output=True, text=True, check=False)
            if proc.returncode != 0 or not rep_path.is_file():
                raise RuntimeError(
                    f"Remote Blender failed on {shard_id} (rc={proc.returncode})\n"
                    f"STDOUT:\n{proc.stdout[-1500:]}\nSTDERR:\n{proc.stderr[-1500:]}"
                )

            rep = _js.loads(rep_path.read_text(encoding="utf-8"))
            files_blob: dict[str, bytes] = {}
            for rec in rep.get("frames_rendered", []):
                fp = out_dir / rec["file"]
                if fp.is_file():
                    files_blob[rec["file"]] = fp.read_bytes()

            return {
                "shard_id": shard_id,
                "ok": True,
                "blender_version": rep.get("blender_version"),
                "device": rep.get("device"),
                "frames_rendered": rep.get("frames_rendered", []),
                "render_seconds": rep.get("duration_seconds", 0.0),
                "container_wall_seconds": round(_tm.monotonic() - wt0, 3),
                "files": files_blob,
            }
        finally:
            if work.exists():
                _sh.rmtree(work, ignore_errors=True)

    shard_results: list[dict[str, Any]] = []
    collected_files: dict[str, bytes] = {}
    cloud_teardown = {"ephemeral_app_stopped": False, "containers_dispatched": 0}

    # Ephemeral `with app.run():` guarantees automatic Modal container teardown on exit/exception!
    # Use Modal's native `.spawn()` + `.get()` on the main thread (never ThreadPoolExecutor around
    # synchronicity `.remote()`, which can deadlock Modal's event loop on Windows).
    import contextlib as _cl

    out_ctx = modal.enable_output() if show_progress else _cl.nullcontext()
    with out_ctx:
        with app.run():
            cloud_teardown["containers_dispatched"] = len(shards)
            if show_progress:
                print(f"[modal_runner] Spawning {len(shards)} parallel {gpu} shard(s)...", file=sys.stderr, flush=True)
            calls = [
                (
                    s["shard_id"],
                    render_shard_worker.spawn(
                        bundle_bytes,
                        bundle_sha256,
                        job_data,
                        s["shard_id"],
                        s["frames"],
                        all_frames,
                        detail_tier,
                        shot_mode,
                        inner_script_src,
                    ),
                )
                for s in shards
            ]
            for sid, call in calls:
                if show_progress:
                    print(f"[modal_runner] Waiting for {sid}...", file=sys.stderr, flush=True)
                res = call.get()
                files_map = res.pop("files", {})
                collected_files.update(files_map)
                shard_results.append(res)
                if show_progress:
                    print(
                        f"[modal_runner] Completed {sid}: device={res.get('device')} "
                        f"render={res.get('render_seconds')}s wall={res.get('container_wall_seconds')}s",
                        file=sys.stderr,
                        flush=True,
                    )
    cloud_teardown["ephemeral_app_stopped"] = True
    shard_results.sort(key=lambda r: r["shard_id"])
    return shard_results, collected_files, cloud_teardown


def run_modal_render(
    job_file: Path,
    *,
    workspace_root: Path | None = None,
    gpu: str = "L4",
    detail_tier: str = "hero",
    shot_mode: bool = False,
    skip_existing: bool = False,
    dry_run: bool = False,
    est_sec_per_frame: float | None = None,
    blender_linux_url: str = DEFAULT_BLENDER_LINUX_URL,
    show_progress: bool = False,
    contracts_dir: Path | None = None,
    dispatch_fn: Callable[..., tuple[list[dict[str, Any]], dict[str, bytes], dict[str, Any]]] | None = None,
) -> dict[str, Any]:
    """Validate render-job + bundle, enforce USD budget gate, dispatch Modal GPU shards, and guarantee teardown."""
    job_file = job_file.resolve()
    if not job_file.is_file():
        return {"ok": False, "errors": [{"code": "JOB_FILE_NOT_FOUND", "path": str(job_file), "message": "render-job.json not found"}]}

    proxy_info = configure_system_proxy()
    base_root = (workspace_root or job_file.parent).resolve()
    job_data = json.loads(job_file.read_text(encoding="utf-8"))

    cdir = shard_planner.find_contracts_dir(contracts_dir)
    val_job = _load_module("specbuilder_modal_validate_render_job", cdir / "validators" / "validate_render_job.py")
    val_bundle = _load_module("specbuilder_modal_validate_bundle", cdir / "validators" / "validate_bundle.py")

    # 1. Strict contract & safety gate check (auto_teardown: true, budget_cap > 0, etc.)
    job_issues, _ = val_job.validate_render_job_data(job_data)
    if job_issues:
        return {
            "ok": False,
            "stage": "render_job_contract_check",
            "proxy": proxy_info,
            "errors": [{"code": i.code, "path": i.path, "message": i.message} for i in job_issues],
            "teardown": {"executed": False, "workspace_cleaned": True, "ephemeral_app_stopped": True},
        }

    adapter = job_data["adapter"]
    if adapter != "modal":
        return {
            "ok": False,
            "stage": "adapter_routing",
            "proxy": proxy_info,
            "errors": [
                {
                    "code": "WRONG_ADAPTER",
                    "path": "$.adapter",
                    "message": f"modal_runner.py requires adapter='modal', got '{adapter}'",
                }
            ],
            "teardown": {"executed": False, "workspace_cleaned": True, "ephemeral_app_stopped": True},
        }

    # 2. Bundle existence & SHA256 verification
    bundle_path = (base_root / job_data["bundle_ref"]["path"]).resolve()
    if not bundle_path.is_file():
        return {
            "ok": False,
            "stage": "bundle_verify",
            "proxy": proxy_info,
            "errors": [{"code": "BUNDLE_NOT_FOUND", "path": job_data["bundle_ref"]["path"], "message": f"Bundle not found: {bundle_path}"}],
            "teardown": {"executed": False, "workspace_cleaned": True, "ephemeral_app_stopped": True},
        }

    actual_sha = _sha256_file(bundle_path)
    expected_sha = job_data["bundle_ref"]["sha256"]
    if actual_sha != expected_sha:
        return {
            "ok": False,
            "stage": "bundle_verify",
            "proxy": proxy_info,
            "errors": [
                {
                    "code": "BUNDLE_SHA256_MISMATCH",
                    "path": "$.bundle_ref.sha256",
                    "message": f"Bundle SHA256 mismatch: actual {actual_sha} != expected {expected_sha}",
                }
            ],
            "teardown": {"executed": False, "workspace_cleaned": True, "ephemeral_app_stopped": True},
        }

    # 3. Deterministic shard plan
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
            "proxy": proxy_info,
            "errors": plan["errors"],
            "teardown": {"executed": False, "workspace_cleaned": True, "ephemeral_app_stopped": True},
        }

    # 4. Pre-flight estimate() & hard safety.budget_cap gate
    est = estimate_modal_cost(
        job_data,
        gpu=gpu,
        pending_frame_count=len(plan["pending_frames"]),
        shard_count=plan["shard_count"],
        est_sec_per_frame=est_sec_per_frame,
    )
    if not est["ok"]:
        return {
            "ok": False,
            "stage": "budget_gate",
            "proxy": proxy_info,
            "estimate": est,
            "errors": est["errors"],
            "teardown": {"executed": False, "workspace_cleaned": True, "ephemeral_app_stopped": True},
        }

    # 5. Isolated unpack + validate_bundle.py + cloud dispatch with mandatory try/finally teardown
    scratch_dir = Path(tempfile.mkdtemp(prefix="specbuilder_modal_"))
    errors: list[dict[str, Any]] = []
    manifest_summary: dict[str, Any] = {}
    shard_results: list[dict[str, Any]] = []
    cloud_teardown: dict[str, Any] = {"ephemeral_app_stopped": True, "containers_dispatched": 0}
    wall_t0 = time.monotonic()
    actual_gpu_seconds = 0.0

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
                    "zip_size_bytes": bundle_path.stat().st_size,
                }

        if not errors and not dry_run and plan["shards"]:
            if dispatch_fn is None:
                try:
                    import modal as _modal_check  # type: ignore  # noqa: F401
                except ImportError:
                    errors.append(
                        {
                            "code": "MODAL_SDK_NOT_INSTALLED",
                            "path": "$.adapter",
                            "message": "Python package 'modal' is not installed. Run `pip install modal` and `modal setup`.",
                        }
                    )

            if not errors:
                bundle_bytes = bundle_path.read_bytes()
                timeout_sec = int(job_data["safety"]["max_wall_time_minutes"]) * 60
                runner = dispatch_fn or _execute_modal_cloud_shards
                dispatch_kwargs: dict[str, Any] = dict(
                    bundle_bytes=bundle_bytes,
                    bundle_sha256=actual_sha,
                    job_data=job_data,
                    shards=plan["shards"],
                    all_frames=plan["all_frames"],
                    gpu=est["gpu"],
                    detail_tier=detail_tier,
                    shot_mode=shot_mode,
                    blender_linux_url=blender_linux_url,
                    timeout_seconds=timeout_sec,
                )
                if dispatch_fn is None:
                    dispatch_kwargs["show_progress"] = show_progress
                shard_results, files_blob, cloud_teardown = runner(**dispatch_kwargs)
                output_dir.mkdir(parents=True, exist_ok=True)
                for fname, raw_bytes in sorted(files_blob.items()):
                    (output_dir / fname).write_bytes(raw_bytes)
                actual_gpu_seconds = sum(float(s.get("container_wall_seconds", 0.0)) for s in shard_results)
    except Exception as exc:
        errors.append({"code": "MODAL_DISPATCH_EXCEPTION", "path": str(bundle_path), "message": str(exc)})
    finally:
        if scratch_dir.exists():
            shutil.rmtree(scratch_dir, ignore_errors=True)
        teardown_info = {
            "executed": True,
            "auto_teardown_contract": bool(job_data["safety"]["auto_teardown"]),
            "workspace_cleaned": not scratch_dir.exists(),
            "scratch_dir": str(scratch_dir),
            "ephemeral_app_stopped": bool(cloud_teardown.get("ephemeral_app_stopped", True)),
            "containers_dispatched": int(cloud_teardown.get("containers_dispatched", 0)),
        }

    total_wall = round(time.monotonic() - wall_t0, 3)
    actual_cost_usd = round(actual_gpu_seconds * float(est["usd_per_second"]), 5) if not dry_run else 0.0

    return {
        "ok": len(errors) == 0 and teardown_info["workspace_cleaned"] and teardown_info["ephemeral_app_stopped"],
        "job_id": job_data["job_id"],
        "adapter": "modal",
        "gpu": est["gpu"],
        "detail_tier": detail_tier,
        "shot_mode": shot_mode,
        "dry_run": dry_run,
        "proxy": proxy_info,
        "bundle": manifest_summary,
        "output_dir": str(output_dir),
        "estimate": est,
        "plan": {
            "strategy": plan["strategy"],
            "total_frames": plan["total_frames"],
            "skipped_frames": plan["skipped_frames"],
            "pending_frames": plan["pending_frames"],
            "shard_count": plan["shard_count"],
        },
        "shards": shard_results,
        "billing_summary": {
            "wall_seconds": total_wall,
            "gpu_container_seconds": round(actual_gpu_seconds, 3),
            "estimated_actual_cost_usd": actual_cost_usd,
            "budget_cap_usd": est["budget_cap"],
        },
        "teardown": teardown_info,
        "errors": errors,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Execute a stateless headless Blender render job on Modal Cloud GPUs.")
    parser.add_argument("job_file", type=Path, help="Path to render-job.json (adapter must be 'modal')")
    parser.add_argument("--workspace-root", type=Path, default=None, help="Base directory for resolving bundle_ref.path and output_dir")
    parser.add_argument("--gpu", type=str, default="L4", choices=sorted(MODAL_GPU_USD_PER_SEC.keys()), help="Modal GPU tier (default: L4)")
    parser.add_argument("--detail-tier", type=str, default="hero", choices=["standard", "hero"])
    parser.add_argument("--shot-mode", action="store_true", help="Enable staging/test-stand/afterburner & shot.json camera curves")
    parser.add_argument("--skip-existing", action="store_true", help="Skip already-rendered non-empty frames")
    parser.add_argument("--dry-run", action="store_true", help="Run full preflight, budget estimate & teardown without launching cloud GPUs")
    parser.add_argument("--est-sec-per-frame", type=float, default=None, help="Optional measured benchmark seconds per frame for estimate()")
    parser.add_argument("--blender-linux-url", type=str, default=DEFAULT_BLENDER_LINUX_URL, help="Official Linux x64 Blender tarball URL for Modal image")
    parser.add_argument("--show-progress", action="store_true", help="Stream live Modal image build and container logs")
    parser.add_argument("--report-json", type=Path, default=None, help="Optional path to write clean JSON report")
    parser.add_argument("--contracts-dir", type=Path, default=None)
    args = parser.parse_args(argv)

    rep = run_modal_render(
        args.job_file,
        workspace_root=args.workspace_root,
        gpu=args.gpu,
        detail_tier=args.detail_tier,
        shot_mode=args.shot_mode,
        skip_existing=args.skip_existing,
        dry_run=args.dry_run,
        est_sec_per_frame=args.est_sec_per_frame,
        blender_linux_url=args.blender_linux_url,
        show_progress=args.show_progress,
        contracts_dir=args.contracts_dir,
    )
    payload = json.dumps(rep, ensure_ascii=False, indent=2)
    if args.report_json is not None:
        args.report_json.parent.mkdir(parents=True, exist_ok=True)
        args.report_json.write_text(payload + "\n", encoding="utf-8")
    print(payload)
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
