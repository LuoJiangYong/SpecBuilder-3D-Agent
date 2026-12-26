"""Section 10 — 30m Crater Plinth, Central Core Shaft & 7 Compound-Arch Buttress Legs.

Builds the 6 closed watertight manifold Mesh Objects for Sulawesi 03 Equatorial Torque Engine:
  1. crater_perimeter_ring
  2. central_core_pedestal
  3. leg_anchor_footings
  4. seven_arch_buttress_legs
  5. inter_leg_truss_webs
  6. leg_conveyor_spines
"""

from __future__ import annotations

import math
from typing import Any

import bmesh  # type: ignore
from mathutils import Vector  # type: ignore

import kit


# ---------------------------------------------------------------------------
# Local Watertight Manifold Helpers
# ---------------------------------------------------------------------------


def _new_face(bm: Any, verts: list[Any] | tuple[Any, ...], mat_idx: int) -> None:
    try:
        f = bm.faces.new(verts)
        f.material_index = mat_idx
    except ValueError:
        pass


def _add_revolved_solid_with_poles(
    bm: Any,
    profile_rz: list[tuple[float, float]],
    *,
    segments: int,
    ring_mats: list[int],
    bottom_mat: int = 0,
    top_mat: int = 0,
    angle_offset: float = 0.0,
) -> None:
    """Revolve an open outer profile (r > 0) from bottom pole to top pole as 1 watertight solid.

    `profile_rz` is ordered from bottom-inner ring to top-inner ring (all r > 0).
    Bottom cap closes from (0, 0, profile_rz[0][1]) to ring 0;
    Top cap closes from ring -1 to (0, 0, profile_rz[-1][1]).
    `ring_mats` has length len(profile_rz) - 1, giving the material_index for each strip.
    """
    n_prof = len(profile_rz)
    assert n_prof >= 2
    assert len(ring_mats) == n_prof - 1

    z_bot = profile_rz[0][1]
    z_top = profile_rz[-1][1]
    v_bot_pole = bm.verts.new((0.0, 0.0, z_bot))
    v_top_pole = bm.verts.new((0.0, 0.0, z_top))

    rings: list[list[Any]] = []
    for r_val, z_val in profile_rz:
        ring = []
        for i in range(segments):
            a = angle_offset + 2.0 * math.pi * i / segments
            ring.append(bm.verts.new((r_val * math.cos(a), r_val * math.sin(a), z_val)))
        rings.append(ring)

    # Bottom fan (outward normal = -Z -> CW when viewed from +Z)
    r0 = rings[0]
    for i in range(segments):
        j = (i + 1) % segments
        _new_face(bm, (v_bot_pole, r0[j], r0[i]), bottom_mat)

    # Side / step / terrace quad strips
    for k in range(n_prof - 1):
        ra = rings[k]
        rb = rings[k + 1]
        m_idx = ring_mats[k]
        for i in range(segments):
            j = (i + 1) % segments
            _new_face(bm, (ra[i], ra[j], rb[j], rb[i]), m_idx)

    # Top fan (outward normal = +Z -> CCW when viewed from +Z)
    rt = rings[-1]
    for i in range(segments):
        j = (i + 1) % segments
        _new_face(bm, (v_top_pole, rt[i], rt[j]), top_mat)


def _add_local_tapered_prism(
    bm: Any,
    bot_rlat: list[tuple[float, float]],
    top_rlat: list[tuple[float, float]],
    z0: float,
    z1: float,
    *,
    angle: float,
    mat_idx: int = 0,
) -> None:
    """Loft a closed watertight tapered prism between matching CCW (r, lat) loops at z0 and z1."""
    r0 = [kit.local_to_world(r, lat, z0, angle) for r, lat in bot_rlat]
    r1 = [kit.local_to_world(r, lat, z1, angle) for r, lat in top_rlat]
    kit.add_loft_quad_strip(bm, [r0, r1], mat_idx=mat_idx)


def _add_sunken_bay_tray(
    bm: Any,
    top_out_ccw: list[Vector],
    *,
    wall_drop: float,
    recess_drop: float,
    inset_frac: float = 0.16,
    mat_idx: int = 0,
) -> tuple[list[Vector], list[Vector]]:
    """Build a closed watertight 4-sided sunken bay tray (28 tris) with recessed floor & dark border walls.

    `top_out_ccw` must be 4 3D corner Vectors ordered CCW when viewed from +Z.
    Returns `(top_in_ccw, floor_in_ccw)` for seating internal lattice grate bars cleanly inside the well.
    """
    n = len(top_out_ccw)
    assert n == 4
    ctr = sum(top_out_ccw, Vector((0.0, 0.0, 0.0))) / float(n)
    bot_out_pts = [Vector((p.x, p.y, p.z - wall_drop)) for p in top_out_ccw]
    top_in_pts = [p.lerp(ctr, inset_frac) for p in top_out_ccw]
    floor_in_pts = [Vector((p.x, p.y, p.z - recess_drop)) for p in top_in_pts]

    v_bo = [bm.verts.new(p) for p in bot_out_pts]
    v_to = [bm.verts.new(p) for p in top_out_ccw]
    v_ti = [bm.verts.new(p) for p in top_in_pts]
    v_fi = [bm.verts.new(p) for p in floor_in_pts]

    for i in range(n):
        j = (i + 1) % n
        _new_face(bm, (v_bo[i], v_bo[j], v_to[j], v_to[i]), mat_idx)
        _new_face(bm, (v_to[i], v_to[j], v_ti[j], v_ti[i]), mat_idx)
        _new_face(bm, (v_ti[i], v_ti[j], v_fi[j], v_fi[i]), mat_idx)
    _new_face(bm, list(reversed(v_bo)), mat_idx)
    _new_face(bm, list(v_fi), mat_idx)
    return top_in_pts, floor_in_pts


def _add_recessed_bulkhead_panel(
    bm: Any,
    *,
    r_back: float,
    r_front: float,
    r_recess: float,
    half_w: float,
    z0: float,
    z1: float,
    frame_w: float,
    angle: float,
    frame_mat: int = 2,
    back_mat: int = 0,
) -> None:
    """Build a closed watertight gunmetal-framed recessed dark bulkhead panel (28 tris) facing +r."""
    y_out = [(-half_w, z0), (half_w, z0), (half_w, z1), (-half_w, z1)]
    y_in = [
        (-half_w + frame_w, z0 + frame_w),
        (half_w - frame_w, z0 + frame_w),
        (half_w - frame_w, z1 - frame_w),
        (-half_w + frame_w, z1 - frame_w),
    ]
    v_bo = [bm.verts.new(kit.local_to_world(r_back, y, z, angle)) for y, z in y_out]
    v_fo = [bm.verts.new(kit.local_to_world(r_front, y, z, angle)) for y, z in y_out]
    v_fi = [bm.verts.new(kit.local_to_world(r_front, y, z, angle)) for y, z in y_in]
    v_ri = [bm.verts.new(kit.local_to_world(r_recess, y, z, angle)) for y, z in y_in]

    for i in range(4):
        j = (i + 1) % 4
        _new_face(bm, (v_bo[i], v_bo[j], v_fo[j], v_fo[i]), frame_mat)
        _new_face(bm, (v_fo[i], v_fo[j], v_fi[j], v_fi[i]), frame_mat)
        _new_face(bm, (v_fi[i], v_fi[j], v_ri[j], v_ri[i]), back_mat)
    _new_face(bm, list(reversed(v_bo)), back_mat)
    _new_face(bm, list(v_ri), back_mat)


def _leg_half_width(r: float) -> float:
    """Broad Sulawesi 03 compound-arch leg outer half-width profile.

    Flares smoothly up to 2.04 m at the shoulder haunch (R=6.8..7.2) while strictly obeying
    |atan(hw / r)| <= 16.4 deg (< 16.5 deg) so phi_k valley bunkers/bridges stay wide clear,
    tapers to ~1.48 m at mid-span (R=9.8), holds 1.50 m across the foot landing (R=11.4..13.10),
    and chamfers slightly at the outer nose (R=13.24) so sqrt(r^2 + hw^2) <= 13.31 < 13.32.
    """
    pts = [
        (3.56, 1.02),
        (4.40, 1.28),
        (5.20, 1.52),
        (5.85, 1.72),
        (6.46, 1.90),
        (6.50, 1.91),
        (6.95, 2.04),
        (8.80, 1.64),
        (9.80, 1.48),
        (10.80, 1.48),
        (11.45, 1.50),
        (13.10, 1.50),
        (13.24, 1.34),
    ]
    if r <= pts[0][0]:
        return pts[0][1]
    if r >= pts[-1][0]:
        return pts[-1][1]
    for (r0, w0), (r1, w1) in zip(pts, pts[1:]):
        if r <= r1:
            u = (r - r0) / max(r1 - r0, 1e-9)
            return w0 + (w1 - w0) * u
    return pts[-1][1]


def _leg_soffit_z(r: float) -> float:
    """Thickened concave parabolic arch vault under each buttress leg.

    Starts at Z=2.75 at R=3.56, peaks at Z=2.80 at R=5.10 (strictly inside 2.75..2.90 m),
    and sweeps smoothly down to flat foot bearing Z=0.868 at R=11.45..13.24.
    """
    if r <= 5.10:
        u = max(0.0, (5.10 - r) / (5.10 - 3.56))
        return 2.80 - 0.05 * (u * u)
    if r >= 11.45:
        return 0.868
    u = (r - 5.10) / (11.45 - 5.10)
    return 2.80 - (2.80 - 0.868) * (u ** 1.48)


def _leg_channel_floor_z(r: float) -> float:
    """Recessed central dorsal channel top on seven_arch_buttress_legs (0.168 m below spine_z)."""
    if r <= 6.46:
        return 4.652
    if r < 6.50:
        u = (r - 6.46) / 0.04
        return 4.652 * (1.0 - u) + (kit.spine_z(6.50) - 0.168) * u
    return max(0.98, kit.spine_z(r) - 0.168)


def _leg_cheek_top_z(r: float) -> float:
    """Inner dorsal armor cheek top on seven_arch_buttress_legs (<= kit.leg_deck_z(r) for r >= 6.50)."""
    if r <= 6.46:
        return 4.652
    if r < 6.50:
        u = (r - 6.46) / 0.04
        return 4.652 * (1.0 - u) + kit.leg_deck_z(6.50) * u
    if r <= 12.85:
        return kit.leg_deck_z(r)
    u = min(1.0, (r - 12.85) / (13.24 - 12.85))
    return kit.leg_deck_z(12.85) * (1.0 - u) + 1.090 * u


def _leg_flank_top_z(r: float) -> float:
    """Stepped outer armored flank deck top (0.11 m tiered step down below inner cheek)."""
    if r <= 6.46:
        return 4.540
    if r < 6.50:
        u = (r - 6.46) / 0.04
        return 4.540 * (1.0 - u) + (kit.leg_deck_z(6.50) - 0.115) * u
    return max(_leg_soffit_z(r) + 0.18, _leg_cheek_top_z(r) - 0.115)


# ---------------------------------------------------------------------------
# Part 1: crater_perimeter_ring
# ---------------------------------------------------------------------------


def _build_crater_perimeter_ring(
    part_spec: dict[str, Any],
    section_id: str,
    collection: Any,
    materials: dict[str, Any],
    detail: dict[str, Any],
) -> Any:
    """30m circular stepped permafrost crater dam, dense fluted ribs, pit floor ribs & phi_0 bastion."""
    bm = bmesh.new()
    is_hero = bool(detail.get("is_hero", False))
    seg = int(detail.get("seg_crater", 84 if is_hero else 42))

    # Material slots: 0=permafrost_concrete, 1=dark_chassis_steel, 2=armor_gunmetal
    # Single continuous watertight revolved solid:
    # - Central core/inner-pier slab R=0..4.02 strictly flat at Z=0.140
    # - Subtle recessed pit drainage basin R=4.12..13.57 at Z=0.112 (raised to flat Z=0.140
    #   under all footing, bunker & gantry contact pads, framed by dark armored radial ribs <= 0.138)
    # - Outer sloped stepped crater dam R=13.57..15.00 up to exact flat rim Z=0.922
    profile_rz = [
        (4.50, 0.000),
        (9.80, 0.000),
        (15.000, 0.000),
        (15.000, 0.160),
        (14.540, 0.720),
        (14.440, 0.770),
        (14.300, 0.922),
        (13.860, 0.922),
        (13.800, 0.560),
        (13.650, 0.520),
        (13.570, 0.112),
        (9.200, 0.112),
        (4.120, 0.112),
        (4.020, 0.140),
    ]
    ring_mats = [
        0,  # bottom mid
        0,  # bottom outer
        0,  # outer concrete toe curb
        0,  # outer sloped dam embankment
        1,  # recessed dark steel reveal
        2,  # upper beveled gunmetal coping
        0,  # flat outer rim lip (Z=0.922)
        2,  # upper inner retaining wall
        1,  # inner service step
        0,  # lower inner retaining wall
        0,  # outer recessed pit floor
        0,  # inner recessed pit floor
        1,  # central slab bevel step
    ]
    _add_revolved_solid_with_poles(
        bm,
        profile_rz,
        segments=seg,
        ring_mats=ring_mats,
        bottom_mat=0,
        top_mat=0,
    )

    # Inter-leg crane bastion shelf on phi_0 AND matching orbital radar bastion shelf on phi_3 (+/- 4.4 deg)
    # Spans R=13.000..14.260, exact flat top Z=0.922 for iface_plinth_to_crane & iface_plinth_to_radar (R~13.80)
    da = math.radians(4.4)
    bastion_arc_segs = 8 if is_hero else 4
    for k_bastion in (0, 3):
        phi_b = kit.phi_k(k_bastion)
        kit.add_sector_annulus(
            bm,
            r_in=13.000,
            r_out=14.260,
            z0=0.025,
            z1=0.922,
            a0=phi_b - da,
            a1=phi_b + da,
            arc_segs=bastion_arc_segs,
            mat_idx=2,
            inner_mat_idx=1,
        )
        for side in (-1.0, 1.0):
            a_side = phi_b + side * (da + math.radians(0.25))
            kit.add_local_box(
                bm,
                r=13.48,
                lat=0.0,
                z=0.52,
                dr=0.86,
                dlat=0.14,
                dz=0.74,
                angle=a_side,
                mat_idx=1,
            )

    # Dense radial fluted bastion ribs around outer crater dam rim (42 standard / 84 hero)
    # Strictly within R <= 14.99, Z <= 0.920 (clears crane bastion on phi_0 since rim top is 0.922)
    n_ribs = 84 if is_hero else 42
    for i in range(n_ribs):
        a = 2.0 * math.pi * i / n_ribs
        w_bot = 0.085 if is_hero else 0.115
        w_top = 0.065 if is_hero else 0.090
        bot_loop = [
            (14.48, -w_bot),
            (14.985, -w_bot * 0.78),
            (14.985, w_bot * 0.78),
            (14.48, w_bot),
        ]
        top_loop = [
            (14.27, -w_top),
            (14.44, -w_top * 0.78),
            (14.44, w_top * 0.78),
            (14.27, w_top),
        ]
        _add_local_tapered_prism(
            bm,
            bot_loop,
            top_loop,
            0.06,
            0.918,
            angle=a,
            mat_idx=2 if (i % 2 == 0) else 1,
        )
        if is_hero and (i % 2 == 0):
            # Rim anchor bollard cap on alternating fluted ribs
            kit.add_local_box(
                bm,
                r=14.34,
                lat=0.0,
                z=0.845,
                dr=0.15,
                dlat=0.18,
                dz=0.13,
                angle=a,
                mat_idx=1,
            )

    # Inner retaining wall expansion pilasters on phi_k (skip phi_0 & phi_3 covered by bastions)
    for k in (1, 2, 4, 5, 6):
        a = kit.phi_k(k)
        kit.add_local_box(
            bm,
            r=13.74,
            lat=0.0,
            z=0.54,
            dr=0.28,
            dlat=0.38 if is_hero else 0.34,
            dz=0.72,
            angle=a,
            mat_idx=2,
        )
        if is_hero:
            for side in (-1.0, 1.0):
                kit.add_local_box(
                    bm,
                    r=13.70,
                    lat=side * 0.42,
                    z=0.46,
                    dr=0.18,
                    dlat=0.16,
                    dz=0.56,
                    angle=a,
                    mat_idx=1,
                )

    # Flat Z=0.140 concrete contact pads under all footings (theta_k) & bunkers/gantries (phi_k)
    # Plus subtle dark armored radial floor ribs/ridges (Z <= 0.138) on the recessed Z=0.112 basin
    for k in range(kit.N_LEGS):
        a_leg = kit.theta_k(k)
        a_phi = kit.phi_k(k)

        # 1. Exact flat Z=0.140 anchor footing bearing pad on theta_k (covers R=11.30..13.52, |lat|<=2.12)
        foot_pad = [
            (11.30, -2.02),
            (13.26, -2.12),
            (13.48, -1.12),
            (13.48, 1.12),
            (13.26, 2.12),
            (11.30, 2.02),
        ]
        _add_local_tapered_prism(bm, foot_pad, foot_pad, 0.060, 0.140, angle=a_leg, mat_idx=0)

        # 2. Exact flat Z=0.140 valley causeway pad on phi_k (covers gantry piers R=5.9..8.5 & bunker R=8.6..11.9)
        kit.add_local_box(
            bm,
            r=0.5 * (4.18 + 12.10),
            lat=0.0,
            z=0.100,
            dr=12.10 - 4.18,
            dlat=2.56,
            dz=0.080,
            angle=a_phi,
            mat_idx=0,
        )

        # 3. Subtle dark armored radial pit-floor spine rib directly under each arch vault (theta_k, Z<=0.138)
        kit.add_local_box(
            bm,
            r=0.5 * (4.16 + 11.24),
            lat=0.0,
            z=0.106,
            dr=11.24 - 4.16,
            dlat=0.34,
            dz=0.064,
            angle=a_leg,
            mat_idx=1,
        )
        if is_hero:
            for side in (-1.0, 1.0):
                kit.add_local_box(
                    bm,
                    r=0.5 * (4.24 + 11.20),
                    lat=side * 0.72,
                    z=0.105,
                    dr=11.20 - 4.24,
                    dlat=0.16,
                    dz=0.062,
                    angle=a_leg,
                    mat_idx=2,
                )

        # 4. Pair of dark armored radial floor ribs in the open quarter-sectors (theta_k +/- 12.86 deg)
        for s_ang in (-1.0, 1.0):
            a_mid = a_leg + s_ang * (math.pi / (2.0 * kit.N_LEGS))
            kit.add_local_box(
                bm,
                r=0.5 * (4.20 + 13.36),
                lat=0.0,
                z=0.106,
                dr=13.36 - 4.20,
                dlat=0.22,
                dz=0.064,
                angle=a_mid,
                mat_idx=1,
            )

    if is_hero:
        # Concentric dark-steel drainage/cable conduit floor rings strictly Z <= 0.136 (below Z=0.140 pads)
        for r_ring in (5.60, 7.60, 9.80):
            kit.add_ring_annulus(
                bm,
                r_in=r_ring - 0.12,
                r_out=r_ring + 0.12,
                z0=0.080,
                z1=0.134,
                segments=seg,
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
# Part 2: central_core_pedestal
# ---------------------------------------------------------------------------


def _build_central_core_pedestal(
    part_spec: dict[str, Any],
    section_id: str,
    collection: Any,
    materials: dict[str, Any],
    detail: dict[str, Any],
) -> Any:
    """Coaxial heavy-ion core column (Z=0.148..4.652, R<=3.545) with prominent metallic pilasters."""
    bm = bmesh.new()
    is_hero = bool(detail.get("is_hero", False))
    seg = int(detail.get("seg_ring", 70 if is_hero else 28))

    # Material slots: 0=dark_chassis_steel, 1=armor_gunmetal, 2=permafrost_concrete
    # Single watertight revolved core column:
    # - Base flange R=3.54, Z=0.148..0.48
    # - Main shaft R=3.20 with 2 heavy gunmetal gallery collars at Z=1.60 and Z=3.10
    # - Top load flange R=3.54, Z=4.35..4.652 (exact flat top Z=4.652)
    profile_rz = [
        (1.65, 0.148),
        (3.540, 0.148),
        (3.540, 0.320),
        (3.480, 0.340),
        (3.480, 0.480),
        (3.200, 0.560),
        # Lower gallery collar around Z=1.60
        (3.200, 1.440),
        (3.460, 1.510),
        (3.460, 1.700),
        (3.200, 1.770),
        # Upper gallery collar around Z=3.10
        (3.200, 2.940),
        (3.460, 3.010),
        (3.460, 3.200),
        (3.200, 3.270),
        # Top capital load flange
        (3.200, 4.250),
        (3.540, 4.350),
        (3.540, 4.652),
        (1.65, 4.652),
    ]
    ring_mats = [
        2,  # bottom outer disc
        2,  # base concrete footing collar
        1,  # base bevel step
        1,  # base steel flange
        0,  # base fillet taper
        0,  # lower shaft
        1,  # lower gallery bevel in
        1,  # lower gallery rim
        1,  # lower gallery bevel out
        0,  # mid shaft
        1,  # upper gallery bevel in
        1,  # upper gallery rim
        1,  # upper gallery bevel out
        0,  # upper shaft
        1,  # top capital flare
        1,  # top load flange rim
        1,  # top flat deck (Z=4.652)
    ]
    _add_revolved_solid_with_poles(
        bm,
        profile_rz,
        segments=seg,
        ring_mats=ring_mats,
        bottom_mat=2,
        top_mat=1,
    )

    # 7 heavy vertical armor_gunmetal pilasters on theta_k (behind leg roots; corner R <= 3.538 < 3.55)
    for k in range(kit.N_LEGS):
        a = kit.theta_k(k)
        # Main vertical armor pilaster (r_max=3.515, |lat|<=0.36 -> R=3.533 < 3.55)
        kit.add_local_box(
            bm,
            r=3.315,
            lat=0.0,
            z=2.40,
            dr=0.40,
            dlat=0.72,
            dz=3.92,
            angle=a,
            mat_idx=1,
        )
        # Fluted metallic shoulder ribs flanking each theta_k pilaster (visible along arch vaults!)
        for side in (-1.0, 1.0):
            kit.add_local_box(
                bm,
                r=3.26,
                lat=side * 0.48,
                z=2.40,
                dr=0.34,
                dlat=0.18,
                dz=3.86,
                angle=a,
                mat_idx=1,
            )
        if is_hero:
            for zg in (0.98, 2.34, 3.72):
                kit.add_local_box(
                    bm,
                    r=3.35,
                    lat=0.0,
                    z=zg,
                    dr=0.34,
                    dlat=0.78,
                    dz=0.14,
                    angle=a,
                    mat_idx=1,
                )

    # 7 prominent valley-facing metallic pilaster bays on phi_k (directly visible inside arch vaults!)
    # Strictly keeps every vertex inside R <= 3.545 (< 3.55) and clear of radial_service_gantries (R >= 3.562)
    seg_pipe = int(detail.get("seg_fine", 10 if is_hero else 6))
    for k in range(kit.N_LEGS):
        a = kit.phi_k(k)
        # Central bold armor_gunmetal pilaster spine (r_max=3.51, |lat|<=0.32 -> R=3.525 < 3.55)
        kit.add_local_box(
            bm,
            r=3.31,
            lat=0.0,
            z=2.40,
            dr=0.40,
            dlat=0.64,
            dz=3.92,
            angle=a,
            mat_idx=1,
        )
        # Twin flanking vertical armor_gunmetal ribs (r_max=3.44, |lat|<=0.74 -> R=3.519 < 3.55)
        for side in (-1.0, 1.0):
            kit.add_local_box(
                bm,
                r=3.28,
                lat=side * 0.62,
                z=2.40,
                dr=0.32,
                dlat=0.22,
                dz=3.84,
                angle=a,
                mat_idx=1,
            )
        # Twin metallic service conduit risers tucked in the flutes between center & flanking ribs
        pipe_lats = (-0.42, 0.42)
        for lat_off in pipe_lats:
            p0 = kit.local_to_world(3.34, lat_off, 0.44, a)
            p1 = kit.local_to_world(3.34, lat_off, 4.36, a)
            kit.add_cylinder_pts(bm, p0, p1, 0.075, 0.075, segments=seg_pipe, mat_idx=1)

        if is_hero:
            # Horizontal metallic collar clamp bands spanning the visible phi_k pilaster bay
            for zc in (1.02, 2.35, 3.68):
                kit.add_local_box(
                    bm,
                    r=3.32,
                    lat=0.0,
                    z=zc,
                    dr=0.28,
                    dlat=1.34,
                    dz=0.12,
                    angle=a,
                    mat_idx=1,
                )
            # Base & top flange anchor bolt bosses
            for side in (-0.44, 0.44):
                for zb0, zb1 in ((0.32, 0.49), (4.24, 4.36)):
                    pb0 = kit.local_to_world(3.42, side, zb0, a)
                    pb1 = kit.local_to_world(3.42, side, zb1, a)
                    kit.add_cylinder_pts(bm, pb0, pb1, 0.06, 0.06, segments=8, mat_idx=0)

    return kit.finalize_part(
        bm,
        part_spec=part_spec,
        section_id=section_id,
        collection=collection,
        materials=materials,
    )


# ---------------------------------------------------------------------------
# Part 3: leg_anchor_footings
# ---------------------------------------------------------------------------


def _build_leg_anchor_footings(
    part_spec: dict[str, Any],
    section_id: str,
    collection: Any,
    materials: dict[str, Any],
    detail: dict[str, Any],
) -> Any:
    """7 wide flared two-tier terraced concrete-steel anchor footings (half_width=2.05m, R<=13.50m, Z=0.148..1.540)."""
    bm = bmesh.new()
    is_hero = bool(detail.get("is_hero", False))

    # Material slots: 0=armor_gunmetal, 1=permafrost_concrete, 2=dark_chassis_steel
    for k in range(kit.N_LEGS):
        a = kit.theta_k(k)

        # 1. Tier-1 wide flared concrete anchor plinth slab (Z=0.148..0.460, half-width 2.05 m)
        # Outer chamfered toe guarantees every vertex satisfies sqrt(r^2 + lat^2) <= 13.491 < 13.50!
        # (13.26, 2.05) -> R=13.418; (13.45, 1.04) -> R=13.490 <= 13.50.
        tier1_bot = [
            (11.40, -1.92),
            (13.26, -2.05),
            (13.45, -1.04),
            (13.45, 1.04),
            (13.26, 2.05),
            (11.40, 1.92),
        ]
        tier1_top = [
            (11.44, -1.88),
            (13.22, -2.02),
            (13.41, -1.00),
            (13.41, 1.00),
            (13.22, 2.02),
            (11.44, 1.88),
        ]
        _add_local_tapered_prism(bm, tier1_bot, tier1_top, 0.148, 0.460, angle=a, mat_idx=1)

        # 2. Tier-2 terraced concrete-steel plinth step (Z=0.430..0.760, stepped inward to half-width 1.94 -> 1.88 m)
        # Creates a bold unmistakable two-tier terraced plinth profile around the entire footing!
        tier2_bot = [
            (11.46, -1.80),
            (13.20, -1.94),
            (13.38, -1.00),
            (13.38, 1.00),
            (13.20, 1.94),
            (11.46, 1.80),
        ]
        tier2_top = [
            (11.50, -1.74),
            (13.16, -1.88),
            (13.34, -0.98),
            (13.34, 0.98),
            (13.16, 1.88),
            (11.50, 1.74),
        ]
        _add_local_tapered_prism(bm, tier2_bot, tier2_top, 0.430, 0.760, angle=a, mat_idx=0)

        # 3. Wide central bearing socket shelf (exact flat top Z=0.860, R=11.44..13.34, |lat|<=1.54)
        # Strictly 0.008 m below seven_arch_buttress_legs flat foot bottom Z=0.868.
        socket_bot = [
            (11.44, -1.54),
            (13.24, -1.54),
            (13.36, -1.10),
            (13.36, 1.10),
            (13.24, 1.54),
            (11.44, 1.54),
        ]
        socket_top = [
            (11.46, -1.54),
            (13.22, -1.54),
            (13.32, -1.08),
            (13.32, 1.08),
            (13.22, 1.54),
            (11.46, 1.54),
        ]
        _add_local_tapered_prism(bm, socket_bot, socket_top, 0.680, 0.860, angle=a, mat_idx=0)

        # Inner front retaining toe lip on socket (top <= 0.858 so flat bearing stays at 0.860)
        kit.add_local_box(
            bm,
            r=11.48,
            lat=0.0,
            z=0.66,
            dr=0.14,
            dlat=2.92,
            dz=0.38,
            angle=a,
            mat_idx=2,
        )

        # 4. Hefty stepped outer bumper cheeks (|lat| in [1.56, 1.94], Z=0.430..1.540)
        # Leaves >= 0.06 m lateral clearance from leg foot (|lat| <= 1.50) and keeps R <= 13.42 < 13.50.
        for side in (-1.0, 1.0):
            s = side
            # Lower terraced concrete cheek buttress (Z=0.430..1.080)
            y_in = 1.56 * s
            y_out = 1.92 * s
            lo_bot = [(11.54, y_in), (13.20, y_in), (13.20, y_out), (11.54, y_out)]
            lo_top = [(11.66, y_in), (13.16, y_in), (13.16, 1.87 * s), (11.66, 1.87 * s)]
            if s < 0.0:
                lo_bot.reverse()
                lo_top.reverse()
            _add_local_tapered_prism(bm, lo_bot, lo_top, 0.430, 1.080, angle=a, mat_idx=1)

            # Upper armored steel bumper crown (Z=1.010..1.540)
            hi_bot = [(11.72, 1.57 * s), (13.14, 1.57 * s), (13.14, 1.84 * s), (11.72, 1.84 * s)]
            hi_top = [(11.98, 1.58 * s), (13.08, 1.58 * s), (13.08, 1.77 * s), (11.98, 1.77 * s)]
            if s < 0.0:
                hi_bot.reverse()
                hi_top.reverse()
            _add_local_tapered_prism(bm, hi_bot, hi_top, 1.010, 1.540, angle=a, mat_idx=0)

            # Bold sloped outer corner gusset ribs bracing the bumper cheeks down onto the 2.05m Tier-1 plinth!
            gusset_rs = (11.72, 12.40, 13.06) if is_hero else (11.76, 13.04)
            for rr in gusset_rs:
                hw_g = 0.105 if is_hero else 0.115
                g_bot = [
                    (rr - hw_g, 1.74 * s),
                    (rr + hw_g, 1.74 * s),
                    (rr + hw_g, 2.02 * s),
                    (rr - hw_g, 2.02 * s),
                ]
                g_top = [
                    (rr - hw_g * 0.85, 1.66 * s),
                    (rr + hw_g * 0.85, 1.66 * s),
                    (rr + hw_g * 0.85, 1.86 * s),
                    (rr - hw_g * 0.85, 1.86 * s),
                ]
                if s < 0.0:
                    g_bot.reverse()
                    g_top.reverse()
                _add_local_tapered_prism(bm, g_bot, g_top, 0.435, 1.380, angle=a, mat_idx=2)

            # Outer chamfered toe anchor buttress lug on Tier-1/Tier-2 bevel (strictly R <= 13.45 < 13.50)
            kit.add_local_box(
                bm,
                r=13.26,
                lat=s * 1.48,
                z=0.58,
                dr=0.18,
                dlat=0.22,
                dz=0.34,
                angle=a,
                mat_idx=2,
            )

            if is_hero:
                # Dark-steel Tier-1 terrace curb trim bar along flared outer flank
                kit.add_local_box(
                    bm,
                    r=12.36,
                    lat=s * 1.98,
                    z=0.455,
                    dr=1.64,
                    dlat=0.10,
                    dz=0.065,
                    angle=a,
                    mat_idx=2,
                )
                # Heavy hydraulic recoil pin boss & anchor bolt plates on outer cheek flank
                p_pin0 = kit.local_to_world(12.56, s * 1.58, 1.28, a)
                p_pin1 = kit.local_to_world(12.56, s * 1.88, 1.28, a)
                kit.add_cylinder_pts(bm, p_pin0, p_pin1, 0.145, 0.135, segments=12, mat_idx=2)
                for rb in (11.56, 12.06, 12.74, 13.18):
                    pb0 = kit.local_to_world(rb, s * 1.95, 0.45, a)
                    pb1 = kit.local_to_world(rb, s * 1.95, 0.56, a)
                    kit.add_cylinder_pts(bm, pb0, pb1, 0.058, 0.058, segments=8, mat_idx=2)

    return kit.finalize_part(
        bm,
        part_spec=part_spec,
        section_id=section_id,
        collection=collection,
        materials=materials,
    )


# ---------------------------------------------------------------------------
# Part 4: seven_arch_buttress_legs
# ---------------------------------------------------------------------------


def _build_seven_arch_buttress_legs(
    part_spec: dict[str, Any],
    section_id: str,
    collection: Any,
    materials: dict[str, Any],
    detail: dict[str, Any],
) -> Any:
    """7 massive broad compound-arch buttress legs with X-truss sidewalls, stepped flanks & ochre rails."""
    bm = bmesh.new()
    is_hero = bool(detail.get("is_hero", False))

    # Material slots: 0=armor_gunmetal, 1=dark_chassis_steel, 2=safety_ochre_yellow, 3=hydraulic_titanium
    if is_hero:
        r_stations = [
            3.56, 4.10, 4.65, 5.10, 5.85, 6.46, 6.50, 6.95, 7.50, 8.20,
            8.80, 9.45, 9.80, 10.60, 11.45, 12.15, 12.85, 13.10, 13.24,
        ]
    else:
        r_stations = [
            3.56, 4.40, 5.10, 6.46, 6.50, 6.95, 7.90, 8.80, 9.80, 11.45, 12.85, 13.24,
        ]

    for k in range(kit.N_LEGS):
        a = kit.theta_k(k)

        # 1. Recessed dark-steel inner structural core web (|lat| <= hw(r) - 0.28)
        # Sits cleanly from _leg_soffit_z(r) up to _leg_channel_floor_z(r)
        core_rings: list[list[Vector]] = []
        for r in r_stations:
            zb = _leg_soffit_z(r)
            zt = _leg_channel_floor_z(r)
            hw_in = max(0.74, _leg_half_width(r) - 0.28)
            core_rings.append([
                kit.local_to_world(r, -hw_in, zb, a),
                kit.local_to_world(r, hw_in, zb, a),
                kit.local_to_world(r, hw_in, zt, a),
                kit.local_to_world(r, -hw_in, zt, a),
            ])
        kit.add_loft_quad_strip(bm, core_rings, mat_idx=1)

        # 2. Flared upper shoulder bearing crown cap (R=3.56..6.46, exact flat top Z=4.652)
        crown_rs = [r for r in r_stations if r <= 6.46]
        crown_rings: list[list[Vector]] = []
        for r in crown_rs:
            hw_c = _leg_half_width(r) - 0.06
            crown_rings.append([
                kit.local_to_world(r, -hw_c, 4.420, a),
                kit.local_to_world(r, hw_c, 4.420, a),
                kit.local_to_world(r, hw_c, 4.652, a),
                kit.local_to_world(r, -hw_c, 4.652, a),
            ])
        kit.add_loft_quad_strip(bm, crown_rings, mat_idx=0)

        # 3. Tiered stepped armored dorsal cheek & widened flank deck plates (R=6.46..13.24)
        # Strictly |lat| >= 0.75 (clears recessed conveyor channel |lat|<=0.74) and top <= kit.leg_deck_z(r)!
        cheek_rs = [r for r in r_stations if r >= 6.46]
        for side in (-1.0, 1.0):
            rings_inner: list[list[Vector]] = []
            rings_outer: list[list[Vector]] = []
            for r in cheek_rs:
                hw = _leg_half_width(r)
                w_split = 0.75 + 0.48 * max(0.18, hw - 0.85)
                y0 = 0.75 * side
                y1 = w_split * side
                y2 = (hw - 0.085) * side

                zt_in = _leg_cheek_top_z(r)
                zb_in = max(_leg_soffit_z(r) + 0.05, zt_in - 0.26)
                pts_in = [
                    kit.local_to_world(r, y0, zb_in, a),
                    kit.local_to_world(r, y1, zb_in, a),
                    kit.local_to_world(r, y1, zt_in, a),
                    kit.local_to_world(r, y0, zt_in, a),
                ]
                if side < 0.0:
                    pts_in = [pts_in[1], pts_in[0], pts_in[3], pts_in[2]]
                rings_inner.append(pts_in)

                zt_out = _leg_flank_top_z(r)
                zb_out = max(_leg_soffit_z(r) + 0.05, zt_out - 0.22)
                y1_lap = (w_split - 0.03) * side
                pts_out = [
                    kit.local_to_world(r, y1_lap, zb_out, a),
                    kit.local_to_world(r, y2, zb_out, a),
                    kit.local_to_world(r, y2, zt_out, a),
                    kit.local_to_world(r, y1_lap, zt_out, a),
                ]
                if side < 0.0:
                    pts_out = [pts_out[1], pts_out[0], pts_out[3], pts_out[2]]
                rings_outer.append(pts_out)

            kit.add_loft_quad_strip(bm, rings_inner, mat_idx=0)
            kit.add_loft_quad_strip(bm, rings_outer, mat_idx=0)

            # Transverse stepped armor seam ribs along widened upper/mid flank (strictly <= leg_deck_z(r))
            rib_rs = (6.95, 7.65, 8.40, 9.25, 10.20, 11.20) if is_hero else (7.10, 8.60, 10.30)
            for rr in rib_rs:
                hw_r = _leg_half_width(rr)
                w_split = 0.75 + 0.48 * max(0.18, hw_r - 0.85)
                lat_mid = side * (0.5 * (w_split + hw_r - 0.12))
                dlat_rib = max(0.20, (hw_r - 0.12) - w_split)
                pitch = math.radians(20.0 if rr <= 8.80 else 31.0)
                zt_f = _leg_flank_top_z(rr)
                kit.add_local_box(
                    bm,
                    r=rr,
                    lat=lat_mid,
                    z=zt_f - 0.015,
                    dr=0.14,
                    dlat=dlat_rib,
                    dz=0.075,
                    angle=a,
                    pitch=pitch,
                    mat_idx=1,
                )

        # 4. Sleeker, sharper inlaid ochre-yellow upper & lower-arch trim rails (|lat| in [hw-0.088, hw])
        for side in (-1.0, 1.0):
            up_rs = [r for r in r_stations if 3.56 <= r <= 13.20]
            if up_rs[-1] < 13.18:
                up_rs = up_rs + [13.20]
            rings_up: list[list[Vector]] = []
            for r in up_rs:
                hw = _leg_half_width(r)
                y_in = (hw - 0.088) * side
                y_out = hw * side
                zt = min(_leg_flank_top_z(r) - 0.010, 4.530)
                zb = max(_leg_soffit_z(r) + 0.12, zt - 0.092)
                pts = [
                    kit.local_to_world(r, y_in, zb, a),
                    kit.local_to_world(r, y_out, zb, a),
                    kit.local_to_world(r, y_out, zt, a),
                    kit.local_to_world(r, y_in, zt, a),
                ]
                if side < 0.0:
                    pts = [pts[1], pts[0], pts[3], pts[2]]
                rings_up.append(pts)
            kit.add_loft_quad_strip(bm, rings_up, mat_idx=2)

            lo_rs = [r for r in r_stations if 3.56 <= r <= 11.50]
            if lo_rs[-1] < 11.45:
                lo_rs = lo_rs + [11.45]
            rings_lo: list[list[Vector]] = []
            for r in lo_rs:
                hw = _leg_half_width(r)
                y_in = (hw - 0.088) * side
                y_out = hw * side
                zb = _leg_soffit_z(r) + 0.015
                zt = zb + 0.088
                pts = [
                    kit.local_to_world(r, y_in, zb, a),
                    kit.local_to_world(r, y_out, zb, a),
                    kit.local_to_world(r, y_out, zt, a),
                    kit.local_to_world(r, y_in, zt, a),
                ]
                if side < 0.0:
                    pts = [pts[1], pts[0], pts[3], pts[2]]
                rings_lo.append(pts)
            kit.add_loft_quad_strip(bm, rings_lo, mat_idx=2)

        # 5. Lower concave arch soffit armor belly plate (R=3.56..11.48)
        belly_rs = [r for r in r_stations if 3.56 <= r <= 11.48]
        if belly_rs[-1] < 11.45:
            belly_rs = belly_rs + [11.45]
        belly_rings: list[list[Vector]] = []
        for r in belly_rs:
            hw_b = _leg_half_width(r) - 0.09
            zb = _leg_soffit_z(r)
            zt = zb + 0.12
            belly_rings.append([
                kit.local_to_world(r, -hw_b, zb, a),
                kit.local_to_world(r, hw_b, zb, a),
                kit.local_to_world(r, hw_b, zt, a),
                kit.local_to_world(r, -hw_b, zt, a),
            ])
        kit.add_loft_quad_strip(bm, belly_rings, mat_idx=0)

        # 6. Broad armored foot landing shoe (R=11.45..13.24, |lat|<=1.50, exact flat bottom Z=0.868)
        # Chamfered outer corners strictly keep sqrt(r^2 + lat^2) <= 13.31 < 13.32!
        foot_bot = [
            (11.45, -1.50),
            (13.08, -1.50),
            (13.24, -1.32),
            (13.24, 1.32),
            (13.08, 1.50),
            (11.45, 1.50),
        ]
        foot_top = [
            (11.45, -1.48),
            (13.06, -1.48),
            (13.22, -1.30),
            (13.22, 1.30),
            (13.06, 1.48),
            (11.45, 1.48),
        ]
        _add_local_tapered_prism(bm, foot_bot, foot_top, 0.868, 1.075, angle=a, mat_idx=0)

        # 7. Recessed open-truss sidewall verticals & TRUE crossing X-truss girders
        truss_rs = (
            [3.95, 4.95, 5.95, 6.95, 7.95, 8.95, 9.95, 10.95, 11.45]
            if is_hero
            else [4.10, 5.65, 7.15, 8.65, 10.10, 11.35]
        )
        for side in (-1.0, 1.0):
            for idx, r0 in enumerate(truss_rs):
                y0_mid = side * (_leg_half_width(r0) - 0.14)
                zb0 = _leg_soffit_z(r0) + 0.09
                zt0 = _leg_flank_top_z(r0) - 0.09
                if zt0 > zb0 + 0.18:
                    p_b = kit.local_to_world(r0, y0_mid, zb0, a)
                    p_t = kit.local_to_world(r0, y0_mid, zt0, a)
                    kit.add_strut_beam(bm, p_b, p_t, 0.095, 0.145, mat_idx=0)
                if idx + 1 < len(truss_rs):
                    r1 = truss_rs[idx + 1]
                    y1_mid = side * (_leg_half_width(r1) - 0.14)
                    zb1 = _leg_soffit_z(r1) + 0.09
                    zt1 = _leg_flank_top_z(r1) - 0.09
                    if zt0 > zb0 + 0.20 and zt1 > zb1 + 0.20:
                        # True full X-truss crossing diagonals in every recessed sidewall bay
                        p_bl = kit.local_to_world(r0, y0_mid, zb0 + 0.03, a)
                        p_tr = kit.local_to_world(r1, y1_mid, zt1 - 0.03, a)
                        p_tl = kit.local_to_world(r0, y0_mid, zt0 - 0.03, a)
                        p_br = kit.local_to_world(r1, y1_mid, zb1 + 0.03, a)
                        kit.add_strut_beam(bm, p_bl, p_tr, 0.075, 0.115, mat_idx=0)
                        kit.add_strut_beam(bm, p_tl, p_br, 0.075, 0.115, mat_idx=1)

            if is_hero:
                # Titanium hydraulic knee & toe pin bosses on recessed flank
                for r_pin, z_frac in ((6.95, 0.58), (8.80, 0.54), (11.45, 0.48)):
                    hw_p = _leg_half_width(r_pin)
                    z_p = _leg_soffit_z(r_pin) + (_leg_flank_top_z(r_pin) - _leg_soffit_z(r_pin)) * z_frac
                    p0 = kit.local_to_world(r_pin, side * (hw_p - 0.28), z_p, a)
                    p1 = kit.local_to_world(r_pin, side * (hw_p - 0.03), z_p, a)
                    kit.add_cylinder_pts(bm, p0, p1, 0.115, 0.105, segments=10, mat_idx=3)

                # Stepped outer armor cheek ribs along the flared shoulder flank (R=4.2..6.2)
                for r_rib in (4.30, 5.20, 6.10):
                    hw_r = _leg_half_width(r_rib)
                    kit.add_local_box(
                        bm,
                        r=r_rib,
                        lat=side * (hw_r - 0.14),
                        z=4.32,
                        dr=0.18,
                        dlat=0.18,
                        dz=0.38,
                        angle=a,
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
# Part 5: inter_leg_truss_webs
# ---------------------------------------------------------------------------


def _build_inter_leg_truss_webs(
    part_spec: dict[str, Any],
    section_id: str,
    collection: Any,
    materials: dict[str, Any],
    detail: dict[str, Any],
) -> Any:
    """7 sector assemblies: 14 bold hydraulic shock cylinders, 14 sunken etched lattice bays & 7 keystone decks."""
    bm = bmesh.new()
    is_hero = bool(detail.get("is_hero", False))
    seg_cyl = int(detail.get("seg_tube", 16 if is_hero else 8))
    seg_rod = 12 if is_hero else 6

    # Material slots: 0=dark_chassis_steel, 1=hydraulic_titanium, 2=armor_gunmetal, 3=safety_ochre_yellow
    # NOTE: Zero mat_idx=3 (ochre yellow) on keystone/cylinders — yellow stays strictly to 5 canonical zones!
    for k in range(kit.N_LEGS):
        a_leg = kit.theta_k(k)
        a_phi = kit.phi_k(k)

        # -------------------------------------------------------------------
        # A. 14 bold elevated diagonal hydraulic shock cylinders (~39.8 deg, Z=4.56 -> 3.72)
        # Spanning openly across the top of the 14 sunken triangular photo-etched lattice bays,
        # completely uncovered by Section 20's retracted shoulder deck (R_circ <= 6.95)!
        # -------------------------------------------------------------------
        for side in (-1.0, 1.0):
            adj_phi = kit.phi_k(k) if side > 0.0 else kit.phi_k((k - 1) % kit.N_LEGS)

            # Sturdy upper shoulder clevis mount seated cleanly 0.008 m outside leg shoulder peak (hw(6.95)=2.04)
            # Inner face at |lat| = 2.168 - 0.120 = 2.048 (exact 0.008 m gap to leg); Z = 4.22..4.64 <= 4.648!
            kit.add_local_box(
                bm,
                r=6.95,
                lat=side * 2.168,
                z=4.430,
                dr=0.28,
                dlat=0.240,
                dz=0.420,
                angle=a_leg,
                mat_idx=2,
            )
            # Upper brushed-silver clevis pin boss at Z=4.56 (top Z=4.638 <= 4.648)
            p_up_c0 = kit.local_to_world(6.95, side * 2.075, 4.56, a_leg)
            p_up_c1 = kit.local_to_world(6.95, side * 2.310, 4.56, a_leg)
            kit.add_cylinder_pts(bm, p_up_c0, p_up_c1, 0.078, 0.078, segments=seg_rod, mat_idx=1)

            # Cylinder axis (~39.75 deg inclination: Z=4.56 inner upper clevis down to Z=3.72 outer shoulder clevis)
            p0 = kit.local_to_world(6.95, side * 2.20, 4.56, a_leg)
            p1 = kit.local_to_world(8.22, -side * 1.14, 3.72, adj_phi)
            axis = p1 - p0
            p_b0 = p0 + axis * 0.04
            p_b1 = p0 + axis * 0.58

            # Thick dark metallic outer cylinder barrel (r_barrel = 0.095 m, mat_idx=0)
            kit.add_cylinder_pts(bm, p_b0, p_b1, 0.095, 0.095, segments=seg_cyl, mat_idx=0)
            # Gleaming brushed-silver chrome piston rod (r_rod = 0.062 m, mat_idx=1)
            kit.add_cylinder_pts(bm, p0 + axis * 0.52, p1, 0.062, 0.062, segments=seg_rod, mat_idx=1)

            # Bold brushed-silver barrel collar rings (mat_idx=1): upper end-cap & prominent seal gland collar
            kit.add_cylinder_pts(
                bm, p0 + axis * 0.04, p0 + axis * 0.12, 0.114, 0.114, segments=seg_rod, mat_idx=1
            )
            kit.add_cylinder_pts(
                bm, p0 + axis * 0.51, p0 + axis * 0.62, 0.120, 0.120, segments=seg_rod, mat_idx=1
            )

            # Sturdy outer shoulder clevis mount anchoring piston rod at outer bay rim (R=8.32 < 8.60)
            kit.add_local_box(
                bm,
                r=8.24,
                lat=-side * 1.14,
                z=3.70,
                dr=0.25,
                dlat=0.26,
                dz=0.24,
                angle=adj_phi,
                mat_idx=2,
            )

            if is_hero:
                # Mid-barrel brushed-silver reinforcement collar ring & twin clevis yoke pin
                kit.add_cylinder_pts(
                    bm, p0 + axis * 0.28, p0 + axis * 0.35, 0.112, 0.112, segments=seg_cyl, mat_idx=1
                )
                p_lo_c0 = kit.local_to_world(8.22, -side * 1.00, 3.72, adj_phi)
                p_lo_c1 = kit.local_to_world(8.22, -side * 1.28, 3.72, adj_phi)
                kit.add_cylinder_pts(bm, p_lo_c0, p_lo_c1, 0.068, 0.068, segments=seg_rod, mat_idx=1)
                # Twin upper clevis cheek ears framing the silver pin
                for dr_ear in (-0.09, 0.09):
                    kit.add_local_box(
                        bm,
                        r=6.95 + dr_ear,
                        lat=side * 2.21,
                        z=4.555,
                        dr=0.045,
                        dlat=0.16,
                        dz=0.15,
                        angle=a_leg,
                        mat_idx=0,
                    )

        # -------------------------------------------------------------------
        # B. 7 flush sloped shoulder wedge keystone bridges on phi_k (R=6.20..8.36, Z=3.65..4.61)
        # -------------------------------------------------------------------
        wedge_rings = [
            [
                kit.local_to_world(6.20, -0.72, 4.20, a_phi),
                kit.local_to_world(6.20, 0.72, 4.20, a_phi),
                kit.local_to_world(6.20, 0.72, 4.61, a_phi),
                kit.local_to_world(6.20, -0.72, 4.61, a_phi),
            ],
            [
                kit.local_to_world(7.30, -0.84, 3.92, a_phi),
                kit.local_to_world(7.30, 0.84, 3.92, a_phi),
                kit.local_to_world(7.30, 0.84, 4.31, a_phi),
                kit.local_to_world(7.30, -0.84, 4.31, a_phi),
            ],
            [
                kit.local_to_world(8.36, -0.94, 3.65, a_phi),
                kit.local_to_world(8.36, 0.94, 3.65, a_phi),
                kit.local_to_world(8.36, 0.94, 4.02, a_phi),
                kit.local_to_world(8.36, -0.94, 4.02, a_phi),
            ],
        ]
        kit.add_loft_quad_strip(bm, wedge_rings, mat_idx=2)

        # Twin tangential (side-by-side) brushed-silver circular hatches at r=7.78, lat=+/-0.36
        # plus raised chamfered central mechanical manifold turret block behind them (r=6.75..7.30) per WE2-ENG026 R07!
        slope_ang = math.atan2(4.61 - 4.02, 8.36 - 6.20)
        n_r = math.sin(slope_ang)
        n_z = math.cos(slope_ang)

        # 1. Raised chamfered central mechanical manifold turret block (r=6.75..7.30, strictly Z <= 4.645 < 4.650)
        tur_bot = [
            (6.75, -0.52),
            (7.30, -0.56),
            (7.30, 0.56),
            (6.75, 0.52),
        ]
        tur_top = [
            (6.81, -0.38),
            (7.24, -0.42),
            (7.24, 0.42),
            (6.81, 0.38),
        ]
        tur_r0 = [kit.local_to_world(r_v, l_v, 4.240, a_phi) for r_v, l_v in tur_bot]
        tur_r1 = [
            kit.local_to_world(r_v, l_v, 4.630 if r_v < 7.0 else 4.540, a_phi)
            for r_v, l_v in tur_top
        ]
        kit.add_loft_quad_strip(bm, [tur_r0, tur_r1], mat_idx=2)
        # Dark-steel front manifold inspection port bezel & brushed-silver top cap plate
        kit.add_local_box(
            bm,
            r=7.27,
            lat=0.0,
            z=4.425,
            dr=0.08,
            dlat=0.58,
            dz=0.16,
            angle=a_phi,
            mat_idx=0,
        )
        kit.add_local_box(
            bm,
            r=7.02,
            lat=0.0,
            z=4.595,
            dr=0.34,
            dlat=0.52,
            dz=0.042,
            angle=a_phi,
            pitch=slope_ang * 0.72,
            mat_idx=1,
        )
        if is_hero:
            # Twin lateral brushed-titanium hydraulic manifold riser bosses flanking the central turret
            for side in (-1.0, 1.0):
                kit.add_local_box(
                    bm,
                    r=7.02,
                    lat=side * 0.48,
                    z=4.445,
                    dr=0.38,
                    dlat=0.11,
                    dz=0.14,
                    angle=a_phi,
                    pitch=slope_ang,
                    mat_idx=0,
                )
                pm0 = kit.local_to_world(6.82, side * 0.48, 4.545, a_phi)
                pm1 = kit.local_to_world(7.24, side * 0.48, 4.440, a_phi)
                kit.add_cylinder_pts(bm, pm0, pm1, 0.036, 0.036, segments=seg_rod, mat_idx=1)

        # 2. Twin tangential (side-by-side) circular hatches at r=7.78, lat=+/-0.36
        r_hatch = 7.78
        u_h = (r_hatch - 6.20) / (8.36 - 6.20)
        z_surf = 4.61 * (1.0 - u_h) + 4.02 * u_h
        for lat_h in (-0.36, 0.36):
            # Crisp dark-chassis-steel outer bezel coaming ring (mat_idx=0) framing the bright silver hatch
            pb0 = kit.local_to_world(r_hatch - 0.06 * n_r, lat_h, z_surf - 0.06 * n_z, a_phi)
            pb1 = kit.local_to_world(r_hatch + 0.052 * n_r, lat_h, z_surf + 0.052 * n_z, a_phi)
            kit.add_cylinder_pts(bm, pb0, pb1, 0.285, 0.264, segments=seg_cyl, mat_idx=0)

            # Brushed-silver circular hatch lid rising cleanly proud inside the dark bezel (mat_idx=1)
            ph0 = kit.local_to_world(r_hatch + 0.01 * n_r, lat_h, z_surf + 0.01 * n_z, a_phi)
            ph1 = kit.local_to_world(r_hatch + 0.088 * n_r, lat_h, z_surf + 0.088 * n_z, a_phi)
            kit.add_cylinder_pts(bm, ph0, ph1, 0.214, 0.194, segments=seg_cyl, mat_idx=1)

            if is_hero:
                # High-contrast dark-steel cross latch bars & central locking hub on silver hatch
                kit.add_local_box(
                    bm,
                    r=r_hatch + 0.094 * n_r,
                    lat=lat_h,
                    z=z_surf + 0.094 * n_z,
                    dr=0.34,
                    dlat=0.050,
                    dz=0.034,
                    angle=a_phi,
                    pitch=slope_ang,
                    mat_idx=0,
                )
                kit.add_local_box(
                    bm,
                    r=r_hatch + 0.094 * n_r,
                    lat=lat_h,
                    z=z_surf + 0.094 * n_z,
                    dr=0.050,
                    dlat=0.34,
                    dz=0.034,
                    angle=a_phi,
                    pitch=slope_ang,
                    mat_idx=0,
                )
                pc0 = kit.local_to_world(r_hatch + 0.07 * n_r, lat_h, z_surf + 0.07 * n_z, a_phi)
                pc1 = kit.local_to_world(r_hatch + 0.118 * n_r, lat_h, z_surf + 0.118 * n_z, a_phi)
                kit.add_cylinder_pts(bm, pc0, pc1, 0.066, 0.056, segments=seg_rod, mat_idx=0)

        # Dark-steel recessed gunmetal-framed arch-crown vertical bulkhead facing outward (R=8.16..8.365, Z=3.30..4.015)
        # Offset 0.005 m from wedge_rings outer edge (8.36, +/-0.94, 4.02) so remove_doubles never welds shared edges.
        _add_recessed_bulkhead_panel(
            bm,
            r_back=8.16,
            r_front=8.365,
            r_recess=8.26,
            half_w=0.945,
            z0=3.30,
            z1=4.015,
            frame_w=0.09,
            angle=a_phi,
            frame_mat=2,
            back_mat=0,
        )
        # Prominent dark gunmetal X-brace diagonal ribs on outward face (NO yellow!)
        bx_bl = kit.local_to_world(8.34, -0.84, 3.36, a_phi)
        bx_tr = kit.local_to_world(8.34, 0.84, 3.96, a_phi)
        bx_tl = kit.local_to_world(8.34, -0.84, 3.96, a_phi)
        bx_br = kit.local_to_world(8.34, 0.84, 3.36, a_phi)
        kit.add_strut_beam(bm, bx_bl, bx_tr, 0.095, 0.085, mat_idx=2)
        kit.add_strut_beam(bm, bx_tl, bx_br, 0.095, 0.085, mat_idx=2)
        if is_hero:
            kit.add_local_box(
                bm,
                r=8.35,
                lat=0.0,
                z=3.66,
                dr=0.07,
                dlat=0.24,
                dz=0.18,
                angle=a_phi,
                mat_idx=2,
            )

        # -------------------------------------------------------------------
        # C. 14 prominently visible sunken triangular photo-etched steel lattice truss bays (mat_idx=1)
        # Spanning R=6.92..8.34, Z=3.92..4.51 right across the top shoulder wedges flanking every leg!
        # Strictly outside seven_arch_buttress_legs (+0.045 m margin along straight leg flank) & R <= 8.51 < 8.60.
        # -------------------------------------------------------------------
        a_leg_next = kit.theta_k((k + 1) % kit.N_LEGS)
        bay_defs = (
            (a_leg, +1.0, -1.0),
            (a_leg_next, -1.0, +1.0),
        )
        for leg_ang, leg_side, phi_side in bay_defs:
            # 4 top outer border corners (R=6.92..8.34, Z_top=3.92..4.51 <= 4.648)
            p_in_leg = kit.local_to_world(6.95, leg_side * (_leg_half_width(6.95) + 0.045), 4.51, leg_ang)
            p_out_leg = kit.local_to_world(8.32, leg_side * (_leg_half_width(8.32) + 0.045), 3.92, leg_ang)
            p_in_br = kit.local_to_world(6.92, phi_side * 0.80, 4.50, a_phi)
            p_out_br = kit.local_to_world(8.34, phi_side * 0.94, 3.92, a_phi)

            # Order corners CCW from +Z for the dark recessed bay tray (mat_idx=0)
            if leg_side > 0.0:
                tray_ccw = [p_in_leg, p_out_leg, p_out_br, p_in_br]
            else:
                tray_ccw = [p_in_br, p_out_br, p_out_leg, p_in_leg]

            top_in_ccw, _ = _add_sunken_bay_tray(
                bm,
                tray_ccw,
                wall_drop=0.26,
                recess_drop=0.20,
                inset_frac=0.14,
                mat_idx=0,
            )

            # Unpack inset corners back to semantic leg/bridge labels and drop 0.12 m into the sunken well
            # (so lattice bars sit cleanly recessed inside dark border walls, well above dark pan, & cleared by shock cylinder!)
            if leg_side > 0.0:
                q_il, q_ol, q_ob, q_ib = top_in_ccw
            else:
                q_ib, q_ob, q_ol, q_il = top_in_ccw
            z_drop = Vector((0.0, 0.0, -0.125))
            l_il = q_il + z_drop
            l_ol = q_ol + z_drop
            l_ob = q_ob + z_drop
            l_ib = q_ib + z_drop

            # Crisp crisscrossing diagonal metallic photo-etched lattice grate bars (mat_idx=1)
            kit.add_strut_beam(bm, l_il, l_ob, 0.072, 0.040, mat_idx=1)
            kit.add_strut_beam(bm, l_ol, l_ib, 0.072, 0.040, mat_idx=1)

            # Secondary crisscrossing diamond diagonals (forms crisp diamond photo-etched grate from above!)
            m_leg = l_il.lerp(l_ol, 0.50)
            m_br = l_ib.lerp(l_ob, 0.50)
            m_out = l_ol.lerp(l_ob, 0.50)
            m_in = l_il.lerp(l_ib, 0.50)
            kit.add_strut_beam(bm, m_leg, m_out, 0.060, 0.036, mat_idx=1)
            kit.add_strut_beam(bm, m_br, m_out, 0.060, 0.036, mat_idx=1)
            kit.add_strut_beam(bm, m_leg, m_br, 0.060, 0.036, mat_idx=1)

            if is_hero:
                # Full dense photo-etched diamond lattice mesh: upper diamond pair, center spine & 4 transverse ribs
                kit.add_strut_beam(bm, m_leg, m_in, 0.056, 0.036, mat_idx=1)
                kit.add_strut_beam(bm, m_br, m_in, 0.056, 0.036, mat_idx=1)
                kit.add_strut_beam(bm, m_in, m_out, 0.058, 0.038, mat_idx=1)
                for u in (0.22, 0.36, 0.68, 0.84):
                    pa = l_il.lerp(l_ol, u)
                    pb = l_ib.lerp(l_ob, u)
                    kit.add_strut_beam(bm, pa, pb, 0.050, 0.034, mat_idx=1)

    return kit.finalize_part(
        bm,
        part_spec=part_spec,
        section_id=section_id,
        collection=collection,
        materials=materials,
    )


# ---------------------------------------------------------------------------
# Part 6: leg_conveyor_spines
# ---------------------------------------------------------------------------


def _build_leg_conveyor_spines(
    part_spec: dict[str, Any],
    section_id: str,
    collection: Any,
    materials: dict[str, Any],
    detail: dict[str, Any],
) -> Any:
    """7 dorsal conveyor spines: upper-mid ochre ladder (R<=9.70), lower dark gunmetal V-chevrons & 49 pads."""
    bm = bmesh.new()
    is_hero = bool(detail.get("is_hero", False))

    # Material slots: 0=safety_ochre_yellow, 1=dark_chassis_steel, 2=armor_gunmetal
    # Leg dorsal channel floor is at spine_z(r) - 0.168 (|lat| <= 0.74).
    # Conveyor spine bottom is at spine_z(r) - 0.160 (EXACT 0.008 m mating gap!), top <= spine_z(r).
    upper_rs = [6.55, 7.35, 8.80, 9.40, 9.70]
    lower_rs = [9.70, 10.60, 11.85, 12.75]

    for k in range(kit.N_LEGS):
        a = kit.theta_k(k)

        # 1. Dark-steel recessed upper-mid conveyor ladder bed (R=6.55..9.70, |lat| <= 0.34)
        bed_rings: list[list[Vector]] = []
        for r in upper_rs:
            zs = kit.spine_z(r)
            zb = zs - 0.160
            zt = zs - 0.092
            bed_rings.append([
                kit.local_to_world(r, -0.34, zb, a),
                kit.local_to_world(r, 0.34, zb, a),
                kit.local_to_world(r, 0.34, zt, a),
                kit.local_to_world(r, -0.34, zt, a),
            ])
        kit.add_loft_quad_strip(bm, bed_rings, mat_idx=1)

        # 2. Twin crisp ochre-yellow guard rails STRICTLY on upper-mid ribbed ladder (R=6.55..9.70 only!)
        for side in (-1.0, 1.0):
            y_in = 0.35 * side
            y_out = 0.47 * side
            rail_rings: list[list[Vector]] = []
            for r in upper_rs:
                zs = kit.spine_z(r)
                zb = zs - 0.158
                zt = zs - 0.005
                pts = [
                    kit.local_to_world(r, y_in, zb, a),
                    kit.local_to_world(r, y_out, zb, a),
                    kit.local_to_world(r, y_out, zt, a),
                    kit.local_to_world(r, y_in, zt, a),
                ]
                if side < 0.0:
                    pts = [pts[1], pts[0], pts[3], pts[2]]
                rail_rings.append(pts)
            kit.add_loft_quad_strip(bm, rail_rings, mat_idx=0)

        # 3. Chunky segmented mechanical rib blocks down the upper-mid conveyor trough (R=6.68..9.56)
        # Split cleanly across the R=8.80 slope knee; top strictly <= spine_z(r) - 0.006 so beacons clear!
        if is_hero:
            rung_rs = [6.68, 6.93, 7.18, 7.43, 7.68, 7.93, 8.18, 8.43, 8.66, 8.96, 9.26, 9.54]
        else:
            rung_rs = [6.74, 7.12, 7.50, 7.88, 8.26, 8.62, 8.98, 9.48]
        for r_rung in rung_rs:
            pitch = math.radians(20.0 if r_rung <= 8.80 else 31.0)
            zs = kit.spine_z(r_rung)
            # Chunky gunmetal segmented mechanical rib block seated deeply in dark trough bed
            kit.add_local_box(
                bm,
                r=r_rung,
                lat=0.0,
                z=zs - 0.058,
                dr=0.160 if is_hero else 0.172,
                dlat=0.66,
                dz=0.076,
                angle=a,
                pitch=pitch,
                mat_idx=2,
            )
            if is_hero:
                # Twin dark-steel interlocking mechanical drive lugs atop each segmented rib block
                for side in (-1.0, 1.0):
                    kit.add_local_box(
                        bm,
                        r=r_rung,
                        lat=side * 0.165,
                        z=zs - 0.024,
                        dr=0.105,
                        dlat=0.22,
                        dz=0.030,
                        angle=a,
                        pitch=pitch,
                        mat_idx=1,
                    )
            else:
                # Central dark-steel mechanical clamp cleat atop each segmented rib block
                kit.add_local_box(
                    bm,
                    r=r_rung,
                    lat=0.0,
                    z=zs - 0.025,
                    dr=0.115,
                    dlat=0.28,
                    dz=0.030,
                    angle=a,
                    pitch=pitch,
                    mat_idx=1,
                )

        # 4. Lower half (R=9.70..12.75): ZERO ochre centerline plank!
        # Dark-chassis-steel recessed centerline indicator bay trough (|lat| <= 0.24)
        low_trough: list[list[Vector]] = []
        for r in lower_rs:
            zs = kit.spine_z(r)
            zb = zs - 0.160
            zt = zs - 0.088
            low_trough.append([
                kit.local_to_world(r, -0.24, zb, a),
                kit.local_to_world(r, 0.24, zb, a),
                kit.local_to_world(r, 0.24, zt, a),
                kit.local_to_world(r, -0.24, zt, a),
            ])
        kit.add_loft_quad_strip(bm, low_trough, mat_idx=1)

        # Twin dark weathered gunmetal longitudinal armor coaming curbs framing the recessed indicator bay
        for side in (-1.0, 1.0):
            y_in = 0.24 * side
            y_out = 0.36 * side
            curb_rings: list[list[Vector]] = []
            for r in lower_rs:
                zs = kit.spine_z(r)
                zb = zs - 0.158
                zt = zs - 0.016
                pts = [
                    kit.local_to_world(r, y_in, zb, a),
                    kit.local_to_world(r, y_out, zb, a),
                    kit.local_to_world(r, y_out, zt, a),
                    kit.local_to_world(r, y_in, zt, a),
                ]
                if side < 0.0:
                    pts = [pts[1], pts[0], pts[3], pts[2]]
                curb_rings.append(pts)
            kit.add_loft_quad_strip(bm, curb_rings, mat_idx=2)

        if is_hero:
            # Recessed dark-steel transverse stiffening baffles inside centerline indicator bay (skipping R=10.60 pad)
            for r_baf in (9.95, 10.28, 10.95, 11.40, 11.88, 12.35):
                pitch = math.radians(31.0)
                zs = kit.spine_z(r_baf)
                kit.add_local_box(
                    bm,
                    r=r_baf,
                    lat=0.0,
                    z=zs - 0.072,
                    dr=0.075,
                    dlat=0.44,
                    dz=0.040,
                    angle=a,
                    pitch=pitch,
                    mat_idx=2,
                )

        # 5. Beefed-up tall beveled dark weathered gunmetal V-chevron armor ribs framing the lower indicator bay
        # Strictly <= spine_z(r) - 0.002, >= spine_z(r) - 0.158, |lat| <= 0.725, R <= 12.82 < 12.85,
        # and carefully pocketed clear of R=9.40, R=10.60 & R=11.85 beacon pads!
        chev_rs = (
            [9.92, 10.30, 10.68, 11.06, 11.42, 12.16, 12.48]
            if is_hero
            else [9.96, 10.48, 11.00, 11.42, 12.36]
        )
        for r_c in chev_rs:
            for side in (-1.0, 1.0):
                r_in = r_c - 0.16
                r_out = r_c + 0.20
                y0 = side * 0.27
                y1 = side * 0.725
                bot_w = 0.115
                mid_w = 0.105
                top_w = 0.068
                if is_hero:
                    # 6-point crisp 2-tier chamfered armor chevron section (vertical shoulder + sharp 45-deg bevel crown)
                    ring_a = [
                        kit.local_to_world(r_in - bot_w, y0, kit.spine_z(r_in - bot_w) - 0.158, a),
                        kit.local_to_world(r_in + bot_w, y0, kit.spine_z(r_in + bot_w) - 0.158, a),
                        kit.local_to_world(r_in + mid_w, y0, kit.spine_z(r_in + mid_w) - 0.050, a),
                        kit.local_to_world(r_in + top_w, y0, kit.spine_z(r_in + top_w) - 0.002, a),
                        kit.local_to_world(r_in - top_w, y0, kit.spine_z(r_in - top_w) - 0.002, a),
                        kit.local_to_world(r_in - mid_w, y0, kit.spine_z(r_in - mid_w) - 0.050, a),
                    ]
                    ring_b = [
                        kit.local_to_world(r_out - bot_w, y1, kit.spine_z(r_out - bot_w) - 0.158, a),
                        kit.local_to_world(r_out + bot_w, y1, kit.spine_z(r_out + bot_w) - 0.158, a),
                        kit.local_to_world(r_out + mid_w, y1, kit.spine_z(r_out + mid_w) - 0.050, a),
                        kit.local_to_world(r_out + top_w, y1, kit.spine_z(r_out + top_w) - 0.002, a),
                        kit.local_to_world(r_out - top_w, y1, kit.spine_z(r_out - top_w) - 0.002, a),
                        kit.local_to_world(r_out - mid_w, y1, kit.spine_z(r_out - mid_w) - 0.050, a),
                    ]
                    if side < 0.0:
                        ring_a = [ring_a[1], ring_a[0], ring_a[5], ring_a[4], ring_a[3], ring_a[2]]
                        ring_b = [ring_b[1], ring_b[0], ring_b[5], ring_b[4], ring_b[3], ring_b[2]]
                else:
                    ring_a = [
                        kit.local_to_world(r_in - bot_w, y0, kit.spine_z(r_in - bot_w) - 0.158, a),
                        kit.local_to_world(r_in + bot_w, y0, kit.spine_z(r_in + bot_w) - 0.158, a),
                        kit.local_to_world(r_in + top_w, y0, kit.spine_z(r_in + top_w) - 0.002, a),
                        kit.local_to_world(r_in - top_w, y0, kit.spine_z(r_in - top_w) - 0.002, a),
                    ]
                    ring_b = [
                        kit.local_to_world(r_out - bot_w, y1, kit.spine_z(r_out - bot_w) - 0.158, a),
                        kit.local_to_world(r_out + bot_w, y1, kit.spine_z(r_out + bot_w) - 0.158, a),
                        kit.local_to_world(r_out + top_w, y1, kit.spine_z(r_out + top_w) - 0.002, a),
                        kit.local_to_world(r_out - top_w, y1, kit.spine_z(r_out - top_w) - 0.002, a),
                    ]
                    if side < 0.0:
                        ring_a = [ring_a[1], ring_a[0], ring_a[3], ring_a[2]]
                        ring_b = [ring_b[1], ring_b[0], ring_b[3], ring_b[2]]
                kit.add_loft_quad_strip(bm, [ring_a, ring_b], mat_idx=2)

        # 6. ALL 49 exact flat horizontal beacon mounting pads (7 per leg = 49 total)
        # Top face strictly at kit.spine_z(r_st) for iface_spine_to_lighting (+0.008 m gap)!
        beacon_stations = [
            (7.35, -0.55, 0.16, 0.18),
            (7.35, +0.55, 0.16, 0.18),
            (9.40, -0.52, 0.16, 0.18),
            (9.40, +0.52, 0.16, 0.18),
            (10.60, 0.00, 0.18, 0.22),
            (11.85, -0.58, 0.16, 0.18),
            (11.85, +0.58, 0.16, 0.18),
        ]
        for r_st, lat_st, dr_pad, dlat_pad in beacon_stations:
            zs = kit.spine_z(r_st)
            pad_h = 0.095
            kit.add_local_box(
                bm,
                r=r_st,
                lat=lat_st,
                z=zs - pad_h * 0.5,
                dr=dr_pad,
                dlat=dlat_pad,
                dz=pad_h,
                angle=a,
                mat_idx=1,
            )
            # Horizontal bracket strut anchoring lateral beacon pads back to guard rail / gunmetal curb
            if abs(lat_st) > 0.10:
                sgn = 1.0 if lat_st > 0.0 else -1.0
                lat_inner = sgn * (0.42 if r_st <= 9.70 else 0.30)
                lat_outer = lat_st
                kit.add_local_box(
                    bm,
                    r=r_st,
                    lat=0.5 * (lat_inner + lat_outer),
                    z=zs - 0.078,
                    dr=0.10,
                    dlat=abs(lat_outer - lat_inner),
                    dz=0.056,
                    angle=a,
                    mat_idx=2,
                )

    return kit.finalize_part(
        bm,
        part_spec=part_spec,
        section_id=section_id,
        collection=collection,
        materials=materials,
    )


# ---------------------------------------------------------------------------
# Section Entrypoint
# ---------------------------------------------------------------------------


def build_section(
    section: dict[str, Any],
    collection: Any,
    materials: dict[str, Any],
    interfaces: dict[str, Any],
    seed: int = 42,
    detail: dict[str, Any] | None = None,
) -> list[Any]:
    """Build all 6 watertight manifold Mesh Objects for Section 10 (10_foundation_skirt)."""
    _ = (interfaces, seed)
    detail_prof = detail if detail is not None else kit.get_detail_profile("standard")
    sec_id = section["id"]
    parts_by_id = {p["id"]: p for p in section.get("parts", [])}

    builders = [
        ("crater_perimeter_ring", _build_crater_perimeter_ring),
        ("central_core_pedestal", _build_central_core_pedestal),
        ("leg_anchor_footings", _build_leg_anchor_footings),
        ("seven_arch_buttress_legs", _build_seven_arch_buttress_legs),
        ("inter_leg_truss_webs", _build_inter_leg_truss_webs),
        ("leg_conveyor_spines", _build_leg_conveyor_spines),
    ]

    created: list[Any] = []
    for pid, fn in builders:
        if pid in parts_by_id:
            created.append(fn(parts_by_id[pid], sec_id, collection, materials, detail_prof))
    return created
