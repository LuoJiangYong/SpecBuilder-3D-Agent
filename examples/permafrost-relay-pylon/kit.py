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


def _build_weathered_pbr(mat: Any, mspec: dict[str, Any]) -> None:
    if mat.node_tree is None:
        mat.use_nodes = True
    tree = mat.node_tree
    nodes = tree.nodes
    links = tree.links
    nodes.clear()

    out = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    base = srgb_hex_to_linear_rgba(mspec.get("base_color_hex", "#555555"))
    finish = str(mspec.get("finish", "dark_structural_metal"))
    metallic = float(mspec.get("metallic", 0.4))
    roughness = float(mspec.get("roughness", 0.5))
    coat = float(mspec.get("coat_weight", 0.0))

    bsdf.inputs["Metallic"].default_value = metallic
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat

    em_hex = mspec.get("emission_color_hex")
    em_strength = float(mspec.get("emission_strength", 0.0))
    if em_hex and em_strength > 0.0:
        bsdf.inputs["Base Color"].default_value = base
        bsdf.inputs["Roughness"].default_value = roughness
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = srgb_hex_to_linear_rgba(em_hex)
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = em_strength
        return

    tex_coord = nodes.new("ShaderNodeTexCoord")
    geom = nodes.new("ShaderNodeNewGeometry")
    sep_pos = nodes.new("ShaderNodeSeparateXYZ")
    sep_nrm = nodes.new("ShaderNodeSeparateXYZ")
    links.new(geom.outputs["Position"], sep_pos.inputs["Vector"])
    links.new(geom.outputs["Normal"], sep_nrm.inputs["Vector"])

    n_fine = nodes.new("ShaderNodeTexNoise")
    n_fine.inputs["Scale"].default_value = 4.2 if "concrete" in finish else 6.0
    n_fine.inputs["Detail"].default_value = 8.0
    n_fine.inputs["Roughness"].default_value = 0.68
    links.new(tex_coord.outputs["Object"], n_fine.inputs["Vector"])

    n_macro = nodes.new("ShaderNodeTexNoise")
    n_macro.inputs["Scale"].default_value = 0.85
    n_macro.inputs["Detail"].default_value = 4.0
    n_macro.inputs["Roughness"].default_value = 0.55
    links.new(tex_coord.outputs["Object"], n_macro.inputs["Vector"])

    mix_n = nodes.new("ShaderNodeMix")
    mix_n.data_type = "FLOAT"
    mix_n.clamp_result = True
    mix_n.inputs["Factor"].default_value = 0.40
    links.new(n_fine.outputs["Fac"], mix_n.inputs["A"])
    links.new(n_macro.outputs["Fac"], mix_n.inputs["B"])

    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.25
    ramp.color_ramp.elements[0].color = (base[0] * 0.62, base[1] * 0.62, base[2] * 0.62, 1.0)
    ramp.color_ramp.elements[1].position = 0.85
    ramp.color_ramp.elements[1].color = (min(1.0, base[0] * 1.18), min(1.0, base[1] * 1.18), min(1.0, base[2] * 1.18), 1.0)
    links.new(mix_n.outputs["Result"], ramp.inputs["Fac"])

    ao = nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = 0.45
    ao_ramp = nodes.new("ShaderNodeValToRGB")
    ao_ramp.color_ramp.elements[0].position = 0.16
    ao_ramp.color_ramp.elements[0].color = (0.36, 0.38, 0.42, 1.0)
    ao_ramp.color_ramp.elements[1].position = 0.88
    ao_ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    links.new(ao.outputs["AO"], ao_ramp.inputs["Fac"])

    mix_ao = nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 0.70
    links.new(ramp.outputs["Color"], mix_ao.inputs["A"])
    links.new(ao_ramp.outputs["Color"], mix_ao.inputs["B"])

    frost_z = nodes.new("ShaderNodeMapRange")
    frost_z.clamp = True
    frost_z.inputs["From Min"].default_value = 0.10
    frost_z.inputs["From Max"].default_value = 1.65
    frost_z.inputs["To Min"].default_value = 0.30 if "concrete" in finish else 0.14
    frost_z.inputs["To Max"].default_value = 0.0
    links.new(sep_pos.outputs["Z"], frost_z.inputs["Value"])

    up_mask = nodes.new("ShaderNodeMapRange")
    up_mask.clamp = True
    up_mask.inputs["From Min"].default_value = 0.40
    up_mask.inputs["From Max"].default_value = 0.90
    up_mask.inputs["To Min"].default_value = 0.0
    up_mask.inputs["To Max"].default_value = 1.0
    links.new(sep_nrm.outputs["Z"], up_mask.inputs["Value"])

    f1 = nodes.new("ShaderNodeMath")
    f1.operation = "MULTIPLY"
    links.new(frost_z.outputs["Result"], f1.inputs[0])
    links.new(up_mask.outputs["Result"], f1.inputs[1])

    frost_fac = nodes.new("ShaderNodeMath")
    frost_fac.operation = "MULTIPLY"
    links.new(f1.outputs["Value"], frost_fac.inputs[0])
    links.new(n_macro.outputs["Fac"], frost_fac.inputs[1])

    mix_frost = nodes.new("ShaderNodeMix")
    mix_frost.data_type = "RGBA"
    mix_frost.blend_type = "MIX"
    mix_frost.inputs["B"].default_value = srgb_hex_to_linear_rgba("#C4D2E0")
    links.new(frost_fac.outputs["Value"], mix_frost.inputs["Factor"])
    links.new(mix_ao.outputs["Result"], mix_frost.inputs["A"])
    links.new(mix_frost.outputs["Result"], bsdf.inputs["Base Color"])

    r_map = nodes.new("ShaderNodeMapRange")
    r_map.clamp = True
    r_map.inputs["From Min"].default_value = 0.22
    r_map.inputs["From Max"].default_value = 0.80
    r_map.inputs["To Min"].default_value = max(0.08, roughness - 0.12)
    r_map.inputs["To Max"].default_value = min(0.95, roughness + 0.14)
    links.new(mix_n.outputs["Result"], r_map.inputs["Value"])
    links.new(r_map.outputs["Result"], bsdf.inputs["Roughness"])

    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.22 if "concrete" in finish else 0.08
    bump.inputs["Distance"].default_value = 0.025
    links.new(mix_n.outputs["Result"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])


def build_materials(parts_spec: dict[str, Any]) -> dict[str, Any]:
    mats: dict[str, Any] = {}
    for mspec in parts_spec.get("materials", []):
        mat = bpy.data.materials.new(name=mspec["id"])
        _build_weathered_pbr(mat, mspec)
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
