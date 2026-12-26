"""Section 40 Builder: Subsurface Elevator Hubs, Valley Causeways, Low-Profile Rim Crane & 49-Point Leg Beacons.

Isolated Section Builder for `40_gantry_logistics` of the Sulawesi 03 Equatorial Torque Engine.
Produces 5 closed watertight manifold Mesh Objects strictly within contract envelopes & budgets:
  1. subsurface_elevator_hubs      (7x compact dark inter-leg underground city elevator bunkers on phi_k)
  2. radial_service_gantries       (7x low-profile dark gunmetal-slate under-arch service causeways on phi_k)
  3. perimeter_crane_pedestal      (low-profile crater-rim service crane lattice pedestal on phi_0)
  4. slewing_crane_boom            (360-deg articulated slewing crane turret, jib & hoist on phi_0)
  5. fiber_beacon_lighting_array   (pure exact 49-point tri-color leg pinpoint optical beacons, 7/leg x 7)
"""

from __future__ import annotations

import math
from typing import Any

import bmesh  # type: ignore
from mathutils import Vector  # type: ignore

import kit


def _part_map(section: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {p["id"]: p for p in section.get("parts", [])}


def _crane_world(
    pivot_xy: tuple[float, float],
    angle: float,
    u: float,
    v: float,
    z: float,
) -> Vector:
    """Convert crane-local (u forward, v left, z world) to world Vector."""
    ca, sa = math.cos(angle), math.sin(angle)
    px, py = pivot_xy
    return Vector((px + u * ca - v * sa, py + u * sa + v * ca, z))


def _add_crane_box(
    bm: Any,
    pivot_xy: tuple[float, float],
    angle: float,
    *,
    u: float,
    v: float,
    z: float,
    du: float,
    dv: float,
    dz: float,
    pitch: float = 0.0,
    mat_idx: int = 0,
) -> None:
    c = _crane_world(pivot_xy, angle, u, v, z)
    kit.add_box(bm, (c.x, c.y, c.z), (du, dv, dz), rot_z=angle, pitch_y=pitch, mat_idx=mat_idx)


def _add_saddle_beacon_pod(
    bm: Any,
    *,
    r_st: float,
    lat_st: float,
    angle: float,
    r_housing: float,
    r_lens: float,
    collar_h: float,
    dome_h: float,
    lens_mat: int,
    housing_mat: int = 3,
    segments: int = 8,
    is_hero: bool = False,
) -> None:
    """Closed watertight recessed pinpoint optical fiber port with spine-contoured dark-steel housing.

    Bottom vertices follow z_bot(r) = max(spine_z(r_st), spine_z(r)) + kit.GAP so the downhill
    half sits horizontally at exact +0.008 m above Builder 10's flat mounting pad while the
    uphill half cleanly clears the 20/31-deg sloped conveyor spine with zero penetration.
    A beveled dark-steel housing socket frames the recessed pinpoint emissive lens (`r_lens`).
    """
    z_base = kit.spine_z(r_st) + kit.GAP
    z_rim_top = z_base + collar_h
    r_rim_out = max(r_lens + 0.014, r_housing - 0.011)
    z_recess = z_rim_top - (0.012 if is_hero else 0.008)
    center_w = kit.local_to_world(r_st, lat_st, z_base, angle)
    cx, cy = center_w.x, center_w.y

    if is_hero:
        # Crisp multi-step housing: vertical wall -> beveled crown -> recessed socket well
        housing_tiers = [
            (z_rim_top - 0.016, r_housing),
            (z_rim_top, r_rim_out),
            (z_recess, r_lens),
        ]
        dome_tiers = [
            (z_rim_top + dome_h * 0.25, r_lens * 0.92),
            (z_rim_top + dome_h * 0.68, r_lens * 0.68),
            (z_rim_top + dome_h, r_lens * 0.30),
        ]
    else:
        # Compact beveled housing -> recessed socket well (stays well under standard tri budget)
        housing_tiers = [
            (z_rim_top, r_rim_out),
            (z_recess, r_lens),
        ]
        dome_tiers = [
            (z_rim_top + dome_h, r_lens * 0.42),
        ]

    # Build vertex rings in local (r, lat) around (r_st, lat_st)
    v_center_bot = bm.verts.new((cx, cy, z_base))
    ring_bot: list[Any] = []
    h_rings: list[list[Any]] = [[] for _ in housing_tiers]
    dome_rings: list[list[Any]] = [[] for _ in dome_tiers]

    for i in range(segments):
        a_loc = 2.0 * math.pi * i / segments
        ca, sa = math.cos(a_loc), math.sin(a_loc)
        r_v = r_st + r_housing * ca
        lat_v = lat_st + r_housing * sa
        z_v = max(z_base, kit.spine_z(r_v) + kit.GAP)
        p_bot = kit.local_to_world(r_v, lat_v, z_v, angle)
        ring_bot.append(bm.verts.new(p_bot))

        for t_idx, (zt, rt) in enumerate(housing_tiers):
            p_h = kit.local_to_world(r_st + rt * ca, lat_st + rt * sa, zt, angle)
            h_rings[t_idx].append(bm.verts.new(p_h))

        for t_idx, (zt, rt) in enumerate(dome_tiers):
            p_d = kit.local_to_world(r_st + rt * ca, lat_st + rt * sa, zt, angle)
            dome_rings[t_idx].append(bm.verts.new(p_d))

    # Bottom planar fan (outward normal -Z) + dark-steel housing & recessed socket bevels
    for i in range(segments):
        j = (i + 1) % segments
        kit._new_face(bm, (v_center_bot, ring_bot[j], ring_bot[i]), housing_mat)

    prev_ring = ring_bot
    for hr in h_rings:
        for i in range(segments):
            j = (i + 1) % segments
            kit._new_face(bm, (prev_ring[i], prev_ring[j], hr[j], hr[i]), housing_mat)
        prev_ring = hr

    # Pinpoint emissive optical lens rising cleanly out of recessed socket seat
    for dr in dome_rings:
        for i in range(segments):
            j = (i + 1) % segments
            kit._new_face(bm, (prev_ring[i], prev_ring[j], dr[j], dr[i]), lens_mat)
        prev_ring = dr
    kit._new_face(bm, list(prev_ring), lens_mat)


# ---------------------------------------------------------------------------
# 1. subsurface_elevator_hubs
# ---------------------------------------------------------------------------


def _build_subsurface_elevator_hubs(
    part_spec: dict[str, Any],
    section_id: str,
    collection: Any,
    materials: dict[str, Any],
    detail: dict[str, Any],
) -> Any:
    """7 compact dark inter-leg underground-city elevator shaft bunkers on phi_k.

    Material slots: 0=permafrost_concrete, 1=armor_gunmetal (slot 2 ochre intentionally unused).
    Compact footprint: R = 8.62..11.20 (+ front dock lip at R = 8.602), |lat| <= 0.88, Z = 0.148..1.02.
    Rests at exact Z = 0.148 (+0.008 m above crater pit slab Z = 0.140).
    """
    bm = bmesh.new()
    is_hero = bool(detail.get("is_hero", False))

    z_base = 0.148
    z_plinth_top = 0.228
    z_roof = 0.910

    for k in range(kit.N_LEGS):
        ang = kit.phi_k(k)

        # 1. Compact permafrost-concrete foundation pad (R = 8.620..11.200, |lat| <= 0.86)
        kit.add_local_box(
            bm,
            r=0.5 * (8.620 + 11.200),
            lat=0.0,
            z=0.5 * (z_base + z_plinth_top),
            dr=11.200 - 8.620,
            dlat=1.72,
            dz=z_plinth_top - z_base,
            angle=ang,
            mat_idx=0,
        )

        # 2. Sloped low-profile brutalist concrete bunker hull (trapezoidal lofted vault)
        r_bot = [
            kit.local_to_world(8.660, -0.80, z_plinth_top, ang),
            kit.local_to_world(11.160, -0.80, z_plinth_top, ang),
            kit.local_to_world(11.160, 0.80, z_plinth_top, ang),
            kit.local_to_world(8.660, 0.80, z_plinth_top, ang),
        ]
        r_mid = [
            kit.local_to_world(8.740, -0.74, 0.600, ang),
            kit.local_to_world(11.080, -0.74, 0.600, ang),
            kit.local_to_world(11.080, 0.74, 0.600, ang),
            kit.local_to_world(8.740, 0.74, 0.600, ang),
        ]
        r_top = [
            kit.local_to_world(8.880, -0.64, z_roof, ang),
            kit.local_to_world(10.940, -0.64, z_roof, ang),
            kit.local_to_world(10.940, 0.64, z_roof, ang),
            kit.local_to_world(8.880, 0.64, z_roof, ang),
        ]
        rings_hull = [r_bot, r_mid, r_top] if is_hero else [r_bot, r_top]
        kit.add_loft_quad_strip(bm, rings_hull, mat_idx=0, cap_start=True, cap_end=True)

        # 3. Radial side concrete buttresses along +/-lat flanks (strictly |lat| <= 0.88)
        buttress_rs = [9.05, 9.65, 10.25, 10.80] if is_hero else [9.15, 9.95, 10.75]
        for rb in buttress_rs:
            for side in (-1.0, 1.0):
                b0 = [
                    kit.local_to_world(rb - 0.12, side * 0.70, z_plinth_top, ang),
                    kit.local_to_world(rb + 0.12, side * 0.70, z_plinth_top, ang),
                    kit.local_to_world(rb + 0.12, side * 0.88, z_plinth_top, ang),
                    kit.local_to_world(rb - 0.12, side * 0.88, z_plinth_top, ang),
                ]
                b1 = [
                    kit.local_to_world(rb - 0.09, side * 0.60, 0.800, ang),
                    kit.local_to_world(rb + 0.09, side * 0.60, 0.800, ang),
                    kit.local_to_world(rb + 0.09, side * 0.72, 0.800, ang),
                    kit.local_to_world(rb - 0.09, side * 0.72, 0.800, ang),
                ]
                if side < 0.0:
                    b0 = [b0[0], b0[3], b0[2], b0[1]]
                    b1 = [b1[0], b1[3], b1[2], b1[1]]
                kit.add_loft_quad_strip(bm, [b0, b1], mat_idx=0, cap_start=True, cap_end=True)

        # 4. Front subsurface blast-door portal surround, recessed armored leaves & causeway dock lip (mat_idx=1)
        for side in (-1.0, 1.0):
            kit.add_local_box(
                bm,
                r=8.710,
                lat=side * 0.42,
                z=0.540,
                dr=0.18,
                dlat=0.11,
                dz=0.62,
                angle=ang,
                mat_idx=1,
            )
        # Heavy gunmetal portal header lintel
        kit.add_local_box(
            bm,
            r=8.715,
            lat=0.0,
            z=0.835,
            dr=0.20,
            dlat=0.96,
            dz=0.10,
            angle=ang,
            mat_idx=1,
        )
        # Compact front causeway dock receiver plate (R = 8.602..8.680, exact +0.008 m clear of gantry R = 8.594)
        kit.add_local_box(
            bm,
            r=0.5 * (8.602 + 8.680),
            lat=0.0,
            z=0.572,
            dr=8.680 - 8.602,
            dlat=0.56,
            dz=0.104,
            angle=ang,
            mat_idx=1,
        )
        # Twin recessed armored blast door leaves
        for side in (-1.0, 1.0):
            kit.add_local_box(
                bm,
                r=8.740,
                lat=side * 0.18,
                z=0.515,
                dr=0.09,
                dlat=0.34,
                dz=0.56,
                angle=ang,
                mat_idx=1,
            )

        # 5. Low-profile gunmetal roof elevator shaft hatch & rear ventilation hood (Z <= 1.018 < 1.02)
        kit.add_local_box(
            bm,
            r=9.88,
            lat=0.0,
            z=0.940,
            dr=1.44,
            dlat=0.96,
            dz=0.068,
            angle=ang,
            mat_idx=1,
        )
        for side in (-1.0, 1.0):
            kit.add_local_box(
                bm,
                r=9.88,
                lat=side * 0.23,
                z=0.992,
                dr=1.32,
                dlat=0.42,
                dz=0.044,
                angle=ang,
                mat_idx=1,
            )
        kit.add_local_box(
            bm,
            r=10.76,
            lat=0.0,
            z=0.955,
            dr=0.28,
            dlat=0.68,
            dz=0.100,
            angle=ang,
            mat_idx=1,
        )

        # 6. Hero-tier dark-industrial engineering refinements (mat_idx=0/1 only, zero ochre)
        if is_hero:
            # Transverse locking ribs across twin roof hatch covers (top at Z = 1.018 <= 1.02)
            for r_rib in (9.35, 9.70, 10.06, 10.42):
                kit.add_local_box(
                    bm,
                    r=r_rib,
                    lat=0.0,
                    z=1.006,
                    dr=0.06,
                    dlat=0.90,
                    dz=0.024,
                    angle=ang,
                    mat_idx=1,
                )
            # Dark gunmetal hatch perimeter guard curbs
            for side in (-1.0, 1.0):
                kit.add_local_box(
                    bm,
                    r=9.88,
                    lat=side * 0.54,
                    z=0.932,
                    dr=1.54,
                    dlat=0.05,
                    dz=0.044,
                    angle=ang,
                    mat_idx=1,
                )
            # Horizontal reinforcement bars on recessed blast door
            for z_bar in (0.36, 0.52, 0.68):
                kit.add_local_box(
                    bm,
                    r=8.685,
                    lat=0.0,
                    z=z_bar,
                    dr=0.045,
                    dlat=0.72,
                    dz=0.045,
                    angle=ang,
                    mat_idx=1,
                )
            # Side exhaust louver housings on rear ventilation cowl
            for side in (-1.0, 1.0):
                kit.add_local_box(
                    bm,
                    r=10.76,
                    lat=side * 0.38,
                    z=0.950,
                    dr=0.22,
                    dlat=0.08,
                    dz=0.08,
                    angle=ang,
                    mat_idx=0,
                )
            # Rear armored bumper curb & front threshold bollards (gunmetal steel)
            kit.add_local_box(
                bm,
                r=11.155,
                lat=0.0,
                z=0.275,
                dr=0.08,
                dlat=1.24,
                dz=0.09,
                angle=ang,
                mat_idx=1,
            )
            for side in (-1.0, 1.0):
                kit.add_local_box(
                    bm,
                    r=8.645,
                    lat=side * 0.66,
                    z=0.310,
                    dr=0.06,
                    dlat=0.06,
                    dz=0.16,
                    angle=ang,
                    mat_idx=1,
                )

    return kit.finalize_part(
        bm,
        part_spec=part_spec,
        section_id=section_id,
        collection=collection,
        materials=materials,
    )


# ---------------------------------------------------------------------------
# 2. radial_service_gantries
# ---------------------------------------------------------------------------


def _build_radial_service_gantries(
    part_spec: dict[str, Any],
    section_id: str,
    collection: Any,
    materials: dict[str, Any],
    detail: dict[str, Any],
) -> Any:
    """7 low-profile dark gunmetal-slate under-arch service causeway decks on phi_k.

    Material slots: 0=dark_chassis_steel, 1=armor_gunmetal (slot 2 ochre intentionally unused).
    Low, slim profile: R = 3.57..8.594, |lat| <= 0.54 (< 0.65), Z = 0.148..0.680.
    Leaves the sweeping parabolic under-arch vaults completely open and unobstructed.
    """
    bm = bmesh.new()
    is_hero = bool(detail.get("is_hero", False))

    z_base = 0.148
    z_foot_top = 0.215
    z_girder_bot = 0.440
    z_deck_bot = 0.520
    z_deck_top = 0.640
    z_curb_top = 0.680

    pier_rs = (3.85, 5.40, 6.95, 8.32) if is_hero else (3.85, 6.08, 8.32)

    for k in range(kit.N_LEGS):
        ang = kit.phi_k(k)

        # 1. Low sturdy concrete-steel pier bents standing at exact Z = 0.148 on crater pit slab
        for rp in pier_rs:
            # Base footing pad seated at exact Z = 0.148
            kit.add_local_box(
                bm,
                r=rp,
                lat=0.0,
                z=0.5 * (z_base + z_foot_top),
                dr=0.34,
                dlat=1.02,
                dz=z_foot_top - z_base,
                angle=ang,
                mat_idx=0,
            )
            # Twin stout low stub columns
            for side in (-1.0, 1.0):
                kit.add_local_box(
                    bm,
                    r=rp,
                    lat=side * 0.36,
                    z=0.5 * (z_foot_top + z_girder_bot + 0.01),
                    dr=0.22,
                    dlat=0.18,
                    dz=(z_girder_bot + 0.01) - z_foot_top,
                    angle=ang,
                    mat_idx=0,
                )
            # Pier cap crossbeam supporting deck girders
            kit.add_local_box(
                bm,
                r=rp,
                lat=0.0,
                z=0.5 * (0.415 + z_deck_bot + 0.005),
                dr=0.26,
                dlat=0.96,
                dz=(z_deck_bot + 0.005) - 0.415,
                angle=ang,
                mat_idx=1,
            )
            if is_hero:
                # Recessed central shear web between stub columns
                kit.add_local_box(
                    bm,
                    r=rp,
                    lat=0.0,
                    z=0.5 * (z_foot_top + 0.420),
                    dr=0.10,
                    dlat=0.56,
                    dz=0.420 - z_foot_top,
                    angle=ang,
                    mat_idx=0,
                )

        # 2. Dark armored roadway causeway deck (split in 2 bays for crisp aspect ratio & zero slivers)
        # R = 3.570..8.575, |lat| <= 0.40, Z = 0.520..0.640; outer corner sqrt(8.575^2 + 0.40^2) = 8.5843 < 8.600
        for r_d0, r_d1 in ((3.570, 6.070), (6.074, 8.575)):
            kit.add_local_box(
                bm,
                r=0.5 * (r_d0 + r_d1),
                lat=0.0,
                z=0.5 * (z_deck_bot + z_deck_top),
                dr=r_d1 - r_d0,
                dlat=0.80,
                dz=z_deck_top - z_deck_bot,
                angle=ang,
                mat_idx=1,
            )
        # Outer approach dock apron tongue (R = 8.570..8.594, |lat| <= 0.24 -> max R = 8.5974 < 8.600)
        # Mates cleanly at exact 0.008 m gap against subsurface_elevator_hubs dock lip (R = 8.602)
        kit.add_local_box(
            bm,
            r=0.5 * (8.570 + 8.594),
            lat=0.0,
            z=0.5 * (z_deck_bot + 0.625),
            dr=8.594 - 8.570,
            dlat=0.48,
            dz=0.625 - z_deck_bot,
            angle=ang,
            mat_idx=1,
        )
        # Twin longitudinal under-deck structural box girders (2 bays: R = 3.580..8.565, zero slivers)
        for r_g0, r_g1 in ((3.580, 6.065), (6.095, 8.565)):
            for side in (-1.0, 1.0):
                kit.add_local_box(
                    bm,
                    r=0.5 * (r_g0 + r_g1),
                    lat=side * 0.34,
                    z=0.5 * (z_girder_bot + z_deck_bot + 0.006),
                    dr=r_g1 - r_g0,
                    dlat=0.12,
                    dz=(z_deck_bot + 0.006) - z_girder_bot,
                    angle=ang,
                    mat_idx=0,
                )

        # 3. Subtle low dark-steel side curbs (4 expansion bays, Z = 0.640..0.680, |lat| <= 0.46, zero ochre!)
        for r_c0, r_c1 in ((3.585, 4.815), (4.835, 6.065), (6.095, 7.320), (7.340, 8.560)):
            for side in (-1.0, 1.0):
                kit.add_local_box(
                    bm,
                    r=0.5 * (r_c0 + r_c1),
                    lat=side * 0.425,
                    z=0.5 * (z_deck_top + z_curb_top),
                    dr=r_c1 - r_c0,
                    dlat=0.070,
                    dz=z_curb_top - z_deck_top,
                    angle=ang,
                    mat_idx=0,
                )

        # Subtle low dark centerline guide strips (dashed median blocks, Z = 0.636..0.662, zero slivers)
        for r_m0, r_m1 in ((3.75, 4.65), (5.00, 5.90), (6.25, 7.15), (7.50, 8.40)):
            kit.add_local_box(
                bm,
                r=0.5 * (r_m0 + r_m1),
                lat=0.0,
                z=0.649,
                dr=r_m1 - r_m0,
                dlat=0.08,
                dz=0.026,
                angle=ang,
                mat_idx=0,
            )

        # 4. Hero-tier low-profile structural detailing (strictly Z <= 0.680, |lat| <= 0.54, mat_idx=0/1 only)
        if is_hero:
            # Under-deck transverse floor beams
            for idx_fb in range(7):
                r_fb = 4.15 + idx_fb * 0.68
                kit.add_local_box(
                    bm,
                    r=r_fb,
                    lat=0.0,
                    z=0.490,
                    dr=0.08,
                    dlat=0.62,
                    dz=0.062,
                    angle=ang,
                    mat_idx=0,
                )
            # Low side curb bumper cleats / tie-down blocks
            for idx_cb in range(6):
                r_cb = 3.95 + idx_cb * 0.85
                for side in (-1.0, 1.0):
                    kit.add_local_box(
                        bm,
                        r=r_cb,
                        lat=side * 0.485,
                        z=0.656,
                        dr=0.085,
                        dlat=0.055,
                        dz=0.044,
                        angle=ang,
                        mat_idx=1,
                    )
            # Deck expansion joint steel threshold plates (aspect ratio < 35 -> zero slivers)
            for r_ej in (3.61, 6.072, 8.54):
                kit.add_local_box(
                    bm,
                    r=r_ej,
                    lat=0.0,
                    z=0.643,
                    dr=0.075,
                    dlat=0.76,
                    dz=0.022,
                    angle=ang,
                    mat_idx=0,
                )

    return kit.finalize_part(
        bm,
        part_spec=part_spec,
        section_id=section_id,
        collection=collection,
        materials=materials,
    )


# ---------------------------------------------------------------------------
# 3. perimeter_crane_pedestal
# ---------------------------------------------------------------------------


def _build_perimeter_crane_pedestal(
    part_spec: dict[str, Any],
    section_id: str,
    collection: Any,
    materials: dict[str, Any],
    detail: dict[str, Any],
) -> Any:
    """Heavy low-profile crater-rim service crane lattice pedestal on phi_0.

    Material slots: 0=dark_chassis_steel, 1=safety_ochre_yellow.
    Bounds: AABB [12.053..12.813] x [5.608..6.368] x [0.930..1.650].
    Base at exact Z = 0.930 (+0.008 m above bastion Z = 0.922);
    slew-ring mounting flange top at exact Z = 1.650 (iface_crane_slew).
    """
    bm = bmesh.new()
    is_hero = bool(detail.get("is_hero", False))

    cx, cy = 12.433, 5.988
    ang = kit.phi_k(0)
    seg_cyl = 20 if is_hero else 12

    # 1. Heavy bolted steel octagonal/cylindrical baseplate (Z = 0.930..0.985, R = 0.372 <= 0.380)
    kit.add_cylinder_pts(
        bm,
        (cx, cy, 0.930),
        (cx, cy, 0.985),
        0.372,
        0.368,
        segments=seg_cyl,
        mat_idx=0,
    )

    # 2. Ochre-yellow armored lower hazard bumper collar (Z = 0.985..1.058, R = 0.362)
    kit.add_cylinder_pts(
        bm,
        (cx, cy, 0.985),
        (cx, cy, 1.058),
        0.362,
        0.348,
        segments=seg_cyl,
        mat_idx=1,
    )

    # 3. Central armored torque & hydraulic umbilical core column
    kit.add_cylinder_pts(
        bm,
        (cx, cy, 1.058),
        (cx, cy, 1.565),
        0.115,
        0.105,
        segments=seg_cyl,
        mat_idx=0,
    )

    # 4. Four angled corner lattice legs + X-bracing struts (rotated along phi_0, strictly inside +/-0.380 AABB)
    # cos(phi_0)+sin(phi_0) = 1.33485 -> s_bot = 0.230 + half_w 0.032 => 0.350 <= 0.380!
    s_bot = 0.228
    s_top = 0.168
    z_leg0 = 1.055
    z_leg1 = 1.568
    z_mid = 0.5 * (z_leg0 + z_leg1)
    s_mid = 0.5 * (s_bot + s_top)

    corners_uv = [(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)]
    p_bot = [_crane_world((cx, cy), ang, sx * s_bot, sy * s_bot, z_leg0) for sx, sy in corners_uv]
    p_mid = [_crane_world((cx, cy), ang, sx * s_mid, sy * s_mid, z_mid) for sx, sy in corners_uv]
    p_top = [_crane_world((cx, cy), ang, sx * s_top, sy * s_top, z_leg1) for sx, sy in corners_uv]

    for i in range(4):
        j = (i + 1) % 4
        # Corner angled leg
        kit.add_strut_beam(bm, p_bot[i], p_top[i], 0.062, 0.062, mat_idx=0)
        # Mid horizontal collar tie
        kit.add_strut_beam(bm, p_mid[i], p_mid[j], 0.042, 0.042, mat_idx=0)
        if is_hero:
            # Two-tier X-bracing on all 4 faces
            kit.add_strut_beam(bm, p_bot[i], p_mid[j], 0.034, 0.034, mat_idx=0)
            kit.add_strut_beam(bm, p_bot[j], p_mid[i], 0.034, 0.034, mat_idx=0)
            kit.add_strut_beam(bm, p_mid[i], p_top[j], 0.034, 0.034, mat_idx=0)
            kit.add_strut_beam(bm, p_mid[j], p_top[i], 0.034, 0.034, mat_idx=0)
        else:
            # Single crisp full-height X-bracing on all 4 faces
            kit.add_strut_beam(bm, p_bot[i], p_top[j], 0.036, 0.036, mat_idx=0)
            kit.add_strut_beam(bm, p_bot[j], p_top[i], 0.036, 0.036, mat_idx=0)

    # 5. Upper ochre safety collar + slew deck plate + flat slew-ring mounting flange (exact top Z = 1.650)
    kit.add_cylinder_pts(
        bm,
        (cx, cy, 1.540),
        (cx, cy, 1.576),
        0.312,
        0.312,
        segments=seg_cyl,
        mat_idx=1,
    )
    kit.add_cylinder_pts(
        bm,
        (cx, cy, 1.576),
        (cx, cy, 1.614),
        0.295,
        0.285,
        segments=seg_cyl,
        mat_idx=0,
    )
    kit.add_cylinder_pts(
        bm,
        (cx, cy, 1.614),
        (cx, cy, 1.650),
        0.256,
        0.256,
        segments=seg_cyl,
        mat_idx=0,
    )

    # 6. Hero-tier anchor bolts & slew-ring flange bolts
    if is_hero:
        for i in range(8):
            ba = ang + 2.0 * math.pi * i / 8.0
            bx = cx + 0.335 * math.cos(ba)
            by = cy + 0.335 * math.sin(ba)
            kit.add_cylinder_pts(bm, (bx, by, 1.058), (bx, by, 1.084), 0.018, 0.018, segments=6, mat_idx=0)
        for i in range(12):
            ba = ang + 2.0 * math.pi * i / 12.0
            bx = cx + 0.270 * math.cos(ba)
            by = cy + 0.270 * math.sin(ba)
            kit.add_cylinder_pts(bm, (bx, by, 1.614), (bx, by, 1.632), 0.012, 0.012, segments=6, mat_idx=0)

    return kit.finalize_part(
        bm,
        part_spec=part_spec,
        section_id=section_id,
        collection=collection,
        materials=materials,
    )


# ---------------------------------------------------------------------------
# 4. slewing_crane_boom
# ---------------------------------------------------------------------------


def _build_slewing_crane_boom(
    part_spec: dict[str, Any],
    section_id: str,
    collection: Any,
    materials: dict[str, Any],
    detail: dict[str, Any],
) -> Any:
    """360-deg low-profile slewing maintenance crane turret, jib & hoist on phi_0.

    Material slots: 0=safety_ochre_yellow, 1=dark_chassis_steel, 2=hydraulic_titanium.
    Pivot: [12.433, 5.988, 1.658].
    Bounds: Z-cylinder center=[12.433, 5.988, 1.904], R <= 1.145, Z in [1.658, 2.148].
    Articulation #2 (perimeter_crane_slewing): rotates cleanly across [-120, 0, +120] deg.
    """
    bm = bmesh.new()
    is_hero = bool(detail.get("is_hero", False))

    px, py, pz = 12.433, 5.988, 1.658
    pivot_xy = (px, py)
    # Rest pose points inward along -phi_0 toward the engine crater valley
    ang = kit.phi_k(0) + math.pi
    seg_cyl = 20 if is_hero else 12
    seg_rod = 12 if is_hero else 8

    # 1. Rotary dark-steel slew bearing base ring (exact bottom Z = 1.658) & turntable deck
    kit.add_cylinder_pts(
        bm,
        (px, py, pz),
        (px, py, 1.712),
        0.256,
        0.256,
        segments=seg_cyl,
        mat_idx=1,
    )
    _add_crane_box(
        bm, pivot_xy, ang,
        u=-0.04, v=0.0, z=1.748,
        du=0.58, dv=0.46, dz=0.072,
        mat_idx=1,
    )

    # 2. Rotary slewing turret machinery house (ochre + dark steel roof vent)
    _add_crane_box(
        bm, pivot_xy, ang,
        u=-0.07, v=-0.03, z=1.882,
        du=0.46, dv=0.34, dz=0.196,
        mat_idx=0,
    )
    _add_crane_box(
        bm, pivot_xy, ang,
        u=-0.08, v=-0.03, z=1.998,
        du=0.38, dv=0.26, dz=0.036,
        mat_idx=1,
    )

    # 3. Side operator cab (offset to +v side) with dark-steel armored visor glazing
    _add_crane_box(
        bm, pivot_xy, ang,
        u=0.14, v=0.22, z=1.875,
        du=0.28, dv=0.18, dz=0.210,
        mat_idx=0,
    )
    _add_crane_box(
        bm, pivot_xy, ang,
        u=0.275, v=0.22, z=1.895,
        du=0.035, dv=0.14, dz=0.115,
        mat_idx=1,
    )
    # Cab roof visor cap
    _add_crane_box(
        bm, pivot_xy, ang,
        u=0.15, v=0.22, z=1.992,
        du=0.30, dv=0.19, dz=0.024,
        mat_idx=1,
    )

    # 4. Rear dark-steel counterweight block (extending back to u = -0.48 m)
    _add_crane_box(
        bm, pivot_xy, ang,
        u=-0.385, v=0.0, z=1.842,
        du=0.190, dv=0.44, dz=0.244,
        mat_idx=1,
    )
    # Rear ochre hazard stripe
    _add_crane_box(
        bm, pivot_xy, ang,
        u=-0.482, v=0.0, z=1.842,
        du=0.018, dv=0.40, dz=0.072,
        mat_idx=0,
    )

    # 5. Cantilevered ochre-yellow 3D lattice crane jib (extends forward to u = +1.10 m, R <= 1.115 < 1.145)
    u0, u1 = 0.12, 1.08
    v_bot0, v_bot1 = 0.110, 0.062
    v_top0, v_top1 = 0.082, 0.052
    z_bot0, z_bot1 = 1.875, 2.025
    z_top0, z_top1 = 2.015, 2.132

    # Twin lower chords & twin upper chords
    for side in (-1.0, 1.0):
        lb0 = _crane_world(pivot_xy, ang, u0, side * v_bot0, z_bot0)
        lb1 = _crane_world(pivot_xy, ang, u1, side * v_bot1, z_bot1)
        lt0 = _crane_world(pivot_xy, ang, u0, side * v_top0, z_top0)
        lt1 = _crane_world(pivot_xy, ang, u1, side * v_top1, z_top1)
        kit.add_strut_beam(bm, lb0, lb1, 0.032, 0.032, mat_idx=0)
        kit.add_strut_beam(bm, lt0, lt1, 0.028, 0.028, mat_idx=0)

    # Lattice bays along jib
    n_bays = 7 if is_hero else 4
    def _jib_pt(t: float, side: float, is_top: bool) -> Vector:
        u_t = u0 + (u1 - u0) * t
        v_t = side * ((v_top0 + (v_top1 - v_top0) * t) if is_top else (v_bot0 + (v_bot1 - v_bot0) * t))
        z_t = (z_top0 + (z_top1 - z_top0) * t) if is_top else (z_bot0 + (z_bot1 - z_bot0) * t)
        return _crane_world(pivot_xy, ang, u_t, v_t, z_t)

    for b in range(n_bays):
        t0 = b / n_bays
        t1 = (b + 1) / n_bays
        for side in (-1.0, 1.0):
            # Vertical post at bay start
            kit.add_strut_beam(bm, _jib_pt(t0, side, False), _jib_pt(t0, side, True), 0.020, 0.020, mat_idx=0)
            # Side diagonal Warren web
            p_a = _jib_pt(t0, side, b % 2 == 0)
            p_b = _jib_pt(t1, side, b % 2 != 0)
            kit.add_strut_beam(bm, p_a, p_b, 0.018, 0.018, mat_idx=0)
        # Transverse top & bottom cross-battens
        kit.add_strut_beam(bm, _jib_pt(t1, -1.0, True), _jib_pt(t1, 1.0, True), 0.020, 0.020, mat_idx=0)
        kit.add_strut_beam(bm, _jib_pt(t1, -1.0, False), _jib_pt(t1, 1.0, False), 0.020, 0.020, mat_idx=0)
        if is_hero:
            # Upper horizontal wind lacing diagonal
            kit.add_strut_beam(
                bm,
                _jib_pt(t0, -1.0 if b % 2 == 0 else 1.0, True),
                _jib_pt(t1, 1.0 if b % 2 == 0 else -1.0, True),
                0.015,
                0.015,
                mat_idx=0,
            )

    # Boom root hinge trunnion & boom head sheave housing (mat_idx=1)
    _add_crane_box(
        bm, pivot_xy, ang,
        u=0.12, v=0.0, z=1.945,
        du=0.08, dv=0.24, dz=0.16,
        mat_idx=1,
    )
    _add_crane_box(
        bm, pivot_xy, ang,
        u=1.075, v=0.0, z=2.078,
        du=0.070, dv=0.145, dz=0.125,
        mat_idx=1,
    )

    # 6. Brushed-silver hydraulic luffing actuator piston (mat_idx=2 hydraulic_titanium)
    luff_vs = (-0.062, 0.062) if is_hero else (0.0,)
    for lv in luff_vs:
        p_cyl0 = _crane_world(pivot_xy, ang, 0.21, lv, 1.760)
        p_cyl1 = _crane_world(pivot_xy, ang, 0.49, lv, 1.885)
        p_rod1 = _crane_world(pivot_xy, ang, 0.67, lv, 1.965)
        # Outer actuator barrel (dark steel)
        kit.add_cylinder_pts(bm, p_cyl0, p_cyl1, 0.030, 0.030, segments=seg_rod, mat_idx=1)
        # Gleaming hydraulic titanium piston rod
        kit.add_cylinder_pts(bm, p_cyl1, p_rod1, 0.019, 0.019, segments=seg_rod, mat_idx=2)

    # 7. Hoist trolley carriage, twin cables & hook block (strictly Z >= 1.668 > 1.658)
    u_hoist = 0.86
    _add_crane_box(
        bm, pivot_xy, ang,
        u=u_hoist, v=0.0, z=1.962,
        du=0.11, dv=0.15, dz=0.062,
        mat_idx=1,
    )
    # Twin vertical steel hoist cables (mat_idx=2)
    for side in (-1.0, 1.0):
        c_top = _crane_world(pivot_xy, ang, u_hoist, side * 0.032, 1.934)
        c_bot = _crane_world(pivot_xy, ang, u_hoist, side * 0.032, 1.772)
        kit.add_cylinder_pts(bm, c_top, c_bot, 0.008, 0.008, segments=6, mat_idx=2)
    # Armored ochre hoist pulley block
    _add_crane_box(
        bm, pivot_xy, ang,
        u=u_hoist, v=0.0, z=1.745,
        du=0.075, dv=0.095, dz=0.064,
        mat_idx=0,
    )
    # Titanium hoist hook shank & curved catch (bottom strictly at Z = 1.668)
    _add_crane_box(
        bm, pivot_xy, ang,
        u=u_hoist, v=0.0, z=1.694,
        du=0.024, dv=0.024, dz=0.044,
        mat_idx=2,
    )
    _add_crane_box(
        bm, pivot_xy, ang,
        u=u_hoist + 0.024, v=0.0, z=1.678,
        du=0.052, dv=0.022, dz=0.020,
        mat_idx=2,
    )

    # Hero-tier extra details: rear winch drum & exhaust stack
    if is_hero:
        w0 = _crane_world(pivot_xy, ang, -0.22, -0.14, 1.975)
        w1 = _crane_world(pivot_xy, ang, -0.22, 0.10, 1.975)
        kit.add_cylinder_pts(bm, w0, w1, 0.055, 0.055, segments=12, mat_idx=1)
        # Counterweight lifting lugs
        for side in (-1.0, 1.0):
            _add_crane_box(
                bm, pivot_xy, ang,
                u=-0.385, v=side * 0.16, z=1.982,
                du=0.05, dv=0.024, dz=0.042,
                mat_idx=0,
            )

    obj = kit.finalize_part(
        bm,
        part_spec=part_spec,
        section_id=section_id,
        collection=collection,
        materials=materials,
    )
    # Apply shot-mode crane slew articulation around Z when shot_mode=True
    if detail.get("shot_mode"):
        slew_deg = float(detail.get("crane_slew_deg", 0.0))
        if abs(slew_deg) > 1e-6:
            obj.rotation_euler = (0.0, 0.0, math.radians(slew_deg))
    return obj


# ---------------------------------------------------------------------------
# 5. fiber_beacon_lighting_array
# ---------------------------------------------------------------------------


def _build_fiber_beacon_lighting_array(
    part_spec: dict[str, Any],
    section_id: str,
    collection: Any,
    materials: dict[str, Any],
    detail: dict[str, Any],
) -> Any:
    """Pure exact 49-point tri-color leg pinpoint optical beacons (7/leg x 7 legs = 49).

    Material slots:
      0 = floodlight_cold_white
      1 = warm_amber_beacon
      2 = aviation_beacon_red
      3 = dark_chassis_steel

    Exact 7 stations per leg k (angle = kit.theta_k(k)), base at Z_base = kit.spine_z(R) + 0.008 m:
      - 2x warm_amber_beacon (mat_idx=1):     R = 7.35,  lat = +/-0.55
      - 2x floodlight_cold_white (mat_idx=0): R = 9.40,  lat = +/-0.52
      - 1x aviation_beacon_red (mat_idx=2):   R = 10.60, lat = 0.00
      - 2x floodlight_cold_white (mat_idx=0): R = 11.85, lat = +/-0.58
    """
    bm = bmesh.new()
    is_hero = bool(detail.get("is_hero", False))

    seg_pod = 10 if is_hero else 6

    # (R, lat, lens_mat_idx, r_housing, r_lens, collar_h, dome_h)
    leg_stations: list[tuple[float, float, int, float, float, float, float]] = [
        (7.35, -0.55, 1, 0.095, 0.060, 0.084, 0.034),   # warm_amber_beacon
        (7.35, 0.55, 1, 0.095, 0.060, 0.084, 0.034),    # warm_amber_beacon
        (9.40, -0.52, 0, 0.095, 0.056, 0.084, 0.030),   # floodlight_cold_white
        (9.40, 0.52, 0, 0.095, 0.056, 0.084, 0.030),    # floodlight_cold_white
        (10.60, 0.00, 2, 0.098, 0.066, 0.092, 0.042),   # aviation_beacon_red (centerline strobe)
        (11.85, -0.58, 0, 0.095, 0.056, 0.084, 0.030),  # floodlight_cold_white
        (11.85, 0.58, 0, 0.095, 0.056, 0.084, 0.030),   # floodlight_cold_white
    ]

    for k in range(kit.N_LEGS):
        ang = kit.theta_k(k)
        for r_st, lat_st, lens_mat, r_housing, r_lens, collar_h, dome_h in leg_stations:
            z_base = kit.spine_z(r_st) + kit.GAP
            pt = kit.local_to_world(r_st, lat_st, z_base, ang)
            z_rim_top = z_base + collar_h

            # Continuous watertight beveled dark-steel housing socket + recessed pinpoint optical lens
            _add_saddle_beacon_pod(
                bm,
                r_st=r_st,
                lat_st=lat_st,
                angle=ang,
                r_housing=r_housing,
                r_lens=r_lens,
                collar_h=collar_h,
                dome_h=dome_h,
                lens_mat=lens_mat,
                housing_mat=3,
                segments=seg_pod,
                is_hero=is_hero,
            )

            # Hero-tier armored optical bezel guard lugs (4 compact dark-steel lugs around rim, mat_idx=3)
            if is_hero:
                r_lug = max(r_lens + 0.015, r_housing - 0.014)
                for gi in range(4):
                    ga = ang + math.pi * 0.25 + gi * math.pi * 0.5
                    gx = pt.x + r_lug * math.cos(ga)
                    gy = pt.y + r_lug * math.sin(ga)
                    kit.add_box(
                        bm,
                        (gx, gy, z_rim_top + 0.006),
                        (0.018, 0.014, 0.024),
                        rot_z=ga,
                        mat_idx=3,
                    )

    return kit.finalize_part(
        bm,
        part_spec=part_spec,
        section_id=section_id,
        collection=collection,
        materials=materials,
    )


# ---------------------------------------------------------------------------
# 6. orbital_radar_pedestal (Asset Part 25, on phi_3 = pi -> (-13.80, 0.0))
# ---------------------------------------------------------------------------


def _build_orbital_radar_pedestal(
    part_spec: dict[str, Any],
    section_id: str,
    collection: Any,
    materials: dict[str, Any],
    detail: dict[str, Any],
) -> Any:
    """Armored UEG orbital radar bastion pedestal tower seated on phi_3 crater rim.

    Material slots: 0=armor_gunmetal, 1=dark_chassis_steel, 2=hydraulic_titanium, 3=safety_ochre_yellow.
    Bounds: AABB [-14.22, -0.42, 0.930] .. [-13.38, 0.42, 1.720].
    Exact flat bottom Z = 0.930 (+0.008 m above crater_perimeter_ring phi_3 bastion Z = 0.922);
    exact flat top azimuth bearing flange Z = 1.720 (iface_radar_azimuth).
    """
    bm = bmesh.new()
    is_hero = bool(detail.get("is_hero", False))

    cx, cy = -13.800, 0.000
    pivot_xy = (cx, cy)
    ang = kit.phi_k(3)  # math.pi (-X outward)
    seg_cyl = 20 if is_hero else 12
    seg_oct = 8

    # 1. Heavy bolted dark-steel octagonal anchor baseplate (Z = 0.930..0.992, R = 0.405 <= 0.420)
    kit.add_cylinder_pts(
        bm,
        (cx, cy, 0.930),
        (cx, cy, 0.992),
        0.405,
        0.398,
        segments=seg_cyl,
        mat_idx=1,
    )

    # 2. Ochre-yellow hazard skirt collar (Z = 0.992..1.046, R = 0.388)
    kit.add_cylinder_pts(
        bm,
        (cx, cy, 0.992),
        (cx, cy, 1.046),
        0.388,
        0.376,
        segments=seg_cyl,
        mat_idx=3,
    )

    # 3. Tapered armored gunmetal octagonal radar bastion pedestal housing (Z = 1.046..1.585)
    kit.add_cylinder_pts(
        bm,
        (cx, cy, 1.046),
        (cx, cy, 1.585),
        0.365,
        0.285,
        segments=seg_oct,
        mat_idx=0,
    )

    # 4. Four corner chamfered dark-steel structural buttress fins (strictly inside +/-0.40 AABB)
    for sx, sy in ((-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)):
        p_b = _crane_world(pivot_xy, ang, sx * 0.275, sy * 0.275, 1.042)
        p_t = _crane_world(pivot_xy, ang, sx * 0.205, sy * 0.205, 1.588)
        kit.add_strut_beam(bm, p_b, p_t, 0.072, 0.072, mat_idx=1)

    # 5. Inward-facing armored telemetry access hatch box (facing engine crater at u = -0.31 -> +X)
    _add_crane_box(
        bm,
        pivot_xy,
        ang,
        u=-0.305,
        v=0.0,
        z=1.315,
        du=0.085,
        dv=0.220,
        dz=0.340,
        mat_idx=1,
    )
    _add_crane_box(
        bm,
        pivot_xy,
        ang,
        u=-0.345,
        v=0.0,
        z=1.315,
        du=0.025,
        dv=0.160,
        dz=0.260,
        mat_idx=2,
    )

    # 6. Upper telemetry service gallery collar + dark azimuth raceway + brushed-titanium top flange (Z = 1.720)
    kit.add_cylinder_pts(
        bm,
        (cx, cy, 1.585),
        (cx, cy, 1.638),
        0.338,
        0.330,
        segments=seg_cyl,
        mat_idx=0,
    )
    kit.add_cylinder_pts(
        bm,
        (cx, cy, 1.638),
        (cx, cy, 1.688),
        0.286,
        0.276,
        segments=seg_cyl,
        mat_idx=1,
    )
    kit.add_cylinder_pts(
        bm,
        (cx, cy, 1.688),
        (cx, cy, 1.720),
        0.256,
        0.256,
        segments=seg_cyl,
        mat_idx=2,
    )

    if is_hero:
        # Hero baseplate anchor bolts & azimuth flange bolts
        for i in range(8):
            ba = 2.0 * math.pi * i / 8.0
            bx = cx + 0.365 * math.cos(ba)
            by = cy + 0.365 * math.sin(ba)
            kit.add_cylinder_pts(bm, (bx, by, 1.046), (bx, by, 1.074), 0.018, 0.018, segments=6, mat_idx=1)
        for i in range(12):
            ba = 2.0 * math.pi * i / 12.0
            bx = cx + 0.270 * math.cos(ba)
            by = cy + 0.270 * math.sin(ba)
            kit.add_cylinder_pts(bm, (bx, by, 1.688), (bx, by, 1.706), 0.012, 0.012, segments=6, mat_idx=1)
        # Twin side armored telemetry umbilical risers & cooling louver fins
        for side in (-1.0, 1.0):
            p0 = _crane_world(pivot_xy, ang, 0.0, side * 0.345, 1.048)
            p1 = _crane_world(pivot_xy, ang, 0.0, side * 0.295, 1.585)
            kit.add_cylinder_pts(bm, p0, p1, 0.024, 0.024, segments=8, mat_idx=2)
            for z_fin in (1.16, 1.26, 1.36, 1.46):
                _add_crane_box(
                    bm,
                    pivot_xy,
                    ang,
                    u=0.295,
                    v=side * 0.10,
                    z=z_fin,
                    du=0.045,
                    dv=0.12,
                    dz=0.026,
                    mat_idx=1,
                )

    return kit.finalize_part(
        bm,
        part_spec=part_spec,
        section_id=section_id,
        collection=collection,
        materials=materials,
    )


# ---------------------------------------------------------------------------
# 7. orbital_radar_dish_array (Asset Part 26, articulated azimuth -120..+120 deg)
# ---------------------------------------------------------------------------


def _add_parabolic_dish_shell(
    bm: Any,
    *,
    apex_w: Vector,
    n_dir: Vector,
    t_dir: Vector,
    s_dir: Vector,
    r_dish: float,
    depth: float,
    thick: float,
    seg_rad: int,
    seg_circ: int,
    front_mat: int = 0,
    back_mat: int = 1,
) -> None:
    """Build a closed watertight parabolic reflector dish shell with real wall thickness.

    Avoids pole degeneracy by capping the central hub at `r_min = 0.045 m`.
    """
    r_min = 0.045
    front_rings: list[list[Any]] = []
    back_rings: list[list[Any]] = []

    for ri in range(seg_rad + 1):
        frac = ri / seg_rad
        rho = r_min + (r_dish - r_min) * frac
        u_par = (rho / r_dish) ** 2
        d_front = depth * u_par
        d_back = d_front - thick
        f_ring: list[Any] = []
        b_ring: list[Any] = []
        for ci in range(seg_circ):
            phi = 2.0 * math.pi * ci / seg_circ
            rad_v = t_dir * math.sin(phi) + s_dir * math.cos(phi)
            pf = apex_w + rad_v * rho + n_dir * d_front
            pb = apex_w + rad_v * rho + n_dir * d_back
            f_ring.append(bm.verts.new(pf))
            b_ring.append(bm.verts.new(pb))
        front_rings.append(f_ring)
        back_rings.append(b_ring)

    # Front parabolic reflector surface (outward normal +n_dir)
    for ri in range(seg_rad):
        ra, rb = front_rings[ri], front_rings[ri + 1]
        for ci in range(seg_circ):
            cj = (ci + 1) % seg_circ
            kit._new_face(bm, (ra[ci], rb[ci], rb[cj], ra[cj]), front_mat)

    # Back structural backing shell (outward normal -n_dir)
    for ri in range(seg_rad):
        ra, rb = back_rings[ri], back_rings[ri + 1]
        for ci in range(seg_circ):
            cj = (ci + 1) % seg_circ
            kit._new_face(bm, (ra[ci], ra[cj], rb[cj], rb[ci]), back_mat)

    # Outer rim edge strip connecting front_rings[-1] to back_rings[-1]
    fr_out, br_out = front_rings[-1], back_rings[-1]
    for ci in range(seg_circ):
        cj = (ci + 1) % seg_circ
        kit._new_face(bm, (fr_out[ci], br_out[ci], br_out[cj], fr_out[cj]), back_mat)

    # Cap central front & back hub discs cleanly
    kit._new_face(bm, list(reversed(front_rings[0])), front_mat)
    kit._new_face(bm, list(back_rings[0]), back_mat)


def _build_orbital_radar_dish_array(
    part_spec: dict[str, Any],
    section_id: str,
    collection: Any,
    materials: dict[str, Any],
    detail: dict[str, Any],
) -> Any:
    """Articulated UEG parabolic orbital guidance radar dish, lattice ribs & dual feed horn on phi_3.

    Material slots:
      0 = hydraulic_titanium
      1 = dark_chassis_steel
      2 = armor_gunmetal
      3 = safety_ochre_yellow
      4 = aviation_beacon_red

    Pivot: [-13.800, 0.000, 1.728].
    Bounds: Z-cylinder center=[-13.800, 0.000, 2.189], R <= 0.95, Z in [1.728, 2.650].
    Articulation #4 (orbital_radar_azimuth): rotates cleanly across [-120, 0, +120] deg.
    """
    bm = bmesh.new()
    is_hero = bool(detail.get("is_hero", False))

    px, py, pz = -13.800, 0.000, 1.728
    pivot_xy = (px, py)
    # Rest pose faces outward-skyward along phi_3 (-X)
    ang = kit.phi_k(3)
    seg_cyl = 18 if is_hero else 10
    seg_rod = 10 if is_hero else 6

    # 1. Rotary dark-steel azimuth bearing ring (exact flat bottom Z = 1.728) & armored turntable deck
    kit.add_cylinder_pts(
        bm,
        (px, py, pz),
        (px, py, 1.788),
        0.256,
        0.256,
        segments=seg_cyl,
        mat_idx=1,
    )
    _add_crane_box(
        bm,
        pivot_xy,
        ang,
        u=-0.04,
        v=0.0,
        z=1.832,
        du=0.56,
        dv=0.48,
        dz=0.088,
        mat_idx=2,
    )

    # 2. Rear transceiver equipment module & counterweight block (u = -0.34..-0.10, Z = 1.84..2.06)
    _add_crane_box(
        bm,
        pivot_xy,
        ang,
        u=-0.22,
        v=0.0,
        z=1.965,
        du=0.26,
        dv=0.40,
        dz=0.185,
        mat_idx=1,
    )
    # Subtle ochre safety trim stripe on rear counterweight
    _add_crane_box(
        bm,
        pivot_xy,
        ang,
        u=-0.355,
        v=0.0,
        z=1.965,
        du=0.020,
        dv=0.36,
        dz=0.056,
        mat_idx=3,
    )

    # 3. Twin heavy elevation yoke fork arms rising to elevation trunnion axle (Z = 2.13)
    for side in (-1.0, 1.0):
        p_y0 = _crane_world(pivot_xy, ang, 0.02, side * 0.22, 1.870)
        p_y1 = _crane_world(pivot_xy, ang, 0.05, side * 0.20, 2.145)
        kit.add_strut_beam(bm, p_y0, p_y1, 0.095, 0.075, mat_idx=2)
    # Brushed-titanium elevation axle drum
    kit.add_cylinder_pts(
        bm,
        _crane_world(pivot_xy, ang, 0.05, -0.255, 2.130),
        _crane_world(pivot_xy, ang, 0.05, 0.255, 2.130),
        0.048,
        0.048,
        segments=seg_cyl,
        mat_idx=0,
    )
    # Elevation hydraulic pitch actuator (rear turntable -> dish backing cradle)
    p_el0 = _crane_world(pivot_xy, ang, -0.14, 0.0, 2.055)
    p_elm = _crane_world(pivot_xy, ang, -0.07, 0.0, 2.195)
    p_el1 = _crane_world(pivot_xy, ang, -0.01, 0.0, 2.310)
    kit.add_cylinder_pts(bm, p_el0, p_elm, 0.032, 0.030, segments=seg_rod, mat_idx=1)
    kit.add_cylinder_pts(bm, p_elm, p_el1, 0.020, 0.020, segments=seg_rod, mat_idx=0)

    # 4. Parabolic UEG orbital guidance radar dish (pitched skyward at 34 deg elevation)
    # Local orthonormal basis for the dish:
    #   n_dir = dish bore axis pointing outward (+u) & skyward (+z)
    #   s_dir = horizontal lateral (+v)
    #   t_dir = upward-backward in dish plane (n_dir x s_dir = -t_dir -> right-handed: s_dir x t_dir = n_dir!)
    elev = math.radians(34.0)
    ce, se = math.cos(elev), math.sin(elev)
    u_hat = Vector((math.cos(ang), math.sin(ang), 0.0))
    v_hat = Vector((-math.sin(ang), math.cos(ang), 0.0))
    z_hat = Vector((0.0, 0.0, 1.0))

    n_dir = (u_hat * ce + z_hat * se).normalized()
    s_dir = v_hat
    t_dir = (-u_hat * se + z_hat * ce).normalized()

    apex_w = _crane_world(pivot_xy, ang, 0.06, 0.0, 2.125)
    r_dish = 0.500
    depth = 0.130
    thick = 0.032
    seg_rad = 5 if is_hero else 3
    seg_circ = 24 if is_hero else 12

    _add_parabolic_dish_shell(
        bm,
        apex_w=apex_w,
        n_dir=n_dir,
        t_dir=t_dir,
        s_dir=s_dir,
        r_dish=r_dish,
        depth=depth,
        thick=thick,
        seg_rad=seg_rad,
        seg_circ=seg_circ,
        front_mat=0,
        back_mat=1,
    )

    # 5. Lattice reflector ribs & rear structural backing ring behind the parabolic dish
    n_ribs = 12 if is_hero else 8
    hub_back = apex_w - n_dir * (thick + 0.055)
    kit.add_cylinder_pts(bm, hub_back, apex_w - n_dir * (thick - 0.005), 0.135, 0.145, segments=seg_cyl, mat_idx=2)

    ring_back_pts: list[Vector] = []
    for ri in range(n_ribs):
        phi = 2.0 * math.pi * ri / n_ribs
        rad_v = t_dir * math.sin(phi) + s_dir * math.cos(phi)
        p_rim_back = apex_w + rad_v * (r_dish * 0.94) + n_dir * (depth * (0.94 ** 2) - thick - 0.012)
        p_mid_back = apex_w + rad_v * (r_dish * 0.58) + n_dir * (depth * (0.58 ** 2) - thick - 0.052)
        ring_back_pts.append(p_mid_back)
        # Radial lattice backing rib from central rear hub out to dish perimeter
        kit.add_strut_beam(bm, hub_back, p_mid_back, 0.024, 0.026, mat_idx=1)
        kit.add_strut_beam(bm, p_mid_back, p_rim_back, 0.020, 0.022, mat_idx=1)
        if is_hero:
            # Fine diagonal lattice rib brace from mid-node to front-back shell rim
            p_inner_rib = apex_w + rad_v * (r_dish * 0.34) + n_dir * (depth * (0.34 ** 2) - thick)
            kit.add_strut_beam(bm, p_inner_rib, p_mid_back, 0.015, 0.015, mat_idx=2)

    # Concentric structural backing truss ring linking all mid-rib nodes
    for ri in range(n_ribs):
        rj = (ri + 1) % n_ribs
        kit.add_strut_beam(bm, ring_back_pts[ri], ring_back_pts[rj], 0.020, 0.022, mat_idx=2)

    # 6. Dual Orbital Guidance Feed Horn Assembly + 4 quadrupod feed-support struts
    focus_w = apex_w + n_dir * 0.415
    # Central feed-horn junction housing
    kit.add_cylinder_pts(
        bm,
        focus_w - n_dir * 0.055,
        focus_w + n_dir * 0.045,
        0.052,
        0.046,
        segments=seg_rod,
        mat_idx=1,
    )
    # Dual coaxial brushed-titanium feed horns (offset +/- 0.048 along s_dir)
    for side in (-1.0, 1.0):
        fh_c = focus_w + s_dir * (side * 0.046)
        kit.add_cylinder_pts(
            bm,
            fh_c - n_dir * 0.068,
            fh_c + n_dir * 0.072,
            0.028,
            0.020,
            segments=seg_rod,
            mat_idx=0,
        )
        # Flared emitter horn cup facing back into parabolic reflector
        kit.add_cylinder_pts(
            bm,
            fh_c - n_dir * 0.088,
            fh_c - n_dir * 0.062,
            0.036,
            0.026,
            segments=seg_rod,
            mat_idx=0,
        )

    # 4 slender brushed-titanium quadrupod feed support struts from dish perimeter to focus pod
    for deg_q in (45.0, 135.0, 225.0, 315.0):
        phi_q = math.radians(deg_q)
        rad_q = t_dir * math.sin(phi_q) + s_dir * math.cos(phi_q)
        p_foot = apex_w + rad_q * (r_dish * 0.88) + n_dir * (depth * (0.88 ** 2) - 0.004)
        p_top = focus_w + rad_q * 0.042 - n_dir * 0.010
        kit.add_strut_beam(bm, p_foot, p_top, 0.016, 0.016, mat_idx=0)

    # Top-crest calibration fin & red aviation warning strobe tip (strictly Z <= 2.642 < 2.650!)
    p_crest = apex_w + t_dir * r_dish + n_dir * (depth - 0.012)
    kit.add_cylinder_pts(
        bm,
        p_crest - z_hat * 0.008,
        p_crest + z_hat * 0.024,
        0.022,
        0.018,
        segments=8,
        mat_idx=1,
    )
    kit.add_cylinder_pts(
        bm,
        p_crest + z_hat * 0.022,
        p_crest + z_hat * 0.042,
        0.016,
        0.010,
        segments=8,
        mat_idx=4,
    )

    obj = kit.finalize_part(
        bm,
        part_spec=part_spec,
        section_id=section_id,
        collection=collection,
        materials=materials,
    )
    if detail.get("shot_mode"):
        radar_deg = float(detail.get("radar_azimuth_deg", 0.0))
        if abs(radar_deg) > 1e-6:
            obj.rotation_euler = (0.0, 0.0, math.radians(radar_deg))
    return obj


# ---------------------------------------------------------------------------
# Public Section Entrypoint
# ---------------------------------------------------------------------------


def build_section(
    section: dict[str, Any],
    collection: Any,
    materials: dict[str, Any],
    interfaces: dict[str, Any],
    seed: int = 42,
    detail: dict[str, Any] | None = None,
) -> list[Any]:
    """Build all 7 parts of Section 40_gantry_logistics deterministically."""
    _ = (interfaces, seed)
    detail = detail or kit.get_detail_profile("standard")
    pmap = _part_map(section)
    sid = section["id"]

    objs: list[Any] = []
    if "subsurface_elevator_hubs" in pmap:
        objs.append(
            _build_subsurface_elevator_hubs(
                pmap["subsurface_elevator_hubs"], sid, collection, materials, detail
            )
        )
    if "radial_service_gantries" in pmap:
        objs.append(
            _build_radial_service_gantries(
                pmap["radial_service_gantries"], sid, collection, materials, detail
            )
        )
    if "perimeter_crane_pedestal" in pmap:
        objs.append(
            _build_perimeter_crane_pedestal(
                pmap["perimeter_crane_pedestal"], sid, collection, materials, detail
            )
        )
    if "slewing_crane_boom" in pmap:
        objs.append(
            _build_slewing_crane_boom(
                pmap["slewing_crane_boom"], sid, collection, materials, detail
            )
        )
    if "fiber_beacon_lighting_array" in pmap:
        objs.append(
            _build_fiber_beacon_lighting_array(
                pmap["fiber_beacon_lighting_array"], sid, collection, materials, detail
            )
        )
    if "orbital_radar_pedestal" in pmap:
        objs.append(
            _build_orbital_radar_pedestal(
                pmap["orbital_radar_pedestal"], sid, collection, materials, detail
            )
        )
    if "orbital_radar_dish_array" in pmap:
        objs.append(
            _build_orbital_radar_dish_array(
                pmap["orbital_radar_dish_array"], sid, collection, materials, detail
            )
        )
    return objs
