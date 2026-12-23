"""Section 10_core: Wide-chord swept fan rotor, waisted multi-stage compressor & annular combustor — v4."""

from __future__ import annotations

import math
from typing import Any

import bmesh  # type: ignore
from mathutils import Matrix, Vector  # type: ignore

import kit


def _build_intake_cone(part_def: dict[str, Any], collection: Any, materials: dict[str, Any], detail: dict[str, Any]) -> Any:
    bm = bmesh.new()
    seg = int(detail["seg_main"])
    is_hero = bool(detail.get("is_hero", False))

    # 1. Aerodynamic ogive nose spinner + anti-icing nose-cap seam + fan rotor hub strictly within X in [-1.039, -0.541], r <= 0.311
    if is_hero:
        profile = [
            (-0.995, 0.0),
            (-0.978, 0.026),
            (-0.932, 0.062),
            (-0.926, 0.062),
            (-0.922, 0.066),
            (-0.860, 0.102),
            (-0.785, 0.128),
            (-0.735, 0.136),
            (-0.728, 0.128),
            (-0.715, 0.128),
            (-0.708, 0.140),
            (-0.620, 0.152),
            (-0.541, 0.164),
            (-0.541, 0.0),
        ]
    else:
        profile = [
            (-0.995, 0.0),
            (-0.978, 0.026),
            (-0.930, 0.064),
            (-0.860, 0.102),
            (-0.785, 0.128),
            (-0.735, 0.136),
            (-0.728, 0.128),
            (-0.715, 0.128),
            (-0.708, 0.140),
            (-0.620, 0.152),
            (-0.541, 0.164),
            (-0.541, 0.0),
        ]
    kit.add_lathe_x(bm, profile, segments=seg, closed=False)

    # Spinner mounting flange hex bolt ring
    kit.add_bolt_ring_x(
        bm,
        x_pos=-0.720,
        bolt_circle_r=0.130,
        bolt_r=0.0045,
        bolt_len=0.012,
        count=int(detail["bolt_count"]) // 2 if not is_hero else 18,
        sides=int(detail["bolt_sides"]),
    )

    # 2. Wide-chord swept twisted fan blades (fully visible through front rolled bellmouth!)
    fan_count = int(detail["fan_blades"])
    kit.add_twisted_airfoil_blades_x(
        bm,
        x_center=-0.630,
        chord=0.122,
        thickness=0.013 if not is_hero else 0.010,
        r_inner=0.136,
        r_outer=0.303,  # clear of bellmouth inscribed wall r_in=0.314*cos(pi/24)=0.3113
        count=fan_count,
        pitch_root_deg=24.0,
        pitch_tip_deg=56.0,
        sweep_x=-0.022,
        stations_count=5 if is_hero else 3,
        phase_deg=0.0,
    )

    # Hero-tier fan blade mid-span snubbers/clappers, spinner balance bosses & blade root retaining bolts
    if is_hero:
        # 26 iconic turbofan mid-span snubber/clapper damping tabs bridging adjacent wide-chord fan blades!
        for idx in range(fan_count):
            az = math.tau * idx / fan_count
            ca, sa = math.cos(az), math.sin(az)
            ty, tz = -sa, ca
            p_s0 = (-0.646, 0.228 * ca - 0.024 * ty, 0.228 * sa - 0.024 * tz)
            p_s1 = (-0.634, 0.228 * ca + 0.024 * ty, 0.228 * sa + 0.024 * tz)
            kit.add_oriented_beam(bm, p_s0, p_s1, width=0.014, height=0.008, up_hint=(0.0, ca, sa))
        # Spinner forward dynamic-balance screw ring
        kit.add_bolt_ring_x(
            bm,
            x_pos=-0.818,
            bolt_circle_r=0.113,
            bolt_r=0.0038,
            bolt_len=0.008,
            count=8,
            sides=6,
        )
        kit.add_bolt_ring_x(
            bm,
            x_pos=-0.562,
            bolt_circle_r=0.156,
            bolt_r=0.004,
            bolt_len=0.010,
            count=24,
            sides=6,
        )

    return kit.finalize_part(bm, part_def=part_def, section_id="10_core", collection=collection, materials=materials, detail=detail)


def _build_compressor_stage(part_def: dict[str, Any], collection: Any, materials: dict[str, Any], detail: dict[str, Any]) -> Any:
    bm = bmesh.new()
    seg = int(detail["seg_main"])
    is_hero = bool(detail.get("is_hero", False))

    # 1. Hourglass waist-sculpted stepped axial compressor casing (X in [-0.540, +0.099], r <= 0.258 mid-waist <= 0.228)
    profile = [
        (-0.540, 0.0),
        (-0.540, 0.168),
        (-0.505, 0.252),
        (-0.460, 0.256),
        (-0.452, 0.236),
        (-0.365, 0.226),
        (-0.358, 0.238),
        (-0.340, 0.238),
        (-0.332, 0.218),
        (-0.225, 0.212),
        (-0.218, 0.224),
        (-0.200, 0.224),
        (-0.192, 0.204),
        (-0.075, 0.200),
        (-0.068, 0.214),
        (-0.050, 0.214),
        (-0.042, 0.198),
        (0.068, 0.200),
        (0.074, 0.218),
        (0.099, 0.218),
        (0.099, 0.0),
    ]
    kit.add_lathe_x(bm, profile, segments=seg, closed=False)

    # 2. Front Outlet Guide Vanes (OGV / IGV) bridging hub to fan shroud inner wall (r_out=0.309 -> 0.002 m mate!)
    kit.add_twisted_airfoil_blades_x(
        bm,
        x_center=-0.512,
        chord=0.042,
        thickness=0.008,
        r_inner=0.175,
        r_outer=0.309,
        count=int(detail["igv_count"]),
        pitch_root_deg=-18.0,
        pitch_tip_deg=-12.0,
        stations_count=3,
        phase_deg=7.5,
    )

    # 3. Three circumferential Variable Stator Vane (VSV) actuation sync rings + crank arms around the exposed waist
    vsv_rings = [(-0.285, 0.228), (-0.145, 0.216), (0.005, 0.212)]
    for x_vsv, r_vsv in vsv_rings:
        ring_prof = [
            (x_vsv - 0.008, r_vsv),
            (x_vsv - 0.008, r_vsv + 0.011),
            (x_vsv + 0.008, r_vsv + 0.011),
            (x_vsv + 0.008, r_vsv),
        ]
        kit.add_lathe_x(bm, ring_prof, segments=seg, closed=True)
        # Radial VSV crank bosses tying ring to casing wall
        kit.add_radial_box_array_x(
            bm,
            x_center=x_vsv,
            x_len=0.014,
            r_inner=r_vsv - 0.022,
            r_outer=r_vsv + 0.006,
            thickness=0.009,
            count=8 if not is_hero else 16,
            phase_deg=11.25,
        )

    # Longitudinal VSV master linkage rod & split-case bolted ribs
    if is_hero:
        for az_deg in (45.0, 135.0, 225.0, 315.0):
            az = math.radians(az_deg)
            p0 = (-0.305, 0.236 * math.cos(az), 0.236 * math.sin(az))
            p1 = (0.025, 0.220 * math.cos(az), 0.220 * math.sin(az))
            kit.add_cylinder_between(bm, p0, p1, 0.0055, 0.0055, segments=8)

    # Bolted mid & aft compressor casing flange bolt rings
    for x_b, r_b in ((-0.349, 0.232), (0.086, 0.212)):
        kit.add_bolt_ring_x(
            bm,
            x_pos=x_b,
            bolt_circle_r=r_b,
            bolt_r=0.0045,
            bolt_len=0.024,
            count=int(detail["bolt_count"]),
            sides=int(detail["bolt_sides"]),
        )

    return kit.finalize_part(bm, part_def=part_def, section_id="10_core", collection=collection, materials=materials, detail=detail)


def _build_combustor_core(part_def: dict[str, Any], collection: Any, materials: dict[str, Any], detail: dict[str, Any]) -> Any:
    bm = bmesh.new()
    seg = int(detail["seg_main"])
    is_hero = bool(detail.get("is_hero", False))

    # 1. Waisted-to-flared annular combustor & high/low-pressure turbine casing (X in [0.100, 0.559], r <= 0.311)
    profile = [
        (0.100, 0.0),
        (0.100, 0.218),
        (0.125, 0.218),
        (0.135, 0.204),
        (0.175, 0.232),
        (0.285, 0.236),
        (0.320, 0.220),
        (0.330, 0.234),
        (0.352, 0.234),
        (0.362, 0.224),
        (0.435, 0.242),
        (0.455, 0.258),
        (0.515, 0.264),
        (0.525, 0.278),
        (0.559, 0.278),
        (0.559, 0.0),
    ]
    kit.add_lathe_x(bm, profile, segments=seg, closed=False)

    # 2. Radial fuel injector bosses + circumferential fuel manifold collector ring (r_max = 0.262, clear of bypass ducts!)
    inj_count = 12 if not is_hero else 16
    kit.add_radial_box_array_x(
        bm,
        x_center=0.228,
        x_len=0.022,
        r_inner=0.228,
        r_outer=0.256,
        thickness=0.015,
        count=inj_count,
        phase_deg=15.0,
    )
    collector_prof = [
        (0.218, 0.248),
        (0.218, 0.260),
        (0.238, 0.260),
        (0.238, 0.248),
    ]
    kit.add_lathe_x(bm, collector_prof, segments=seg, closed=True)

    # Hero-tier axial waffle stiffening ribs along turbine case
    if is_hero:
        kit.add_radial_box_array_x(
            bm,
            x_center=0.405,
            x_len=0.085,
            r_inner=0.222,
            r_outer=0.246,
            thickness=0.008,
            count=16,
            phase_deg=11.25,
        )

    # 3. 8 streamlined radial bypass structural struts bridging turbine case to aft exoskeleton bulkhead (r_out=0.309 -> 0.002 m mate!)
    kit.add_twisted_airfoil_blades_x(
        bm,
        x_center=0.490,
        chord=0.056,
        thickness=0.016,
        r_inner=0.245,
        r_outer=0.309,
        count=8,
        pitch_root_deg=0.0,
        pitch_tip_deg=0.0,
        stations_count=3,
        phase_deg=22.5,
    )

    # 4. Aft turbine mating flange hex bolt ring (X=0.542)
    kit.add_bolt_ring_x(
        bm,
        x_pos=0.542,
        bolt_circle_r=0.266,
        bolt_r=0.0055,
        bolt_len=0.032,
        count=int(detail["bolt_count"]),
        sides=int(detail["bolt_sides"]),
    )

    return kit.finalize_part(bm, part_def=part_def, section_id="10_core", collection=collection, materials=materials, detail=detail)


def build_section(
    *,
    section: dict[str, Any],
    collection: Any,
    materials: dict[str, Any],
    interfaces: dict[str, Any],
    seed: int = 42,
    detail: dict[str, Any] | None = None,
) -> list[Any]:
    _ = (interfaces, seed)
    eff_detail = detail or kit.get_detail_profile("standard")
    builders = {
        "intake_cone": _build_intake_cone,
        "compressor_stage": _build_compressor_stage,
        "combustor_core": _build_combustor_core,
    }
    created: list[Any] = []
    for part_def in section["parts"]:
        created.append(builders[part_def["id"]](part_def, collection, materials, eff_detail))
    return created
