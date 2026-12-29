"""Multi-view diagnostic & L3 preview renderer for headless Blender 5.x (procedural-3d-build).

Supports:
  - Standard orthographic & 3/4 views (`front`, `back`, `side`, `top`, `q_front`, `q_back`)
  - Diagnostic shading modes: `--clay`, `--wire`, `--colors section|object`
  - Close-up inspection: `--focus x,y,z --zoom N`
  - Section filtering (binary fault isolation): `--sections 10_core,20_frame`
  - Atomic cross-platform render lockfile so parallel builders never starve the local GPU/CPU.

Pure Python 3.11+ standard library outer orchestrator + Blender Python --inner worker.
"""

from __future__ import annotations

import argparse
import colorsys
import hashlib
import importlib.util
import json
import math
import os
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import l2_geometry_check  # noqa: E402

STANDARD_VIEWS: dict[str, tuple[tuple[float, float, float], bool]] = {
    "front": ((0.0, -1.0, 0.0), True),
    "back": ((0.0, 1.0, 0.0), True),
    "side": ((1.0, 0.0, 0.0), True),
    "top": ((0.0, 0.0, 1.0), True),
    "q_front": ((0.85, -1.0, 0.45), False),
    "q_back": ((-0.85, 1.0, 0.45), False),
}


@contextmanager
def _acquire_render_lock(lock_path: Path, timeout_seconds: float = 120.0, stale_seconds: float = 600.0) -> Iterator[None]:
    """Atomic cross-platform file lock serializing local headless Blender preview renders."""
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + timeout_seconds
    fd: int | None = None
    while True:
        try:
            fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, f"pid={os.getpid()} time={time.time()}\n".encode("utf-8"))
            os.close(fd)
            fd = None
            break
        except FileExistsError:
            try:
                age = time.time() - lock_path.stat().st_mtime
                if age > stale_seconds:
                    lock_path.unlink(missing_ok=True)
                    continue
            except FileNotFoundError:
                continue
            if time.monotonic() >= deadline:
                raise TimeoutError(f"Timed out waiting for render lock: {lock_path}")
            time.sleep(0.15)
    try:
        yield
    finally:
        if fd is not None:
            os.close(fd)
        lock_path.unlink(missing_ok=True)


def render_previews(
    project_dir: Path,
    *,
    output_dir: Path,
    parts_spec_rel: str = "parts.json",
    entrypoint_rel: str = "build.py",
    views: list[str] | None = None,
    res: int = 512,
    samples: int = 12,
    seed: int = 42,
    clay: bool = False,
    wire: bool = False,
    colors: str = "",
    sections_filter: list[str] | None = None,
    focus: tuple[float, float, float] | None = None,
    zoom: float = 1.0,
    blender_bin: str | None = None,
    lock_file: Path | None = None,
    timeout_seconds: int = 180,
) -> dict[str, Any]:
    """Render deterministic diagnostic preview PNGs in headless Blender under a serial lock."""
    project_dir = project_dir.resolve()
    output_dir = output_dir.resolve()
    chosen_views = views or ["q_front", "side"]
    invalid_views = [v for v in chosen_views if v not in STANDARD_VIEWS]
    if invalid_views:
        return {"ok": False, "errors": [{"code": "INVALID_VIEW", "views": invalid_views, "message": f"Unknown views: {invalid_views}"}]}

    resolved_blender = l2_geometry_check.find_blender_binary(blender_bin)
    if not resolved_blender:
        return {"ok": False, "errors": [{"code": "BLENDER_NOT_FOUND", "message": "No Blender binary found"}]}

    eff_lock = lock_file or (Path(tempfile.gettempdir()) / "specbuilder_preview.lock")
    with _acquire_render_lock(eff_lock, timeout_seconds=float(timeout_seconds)):
        with tempfile.TemporaryDirectory(prefix="specbuilder_prev_") as tmp:
            report_path = Path(tmp) / "preview_report.json"
            cmd = [
                resolved_blender,
                "--background",
                "--factory-startup",
                "--python-exit-code",
                "1",
                "--python",
                str(Path(__file__).resolve()),
                "--",
                "--inner",
                "--project-dir",
                str(project_dir),
                "--parts-spec",
                parts_spec_rel,
                "--entrypoint",
                entrypoint_rel,
                "--output-dir",
                str(output_dir),
                "--views",
                ",".join(chosen_views),
                "--res",
                str(res),
                "--samples",
                str(samples),
                "--seed",
                str(seed),
                "--zoom",
                str(zoom),
                "--report-json",
                str(report_path),
            ]
            if clay:
                cmd.append("--clay")
            if wire:
                cmd.append("--wire")
            if colors:
                cmd.extend(["--colors", colors])
            if sections_filter:
                cmd.extend(["--sections", ",".join(sections_filter)])
            if focus is not None:
                cmd.extend(["--focus", f"{focus[0]},{focus[1]},{focus[2]}"])

            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_seconds, check=False)
            if proc.returncode != 0 or not report_path.is_file():
                return {
                    "ok": False,
                    "errors": [
                        {
                            "code": "PREVIEW_RENDER_FAILED",
                            "returncode": proc.returncode,
                            "message": f"Headless Blender preview render failed (rc={proc.returncode})",
                            "stderr_tail": proc.stderr[-1200:],
                        }
                    ],
                }
            return json.loads(report_path.read_text(encoding="utf-8"))


def render_dual_pass(
    project_dir: Path,
    *,
    output_dir: Path,
    render_pass: str,
    parts_spec_rel: str = "parts.json",
    entrypoint_rel: str = "build.py",
    views: list[str] | None = None,
    res: int = 512,
    samples: int = 12,
    seed: int = 42,
    sections_filter: list[str] | None = None,
    focus: tuple[float, float, float] | None = None,
    zoom: float = 1.0,
    blender_bin: str | None = None,
    lock_file: Path | None = None,
    timeout_seconds: int = 180,
) -> dict[str, Any]:
    """Render structured dual-pass review packs (`geometry` = clay + wire; `lookdev` = lit PBR material)."""
    if render_pass not in {"geometry", "lookdev"}:
        return {"ok": False, "errors": [{"code": "INVALID_PASS", "message": f"render_pass must be 'geometry' or 'lookdev', got '{render_pass}'"}]}

    out_root = output_dir.resolve()
    chosen_views = views or (["q_front", "side", "front", "top"] if render_pass == "geometry" else ["q_front", "q_back", "side"])
    sub_reports: dict[str, Any] = {}
    errors: list[dict[str, Any]] = []

    if render_pass == "geometry":
        clay_rep = render_previews(
            project_dir,
            output_dir=out_root / "clay",
            parts_spec_rel=parts_spec_rel,
            entrypoint_rel=entrypoint_rel,
            views=chosen_views,
            res=res,
            samples=samples,
            seed=seed,
            clay=True,
            sections_filter=sections_filter,
            focus=focus,
            zoom=zoom,
            blender_bin=blender_bin,
            lock_file=lock_file,
            timeout_seconds=timeout_seconds,
        )
        wire_rep = render_previews(
            project_dir,
            output_dir=out_root / "wire",
            parts_spec_rel=parts_spec_rel,
            entrypoint_rel=entrypoint_rel,
            views=chosen_views[:2],
            res=res,
            samples=max(4, samples // 2),
            seed=seed,
            wire=True,
            sections_filter=sections_filter,
            focus=focus,
            zoom=zoom,
            blender_bin=blender_bin,
            lock_file=lock_file,
            timeout_seconds=timeout_seconds,
        )
        sub_reports = {"clay": clay_rep, "wire": wire_rep}
        if not clay_rep.get("ok"):
            errors.extend(clay_rep.get("errors", []))
        if not wire_rep.get("ok"):
            errors.extend(wire_rep.get("errors", []))
    else:
        mat_rep = render_previews(
            project_dir,
            output_dir=out_root / "material",
            parts_spec_rel=parts_spec_rel,
            entrypoint_rel=entrypoint_rel,
            views=chosen_views,
            res=res,
            samples=samples,
            seed=seed,
            clay=False,
            wire=False,
            sections_filter=sections_filter,
            focus=focus,
            zoom=zoom,
            blender_bin=blender_bin,
            lock_file=lock_file,
            timeout_seconds=timeout_seconds,
        )
        sub_reports = {"material": mat_rep}
        if not mat_rep.get("ok"):
            errors.extend(mat_rep.get("errors", []))

    return {
        "ok": len(errors) == 0,
        "render_pass": render_pass,
        "output_dir": str(out_root),
        "passes": sub_reports,
        "errors": errors,
    }


def _make_flat_material(name: str, rgba: tuple[float, float, float, float], roughness: float = 0.65) -> Any:
    import bpy  # type: ignore

    mat = bpy.data.materials.new(name=name)
    if mat.node_tree is None:
        mat.use_nodes = True
    tree = mat.node_tree
    bsdf = next((n for n in tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        out = next((n for n in tree.nodes if n.type == "OUTPUT_MATERIAL"), None) or tree.nodes.new("ShaderNodeOutputMaterial")
        bsdf = tree.nodes.new("ShaderNodeBsdfPrincipled")
        tree.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    bsdf.inputs["Base Color"].default_value = rgba
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = 0.0
    return mat


def _hash_color(key: str) -> tuple[float, float, float, float]:
    h = int(hashlib.md5(key.encode("utf-8")).hexdigest()[:6], 16) / 0xFFFFFF
    r, g, b = colorsys.hsv_to_rgb((h * 0.61803398875 * 7.0) % 1.0, 0.65, 0.82)
    return (r**2.2, g**2.2, b**2.2, 1.0)


def _run_inner_preview(args: argparse.Namespace) -> int:
    import bpy  # type: ignore
    from mathutils import Vector  # type: ignore

    project_dir = args.project_dir.resolve()
    parts_spec = json.loads((project_dir / args.parts_spec).read_text(encoding="utf-8"))
    if str(project_dir) not in sys.path:
        sys.path.insert(0, str(project_dir))

    spec = importlib.util.spec_from_file_location("specbuilder_prev_entry", str(project_dir / args.entrypoint))
    assert spec is not None and spec.loader is not None
    entry_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(entry_mod)
    entry_mod.build_scene(parts_spec, seed=int(args.seed))

    # Optional section filter for binary fault isolation
    wanted_secs = {s.strip() for s in args.sections.split(",") if s.strip()} if args.sections else set()
    if wanted_secs:
        for coll in bpy.data.collections:
            if coll.name not in wanted_secs:
                for ob in coll.all_objects:
                    ob.hide_render = True

    meshes = [ob for ob in bpy.data.objects if ob.type == "MESH" and not ob.hide_render]
    if args.clay:
        clay_mat = _make_flat_material("sb_clay", (0.45, 0.45, 0.45, 1.0), roughness=0.78)
        for ob in meshes:
            ob.data.materials.clear()
            ob.data.materials.append(clay_mat)
    elif args.wire:
        wm = bpy.data.materials.new(name="sb_wire")
        if wm.node_tree is None:
            wm.use_nodes = True
        tree = wm.node_tree
        bsdf = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
        wf = tree.nodes.new("ShaderNodeWireframe")
        wf.use_pixel_size = True
        wf.inputs["Size"].default_value = 0.8
        mix = tree.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.inputs[6].default_value = (0.42, 0.44, 0.47, 1.0)
        mix.inputs[7].default_value = (0.02, 0.02, 0.03, 1.0)
        tree.links.new(wf.outputs["Fac"], mix.inputs[0])
        tree.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = 0.7
        for ob in meshes:
            ob.data.materials.clear()
            ob.data.materials.append(wm)
    elif args.colors in {"section", "object"}:
        made: dict[str, Any] = {}
        for ob in meshes:
            key = ob.name if args.colors == "object" else str(ob.get("spec_section_id") or (ob.users_collection[0].name if ob.users_collection else "root"))
            if key not in made:
                made[key] = _make_flat_material(f"sb_col_{key}", _hash_color(key), roughness=0.55)
            ob.data.materials.clear()
            ob.data.materials.append(made[key])

    scene = bpy.context.scene
    gb = parts_spec["global_bounds"]
    bmin, bmax = Vector(gb["min"]), Vector(gb["max"])
    center = (bmin + bmax) * 0.5
    span = max((bmax - bmin).length, 0.5)

    # Neutral studio lighting
    world = bpy.data.worlds.new("sb_prev_world")
    scene.world = world
    if world.node_tree is None:
        world.use_nodes = True
    bg = next((n for n in world.node_tree.nodes if n.type == "BACKGROUND"), None)
    if bg is not None:
        bg.inputs["Color"].default_value = (0.28, 0.30, 0.33, 1.0)
        bg.inputs["Strength"].default_value = 0.75

    s = span / 2.5
    for lname, off, power, lsize in (
        ("p_key", (2.2, -3.2, 2.5), 1100.0, 3.0),
        ("p_fill", (-2.8, -1.8, 1.2), 450.0, 4.0),
        ("p_rim", (0.8, 3.4, 2.2), 800.0, 2.5),
    ):
        li = bpy.data.lights.new(lname, "AREA")
        li.energy, li.size = power * s * s, lsize * s
        lo = bpy.data.objects.new(lname, li)
        lo.location = center + Vector(off) * s
        lo.rotation_euler = (center - lo.location).to_track_quat("-Z", "Y").to_euler()
        scene.collection.objects.link(lo)

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = int(args.samples)
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.use_denoising = False
    scene.cycles.seed = int(args.seed)
    scene.render.resolution_x = scene.render.resolution_y = int(args.res)
    scene.render.resolution_percentage = 100
    try:
        scene.render.image_settings.media_type = "IMAGE"
    except Exception:
        pass
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.use_file_extension = False

    focus_pt = Vector([float(x) for x in args.focus.split(",")]) if args.focus else center
    zoom = max(float(args.zoom), 0.1)
    eff_span = span * 1.15 / zoom

    cam_data = bpy.data.cameras.new("sb_prev_cam")
    cam_obj = bpy.data.objects.new("sb_prev_cam", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    out_dir = args.output_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    rendered: list[dict[str, Any]] = []

    for view_name in [v.strip() for v in args.views.split(",") if v.strip()]:
        direction, is_ortho = STANDARD_VIEWS[view_name]
        d = Vector(direction).normalized()
        if is_ortho:
            cam_data.type = "ORTHO"
            cam_data.ortho_scale = eff_span
            cam_obj.location = focus_pt + d * span * 4.0
        else:
            cam_data.type = "PERSP"
            cam_data.lens = 65.0
            cam_obj.location = focus_pt + d * (eff_span * 1.65)
        if abs(d.z) > 0.999:
            cam_obj.rotation_euler = Vector((0.0, 0.0, -1.0 if d.z > 0 else 1.0)).to_track_quat("-Z", "Y").to_euler()
        else:
            cam_obj.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
        cam_data.clip_start = max(span * 0.01, 0.005)
        cam_data.clip_end = span * 50.0

        out_path = out_dir / f"{view_name}.png"
        scene.render.filepath = str(out_path)
        t0 = time.monotonic()
        bpy.ops.render.render(write_still=True)
        rendered.append(
            {
                "view": view_name,
                "path": str(out_path),
                "size_bytes": out_path.stat().st_size,
                "seconds": round(time.monotonic() - t0, 3),
            }
        )

    rep = {
        "ok": True,
        "blender_version": bpy.app.version_string,
        "project_id": parts_spec.get("project_id", ""),
        "mode": "clay" if args.clay else ("wire" if args.wire else (f"colors:{args.colors}" if args.colors else "material")),
        "res": int(args.res),
        "samples": int(args.samples),
        "rendered": rendered,
        "errors": [],
    }
    args.report_json.write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


def main(argv: list[str] | None = None) -> int:
    raw = list(sys.argv[1:]) if argv is None else list(argv)
    if "--" in raw:
        raw = raw[raw.index("--") + 1 :]

    parser = argparse.ArgumentParser(description="Render deterministic multi-view diagnostic previews in headless Blender.")
    parser.add_argument("--inner", action="store_true")
    parser.add_argument("--project-dir", type=Path, required=True)
    parser.add_argument("--parts-spec", type=str, default="parts.json")
    parser.add_argument("--entrypoint", type=str, default="build.py")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--views", type=str, default="q_front,side")
    parser.add_argument("--res", type=int, default=512)
    parser.add_argument("--samples", type=int, default=12)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--clay", action="store_true")
    parser.add_argument("--wire", action="store_true")
    parser.add_argument("--pass", dest="render_pass", type=str, default="", choices=["", "geometry", "lookdev"], help="Structured dual-pass mode: geometry (clay+wire) or lookdev (material)")
    parser.add_argument("--colors", type=str, default="", choices=["", "section", "object"])
    parser.add_argument("--sections", type=str, default="")
    parser.add_argument("--focus", type=str, default="")
    parser.add_argument("--zoom", type=float, default=1.0)
    parser.add_argument("--blender-bin", type=str, default=None)
    parser.add_argument("--lock-file", type=Path, default=None)
    parser.add_argument("--report-json", type=Path, default=None)
    args = parser.parse_args(raw)

    if args.inner:
        return _run_inner_preview(args)

    focus_tuple: tuple[float, float, float] | None = None
    if args.focus:
        parts = [float(x.strip()) for x in args.focus.split(",")]
        focus_tuple = (parts[0], parts[1], parts[2])

    if args.render_pass:
        rep = render_dual_pass(
            args.project_dir,
            output_dir=args.output_dir,
            render_pass=args.render_pass,
            parts_spec_rel=args.parts_spec,
            entrypoint_rel=args.entrypoint,
            views=[v.strip() for v in args.views.split(",") if v.strip()],
            res=args.res,
            samples=args.samples,
            seed=args.seed,
            sections_filter=[s.strip() for s in args.sections.split(",") if s.strip()] if args.sections else None,
            focus=focus_tuple,
            zoom=args.zoom,
            blender_bin=args.blender_bin,
            lock_file=args.lock_file,
        )
    else:
        rep = render_previews(
            args.project_dir,
            output_dir=args.output_dir,
            parts_spec_rel=args.parts_spec,
            entrypoint_rel=args.entrypoint,
            views=[v.strip() for v in args.views.split(",") if v.strip()],
            res=args.res,
            samples=args.samples,
            seed=args.seed,
            clay=args.clay,
            wire=args.wire,
            colors=args.colors,
            sections_filter=[s.strip() for s in args.sections.split(",") if s.strip()] if args.sections else None,
            focus=focus_tuple,
            zoom=args.zoom,
            blender_bin=args.blender_bin,
            lock_file=args.lock_file,
        )
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
