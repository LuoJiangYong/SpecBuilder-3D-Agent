"""Self-contained deterministic heavy-machinery primitives kit for examples/industrial-robot-arm."""

from __future__ import annotations

import math
from typing import Any

import bmesh  # type: ignore
import bpy  # type: ignore
from mathutils import Vector  # type: ignore


def srgb_hex_to_linear_rgba(hex_color: str) -> tuple[float, float, float, float]:
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0

    def to_lin(c: float) -> float:
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return (to_lin(r), to_lin(g), to_lin(b), 1.0)


def ensure_collection(name: str) -> Any:
    coll = bpy.data.collections.get(name)
    if coll is None:
        coll = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(coll)
    return coll


def build_materials(parts_spec: dict[str, Any]) -> dict[str, Any]:
    mats: dict[str, Any] = {}
    for m in parts_spec.get("materials", []):
        mid = m["id"]
        mat = bpy.data.materials.new(name=mid)
        if mat.node_tree is None:
            mat.use_nodes = True
        tree = mat.node_tree
        bsdf = next((n for n in tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf is None:
            out = next((n for n in tree.nodes if n.type == "OUTPUT_MATERIAL"), None) or tree.nodes.new("ShaderNodeOutputMaterial")
            bsdf = tree.nodes.new("ShaderNodeBsdfPrincipled")
            tree.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        if "base_color_hex" in m:
            bsdf.inputs["Base Color"].default_value = srgb_hex_to_linear_rgba(m["base_color_hex"])
        if "metallic" in m:
            bsdf.inputs["Metallic"].default_value = float(m["metallic"])
        if "roughness" in m:
            bsdf.inputs["Roughness"].default_value = float(m["roughness"])
        if "coat_weight" in m:
            for key in ("Coat Weight", "Clearcoat"):
                if key in bsdf.inputs:
                    bsdf.inputs[key].default_value = float(m["coat_weight"])
                    break
        mats[mid] = mat
    return mats


def add_box(bm: Any, center: tuple[float, float, float], size_xyz: tuple[float, float, float], mat_idx: int = 0) -> None:
    cx, cy, cz = center
    hx, hy, hz = size_xyz[0] * 0.5, size_xyz[1] * 0.5, size_xyz[2] * 0.5
    verts = [
        bm.verts.new((cx + sx * hx, cy + sy * hy, cz + sz * hz))
        for sz in (-1.0, 1.0)
        for sy in (-1.0, 1.0)
        for sx in (-1.0, 1.0)
    ]
    for fidx in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)):
        f = bm.faces.new(tuple(verts[i] for i in fidx))
        f.material_index = mat_idx


def add_cylinder(
    bm: Any,
    *,
    p0: tuple[float, float, float],
    p1: tuple[float, float, float],
    radius: float,
    segments: int = 24,
    mat_idx: int = 0,
) -> None:
    v0, v1 = Vector(p0), Vector(p1)
    axis = v1 - v0
    if axis.length <= 1e-7:
        return
    z_dir = axis.normalized()
    ref = Vector((0.0, 0.0, 1.0)) if abs(z_dir.z) < 0.9 else Vector((1.0, 0.0, 0.0))
    x_dir = ref.cross(z_dir).normalized()
    y_dir = z_dir.cross(x_dir).normalized()

    r0, r1 = [], []
    for i in range(segments):
        a = 2.0 * math.pi * i / segments
        rad = (x_dir * math.cos(a) + y_dir * math.sin(a)) * radius
        r0.append(bm.verts.new(v0 + rad))
        r1.append(bm.verts.new(v1 + rad))

    c0 = bm.verts.new(v0)
    c1 = bm.verts.new(v1)
    for i in range(segments):
        j = (i + 1) % segments
        for vs in ((r0[i], r0[j], r1[j], r1[i]), (c0, r0[j], r0[i]), (c1, r1[i], r1[j])):
            f = bm.faces.new(vs)
            f.material_index = mat_idx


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
