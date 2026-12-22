"""Shared deterministic bmesh & procedural PBR shader helpers for jet-engine v2.

Headless Blender 5.x compatible (tested on Blender 5.3.1).
Supports dual detail tiers (`standard` for rapid local L2/test iteration; `hero`
for cinematic high-subdivision film renders) and optional `shot_mode` hangar
staging + bounded volumetric afterburner plume.

Inspired in part by cth9191/blender-to-web (MIT License), cleanly refactored
for SpecBuilder-3D-Agent's pure-contract architecture.
"""

from __future__ import annotations

import math
from typing import Any

import bmesh  # type: ignore
import bpy  # type: ignore
from mathutils import Matrix, Vector  # type: ignore


DETAIL_PROFILES: dict[str, dict[str, Any]] = {
    "standard": {
        "seg_main": 32,
        "seg_shroud": 36,
        "seg_tube": 20,
        "bolt_count": 12,
        "bolt_sides": 6,
        "blade_stages": 3,
        "blade_count": 18,
        "petal_count": 12,
        "bevel_width": 0.0,
        "bevel_segments": 0,
    },
    "hero": {
        "seg_main": 96,
        "seg_shroud": 128,
        "seg_tube": 48,
        "bolt_count": 32,
        "bolt_sides": 8,
        "blade_stages": 6,
        "blade_count": 36,
        "petal_count": 24,
        "bevel_width": 0.0018,
        "bevel_segments": 2,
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


def _build_worn_metal_tree(
    mat: Any,
    *,
    base_hex: str,
    metallic: float,
    roughness: float,
    finish: str,
) -> None:
    """Create Blender 5.x native procedural worn/heat-tinted metal Principled BSDF graph."""
    if mat.node_tree is None:
        mat.use_nodes = True
    tree = mat.node_tree
    nodes = tree.nodes
    links = tree.links
    nodes.clear()

    out = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    base = srgb_hex_to_linear_rgba(base_hex)
    tex_coord = nodes.new("ShaderNodeTexCoord")

    # Fine micro-grain noise
    noise_fine = nodes.new("ShaderNodeTexNoise")
    noise_fine.inputs["Scale"].default_value = 26.0
    noise_fine.inputs["Detail"].default_value = 8.0
    noise_fine.inputs["Roughness"].default_value = 0.65
    links.new(tex_coord.outputs["Object"], noise_fine.inputs["Vector"])

    # Macro tonal patch variation
    noise_macro = nodes.new("ShaderNodeTexNoise")
    noise_macro.inputs["Scale"].default_value = 3.5
    noise_macro.inputs["Detail"].default_value = 3.0
    links.new(tex_coord.outputs["Object"], noise_macro.inputs["Vector"])

    # Base tonal modulation ramp
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.28
    ramp.color_ramp.elements[0].color = (base[0] * 0.62, base[1] * 0.62, base[2] * 0.62, 1.0)
    ramp.color_ramp.elements[1].position = 0.76
    ramp.color_ramp.elements[1].color = (min(1.0, base[0] * 1.24), min(1.0, base[1] * 1.24), min(1.0, base[2] * 1.24), 1.0)
    links.new(noise_fine.outputs["Fac"], ramp.inputs["Fac"])
    color_out = ramp.outputs["Color"]

    # Optional thermal heat-tint bands for hot-section Inconel & nozzle alloys
    if "heat" in finish or "scorched" in finish:
        tint_hex = "#5A3F85" if "heat" in finish else "#2A4772"
        mix_tint = nodes.new("ShaderNodeMix")
        mix_tint.data_type = "RGBA"
        mix_tint.blend_type = "MIX"
        mix_tint.inputs[7].default_value = srgb_hex_to_linear_rgba(tint_hex)
        tint_ramp = nodes.new("ShaderNodeValToRGB")
        tint_ramp.color_ramp.elements[0].position = 0.42
        tint_ramp.color_ramp.elements[1].position = 0.72
        links.new(noise_macro.outputs["Fac"], tint_ramp.inputs["Fac"])
        mul_t = nodes.new("ShaderNodeMath")
        mul_t.operation = "MULTIPLY"
        mul_t.inputs[1].default_value = 0.42 if "scorched" in finish else 0.35
        links.new(tint_ramp.outputs["Color"], mul_t.inputs[0])
        links.new(mul_t.outputs[0], mix_tint.inputs[0])
        links.new(color_out, mix_tint.inputs[6])
        color_out = mix_tint.outputs[2]

    # Crevice grime via Ambient Occlusion
    ao = nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 4
    ao.inputs["Distance"].default_value = 0.035
    mix_ao = nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs[0].default_value = 0.55
    links.new(color_out, mix_ao.inputs[6])
    links.new(ao.outputs["Color"], mix_ao.inputs[7])
    color_out = mix_ao.outputs[2]

    # Worn bright edge highlights using Bevel vs Geometry normal dot product
    geo = nodes.new("ShaderNodeNewGeometry")
    bev = nodes.new("ShaderNodeBevel")
    bev.samples = 4
    bev.inputs["Radius"].default_value = 0.004
    dot = nodes.new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    links.new(bev.outputs["Normal"], dot.inputs[0])
    links.new(geo.outputs["Normal"], dot.inputs[1])

    edge_map = nodes.new("ShaderNodeMapRange")
    edge_map.inputs["From Min"].default_value = 0.994
    edge_map.inputs["From Max"].default_value = 0.92
    edge_map.inputs["To Min"].default_value = 0.0
    edge_map.inputs["To Max"].default_value = 0.45
    links.new(dot.outputs["Value"], edge_map.inputs["Value"])

    mix_wear = nodes.new("ShaderNodeMix")
    mix_wear.data_type = "RGBA"
    mix_wear.blend_type = "MIX"
    mix_wear.inputs[7].default_value = (min(1.0, base[0] * 1.55 + 0.18), min(1.0, base[1] * 1.55 + 0.18), min(1.0, base[2] * 1.55 + 0.18), 1.0)
    links.new(edge_map.outputs["Result"], mix_wear.inputs[0])
    links.new(color_out, mix_wear.inputs[6])
    links.new(mix_wear.outputs[2], bsdf.inputs["Base Color"])

    # Roughness modulation
    rough_map = nodes.new("ShaderNodeMapRange")
    rough_map.inputs["To Min"].default_value = max(0.08, roughness - 0.14)
    rough_map.inputs["To Max"].default_value = min(0.95, roughness + 0.18)
    links.new(noise_macro.outputs["Fac"], rough_map.inputs["Value"])
    links.new(rough_map.outputs["Result"], bsdf.inputs["Roughness"])

    bsdf.inputs["Metallic"].default_value = metallic

    # Subtle machined surface bump
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.08
    bump.inputs["Distance"].default_value = 0.0015
    links.new(noise_fine.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])


def build_materials(parts_spec: dict[str, Any]) -> dict[str, Any]:
    materials: dict[str, Any] = {}
    for mat_def in parts_spec.get("materials", []):
        mid = mat_def["id"]
        mat = bpy.data.materials.get(mid)
        if mat is None:
            mat = bpy.data.materials.new(name=mid)
        _build_worn_metal_tree(
            mat,
            base_hex=mat_def.get("base_color_hex", "#808080"),
            metallic=float(mat_def.get("metallic", 0.85)),
            roughness=float(mat_def.get("roughness", 0.42)),
            finish=str(mat_def.get("finish", "metallic")),
        )
        materials[mid] = mat
    return materials


def add_lathe_x(
    bm: Any,
    profile: list[tuple[float, float]],
    *,
    segments: int = 32,
    closed: bool = True,
    center_yz: tuple[float, float] = (0.0, 0.0),
) -> None:
    """Revolve a 2D (x, radius) profile around an axis parallel to +X."""
    cy, cz = center_yz
    rings: list[list[Any]] = []
    for x, r in profile:
        if r <= 1e-9:
            rings.append([bm.verts.new((x, cy, cz))])
        else:
            ring = []
            for i in range(segments):
                ang = math.tau * i / segments
                ring.append(bm.verts.new((x, cy + r * math.cos(ang), cz + r * math.sin(ang))))
            rings.append(ring)

    pairs = list(zip(rings, rings[1:]))
    if closed and len(rings) >= 3:
        pairs.append((rings[-1], rings[0]))

    for r_a, r_b in pairs:
        if len(r_a) == 1 and len(r_b) == 1:
            continue
        for i in range(segments):
            j = (i + 1) % segments
            if len(r_a) == 1:
                bm.faces.new((r_a[0], r_b[i], r_b[j]))
            elif len(r_b) == 1:
                bm.faces.new((r_a[i], r_b[0], r_a[j]))
            else:
                bm.faces.new((r_a[i], r_b[i], r_b[j], r_a[j]))


def add_box(bm: Any, center: tuple[float, float, float], size: tuple[float, float, float]) -> None:
    """Append an axis-aligned closed box to an existing bmesh."""
    sx, sy, sz = size
    cx, cy, cz = center
    mat = Matrix.Translation((cx, cy, cz)) @ Matrix.Diagonal((sx, sy, sz, 1.0))
    bmesh.ops.create_cube(bm, size=1.0, matrix=mat)


def add_radial_box_array_x(
    bm: Any,
    *,
    x_center: float,
    x_len: float,
    r_inner: float,
    r_outer: float,
    thickness: float,
    count: int,
    phase_deg: float = 0.0,
) -> None:
    """Append `count` closed radial blade/fin/strut boxes evenly spaced around the +X axis."""
    radial_len = r_outer - r_inner
    r_mid = 0.5 * (r_inner + r_outer)
    for idx in range(count):
        ang = math.radians(phase_deg + 360.0 * idx / count)
        rot = Matrix.Rotation(ang, 4, "X")
        world_pos = Matrix.Translation((x_center, 0.0, 0.0)) @ rot @ Vector((0.0, r_mid, 0.0))
        mat = Matrix.Translation(world_pos) @ rot @ Matrix.Diagonal((x_len, radial_len, thickness, 1.0))
        bmesh.ops.create_cube(bm, size=1.0, matrix=mat)


def add_bolt_ring_x(
    bm: Any,
    *,
    x_pos: float,
    bolt_circle_r: float,
    bolt_r: float,
    bolt_len: float,
    count: int,
    sides: int = 6,
    phase_deg: float = 0.0,
) -> None:
    """Append a ring of axial hex/octagonal bolt heads centered at x_pos on radius bolt_circle_r."""
    rot_x = Matrix.Rotation(math.pi / 2.0, 4, "Y")
    for idx in range(count):
        ang = math.radians(phase_deg + 360.0 * idx / count)
        cy = bolt_circle_r * math.cos(ang)
        cz = bolt_circle_r * math.sin(ang)
        mat = Matrix.Translation((x_pos, cy, cz)) @ rot_x
        bmesh.ops.create_cone(
            bm,
            cap_ends=True,
            cap_tris=False,
            segments=sides,
            radius1=bolt_r,
            radius2=bolt_r,
            depth=bolt_len,
            matrix=mat,
        )


def finalize_part(
    bm: Any,
    *,
    part_def: dict[str, Any],
    section_id: str,
    collection: Any,
    materials: dict[str, Any],
    detail: dict[str, Any] | None = None,
    smooth: bool = True,
) -> Any:
    """Weld seam vertices, ensure outward normals, create semantic Mesh Object."""
    part_id = part_def["id"]
    material_id = part_def["material_id"]

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new(name=part_id)
    bm.to_mesh(mesh)
    bm.free()

    if smooth:
        for poly in mesh.polygons:
            poly.use_smooth = True
        try:
            mesh.set_sharp_from_angle(angle=math.radians(35.0))
        except Exception:
            pass

    obj = bpy.data.objects.new(name=part_id, object_data=mesh)
    collection.objects.link(obj)
    mat = materials.get(material_id)
    if mat is not None:
        mesh.materials.append(mat)

    if detail and float(detail.get("bevel_width", 0.0)) > 0.0 and int(detail.get("bevel_segments", 0)) > 0:
        mod = obj.modifiers.new(name="hero_bevel", type="BEVEL")
        mod.width = float(detail["bevel_width"])
        mod.segments = int(detail["bevel_segments"])
        mod.limit_method = "ANGLE"
        mod.angle_limit = math.radians(40.0)

    obj["spec_part_id"] = part_id
    obj["spec_section_id"] = section_id
    obj["spec_material_id"] = material_id
    return obj


def build_shot_staging() -> list[Any]:
    """Optional cinematic hangar floor + bounded volumetric afterburner exhaust plume (`shot_mode=True`)."""
    coll = ensure_collection("90_shot_staging")
    created: list[Any] = []

    # 1. Dark brushed-concrete hangar floor below engine (Z = -0.58)
    bm_floor = bmesh.new()
    add_box(bm_floor, center=(0.2, 0.0, -0.60), size=(8.0, 6.0, 0.04))
    mesh_f = bpy.data.meshes.new("hangar_floor")
    bm_floor.to_mesh(mesh_f)
    bm_floor.free()
    mat_f = bpy.data.materials.new("hangar_concrete")
    _build_worn_metal_tree(mat_f, base_hex="#181C22", metallic=0.15, roughness=0.58, finish="matte")
    mesh_f.materials.append(mat_f)
    ob_f = bpy.data.objects.new("hangar_floor", mesh_f)
    coll.objects.link(ob_f)
    created.append(ob_f)

    # 2. Bounded volumetric afterburner plume aft of nozzle (X in [1.06, 2.35], never a world volume!)
    bm_plume = bmesh.new()
    plume_profile = [
        (1.06, 0.0),
        (1.06, 0.19),
        (1.45, 0.16),
        (1.95, 0.11),
        (2.35, 0.0),
    ]
    add_lathe_x(bm_plume, plume_profile, segments=32, closed=False)
    bmesh.ops.remove_doubles(bm_plume, verts=bm_plume.verts, dist=1e-7)
    bmesh.ops.recalc_face_normals(bm_plume, faces=bm_plume.faces)
    mesh_p = bpy.data.meshes.new("afterburner_plume")
    bm_plume.to_mesh(mesh_p)
    bm_plume.free()

    mat_p = bpy.data.materials.new("afterburner_volume")
    if mat_p.node_tree is None:
        mat_p.use_nodes = True
    tree = mat_p.node_tree
    nodes, links = tree.nodes, tree.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    vol = nodes.new("ShaderNodeVolumePrincipled")
    vol.inputs["Density"].default_value = 1.6
    vol.inputs["Color"].default_value = (1.0, 0.45, 0.12, 1.0)
    vol.inputs["Emission Strength"].default_value = 9.5
    vol.inputs["Emission Color"].default_value = (1.0, 0.52, 0.14, 1.0)
    links.new(vol.outputs["Volume"], out.inputs["Volume"])
    mesh_p.materials.append(mat_p)

    ob_p = bpy.data.objects.new("afterburner_plume", mesh_p)
    coll.objects.link(ob_p)
    created.append(ob_p)
    return created
