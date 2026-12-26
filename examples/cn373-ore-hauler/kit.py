"""Shared deterministic bmesh & PBR shader kit for CN-373 Heavy Ore Hauler."""

from __future__ import annotations

import math
from typing import Any

import bmesh  # type: ignore
import bpy  # type: ignore
from mathutils import Matrix, Vector  # type: ignore


DETAIL_PROFILES: dict[str, dict[str, Any]] = {
    "standard": {
        "tier": "standard",
        "is_hero": False,
        "wheel_segs": 16,
        "spokes": 10,
        "cyl_segs": 10,
        "tire_lugs": 0,
        "hub_bolts": 0,
    },
    "hero": {
        "tier": "hero",
        "is_hero": True,
        "wheel_segs": 32,
        "spokes": 10,
        "cyl_segs": 18,
        "tire_lugs": 20,
        "hub_bolts": 10,
    },
}


def get_detail_profile(tier: str = "standard") -> dict[str, Any]:
    return dict(DETAIL_PROFILES.get(tier, DETAIL_PROFILES["standard"]))


def srgb_hex_to_linear_rgba(hex_color: str, alpha: float = 1.0) -> tuple[float, float, float, float]:
    h = hex_color.lstrip("#")
    vals = [int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in vals]
    return (lin[0], lin[1], lin[2], alpha)


def ensure_collection(name: str) -> Any:
    coll = bpy.data.collections.get(name)
    if coll is None:
        coll = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(coll)
    return coll


def build_materials(parts_spec: dict[str, Any]) -> dict[str, Any]:
    mats: dict[str, Any] = {}
    for mspec in parts_spec.get("materials", []):
        mat = bpy.data.materials.new(name=mspec["id"])
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf is not None:
            bsdf.inputs["Base Color"].default_value = srgb_hex_to_linear_rgba(mspec.get("base_color_hex", "#444444"))
            bsdf.inputs["Metallic"].default_value = float(mspec.get("metallic", 0.3))
            bsdf.inputs["Roughness"].default_value = float(mspec.get("roughness", 0.5))
            if "Coat Weight" in bsdf.inputs and "coat_weight" in mspec:
                bsdf.inputs["Coat Weight"].default_value = float(mspec["coat_weight"])
            if mspec.get("emission_color_hex") and float(mspec.get("emission_strength", 0.0)) > 0.0:
                if "Emission Color" in bsdf.inputs:
                    bsdf.inputs["Emission Color"].default_value = srgb_hex_to_linear_rgba(mspec["emission_color_hex"])
                if "Emission Strength" in bsdf.inputs:
                    bsdf.inputs["Emission Strength"].default_value = float(mspec["emission_strength"])
        mats[mspec["id"]] = mat
    return mats


def _face(bm: Any, verts: Any, mat_idx: int) -> None:
    try:
        f = bm.faces.new(verts)
        f.material_index = mat_idx
    except ValueError:
        pass


def add_box(
    bm: Any,
    center: tuple[float, float, float],
    size_xyz: tuple[float, float, float],
    *,
    rot_x: float = 0.0,
    rot_y: float = 0.0,
    rot_z: float = 0.0,
    mat_idx: int = 0,
) -> None:
    hx, hy, hz = size_xyz[0] * 0.5, size_xyz[1] * 0.5, size_xyz[2] * 0.5
    if hx <= 1e-6 or hy <= 1e-6 or hz <= 1e-6:
        return
    c = Vector(center)
    rot = Matrix.Rotation(rot_z, 3, "Z") @ Matrix.Rotation(rot_y, 3, "Y") @ Matrix.Rotation(rot_x, 3, "X")
    verts = [
        bm.verts.new(c + (rot @ Vector((sx * hx, sy * hy, sz * hz))))
        for sz in (-1.0, 1.0)
        for sy in (-1.0, 1.0)
        for sx in (-1.0, 1.0)
    ]
    for fidx in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)):
        _face(bm, tuple(verts[i] for i in fidx), mat_idx)


def add_tapered_box(
    bm: Any,
    *,
    z0: float,
    z1: float,
    x0_bot: float,
    x1_bot: float,
    y0_bot: float,
    y1_bot: float,
    x0_top: float,
    x1_top: float,
    y0_top: float,
    y1_top: float,
    mat_idx: int = 0,
) -> None:
    """Watertight 8-vertex tapered hexahedron between bottom Z=z0 and top Z=z1."""
    if z1 <= z0 + 1e-6:
        return
    coords = [
        (x0_bot, y0_bot, z0),
        (x1_bot, y0_bot, z0),
        (x0_bot, y1_bot, z0),
        (x1_bot, y1_bot, z0),
        (x0_top, y0_top, z1),
        (x1_top, y0_top, z1),
        (x0_top, y1_top, z1),
        (x1_top, y1_top, z1),
    ]
    verts = [bm.verts.new(Vector(p)) for p in coords]
    for fidx in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)):
        _face(bm, tuple(verts[i] for i in fidx), mat_idx)


def add_prism_xz(
    bm: Any,
    profile_xz: list[tuple[float, float]],
    y0: float,
    y1: float,
    *,
    mat_idx: int = 0,
) -> None:
    """Extrude a convex 2D XZ polygon along Y from y0 to y1 as a watertight manifold prism."""
    if len(profile_xz) < 3 or abs(y1 - y0) <= 1e-6:
        return
    ya, yb = (y0, y1) if y0 < y1 else (y1, y0)
    pts = list(profile_xz)
    # Ensure CCW winding in XZ plane
    area2 = 0.0
    n = len(pts)
    for i in range(n):
        x0, z0 = pts[i]
        x1, z1 = pts[(i + 1) % n]
        area2 += x0 * z1 - x1 * z0
    if area2 < 0.0:
        pts.reverse()
    ring0 = [bm.verts.new(Vector((x, ya, z))) for x, z in pts]
    ring1 = [bm.verts.new(Vector((x, yb, z))) for x, z in pts]
    for i in range(n):
        j = (i + 1) % n
        _face(bm, (ring0[i], ring0[j], ring1[j], ring1[i]), mat_idx)
    _face(bm, ring0, mat_idx)
    _face(bm, list(reversed(ring1)), mat_idx)


def add_cylinder_pts(
    bm: Any,
    p0: tuple[float, float, float],
    p1: tuple[float, float, float],
    r0: float,
    r1: float | None = None,
    *,
    segments: int = 12,
    mat_idx: int = 0,
) -> None:
    v0, v1 = Vector(p0), Vector(p1)
    rt = r0 if r1 is None else r1
    axis = v1 - v0
    if axis.length <= 1e-6:
        return
    z_dir = axis.normalized()
    ref = Vector((0.0, 0.0, 1.0)) if abs(z_dir.z) < 0.9 else Vector((1.0, 0.0, 0.0))
    x_dir = ref.cross(z_dir).normalized()
    y_dir = z_dir.cross(x_dir).normalized()
    ring0, ring1 = [], []
    for i in range(segments):
        a = 2.0 * math.pi * i / segments
        u = x_dir * math.cos(a) + y_dir * math.sin(a)
        ring0.append(bm.verts.new(v0 + u * r0))
        ring1.append(bm.verts.new(v1 + u * rt))
    for i in range(segments):
        j = (i + 1) % segments
        _face(bm, (ring0[i], ring0[j], ring1[j], ring1[i]), mat_idx)
    _face(bm, list(reversed(ring0)), mat_idx)
    _face(bm, list(ring1), mat_idx)


def add_lofted_cylinder_y(
    bm: Any,
    *,
    x: float,
    z: float,
    stations: list[tuple[float, float]],
    segments: int = 16,
    mat_idx: int = 0,
) -> None:
    """Watertight multi-ring body of revolution along Y from (y, radius) stations."""
    if len(stations) < 2:
        return
    rings: list[list[Any]] = []
    for y_val, r_val in stations:
        ring = []
        for i in range(segments):
            a = 2.0 * math.pi * i / segments
            ring.append(bm.verts.new(Vector((x + r_val * math.cos(a), y_val, z + r_val * math.sin(a)))))
        rings.append(ring)
    for k in range(len(rings) - 1):
        r0, r1 = rings[k], rings[k + 1]
        for i in range(segments):
            j = (i + 1) % segments
            _face(bm, (r0[i], r0[j], r1[j], r1[i]), mat_idx)
    _face(bm, list(reversed(rings[0])), mat_idx)
    _face(bm, rings[-1], mat_idx)


def add_mining_wheel(
    bm: Any,
    *,
    x: float,
    y_center: float,
    z_center: float = 0.72,
    radius: float = 0.72,
    width: float = 0.56,
    tire_mat: int = 1,
    rim_mat: int = 2,
    hub_mat: int = 0,
    segments: int = 16,
    spokes: int = 10,
    tire_lugs: int = 0,
    hub_bolts: int = 0,
    axis_vertical: bool = False,
) -> None:
    """Watertight heavy OTR mining tire + deep-dish 10-spoke crimson turbine rim."""
    if axis_vertical:
        # Slung spare wheel (Z-axis cylinder)
        z0, z1 = z_center - width * 0.5, z_center + width * 0.5
        add_cylinder_pts(bm, (x, y_center, z0), (x, y_center, z1), radius, radius, segments=segments, mat_idx=tire_mat)
        add_cylinder_pts(
            bm,
            (x, y_center, z0 - 0.014),
            (x, y_center, z1 + 0.014),
            radius * 0.56,
            radius * 0.56,
            segments=segments,
            mat_idx=rim_mat,
        )
        add_cylinder_pts(
            bm,
            (x, y_center, z0 - 0.03),
            (x, y_center, z1 + 0.03),
            radius * 0.22,
            radius * 0.22,
            segments=max(8, segments // 2),
            mat_idx=hub_mat,
        )
        for i in range(spokes):
            a = 2.0 * math.pi * i / spokes
            sx = x + radius * 0.36 * math.cos(a)
            sy = y_center + radius * 0.36 * math.sin(a)
            add_box(bm, (sx, sy, z0 - 0.018), (radius * 0.26, 0.042, 0.018), rot_z=a, mat_idx=rim_mat)
        return

    # Chamfered OTR tire carcass along Y (exact outer radius == radius, grounded at Z = z_center - radius)
    hw = width * 0.5
    shoulder = width * 0.14
    r_shoulder = radius * 0.945
    y0, y1 = y_center - hw, y_center + hw
    add_lofted_cylinder_y(
        bm,
        x=x,
        z=z_center,
        stations=[
            (y0, r_shoulder),
            (y0 + shoulder, radius),
            (y1 - shoulder, radius),
            (y1, r_shoulder),
        ],
        segments=segments,
        mat_idx=tire_mat,
    )

    # Optional hero deep-lug tread cleats (kept inside outer radius so bounds/ground Z=0.0 remain exact!)
    if tire_lugs > 0:
        r_lug = radius - 0.014
        for i in range(tire_lugs):
            a = 2.0 * math.pi * i / tire_lugs
            lx = x + r_lug * math.cos(a)
            lz = z_center + r_lug * math.sin(a)
            # Alternating left/right chevron tread lugs
            side_off = 0.11 if (i % 2 == 0) else -0.11
            add_box(bm, (lx, y_center + side_off, lz), (0.024, width * 0.36, 0.075), rot_y=-a, mat_idx=tire_mat)

    # Deep-dish crimson rim drum protruding cleanly on outboard face
    out_sign = 1.0 if y_center >= 0.0 else -1.0
    y_rim0 = y_center + out_sign * (hw - 0.04)
    y_rim1 = y_center + out_sign * (hw + 0.018)
    add_cylinder_pts(
        bm,
        (x, y_rim0, z_center),
        (x, y_rim1, z_center),
        radius * 0.58,
        radius * 0.54,
        segments=segments,
        mat_idx=rim_mat,
    )
    # Recessed inner dish dark backplate ring
    add_cylinder_pts(
        bm,
        (x, y_rim1 - out_sign * 0.008, z_center),
        (x, y_rim1 + out_sign * 0.006, z_center),
        radius * 0.45,
        radius * 0.45,
        segments=segments,
        mat_idx=hub_mat,
    )
    # Central planetary reduction hub drum
    add_cylinder_pts(
        bm,
        (x, y_rim1, z_center),
        (x, y_rim1 + out_sign * 0.042, z_center),
        radius * 0.24,
        radius * 0.20,
        segments=max(8, segments // 2),
        mat_idx=hub_mat,
    )
    # 10 Radial angled crimson turbine spokes
    for i in range(spokes):
        a = 2.0 * math.pi * i / spokes
        sx = x + radius * 0.37 * math.cos(a)
        sz = z_center + radius * 0.37 * math.sin(a)
        add_box(bm, (sx, y_rim1 + out_sign * 0.012, sz), (radius * 0.27, 0.022, 0.044), rot_y=-(a + 0.14), mat_idx=rim_mat)

    if hub_bolts > 0:
        for i in range(hub_bolts):
            a = 2.0 * math.pi * i / hub_bolts
            bx = x + radius * 0.16 * math.cos(a)
            bz = z_center + radius * 0.16 * math.sin(a)
            add_box(bm, (bx, y_rim1 + out_sign * 0.042, bz), (0.024, 0.018, 0.024), rot_y=-a, mat_idx=rim_mat)


def finalize_part(
    bm: Any,
    *,
    part_spec: dict[str, Any],
    section_id: str,
    collection: Any,
    materials: dict[str, Any],
) -> Any:
    pid = part_spec["id"]
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    pivot = part_spec.get("pivot")
    pivot_vec = Vector((float(pivot[0]), float(pivot[1]), float(pivot[2]))) if pivot else Vector((0.0, 0.0, 0.0))
    if pivot is not None:
        for v in bm.verts:
            v.co -= pivot_vec
    me = bpy.data.meshes.new(name=pid)
    bm.to_mesh(me)
    bm.free()
    for poly in me.polygons:
        poly.use_smooth = True
    try:
        me.set_sharp_from_angle(angle=math.radians(32.0))
    except Exception:
        pass
    slot_ids = [part_spec["material_id"]] + [
        m for m in part_spec.get("material_slots", []) if m != part_spec["material_id"]
    ]
    for mid in slot_ids:
        if mid in materials:
            me.materials.append(materials[mid])
    obj = bpy.data.objects.new(name=pid, object_data=me)
    obj.location = pivot_vec
    obj["spec_part_id"] = pid
    obj["spec_section_id"] = section_id
    obj["spec_material_id"] = part_spec["material_id"]
    if pivot is not None:
        obj["spec_pivot"] = [float(x) for x in pivot]
    collection.objects.link(obj)
    return obj
