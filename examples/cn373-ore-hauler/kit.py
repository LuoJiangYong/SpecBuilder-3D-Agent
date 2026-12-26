"""Shared deterministic bmesh & PBR shader kit for CN-373 Heavy Ore Hauler."""

from __future__ import annotations

import math
from typing import Any

import bmesh  # type: ignore
import bpy  # type: ignore
from mathutils import Matrix, Vector  # type: ignore


DETAIL_PROFILES: dict[str, dict[str, Any]] = {
    "standard": {"tier": "standard", "is_hero": False, "wheel_segs": 16, "spokes": 8, "cyl_segs": 10},
    "hero": {"tier": "hero", "is_hero": True, "wheel_segs": 32, "spokes": 16, "cyl_segs": 20},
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
    rot_y: float = 0.0,
    rot_z: float = 0.0,
    mat_idx: int = 0,
) -> None:
    hx, hy, hz = size_xyz[0] * 0.5, size_xyz[1] * 0.5, size_xyz[2] * 0.5
    if hx <= 1e-6 or hy <= 1e-6 or hz <= 1e-6:
        return
    c = Vector(center)
    rot = Matrix.Rotation(rot_z, 3, "Z") @ Matrix.Rotation(rot_y, 3, "Y")
    verts = [
        bm.verts.new(c + (rot @ Vector((sx * hx, sy * hy, sz * hz))))
        for sz in (-1.0, 1.0)
        for sy in (-1.0, 1.0)
        for sx in (-1.0, 1.0)
    ]
    for fidx in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)):
        _face(bm, tuple(verts[i] for i in fidx), mat_idx)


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
    spokes: int = 8,
) -> None:
    """Watertight heavy mining tire + crimson multi-spoke turbine rim (Y-axis axle)."""
    y0, y1 = y_center - width * 0.5, y_center + width * 0.5
    add_cylinder_pts(bm, (x, y0, z_center), (x, y1, z_center), radius, radius, segments=segments, mat_idx=tire_mat)
    # Recessed crimson rim drum protruding slightly on outboard face
    out_sign = 1.0 if y_center >= 0.0 else -1.0
    y_rim0 = y_center + out_sign * (width * 0.44)
    y_rim1 = y_center + out_sign * (width * 0.50 + 0.015)
    add_cylinder_pts(bm, (x, y_rim0, z_center), (x, y_rim1, z_center), radius * 0.56, radius * 0.52, segments=segments, mat_idx=rim_mat)
    add_cylinder_pts(
        bm,
        (x, y_rim1, z_center),
        (x, y_rim1 + out_sign * 0.03, z_center),
        radius * 0.22,
        radius * 0.18,
        segments=max(8, segments // 2),
        mat_idx=hub_mat,
    )
    # Radial turbine spokes
    for i in range(spokes):
        a = 2.0 * math.pi * i / spokes
        sx = x + radius * 0.36 * math.cos(a)
        sz = z_center + radius * 0.36 * math.sin(a)
        add_box(bm, (sx, y_rim1 + out_sign * 0.008, sz), (radius * 0.26, 0.016, 0.045), rot_y=-a, mat_idx=rim_mat)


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
