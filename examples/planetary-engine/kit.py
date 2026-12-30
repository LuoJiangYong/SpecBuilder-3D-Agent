"""Shared deterministic bmesh & procedural PBR shader kit for Sulawesi 03 Torque Engine.

Pure bmesh closed watertight manifolds (zero GUI bpy.ops dependencies), strictly metric meters
(1:1000 engineering scale: 30.0 m crater diameter x 9.40 m crenellated bronze crown height).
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

N_LEGS = 7
GAP = 0.008
LEG_UPPER_SLOPE_DEG = 20.0
LEG_LOWER_SLOPE_DEG = 31.0


def apply_contract_parameters(parts_spec: dict[str, Any] | None) -> dict[str, float]:
    """Apply named parameters from parts.json v1.2 onto kit geometric constants.

    Resets defaults first so repeated in-process builds remain 100% deterministic.
    """
    global GAP, LEG_UPPER_SLOPE_DEG, LEG_LOWER_SLOPE_DEG
    GAP = 0.008
    LEG_UPPER_SLOPE_DEG = 20.0
    LEG_LOWER_SLOPE_DEG = 31.0

    params = {
        str(p.get("id")): float(p["value"])
        for p in (parts_spec or {}).get("parameters", [])
        if isinstance(p, dict) and p.get("id") and isinstance(p.get("value"), (int, float))
    }
    if "standoff_gap_m" in params:
        GAP = max(0.002, min(0.030, params["standoff_gap_m"]))
    if "leg_upper_slope_deg" in params:
        LEG_UPPER_SLOPE_DEG = max(14.0, min(28.0, params["leg_upper_slope_deg"]))
    if "leg_lower_slope_deg" in params:
        LEG_LOWER_SLOPE_DEG = max(24.0, min(38.0, params["leg_lower_slope_deg"]))
    return {
        "standoff_gap_m": GAP,
        "leg_upper_slope_deg": LEG_UPPER_SLOPE_DEG,
        "leg_lower_slope_deg": LEG_LOWER_SLOPE_DEG,
    }


def theta_k(k: int) -> float:
    """Primary 7-fold radial axis angle (legs, footings, X-intakes, clamp arms, ochre trusses, dividers)."""
    return 2.0 * math.pi * k / N_LEGS


def phi_k(k: int) -> float:
    """Bisector 7-fold valley angle (keystone bridges, elevator bunkers, valley bridges, silver A-frames, nozzle bays)."""
    return theta_k(k) + math.pi / N_LEGS


def spine_z(r: float) -> float:
    """Locked piecewise-linear dorsal conveyor spine datum Z_spine(R) shared across Sec 10 & Sec 40.

    - Upper haunch (`LEG_UPPER_SLOPE_DEG`, default 20.0 deg): R in [6.50, 8.80]
    - Knee at R = 8.80: Z_knee = 4.650 - (8.80 - 6.50) * tan(upper)
    - Lower flank (`LEG_LOWER_SLOPE_DEG`, default 31.0 deg): R in [8.80, 12.85]
    """
    t_up = math.tan(math.radians(LEG_UPPER_SLOPE_DEG))
    t_lo = math.tan(math.radians(LEG_LOWER_SLOPE_DEG))
    z_knee = 4.650 - (8.80 - 6.50) * t_up
    if r <= 8.80:
        return 4.650 - (r - 6.50) * t_up
    return z_knee - (r - 8.80) * t_lo


def leg_deck_z(r: float) -> float:
    """Upper armored deck surface of each compound-arch leg (0.008 m below conveyor spine)."""
    if r <= 6.50:
        return 4.642
    return max(0.868, spine_z(r) - GAP)


def local_to_world(r: float, lat: float, z: float, angle: float) -> Vector:
    """Convert local radial (r along ray, lat perpendicular tangential, z up) to world Vector."""
    ca, sa = math.cos(angle), math.sin(angle)
    return Vector((r * ca - lat * sa, r * sa + lat * ca, z))


DETAIL_PROFILES: dict[str, dict[str, Any]] = {
    "standard": {
        "tier": "standard",
        "is_hero": False,
        "seg_ring": 28,
        "seg_crater": 42,
        "seg_tube": 8,
        "seg_nozzle": 8,
        "seg_fine": 6,
        "arc_segs": 3,
        "louver_count": 28,
        "rib_steps": 4,
        "gills_per_wall": 5,
        "bolts": False,
        "honeycomb_cells": 3,
    },
    "hero": {
        "tier": "hero",
        "is_hero": True,
        "seg_ring": 70,
        "seg_crater": 84,
        "seg_tube": 16,
        "seg_nozzle": 16,
        "seg_fine": 10,
        "arc_segs": 6,
        "louver_count": 70,
        "rib_steps": 9,
        "gills_per_wall": 12,
        "bolts": True,
        "honeycomb_cells": 6,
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


# ---------------------------------------------------------------------------
# Procedural Blender 5.x PBR Materials (13 Sulawesi 03 Official Materials)
# ---------------------------------------------------------------------------


def _build_pbr_material(mat: Any, spec: dict[str, Any]) -> None:
    if mat.node_tree is None:
        mat.use_nodes = True
    tree = mat.node_tree
    nodes = tree.nodes
    links = tree.links
    nodes.clear()

    out = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    base_hex = spec.get("base_color_hex", "#555A60")
    base = srgb_hex_to_linear_rgba(base_hex)
    finish = spec.get("finish", "worn_industrial_metal")
    metallic = float(spec.get("metallic", 0.5))
    roughness = float(spec.get("roughness", 0.5))
    coat = float(spec.get("coat_weight", 0.0))

    bsdf.inputs["Metallic"].default_value = metallic
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat

    # Emissive optical / plasma / ember materials
    em_hex = spec.get("emission_color_hex")
    em_strength = float(spec.get("emission_strength", 0.0))
    if em_hex and em_strength > 0.0:
        bsdf.inputs["Base Color"].default_value = base
        bsdf.inputs["Roughness"].default_value = roughness
        em_col = srgb_hex_to_linear_rgba(em_hex)
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = em_col
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = em_strength
        return

    # Procedural industrial weathering network (Object coordinates for scale-consistent grit)
    tex_coord = nodes.new("ShaderNodeTexCoord")
    geom = nodes.new("ShaderNodeNewGeometry")
    sep_pos = nodes.new("ShaderNodeSeparateXYZ")
    sep_nrm = nodes.new("ShaderNodeSeparateXYZ")
    links.new(geom.outputs["Position"], sep_pos.inputs["Vector"])
    links.new(geom.outputs["Normal"], sep_nrm.inputs["Vector"])

    noise_fine = nodes.new("ShaderNodeTexNoise")
    noise_fine.inputs["Scale"].default_value = 3.6 if "concrete" in finish else 5.2
    noise_fine.inputs["Detail"].default_value = 9.0
    noise_fine.inputs["Roughness"].default_value = 0.68
    links.new(tex_coord.outputs["Object"], noise_fine.inputs["Vector"])

    noise_macro = nodes.new("ShaderNodeTexNoise")
    noise_macro.inputs["Scale"].default_value = 0.42
    noise_macro.inputs["Detail"].default_value = 4.5
    noise_macro.inputs["Roughness"].default_value = 0.56
    links.new(tex_coord.outputs["Object"], noise_macro.inputs["Vector"])

    # Combine fine micro-grit (58%) + macro panel weathering (42%) cleanly into [0, 1]
    mix_n = nodes.new("ShaderNodeMix")
    mix_n.data_type = "FLOAT"
    mix_n.clamp_result = True
    mix_n.inputs["Factor"].default_value = 0.42
    links.new(noise_fine.outputs["Fac"], mix_n.inputs["A"])
    links.new(noise_macro.outputs["Fac"], mix_n.inputs["B"])

    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.24
    ramp.color_ramp.elements[0].color = (base[0] * 0.58, base[1] * 0.58, base[2] * 0.58, 1.0)
    ramp.color_ramp.elements[1].position = 0.84
    ramp.color_ramp.elements[1].color = (
        min(1.0, base[0] * 1.24),
        min(1.0, base[1] * 1.24),
        min(1.0, base[2] * 1.24),
        1.0,
    )
    links.new(mix_n.outputs["Result"], ramp.inputs["Fac"])

    # Cycles Ambient Occlusion crevice grime for deep recessed louvers, ribs & truss shadows
    ao = nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = 0.65 if "concrete" in finish else 0.48
    ao_ramp = nodes.new("ShaderNodeValToRGB")
    ao_ramp.color_ramp.elements[0].position = 0.18
    ao_ramp.color_ramp.elements[0].color = (0.36, 0.38, 0.42, 1.0)
    ao_ramp.color_ramp.elements[1].position = 0.88
    ao_ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    links.new(ao.outputs["AO"], ao_ramp.inputs["Fac"])

    mix_ao = nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 0.72
    links.new(ramp.outputs["Color"], mix_ao.inputs["A"])
    links.new(ao_ramp.outputs["Color"], mix_ao.inputs["B"])

    color_out = mix_ao.outputs["Result"]

    # High-elevation crown heat-scorch patina (Z = 7.6..9.4 m on non-yellow metallic armor)
    if metallic >= 0.45 and "ochre" not in mat.name and "yellow" not in mat.name:
        scorch_z = nodes.new("ShaderNodeMapRange")
        scorch_z.clamp = True
        scorch_z.inputs["From Min"].default_value = 7.5
        scorch_z.inputs["From Max"].default_value = 9.35
        scorch_z.inputs["To Min"].default_value = 0.0
        scorch_z.inputs["To Max"].default_value = 0.24
        links.new(sep_pos.outputs["Z"], scorch_z.inputs["Value"])

        scorch_mask = nodes.new("ShaderNodeMath")
        scorch_mask.operation = "MULTIPLY"
        links.new(scorch_z.outputs["Result"], scorch_mask.inputs[0])
        links.new(noise_macro.outputs["Fac"], scorch_mask.inputs[1])

        mix_scorch = nodes.new("ShaderNodeMix")
        mix_scorch.data_type = "RGBA"
        mix_scorch.blend_type = "MIX"
        mix_scorch.inputs["B"].default_value = srgb_hex_to_linear_rgba("#1A1716")
        links.new(scorch_mask.outputs["Value"], mix_scorch.inputs["Factor"])
        links.new(color_out, mix_scorch.inputs["A"])
        color_out = mix_scorch.outputs["Result"]

    # Low-elevation polar frost dusting on upward-facing surfaces near crater floor (Z <= 2.4 m)
    frost_z = nodes.new("ShaderNodeMapRange")
    frost_z.clamp = True
    frost_z.inputs["From Min"].default_value = 0.15
    frost_z.inputs["From Max"].default_value = 2.45
    frost_z.inputs["To Min"].default_value = 0.32 if "concrete" in finish else 0.18
    frost_z.inputs["To Max"].default_value = 0.0
    links.new(sep_pos.outputs["Z"], frost_z.inputs["Value"])

    up_mask = nodes.new("ShaderNodeMapRange")
    up_mask.clamp = True
    up_mask.inputs["From Min"].default_value = 0.38
    up_mask.inputs["From Max"].default_value = 0.88
    up_mask.inputs["To Min"].default_value = 0.0
    up_mask.inputs["To Max"].default_value = 1.0
    links.new(sep_nrm.outputs["Z"], up_mask.inputs["Value"])

    frost_a = nodes.new("ShaderNodeMath")
    frost_a.operation = "MULTIPLY"
    links.new(frost_z.outputs["Result"], frost_a.inputs[0])
    links.new(up_mask.outputs["Result"], frost_a.inputs[1])

    frost_fac = nodes.new("ShaderNodeMath")
    frost_fac.operation = "MULTIPLY"
    links.new(frost_a.outputs["Value"], frost_fac.inputs[0])
    links.new(noise_macro.outputs["Fac"], frost_fac.inputs[1])

    mix_frost = nodes.new("ShaderNodeMix")
    mix_frost.data_type = "RGBA"
    mix_frost.blend_type = "MIX"
    mix_frost.inputs["B"].default_value = srgb_hex_to_linear_rgba("#C2D0DE")
    links.new(frost_fac.outputs["Value"], mix_frost.inputs["Factor"])
    links.new(color_out, mix_frost.inputs["A"])
    links.new(mix_frost.outputs["Result"], bsdf.inputs["Base Color"])

    # Roughness variation driven by combined macro+micro weathering + frost lift
    r_map = nodes.new("ShaderNodeMapRange")
    r_map.clamp = True
    r_map.inputs["From Min"].default_value = 0.22
    r_map.inputs["From Max"].default_value = 0.80
    r_map.inputs["To Min"].default_value = max(0.08, roughness - 0.14)
    r_map.inputs["To Max"].default_value = min(0.96, roughness + 0.15)
    links.new(mix_n.outputs["Result"], r_map.inputs["Value"])

    r_frost = nodes.new("ShaderNodeMix")
    r_frost.data_type = "FLOAT"
    r_frost.clamp_result = True
    r_frost.inputs["B"].default_value = 0.78
    links.new(frost_fac.outputs["Value"], r_frost.inputs["Factor"])
    links.new(r_map.outputs["Result"], r_frost.inputs["A"])
    links.new(r_frost.outputs["Result"], bsdf.inputs["Roughness"])

    # Multi-scale micro bump relief
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.26 if "concrete" in finish else 0.12
    bump.inputs["Distance"].default_value = 0.03
    links.new(mix_n.outputs["Result"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])


def build_materials(parts_spec: dict[str, Any]) -> dict[str, Any]:
    mats: dict[str, Any] = {}
    for mspec in parts_spec.get("materials", []):
        mid = mspec["id"]
        mat = bpy.data.materials.new(name=mid)
        _build_pbr_material(mat, mspec)
        mats[mid] = mat
    return mats


# ---------------------------------------------------------------------------
# Watertight Closed-Manifold BMesh Primitives (Outward Normals Guaranteed)
# ---------------------------------------------------------------------------


def _new_face(bm: Any, verts: list[Any] | tuple[Any, ...], mat_idx: int) -> None:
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
    rot_z: float = 0.0,
    pitch_y: float = 0.0,
    mat_idx: int = 0,
) -> None:
    """Add a closed watertight box with optional local pitch_y then world rot_z."""
    hx, hy, hz = size_xyz[0] * 0.5, size_xyz[1] * 0.5, size_xyz[2] * 0.5
    if hx <= 1e-6 or hy <= 1e-6 or hz <= 1e-6:
        return
    c = Vector(center)
    rot = Matrix.Rotation(rot_z, 3, "Z") @ Matrix.Rotation(pitch_y, 3, "Y")
    corners = [
        Vector((sx * hx, sy * hy, sz * hz))
        for sz in (-1.0, 1.0)
        for sy in (-1.0, 1.0)
        for sx in (-1.0, 1.0)
    ]
    verts = [bm.verts.new(c + (rot @ v)) for v in corners]
    for fidx in (
        (0, 2, 3, 1),
        (4, 5, 7, 6),
        (0, 1, 5, 4),
        (2, 6, 7, 3),
        (0, 4, 6, 2),
        (1, 3, 7, 5),
    ):
        _new_face(bm, tuple(verts[i] for i in fidx), mat_idx)


def add_local_box(
    bm: Any,
    *,
    r: float,
    lat: float,
    z: float,
    dr: float,
    dlat: float,
    dz: float,
    angle: float,
    pitch: float = 0.0,
    mat_idx: int = 0,
) -> None:
    """Add a watertight box centered at radial (r, lat, z) aligned with ray `angle`."""
    center = local_to_world(r, lat, z, angle)
    add_box(bm, (center.x, center.y, center.z), (dr, dlat, dz), rot_z=angle, pitch_y=pitch, mat_idx=mat_idx)


def add_loft_quad_strip(
    bm: Any,
    rings: list[list[Vector]],
    *,
    mat_idx: int = 0,
    cap_start: bool = True,
    cap_end: bool = True,
) -> None:
    """Loft a closed watertight manifold tube/beam through N ordered 4-point (or M-point) rings."""
    if len(rings) < 2:
        return
    m = len(rings[0])
    v_rings = [[bm.verts.new(p) for p in ring] for ring in rings]
    for s in range(len(v_rings) - 1):
        r0, r1 = v_rings[s], v_rings[s + 1]
        for i in range(m):
            j = (i + 1) % m
            _new_face(bm, (r0[i], r0[j], r1[j], r1[i]), mat_idx)
    if cap_start:
        _new_face(bm, list(reversed(v_rings[0])), mat_idx)
    if cap_end:
        _new_face(bm, list(v_rings[-1]), mat_idx)


def add_prism_xy(
    bm: Any,
    pts_xy: list[tuple[float, float]],
    z0: float,
    z1: float,
    *,
    mat_idx: int = 0,
) -> None:
    """Extrude a closed CCW 2D polygon cleanly from z0 to z1."""
    if len(pts_xy) < 3 or z1 <= z0 + 1e-6:
        return
    bot = [bm.verts.new((x, y, z0)) for x, y in pts_xy]
    top = [bm.verts.new((x, y, z1)) for x, y in pts_xy]
    n = len(pts_xy)
    for i in range(n):
        j = (i + 1) % n
        _new_face(bm, (bot[i], bot[j], top[j], top[i]), mat_idx)
    _new_face(bm, list(reversed(bot)), mat_idx)
    _new_face(bm, list(top), mat_idx)


def add_cylinder_pts(
    bm: Any,
    p0: tuple[float, float, float] | Vector,
    p1: tuple[float, float, float] | Vector,
    r0: float,
    r1: float | None = None,
    *,
    segments: int = 12,
    mat_idx: int = 0,
) -> None:
    """Add a closed watertight cylinder or truncated cone (frustum) between 3D points p0 and p1."""
    v0, v1 = Vector(p0), Vector(p1)
    r_top = r0 if r1 is None else r1
    axis = v1 - v0
    if axis.length <= 1e-6 or r0 <= 1e-6 or r_top <= 1e-6:
        return
    z_dir = axis.normalized()
    ref = Vector((0.0, 0.0, 1.0)) if abs(z_dir.z) < 0.92 else Vector((1.0, 0.0, 0.0))
    x_dir = ref.cross(z_dir).normalized()
    y_dir = z_dir.cross(x_dir).normalized()

    ring0, ring1 = [], []
    for i in range(segments):
        a = 2.0 * math.pi * i / segments
        ca, sa = math.cos(a), math.sin(a)
        unit = x_dir * ca + y_dir * sa
        ring0.append(bm.verts.new(v0 + unit * r0))
        ring1.append(bm.verts.new(v1 + unit * r_top))

    for i in range(segments):
        j = (i + 1) % segments
        _new_face(bm, (ring0[i], ring0[j], ring1[j], ring1[i]), mat_idx)
    _new_face(bm, list(reversed(ring0)), mat_idx)
    _new_face(bm, list(ring1), mat_idx)


def add_ring_annulus(
    bm: Any,
    *,
    r_in: float,
    r_out: float,
    z0: float,
    z1: float,
    segments: int = 28,
    angle_offset: float = 0.0,
    r_in_top: float | None = None,
    r_out_top: float | None = None,
    mat_idx: int = 0,
    inner_mat_idx: int | None = None,
) -> None:
    """Add a closed watertight hollow cylindrical/conical ring between z0 and z1."""
    ri1 = r_in if r_in_top is None else r_in_top
    ro1 = r_out if r_out_top is None else r_out_top
    im = mat_idx if inner_mat_idx is None else inner_mat_idx
    if r_out <= r_in + 1e-5 or ro1 <= ri1 + 1e-5 or z1 <= z0 + 1e-5:
        return

    b_in, b_out, t_in, t_out = [], [], [], []
    for i in range(segments):
        a = angle_offset + 2.0 * math.pi * i / segments
        ca, sa = math.cos(a), math.sin(a)
        b_in.append(bm.verts.new((r_in * ca, r_in * sa, z0)))
        b_out.append(bm.verts.new((r_out * ca, r_out * sa, z0)))
        t_in.append(bm.verts.new((ri1 * ca, ri1 * sa, z1)))
        t_out.append(bm.verts.new((ro1 * ca, ro1 * sa, z1)))

    for i in range(segments):
        j = (i + 1) % segments
        _new_face(bm, (b_out[i], b_out[j], t_out[j], t_out[i]), mat_idx)
        _new_face(bm, (b_in[j], b_in[i], t_in[i], t_in[j]), im)
        _new_face(bm, (t_out[i], t_out[j], t_in[j], t_in[i]), mat_idx)
        _new_face(bm, (b_in[i], b_in[j], b_out[j], b_out[i]), mat_idx)


def add_sector_annulus(
    bm: Any,
    *,
    r_in: float,
    r_out: float,
    z0: float,
    z1: float,
    a0: float,
    a1: float,
    arc_segs: int = 4,
    r_in_top: float | None = None,
    r_out_top: float | None = None,
    mat_idx: int = 0,
    inner_mat_idx: int | None = None,
) -> None:
    """Add a closed watertight curved annular sector panel from angle a0 to a1."""
    ri1 = r_in if r_in_top is None else r_in_top
    ro1 = r_out if r_out_top is None else r_out_top
    im = mat_idx if inner_mat_idx is None else inner_mat_idx
    if a1 <= a0 + 1e-5 or z1 <= z0 + 1e-5 or r_out <= r_in + 1e-5 or ro1 <= ri1 + 1e-5:
        return

    b_in, b_out, t_in, t_out = [], [], [], []
    for i in range(arc_segs + 1):
        a = a0 + (a1 - a0) * i / arc_segs
        ca, sa = math.cos(a), math.sin(a)
        b_in.append(bm.verts.new((r_in * ca, r_in * sa, z0)))
        b_out.append(bm.verts.new((r_out * ca, r_out * sa, z0)))
        t_in.append(bm.verts.new((ri1 * ca, ri1 * sa, z1)))
        t_out.append(bm.verts.new((ro1 * ca, ro1 * sa, z1)))

    for i in range(arc_segs):
        j = i + 1
        _new_face(bm, (b_out[i], b_out[j], t_out[j], t_out[i]), mat_idx)
        _new_face(bm, (b_in[j], b_in[i], t_in[i], t_in[j]), im)
        _new_face(bm, (t_out[i], t_out[j], t_in[j], t_in[i]), mat_idx)
        _new_face(bm, (b_in[i], b_in[j], b_out[j], b_out[i]), mat_idx)

    # Radial end caps
    _new_face(bm, (b_in[0], b_out[0], t_out[0], t_in[0]), mat_idx)
    _new_face(bm, (b_out[-1], b_in[-1], t_in[-1], t_out[-1]), mat_idx)


def add_hollow_nozzle_cone(
    bm: Any,
    *,
    center_xy: tuple[float, float],
    z0: float,
    z1: float,
    r_base_out: float,
    r_top_out: float,
    wall_thick: float,
    segments: int = 10,
    outer_mat: int = 0,
    throat_mat: int = 1,
) -> None:
    """Watertight hollow tapered aerospike sub-nozzle with recessed glowing throat floor."""
    cx, cy = center_xy
    r_top_in = max(0.02, r_top_out - wall_thick)
    r_mid_in = max(0.02, r_top_in * 0.72)
    z_throat = z0 + (z1 - z0) * 0.35

    b_out, t_out, t_in, m_in = [], [], [], []
    for i in range(segments):
        a = 2.0 * math.pi * i / segments
        ca, sa = math.cos(a), math.sin(a)
        b_out.append(bm.verts.new((cx + r_base_out * ca, cy + r_base_out * sa, z0)))
        t_out.append(bm.verts.new((cx + r_top_out * ca, cy + r_top_out * sa, z1)))
        t_in.append(bm.verts.new((cx + r_top_in * ca, cy + r_top_in * sa, z1)))
        m_in.append(bm.verts.new((cx + r_mid_in * ca, cy + r_mid_in * sa, z_throat)))

    for i in range(segments):
        j = (i + 1) % segments
        _new_face(bm, (b_out[i], b_out[j], t_out[j], t_out[i]), outer_mat)
        _new_face(bm, (t_out[i], t_out[j], t_in[j], t_in[i]), outer_mat)
        _new_face(bm, (t_in[i], t_in[j], m_in[j], m_in[i]), throat_mat)
    _new_face(bm, list(reversed(b_out)), outer_mat)
    _new_face(bm, list(m_in), throat_mat)


def add_torus_ring(
    bm: Any,
    *,
    r_major: float,
    r_minor: float,
    z_center: float,
    seg_major: int = 28,
    seg_minor: int = 8,
    mat_idx: int = 0,
) -> None:
    """Add a closed watertight circular pipe ring (torus) centered at Z=z_center."""
    rings = []
    for i in range(seg_major):
        a = 2.0 * math.pi * i / seg_major
        ca, sa = math.cos(a), math.sin(a)
        ring = []
        for j in range(seg_minor):
            b = 2.0 * math.pi * j / seg_minor
            rr = r_major + r_minor * math.cos(b)
            zz = z_center + r_minor * math.sin(b)
            ring.append(bm.verts.new((rr * ca, rr * sa, zz)))
        rings.append(ring)

    for i in range(seg_major):
        ni = (i + 1) % seg_major
        for j in range(seg_minor):
            nj = (j + 1) % seg_minor
            _new_face(bm, (rings[i][j], rings[ni][j], rings[ni][nj], rings[i][nj]), mat_idx)


def add_strut_beam(
    bm: Any,
    p0: Vector,
    p1: Vector,
    width: float,
    depth: float,
    *,
    mat_idx: int = 0,
) -> None:
    """Add a watertight rectangular-section structural girder between arbitrary 3D points p0 and p1."""
    axis = p1 - p0
    if axis.length <= 1e-6:
        return
    z_dir = axis.normalized()
    ref = Vector((0.0, 0.0, 1.0)) if abs(z_dir.z) < 0.92 else Vector((1.0, 0.0, 0.0))
    x_dir = ref.cross(z_dir).normalized() * (width * 0.5)
    y_dir = z_dir.cross(x_dir).normalized() * (depth * 0.5)

    r0 = [p0 - x_dir - y_dir, p0 + x_dir - y_dir, p0 + x_dir + y_dir, p0 - x_dir + y_dir]
    r1 = [p1 - x_dir - y_dir, p1 + x_dir - y_dir, p1 + x_dir + y_dir, p1 - x_dir + y_dir]
    add_loft_quad_strip(bm, [r0, r1], mat_idx=mat_idx)


def finalize_part(
    bm: Any,
    *,
    part_spec: dict[str, Any],
    section_id: str,
    collection: Any,
    materials: dict[str, Any],
) -> Any:
    """Weld, orient outward normals, respect pivot, bind material slots, and link to Collection."""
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


# ---------------------------------------------------------------------------
# Cinematic Shot-Mode Staging (Strictly Excluded From L2 Asset Validation)
# ---------------------------------------------------------------------------


def _build_soft_plasma_material(
    name: str,
    *,
    inner_hex: str,
    outer_hex: str,
    strength: float,
    facing_power: float,
    z_bot: float,
    z_top: float,
    base_opacity: float,
    shock_amp: float = 0.22,
) -> Any:
    """Edge-softened volumetric-look plasma plume shader using Layer Weight (Facing),
    axial Mach-shock bands, and stretched filament noise (zero hard cylinder edges)."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    out = nodes.new("ShaderNodeOutputMaterial")
    mix_sh = nodes.new("ShaderNodeMixShader")
    trans = nodes.new("ShaderNodeBsdfTransparent")
    emit = nodes.new("ShaderNodeEmission")

    geom = nodes.new("ShaderNodeNewGeometry")
    sep = nodes.new("ShaderNodeSeparateXYZ")
    links.new(geom.outputs["Position"], sep.inputs["Vector"])

    # 1. Smooth radial edge falloff via Layer Weight -> Facing^(facing_power) -> 0 at grazing silhouette!
    lw = nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.50
    inv_f = nodes.new("ShaderNodeMath")
    inv_f.operation = "SUBTRACT"
    inv_f.use_clamp = True
    inv_f.inputs[0].default_value = 1.0
    links.new(lw.outputs["Facing"], inv_f.inputs[1])

    edge_pow = nodes.new("ShaderNodeMath")
    edge_pow.operation = "POWER"
    edge_pow.use_clamp = True
    edge_pow.inputs[1].default_value = facing_power
    links.new(inv_f.outputs["Value"], edge_pow.inputs[0])

    # 2. Vertical elevation normalization (0 at crown exit, 1 at top fadeout)
    z_norm = nodes.new("ShaderNodeMapRange")
    z_norm.clamp = True
    z_norm.inputs["From Min"].default_value = z_bot
    z_norm.inputs["From Max"].default_value = z_top
    z_norm.inputs["To Min"].default_value = 0.0
    z_norm.inputs["To Max"].default_value = 1.0
    links.new(sep.outputs["Z"], z_norm.inputs["Value"])

    # Smooth fade-in at nozzle lip (Z = 8.9..10.6 m) & gradual upper-atmosphere taper
    z_fade_in = nodes.new("ShaderNodeMapRange")
    z_fade_in.clamp = True
    z_fade_in.inputs["From Min"].default_value = z_bot
    z_fade_in.inputs["From Max"].default_value = z_bot + 1.8
    z_fade_in.inputs["To Min"].default_value = 0.35
    z_fade_in.inputs["To Max"].default_value = 1.0
    links.new(sep.outputs["Z"], z_fade_in.inputs["Value"])

    z_fade_out = nodes.new("ShaderNodeMapRange")
    z_fade_out.clamp = True
    z_fade_out.inputs["From Min"].default_value = 0.55
    z_fade_out.inputs["From Max"].default_value = 1.0
    z_fade_out.inputs["To Min"].default_value = 1.0
    z_fade_out.inputs["To Max"].default_value = 0.12
    links.new(z_norm.outputs["Result"], z_fade_out.inputs["Value"])

    # 3. Axial Mach-shock plasma pulses + stretched vertical turbulence filaments
    z_wave_scale = nodes.new("ShaderNodeMath")
    z_wave_scale.operation = "MULTIPLY"
    z_wave_scale.inputs[1].default_value = 0.72
    links.new(sep.outputs["Z"], z_wave_scale.inputs[0])

    z_sin = nodes.new("ShaderNodeMath")
    z_sin.operation = "SINE"
    links.new(z_wave_scale.outputs["Value"], z_sin.inputs[0])

    shock_mod = nodes.new("ShaderNodeMath")
    shock_mod.operation = "MULTIPLY_ADD"
    shock_mod.inputs[1].default_value = shock_amp
    shock_mod.inputs[2].default_value = 1.0 - 0.5 * shock_amp
    links.new(z_sin.outputs["Value"], shock_mod.inputs[0])

    tex_coord = nodes.new("ShaderNodeTexCoord")
    mapping = nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (1.8, 1.8, 0.14)
    links.new(tex_coord.outputs["Object"], mapping.inputs["Vector"])

    turb = nodes.new("ShaderNodeTexNoise")
    turb.inputs["Scale"].default_value = 2.4
    turb.inputs["Detail"].default_value = 6.0
    turb.inputs["Roughness"].default_value = 0.62
    links.new(mapping.outputs["Vector"], turb.inputs["Vector"])

    turb_range = nodes.new("ShaderNodeMapRange")
    turb_range.clamp = True
    turb_range.inputs["From Min"].default_value = 0.25
    turb_range.inputs["From Max"].default_value = 0.80
    turb_range.inputs["To Min"].default_value = 0.74
    turb_range.inputs["To Max"].default_value = 1.18
    links.new(turb.outputs["Fac"], turb_range.inputs["Value"])

    # Combine radial soft edge * vertical envelope * turbulence * base_opacity
    m1 = nodes.new("ShaderNodeMath")
    m1.operation = "MULTIPLY"
    links.new(edge_pow.outputs["Value"], m1.inputs[0])
    links.new(z_fade_in.outputs["Result"], m1.inputs[1])

    m2 = nodes.new("ShaderNodeMath")
    m2.operation = "MULTIPLY"
    links.new(m1.outputs["Value"], m2.inputs[0])
    links.new(z_fade_out.outputs["Result"], m2.inputs[1])

    m3 = nodes.new("ShaderNodeMath")
    m3.operation = "MULTIPLY"
    links.new(m2.outputs["Value"], m3.inputs[0])
    links.new(turb_range.outputs["Result"], m3.inputs[1])

    opac = nodes.new("ShaderNodeMath")
    opac.operation = "MULTIPLY"
    opac.use_clamp = True
    opac.inputs[1].default_value = base_opacity
    links.new(m3.outputs["Value"], opac.inputs[0])

    # Color gradient: blazing ice-white core -> deep ionized cobalt at outer grazing angle
    col_mix = nodes.new("ShaderNodeMix")
    col_mix.data_type = "RGBA"
    col_mix.inputs["A"].default_value = srgb_hex_to_linear_rgba(outer_hex)
    col_mix.inputs["B"].default_value = srgb_hex_to_linear_rgba(inner_hex)
    links.new(edge_pow.outputs["Value"], col_mix.inputs["Factor"])

    # Emission strength modulated by Mach-shock pulses
    str_mul = nodes.new("ShaderNodeMath")
    str_mul.operation = "MULTIPLY"
    str_mul.inputs[1].default_value = strength
    links.new(shock_mod.outputs["Value"], str_mul.inputs[0])

    links.new(col_mix.outputs["Result"], emit.inputs["Color"])
    links.new(str_mul.outputs["Value"], emit.inputs["Strength"])
    links.new(opac.outputs["Value"], mix_sh.inputs["Fac"])
    links.new(trans.outputs["BSDF"], mix_sh.inputs[1])
    links.new(emit.outputs["Emission"], mix_sh.inputs[2])
    links.new(mix_sh.outputs["Shader"], out.inputs["Surface"])
    return mat


def _build_permafrost_snow_material() -> Any:
    """Wind-carved polar permafrost snow & glacier ice shader (zero flat plastic gray)."""
    mat = bpy.data.materials.new("staging_permafrost_snow")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    out = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tex_coord = nodes.new("ShaderNodeTexCoord")

    # Wind-carved directional snowdrifts (stretched along X/Y)
    mapping = nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (0.14, 0.05, 0.12)
    links.new(tex_coord.outputs["Object"], mapping.inputs["Vector"])

    n_drift = nodes.new("ShaderNodeTexNoise")
    n_drift.inputs["Scale"].default_value = 1.6
    n_drift.inputs["Detail"].default_value = 6.0
    n_drift.inputs["Roughness"].default_value = 0.58
    links.new(mapping.outputs["Vector"], n_drift.inputs["Vector"])

    n_grain = nodes.new("ShaderNodeTexNoise")
    n_grain.inputs["Scale"].default_value = 6.5
    n_grain.inputs["Detail"].default_value = 8.0
    n_grain.inputs["Roughness"].default_value = 0.72
    links.new(tex_coord.outputs["Object"], n_grain.inputs["Vector"])

    mix_s = nodes.new("ShaderNodeMix")
    mix_s.data_type = "FLOAT"
    mix_s.clamp_result = True
    mix_s.inputs["Factor"].default_value = 0.35
    links.new(n_drift.outputs["Fac"], mix_s.inputs["A"])
    links.new(n_grain.outputs["Fac"], mix_s.inputs["B"])

    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.28
    ramp.color_ramp.elements[0].color = srgb_hex_to_linear_rgba("#6E8298")  # exposed frozen glacial slate/ice
    ramp.color_ramp.elements[1].position = 0.76
    ramp.color_ramp.elements[1].color = srgb_hex_to_linear_rgba("#C8D6E4")  # wind-packed polar snow
    links.new(mix_s.outputs["Result"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])

    r_map = nodes.new("ShaderNodeMapRange")
    r_map.clamp = True
    r_map.inputs["From Min"].default_value = 0.25
    r_map.inputs["From Max"].default_value = 0.78
    r_map.inputs["To Min"].default_value = 0.38
    r_map.inputs["To Max"].default_value = 0.84
    links.new(mix_s.outputs["Result"], r_map.inputs["Value"])
    links.new(r_map.outputs["Result"], bsdf.inputs["Roughness"])

    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.22
    if "Coat Roughness" in bsdf.inputs:
        bsdf.inputs["Coat Roughness"].default_value = 0.28

    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.28
    bump.inputs["Distance"].default_value = 0.08
    links.new(mix_s.outputs["Result"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def build_shot_staging(
    *,
    frame: int = 72,
    detail: dict[str, Any] | None = None,
    include_plume: bool = True,
) -> list[Any]:
    """Build cinematic permafrost ice-basin terrain, soft Fresnel plasma plume & bounce uplight."""
    detail = detail or {}
    plume_power = float(detail.get("plasma_intensity", 1.0))
    coll = ensure_collection("99_shot_staging")
    objs: list[Any] = []

    # 1. Subdivided Sculptural Permafrost Tundra Basin (R = 15.10 -> 145.0 m, smooth wind-carved snowdrifts)
    bm_ice = bmesh.new()
    seg = 96
    radii = [
        15.10, 16.5, 18.8, 21.8, 25.5, 30.0, 35.5, 42.0,
        50.0, 60.0, 72.0, 86.0, 102.0, 122.0, 145.0,
    ]
    rings = []
    for ri, rad in enumerate(radii):
        ring = []
        dist_frac = max(0.0, (rad - 15.10) / 130.0)
        amp = (dist_frac ** 1.25) * 4.8
        for i in range(seg):
            a = 2.0 * math.pi * i / seg
            if ri == 0:
                z_val = 0.02
            else:
                drift = (
                    0.52 * math.sin(a * 3.0 + rad * 0.045)
                    + 0.30 * math.cos(a * 7.0 - rad * 0.08)
                    + 0.18 * math.sin(a * 13.0 + rad * 0.14)
                )
                berm = 0.35 * math.exp(-((rad - 19.5) / 5.5) ** 2)
                z_val = 0.04 + berm + amp * (0.45 + 0.55 * drift)
            ring.append(bm_ice.verts.new((rad * math.cos(a), rad * math.sin(a), z_val)))
        rings.append(ring)
    for ri in range(len(rings) - 1):
        for i in range(seg):
            j = (i + 1) % seg
            _new_face(bm_ice, (rings[ri][i], rings[ri][j], rings[ri + 1][j], rings[ri + 1][i]), 0)
    bmesh.ops.recalc_face_normals(bm_ice, faces=bm_ice.faces)
    me_ice = bpy.data.meshes.new("permafrost_tundra_basin")
    bm_ice.to_mesh(me_ice)
    bm_ice.free()
    for poly in me_ice.polygons:
        poly.use_smooth = True

    me_ice.materials.append(_build_permafrost_snow_material())
    ob_ice = bpy.data.objects.new("permafrost_tundra_basin", me_ice)
    coll.objects.link(ob_ice)
    objs.append(ob_ice)

    # 2. Towering Soft-Edge Volumetric-Look Heavy-Ion Plasma Plume (3 nested Fresnel/Layer-Weight shells)
    if include_plume and plume_power > 0.05:
        z_bot = 8.95
        layers = (
            ("plasma_beam_core", 2.35, 3.30, 72.0, "#F2FCFF", "#7AD8FF", 44.0 * plume_power, 2.4, 0.96, 0.18),
            ("plasma_beam_sheath", 3.25, 4.75, 66.0, "#8AE2FF", "#1E90FF", 20.0 * plume_power, 3.6, 0.62, 0.28),
            ("plasma_beam_bloom", 4.25, 6.80, 58.0, "#3AA6FF", "#0A4FD6", 9.5 * plume_power, 5.2, 0.34, 0.24),
        )
        for layer_name, r_bot, r_top, z_top, in_hex, out_hex, strength, f_pow, b_opac, s_amp in layers:
            bm_p = bmesh.new()
            p_segs = 48
            z_steps = 20
            p_rings = []
            for zi in range(z_steps + 1):
                u = zi / z_steps
                zz = z_bot + (z_top - z_bot) * u
                # Gentle supersonic expansion + subtle Mach-diamond waist ripples
                mach = 1.0 + (0.045 if "core" in layer_name else 0.025) * math.sin(u * math.pi * 9.0) * (1.0 - 0.5 * u)
                rr = (r_bot + (r_top - r_bot) * (u ** 0.92)) * mach
                ring = [
                    bm_p.verts.new((rr * math.cos(2.0 * math.pi * si / p_segs), rr * math.sin(2.0 * math.pi * si / p_segs), zz))
                    for si in range(p_segs)
                ]
                p_rings.append(ring)
            for zi in range(z_steps):
                for si in range(p_segs):
                    sj = (si + 1) % p_segs
                    _new_face(bm_p, (p_rings[zi][si], p_rings[zi][sj], p_rings[zi + 1][sj], p_rings[zi + 1][si]), 0)
            bmesh.ops.recalc_face_normals(bm_p, faces=bm_p.faces)
            me_p = bpy.data.meshes.new(layer_name)
            bm_p.to_mesh(me_p)
            bm_p.free()
            for poly in me_p.polygons:
                poly.use_smooth = True

            mat_p = _build_soft_plasma_material(
                f"mat_{layer_name}",
                inner_hex=in_hex,
                outer_hex=out_hex,
                strength=strength,
                facing_power=f_pow,
                z_bot=z_bot,
                z_top=z_top,
                base_opacity=b_opac,
                shock_amp=s_amp,
            )
            me_p.materials.append(mat_p)

            ob_p = bpy.data.objects.new(layer_name, me_p)
            if hasattr(ob_p, "visible_shadow"):
                ob_p.visible_shadow = False
            coll.objects.link(ob_p)
            objs.append(ob_p)

        # 3. Physical Ion-Blue Plasma Bounce Uplight casting cyan scatter onto crown, legs & permafrost
        ld = bpy.data.lights.new("plasma_crown_bounce", "POINT")
        ld.energy = 85000.0 * plume_power
        ld.color = (0.32, 0.76, 1.0)
        ld.shadow_soft_size = 3.2
        lo = bpy.data.objects.new("plasma_crown_bounce", ld)
        lo.location = (0.0, 0.0, 12.6)
        coll.objects.link(lo)
        objs.append(lo)

    return objs
