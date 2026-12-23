"""Shared deterministic bmesh & procedural PBR shader helpers for Jet Engine v4.

Open-Spine industrial afterburning turbofan architecture (headless Blender 5.x):
  - Multi-station swept twisted airfoil fan & compressor blades
  - Fillet-rounded 3D swept tubing with parallel-transport frames, hex AN-fittings & V-band clamps
  - 8-fold corrugated expansion bellows
  - Oriented structural truss beams, I-beams, gusset plates, hex bolts with washers & trunnions
  - Slotted twin-ring nozzle actuation bulkheads, V-gutter flameholder rings & interleaved turkey-feather flaps
  - Heavy industrial rail-mounted test stand with flanged steel wheel bogies & thrust load-cell pillar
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
        "tier": "standard",
        "is_hero": False,
        "seg_main": 20,
        "seg_shroud": 24,
        "seg_tube": 10,
        "seg_fine": 6,
        "bolt_count": 12,
        "bolt_sides": 6,
        "fan_blades": 16,
        "igv_count": 16,
        "blade_stages": 3,
        "blade_count": 16,
        "petal_count": 16,
        "bulkhead_webs": 12,
        "bellows_folds": 6,
        "cooler_fins": 7,
        "bevel_width": 0.0,
        "bevel_segments": 0,
    },
    "hero": {
        "tier": "hero",
        "is_hero": True,
        "seg_main": 64,
        "seg_shroud": 72,
        "seg_tube": 20,
        "seg_fine": 12,
        "bolt_count": 36,
        "bolt_sides": 6,
        "fan_blades": 26,
        "igv_count": 28,
        "blade_stages": 5,
        "blade_count": 32,
        "petal_count": 18,
        "bulkhead_webs": 18,
        "bellows_folds": 8,
        "cooler_fins": 14,
        "bevel_width": 0.0012,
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
    noise_fine.inputs["Scale"].default_value = 36.0
    noise_fine.inputs["Detail"].default_value = 8.0
    noise_fine.inputs["Roughness"].default_value = 0.65
    links.new(tex_coord.outputs["Object"], noise_fine.inputs["Vector"])

    noise_macro = nodes.new("ShaderNodeTexNoise")
    noise_macro.inputs["Scale"].default_value = 4.5
    noise_macro.inputs["Detail"].default_value = 3.0
    links.new(tex_coord.outputs["Object"], noise_macro.inputs["Vector"])

    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.28
    ramp.color_ramp.elements[0].color = (base[0] * 0.56, base[1] * 0.56, base[2] * 0.56, 1.0)
    ramp.color_ramp.elements[1].position = 0.76
    ramp.color_ramp.elements[1].color = (min(1.0, base[0] * 1.24), min(1.0, base[1] * 1.24), min(1.0, base[2] * 1.24), 1.0)
    links.new(noise_fine.outputs["Fac"], ramp.inputs["Fac"])
    color_out = ramp.outputs["Color"]

    if "scorched" in finish:
        # True aerospace axial heat-temper iridescence along exhaust petals (straw-gold -> violet -> electric blue -> soot!)
        sep_x = nodes.new("ShaderNodeSeparateXYZ")
        links.new(tex_coord.outputs["Object"], sep_x.inputs["Vector"])
        map_x = nodes.new("ShaderNodeMapRange")
        map_x.inputs["From Min"].default_value = 0.88
        map_x.inputs["From Max"].default_value = 1.24
        map_x.inputs["To Min"].default_value = 0.0
        map_x.inputs["To Max"].default_value = 1.0
        links.new(sep_x.outputs["X"], map_x.inputs["Value"])

        # Add subtle organic thermal variation from macro noise
        noise_off = nodes.new("ShaderNodeMath")
        noise_off.operation = "MULTIPLY_ADD"
        noise_off.inputs[1].default_value = 0.22
        noise_off.inputs[2].default_value = -0.11
        links.new(noise_macro.outputs["Fac"], noise_off.inputs[0])

        temp_fac = nodes.new("ShaderNodeMath")
        temp_fac.operation = "ADD"
        temp_fac.use_clamp = True
        links.new(map_x.outputs["Result"], temp_fac.inputs[0])
        links.new(noise_off.outputs[0], temp_fac.inputs[1])

        heat_ramp = nodes.new("ShaderNodeValToRGB")
        he = heat_ramp.color_ramp.elements
        he[0].position = 0.05
        he[0].color = (base[0], base[1], base[2], 1.0)  # forged dark titanium base
        he[1].position = 0.94
        he[1].color = srgb_hex_to_linear_rgba("#1E2432")  # scorched graphite trailing tip
        e_gold = heat_ramp.color_ramp.elements.new(0.28)
        e_gold.color = srgb_hex_to_linear_rgba("#9E7742")  # straw-gold temper
        e_purp = heat_ramp.color_ramp.elements.new(0.54)
        e_purp.color = srgb_hex_to_linear_rgba("#643F88")  # purple-violet temper
        e_blue = heat_ramp.color_ramp.elements.new(0.76)
        e_blue.color = srgb_hex_to_linear_rgba("#2B599E")  # electric cobalt heat-blue
        links.new(temp_fac.outputs[0], heat_ramp.inputs["Fac"])

        mix_heat = nodes.new("ShaderNodeMix")
        mix_heat.data_type = "RGBA"
        mix_heat.blend_type = "MIX"
        mix_heat.inputs[0].default_value = 0.82
        links.new(color_out, mix_heat.inputs[6])
        links.new(heat_ramp.outputs["Color"], mix_heat.inputs[7])
        color_out = mix_heat.outputs[2]
    elif "heat" in finish:
        tint_hex = "#5A3F85"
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
        mul_t.inputs[1].default_value = 0.38
        links.new(tint_ramp.outputs["Color"], mul_t.inputs[0])
        links.new(mul_t.outputs[0], mix_tint.inputs[0])
        links.new(color_out, mix_tint.inputs[6])
        color_out = mix_tint.outputs[2]

    ao = nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 4
    ao.inputs["Distance"].default_value = 0.042
    mix_ao = nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs[0].default_value = 0.65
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
    mix_wear.inputs[7].default_value = (min(1.0, base[0] * 1.6 + 0.18), min(1.0, base[1] * 1.6 + 0.18), min(1.0, base[2] * 1.6 + 0.18), 1.0)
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
    bump.inputs["Strength"].default_value = 0.08
    bump.inputs["Distance"].default_value = 0.0012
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


# ---------------------------------------------------------------------------
# Watertight Closed-Manifold Hard-Surface BMesh Primitives
# ---------------------------------------------------------------------------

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
    cleaned: list[tuple[float, float]] = []
    for x, r in profile:
        if cleaned and abs(cleaned[-1][0] - x) < 1e-8 and abs(cleaned[-1][1] - r) < 1e-8:
            continue
        cleaned.append((x, r))
    if closed and len(cleaned) >= 2 and abs(cleaned[0][0] - cleaned[-1][0]) < 1e-8 and abs(cleaned[0][1] - cleaned[-1][1]) < 1e-8:
        cleaned.pop()

    rings: list[list[Any]] = []
    for x, r in cleaned:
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


def _basis_from_dir(direction: Vector, up_hint: tuple[float, float, float] = (0.0, 0.0, 1.0)) -> tuple[Vector, Vector, Vector]:
    t = direction.normalized()
    hint = Vector(up_hint)
    if abs(t.dot(hint)) > 0.96:
        hint = Vector((0.0, 1.0, 0.0)) if abs(t.y) < 0.9 else Vector((1.0, 0.0, 0.0))
    u = t.cross(hint).normalized()
    v = t.cross(u).normalized()
    return t, u, v


def add_oriented_beam(
    bm: Any,
    p0: tuple[float, float, float],
    p1: tuple[float, float, float],
    width: float,
    height: float,
    *,
    up_hint: tuple[float, float, float] = (0.0, 0.0, 1.0),
) -> None:
    """Create a watertight rectangular structural beam spanning from p0 to p1."""
    v0, v1 = Vector(p0), Vector(p1)
    delta = v1 - v0
    length = delta.length
    if length < 1e-7:
        return
    t, u, v = _basis_from_dir(delta, up_hint=up_hint)
    mid = (v0 + v1) * 0.5
    rot = Matrix((
        (t.x, u.x, v.x, 0.0),
        (t.y, u.y, v.y, 0.0),
        (t.z, u.z, v.z, 0.0),
        (0.0, 0.0, 0.0, 1.0),
    ))
    mat = Matrix.Translation(mid) @ rot @ Matrix.Diagonal((length, width, height, 1.0))
    bmesh.ops.create_cube(bm, size=1.0, matrix=mat)


def add_cylinder_between(
    bm: Any,
    p0: tuple[float, float, float],
    p1: tuple[float, float, float],
    r0: float,
    r1: float | None = None,
    *,
    segments: int = 12,
) -> None:
    """Create a closed watertight tapered/straight cylinder spanning p0 -> p1."""
    v0, v1 = Vector(p0), Vector(p1)
    delta = v1 - v0
    length = delta.length
    if length < 1e-7:
        return
    rad1 = r0 if r1 is None else r1
    mid = (v0 + v1) * 0.5
    quat = delta.normalized().to_track_quat("Z", "Y")
    mat = Matrix.Translation(mid) @ quat.to_matrix().to_4x4()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=r0,
        radius2=rad1,
        depth=length,
        matrix=mat,
    )


def add_hex_bolt(
    bm: Any,
    pos: tuple[float, float, float],
    axis: tuple[float, float, float],
    *,
    head_r: float = 0.007,
    head_h: float = 0.008,
    washer_r: float | None = None,
    washer_h: float = 0.0025,
    sides: int = 6,
) -> None:
    """Place a watertight hex bolt head (and optional circular washer) protruding along `axis`."""
    p = Vector(pos)
    d = Vector(axis).normalized()
    start = p
    if washer_r is not None and washer_h > 1e-6:
        add_cylinder_between(bm, tuple(start), tuple(start + d * washer_h), washer_r, washer_r, segments=max(10, sides * 2))
        start = start + d * (washer_h * 0.92)
    add_cylinder_between(bm, tuple(start), tuple(start + d * head_h), head_r, head_r, segments=sides)


def add_i_beam_x(
    bm: Any,
    *,
    x0: float,
    x1: float,
    y: float,
    z: float,
    width: float,
    height: float,
    flange_t: float = 0.014,
    web_t: float = 0.014,
    rib_count: int = 0,
) -> None:
    """Build a realistic flanged I-beam girder along +X with optional vertical stiffening webs."""
    xc = 0.5 * (x0 + x1)
    xl = x1 - x0
    hh = 0.5 * height
    add_box(bm, (xc, y, z + hh - 0.5 * flange_t), (xl, width, flange_t))
    add_box(bm, (xc, y, z - hh + 0.5 * flange_t), (xl, width, flange_t))
    add_box(bm, (xc, y, z), (xl, web_t, max(0.004, height - 1.9 * flange_t)))
    if rib_count > 0:
        for i in range(rib_count):
            u = (i + 0.5) / rib_count
            rx = x0 + xl * u
            add_box(bm, (rx, y, z), (flange_t * 0.85, width * 0.92, max(0.004, height - 1.95 * flange_t)))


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
    pitch_tip_deg: float = 54.0,
    sweep_x: float = 0.0,
    stations_count: int = 3,
    phase_deg: float = 0.0,
) -> None:
    """Append `count` watertight twisted swept cambered airfoil fan/compressor blades around +X."""
    hc = chord * 0.5
    ht = thickness * 0.5
    local_cross = [
        (-hc, 0.0),
        (-hc * 0.25, ht),
        (hc * 0.35, ht * 0.55),
        (hc, 0.0),
        (hc * 0.35, -ht * 0.35),
        (-hc * 0.25, -ht * 0.72),
    ]
    n_st = max(2, stations_count)
    stations: list[tuple[float, float, float, float]] = []
    for k in range(n_st):
        u = k / (n_st - 1)
        rad = r_inner + (r_outer - r_inner) * u
        pitch = math.radians(pitch_root_deg + (pitch_tip_deg - pitch_root_deg) * u)
        scale_c = 1.0 + 0.14 * math.sin(u * math.pi) - 0.16 * u
        dx_sweep = sweep_x * math.sin(u * math.pi * 0.85)
        stations.append((rad, pitch, scale_c, dx_sweep))

    for idx in range(count):
        az = math.radians(phase_deg + 360.0 * idx / count)
        rot_x = Matrix.Rotation(az, 4, "X")
        rings: list[list[Any]] = []
        for rad, pitch, scale_c, dx_sw in stations:
            cp, sp = math.cos(pitch), math.sin(pitch)
            ring: list[Any] = []
            for lx, lz in local_cross:
                sx, sz = lx * scale_c, lz * scale_c
                rx = x_center + dx_sw + sx * cp - sz * sp
                rz = sx * sp + sz * cp
                ring.append(bm.verts.new(rot_x @ Vector((rx, rad, rz))))
            rings.append(ring)

        for r0, r1 in zip(rings, rings[1:]):
            n = len(r0)
            for k in range(n):
                kn = (k + 1) % n
                bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
        bm.faces.new(tuple(reversed(rings[0])))
        bm.faces.new(tuple(rings[-1]))


def add_turkey_feather_flaps_x(
    bm: Any,
    *,
    x_start: float,
    x_end: float,
    r_start: float,
    r_end: float,
    thickness: float,
    width_start: float,
    width_end: float,
    count: int,
    phase_deg: float = 0.0,
    segmented_panels: bool = False,
    dorsal_rib: bool = False,
    edge_flanges: bool = False,
    rivets: bool = False,
) -> None:
    """Append `count` true thin-plate tangential turkey-feather nozzle flaps around +X.

    In hero mode (`segmented_panels=True`, `edge_flanges=True`), renders crisp 3-step shingled
    overlapping thermal shield tiles + raised longitudinal side stiffening edge flanges + dorsal spine!
    """
    half_t = thickness * 0.5
    if segmented_panels:
        # True 3-tier terraced shingle steps (outer radius steps sharply at 33% and 67% like engine-nozzle.jpg!)
        axial_spec = [
            (0.00, half_t * 1.30, -half_t, 1.00),
            (0.32, half_t * 1.30, -half_t, 1.00),
            (0.335, half_t * 0.65, -half_t, 0.985),
            (0.35, half_t * 1.12, -half_t, 0.995),
            (0.65, half_t * 1.12, -half_t, 0.995),
            (0.665, half_t * 0.55, -half_t, 0.980),
            (0.68, half_t * 0.96, -half_t, 0.990),
            (1.00, half_t * 0.78, -half_t * 0.80, 0.990),
        ]
    else:
        axial_spec = [
            (0.00, half_t, -half_t, 1.00),
            (0.50, half_t, -half_t, 1.00),
            (1.00, half_t * 0.80, -half_t * 0.80, 1.00),
        ]

    for idx in range(count):
        az = math.radians(phase_deg + 360.0 * idx / count)
        rot_x = Matrix.Rotation(az, 4, "X")
        rings: list[list[Any]] = []
        for u, ro, ri, ws in axial_spec:
            x = x_start + (x_end - x_start) * u
            r_mid = r_start + (r_end - r_start) * u
            hw = 0.5 * (width_start + (width_end - width_start) * u) * ws
            sag = (hw * hw) / max(2.0 * r_mid, 0.1) * 0.65
            pts = [
                rot_x @ Vector((x, r_mid + ri - sag, -hw)),
                rot_x @ Vector((x, r_mid + ro - sag, -hw)),
                rot_x @ Vector((x, r_mid + ro, 0.0)),
                rot_x @ Vector((x, r_mid + ro - sag, hw)),
                rot_x @ Vector((x, r_mid + ri - sag, hw)),
                rot_x @ Vector((x, r_mid + ri, 0.0)),
            ]
            rings.append([bm.verts.new(p) for p in pts])

        for r0, r1 in zip(rings, rings[1:]):
            n = len(r0)
            for k in range(n):
                kn = (k + 1) % n
                bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
        bm.faces.new(tuple(reversed(rings[0])))
        bm.faces.new(tuple(rings[-1]))

        if dorsal_rib:
            p_rib0 = rot_x @ Vector((x_start + 0.012, r_start + half_t * 1.3 + 0.003, 0.0))
            p_rib1 = rot_x @ Vector((x_start + (x_end - x_start) * 0.66, r_start + (r_end - r_start) * 0.66 + half_t * 1.1 + 0.002, 0.0))
            add_oriented_beam(bm, tuple(p_rib0), tuple(p_rib1), width=0.009, height=0.009, up_hint=tuple(rot_x @ Vector((0.0, 1.0, 0.0))))

        if edge_flanges:
            # Twin raised longitudinal folded-metal stiffening edge flanges along left & right borders of each primary flap!
            for s_side in (-1.0, 1.0):
                hw0 = 0.5 * width_start * 0.90 * s_side
                hw1 = 0.5 * width_end * 0.90 * s_side
                sag0 = (hw0 * hw0) / max(2.0 * r_start, 0.1) * 0.65
                sag1 = (hw1 * hw1) / max(2.0 * r_end, 0.1) * 0.65
                p_e0 = rot_x @ Vector((x_start + 0.010, r_start + half_t * 1.3 - sag0 + 0.002, hw0))
                p_e1 = rot_x @ Vector((x_end - 0.012, r_end + half_t * 0.9 - sag1 + 0.002, hw1))
                add_oriented_beam(bm, tuple(p_e0), tuple(p_e1), width=0.0055, height=0.0065, up_hint=tuple(rot_x @ Vector((0.0, 1.0, 0.0))))

        if rivets:
            # 8 crisp aerospace micro-rivet heads along the 33% & 67% thermal shingle overlap seams!
            n_dir = rot_x @ Vector((0.0, 1.0, 0.0))
            for u_r, ro_s in ((0.30, 1.30), (0.63, 1.12)):
                xr = x_start + (x_end - x_start) * u_r
                rr = r_start + (r_end - r_start) * u_r
                hw_r = 0.5 * (width_start + (width_end - width_start) * u_r)
                for frac in (-0.64, -0.24, 0.24, 0.64):
                    z_off = hw_r * frac
                    sag_r = (z_off * z_off) / max(2.0 * rr, 0.1) * 0.65
                    p_rv = rot_x @ Vector((xr, rr + half_t * ro_s - sag_r - 0.0005, z_off))
                    add_cylinder_between(bm, tuple(p_rv), tuple(p_rv + n_dir * 0.0036), 0.0034, 0.0030, segments=6)


def add_slotted_bulkhead_ring_x(
    bm: Any,
    *,
    x_start: float,
    x_end: float,
    r_inner_a: float,
    r_inner_b: float,
    r_outer_a: float,
    r_outer_b: float,
    web_count: int = 18,
    bolt_sides: int = 6,
    seg: int = 48,
) -> None:
    """Build the twin-ring slotted machined nozzle actuation bulkhead with radial webs & aft hex bolts."""
    inner_prof = [(x_start, r_inner_a), (x_start, r_inner_b), (x_end, r_inner_b), (x_end, r_inner_a)]
    outer_prof = [(x_start, r_outer_a), (x_start, r_outer_b), (x_end, r_outer_b), (x_end, r_outer_a)]
    add_lathe_x(bm, inner_prof, segments=seg, closed=True)
    add_lathe_x(bm, outer_prof, segments=seg, closed=True)

    # Radial stiffening webs bridging inner & outer rings (leaving open lightening windows)
    add_radial_box_array_x(
        bm,
        x_center=0.5 * (x_start + x_end),
        x_len=(x_end - x_start) * 0.78,
        r_inner=r_inner_b - 0.003,
        r_outer=r_outer_a + 0.003,
        thickness=0.013,
        count=web_count,
        phase_deg=0.0,
    )
    # Large machined hex flange bolts & washers on aft face of outer ring
    r_bolt = 0.5 * (r_outer_a + r_outer_b)
    for idx in range(web_count):
        ang = math.tau * idx / web_count
        pos = (x_end - 0.001, r_bolt * math.cos(ang), r_bolt * math.sin(ang))
        add_hex_bolt(bm, pos, (1.0, 0.0, 0.0), head_r=0.010, head_h=0.010, washer_r=0.014, washer_h=0.003, sides=bolt_sides)


def add_v_gutter_ring_x(
    bm: Any,
    *,
    x_center: float,
    radius: float,
    width: float = 0.022,
    radial_h: float = 0.016,
    segments: int = 32,
) -> None:
    """Build a closed annular V-gutter afterburner flameholder ring centered on +X."""
    hw = width * 0.5
    hr = radial_h * 0.5
    prof = [
        (x_center - hw, radius),
        (x_center + hw, radius + hr),
        (x_center + hw, radius + hr * 0.45),
        (x_center - hw * 0.45, radius),
        (x_center + hw, radius - hr * 0.45),
        (x_center + hw, radius - hr),
    ]
    add_lathe_x(bm, prof, segments=segments, closed=True)


def _round_polyline(points: list[tuple[float, float, float]], corner_r: float = 0.022, steps: int = 3) -> list[Vector]:
    pts = [Vector(p) for p in points]
    if len(pts) <= 2 or corner_r <= 1e-6 or steps <= 0:
        return pts
    out: list[Vector] = [pts[0]]
    for i in range(1, len(pts) - 1):
        p_prev, p_cur, p_next = pts[i - 1], pts[i], pts[i + 1]
        v_in = p_cur - p_prev
        v_out = p_next - p_cur
        l_in, l_out = v_in.length, v_out.length
        if l_in < 1e-6 or l_out < 1e-6:
            out.append(p_cur)
            continue
        r_eff = min(corner_r, l_in * 0.38, l_out * 0.38)
        a = p_cur - v_in.normalized() * r_eff
        b = p_cur + v_out.normalized() * r_eff
        for s in range(steps + 1):
            t = s / steps
            omt = 1.0 - t
            pt = a * (omt * omt) + p_cur * (2.0 * omt * t) + b * (t * t)
            if (pt - out[-1]).length > 1e-6:
                out.append(pt)
    if (pts[-1] - out[-1]).length > 1e-6:
        out.append(pts[-1])
    return out


def add_swept_tube_3d(
    bm: Any,
    points: list[tuple[float, float, float]],
    radius: float,
    *,
    segments: int = 12,
    corner_r: float = 0.022,
    corner_steps: int = 3,
    end_collars: bool = False,
) -> None:
    """Build a watertight closed manifold 3D swept pipe with smooth rounded bends."""
    pts = _round_polyline(points, corner_r=corner_r, steps=corner_steps)
    if len(pts) < 2:
        return

    tangents: list[Vector] = []
    for i in range(len(pts)):
        if i == 0:
            t = (pts[1] - pts[0]).normalized()
        elif i == len(pts) - 1:
            t = (pts[-1] - pts[-2]).normalized()
        else:
            t = (pts[i] - pts[i - 1]).normalized() + (pts[i + 1] - pts[i]).normalized()
            t = t.normalized() if t.length > 1e-9 else (pts[i + 1] - pts[i]).normalized()
        tangents.append(t)

    ref = Vector((0.0, 0.0, 1.0)) if abs(tangents[0].z) < 0.9 else Vector((0.0, 1.0, 0.0))
    normal = tangents[0].cross(ref).normalized()
    binormal = tangents[0].cross(normal).normalized()

    rings: list[list[Any]] = []
    for i, (pt, tan) in enumerate(zip(pts, tangents)):
        if i > 0:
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

    c_start = bm.verts.new(pts[0])
    c_end = bm.verts.new(pts[-1])
    for s in range(segments):
        sn = (s + 1) % segments
        bm.faces.new((c_start, rings[0][sn], rings[0][s]))
        bm.faces.new((c_end, rings[-1][s], rings[-1][sn]))

    if end_collars:
        # Hex AN-fitting nut collars at both pipe terminations
        for pt, tan in ((pts[0], tangents[0]), (pts[-1], -tangents[-1])):
            add_cylinder_between(
                bm,
                tuple(pt + tan * 0.002),
                tuple(pt + tan * (0.002 + max(0.012, radius * 1.4))),
                radius * 1.55,
                radius * 1.55,
                segments=6,
            )


def add_bellows_x(
    bm: Any,
    *,
    x_start: float,
    x_end: float,
    r_inner: float,
    r_outer: float,
    folds: int = 8,
    segments: int = 16,
    center_yz: tuple[float, float] = (0.0, 0.0),
) -> None:
    """Append a multi-fold corrugated expansion bellows joint with twin V-band end collars along +X."""
    collar = min(0.012, (x_end - x_start) * 0.10)
    x_a = x_start + collar
    x_b = x_end - collar
    profile: list[tuple[float, float]] = [
        (x_start, 0.0),
        (x_start, r_outer * 1.06),
        (x_a, r_outer * 1.06),
        (x_a, r_inner),
    ]
    span = x_b - x_a
    for i in range(folds):
        xa = x_a + span * (i + 0.25) / folds
        xb = x_a + span * (i + 0.75) / folds
        xc = x_a + span * (i + 1.0) / folds
        profile.append((xa, r_outer))
        profile.append((xb, r_inner))
        if i == folds - 1:
            profile.append((xc, r_inner))
    profile.extend([
        (x_b, r_outer * 1.06),
        (x_end, r_outer * 1.06),
        (x_end, 0.0),
    ])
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
            mesh.set_sharp_from_angle(angle=math.radians(34.0))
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
        mod.angle_limit = math.radians(42.0)

    obj["spec_part_id"] = part_id
    obj["spec_section_id"] = section_id
    obj["spec_material_id"] = material_id
    return obj


# ---------------------------------------------------------------------------
# Cinematic Shot Staging (Industrial Rail Test Stand + Hangar + Afterburner)
# ---------------------------------------------------------------------------

def _build_mach_diamond_volume_mat(intensity: float = 1.0, phase_offset: float = 0.0) -> Any:
    """Soft radial-falloff supersonic Mach-diamond volumetric afterburner shader (zero hard cone edges!)."""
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

    # Soft radial distance falloff from centerline (Y=0.5, Z=0.5) so plume edge fades seamlessly into air!
    dy = nodes.new("ShaderNodeMath")
    dy.operation = "SUBTRACT"
    dy.inputs[1].default_value = 0.5
    links.new(sep.outputs["Y"], dy.inputs[0])
    dz = nodes.new("ShaderNodeMath")
    dz.operation = "SUBTRACT"
    dz.inputs[1].default_value = 0.5
    links.new(sep.outputs["Z"], dz.inputs[0])

    dy2 = nodes.new("ShaderNodeMath")
    dy2.operation = "MULTIPLY"
    links.new(dy.outputs[0], dy2.inputs[0])
    links.new(dy.outputs[0], dy2.inputs[1])
    dz2 = nodes.new("ShaderNodeMath")
    dz2.operation = "MULTIPLY"
    links.new(dz.outputs[0], dz2.inputs[0])
    links.new(dz.outputs[0], dz2.inputs[1])

    r2 = nodes.new("ShaderNodeMath")
    r2.operation = "ADD"
    links.new(dy2.outputs[0], r2.inputs[0])
    links.new(dz2.outputs[0], r2.inputs[1])

    rad_fall = nodes.new("ShaderNodeMapRange")
    rad_fall.interpolation_type = "SMOOTHSTEP"
    rad_fall.inputs["From Min"].default_value = 0.0
    rad_fall.inputs["From Max"].default_value = 0.22
    rad_fall.inputs["To Min"].default_value = 1.0
    rad_fall.inputs["To Max"].default_value = 0.0
    links.new(r2.outputs[0], rad_fall.inputs["Value"])

    # Axial wave creates bright supersonic Mach shock diamonds along +X
    wave = nodes.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = "X"
    wave.wave_profile = "SIN"
    wave.inputs["Scale"].default_value = 4.8
    wave.inputs["Distortion"].default_value = 0.9
    wave.inputs["Detail"].default_value = 2.0
    wave.inputs["Phase Offset"].default_value = float(phase_offset)
    links.new(tc.outputs["Generated"], wave.inputs["Vector"])

    falloff = nodes.new("ShaderNodeMapRange")
    falloff.interpolation_type = "SMOOTHSTEP"
    falloff.inputs["From Min"].default_value = 0.0
    falloff.inputs["From Max"].default_value = 1.0
    falloff.inputs["To Min"].default_value = 1.0
    falloff.inputs["To Max"].default_value = 0.0
    links.new(sep.outputs["X"], falloff.inputs["Value"])

    # Combined radial * axial envelope
    env = nodes.new("ShaderNodeMath")
    env.operation = "MULTIPLY"
    links.new(rad_fall.outputs["Result"], env.inputs[0])
    links.new(falloff.outputs["Result"], env.inputs[1])

    # Color ramp: translucent magenta-violet outer shear -> amber-orange -> intense blue-white Mach shock core
    col_ramp = nodes.new("ShaderNodeValToRGB")
    elems = col_ramp.color_ramp.elements
    elems[0].position = 0.12
    elems[0].color = (0.72, 0.22, 0.42, 1.0)
    elems[1].position = 0.85
    elems[1].color = (0.72, 0.88, 1.0, 1.0)
    mid_el = col_ramp.color_ramp.elements.new(0.48)
    mid_el.color = (1.0, 0.56, 0.18, 1.0)
    links.new(wave.outputs["Fac"], col_ramp.inputs["Fac"])

    # Emission strength = (0.35 + 0.65 * wave) * env * intensity
    wave_boost = nodes.new("ShaderNodeMath")
    wave_boost.operation = "MULTIPLY_ADD"
    wave_boost.inputs[1].default_value = 0.72
    wave_boost.inputs[2].default_value = 0.28
    links.new(wave.outputs["Fac"], wave_boost.inputs[0])

    mul_emit = nodes.new("ShaderNodeMath")
    mul_emit.operation = "MULTIPLY"
    links.new(wave_boost.outputs[0], mul_emit.inputs[0])
    links.new(env.outputs[0], mul_emit.inputs[1])

    scale_emit = nodes.new("ShaderNodeMath")
    scale_emit.operation = "MULTIPLY"
    scale_emit.inputs[1].default_value = 26.0 * max(0.05, intensity)
    links.new(mul_emit.outputs[0], scale_emit.inputs[0])

    dens_mul = nodes.new("ShaderNodeMath")
    dens_mul.operation = "MULTIPLY"
    dens_mul.inputs[1].default_value = 0.95 * max(0.15, intensity)
    links.new(env.outputs[0], dens_mul.inputs[0])

    vol.inputs["Anisotropy"].default_value = 0.45
    links.new(dens_mul.outputs[0], vol.inputs["Density"])
    links.new(col_ramp.outputs["Color"], vol.inputs["Color"])
    links.new(col_ramp.outputs["Color"], vol.inputs["Emission Color"])
    links.new(scale_emit.outputs[0], vol.inputs["Emission Strength"])
    return mat


def _finish_staging_mesh(
    bm: Any,
    name: str,
    coll: Any,
    mat: Any,
    *,
    smooth: bool = True,
    bevel_w: float = 0.0,
) -> Any:
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    if smooth:
        for poly in mesh.polygons:
            poly.use_smooth = True
        try:
            mesh.set_sharp_from_angle(angle=math.radians(34.0))
        except Exception:
            pass
    mesh.materials.append(mat)
    ob = bpy.data.objects.new(name, mesh)
    coll.objects.link(ob)
    if bevel_w > 0.0:
        mod = ob.modifiers.new("stand_bevel", "BEVEL")
        mod.width = bevel_w
        mod.segments = 2
        mod.limit_method = "ANGLE"
        mod.angle_limit = math.radians(42.0)
    return ob


def build_shot_staging(
    frame: int = 72,
    *,
    detail: dict[str, Any] | None = None,
    include_plume: bool = True,
) -> list[Any]:
    """Industrial heavy rail test-bed, flanged steel wheel bogies, thrust load-cell tower & afterburner."""
    eff = detail or get_detail_profile("hero")
    is_hero = bool(eff.get("is_hero", True))
    seg_w = 32 if is_hero else 16
    seg_t = 16 if is_hero else 10
    bev = 0.0014 if is_hero else 0.0

    shot_spec = load_shot_spec()
    ab_intensity = curve_value(shot_spec, "afterburner_intensity", frame, default=1.0)

    # Monotonic cumulative phase integral so fan spins smoothly forward during both spool-up and cooldown
    spin_rad = sum(curve_value(shot_spec, "rpm_factor", f_i, default=1.0) for f_i in range(1, max(1, frame) + 1)) * 0.42
    for spin_name in ("intake_cone",):
        sob = bpy.data.objects.get(spin_name)
        if sob is not None:
            sob.rotation_euler.x = spin_rad

    coll = ensure_collection("90_shot_staging")
    created: list[Any] = []

    mat_floor = bpy.data.materials.new("hangar_concrete")
    _build_worn_metal_tree(mat_floor, base_hex="#181C22", metallic=0.12, roughness=0.54, finish="matte")
    mat_steel = bpy.data.materials.new("stand_steel_dark")
    _build_worn_metal_tree(mat_steel, base_hex="#34383E", metallic=0.84, roughness=0.46, finish="worn")
    mat_rail = bpy.data.materials.new("stand_rail_steel")
    _build_worn_metal_tree(mat_rail, base_hex="#555A60", metallic=0.92, roughness=0.34, finish="worn")
    mat_yel = bpy.data.materials.new("stand_hazard_yellow")
    _build_worn_metal_tree(mat_yel, base_hex="#C89216", metallic=0.12, roughness=0.46, finish="paint")

    # 1. Hangar concrete floor at Z = -0.960
    bm_floor = bmesh.new()
    add_box(bm_floor, (0.10, 0.0, -0.985), (12.0, 9.0, 0.05))
    created.append(_finish_staging_mesh(bm_floor, "hangar_floor", coll, mat_floor, smooth=False))

    # 2. Bolted twin industrial steel floor track rails (Z in [-0.960, -0.905], Y = +-0.420)
    bm_rails = bmesh.new()
    for ry in (-0.42, 0.42):
        # Continuous flanged steel rail (base plate + web + rail crown)
        add_box(bm_rails, (0.0, ry, -0.952), (3.40, 0.13, 0.016))
        add_box(bm_rails, (0.0, ry, -0.930), (3.40, 0.036, 0.034))
        add_box(bm_rails, (0.0, ry, -0.911), (3.40, 0.068, 0.014))
        # Bolted tie-down anchor clips & hex bolts every 0.34 m along track
        for k in range(-4, 5):
            ax = k * 0.36
            add_box(bm_rails, (ax, ry, -0.946), (0.075, 0.175, 0.022))
            for sy in (-0.068, 0.068):
                add_hex_bolt(bm_rails, (ax, ry + sy, -0.936), (0.0, 0.0, 1.0), head_r=0.010, head_h=0.010, washer_r=0.015, washer_h=0.003)
    # Cross tie-bars linking the two steel floor rails
    for tx in (-1.45, -0.55, 0.55, 1.45):
        add_box(bm_rails, (tx, 0.0, -0.952), (0.08, 0.72, 0.014))
    created.append(_finish_staging_mesh(bm_rails, "test_track_rails", coll, mat_rail, bevel_w=bev))

    # 3. Heavy Industrial Carriage Bed + 4 Flanged Wheel Bogies + Cradle Saddles + Thrust Reaction Tower
    bm_stand = bmesh.new()
    # Twin heavy I-beam longitudinal girders (X in [-1.18, +0.86], Y = +-0.42, Z center = -0.715, height = 0.13)
    for gy in (-0.42, 0.42):
        add_i_beam_x(bm_stand, x0=-1.18, x1=0.86, y=gy, z=-0.715, width=0.115, height=0.130, flange_t=0.016, web_t=0.016, rib_count=8 if is_hero else 4)
    # Heavy bolted cross-girders tying the bed frame
    for gx in (-1.14, -0.72, -0.34, 0.34, 0.82):
        add_box(bm_stand, (gx, 0.0, -0.715), (0.075, 0.74, 0.108))
    # Lower structural bed deck plate + hero diagonal X-braces & under-bed Hydraulic Power Unit (HPU) pump station!
    add_box(bm_stand, (-0.16, 0.0, -0.768), (1.92, 0.74, 0.022))
    if is_hero:
        # Diagonal X-cross chassis tension braces in front & aft deck bays
        add_oriented_beam(bm_stand, (-1.10, -0.34, -0.742), (-0.36, 0.34, -0.742), width=0.032, height=0.022)
        add_oriented_beam(bm_stand, (-1.10, 0.34, -0.742), (-0.36, -0.34, -0.742), width=0.032, height=0.022)
        add_oriented_beam(bm_stand, (0.36, -0.34, -0.742), (0.80, 0.34, -0.742), width=0.032, height=0.022)
        add_oriented_beam(bm_stand, (0.36, 0.34, -0.742), (0.80, -0.34, -0.742), width=0.032, height=0.022)
        # Compact Industrial Hydraulic Test Pump Unit (HPU) nestled cleanly on central deck (Z in [-0.757, -0.635])
        add_box(bm_stand, (-0.02, 0.0, -0.715), (0.36, 0.32, 0.088))
        # Finned electric hydraulic drive motor cylinder + filler breather cap + dual dial pressure gauges
        add_cylinder_between(bm_stand, (-0.28, -0.07, -0.700), (-0.08, -0.07, -0.700), 0.044, 0.044, segments=20)
        for xr_m in (-0.25, -0.22, -0.19, -0.16, -0.13):
            add_cylinder_between(bm_stand, (xr_m - 0.005, -0.07, -0.700), (xr_m + 0.005, -0.07, -0.700), 0.049, 0.049, segments=20)
        add_cylinder_between(bm_stand, (0.06, 0.09, -0.672), (0.06, 0.09, -0.642), 0.018, 0.020, segments=14)
        for xg_h in (0.04, 0.11):
            add_cylinder_between(bm_stand, (xg_h, -0.08, -0.672), (xg_h, -0.08, -0.644), 0.016, 0.016, segments=14)
        # Twin hydraulic supply lines routing from HPU out to the side umbilical junction boxes
        for s_h in (-1.0, 1.0):
            add_swept_tube_3d(bm_stand, [(0.02, 0.15 * s_h, -0.715), (0.02, 0.36 * s_h, -0.715), (-0.12, 0.48 * s_h, -0.715)], radius=0.008, segments=10, corner_r=0.025, end_collars=True)

    # 4 Bolted Cradle Saddle Pedestals rising cleanly from bed top (Z=-0.650) to AGB trunnion pads (Z=-0.516, 0.001 m mate!)
    for sx in (-0.34, 0.34):
        for sy in (-0.26, 0.26):
            add_box(bm_stand, (sx, sy, -0.588), (0.092, 0.090, 0.128))
            add_box(bm_stand, (sx, sy, -0.642), (0.156, 0.148, 0.018))
            s_out = 1.0 if sy > 0 else -1.0
            add_oriented_beam(bm_stand, (sx, sy + 0.03 * s_out, -0.540), (sx, 0.40 * s_out, -0.655), width=0.024, height=0.044)
            add_oriented_beam(bm_stand, (sx - 0.055, sy, -0.642), (sx - 0.028, sy, -0.538), width=0.036, height=0.020)
            add_oriented_beam(bm_stand, (sx + 0.055, sy, -0.642), (sx + 0.028, sy, -0.538), width=0.036, height=0.020)
            # Top machined cradle U-saddle cap + clamping bolts resting at Z=-0.516
            add_box(bm_stand, (sx, sy, -0.522), (0.114, 0.108, 0.012))
            if is_hero:
                # Forged U-clamp retainer collar walls + 4 base flange hex bolts + side lifting pin
                for dx_c in (-0.046, 0.046):
                    add_hex_bolt(bm_stand, (sx + dx_c, sy + 0.042 * s_out, -0.516), (0.0, 0.0, -1.0), head_r=0.006, head_h=0.014)
                for bx in (-0.060, 0.060):
                    for by_b in (-0.054, 0.054):
                        add_hex_bolt(bm_stand, (sx + bx, sy + by_b, -0.634), (0.0, 0.0, 1.0), head_r=0.008, head_h=0.008, washer_r=0.011, washer_h=0.0025)
            else:
                for bx in (-0.056, 0.056):
                    add_hex_bolt(bm_stand, (sx + bx, sy + 0.052 * s_out, -0.634), (0.0, 0.0, 1.0), head_r=0.008, head_h=0.008)

    # 4 Real Heavy Steel Rail-Bogie / Flanged Wheel Assemblies resting flush on rail crown (Z = -0.904)
    for wx in (-0.72, 0.56):
        for wy in (-0.42, 0.42):
            # Sculpted heavy steel bogie housing forks with arched bearing block caps & 4-bolt pillow blocks
            for dy in (-0.052, 0.052):
                add_box(bm_stand, (wx, wy + dy, -0.816), (0.220, 0.020, 0.072))
                # Cylindrical pillow-block bearing cap housing around wheel axle
                add_cylinder_between(bm_stand, (wx, wy + dy - 0.014, -0.836), (wx, wy + dy + 0.014, -0.836), 0.040, 0.036, segments=seg_t)
                for bdx in (-0.084, 0.084):
                    add_hex_bolt(bm_stand, (wx + bdx, wy + dy + (0.010 if dy > 0 else -0.010), -0.816), (0.0, 1.0 if dy > 0 else -1.0, 0.0), head_r=0.009, head_h=0.008, washer_r=0.012 if is_hero else None, washer_h=0.0025)
                if is_hero:
                    # 4 bearing-cap retainer bolts + central grease zerk nipple
                    s_y_out = 1.0 if dy > 0 else -1.0
                    for k_b in range(4):
                        a_b = math.radians(45.0 + 90.0 * k_b)
                        add_hex_bolt(bm_stand, (wx + 0.028 * math.cos(a_b), wy + dy + 0.014 * s_y_out, -0.836 + 0.028 * math.sin(a_b)), (0.0, s_y_out, 0.0), head_r=0.0045, head_h=0.005)
                    add_cylinder_between(bm_stand, (wx, wy + dy + 0.014 * s_y_out, -0.836), (wx, wy + dy + 0.026 * s_y_out, -0.836), 0.011, 0.009, segments=6)
            # Top bogie swivel/mounting plate + dual rubber-steel shock pad stack
            add_box(bm_stand, (wx, wy, -0.782), (0.245, 0.140, 0.018))
            # Horizontal heavy steel axle pin + end bearing caps
            add_cylinder_between(bm_stand, (wx, wy - 0.074, -0.836), (wx, wy + 0.074, -0.836), 0.022, 0.022, segments=seg_t)
            # Real flanged cylindrical steel wheel + hero 6-bolt wheel hub ring & spoked lightening bosses!
            add_cylinder_between(bm_stand, (wx, wy - 0.032, -0.836), (wx, wy + 0.032, -0.836), 0.068, 0.068, segments=seg_w)
            if is_hero:
                for s_wf in (-1.0, 1.0):
                    for k_sp in range(6):
                        a_sp = math.tau * k_sp / 6
                        add_cylinder_between(
                            bm_stand,
                            (wx + 0.042 * math.cos(a_sp), wy + 0.030 * s_wf, -0.836 + 0.042 * math.sin(a_sp)),
                            (wx + 0.042 * math.cos(a_sp), wy + 0.036 * s_wf, -0.836 + 0.042 * math.sin(a_sp)),
                            0.009,
                            0.009,
                            segments=8,
                        )
            # Inner & outer guiding wheel flanges (r=0.078) hugging the rail crown
            add_cylinder_between(bm_stand, (wx, wy - 0.038, -0.836), (wx, wy - 0.028, -0.836), 0.078, 0.078, segments=seg_w)
            add_cylinder_between(bm_stand, (wx, wy + 0.028, -0.836), (wx, wy + 0.038, -0.836), 0.078, 0.078, segments=seg_w)
            # Dual-side mechanical rail brake caliper shoes + brake actuation cylinder
            for s_bk in (-1.0, 1.0):
                add_box(bm_stand, (wx + 0.088 * s_bk, wy, -0.864), (0.030, 0.070, 0.040))
                if is_hero:
                    add_cylinder_between(bm_stand, (wx + 0.090 * s_bk, wy, -0.845), (wx + 0.090 * s_bk, wy, -0.790), 0.012, 0.012, segments=10)

    # Front Hydraulic Thrust Load-Cell Reaction Tower (directly matching step2-flat-view.jpg left anchor!)
    for gy in (-0.42, 0.42):
        add_box(bm_stand, (-1.28, gy, -0.742), (0.28, 0.095, 0.076))
    add_box(bm_stand, (-1.38, 0.0, -0.742), (0.09, 0.94, 0.082))
    # Twin A-frame inclined reaction buttresses + solid machined clevis ear caps + side reinforcement ribs
    for by in (-0.12, 0.12):
        add_oriented_beam(bm_stand, (-1.36, by, -0.710), (-1.22, by, -0.435), width=0.036, height=0.054)
        add_oriented_beam(bm_stand, (-1.10, by, -0.710), (-1.22, by, -0.435), width=0.036, height=0.048)
        add_box(bm_stand, (-1.22, by, -0.455), (0.112, 0.038, 0.074))
        if is_hero:
            # Rounded forged bearing boss rings around the thrust pivot axle
            add_cylinder_between(bm_stand, (-1.22, by - 0.024, -0.435), (-1.22, by + 0.024, -0.435), 0.046, 0.046, segments=20)
            # Bolted gusset plate on A-frame foot
            add_box(bm_stand, (-1.35, by, -0.690), (0.080, 0.052, 0.042))
    # Multi-stage heavy cylindrical hydraulic load-cell stack with 8-bolt top flange & 4-port side manifold block!
    add_cylinder_between(bm_stand, (-1.22, 0.0, -0.740), (-1.22, 0.0, -0.480), 0.078, 0.074, segments=seg_w)
    add_cylinder_between(bm_stand, (-1.22, 0.0, -0.500), (-1.22, 0.0, -0.474), 0.092, 0.092, segments=seg_w)
    add_box(bm_stand, (-1.22, 0.0, -0.570), (0.180, 0.185, 0.115))
    if is_hero:
        # 8-bolt circular top flange ring on hydraulic load cell + dual 4-port hydraulic manifold fittings
        for k_lc in range(8):
            a_lc = math.tau * k_lc / 8
            add_hex_bolt(bm_stand, (-1.22 + 0.080 * math.cos(a_lc), 0.080 * math.sin(a_lc), -0.474), (0.0, 0.0, 1.0), head_r=0.006, head_h=0.007)
        for s_m in (-1.0, 1.0):
            add_box(bm_stand, (-1.14, 0.105 * s_m, -0.560), (0.058, 0.036, 0.088))
            for dz_p in (-0.024, 0.0, 0.024):
                add_cylinder_between(bm_stand, (-1.11, 0.105 * s_m, -0.560 + dz_p), (-1.08, 0.105 * s_m, -0.560 + dz_p), 0.010, 0.010, segments=6)

    add_cylinder_between(bm_stand, (-1.22, -0.165, -0.435), (-1.22, 0.165, -0.435), 0.034, 0.034, segments=seg_t)
    if is_hero:
        # Giant hex locknuts on both ends of thrust load-cell pivot axle
        for s_ax in (-1.0, 1.0):
            add_cylinder_between(bm_stand, (-1.22, 0.162 * s_ax, -0.435), (-1.22, 0.184 * s_ax, -0.435), 0.026, 0.026, segments=6)

    # Horizontal stepped chrome thrust tie-rod + turnbuckle collar linking load-cell clevis back to front AGB lug
    add_cylinder_between(bm_stand, (-1.20, 0.0, -0.435), (-0.482, 0.0, -0.435), 0.024, 0.024, segments=seg_t)
    if is_hero:
        add_cylinder_between(bm_stand, (-1.14, 0.0, -0.435), (-1.04, 0.0, -0.435), 0.036, 0.036, segments=seg_t)
        add_cylinder_between(bm_stand, (-0.86, 0.0, -0.435), (-0.74, 0.0, -0.435), 0.033, 0.033, segments=6)
    add_box(bm_stand, (-0.505, 0.0, -0.435), (0.048, 0.088, 0.072))

    # Side umbilical instrumentation junction box (with cooling ribs & bolted lid) + 3 routed hydraulic test lines
    for sgn in (-1.0, 1.0):
        add_box(bm_stand, (-0.18, 0.505 * sgn, -0.715), (0.185, 0.058, 0.108))
        if is_hero:
            # 4 corner lid bolts + side splice fishplates along I-beam girder
            for bx_j in (-0.25, -0.11):
                for bz_j in (-0.752, -0.678):
                    add_hex_bolt(bm_stand, (bx_j, 0.534 * sgn, bz_j), (0.0, sgn, 0.0), head_r=0.0055, head_h=0.006)
            # Bolted steel splice fishplate on girder mid-flanks
            for x_fp in (-0.64, 0.42):
                add_box(bm_stand, (x_fp, 0.478 * sgn, -0.715), (0.095, 0.010, 0.090))
        for cx in (-0.82, -0.52, 0.16):
            add_box(bm_stand, (cx, 0.495 * sgn, -0.715), (0.026, 0.038, 0.086))
            if is_hero:
                for dz_cl in (-0.034, 0.034):
                    add_hex_bolt(bm_stand, (cx, 0.514 * sgn, -0.715 + dz_cl), (0.0, sgn, 0.0), head_r=0.0045, head_h=0.005)
        # Tightly contoured hydraulic test lines hugging the A-frame base & I-beam outer face (ZERO diagonal air cuts!)
        if is_hero:
            # Front A-frame bolted hydraulic pipe clip anchoring the vertical drop
            add_box(bm_stand, (-1.10, 0.24 * sgn, -0.700), (0.026, 0.080, 0.030))
        for k, dz in enumerate((-0.024, 0.0, 0.024)):
            t_path = [
                (-1.10, 0.105 * sgn, -0.560 + dz),
                (-1.10, 0.165 * sgn, -0.560 + dz),
                (-1.10, 0.165 * sgn, -0.715 + dz),
                (-1.10, 0.502 * sgn, -0.715 + dz),
                (-0.82, 0.502 * sgn, -0.715 + dz),
                (-0.26, 0.502 * sgn, -0.715 + dz),
                (-0.10, 0.502 * sgn, -0.715 + dz),
                (0.24, 0.502 * sgn, -0.705 + dz),
                (0.35, 0.495 * sgn, -0.625 + dz),
                (0.35, 0.340 * sgn, -0.555 + dz),
            ]
            add_swept_tube_3d(bm_stand, t_path, radius=0.0082, segments=max(8, seg_t - 4), corner_r=0.026, corner_steps=3, end_collars=is_hero)

    # Sheet-metal oil drip tray sitting cleanly on concrete floor beneath engine center (Z = -0.960)
    add_box(bm_stand, (0.05, 0.0, -0.954), (0.72, 0.56, 0.012))
    for rx, ry, sx, sy in ((0.05, 0.275, 0.72, 0.014), (0.05, -0.275, 0.72, 0.014), (-0.305, 0.0, 0.014, 0.56), (0.405, 0.0, 0.014, 0.56)):
        add_box(bm_stand, (rx, ry, -0.936), (sx, sy, 0.036))

    created.append(_finish_staging_mesh(bm_stand, "engine_test_stand", coll, mat_steel, bevel_w=bev))

    # 4. Chamfered Safety Hazard Yellow End Bumpers & Rail Chocks
    bm_yel = bmesh.new()
    for bx in (-1.44, 0.895):
        add_box(bm_yel, (bx, 0.0, -0.725), (0.038, 0.98, 0.088))
    # Wheel chock blocks seated on steel rail behind rear bogie
    for wy in (-0.42, 0.42):
        add_box(bm_yel, (0.74, wy, -0.892), (0.065, 0.090, 0.026))
    created.append(_finish_staging_mesh(bm_yel, "stand_hazard_bars", coll, mat_yel, bevel_w=bev))

    # 5. Volumetric Mach-diamond afterburner plume + fiery internal flameholder glow (omitted in pure clay inspection!)
    if include_plume:
        bm_plume = bmesh.new()
        plume_len = 0.65 + 1.18 * max(0.05, ab_intensity)
        r_scale = 0.72 + 0.28 * max(0.05, ab_intensity)
        plume_profile = [
            (1.18, 0.0),
            (1.18, 0.215 * r_scale),
            (1.18 + plume_len * 0.22, 0.195 * r_scale),
            (1.18 + plume_len * 0.48, 0.155 * r_scale),
            (1.18 + plume_len * 0.75, 0.105 * r_scale),
            (1.18 + plume_len, 0.0),
        ]
        add_lathe_x(bm_plume, plume_profile, segments=48, closed=False)
        bmesh.ops.remove_doubles(bm_plume, verts=bm_plume.verts, dist=1e-7)
        bmesh.ops.recalc_face_normals(bm_plume, faces=bm_plume.faces)
        mesh_p = bpy.data.meshes.new("afterburner_plume")
        bm_plume.to_mesh(mesh_p)
        bm_plume.free()
        mesh_p.materials.append(_build_mach_diamond_volume_mat(intensity=ab_intensity, phase_offset=frame * 0.55))
        ob_p = bpy.data.objects.new("afterburner_plume", mesh_p)
        coll.objects.link(ob_p)
        created.append(ob_p)

        # Dual internal ember lights: fiery red-orange core lighting the 3 V-gutter flameholder rings + exhaust spill light
        for lname, loc, energy, col, rad in (
            ("flameholder_core_glow", (0.76, 0.0, 0.0), 1400.0 * ab_intensity, (1.0, 0.22, 0.04), 0.14),
            ("afterburner_glow", (1.28, 0.0, 0.0), 950.0 * ab_intensity, (1.0, 0.46, 0.16), 0.24),
        ):
            glow_data = bpy.data.lights.new(lname, "POINT")
            glow_data.energy = energy
            glow_data.color = col
            glow_data.shadow_soft_size = rad
            glow_ob = bpy.data.objects.new(lname, glow_data)
            glow_ob.location = loc
            coll.objects.link(glow_ob)
            created.append(glow_ob)

    return created
