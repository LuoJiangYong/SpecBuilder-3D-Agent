"""Headless Blender 5.x 3D-to-2D HLR vector engineering drawing & cross-section exporter.

Rebuilds the real 3D assembly from `parts.json` + `build.py` inside headless Blender, then:
  1. Projects true 3D silhouette & crease/feature edges onto orthographic Side (XZ), Front (YZ),
     Top (XY), and Axonometric ISO views.
  2. Performs exact raycast Hidden Line Removal (HLR) via Blender `mathutils.bvhtree.BVHTree`
     to separate visible solid engineering edges from occluded hidden dashed lines.
  3. Runs real geometric `bmesh.ops.bisect_plane` cross-section cuts (Section A-A XZ & Section B-B YZ)
     to emit exact internal wall/cavity section contours.
  4. Exports deterministic pure-vector SVG sheets (`drawing_orthographic.svg`, `drawing_section_aa.svg`)
     and a machine-readable `drawing_manifest.json` with measured bounds & SHA256 hashes.

Pure Python 3.11+ stdlib outer runner + Blender Python `--inner` worker.
Zero third-party add-ons required.
"""

from __future__ import annotations

import argparse
import hashlib
import html
import importlib.util
import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import l2_geometry_check  # noqa: E402


def _esc(text: str) -> str:
    return html.escape(str(text), quote=True)


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _fmt_coord(val: float, precision: int = 1) -> str:
    if precision <= 0:
        return str(int(round(val)))
    s = f"{val:.{precision}f}"
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return "0" if s == "-0" else s


def _compact_screen_segments(
    segs: list[tuple[float, float, float, float]],
    *,
    mu: Any,
    mv: Any,
    min_edge_px: float = 0.0,
    max_edges: int = 0,
    quantize_px: float = 0.5,
    precision: int = 1,
) -> tuple[str, int]:
    """Project, cull sub-pixel noise, deduplicate overlapping 2D edges, and emit compact SVG path."""
    if not segs:
        return "", 0
    min_sq = min_edge_px * min_edge_px
    inv_q = (1.0 / quantize_px) if quantize_px > 0 else 10.0
    seen: set[tuple[int, int, int, int]] = set()
    kept: list[tuple[float, float, float, float, float]] = []

    for u0, v0, u1, v1 in segs:
        x0, y0 = mu(u0), mv(v0)
        x1, y1 = mu(u1), mv(v1)
        dx = x1 - x0
        dy = y1 - y0
        lsq = dx * dx + dy * dy
        if lsq < min_sq or lsq < 1e-6:
            continue
        qx0, qy0 = int(round(x0 * inv_q)), int(round(y0 * inv_q))
        qx1, qy1 = int(round(x1 * inv_q)), int(round(y1 * inv_q))
        if qx0 == qx1 and qy0 == qy1:
            continue
        key = (qx0, qy0, qx1, qy1) if (qx0, qy0) <= (qx1, qy1) else (qx1, qy1, qx0, qy0)
        if key in seen:
            continue
        seen.add(key)
        kept.append((lsq, x0, y0, x1, y1))

    if max_edges > 0 and len(kept) > max_edges:
        # Preserve longest projected structural/silhouette edges when enforcing web SVG budget
        kept.sort(key=lambda item: item[0], reverse=True)
        kept = kept[:max_edges]

    d = " ".join(
        f"M{_fmt_coord(x0, precision)},{_fmt_coord(y0, precision)}L{_fmt_coord(x1, precision)},{_fmt_coord(y1, precision)}"
        for _lsq, x0, y0, x1, y1 in kept
    )
    return d, len(kept)


def export_2d_drawings_blender(
    project_dir: Path,
    *,
    output_dir: Path,
    parts_spec_rel: str = "parts.json",
    entrypoint_rel: str = "build.py",
    seed: int = 42,
    crease_angle_deg: float = 22.0,
    include_hidden_lines: bool = True,
    detail_profile: str = "web",
    min_edge_px: float | None = None,
    max_visible_edges: int | None = None,
    max_hidden_edges: int | None = None,
    blender_bin: str | None = None,
    timeout_seconds: int = 180,
) -> dict[str, Any]:
    """Run headless Blender to export real 3D->2D HLR orthographic & cross-section engineering SVGs."""
    project_dir = project_dir.resolve()
    output_dir = output_dir.resolve()
    if not (project_dir / parts_spec_rel).is_file():
        return {"ok": False, "errors": [{"code": "PARTS_FILE_NOT_FOUND", "message": f"Missing {project_dir / parts_spec_rel}"}]}

    resolved_blender = l2_geometry_check.find_blender_binary(blender_bin)
    if not resolved_blender:
        return {"ok": False, "errors": [{"code": "BLENDER_NOT_FOUND", "message": "No Blender binary found"}]}

    output_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="specbuilder_2ddraw_") as tmp:
        report_json = Path(tmp) / "drawing_report.json"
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
            "--seed",
            str(seed),
            "--crease-angle",
            str(crease_angle_deg),
            "--detail-profile",
            str(detail_profile),
            "--report-json",
            str(report_json),
        ]
        if not include_hidden_lines:
            cmd.append("--no-hidden-lines")
        if min_edge_px is not None:
            cmd.extend(["--min-edge-px", str(min_edge_px)])
        if max_visible_edges is not None:
            cmd.extend(["--max-visible-edges", str(max_visible_edges)])
        if max_hidden_edges is not None:
            cmd.extend(["--max-hidden-edges", str(max_hidden_edges)])

        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_seconds, check=False)
        if proc.returncode != 0 or not report_json.is_file():
            return {
                "ok": False,
                "errors": [
                    {
                        "code": "DRAWING_EXPORT_FAILED",
                        "returncode": proc.returncode,
                        "message": f"Headless Blender 2D drawing export failed (rc={proc.returncode})",
                        "stderr_tail": proc.stderr[-1500:],
                        "stdout_tail": proc.stdout[-1500:],
                    }
                ],
            }
        return json.loads(report_json.read_text(encoding="utf-8"))


def _make_view_basis(view_name: str) -> tuple[Any, Any, Any]:
    """Return orthonormal (u_axis, v_axis, view_dir_toward_camera) in Blender +Z up world."""
    from mathutils import Vector  # type: ignore

    if view_name == "side_xz":
        return Vector((1.0, 0.0, 0.0)), Vector((0.0, 0.0, 1.0)), Vector((0.0, -1.0, 0.0))
    if view_name == "front_yz":
        return Vector((0.0, 1.0, 0.0)), Vector((0.0, 0.0, 1.0)), Vector((1.0, 0.0, 0.0))
    if view_name == "top_xy":
        return Vector((1.0, 0.0, 0.0)), Vector((0.0, 1.0, 0.0)), Vector((0.0, 0.0, 1.0))
    # iso_34 axonometric
    vdir = Vector((0.75, -0.85, 0.55)).normalized()
    up = Vector((0.0, 0.0, 1.0))
    u = up.cross(vdir).normalized()
    v = vdir.cross(u).normalized()
    return u, v, vdir


def _extract_hlr_view_edges(
    part_bmeshes: list[tuple[str, Any]],
    scene_bvh: Any,
    *,
    view_name: str,
    crease_rad: float,
    ray_span: float,
    ray_eps: float,
    include_hidden: bool,
) -> dict[str, Any]:
    """Extract silhouette & crease edges and classify visible vs hidden using BVHTree raycast."""
    u_ax, v_ax, cam_dir = _make_view_basis(view_name)
    ray_dir = -cam_dir  # Cast from far camera plane toward the model

    vis_segs: list[tuple[float, float, float, float]] = []
    hid_segs: list[tuple[float, float, float, float]] = []
    u_min = float("inf")
    u_max = float("-inf")
    v_min = float("inf")
    v_max = float("-inf")

    for _pid, bm in part_bmeshes:
        for edge in bm.edges:
            lfaces = edge.link_faces
            if len(lfaces) == 0:
                continue
            is_feature = False
            if len(lfaces) == 1:
                is_feature = True
            elif len(lfaces) == 2:
                n0 = lfaces[0].normal
                n1 = lfaces[1].normal
                d0 = n0.dot(cam_dir)
                d1 = n1.dot(cam_dir)
                # Silhouette edge (front vs back face relative to view)
                if (d0 >= 0.0 and d1 < 0.0) or (d1 >= 0.0 and d0 < 0.0):
                    is_feature = True
                else:
                    # Sharp crease edge (or material seam)
                    ang = edge.calc_face_angle(0.0)
                    if ang >= crease_rad or lfaces[0].material_index != lfaces[1].material_index:
                        is_feature = True
            else:
                is_feature = True

            if not is_feature:
                continue

            p0 = edge.verts[0].co
            p1 = edge.verts[1].co
            u0, v0 = p0.dot(u_ax), p0.dot(v_ax)
            u1, v1 = p1.dot(u_ax), p1.dot(v_ax)
            if (u1 - u0) ** 2 + (v1 - v0) ** 2 < 1e-10:
                continue

            u_min = min(u_min, u0, u1)
            u_max = max(u_max, u0, u1)
            v_min = min(v_min, v0, v1)
            v_max = max(v_max, v0, v1)

            # Raycast visibility test at 1 or 3 sample points along the edge
            mid = (p0 + p1) * 0.5
            visible = False
            for t in (0.5, 0.22, 0.78):
                pt = p0.lerp(p1, t)
                origin = pt + cam_dir * ray_span
                hit_loc, _hit_norm, _hit_idx, hit_dist = scene_bvh.ray_cast(origin, ray_dir)
                if hit_loc is None or hit_dist is None:
                    visible = True
                    break
                # Visible if first hit is at or behind pt (within ray_eps)
                if hit_dist >= ray_span - ray_eps:
                    visible = True
                    break

            seg = (u0, v0, u1, v1)
            if visible:
                vis_segs.append(seg)
            elif include_hidden:
                hid_segs.append(seg)

    if u_min == float("inf"):
        u_min, u_max, v_min, v_max = 0.0, 1.0, 0.0, 1.0

    return {
        "view": view_name,
        "visible_segments": vis_segs,
        "hidden_segments": hid_segs,
        "bounds_2d": {"u_min": u_min, "u_max": u_max, "v_min": v_min, "v_max": v_max},
    }


def _extract_bisect_section_edges(
    world_meshes: list[tuple[str, list[tuple[float, float, float]], list[tuple[int, int, int]]]],
    *,
    plane_co: tuple[float, float, float],
    plane_no: tuple[float, float, float],
    u_axis: tuple[float, float, float],
    v_axis: tuple[float, float, float],
) -> dict[str, Any]:
    """Run real bmesh.ops.bisect_plane on evaluated meshes to extract exact cross-section cut edges."""
    import bmesh  # type: ignore
    from mathutils import Vector  # type: ignore

    pco = Vector(plane_co)
    pno = Vector(plane_no).normalized()
    u_ax = Vector(u_axis).normalized()
    v_ax = Vector(v_axis).normalized()

    cut_segs_by_part: dict[str, list[tuple[float, float, float, float]]] = {}
    u_min = float("inf")
    u_max = float("-inf")
    v_min = float("inf")
    v_max = float("-inf")
    total_segs = 0

    for pid, verts, tris in world_meshes:
        bm = bmesh.new()
        bm_verts = [bm.verts.new(v) for v in verts]
        bm.verts.ensure_lookup_table()
        for t in tris:
            try:
                bm.faces.new((bm_verts[t[0]], bm_verts[t[1]], bm_verts[t[2]]))
            except ValueError:
                pass
        geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
        res = bmesh.ops.bisect_plane(
            bm,
            geom=geom,
            dist=1e-6,
            plane_co=pco,
            plane_no=pno,
            use_snap_center=False,
            clear_outer=False,
            clear_inner=False,
        )
        segs: list[tuple[float, float, float, float]] = []
        for elem in res.get("geom_cut", []):
            if isinstance(elem, bmesh.types.BMEdge):
                a, b = elem.verts[0].co, elem.verts[1].co
                u0, v0 = a.dot(u_ax), a.dot(v_ax)
                u1, v1 = b.dot(u_ax), b.dot(v_ax)
                if (u1 - u0) ** 2 + (v1 - v0) ** 2 < 1e-10:
                    continue
                segs.append((u0, v0, u1, v1))
                u_min = min(u_min, u0, u1)
                u_max = max(u_max, u0, u1)
                v_min = min(v_min, v0, v1)
                v_max = max(v_max, v0, v1)
        bm.free()
        if segs:
            cut_segs_by_part[pid] = segs
            total_segs += len(segs)

    if u_min == float("inf"):
        u_min, u_max, v_min, v_max = 0.0, 1.0, 0.0, 1.0

    return {
        "total_cut_segments": total_segs,
        "parts_cut": sorted(cut_segs_by_part.keys()),
        "segments_by_part": cut_segs_by_part,
        "bounds_2d": {"u_min": u_min, "u_max": u_max, "v_min": v_min, "v_max": v_max},
    }


def _render_vector_panel(
    *,
    title: str,
    subtitle: str,
    box_x: float,
    box_y: float,
    box_w: float,
    box_h: float,
    visible_segs: list[tuple[float, float, float, float]],
    hidden_segs: list[tuple[float, float, float, float]],
    bounds_2d: dict[str, float],
    unit_suffix: str,
    show_dims: bool = True,
    stroke_visible: str = "#F8FAFC",
    stroke_width_vis: float = 1.25,
    min_edge_px_vis: float = 1.25,
    min_edge_px_hid: float = 2.5,
    max_visible_edges: int = 5500,
    max_hidden_edges: int = 1800,
    quantize_px: float = 0.5,
    coord_precision: int = 1,
    stats_out: dict[str, int] | None = None,
) -> list[str]:
    u_min, u_max = bounds_2d["u_min"], bounds_2d["u_max"]
    v_min, v_max = bounds_2d["v_min"], bounds_2d["v_max"]
    u_span = max(u_max - u_min, 1e-6)
    v_span = max(v_max - v_min, 1e-6)

    pad_l, pad_r, pad_t, pad_b = 56.0, 26.0, 44.0, 46.0
    iw = box_w - pad_l - pad_r
    ih = box_h - pad_t - pad_b
    scale = min(iw / u_span, ih / v_span) * 0.88
    u_mid = 0.5 * (u_min + u_max)
    v_mid = 0.5 * (v_min + v_max)
    cx = box_x + pad_l + iw * 0.5
    cy = box_y + pad_t + ih * 0.5

    def mu(u: float) -> float:
        return cx + (u - u_mid) * scale

    def mv(v: float) -> float:
        return cy - (v - v_mid) * scale

    out: list[str] = [
        f'<rect x="{box_x:.1f}" y="{box_y:.1f}" width="{box_w:.1f}" height="{box_h:.1f}" fill="#0B192C" stroke="#254E70" stroke-width="1.4" rx="6" />',
        f'<text x="{box_x + 14:.1f}" y="{box_y + 24:.1f}" fill="#E2E8F0" font-size="13" font-weight="bold">{_esc(title)}</text>',
        f'<text x="{box_x + box_w - 14:.1f}" y="{box_y + 24:.1f}" fill="#7DD3FC" font-size="10.5" text-anchor="end">{_esc(subtitle)}</text>',
    ]

    # Centerlines through origin if inside bounds
    gx0, gx1 = mu(u_min), mu(u_max)
    gy0, gy1 = mv(v_max), mv(v_min)
    if u_min <= 0.0 <= u_max:
        zx = mu(0.0)
        out.append(f'<line x1="{zx:.1f}" y1="{gy0 - 8:.1f}" x2="{zx:.1f}" y2="{gy1 + 8:.1f}" stroke="#1E3A5F" stroke-width="1" stroke-dasharray="8 3 2 3" />')
    if v_min <= 0.0 <= v_max:
        zy = mv(0.0)
        out.append(f'<line x1="{gx0 - 8:.1f}" y1="{zy:.1f}" x2="{gx1 + 8:.1f}" y2="{zy:.1f}" stroke="#1E3A5F" stroke-width="1" stroke-dasharray="8 3 2 3" />')

    # Batch hidden lines into single <path> with screen-space dedup & culling for compact fast SVG
    d_hid, n_hid = _compact_screen_segments(
        hidden_segs,
        mu=mu,
        mv=mv,
        min_edge_px=min_edge_px_hid,
        max_edges=max_hidden_edges,
        quantize_px=quantize_px,
        precision=coord_precision,
    )
    if d_hid:
        out.append(f'<path d="{d_hid}" fill="none" stroke="#475569" stroke-width="0.65" stroke-dasharray="4 3" stroke-opacity="0.7" />')

    d_vis, n_vis = _compact_screen_segments(
        visible_segs,
        mu=mu,
        mv=mv,
        min_edge_px=min_edge_px_vis,
        max_edges=max_visible_edges,
        quantize_px=quantize_px,
        precision=coord_precision,
    )
    if d_vis:
        out.append(f'<path d="{d_vis}" fill="none" stroke="{stroke_visible}" stroke-width="{stroke_width_vis}" stroke-linecap="round" />')

    if stats_out is not None:
        stats_out["emitted_visible"] = n_vis
        stats_out["emitted_hidden"] = n_hid

    if show_dims:
        dim_y = gy1 + 20.0
        out.append(f'<line x1="{gx0:.2f}" y1="{dim_y:.2f}" x2="{gx1:.2f}" y2="{dim_y:.2f}" stroke="#38BDF8" stroke-width="1" />')
        out.append(f'<line x1="{gx0:.2f}" y1="{gy1 + 4:.2f}" x2="{gx0:.2f}" y2="{dim_y + 4:.2f}" stroke="#38BDF8" stroke-width="0.8" />')
        out.append(f'<line x1="{gx1:.2f}" y1="{gy1 + 4:.2f}" x2="{gx1:.2f}" y2="{dim_y + 4:.2f}" stroke="#38BDF8" stroke-width="0.8" />')
        out.append(
            f'<text x="{0.5 * (gx0 + gx1):.2f}" y="{dim_y + 13:.2f}" fill="#BAE6FD" font-size="10" text-anchor="middle">'
            f'{u_span:.3f} {unit_suffix}</text>'
        )
        dim_x = gx0 - 16.0
        out.append(f'<line x1="{dim_x:.2f}" y1="{gy0:.2f}" x2="{dim_x:.2f}" y2="{gy1:.2f}" stroke="#38BDF8" stroke-width="1" />')
        out.append(f'<line x1="{dim_x - 4:.2f}" y1="{gy0:.2f}" x2="{gx0 - 4:.2f}" y2="{gy0:.2f}" stroke="#38BDF8" stroke-width="0.8" />')
        out.append(f'<line x1="{dim_x - 4:.2f}" y1="{gy1:.2f}" x2="{gx0 - 4:.2f}" y2="{gy1:.2f}" stroke="#38BDF8" stroke-width="0.8" />')
        out.append(
            f'<text x="{dim_x - 5:.2f}" y="{0.5 * (gy0 + gy1):.2f}" fill="#BAE6FD" font-size="10" text-anchor="middle" '
            f'transform="rotate(-90 {dim_x - 5:.2f} {0.5 * (gy0 + gy1):.2f})">{v_span:.3f} {unit_suffix}</text>'
        )
    return out


def _run_inner_export(args: argparse.Namespace) -> int:
    import bmesh  # type: ignore
    import bpy  # type: ignore
    from mathutils import Vector  # type: ignore
    from mathutils.bvhtree import BVHTree  # type: ignore

    project_dir = args.project_dir.resolve()
    parts_spec = json.loads((project_dir / args.parts_spec).read_text(encoding="utf-8-sig"))
    if str(project_dir) not in sys.path:
        sys.path.insert(0, str(project_dir))

    spec = importlib.util.spec_from_file_location("specbuilder_2d_entry", str(project_dir / args.entrypoint))
    assert spec is not None and spec.loader is not None
    entry_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(entry_mod)
    entry_mod.build_scene(parts_spec, seed=int(args.seed))

    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()

    # Build evaluated world-space bmeshes + combined scene BVHTree for HLR raycasting
    part_bmeshes: list[tuple[str, Any]] = []
    world_meshes_raw: list[tuple[str, list[tuple[float, float, float]], list[tuple[int, int, int]]]] = []
    all_verts: list[Vector] = []
    all_tris: list[tuple[int, int, int]] = []
    wmin = [float("inf"), float("inf"), float("inf")]
    wmax = [float("-inf"), float("-inf"), float("-inf")]

    for obj in sorted((o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: o.name):
        ev = obj.evaluated_get(dg)
        me = ev.to_mesh()
        me.calc_loop_triangles()
        mw = obj.matrix_world

        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.transform(bm, matrix=mw, verts=bm.verts)
        bm.normal_update()
        part_bmeshes.append((obj.name, bm))

        v_offset = len(all_verts)
        obj_verts: list[tuple[float, float, float]] = []
        for v in me.vertices:
            wp = mw @ v.co
            all_verts.append(wp)
            obj_verts.append((wp.x, wp.y, wp.z))
            for k in range(3):
                wmin[k] = min(wmin[k], wp[k])
                wmax[k] = max(wmax[k], wp[k])
        obj_tris: list[tuple[int, int, int]] = []
        for lt in me.loop_triangles:
            i0, i1, i2 = lt.vertices[0], lt.vertices[1], lt.vertices[2]
            obj_tris.append((i0, i1, i2))
            all_tris.append((v_offset + i0, v_offset + i1, v_offset + i2))
        world_meshes_raw.append((obj.name, obj_verts, obj_tris))
        ev.to_mesh_clear()

    scene_bvh = BVHTree.FromPolygons(all_verts, all_tris)
    span = max(math.sqrt(sum((wmax[k] - wmin[k]) ** 2 for k in range(3))), 0.1)
    ray_span = span * 5.0
    ray_eps = max(span * 0.004, 1e-4)
    crease_rad = math.radians(float(args.crease_angle))
    include_hidden = not bool(args.no_hidden_lines)

    views_data: dict[str, dict[str, Any]] = {}
    for vname in ("side_xz", "front_yz", "top_xy", "iso_34"):
        views_data[vname] = _extract_hlr_view_edges(
            part_bmeshes,
            scene_bvh,
            view_name=vname,
            crease_rad=crease_rad,
            ray_span=ray_span,
            ray_eps=ray_eps,
            include_hidden=include_hidden,
        )

    for _pid, bm in part_bmeshes:
        bm.free()

    # Cross-section cuts through world-bounds center (Section A-A: XZ at y=mid, Section B-B: YZ at x=mid)
    mid = [(wmin[k] + wmax[k]) * 0.5 for k in range(3)]
    sec_aa = _extract_bisect_section_edges(
        world_meshes_raw,
        plane_co=(mid[0], mid[1], mid[2]),
        plane_no=(0.0, 1.0, 0.0),
        u_axis=(1.0, 0.0, 0.0),
        v_axis=(0.0, 0.0, 1.0),
    )
    sec_bb = _extract_bisect_section_edges(
        world_meshes_raw,
        plane_co=(mid[0], mid[1], mid[2]),
        plane_no=(1.0, 0.0, 0.0),
        u_axis=(0.0, 1.0, 0.0),
        v_axis=(0.0, 0.0, 1.0),
    )

    proj = parts_spec.get("project_id", "unknown")
    units = parts_spec.get("units", "meters")
    unit_suffix = "m" if units == "meters" else "mm"
    out_dir = args.output_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    profile = str(getattr(args, "detail_profile", "web") or "web").lower()
    if profile == "full":
        eff_min_vis = float(args.min_edge_px) if args.min_edge_px is not None else 0.0
        eff_min_hid = eff_min_vis
        eff_max_vis = int(args.max_visible_edges) if args.max_visible_edges is not None else 0
        eff_max_hid = int(args.max_hidden_edges) if args.max_hidden_edges is not None else 0
        eff_quant = 0.05
        eff_prec = 2
    else:
        profile = "web"
        eff_min_vis = float(args.min_edge_px) if args.min_edge_px is not None else 1.25
        eff_min_hid = max(eff_min_vis * 2.0, 2.5)
        eff_max_vis = int(args.max_visible_edges) if args.max_visible_edges is not None else 5500
        eff_max_hid = int(args.max_hidden_edges) if args.max_hidden_edges is not None else 1800
        eff_quant = 0.5
        eff_prec = 1

    panel_emit_stats: dict[str, dict[str, int]] = {vn: {} for vn in ("side_xz", "front_yz", "top_xy", "iso_34")}

    # 1. Orthographic + ISO 4-panel HLR Engineering Drawing SVG
    cw, ch = 1400, 960
    ortho_svg: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{cw}" height="{ch}" viewBox="0 0 {cw} {ch}">',
        '<defs><style>text { font-family: "Consolas", "DejaVu Sans Mono", monospace; }</style></defs>',
        f'<rect x="0" y="0" width="{cw}" height="{ch}" fill="#07111F" />',
        f'<rect x="14" y="14" width="{cw - 28}" height="{ch - 28}" fill="none" stroke="#38BDF8" stroke-width="1.8" rx="8" />',
        f'<text x="32" y="46" fill="#F8FAFC" font-size="19" font-weight="bold">3D-TO-2D HLR ENGINEERING DRAWING // {_esc(proj.upper())}</text>',
        f'<text x="32" y="66" fill="#7DD3FC" font-size="11">Blender {bpy.app.version_string} Real Mesh Projection [{profile}] (Solid=Visible, Dashed=Hidden) | '
        f'Measured: X={wmax[0]-wmin[0]:.3f} Y={wmax[1]-wmin[1]:.3f} Z={wmax[2]-wmin[2]:.3f} {unit_suffix}</text>',
        '<line x1="28" y1="78" x2="1372" y2="78" stroke="#1E3A5F" stroke-width="1.2" />',
    ]
    ortho_svg.extend(
        _render_vector_panel(
            title="SIDE ELEVATION (XZ — HLR)",
            subtitle=f"vis={len(views_data['side_xz']['visible_segments'])} hid={len(views_data['side_xz']['hidden_segments'])}",
            box_x=28, box_y=92, box_w=760, box_h=410,
            visible_segs=views_data["side_xz"]["visible_segments"],
            hidden_segs=views_data["side_xz"]["hidden_segments"],
            bounds_2d=views_data["side_xz"]["bounds_2d"],
            unit_suffix=unit_suffix,
            min_edge_px_vis=eff_min_vis,
            min_edge_px_hid=eff_min_hid,
            max_visible_edges=eff_max_vis,
            max_hidden_edges=eff_max_hid,
            quantize_px=eff_quant,
            coord_precision=eff_prec,
            stats_out=panel_emit_stats["side_xz"],
        )
    )
    ortho_svg.extend(
        _render_vector_panel(
            title="FRONT ELEVATION (YZ — HLR)",
            subtitle=f"vis={len(views_data['front_yz']['visible_segments'])} hid={len(views_data['front_yz']['hidden_segments'])}",
            box_x=804, box_y=92, box_w=568, box_h=410,
            visible_segs=views_data["front_yz"]["visible_segments"],
            hidden_segs=views_data["front_yz"]["hidden_segments"],
            bounds_2d=views_data["front_yz"]["bounds_2d"],
            unit_suffix=unit_suffix,
            min_edge_px_vis=eff_min_vis,
            min_edge_px_hid=eff_min_hid,
            max_visible_edges=eff_max_vis,
            max_hidden_edges=eff_max_hid,
            quantize_px=eff_quant,
            coord_precision=eff_prec,
            stats_out=panel_emit_stats["front_yz"],
        )
    )
    ortho_svg.extend(
        _render_vector_panel(
            title="TOP PLAN VIEW (XY — HLR)",
            subtitle=f"vis={len(views_data['top_xy']['visible_segments'])} hid={len(views_data['top_xy']['hidden_segments'])}",
            box_x=28, box_y=518, box_w=760, box_h=410,
            visible_segs=views_data["top_xy"]["visible_segments"],
            hidden_segs=views_data["top_xy"]["hidden_segments"],
            bounds_2d=views_data["top_xy"]["bounds_2d"],
            unit_suffix=unit_suffix,
            min_edge_px_vis=eff_min_vis,
            min_edge_px_hid=eff_min_hid,
            max_visible_edges=eff_max_vis,
            max_hidden_edges=eff_max_hid,
            quantize_px=eff_quant,
            coord_precision=eff_prec,
            stats_out=panel_emit_stats["top_xy"],
        )
    )
    ortho_svg.extend(
        _render_vector_panel(
            title="ISOMETRIC 3/4 VIEW (HLR)",
            subtitle=f"vis={len(views_data['iso_34']['visible_segments'])} | parts={len(world_meshes_raw)}",
            box_x=804, box_y=518, box_w=568, box_h=410,
            visible_segs=views_data["iso_34"]["visible_segments"],
            hidden_segs=views_data["iso_34"]["hidden_segments"],
            bounds_2d=views_data["iso_34"]["bounds_2d"],
            unit_suffix=unit_suffix,
            show_dims=False,
            min_edge_px_vis=eff_min_vis,
            min_edge_px_hid=eff_min_hid,
            max_visible_edges=eff_max_vis,
            max_hidden_edges=eff_max_hid,
            quantize_px=eff_quant,
            coord_precision=eff_prec,
            stats_out=panel_emit_stats["iso_34"],
        )
    )
    ortho_svg.append("</svg>")
    ortho_text = "\n".join(ortho_svg) + "\n"
    ortho_path = out_dir / "drawing_orthographic.svg"
    ortho_path.write_text(ortho_text, encoding="utf-8")

    # 2. Cross-Section A-A (XZ) & B-B (YZ) Vector Drawing SVG
    aa_all_segs = [s for segs in sec_aa["segments_by_part"].values() for s in segs]
    bb_all_segs = [s for segs in sec_bb["segments_by_part"].values() for s in segs]
    sec_svg: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{cw}" height="{ch}" viewBox="0 0 {cw} {ch}">',
        '<defs><style>text { font-family: "Consolas", "DejaVu Sans Mono", monospace; }</style></defs>',
        f'<rect x="0" y="0" width="{cw}" height="{ch}" fill="#07111F" />',
        f'<rect x="14" y="14" width="{cw - 28}" height="{ch - 28}" fill="none" stroke="#38BDF8" stroke-width="1.8" rx="8" />',
        f'<text x="32" y="46" fill="#F8FAFC" font-size="19" font-weight="bold">REAL 3D BISECT CROSS-SECTIONS (A-A &amp; B-B) // {_esc(proj.upper())}</text>',
        f'<text x="32" y="66" fill="#7DD3FC" font-size="11">Section A-A (XZ @ y={mid[1]:.3f}): {sec_aa["total_cut_segments"]} cut edges across {len(sec_aa["parts_cut"])} parts | '
        f'Section B-B (YZ @ x={mid[0]:.3f}): {sec_bb["total_cut_segments"]} cut edges across {len(sec_bb["parts_cut"])} parts</text>',
        '<line x1="28" y1="78" x2="1372" y2="78" stroke="#1E3A5F" stroke-width="1.2" />',
    ]
    sec_svg.extend(
        _render_vector_panel(
            title=f"SECTION A-A (XZ CUT @ Y={mid[1]:.3f} {unit_suffix})",
            subtitle=f"{len(sec_aa['parts_cut'])} parts intersected",
            box_x=28, box_y=92, box_w=660, box_h=780,
            visible_segs=aa_all_segs,
            hidden_segs=views_data["side_xz"]["visible_segments"],
            bounds_2d=views_data["side_xz"]["bounds_2d"],
            unit_suffix=unit_suffix,
            stroke_visible="#38BDF8",
            stroke_width_vis=2.0,
            min_edge_px_vis=min(eff_min_vis, 0.75),
            min_edge_px_hid=max(eff_min_vis * 1.5, 1.8) if profile == "web" else eff_min_hid,
            max_visible_edges=0 if profile == "full" else 6000,
            max_hidden_edges=0 if profile == "full" else 2800,
            quantize_px=eff_quant,
            coord_precision=eff_prec,
        )
    )
    sec_svg.extend(
        _render_vector_panel(
            title=f"SECTION B-B (YZ CUT @ X={mid[0]:.3f} {unit_suffix})",
            subtitle=f"{len(sec_bb['parts_cut'])} parts intersected",
            box_x=712, box_y=92, box_w=660, box_h=780,
            visible_segs=bb_all_segs,
            hidden_segs=views_data["front_yz"]["visible_segments"],
            bounds_2d=views_data["front_yz"]["bounds_2d"],
            unit_suffix=unit_suffix,
            stroke_visible="#34D399",
            stroke_width_vis=2.0,
            min_edge_px_vis=min(eff_min_vis, 0.75),
            min_edge_px_hid=max(eff_min_vis * 1.5, 1.8) if profile == "web" else eff_min_hid,
            max_visible_edges=0 if profile == "full" else 6000,
            max_hidden_edges=0 if profile == "full" else 2800,
            quantize_px=eff_quant,
            coord_precision=eff_prec,
        )
    )
    sec_svg.append(
        f'<text x="32" y="908" fill="#94A3B8" font-size="10">Cut parts A-A: {_esc(", ".join(sec_aa["parts_cut"][:12]))} | '
        f'Cut parts B-B: {_esc(", ".join(sec_bb["parts_cut"][:12]))}</text>'
    )
    sec_svg.append("</svg>")
    sec_text = "\n".join(sec_svg) + "\n"
    sec_path = out_dir / "drawing_section_aa.svg"
    sec_path.write_text(sec_text, encoding="utf-8")

    # Write drawing_manifest.json
    manifest: dict[str, Any] = {
        "ok": True,
        "schema_version": "1.0.0",
        "project_id": proj,
        "engine": f"blender_{bpy.app.version_string}",
        "detail_profile": profile,
        "units": units,
        "measured_world_bounds": {
            "min": [round(x, 6) for x in wmin],
            "max": [round(x, 6) for x in wmax],
            "span": [round(wmax[k] - wmin[k], 6) for k in range(3)],
        },
        "views": {
            vn: {
                "visible_edges": len(vd["visible_segments"]),
                "hidden_edges": len(vd["hidden_segments"]),
                "emitted_visible_edges": panel_emit_stats[vn].get("emitted_visible", len(vd["visible_segments"])),
                "emitted_hidden_edges": panel_emit_stats[vn].get("emitted_hidden", len(vd["hidden_segments"])),
                "bounds_2d": {k: round(v, 6) for k, v in vd["bounds_2d"].items()},
            }
            for vn, vd in views_data.items()
        },
        "sections": {
            "section_aa_xz": {
                "plane_y": round(mid[1], 6),
                "cut_segments": sec_aa["total_cut_segments"],
                "parts_cut": sec_aa["parts_cut"],
            },
            "section_bb_yz": {
                "plane_x": round(mid[0], 6),
                "cut_segments": sec_bb["total_cut_segments"],
                "parts_cut": sec_bb["parts_cut"],
            },
        },
        "files": [
            {"id": "drawing_orthographic", "file": ortho_path.name, "size_bytes": len(ortho_text.encode("utf-8")), "sha256": _sha256_bytes(ortho_text.encode("utf-8"))},
            {"id": "drawing_section_aa", "file": sec_path.name, "size_bytes": len(sec_text.encode("utf-8")), "sha256": _sha256_bytes(sec_text.encode("utf-8"))},
        ],
        "errors": [],
    }
    man_path = out_dir / "drawing_manifest.json"
    man_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    args.report_json.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0


def main(argv: list[str] | None = None) -> int:
    raw = list(sys.argv[1:]) if argv is None else list(argv)
    if "--" in raw:
        raw = raw[raw.index("--") + 1 :]

    parser = argparse.ArgumentParser(description="Export real 3D->2D HLR vector drawings & cross-sections in headless Blender.")
    parser.add_argument("--inner", action="store_true")
    parser.add_argument("--project-dir", type=Path, required=True)
    parser.add_argument("--parts-spec", type=str, default="parts.json")
    parser.add_argument("--entrypoint", type=str, default="build.py")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--crease-angle", type=float, default=22.0)
    parser.add_argument("--no-hidden-lines", action="store_true")
    parser.add_argument("--detail-profile", type=str, default="web", choices=["web", "full"])
    parser.add_argument("--min-edge-px", type=float, default=None)
    parser.add_argument("--max-visible-edges", type=int, default=None)
    parser.add_argument("--max-hidden-edges", type=int, default=None)
    parser.add_argument("--blender-bin", type=str, default=None)
    parser.add_argument("--report-json", type=Path, default=None)
    args = parser.parse_args(raw)

    if args.inner:
        return _run_inner_export(args)

    rep = export_2d_drawings_blender(
        args.project_dir,
        output_dir=args.output_dir,
        parts_spec_rel=args.parts_spec,
        entrypoint_rel=args.entrypoint,
        seed=args.seed,
        crease_angle_deg=args.crease_angle,
        include_hidden_lines=not args.no_hidden_lines,
        detail_profile=args.detail_profile,
        min_edge_px=args.min_edge_px,
        max_visible_edges=args.max_visible_edges,
        max_hidden_edges=args.max_hidden_edges,
        blender_bin=args.blender_bin,
    )
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
