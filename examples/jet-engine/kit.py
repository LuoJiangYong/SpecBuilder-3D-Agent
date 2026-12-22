"""Shared deterministic bmesh & procedural PBR shader helpers for jet-engine v3.

Headless Blender 5.x compatible (tested on Blender 5.3.1).
Adds cinematic hard-surface primitives:
  - Twisted swept airfoil compressor/fan blades (`add_twisted_airfoil_blades_x`)
  - Watertight 3D swept curved tubes with optional 6-fold bellows (`add_swept_tube_3d`, `add_bellows_x`)
  - Tapered feathered convergent-divergent exhaust petals (`add_tapered_petals_x`)
  - Wheeled industrial engine test stand + Mach-diamond volumetric afterburner (`build_shot_staging`)
  - Deterministic `shot.json` animation timing curves (`curve_value`, `apply_shot_frame`)

Inspired in part by cth9191/blender-to-web (MIT License), cleanly refactored
for SpecBuilder-3D-Agent's pure-contract architecture.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import bmesh  # type: ignore
import bpy  # type: ignore
from mathutils import Matrix, Vector  # type: ignore

HERE = Path(__file__).resolve().parent


DETAIL_PROFILES: dict[str, dict[str, Any]] = {
    "standard": {
        "seg_main": 28,
        "seg_shroud": 32,
        "seg_tube": 12,
        "bolt_count": 10,
        "bolt_sides": 6,
        "blade_stages": 3,
        "blade_count": 16,
        "petal_count": 16,
        "bevel_width": 0.0,
        "bevel_segments": 0,
    },
    "hero": {
        "seg_main": 96,
        "seg_shroud": 128,
        "seg_tube": 36,
        "bolt_count": 32,
        "bolt_sides": 8,
        "blade_stages": 6,
        "blade_count": 32,
        "petal_count": 24,
        "bevel_width": 0.0016,
        "bevel_segments": 2,
    },
}


def get_detail_profile(tier: str = "standard") -> dict[str, Any]:
    return dict(DETAIL_PROFILES.get(tier, DETAIL_PROFILES["standard"]))


def load_shot_spec() -> dict[str, Any]:
    p = HERE / "shot.json"
    if p.is_file():
        return json.loads(p.read_text(encoding="utf-8"))
    return {"fps": 24, "frames": 120, "curves": {}}


def curve_value(shot_spec: dict[str, Any], name: str, frame: int, default: float = 1.0) -> float:
    """Evaluate a smoothstep timing curve from shot.json purely as a function of frame number."""
    keys = shot_spec.get("curves", {}).get(name)
    if not keys:
        return default
    fps = float(shot_spec.get("fps", 24))
    t = max(0.0, (frame - 1) / max(fps, 1.0))
    if t <= keys[0][0]:
        return float(keys[0][1])
    for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
        if t <= t1:
            u = (t - t0) / max(t1 - t0, 1e-9)
            u = u * u * (3.0 - 2.0 * u)
            return float(v0 + (v1 - v0) * u)
    return float(keys[-1][1])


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

    noise_fine = nodes.new("ShaderNodeTexNoise")
    noise_fine.inputs["Scale"].default_value = 32.0
    noise_fine.inputs["Detail"].default_value = 8.0
    noise_fine.inputs["Roughness"].default_value = 0.65
    links.new(tex_coord.outputs["Object"], noise_fine.inputs["Vector"])

    noise_macro = nodes.new("ShaderNodeTexNoise")
    noise_macro.inputs["Scale"].default_value = 4.2
    noise_macro.inputs["Detail"].default_value = 3.0
    links.new(tex_coord.outputs["Object"], noise_macro.inputs["Vector"])

    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.28
    ramp.color_ramp.elements[0].color = (base[0] * 0.58, base[1] * 0.58, base[2] * 0.58, 1.0)
    ramp.color_ramp.elements[1].position = 0.76
    ramp.color_ramp.elements[1].color = (min(1.0, base[0] * 1.26), min(1.0, base[1] * 1.26), min(1.0, base[2] * 1.26), 1.0)
    links.new(noise_fine.outputs["Fac"], ramp.inputs["Fac"])
    color_out = ramp.outputs["Color"]

    if "heat" in finish or "scorched" in finish:
        tint_hex = "#5A3F85" if "heat" in finish else "#2A4A78"
        mix_tint = nodes.new("ShaderNodeMix")
        mix_tint.data_type = "RGBA"
        mix_tint.blend_type = "MIX"
        mix_tint.inputs[7].default_value = srgb_hex_to_linear_rgba(tint_hex)
        tint_ramp = nodes.new("ShaderNodeValToRGB")
        tint_ramp.color_ramp.elements[0].position = 0.40
        tint_ramp.color_ramp.elements[1].position = 0.72
        links.new(noise_macro.outputs["Fac"], tint_ramp.inputs["Fac"])
        mul_t = nodes.new("ShaderNodeMath")
        mul_t.operation = "MULTIPLY"
        mul_t.inputs[1].default_value = 0.46 if "scorched" in finish else 0.36
        links.new(tint_ramp.outputs["Color"], mul_t.inputs[0])
        links.new(mul_t.outputs[0], mix_tint.inputs[0])
        links.new(color_out, mix_tint.inputs[6])
        color_out = mix_tint.outputs[2]

    ao = nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 4
    ao.inputs["Distance"].default_value = 0.038
    mix_ao = nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs[0].default_value = 0.62
    links.new(color_out, mix_ao.inputs[6])
    links.new(ao.outputs["Color"], mix_ao.inputs[7])
    color_out = mix_ao.outputs[2]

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
    edge_map.inputs["From Max"].default_value = 0.91
    edge_map.inputs["To Min"].default_value = 0.0
    edge_map.inputs["To Max"].default_value = 0.50
    links.new(dot.outputs["Value"], edge_map.inputs["Value"])

    mix_wear = nodes.new("ShaderNodeMix")
    mix_wear.data_type = "RGBA"
    mix_wear.blend_type = "MIX"
    mix_wear.inputs[7].default_value = (min(1.0, base[0] * 1.60 + 0.18), min(1.0, base[1] * 1.60 + 0.18), min(1.0, base[2] * 1.60 + 0.18), 1.0)
    links.new(edge_map.outputs["Result"], mix_wear.inputs[0])
    links.new(color_out, mix_wear.inputs[6])
    links.new(mix_wear.outputs[2], bsdf.inputs["Base Color"])

    rough_map = nodes.new("ShaderNodeMapRange")
    rough_map.inputs["To Min"].default_value = max(0.08, roughness - 0.15)
    rough_map.inputs["To Max"].default_value = min(0.95, roughness + 0.18)
    links.new(noise_macro.outputs["Fac"], rough_map.inputs["Value"])
    links.new(rough_map.outputs["Result"], bsdf.inputs["Roughness"])

    bsdf.inputs["Metallic"].default_value = metallic

    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.09
    bump.inputs["Distance"].default_value = 0.0014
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
    radial_len = r_outer - r_inner
    r_mid = 0.5 * (r_inner + r_outer)
    for idx in range(count):
        ang = math.radians(phase_deg + 360.0 * idx / count)
        rot = Matrix.Rotation(ang, 4, "X")
        world_pos = Matrix.Translation((x_center, 0.0, 0.0)) @ rot @ Vector((0.0, r_mid, 0.0))
        mat = Matrix.Translation(world_pos) @ rot @ Matrix.Diagonal((x_len, radial_len, thickness, 1.0))
        bmesh.ops.create_cube(bm, size=1.0, matrix=mat)


def add_twisted_airfoil_blades_x(
    bm: Any,
    *,
    x_center: float,
    chord: float,
    thickness: float,
    r_inner: float,
    r_outer: float,
    count: int,
    pitch_root_deg: float = 28.0,
    pitch_tip_deg: float = 52.0,
    phase_deg: float = 0.0,
) -> None:
    """Append `count` closed manifold twisted airfoil turbine/compressor blades around +X."""
    # 4-point diamond-cambered airfoil profile in local (dx, dz)
    half_c = chord * 0.5
    half_t = thickness * 0.5
    local_cross = [
        (-half_c, 0.0),
        (-half_c * 0.15, half_t),
        (half_c, 0.0),
        (-half_c * 0.15, -half_t),
    ]
    r_mid = 0.5 * (r_inner + r_outer)
    stations = [
        (r_inner, math.radians(pitch_root_deg), 1.0),
        (r_mid, math.radians(0.5 * (pitch_root_deg + pitch_tip_deg)), 0.92),
        (r_outer, math.radians(pitch_tip_deg), 0.78),
    ]

    for idx in range(count):
        az = math.radians(phase_deg + 360.0 * idx / count)
        rot_x = Matrix.Rotation(az, 4, "X")
        rings: list[list[Any]] = []
        for rad, pitch, scale_c in stations:
            cp, sp = math.cos(pitch), math.sin(pitch)
            ring: list[Any] = []
            for lx, lz in local_cross:
                sx, sz = lx * scale_c, lz * scale_c
                rx = x_center + sx * cp - sz * sp
                rz = sx * sp + sz * cp
                p_world = rot_x @ Vector((rx, rad, rz))
                ring.append(bm.verts.new(p_world))
            rings.append(ring)

        # Side quads between stations
        for r0, r1 in zip(rings, rings[1:]):
            n = len(r0)
            for k in range(n):
                kn = (k + 1) % n
                bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
        # Root & tip caps
        bm.faces.new(tuple(reversed(rings[0])))
        bm.faces.new(tuple(rings[-1]))


def add_tapered_petals_x(
    bm: Any,
    *,
    x_start: float,
    x_end: float,
    r_start_in: float,
    r_start_out: float,
    r_end_in: float,
    r_end_out: float,
    width_start: float,
    width_end: float,
    count: int,
    phase_deg: float = 0.0,
) -> None:
    """Append `count` closed convergent-divergent feathered exhaust nozzle petals around +X."""
    for idx in range(count):
        az = math.radians(phase_deg + 360.0 * idx / count)
        rot_x = Matrix.Rotation(az, 4, "X")
        hw0, hw1 = width_start * 0.5, width_end * 0.5
        pts0 = [
            rot_x @ Vector((x_start, r_start_in, -hw0)),
            rot_x @ Vector((x_start, r_start_out, -hw0)),
            rot_x @ Vector((x_start, r_start_out, hw0)),
            rot_x @ Vector((x_start, r_start_in, hw0)),
        ]
        pts1 = [
            rot_x @ Vector((x_end, r_end_in, -hw1)),
            rot_x @ Vector((x_end, r_end_out, -hw1)),
            rot_x @ Vector((x_end, r_end_out, hw1)),
            rot_x @ Vector((x_end, r_end_in, hw1)),
        ]
        v0 = [bm.verts.new(p) for p in pts0]
        v1 = [bm.verts.new(p) for p in pts1]
        for k in range(4):
            kn = (k + 1) % 4
            bm.faces.new((v0[k], v0[kn], v1[kn], v1[k]))
        bm.faces.new(tuple(reversed(v0)))
        bm.faces.new(tuple(v1))


def add_swept_tube_3d(
    bm: Any,
    points: list[tuple[float, float, float]],
    radius: float,
    *,
    segments: int = 12,
) -> None:
    """Build a watertight closed manifold 3D swept pipe along waypoints using parallel transport frames."""
    pts = [Vector(p) for p in points]
    if len(pts) < 2:
        return

    tangents: list[Vector] = []
    for i in range(len(pts)):
        if i == 0:
            t = (pts[1] - pts[0]).normalized()
        elif i == len(pts) - 1:
            t = (pts[-1] - pts[-2]).normalized()
        else:
            t = ((pts[i] - pts[i - 1]).normalized() + (pts[i + 1] - pts[i]).normalized())
            t = t.normalized() if t.length > 1e-9 else (pts[i + 1] - pts[i]).normalized()
        tangents.append(t)

    # Initial orthonormal frame
    ref = Vector((0.0, 0.0, 1.0)) if abs(tangents[0].z) < 0.9 else Vector((0.0, 1.0, 0.0))
    normal = tangents[0].cross(ref).normalized()
    binormal = tangents[0].cross(normal).normalized()

    rings: list[list[Any]] = []
    for i, (pt, tan) in enumerate(zip(pts, tangents)):
        if i > 0:
            # Parallel transport to minimize twist
            prev_t = tangents[i - 1]
            axis = prev_t.cross(tan)
            if axis.length > 1e-7:
                angle = prev_t.angle(tan)
                q = Matrix.Rotation(angle, 3, axis.normalized())
                normal = (q @ normal).normalized()
                binormal = tan.cross(normal).normalized()
        ring = []
        for s in range(segments):
            ang = math.tau * s / segments
            offset = (normal * math.cos(ang) + binormal * math.sin(ang)) * radius
            ring.append(bm.verts.new(pt + offset))
        rings.append(ring)

    for r0, r1 in zip(rings, rings[1:]):
        for s in range(segments):
            sn = (s + 1) % segments
            bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))

    # End caps with center vertex (clean watertight manifold)
    c_start = bm.verts.new(pts[0])
    c_end = bm.verts.new(pts[-1])
    for s in range(segments):
        sn = (s + 1) % segments
        bm.faces.new((c_start, rings[0][sn], rings[0][s]))
        bm.faces.new((c_end, rings[-1][s], rings[-1][sn]))


def add_bellows_x(
    bm: Any,
    *,
    x_start: float,
    x_end: float,
    r_inner: float,
    r_outer: float,
    folds: int = 6,
    segments: int = 16,
    center_yz: tuple[float, float] = (0.0, 0.0),
) -> None:
    """Append a 6-fold corrugated expansion bellows joint along +X."""
    profile: list[tuple[float, float]] = [(x_start, 0.0), (x_start, r_inner)]
    span = x_end - x_start
    for i in range(folds):
        xa = x_start + span * (i + 0.25) / folds
        xb = x_start + span * (i + 0.75) / folds
        xc = x_start + span * (i + 1.0) / folds
        profile.append((xa, r_outer))
        profile.append((xb, r_inner))
        if i == folds - 1:
            profile.append((xc, r_inner))
    profile.append((x_end, 0.0))
    add_lathe_x(bm, profile, segments=segments, closed=False, center_yz=center_yz)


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


def _build_mach_diamond_volume_mat(intensity: float = 1.0) -> Any:
    """Multi-layered supersonic Mach-diamond volumetric afterburner shader (blue-white core + amber shock rings)."""
    mat = bpy.data.materials.new("afterburner_mach_volume")
    if mat.node_tree is None:
        mat.use_nodes = True
    tree = mat.node_tree
    nodes, links = tree.nodes, tree.links
    nodes.clear()

    out = nodes.new("ShaderNodeOutputMaterial")
    vol = nodes.new("ShaderNodeVolumePrincipled")
    links.new(vol.outputs["Volume"], out.inputs["Volume"])

    tc = nodes.new("ShaderNodeTexCoord")
    sep = nodes.new("ShaderNodeSeparateXYZ")
    links.new(tc.outputs["Generated"], sep.inputs["Vector"])

    # Axial wave creates bright supersonic Mach shock diamonds along +X
    wave = nodes.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = "X"
    wave.wave_profile = "SIN"
    wave.inputs["Scale"].default_value = 5.5
    wave.inputs["Distortion"].default_value = 1.4
    wave.inputs["Detail"].default_value = 3.0
    links.new(tc.outputs["Generated"], wave.inputs["Vector"])

    # Axial falloff (strong near nozzle exit X=0, fades smoothly toward plume tip X=1)
    falloff = nodes.new("ShaderNodeMapRange")
    falloff.inputs["From Min"].default_value = 0.0
    falloff.inputs["From Max"].default_value = 1.0
    falloff.inputs["To Min"].default_value = 1.0
    falloff.inputs["To Max"].default_value = 0.04
    links.new(sep.outputs["X"], falloff.inputs["Value"])

    # Color ramp: deep orange-amber plume -> bright gold -> white-blue Mach diamond core
    col_ramp = nodes.new("ShaderNodeValToRGB")
    elems = col_ramp.color_ramp.elements
    elems[0].position = 0.15
    elems[0].color = (0.95, 0.24, 0.04, 1.0)
    elems[1].position = 0.88
    elems[1].color = (0.58, 0.82, 1.0, 1.0)
    mid_el = col_ramp.color_ramp.elements.new(0.55)
    mid_el.color = (1.0, 0.62, 0.18, 1.0)
    links.new(wave.outputs["Fac"], col_ramp.inputs["Fac"])

    mul_emit = nodes.new("ShaderNodeMath")
    mul_emit.operation = "MULTIPLY"
    links.new(wave.outputs["Fac"], mul_emit.inputs[0])
    links.new(falloff.outputs["Result"], mul_emit.inputs[1])

    scale_emit = nodes.new("ShaderNodeMath")
    scale_emit.operation = "MULTIPLY"
    scale_emit.inputs[1].default_value = 18.0 * max(0.05, intensity)
    links.new(mul_emit.outputs[0], scale_emit.inputs[0])

    vol.inputs["Density"].default_value = 1.35 * max(0.2, intensity)
    vol.inputs["Anisotropy"].default_value = 0.35
    links.new(col_ramp.outputs["Color"], vol.inputs["Color"])
    links.new(col_ramp.outputs["Color"], vol.inputs["Emission Color"])
    links.new(scale_emit.outputs[0], vol.inputs["Emission Strength"])
    return mat


def build_shot_staging(frame: int = 72) -> list[Any]:
    """Cinematic hangar floor + wheeled industrial test stand + Mach-diamond volumetric afterburner."""
    shot_spec = load_shot_spec()
    ab_intensity = curve_value(shot_spec, "afterburner_intensity", frame, default=1.0)
    rpm_factor = curve_value(shot_spec, "rpm_factor", frame, default=1.0)

    # Apply deterministic frame-driven spin to intake_cone & compressor_stage
    spin_rad = (frame * 0.42) * rpm_factor
    for spin_name in ("intake_cone", "compressor_stage"):
        sob = bpy.data.objects.get(spin_name)
        if sob is not None:
            sob.rotation_euler.x = spin_rad

    coll = ensure_collection("90_shot_staging")
    created: list[Any] = []

    # 1. Brushed dark concrete hangar floor at Z = -0.82
    bm_floor = bmesh.new()
    add_box(bm_floor, center=(0.2, 0.0, -0.84), size=(10.0, 8.0, 0.04))
    mesh_f = bpy.data.meshes.new("hangar_floor")
    bm_floor.to_mesh(mesh_f)
    bm_floor.free()
    mat_f = bpy.data.materials.new("hangar_concrete")
    _build_worn_metal_tree(mat_f, base_hex="#171B22", metallic=0.14, roughness=0.52, finish="matte")
    mesh_f.materials.append(mat_f)
    ob_f = bpy.data.objects.new("hangar_floor", mesh_f)
    coll.objects.link(ob_f)
    created.append(ob_f)

    # 2. Wheeled industrial engine test cradle / gantry frame beneath lower_keel_beam (Z in [-0.82, -0.45])
    bm_stand = bmesh.new()
    # Base steel H-frame rails
    add_box(bm_stand, center=(0.0, 0.34, -0.72), size=(1.18, 0.07, 0.07))
    add_box(bm_stand, center=(0.0, -0.34, -0.72), size=(1.18, 0.07, 0.07))
    add_box(bm_stand, center=(-0.48, 0.0, -0.72), size=(0.07, 0.74, 0.07))
    add_box(bm_stand, center=(0.48, 0.0, -0.72), size=(0.07, 0.74, 0.07))
    # Twin upright cradle pylons supporting lower_keel_beam (Z=-0.45)
    for xs in (-0.24, 0.24):
        add_box(bm_stand, center=(xs, 0.0, -0.585), size=(0.08, 0.16, 0.27))
        add_box(bm_stand, center=(xs, 0.18, -0.64), size=(0.06, 0.32, 0.06))
        add_box(bm_stand, center=(xs, -0.18, -0.64), size=(0.06, 0.32, 0.06))
    # Four heavy caster wheel assemblies touching Z=-0.82
    for wx in (-0.48, 0.48):
        for wy in (-0.34, 0.34):
            add_box(bm_stand, center=(wx, wy, -0.77), size=(0.09, 0.06, 0.09))
    bmesh.ops.remove_doubles(bm_stand, verts=bm_stand.verts, dist=1e-7)
    bmesh.ops.recalc_face_normals(bm_stand, faces=bm_stand.faces)
    mesh_st = bpy.data.meshes.new("engine_test_stand")
    bm_stand.to_mesh(mesh_st)
    bm_stand.free()
    mat_st = bpy.data.materials.new("stand_steel_dark")
    _build_worn_metal_tree(mat_st, base_hex="#232830", metallic=0.82, roughness=0.50, finish="worn")
    mesh_st.materials.append(mat_st)
    ob_st = bpy.data.objects.new("engine_test_stand", mesh_st)
    coll.objects.link(ob_st)
    created.append(ob_st)

    # Safety yellow bumper bars on test stand
    bm_yel = bmesh.new()
    for xs in (-0.56, 0.56):
        add_box(bm_yel, center=(xs, 0.0, -0.72), size=(0.04, 0.78, 0.06))
    mesh_y = bpy.data.meshes.new("stand_hazard_bars")
    bm_yel.to_mesh(mesh_y)
    bm_yel.free()
    mat_y = bpy.data.materials.new("stand_hazard_yellow")
    _build_worn_metal_tree(mat_y, base_hex="#C89216", metallic=0.10, roughness=0.48, finish="paint")
    mesh_y.materials.append(mat_y)
    ob_y = bpy.data.objects.new("stand_hazard_bars", mesh_y)
    coll.objects.link(ob_y)
    created.append(ob_y)

    # 3. Bounded volumetric Mach-diamond afterburner plume (X in [1.05, 2.55], never a world volume!)
    bm_plume = bmesh.new()
    plume_profile = [
        (1.05, 0.0),
        (1.05, 0.195),
        (1.38, 0.175),
        (1.75, 0.145),
        (2.15, 0.100),
        (2.55, 0.0),
    ]
    add_lathe_x(bm_plume, plume_profile, segments=40, closed=False)
    bmesh.ops.remove_doubles(bm_plume, verts=bm_plume.verts, dist=1e-7)
    bmesh.ops.recalc_face_normals(bm_plume, faces=bm_plume.faces)
    mesh_p = bpy.data.meshes.new("afterburner_plume")
    bm_plume.to_mesh(mesh_p)
    bm_plume.free()
    mesh_p.materials.append(_build_mach_diamond_volume_mat(intensity=ab_intensity))
    ob_p = bpy.data.objects.new("afterburner_plume", mesh_p)
    coll.objects.link(ob_p)
    created.append(ob_p)

    # Warm orange point light inside nozzle exit to cast realistic afterburner glow onto petals & hangar floor
    glow_data = bpy.data.lights.new("afterburner_glow", "POINT")
    glow_data.energy = 650.0 * ab_intensity
    glow_data.color = (1.0, 0.48, 0.16)
    glow_data.shadow_soft_size = 0.22
    glow_ob = bpy.data.objects.new("afterburner_glow", glow_data)
    glow_ob.location = (1.28, 0.0, 0.0)
    coll.objects.link(glow_ob)
    created.append(glow_ob)

    return created
