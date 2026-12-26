"""Shared deterministic bmesh & PBR shader kit for UEG Command Crawler."""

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
        "wheel_segs": 12,
        "cyl_segs": 10,
        "ring_segs": 20,
        "dish_segs": 14,
        "dish_rings": 2,
        "grouser_count": 7,
        "louver_count": 5,
        "truss_bays": 4,
    },
    "hero": {
        "tier": "hero",
        "is_hero": True,
        "wheel_segs": 24,
        "cyl_segs": 18,
        "ring_segs": 36,
        "dish_segs": 28,
        "dish_rings": 4,
        "grouser_count": 13,
        "louver_count": 9,
        "truss_bays": 6,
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
            bsdf.inputs["Base Color"].default_value = srgb_hex_to_linear_rgba(mspec.get("base_color_hex", "#363C44"))
            bsdf.inputs["Metallic"].default_value = float(mspec.get("metallic", 0.35))
            bsdf.inputs["Roughness"].default_value = float(mspec.get("roughness", 0.50))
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


def add_frustum_box(
    bm: Any,
    center_base: tuple[float, float, float],
    bottom_xy: tuple[float, float],
    top_xy: tuple[float, float],
    height: float,
    *,
    top_offset_xy: tuple[float, float] = (0.0, 0.0),
    rot_z: float = 0.0,
    mat_idx: int = 0,
) -> None:
    """Watertight tapered/sloped frustum prism from z=center_base[2] to z=center_base[2]+height."""
    if height <= 1e-6:
        return
    bx, by = bottom_xy[0] * 0.5, bottom_xy[1] * 0.5
    tx, ty = top_xy[0] * 0.5, top_xy[1] * 0.5
    ox, oy = top_offset_xy
    c = Vector(center_base)
    rot = Matrix.Rotation(rot_z, 3, "Z")
    pts = [
        (-bx, -by, 0.0),
        (bx, -by, 0.0),
        (-bx, by, 0.0),
        (bx, by, 0.0),
        (ox - tx, oy - ty, height),
        (ox + tx, oy - ty, height),
        (ox - tx, oy + ty, height),
        (ox + tx, oy + ty, height),
    ]
    verts = [bm.verts.new(c + (rot @ Vector(p))) for p in pts]
    for fidx in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)):
        _face(bm, tuple(verts[i] for i in fidx), mat_idx)


def add_extruded_xz_polygon(
    bm: Any,
    profile_xz: list[tuple[float, float]],
    y_center: float,
    width_y: float,
    *,
    mat_idx: int = 0,
) -> None:
    """Watertight extrusion of a 2D convex/simple XZ polygon along Y with outward normals."""
    if len(profile_xz) < 3 or width_y <= 1e-6:
        return
    # Ensure CCW winding in (X, Z) so +Y cap faces outward
    area2 = 0.0
    n = len(profile_xz)
    for i in range(n):
        x0, z0 = profile_xz[i]
        x1, z1 = profile_xz[(i + 1) % n]
        area2 += x0 * z1 - x1 * z0
    pts = list(profile_xz) if area2 >= 0.0 else list(reversed(profile_xz))

    y0 = y_center - width_y * 0.5
    y1 = y_center + width_y * 0.5
    v_neg = [bm.verts.new(Vector((x, y0, z))) for x, z in pts]
    v_pos = [bm.verts.new(Vector((x, y1, z))) for x, z in pts]

    # Side walls
    for i in range(n):
        j = (i + 1) % n
        _face(bm, (v_neg[i], v_neg[j], v_pos[j], v_pos[i]), mat_idx)
    # Caps: +Y cap needs reversed XZ-CCW, -Y cap uses XZ-CCW
    _face(bm, list(v_neg), mat_idx)
    _face(bm, list(reversed(v_pos)), mat_idx)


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
    if axis.length <= 1e-6 or r0 <= 1e-6 or rt <= 1e-6:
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


def add_parabolic_dish(
    bm: Any,
    origin: tuple[float, float, float],
    aim_dir: tuple[float, float, float],
    radius: float,
    depth: float,
    *,
    thickness: float = 0.04,
    segments: int = 16,
    rings: int = 2,
    front_mat: int = 0,
    back_mat: int | None = None,
) -> None:
    """Watertight solid parabolic communications dish centered at `origin` aiming along `aim_dir`."""
    bm_back = front_mat if back_mat is None else back_mat
    z_dir = Vector(aim_dir).normalized()
    ref = Vector((0.0, 0.0, 1.0)) if abs(z_dir.z) < 0.9 else Vector((1.0, 0.0, 0.0))
    x_dir = ref.cross(z_dir).normalized()
    y_dir = z_dir.cross(x_dir).normalized()
    o = Vector(origin)

    # Front apex and back apex
    v_front_apex = bm.verts.new(o)
    v_back_apex = bm.verts.new(o - z_dir * thickness)

    front_rings: list[list[Any]] = []
    back_rings: list[list[Any]] = []
    for r_i in range(1, rings + 1):
        frac = r_i / rings
        rad = radius * frac
        z_off = depth * (frac * frac)
        fr, br = [], []
        for s_i in range(segments):
            a = 2.0 * math.pi * s_i / segments
            radial = (x_dir * math.cos(a) + y_dir * math.sin(a)) * rad
            fr.append(bm.verts.new(o + radial + z_dir * z_off))
            br.append(bm.verts.new(o + radial + z_dir * (z_off - thickness)))
        front_rings.append(fr)
        back_rings.append(br)

    # Front inner fan (normal along +z_dir -> concave face)
    for s_i in range(segments):
        s_j = (s_i + 1) % segments
        _face(bm, (v_front_apex, front_rings[0][s_i], front_rings[0][s_j]), front_mat)
        _face(bm, (v_back_apex, back_rings[0][s_j], back_rings[0][s_i]), bm_back)

    # Front & back concentric strips
    for r_i in range(rings - 1):
        f0, f1 = front_rings[r_i], front_rings[r_i + 1]
        b0, b1 = back_rings[r_i], back_rings[r_i + 1]
        for s_i in range(segments):
            s_j = (s_i + 1) % segments
            _face(bm, (f0[s_i], f1[s_i], f1[s_j], f0[s_j]), front_mat)
            _face(bm, (b0[s_j], b1[s_j], b1[s_i], b0[s_i]), bm_back)

    # Outer rim connecting front outer ring to back outer ring
    f_out, b_out = front_rings[-1], back_rings[-1]
    for s_i in range(segments):
        s_j = (s_i + 1) % segments
        _face(bm, (f_out[s_i], b_out[s_i], b_out[s_j], f_out[s_j]), bm_back)


def finalize_part(
    bm: Any,
    *,
    part_spec: dict[str, Any],
    section_id: str,
    collection: Any,
    materials: dict[str, Any],
) -> Any:
    pid = part_spec["id"]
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
