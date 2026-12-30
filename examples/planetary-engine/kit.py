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

    noise_fine = nodes.new("ShaderNodeTexNoise")
    noise_fine.inputs["Scale"].default_value = 3.2 if "concrete" in finish else 4.8
    noise_fine.inputs["Detail"].default_value = 8.0
    noise_fine.inputs["Roughness"].default_value = 0.68
    links.new(tex_coord.outputs["Object"], noise_fine.inputs["Vector"])

    noise_macro = nodes.new("ShaderNodeTexNoise")
    noise_macro.inputs["Scale"].default_value = 0.45
    noise_macro.inputs["Detail"].default_value = 4.0
    noise_macro.inputs["Roughness"].default_value = 0.55
    links.new(tex_coord.outputs["Object"], noise_macro.inputs["Vector"])

    mix_n = nodes.new("ShaderNodeMath")
    mix_n.operation = "MULTIPLY_ADD"
    mix_n.inputs[1].default_value = 0.62
    links.new(noise_fine.outputs["Fac"], mix_n.inputs[0])
    links.new(noise_macro.outputs["Fac"], mix_n.inputs[2])

    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.25
    ramp.color_ramp.elements[0].color = (base[0] * 0.62, base[1] * 0.62, base[2] * 0.62, 1.0)
    ramp.color_ramp.elements[1].position = 0.85
    ramp.color_ramp.elements[1].color = (min(1.0, base[0] * 1.25), min(1.0, base[1] * 1.25), min(1.0, base[2] * 1.25), 1.0)
    links.new(noise_fine.outputs["Fac"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])

    # Roughness variation
    r_map = nodes.new("ShaderNodeMapRange")
    r_map.inputs["From Min"].default_value = 0.2
    r_map.inputs["From Max"].default_value = 0.8
    r_map.inputs["To Min"].default_value = max(0.08, roughness - 0.14)
    r_map.inputs["To Max"].default_value = min(0.96, roughness + 0.14)
    links.new(noise_fine.outputs["Fac"], r_map.inputs["Value"])
    links.new(r_map.outputs["Result"], bsdf.inputs["Roughness"])

    # Micro bump relief
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.22 if "concrete" in finish else 0.10
    bump.inputs["Distance"].default_value = 0.03
    links.new(noise_fine.outputs["Fac"], bump.inputs["Height"])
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


def build_shot_staging(
    *,
    frame: int = 72,
    detail: dict[str, Any] | None = None,
    include_plume: bool = True,
) -> list[Any]:
    """Build cinematic permafrost ice-basin terrain, searchlight cones & blue-white plasma beam."""
    detail = detail or {}
    plume_power = float(detail.get("plasma_intensity", 1.0))
    coll = ensure_collection("99_shot_staging")
    objs: list[Any] = []

    # 1. Outer Permafrost Tundra Basin (R = 15.10 -> 140.0 m, strictly outside engine crater!)
    bm_ice = bmesh.new()
    seg = 64
    radii = [15.10, 22.0, 38.0, 68.0, 125.0]
    rings = []
    for ri, rad in enumerate(radii):
        ring = []
        for i in range(seg):
            a = 2.0 * math.pi * i / seg
            ridge = 0.0 if ri == 0 else (0.55 * math.sin(a * 5.0 + ri) + 0.35 * math.cos(a * 9.0 - ri * 0.7)) * (ri * 0.7)
            z_val = 0.05 + ridge if ri > 0 else 0.02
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

    mat_ice = bpy.data.materials.new("staging_permafrost_snow")
    mat_ice.use_nodes = True
    bsdf = mat_ice.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = srgb_hex_to_linear_rgba("#9AA8B8")
        bsdf.inputs["Roughness"].default_value = 0.78
    me_ice.materials.append(mat_ice)
    ob_ice = bpy.data.objects.new("permafrost_tundra_basin", me_ice)
    coll.objects.link(ob_ice)
    objs.append(ob_ice)

    # 2. Towering Blue-White Heavy-Ion Fusion Plasma Beam (only when include_plume=True)
    if include_plume and plume_power > 0.05:
        for layer_name, r_bot, r_top, z_top, col_hex, strength in (
            ("plasma_beam_core", 2.95, 4.10, 68.0, "#E0F7FF", 38.0 * plume_power),
            ("plasma_beam_halo", 3.95, 5.90, 56.0, "#1E90FF", 14.0 * plume_power),
        ):
            bm_p = bmesh.new()
            add_cylinder_pts(bm_p, (0.0, 0.0, 9.25), (0.0, 0.0, z_top), r_bot, r_top, segments=32, mat_idx=0)
            bmesh.ops.recalc_face_normals(bm_p, faces=bm_p.faces)
            me_p = bpy.data.meshes.new(layer_name)
            bm_p.to_mesh(me_p)
            bm_p.free()

            mat_p = bpy.data.materials.new(f"mat_{layer_name}")
            mat_p.use_nodes = True
            nodes = mat_p.node_tree.nodes
            links = mat_p.node_tree.links
            nodes.clear()
            out = nodes.new("ShaderNodeOutputMaterial")
            mix = nodes.new("ShaderNodeMixShader")
            trans = nodes.new("ShaderNodeBsdfTransparent")
            emit = nodes.new("ShaderNodeEmission")
            emit.inputs["Color"].default_value = srgb_hex_to_linear_rgba(col_hex)
            emit.inputs["Strength"].default_value = strength
            mix.inputs["Fac"].default_value = 0.72 if "core" in layer_name else 0.28
            links.new(trans.outputs["BSDF"], mix.inputs[1])
            links.new(emit.outputs["Emission"], mix.inputs[2])
            links.new(mix.outputs["Shader"], out.inputs["Surface"])
            me_p.materials.append(mat_p)

            ob_p = bpy.data.objects.new(layer_name, me_p)
            coll.objects.link(ob_p)
            objs.append(ob_p)

    return objs
