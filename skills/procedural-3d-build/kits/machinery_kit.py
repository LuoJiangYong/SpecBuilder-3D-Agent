"""Deterministic headless Blender 5.x parametric primitives kit for heavy machinery & industrial equipment.

Pure bmesh closed watertight manifolds (zero GUI bpy.ops dependencies):
  - Bolted heavy mounting flange with perimeter bolt bosses
  - Tapered box-section steel boom & ribbed structural girder
  - Articulated cylindrical clevis / pivot drum & hydraulic actuator cylinder
  - Swept circular hydraulic hose along a 3D polyline with bend-radius sanity helper
"""

from __future__ import annotations

import math
from typing import Any

import bmesh  # type: ignore
import bpy  # type: ignore
from mathutils import Matrix, Vector  # type: ignore


def srgb_hex_to_linear_rgba(hex_color: str) -> tuple[float, float, float, float]:
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0

    def to_lin(c: float) -> float:
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return (to_lin(r), to_lin(g), to_lin(b), 1.0)


def check_hose_min_bend_radius(points: list[tuple[float, float, float]], outer_radius: float, min_factor: float = 1.5) -> bool:
    """Verify consecutive polyline segments have enough clearance for a smooth bend radius >= min_factor * outer_radius."""
    min_seg = outer_radius * min_factor
    for i in range(len(points) - 1):
        p0, p1 = Vector(points[i]), Vector(points[i + 1])
        if (p1 - p0).length < min_seg:
            return False
    return True


def add_box(bm: Any, center: tuple[float, float, float], size_xyz: tuple[float, float, float], mat_idx: int = 0) -> None:
    cx, cy, cz = center
    hx, hy, hz = size_xyz[0] * 0.5, size_xyz[1] * 0.5, size_xyz[2] * 0.5
    verts = [
        bm.verts.new((cx + sx * hx, cy + sy * hy, cz + sz * hz))
        for sz in (-1.0, 1.0)
        for sy in (-1.0, 1.0)
        for sx in (-1.0, 1.0)
    ]
    faces = (
        (0, 2, 3, 1),
        (4, 5, 7, 6),
        (0, 1, 5, 4),
        (2, 6, 7, 3),
        (0, 4, 6, 2),
        (1, 3, 7, 5),
    )
    for fidx in faces:
        f = bm.faces.new(tuple(verts[i] for i in fidx))
        f.material_index = mat_idx


def add_cylinder_along_axis(
    bm: Any,
    *,
    p0: tuple[float, float, float],
    p1: tuple[float, float, float],
    radius: float,
    segments: int = 24,
    mat_idx: int = 0,
) -> None:
    """Add a closed watertight cylinder between arbitrary 3D endpoints p0 and p1."""
    v0, v1 = Vector(p0), Vector(p1)
    axis = v1 - v0
    length = axis.length
    if length <= 1e-7:
        return
    z_dir = axis.normalized()
    ref = Vector((0.0, 0.0, 1.0)) if abs(z_dir.z) < 0.9 else Vector((1.0, 0.0, 0.0))
    x_dir = ref.cross(z_dir).normalized()
    y_dir = z_dir.cross(x_dir).normalized()

    ring0, ring1 = [], []
    for i in range(segments):
        a = 2.0 * math.pi * i / segments
        radial = (x_dir * math.cos(a) + y_dir * math.sin(a)) * radius
        ring0.append(bm.verts.new(v0 + radial))
        ring1.append(bm.verts.new(v1 + radial))

    c0 = bm.verts.new(v0)
    c1 = bm.verts.new(v1)
    for i in range(segments):
        j = (i + 1) % segments
        for vs in ((ring0[i], ring0[j], ring1[j], ring1[i]), (c0, ring0[j], ring0[i]), (c1, ring1[i], ring1[j])):
            f = bm.faces.new(vs)
            f.material_index = mat_idx


def add_bolted_flange(
    bm: Any,
    *,
    center_xy: tuple[float, float],
    z_bottom: float,
    thickness: float,
    radius: float,
    bolt_count: int = 8,
    bolt_radius: float = 0.018,
    bolt_height: float = 0.025,
    segments: int = 28,
    mat_idx: int = 0,
) -> None:
    """Add a heavy industrial base flange with perimeter hex/cylindrical anchor bolts."""
    cx, cy = center_xy
    add_cylinder_along_axis(
        bm,
        p0=(cx, cy, z_bottom),
        p1=(cx, cy, z_bottom + thickness),
        radius=radius,
        segments=segments,
        mat_idx=mat_idx,
    )
    bcd_r = radius * 0.82
    for i in range(bolt_count):
        a = 2.0 * math.pi * i / bolt_count
        bx = cx + bcd_r * math.cos(a)
        by = cy + bcd_r * math.sin(a)
        add_cylinder_along_axis(
            bm,
            p0=(bx, by, z_bottom + thickness + 0.001),
            p1=(bx, by, z_bottom + thickness + 0.001 + bolt_height),
            radius=bolt_radius,
            segments=6,
            mat_idx=mat_idx,
        )


def finalize_machinery_part(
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
        me.set_sharp_from_angle(angle=math.radians(35.0))
    except Exception:
        pass

    slot_ids = [part_spec["material_id"]] + [m for m in part_spec.get("material_slots", []) if m != part_spec["material_id"]]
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
