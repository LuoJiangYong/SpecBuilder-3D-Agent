"""Shared deterministic bmesh & PBR shader kit for Permafrost Relay Pylon."""

from __future__ import annotations

import math
from typing import Any

import bmesh  # type: ignore
import bpy  # type: ignore
from mathutils import Matrix, Vector  # type: ignore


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
            bsdf.inputs["Base Color"].default_value = srgb_hex_to_linear_rgba(mspec.get("base_color_hex", "#555555"))
            bsdf.inputs["Metallic"].default_value = float(mspec.get("metallic", 0.4))
            bsdf.inputs["Roughness"].default_value = float(mspec.get("roughness", 0.5))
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


def add_box(bm: Any, center: tuple[float, float, float], size_xyz: tuple[float, float, float], mat_idx: int = 0) -> None:
    hx, hy, hz = size_xyz[0] * 0.5, size_xyz[1] * 0.5, size_xyz[2] * 0.5
    c = Vector(center)
    verts = [
        bm.verts.new(c + Vector((sx * hx, sy * hy, sz * hz)))
        for sz in (-1.0, 1.0)
        for sy in (-1.0, 1.0)
        for sx in (-1.0, 1.0)
    ]
    for fidx in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)):
        _face(bm, tuple(verts[i] for i in fidx), mat_idx)


def add_beam(bm: Any, p0: tuple[float, float, float], p1: tuple[float, float, float], radius: float, segments: int = 6, mat_idx: int = 0) -> None:
    v0, v1 = Vector(p0), Vector(p1)
    axis = v1 - v0
    if axis.length <= 1e-6:
        return
    z_dir = axis.normalized()
    ref = Vector((0.0, 0.0, 1.0)) if abs(z_dir.z) < 0.9 else Vector((1.0, 0.0, 0.0))
    x_dir = ref.cross(z_dir).normalized()
    y_dir = z_dir.cross(x_dir).normalized()
    r0, r1 = [], []
    for i in range(segments):
        a = 2.0 * math.pi * i / segments
        u = (x_dir * math.cos(a) + y_dir * math.sin(a)) * radius
        r0.append(bm.verts.new(v0 + u))
        r1.append(bm.verts.new(v1 + u))
    for i in range(segments):
        j = (i + 1) % segments
        _face(bm, (r0[i], r0[j], r1[j], r1[i]), mat_idx)
    _face(bm, list(reversed(r0)), mat_idx)
    _face(bm, list(r1), mat_idx)


def finalize_part(bm: Any, *, part_spec: dict[str, Any], section_id: str, collection: Any, materials: dict[str, Any]) -> Any:
    pid = part_spec["id"]
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name=pid)
    bm.to_mesh(me)
    bm.free()
    for poly in me.polygons:
        poly.use_smooth = True
    try:
        me.set_sharp_from_angle(angle=math.radians(32.0))
    except Exception:
        pass
    slot_ids = [part_spec["material_id"]] + [m for m in part_spec.get("material_slots", []) if m != part_spec["material_id"]]
    for mid in slot_ids:
        if mid in materials:
            me.materials.append(materials[mid])
    obj = bpy.data.objects.new(name=pid, object_data=me)
    obj["spec_part_id"] = pid
    obj["spec_section_id"] = section_id
    obj["spec_material_id"] = part_spec["material_id"]
    collection.objects.link(obj)
    return obj
