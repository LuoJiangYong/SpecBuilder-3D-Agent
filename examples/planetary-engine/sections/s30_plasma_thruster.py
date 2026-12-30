"""Section 30 — Plasma Thruster Crown, 7+7 Exoskeleton, 84-Nozzle Aerospike Matrix & Recessed Deflector.

Implements the 6 watertight closed-manifold Mesh Objects of `30_plasma_thruster`
for the Sulawesi 03 Equatorial Torque Engine (WE2-ENG012 / R02 & R04):
  1. thruster_outer_crown_wall   — Plenum floor, 14 crenellated bronze-steel blast panels w/ deep notches,
                                   bearing ledge, sharp exterior ribs & twin inner radiator louver boxes
  2. crown_exoskeleton_brackets  — Alternating 7 ochre ±14-deg open-lattice wing cages (theta_k) +
                                   7 brushed-silver splayed hydraulic A-frame buttresses (phi_k)
  3. seven_radial_divider_fins   — 7 wide concave parabolic aerospike dividers on theta_k w/ sage caps & gills
  4. aerospike_sector_clusters   — 7 elevated bright brushed-steel trapezoidal decks over dark open-truss
                                   undercarriages, 7 faceted silver apex wedge manifolds, 84 tiered conical
                                   sub-nozzles (dark ceramic / crimson ember), & recessed outer cobalt baffles
  5. central_ignition_core       — Deep dark-walled sunken pit w/ vertical cobalt stator baffles, 5 tilted
                                   brushed-silver concentric bullseye emitters, curved catwalk parapet,
                                   manifold housing, thick curved silver conduit & 7 lower capacitor drums
  6. vector_deflector_louvers    — Recessed rotary 7-sector torque-vector blast deflector ring (Z = 8.960..9.340)
"""

from __future__ import annotations

import math
from typing import Any

import bmesh  # type: ignore
from mathutils import Vector  # type: ignore

import kit

N = kit.N_LEGS  # 7
GAP = kit.GAP   # 0.008 m

# Shared crown radial profile & key Z datums
Z_FLOOR_BOT = 7.628
Z_FLOOR_TOP = 7.652
Z_INTERNAL_BASE = 7.660      # +0.008 m above plenum floor
Z_CROWN_STEP = 8.120         # transition from continuous lower ring to 14 crenellated panels
Z_NOTCH_DIVIDER = 8.880      # deepened 7 primary divider notches on theta_k
Z_LEDGE_BOT = 8.942
Z_LEDGE_TOP = 8.952          # iface_thruster_to_deflector owner face
Z_DEFLECTOR_BOT = 8.960      # +0.008 m above bearing ledge
Z_NOTCH_MIDBAY = 9.180       # deepened 7 mid-bay crenellation step-downs on phi_k
Z_DEFLECTOR_TOP = 9.340
Z_CROWN_TOP = 9.400

R_CROWN_BASE_OUT = 4.680
R_CROWN_STEP_OUT = 4.630
R_CROWN_TOP_OUT = 4.500
R_CROWN_WALL_IN = 4.252      # guarantees polygon apothem >= 4.240 > 4.220 (clear of 4.212 internal parts)


def _r_crown_outer(z: float) -> float:
    """Strict outer radial envelope of `thruster_outer_crown_wall` at height z."""
    if z <= Z_FLOOR_TOP:
        return R_CROWN_BASE_OUT
    if z <= Z_CROWN_STEP:
        t = (z - Z_FLOOR_TOP) / (Z_CROWN_STEP - Z_FLOOR_TOP)
        return R_CROWN_BASE_OUT + (R_CROWN_STEP_OUT - R_CROWN_BASE_OUT) * t
    t = min(1.0, max(0.0, (z - Z_CROWN_STEP) / (Z_CROWN_TOP - Z_CROWN_STEP)))
    return R_CROWN_STEP_OUT + (R_CROWN_TOP_OUT - R_CROWN_STEP_OUT) * t


def _add_polar_tapered_rib(
    bm: Any,
    *,
    angle: float,
    z0: float,
    z1: float,
    r_in0: float,
    r_out0: float,
    r_in1: float,
    r_out1: float,
    half_width: float,
    mat_idx: int = 0,
) -> None:
    """Add a closed watertight tapered vertical rib aligned with radial ray `angle`."""
    hw0 = half_width
    hw1 = half_width * 0.84
    # Clamp outer radial coords so corners never exceed r_out0 / r_out1
    ro0 = math.sqrt(max(r_in0 * r_in0 + 1e-4, r_out0 * r_out0 - hw0 * hw0))
    ro1 = math.sqrt(max(r_in1 * r_in1 + 1e-4, r_out1 * r_out1 - hw1 * hw1))
    ring0 = [
        kit.local_to_world(r_in0, -hw0, z0, angle),
        kit.local_to_world(ro0, -hw0, z0, angle),
        kit.local_to_world(ro0, hw0, z0, angle),
        kit.local_to_world(r_in0, hw0, z0, angle),
    ]
    ring1 = [
        kit.local_to_world(r_in1, -hw1, z1, angle),
        kit.local_to_world(ro1, -hw1, z1, angle),
        kit.local_to_world(ro1, hw1, z1, angle),
        kit.local_to_world(r_in1, hw1, z1, angle),
    ]
    kit.add_loft_quad_strip(bm, [ring0, ring1], mat_idx=mat_idx)


def _add_curved_beam(
    bm: Any,
    *,
    a0: float,
    a1: float,
    r_in: float,
    r_out: float,
    z0: float,
    z1: float,
    arc_segs: int,
    mat_idx: int = 0,
) -> None:
    """Convenience wrapper for a curved structural arc girder."""
    kit.add_sector_annulus(
        bm,
        r_in=r_in,
        r_out=r_out,
        z0=z0,
        z1=z1,
        a0=a0,
        a1=a1,
        arc_segs=arc_segs,
        mat_idx=mat_idx,
    )


def _add_deep_recessed_nozzle_cone(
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
    """Watertight chunky dark-ceramic truncated nozzle cone with deeply recessed ember floor.

    Outer frustum, thick top lip, AND deep inner bore wall all use `outer_mat` (dark ceramic)
    so the nozzle reads as a real 3D metallic rocket barrel; only the deeply recessed throat
    floor (22% height from base) emits `throat_mat` crimson glow.
    """
    cx, cy = center_xy
    r_top_in = max(0.022, r_top_out - wall_thick)
    r_throat_in = max(0.018, r_top_in * 0.66)
    z_throat = z0 + (z1 - z0) * 0.22

    b_out, t_out, t_in, m_in = [], [], [], []
    for i in range(segments):
        a = 2.0 * math.pi * i / segments
        ca, sa = math.cos(a), math.sin(a)
        b_out.append(bm.verts.new((cx + r_base_out * ca, cy + r_base_out * sa, z0)))
        t_out.append(bm.verts.new((cx + r_top_out * ca, cy + r_top_out * sa, z1)))
        t_in.append(bm.verts.new((cx + r_top_in * ca, cy + r_top_in * sa, z1)))
        m_in.append(bm.verts.new((cx + r_throat_in * ca, cy + r_throat_in * sa, z_throat)))

    for i in range(segments):
        j = (i + 1) % segments
        kit._new_face(bm, (b_out[i], b_out[j], t_out[j], t_out[i]), outer_mat)
        kit._new_face(bm, (t_out[i], t_out[j], t_in[j], t_in[i]), outer_mat)
        kit._new_face(bm, (t_in[i], t_in[j], m_in[j], m_in[i]), outer_mat)
    kit._new_face(bm, list(reversed(b_out)), outer_mat)
    kit._new_face(bm, list(m_in), throat_mat)


# ---------------------------------------------------------------------------
# Part 1: thruster_outer_crown_wall
# ---------------------------------------------------------------------------


def _build_thruster_outer_crown_wall(
    part_spec: dict[str, Any],
    section_id: str,
    collection: Any,
    materials: dict[str, Any],
    is_hero: bool,
) -> Any:
    """Materials: 0=crown_bronze_alloy, 1=scorched_nozzle_liner, 2=dark_chassis_steel."""
    bm = bmesh.new()
    seg_crown = 84 if is_hero else 42  # multiple of 14 -> vertices land on theta_k & phi_k
    panel_arc = 4 if is_hero else 2
    louver_arc = 2 if is_hero else 1

    # 1. Internal plenum floor disc (Z = 7.628..7.652, R = 0..4.680)
    kit.add_cylinder_pts(
        bm,
        (0.0, 0.0, Z_FLOOR_BOT),
        (0.0, 0.0, Z_FLOOR_TOP),
        R_CROWN_BASE_OUT,
        R_CROWN_BASE_OUT,
        segments=seg_crown,
        mat_idx=2,
    )

    # 2. Continuous lower crown base ring (Z = 7.650..8.120, R_in = 4.260, R_out = 4.678 -> 4.630)
    kit.add_ring_annulus(
        bm,
        r_in=4.260,
        r_out=4.678,
        z0=7.650,
        z1=Z_CROWN_STEP,
        segments=seg_crown,
        r_in_top=4.260,
        r_out_top=R_CROWN_STEP_OUT,
        mat_idx=0,
        inner_mat_idx=1,
    )

    # 3. Recessed continuous scorched inner blast liner up to divider notch datum (Z = 8.116..8.880)
    kit.add_ring_annulus(
        bm,
        r_in=R_CROWN_WALL_IN,
        r_out=4.340,
        z0=8.116,
        z1=Z_NOTCH_DIVIDER,
        segments=seg_crown,
        r_in_top=R_CROWN_WALL_IN,
        r_out_top=4.330,
        mat_idx=1,
        inner_mat_idx=1,
    )

    # 4. Internal rotary deflector bearing ledge (R = 4.050..4.268, Z = 8.942..8.952)
    kit.add_ring_annulus(
        bm,
        r_in=4.050,
        r_out=4.268,
        z0=Z_LEDGE_BOT,
        z1=Z_LEDGE_TOP,
        segments=seg_crown,
        mat_idx=2,
        inner_mat_idx=2,
    )

    # 5. 14 crenellated chamfered bronze-steel blast shield panels + 7 deep divider notches + 7 mid-bay step-downs
    half_notch_theta = math.radians(4.4)  # deep divider notch down to Z = 8.880
    half_notch_phi = math.radians(3.8)    # mid-bay crenellation step-down to Z = 9.180
    z_bevel = 9.260

    for k in range(N):
        tk = kit.theta_k(k)
        pk = kit.phi_k(k)
        tk_next = kit.theta_k(k + 1)

        # 5a. Deepened divider notch saddle wall on theta_k (Z = 8.118..8.880)
        kit.add_sector_annulus(
            bm,
            r_in=R_CROWN_WALL_IN,
            r_out=_r_crown_outer(Z_CROWN_STEP) - 0.036,
            z0=8.118,
            z1=Z_NOTCH_DIVIDER,
            a0=tk - half_notch_theta,
            a1=tk + half_notch_theta,
            arc_segs=2 if is_hero else 1,
            r_in_top=R_CROWN_WALL_IN,
            r_out_top=_r_crown_outer(Z_NOTCH_DIVIDER) - 0.036,
            mat_idx=0,
            inner_mat_idx=1,
        )

        # 5b. Deepened mid-bay crenellation step-down panel on phi_k (Z = 8.118..9.180)
        kit.add_sector_annulus(
            bm,
            r_in=R_CROWN_WALL_IN,
            r_out=_r_crown_outer(Z_CROWN_STEP) - 0.036,
            z0=8.118,
            z1=Z_NOTCH_MIDBAY,
            a0=pk - half_notch_phi,
            a1=pk + half_notch_phi,
            arc_segs=2 if is_hero else 1,
            r_in_top=R_CROWN_WALL_IN + 0.012,
            r_out_top=_r_crown_outer(Z_NOTCH_MIDBAY) - 0.038,
            mat_idx=0,
            inner_mat_idx=1,
        )

        # 5c. Twin tall crenellated blast shield merlon panels per sector (Z = 8.118..9.400)
        panel_spans = (
            (tk + half_notch_theta, pk - half_notch_phi),
            (pk + half_notch_phi, tk_next - half_notch_theta),
        )
        for a0, a1 in panel_spans:
            r_out_bot = _r_crown_outer(Z_CROWN_STEP) - 0.040
            r_out_bev = _r_crown_outer(z_bevel) - 0.036
            kit.add_sector_annulus(
                bm,
                r_in=R_CROWN_WALL_IN,
                r_out=r_out_bot,
                z0=8.118,
                z1=z_bevel,
                a0=a0,
                a1=a1,
                arc_segs=panel_arc,
                r_in_top=R_CROWN_WALL_IN,
                r_out_top=r_out_bev,
                mat_idx=0,
                inner_mat_idx=1,
            )
            # Chamfered battlement crown cap (Z = 9.258..9.400)
            r_out_top = _r_crown_outer(Z_CROWN_TOP) - 0.042
            kit.add_sector_annulus(
                bm,
                r_in=R_CROWN_WALL_IN,
                r_out=r_out_bev,
                z0=z_bevel - 0.002,
                z1=Z_CROWN_TOP,
                a0=a0 + math.radians(0.45),
                a1=a1 - math.radians(0.45),
                arc_segs=panel_arc,
                r_in_top=R_CROWN_WALL_IN + 0.020,
                r_out_top=r_out_top,
                mat_idx=0,
                inner_mat_idx=1,
            )

            # Sharp exterior vertical stiffening flange ribs (5 std / 8 hero per panel)
            rib_fracs = (
                (0.08, 0.20, 0.32, 0.44, 0.56, 0.68, 0.80, 0.92)
                if is_hero
                else (0.10, 0.30, 0.50, 0.70, 0.90)
            )
            for frac in rib_fracs:
                ar = a0 + (a1 - a0) * frac
                _add_polar_tapered_rib(
                    bm,
                    angle=ar,
                    z0=8.132,
                    z1=9.250,
                    r_in0=r_out_bot - 0.018,
                    r_out0=_r_crown_outer(8.132) - 0.002,
                    r_in1=r_out_bev - 0.018,
                    r_out1=_r_crown_outer(9.250) - 0.002,
                    half_width=0.022 if is_hero else 0.026,
                    mat_idx=2,
                )

            if is_hero:
                # Armored dark-steel parapet cap trim rail along each merlon crest (Z = 9.364..9.398)
                kit.add_sector_annulus(
                    bm,
                    r_in=R_CROWN_WALL_IN + 0.024,
                    r_out=r_out_top + 0.008,
                    z0=9.364,
                    z1=9.398,
                    a0=a0 + math.radians(0.60),
                    a1=a1 - math.radians(0.60),
                    arc_segs=panel_arc,
                    mat_idx=2,
                )
                # Horizontal armor belt trims + bolt bosses on each blast panel
                for zb, dz in ((8.52, 0.052), (8.94, 0.052)):
                    rb = _r_crown_outer(zb + dz) - 0.005
                    kit.add_sector_annulus(
                        bm,
                        r_in=rb - 0.042,
                        r_out=rb,
                        z0=zb,
                        z1=zb + dz,
                        a0=a0 + math.radians(0.35),
                        a1=a1 - math.radians(0.35),
                        arc_segs=panel_arc,
                        mat_idx=2,
                    )
                    for b_frac in (0.16, 0.38, 0.62, 0.84):
                        ab = a0 + (a1 - a0) * b_frac
                        p_in = kit.local_to_world(rb - 0.012, 0.0, zb + dz * 0.5, ab)
                        p_out = kit.local_to_world(rb + 0.003, 0.0, zb + dz * 0.5, ab)
                        kit.add_cylinder_pts(bm, p_in, p_out, 0.016, 0.013, segments=6, mat_idx=0)
                # Lower base ring vertical stiffening ribs below the panel
                for frac_lo in (0.28, 0.72):
                    am = a0 + (a1 - a0) * frac_lo
                    _add_polar_tapered_rib(
                        bm,
                        angle=am,
                        z0=7.670,
                        z1=8.105,
                        r_in0=4.620,
                        r_out0=_r_crown_outer(7.670) - 0.002,
                        r_in1=4.580,
                        r_out1=_r_crown_outer(8.105) - 0.002,
                        half_width=0.036,
                        mat_idx=2,
                    )

        # 6. Recessed twin horizontally-slatted dark metallic radiator louver boxes per sector
        # Strictly outside R = 4.220 and Z <= 8.412 (exact 0.008 m standoff below crown_cooling_louver_ring Z=8.420!)
        box_centers_deg = (-10.5, 10.5)
        box_half_deg = 5.4
        z_box_bot = 7.780
        z_box_top = 8.412
        slat_zs = (
            (7.83, 7.93, 8.03, 8.13, 8.23, 8.33)
            if is_hero
            else (7.85, 8.02, 8.19, 8.35)
        )
        for c_deg in box_centers_deg:
            ba0 = pk + math.radians(c_deg - box_half_deg)
            ba1 = pk + math.radians(c_deg + box_half_deg)
            jamb_w = math.radians(0.75)

            # Vertical dark framing jamb rails flanking the louver box
            for ja0, ja1 in ((ba0, ba0 + jamb_w), (ba1 - jamb_w, ba1)):
                kit.add_sector_annulus(
                    bm,
                    r_in=4.242,
                    r_out=4.290,
                    z0=z_box_bot,
                    z1=z_box_top,
                    a0=ja0,
                    a1=ja1,
                    arc_segs=1,
                    mat_idx=2,
                    inner_mat_idx=2,
                )

            if is_hero:
                # Top & bottom recessed box header/sill frames
                for zf0, zf1 in ((z_box_bot, z_box_bot + 0.036), (z_box_top - 0.036, z_box_top)):
                    kit.add_sector_annulus(
                        bm,
                        r_in=4.244,
                        r_out=4.290,
                        z0=zf0,
                        z1=zf1,
                        a0=ba0 + jamb_w * 0.5,
                        a1=ba1 - jamb_w * 0.5,
                        arc_segs=louver_arc,
                        mat_idx=2,
                        inner_mat_idx=2,
                    )

            # Horizontally-slatted dark metallic louver vanes (pitched outward toward blast wall)
            for zs in slat_zs:
                kit.add_sector_annulus(
                    bm,
                    r_in=4.246,
                    r_out=4.288,
                    z0=zs,
                    z1=zs + 0.044,
                    a0=ba0 + jamb_w * 0.6,
                    a1=ba1 - jamb_w * 0.6,
                    arc_segs=louver_arc,
                    r_in_top=4.258,
                    r_out_top=4.288,
                    mat_idx=2,
                    inner_mat_idx=1,
                )

    return kit.finalize_part(
        bm,
        part_spec=part_spec,
        section_id=section_id,
        collection=collection,
        materials=materials,
    )


# ---------------------------------------------------------------------------
# Part 2: crown_exoskeleton_brackets
# ---------------------------------------------------------------------------


def _build_crown_exoskeleton_brackets(
    part_spec: dict[str, Any],
    section_id: str,
    collection: Any,
    materials: dict[str, Any],
    is_hero: bool,
) -> Any:
    """Materials: 0=safety_ochre_yellow, 1=hydraulic_titanium, 2=crown_bronze_alloy, 3=dark_chassis_steel."""
    bm = bmesh.new()
    seg_cyl = 14 if is_hero else 8
    wing_arc = 10 if is_hero else 4

    def r_exo_min(z: float) -> float:
        return _r_crown_outer(z) + GAP

    for k in range(N):
        # ==================================================================
        # A. 7 Ochre-Yellow 3D Sculpted Open-Lattice Wing Cages on theta_k
        # ==================================================================
        tk = kit.theta_k(k)

        # 1. Compact dark base anchor shoe strictly at Z = 7.632..7.742, R <= 5.045
        kit.add_local_box(
            bm,
            r=4.864,
            lat=0.0,
            z=7.687,
            dr=0.348,       # 4.690 .. 5.038 (strictly > r_exo_min(7.632)=4.688)
            dlat=0.520,     # corner R = hypot(5.038, 0.260) = 5.045 <= 5.100
            dz=0.110,       # 7.632 .. 7.742
            angle=tk,
            mat_idx=3,
        )

        # 2. Slender sloped central divider stanchion (twin open ochre frame posts + cross-ties)
        for side in (-1.0, 1.0):
            p_b = kit.local_to_world(4.925, side * 0.170, 7.736, tk)
            p_t = kit.local_to_world(4.695, side * 0.115, 9.090, tk)
            kit.add_strut_beam(bm, p_b, p_t, 0.068, 0.078, mat_idx=0)

            # Slender cantilevered diagonal knee brace from stanchion foot out to lower wing truss node
            p_knee0 = kit.local_to_world(4.920, side * 0.180, 7.748, tk)
            p_knee1 = kit.local_to_world(r_exo_min(8.19) + 0.095, 0.0, 8.190, tk + side * math.radians(7.8))
            kit.add_strut_beam(bm, p_knee0, p_knee1, 0.056, 0.062, mat_idx=0)

        # Central stanchion horizontal cross-ties & slender arched ochre crown head saddle
        for z_tie, dlat_tie in ((8.195, 0.340), (8.835, 0.280)):
            kit.add_local_box(
                bm,
                r=r_exo_min(z_tie) + 0.105,
                lat=0.0,
                z=z_tie,
                dr=0.088,
                dlat=dlat_tie,
                dz=0.062,
                angle=tk,
                mat_idx=0,
            )
        kit.add_local_box(
            bm,
            r=4.685,
            lat=0.0,
            z=9.105,
            dr=0.195,       # 4.5875 .. 4.7825 (> r_exo_min(9.055)=4.542)
            dlat=0.340,
            dz=0.095,       # 9.0575 .. 9.1525
            angle=tk,
            mat_idx=0,
        )
        kit.add_local_box(
            bm,
            r=4.690,
            lat=0.0,
            z=9.160,
            dr=0.155,
            dlat=0.280,
            dz=0.036,       # top 9.178 <= 9.180
            angle=tk,
            mat_idx=2,
        )

        # 3. Wide-spanning (±14.0 deg) slender curved tangential upper & lower inner wing rails
        wing_half_deg = 14.0
        a_w0 = tk - math.radians(wing_half_deg)
        a_w1 = tk + math.radians(wing_half_deg)
        z_rail_lo, dz_rail_lo = 8.160, 0.066
        z_rail_hi, dz_rail_hi = 8.800, 0.066
        r_lo_in = r_exo_min(z_rail_lo) + 0.032
        r_lo_out = r_lo_in + 0.118
        r_hi_in = r_exo_min(z_rail_hi) + 0.032
        r_hi_out = r_hi_in + 0.118

        _add_curved_beam(
            bm,
            a0=a_w0,
            a1=a_w1,
            r_in=r_lo_in,
            r_out=r_lo_out,
            z0=z_rail_lo,
            z1=z_rail_lo + dz_rail_lo,
            arc_segs=wing_arc,
            mat_idx=0,
        )
        _add_curved_beam(
            bm,
            a0=a_w0,
            a1=a_w1,
            r_in=r_hi_in,
            r_out=r_hi_out,
            z0=z_rail_hi,
            z1=z_rail_hi + dz_rail_hi,
            arc_segs=wing_arc,
            mat_idx=0,
        )

        # 4. Multi-bay open-lattice vertical web stanchions & fine diagonal Warren/X truss struts
        r_lo_mid = 0.5 * (r_lo_in + r_lo_out)
        r_hi_mid = 0.5 * (r_hi_in + r_hi_out)
        bay_nodes = (2.6, 5.5, 8.4, 11.2, 13.8) if is_hero else (3.4, 8.6, 13.8)

        # 5. Sculpted 3D outward-curved bow-chord exoskeleton arch + diagonal depth struts + collar hydraulic braces
        # Central 3D outward-projecting bow apex at R = 5.015, Z = 8.560 (strictly <= 5.100!)
        p_bow_apex = kit.local_to_world(5.015, 0.0, 8.560, tk)
        p_foot_ctr = kit.local_to_world(4.990, 0.0, 7.736, tk)
        p_head_ctr = kit.local_to_world(4.745, 0.0, 9.095, tk)
        kit.add_strut_beam(bm, p_foot_ctr, p_bow_apex, 0.068, 0.072, mat_idx=0)
        kit.add_strut_beam(bm, p_bow_apex, p_head_ctr, 0.062, 0.066, mat_idx=0)

        if is_hero:
            # Twin lateral 3D curved spine ribs flanking the central bow apex
            for side in (-1.0, 1.0):
                p_sb = kit.local_to_world(4.975, side * 0.145, 7.740, tk)
                p_sm = kit.local_to_world(5.000, side * 0.125, 8.555, tk)
                p_st = kit.local_to_world(4.740, side * 0.100, 9.085, tk)
                kit.add_strut_beam(bm, p_sb, p_sm, 0.036, 0.042, mat_idx=3)
                kit.add_strut_beam(bm, p_sm, p_st, 0.034, 0.040, mat_idx=3)

        bow_profile = (
            ((0.0, 5.015, 8.560), (4.6, 4.975, 8.540), (9.4, 4.900, 8.495), (13.8, 4.785, 8.440))
            if is_hero
            else ((0.0, 5.015, 8.560), (7.6, 4.925, 8.510), (13.8, 4.785, 8.440))
        )

        for side in (-1.0, 1.0):
            # Vertical open-lattice web posts connecting lower and upper inner wing rails
            for nd in bay_nodes:
                ang = tk + side * math.radians(nd)
                p0 = kit.local_to_world(r_lo_mid, 0.0, z_rail_lo + dz_rail_lo * 0.5, ang)
                p1 = kit.local_to_world(r_hi_mid, 0.0, z_rail_hi + dz_rail_hi * 0.5, ang)
                kit.add_strut_beam(
                    bm,
                    p0,
                    p1,
                    0.044 if nd < 13.0 else 0.056,
                    0.052 if nd < 13.0 else 0.068,
                    mat_idx=0 if nd < 13.0 else 2,
                )

            # Diagonal open-lattice truss web struts spanning every wing bay
            chain = (2.0,) + bay_nodes
            for bi in range(len(chain) - 1):
                d_a = chain[bi]
                d_b = chain[bi + 1]
                ang_a = tk + side * math.radians(d_a)
                ang_b = tk + side * math.radians(d_b)
                if bi % 2 == 0:
                    p0 = kit.local_to_world(r_lo_mid, 0.0, z_rail_lo + dz_rail_lo * 0.5, ang_a)
                    p1 = kit.local_to_world(r_hi_mid, 0.0, z_rail_hi + dz_rail_hi * 0.5, ang_b)
                else:
                    p0 = kit.local_to_world(r_hi_mid, 0.0, z_rail_hi + dz_rail_hi * 0.5, ang_a)
                    p1 = kit.local_to_world(r_lo_mid, 0.0, z_rail_lo + dz_rail_lo * 0.5, ang_b)
                kit.add_strut_beam(bm, p0, p1, 0.036, 0.042, mat_idx=0)

                if is_hero:
                    # Secondary counter-diagonal dark steel cross-wire for crisp X-lattice depth
                    if bi % 2 == 0:
                        q0 = kit.local_to_world(r_hi_mid, 0.0, z_rail_hi + dz_rail_hi * 0.5, ang_a)
                        q1 = kit.local_to_world(r_lo_mid, 0.0, z_rail_lo + dz_rail_lo * 0.5, ang_b)
                    else:
                        q0 = kit.local_to_world(r_lo_mid, 0.0, z_rail_lo + dz_rail_lo * 0.5, ang_a)
                        q1 = kit.local_to_world(r_hi_mid, 0.0, z_rail_hi + dz_rail_hi * 0.5, ang_b)
                    kit.add_strut_beam(bm, q0, q1, 0.026, 0.030, mat_idx=3)

            # 3D outward-curved ochre bow-chord arch segments + 3D diagonal depth-truss ties
            bow_pts = [
                kit.local_to_world(rb, 0.0, zb, tk + side * math.radians(db))
                for db, rb, zb in bow_profile
            ]
            for bi in range(len(bow_pts) - 1):
                kit.add_strut_beam(bm, bow_pts[bi], bow_pts[bi + 1], 0.056, 0.062, mat_idx=0)

            # Outward-angled 3D diagonal depth struts triangulating outer bow chord to upper & lower inner rails
            depth_nodes = (1, 2, 3) if is_hero else (1,)
            for idx in depth_nodes:
                db, _, _ = bow_profile[idx]
                ang_b = tk + side * math.radians(db)
                p_in_lo = kit.local_to_world(r_lo_mid, 0.0, z_rail_lo + dz_rail_lo * 0.5, ang_b)
                p_in_hi = kit.local_to_world(r_hi_mid, 0.0, z_rail_hi + dz_rail_hi * 0.5, ang_b)
                kit.add_strut_beam(bm, bow_pts[idx], p_in_lo, 0.040, 0.044, mat_idx=0)
                kit.add_strut_beam(bm, bow_pts[idx], p_in_hi, 0.040, 0.044, mat_idx=0)
                if is_hero and idx < len(bow_pts) - 1:
                    # 3D skewed diagonal space-frame strut linking adjacent bow node to next inner rail bay
                    db_next = bow_profile[idx + 1][0]
                    p_next_lo = kit.local_to_world(
                        r_lo_mid, 0.0, z_rail_lo + dz_rail_lo * 0.5, tk + side * math.radians(db_next)
                    )
                    kit.add_strut_beam(bm, bow_pts[idx], p_next_lo, 0.030, 0.034, mat_idx=3)

            # Collar-anchoring hydraulic brace assembly on reactor terrace (tk ± 10.6 deg, Z = 7.632..8.50)
            ang_col = tk + side * math.radians(10.6)
            kit.add_local_box(
                bm,
                r=4.875,
                lat=0.0,
                z=7.680,
                dr=0.250,       # 4.750 .. 5.000 (strictly > r_exo_min(7.632)=4.688, corner R=5.001 <= 5.100)
                dlat=0.200,
                dz=0.096,       # Z = 7.632 .. 7.728
                angle=ang_col,
                mat_idx=3,
            )
            p_hyd0 = kit.local_to_world(4.920, 0.0, 7.722, ang_col)
            p_hyd1 = bow_pts[2] if is_hero else bow_pts[1]
            if is_hero:
                p_hydm = p_hyd0.lerp(p_hyd1, 0.56)
                # Dark-steel lower hydraulic barrel + brushed-silver gland + chrome piston rod
                kit.add_cylinder_pts(bm, p_hyd0, p_hydm, 0.048, 0.046, segments=10, mat_idx=3)
                kit.add_cylinder_pts(
                    bm,
                    p_hyd0.lerp(p_hyd1, 0.50),
                    p_hyd0.lerp(p_hyd1, 0.60),
                    0.060,
                    0.060,
                    segments=10,
                    mat_idx=1,
                )
                kit.add_cylinder_pts(bm, p_hydm, p_hyd1, 0.030, 0.028, segments=10, mat_idx=1)
                # Secondary ochre stabilization strut tying collar foot to outer lower wing tip
                p_tip_lo = kit.local_to_world(
                    r_lo_mid, 0.0, z_rail_lo + dz_rail_lo * 0.5, tk + side * math.radians(13.8)
                )
                kit.add_strut_beam(bm, p_hyd0, p_tip_lo, 0.038, 0.042, mat_idx=0)
                # Upper diagonal tension strut from wing outer mid-node to central saddle
                p_u0 = kit.local_to_world(r_hi_mid, 0.0, z_rail_hi + dz_rail_hi * 0.5, tk + side * math.radians(5.5))
                p_u1 = kit.local_to_world(4.715, side * 0.145, 9.095, tk)
                kit.add_strut_beam(bm, p_u0, p_u1, 0.034, 0.040, mat_idx=0)
            else:
                kit.add_strut_beam(bm, p_hyd0, p_hyd1, 0.056, 0.056, mat_idx=1)

        # ==================================================================
        # B. 7 Crisp Open Splayed Brushed-Silver Hydraulic A-Frames on phi_k
        # ==================================================================
        pk = kit.phi_k(k)

        # 1. Dark base mounting plinth (Z = 7.632..7.742, R = 4.690..5.020)
        kit.add_local_box(
            bm,
            r=4.855,
            lat=0.0,
            z=7.687,
            dr=0.330,       # 4.690 .. 5.020
            dlat=0.800,     # corner R = hypot(5.020, 0.400) = 5.036 <= 5.100
            dz=0.110,       # 7.632 .. 7.742
            angle=pk,
            mat_idx=3,
        )

        # 2. Slender twin splayed angled brushed-silver A-frame legs (open interior!)
        for side in (-1.0, 1.0):
            p_leg0 = kit.local_to_world(4.920, side * 0.355, 7.736, pk)
            p_leg1 = kit.local_to_world(4.685, side * 0.115, 9.065, pk)
            kit.add_strut_beam(bm, p_leg0, p_leg1, 0.082, 0.095, mat_idx=1)

            if is_hero:
                # Base clevis anchor bracket & mid-leg flange gusset
                kit.add_local_box(
                    bm,
                    r=4.920,
                    lat=side * 0.355,
                    z=7.768,
                    dr=0.125,
                    dlat=0.115,
                    dz=0.068,
                    angle=pk,
                    mat_idx=3,
                )
                p_mid_leg = p_leg0.lerp(p_leg1, 0.52)
                p_mid_c = kit.local_to_world(4.790, side * 0.065, p_mid_leg.z, pk)
                kit.add_strut_beam(bm, p_mid_leg, p_mid_c, 0.036, 0.042, mat_idx=3)

        # 3. Horizontal open-frame cross-braces spanning between the twin splayed A-frame legs
        brace_specs = ((8.06, 0.580), (8.46, 0.440), (8.82, 0.320)) if is_hero else ((8.16, 0.540), (8.66, 0.370))
        for zb, dlat_b in brace_specs:
            t_b = (zb - 7.736) / (9.065 - 7.736)
            r_b = 4.920 + (4.685 - 4.920) * t_b
            kit.add_local_box(
                bm,
                r=r_b,
                lat=0.0,
                z=zb,
                dr=0.064,
                dlat=dlat_b,
                dz=0.052,
                angle=pk,
                mat_idx=1,
            )

        # 4. Recessed central vertical hydraulic actuator piston inside the open A-frame
        p_act0 = kit.local_to_world(4.845, 0.0, 7.736, pk)
        p_actm = kit.local_to_world(4.750, 0.0, 8.450, pk)
        p_act1 = kit.local_to_world(4.665, 0.0, 9.040, pk)
        # Lower dark-steel hydraulic cylinder barrel
        kit.add_cylinder_pts(bm, p_act0, p_actm, 0.064, 0.062, segments=seg_cyl, mat_idx=3)
        # Mid hydraulic seal gland collar
        kit.add_cylinder_pts(bm, p_act0.lerp(p_actm, 0.88), p_act0.lerp(p_actm, 1.04), 0.078, 0.078, segments=seg_cyl, mat_idx=1)
        # Upper bright brushed-silver chrome piston rod
        kit.add_cylinder_pts(bm, p_actm, p_act1, 0.040, 0.038, segments=seg_cyl, mat_idx=1)

        if is_hero:
            # Twin lateral hydraulic bypass lines flanking the central actuator
            for side in (-1.0, 1.0):
                kit.add_cylinder_pts(
                    bm,
                    kit.local_to_world(4.825, side * 0.088, 7.745, pk),
                    kit.local_to_world(4.715, side * 0.072, 8.680, pk),
                    0.016,
                    0.016,
                    segments=8,
                    mat_idx=1,
                )

        # 5. Upper brushed-silver clamping saddle gripping the mid-bay crenellation seam (Z = 8.98..9.15)
        r_sad_in = r_exo_min(8.980) + 0.016
        _add_curved_beam(
            bm,
            a0=pk - math.radians(3.9),
            a1=pk + math.radians(3.9),
            r_in=r_sad_in,
            r_out=r_sad_in + 0.210,
            z0=8.980,
            z1=9.146,
            arc_segs=3 if is_hero else 2,
            mat_idx=1,
        )
        kit.add_local_box(
            bm,
            r=r_sad_in + 0.105,
            lat=0.0,
            z=9.160,
            dr=0.160,
            dlat=0.330,
            dz=0.036,       # top 9.178 <= 9.180
            angle=pk,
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
# Part 3: seven_radial_divider_fins
# ---------------------------------------------------------------------------


def _divider_half_width(r: float, z: float) -> float:
    """Concave parabolic half-width |lat|(r, z) of the radial divider walls.

    Narrow crest |lat| = 0.11 m at Z = 8.900; flares concavely outward to
    min(0.46 m, r * tan(10.5 deg)) at Z = 7.660, maintaining strict zero
    overlap with `aerospike_sector_clusters`.
    """
    u = min(1.0, max(0.0, (z - Z_INTERNAL_BASE) / (8.900 - Z_INTERNAL_BASE)))
    w_top = min(0.110, r * math.tan(math.radians(6.5)))
    w_bot = min(0.460, r * math.tan(math.radians(10.5)))
    flare = (1.0 - u) ** 2.4
    return w_top + (w_bot - w_top) * flare


def _build_seven_radial_divider_fins(
    part_spec: dict[str, Any],
    section_id: str,
    collection: Any,
    materials: dict[str, Any],
    is_hero: bool,
) -> Any:
    """Materials: 0=scorched_nozzle_liner, 1=sage_divider_cap, 2=hydraulic_titanium."""
    bm = bmesh.new()
    r_max_bound = 4.210  # strictly <= 4.212 bound & clear of wall apothem >= 4.240

    r_stations = (
        [0.914, 1.18, 1.55, 2.05, 2.60, 3.15, 3.68, 4.208]
        if is_hero
        else [0.914, 1.38, 2.20, 3.18, 4.208]
    )
    z_levels = (
        [7.660, 7.77, 7.93, 8.15, 8.40, 8.66, 8.900]
        if is_hero
        else [7.660, 7.82, 8.08, 8.46, 8.900]
    )

    for k in range(N):
        tk = kit.theta_k(k)

        # 1. Double-sided concave parabolic aerospike divider wall (lofted closed manifold)
        rings: list[list[Vector]] = []
        for r_st in r_stations:
            pts_pos: list[Vector] = []
            pts_neg: list[Vector] = []
            for z_lv in z_levels:
                hw = _divider_half_width(r_st, z_lv)
                r_clamped = min(r_st, math.sqrt(max(0.1, r_max_bound * r_max_bound - hw * hw)))
                pts_pos.append(kit.local_to_world(r_clamped, hw, z_lv, tk))
                pts_neg.append(kit.local_to_world(r_clamped, -hw, z_lv, tk))
            ring = pts_neg + list(reversed(pts_pos))
            rings.append(ring)
        kit.add_loft_quad_strip(bm, rings, mat_idx=0)

        # 2. Crisp sage-olive (`mat_idx=1`) segmented armored top ridge cap (Z = 8.888..8.940)
        cap_segs = 8 if is_hero else 5
        r_cap_start = 1.140
        r_cap_end = 4.198
        for si in range(cap_segs):
            ra = r_cap_start + (r_cap_end - r_cap_start) * (si / cap_segs) + 0.008
            rb = r_cap_start + (r_cap_end - r_cap_start) * ((si + 1) / cap_segs) - 0.008
            if rb <= ra + 0.02:
                continue
            z_top_cap = 8.934 if rb > 4.02 else 8.940
            hw_b = 0.132
            hw_t = 0.106
            rb_clamped = min(rb, math.sqrt(max(0.1, r_max_bound * r_max_bound - hw_b * hw_b)))
            r0 = [
                kit.local_to_world(ra, -hw_b, 8.888, tk),
                kit.local_to_world(ra, -hw_t, z_top_cap, tk),
                kit.local_to_world(ra, hw_t, z_top_cap, tk),
                kit.local_to_world(ra, hw_b, 8.888, tk),
            ]
            r1 = [
                kit.local_to_world(rb_clamped, -hw_b, 8.888, tk),
                kit.local_to_world(rb_clamped, -hw_t, z_top_cap, tk),
                kit.local_to_world(rb_clamped, hw_t, z_top_cap, tk),
                kit.local_to_world(rb_clamped, hw_b, 8.888, tk),
            ]
            kit.add_loft_quad_strip(bm, [r0, r1], mat_idx=1)

        # 3. Inner nose cap fairing bridging core rim to ridge cap (R = 0.912..1.140)
        apex_r0 = [
            kit.local_to_world(0.912, -0.092, 8.580, tk),
            kit.local_to_world(0.912, -0.074, 8.936, tk),
            kit.local_to_world(0.912, 0.074, 8.936, tk),
            kit.local_to_world(0.912, 0.092, 8.580, tk),
        ]
        apex_r1 = [
            kit.local_to_world(1.140, -0.126, 8.520, tk),
            kit.local_to_world(1.140, -0.104, 8.938, tk),
            kit.local_to_world(1.140, 0.104, 8.938, tk),
            kit.local_to_world(1.140, 0.126, 8.520, tk),
        ]
        kit.add_loft_quad_strip(bm, [apex_r0, apex_r1], mat_idx=1)

        # 4. Crisp proud brushed-titanium (`mat_idx=2`) repeating basal cooling gill louvers along both concave roots
        # Hug the parabolic contour via 2-segment curved fins (+0.016 m proud from Z = 7.80..8.42) so they read
        # brightly in 3/4 close-up (view_05) while staying strictly clear of raised phi_k steel decks in BOTH tiers!
        n_gills = 14 if is_hero else 5
        for gi in range(n_gills):
            r_g = 1.38 + (3.94 - 1.38) * (gi / max(1, n_gills - 1))
            hw_lo = _divider_half_width(r_g, 7.80) + 0.014
            hw_mid = _divider_half_width(r_g, 8.12) + 0.016
            hw_hi = _divider_half_width(r_g, 8.42) + 0.018
            for side in (-1.0, 1.0):
                p0 = kit.local_to_world(r_g, side * hw_lo, 7.800, tk)
                p1 = kit.local_to_world(r_g, side * hw_mid, 8.120, tk)
                p2 = kit.local_to_world(r_g, side * hw_hi, 8.420, tk)
                w_g = 0.054 if is_hero else 0.060
                d_g = 0.044 if is_hero else 0.046
                # 3-ring watertight curved metallic louver fin hugging the concave parabolic root
                v0 = p1 - p0
                v1 = p2 - p1
                radial_dir = Vector((math.cos(tk), math.sin(tk), 0.0)) * (w_g * 0.5)
                n0 = radial_dir.cross(v0).normalized() * (d_g * 0.5)
                n1 = radial_dir.cross((v0.normalized() + v1.normalized())).normalized() * (d_g * 0.5)
                n2 = radial_dir.cross(v1).normalized() * (d_g * 0.5)
                if side < 0.0:
                    n0, n1, n2 = -n0, -n1, -n2
                ring0 = [p0 - radial_dir - n0, p0 + radial_dir - n0, p0 + radial_dir + n0, p0 - radial_dir + n0]
                ring1 = [p1 - radial_dir - n1, p1 + radial_dir - n1, p1 + radial_dir + n1, p1 - radial_dir + n1]
                ring2 = [p2 - radial_dir - n2, p2 + radial_dir - n2, p2 + radial_dir + n2, p2 - radial_dir + n2]
                kit.add_loft_quad_strip(bm, [ring0, ring1, ring2], mat_idx=2)

        # Brushed-titanium (`mat_idx=2`) continuous multi-station concave ramp header rails (zero touching seams)
        hdr_segs = 5 if is_hero else 3
        rail_specs = ((8.425, 0.016, 0.022, 0.021), (8.120, 0.014, 0.018, 0.016)) if is_hero else ((8.425, 0.016, 0.022, 0.021),)
        for z_rail, lat_off, half_d, half_z in rail_specs:
            for side in (-1.0, 1.0):
                rail_rings: list[list[Vector]] = []
                for hi in range(hdr_segs + 1):
                    r_st = 1.36 + (3.96 - 1.36) * (hi / hdr_segs)
                    lat_c = side * (_divider_half_width(r_st, z_rail) + lat_off)
                    ring = [
                        kit.local_to_world(r_st, lat_c - half_d, z_rail - half_z, tk),
                        kit.local_to_world(r_st, lat_c + half_d, z_rail - half_z, tk),
                        kit.local_to_world(r_st, lat_c + half_d, z_rail + half_z, tk),
                        kit.local_to_world(r_st, lat_c - half_d, z_rail + half_z, tk),
                    ]
                    rail_rings.append(ring)
                kit.add_loft_quad_strip(bm, rail_rings, mat_idx=2)

        if is_hero:
            # Upper flank vertical armor stiffener ribs along both faces of the divider wall (above gill header)
            for r_rb in (1.58, 2.08, 2.58, 3.08, 3.58, 3.98):
                for side in (-1.0, 1.0):
                    p0 = kit.local_to_world(r_rb, side * (_divider_half_width(r_rb, 8.45) + 0.008), 8.45, tk)
                    p1 = kit.local_to_world(r_rb, side * (_divider_half_width(r_rb, 8.87) + 0.008), 8.87, tk)
                    kit.add_strut_beam(bm, p0, p1, 0.038, 0.032, mat_idx=2)

    return kit.finalize_part(
        bm,
        part_spec=part_spec,
        section_id=section_id,
        collection=collection,
        materials=materials,
    )


# ---------------------------------------------------------------------------
# Part 4: aerospike_sector_clusters (Exact 7 x 12 = 84 Sub-Nozzles)
# ---------------------------------------------------------------------------


def _build_aerospike_sector_clusters(
    part_spec: dict[str, Any],
    section_id: str,
    collection: Any,
    materials: dict[str, Any],
    is_hero: bool,
) -> Any:
    """Materials: 0=scorched_nozzle_liner, 1=ember_nozzle_throat, 2=plasma_core_blue, 3=hydraulic_titanium, 4=dark_chassis_steel."""
    bm = bmesh.new()
    seg_noz = 14 if is_hero else 6
    z_foot_bot = Z_INTERNAL_BASE    # 7.660 (+0.008 m above plenum floor)
    z_deck_bot = 8.100              # elevated underside of bright weathered brushed-steel bay decks
    z_deck_top = 8.220              # elevated bay deck surface (Z = 8.10..8.22 m)
    r_deck_in = 1.500               # immediately aft of enlarged R=0.96..1.52 silver apex wedge manifold
    r_deck_mid = 2.620
    r_deck_out = 4.040              # crisp dark perimeter moat inside R=4.252 blast wall (NO blue perimeter strip!)

    # Exact 12 enlarged (+18-20% bell radii) bold conical sub-nozzles per bay:
    # (r, lat, r_base, r_top, z_top, wall_thick) — zero self-overlap, clear of dividers, R <= 4.04, Z <= 8.678
    bay_nozzles: list[tuple[float, float, float, float, float, float]] = []
    # Rank 1 (2 inner): Z = 8.22..8.535, r_base=0.204 (+20%), r_top=0.150, wall_thick=0.048
    for s in (-1.0, 1.0):
        bay_nozzles.append((1.86, s * 0.260, 0.204, 0.150, 8.535, 0.048))
    # Rank 2 (4 mid): 2 commanding inner (Z = 8.22..8.678, r_base=0.255 (+19%), r_top=0.186, wall_thick=0.058)
    #               + 2 outer edge       (Z = 8.22..8.535, r_base=0.198 (+20%), r_top=0.144, wall_thick=0.048)
    for s in (-1.0, 1.0):
        bay_nozzles.append((2.56, s * 0.300, 0.255, 0.186, 8.678, 0.058))
        bay_nozzles.append((2.84, s * 0.745, 0.198, 0.144, 8.535, 0.048))
    # Rank 3 (6 outer staggered chevron arc): r_base=0.212 (+18%), r_top=0.154, wall_thick=0.052
    for r_arc, deg_off, z_top in (
        (3.70, 3.9, 8.575),
        (3.46, 10.6, 8.535),
        (3.71, 17.0, 8.495),
    ):
        rad_off = math.radians(deg_off)
        for s in (-1.0, 1.0):
            r_loc = r_arc * math.cos(rad_off)
            lat_loc = s * r_arc * math.sin(rad_off)
            bay_nozzles.append((r_loc, lat_loc, 0.212, 0.154, z_top, 0.052))

    assert len(bay_nozzles) == 12

    for k in range(N):
        pk = kit.phi_k(k)

        def _polar_pt(r: float, ang_off: float, z: float) -> Vector:
            a = pk + ang_off
            return Vector((r * math.cos(a), r * math.sin(a), z))

        # 1. Elevated bright weathered brushed-steel trapezoidal bay decks (Z = 8.100..8.220, mat_idx=3)
        # Split L & R halves flanking a crisp dark mechanical centerline slot, clearly separated from dividers
        slot_half = 0.054
        for side in (-1.0, 1.0):
            ang_in = side * math.radians(15.2)
            ang_mid = side * math.radians(19.2)
            ang_out = side * math.radians(20.6)

            pts_bot = [
                kit.local_to_world(r_deck_in, side * slot_half, z_deck_bot, pk),
                kit.local_to_world(r_deck_out, side * slot_half, z_deck_bot, pk),
                _polar_pt(r_deck_out, ang_out, z_deck_bot),
                _polar_pt(r_deck_mid, ang_mid, z_deck_bot),
                _polar_pt(r_deck_in, ang_in, z_deck_bot),
            ]
            pts_top = [
                kit.local_to_world(r_deck_in, side * slot_half, z_deck_top, pk),
                kit.local_to_world(r_deck_out, side * slot_half, z_deck_top, pk),
                _polar_pt(r_deck_out, ang_out, z_deck_top),
                _polar_pt(r_deck_mid, ang_mid, z_deck_top),
                _polar_pt(r_deck_in, ang_in, z_deck_top),
            ]
            if side < 0.0:
                pts_bot.reverse()
                pts_top.reverse()
            kit.add_loft_quad_strip(bm, [pts_bot, pts_top], mat_idx=3)

        # 2. Dark recessed mechanical centerline structural spline (mat_idx=4, Z = 7.660..8.175)
        kit.add_local_box(
            bm,
            r=2.770,
            lat=0.0,
            z=7.9175,
            dr=2.540,       # R = 1.500 .. 4.040
            dlat=0.132,     # bridges L & R deck halves cleanly, recessed 4.5 cm below Z=8.22 deck
            dz=0.515,       # Z = 7.660 .. 8.175
            angle=pk,
            mat_idx=4,
        )

        # 3. Crisp chamfered dark open-truss sidewalls & support bulkheads down to Z = 7.660 (mat_idx=4)
        # Bevels inward from overhanging steel deck lip (Z=8.10) to narrow base truss (Z=7.66, ±12.0..13.2 deg)
        for r_leg, ang_deg in ((1.72, 12.0), (2.70, 12.8), (3.80, 13.2)):
            w_leg = 2.0 * r_leg * math.sin(math.radians(ang_deg))
            kit.add_local_box(
                bm,
                r=r_leg,
                lat=0.0,
                z=0.5 * (z_foot_bot + z_deck_bot + 0.004),
                dr=0.108,
                dlat=w_leg,
                dz=(z_deck_bot + 0.004) - z_foot_bot,
                angle=pk,
                mat_idx=4,
            )

        # Left & right chamfered dark open-truss sidewall upper/lower stringers & inward-sloped lattice struts
        for side in (-1.0, 1.0):
            # Lower base truss stringer (Z = 7.72)
            p_lo0 = _polar_pt(1.66, side * math.radians(12.0), 7.720)
            p_lo1 = _polar_pt(3.84, side * math.radians(13.2), 7.720)
            kit.add_strut_beam(bm, p_lo0, p_lo1, 0.092, 0.106, mat_idx=4)

            # Upper chamfered overhanging sidewall fascia rail directly beneath steel deck edge (Z = 8.06)
            p_hi0 = _polar_pt(1.56, side * math.radians(14.2), 8.065)
            p_hi1 = _polar_pt(3.98, side * math.radians(18.5), 8.065)
            kit.add_strut_beam(bm, p_hi0, p_hi1, 0.072, 0.074, mat_idx=4)

            if is_hero:
                # Chamfered diagonal open-truss sidewall braces triangulating overhanging deck lip down to base rail
                p_lm = _polar_pt(2.70, side * math.radians(12.8), 7.720)
                p_hm = _polar_pt(2.64, side * math.radians(17.4), 8.065)
                kit.add_strut_beam(bm, p_lo0, p_hm, 0.056, 0.060, mat_idx=4)
                kit.add_strut_beam(bm, p_hm, p_lo1, 0.056, 0.060, mat_idx=4)
                kit.add_strut_beam(bm, p_hi0, p_lm, 0.050, 0.054, mat_idx=4)
                kit.add_strut_beam(bm, p_lm, p_hi1, 0.050, 0.054, mat_idx=4)
                # End-post chamfered corner struts
                kit.add_strut_beam(bm, p_lo0, p_hi0, 0.058, 0.062, mat_idx=4)
                kit.add_strut_beam(bm, p_lo1, p_hi1, 0.058, 0.062, mat_idx=4)

        # 4. Enlarged bold multi-stepped faceted brushed-silver (`mat_idx=3`) apex wedge manifold
        # Spans R = 0.96..1.52, Z = 7.72..8.64, capping every trapezoidal deck around the central pit!
        apex_rings: list[list[Vector]] = []
        apex_stations = (
            (
                (0.960, 13.0, 7.720, 8.340, 8.540, 8.360),
                (1.160, 13.8, 7.720, 8.460, 8.640, 8.440),
                (1.360, 14.3, 7.720, 8.460, 8.640, 8.440),
                (1.520, 14.7, 7.720, 8.380, 8.540, 8.360),
            )
            if is_hero
            else (
                (0.960, 13.0, 7.720, 8.340, 8.540, 8.360),
                (1.240, 14.0, 7.720, 8.460, 8.640, 8.440),
                (1.520, 14.7, 7.720, 8.380, 8.540, 8.360),
            )
        )
        for r_st, deg_st, zb, z_step, z_crest, z_v in apex_stations:
            w_bot = r_st * math.sin(math.radians(deg_st))
            w_shld = w_bot * 0.94
            w_crest = w_bot * 0.72
            w_ch = w_bot * 0.34
            ring = [
                kit.local_to_world(r_st, -w_bot, zb, pk),
                kit.local_to_world(r_st, w_bot, zb, pk),
                kit.local_to_world(r_st, w_shld, z_step, pk),
                kit.local_to_world(r_st, w_crest, z_crest, pk),
                kit.local_to_world(r_st, w_ch, z_crest, pk),
                kit.local_to_world(r_st, 0.0, z_v, pk),
                kit.local_to_world(r_st, -w_ch, z_crest, pk),
                kit.local_to_world(r_st, -w_crest, z_crest, pk),
                kit.local_to_world(r_st, -w_shld, z_step, pk),
            ]
            apex_rings.append(ring)
        kit.add_loft_quad_strip(bm, apex_rings, mat_idx=3)

        # Dark anchor pedestal seating the enlarged apex wedge block down to Z = 7.660
        kit.add_local_box(
            bm,
            r=1.240,
            lat=0.0,
            z=7.692,
            dr=0.520,       # R = 0.98 .. 1.50
            dlat=0.350,
            dz=0.064,       # Z = 7.660 .. 7.724
            angle=pk,
            mat_idx=4,
        )

        # 5. Mount exact 12 bold chunky dark-ceramic conical sub-nozzles on the Z = 8.22 deck
        # Outer perimeter cobalt strip REMOVED (prevents unwanted blue bleed onto outer divider tips)
        for r_loc, lat_loc, r_b, r_t, z_t, wt in bay_nozzles:
            c_world = kit.local_to_world(r_loc, lat_loc, z_deck_top, pk)
            _add_deep_recessed_nozzle_cone(
                bm,
                center_xy=(c_world.x, c_world.y),
                z0=z_deck_top - 0.004,
                z1=z_t,
                r_base_out=r_b,
                r_top_out=r_t,
                wall_thick=wt,
                segments=seg_noz,
                outer_mat=0,
                throat_mat=1,
            )
            if is_hero:
                # Machined titanium base flange collar on every nozzle
                kit.add_ring_annulus(
                    bm,
                    r_in=r_b - 0.014,
                    r_out=r_b + 0.014,
                    z0=z_deck_top + 0.002,
                    z1=z_deck_top + 0.048,
                    segments=seg_noz,
                    mat_idx=3,
                )
                for v in bm.verts[-4 * seg_noz :]:
                    v.co.x += c_world.x
                    v.co.y += c_world.y
                # Extra mid-height thermal expansion band on the towering Rank 2 inner nozzles
                if z_t > 8.60:
                    z_mid = 0.5 * (z_deck_top + z_t)
                    r_mid = 0.5 * (r_b + r_t)
                    kit.add_ring_annulus(
                        bm,
                        r_in=r_mid - 0.010,
                        r_out=r_mid + 0.018,
                        z0=z_mid - 0.026,
                        z1=z_mid + 0.026,
                        segments=seg_noz,
                        mat_idx=3,
                    )
                    for v in bm.verts[-4 * seg_noz :]:
                        v.co.x += c_world.x
                        v.co.y += c_world.y

        if is_hero:
            # Outer arc dark steel bumper trim rail crowning the raised brushed-steel deck rim
            kit.add_sector_annulus(
                bm,
                r_in=3.970,
                r_out=4.040,
                z0=z_deck_top - 0.002,
                z1=z_deck_top + 0.038,
                a0=pk - math.radians(19.2),
                a1=pk + math.radians(19.2),
                arc_segs=5,
                mat_idx=4,
            )

    return kit.finalize_part(
        bm,
        part_spec=part_spec,
        section_id=section_id,
        collection=collection,
        materials=materials,
    )


# ---------------------------------------------------------------------------
# Part 5: central_ignition_core
# ---------------------------------------------------------------------------


def _build_central_ignition_core(
    part_spec: dict[str, Any],
    section_id: str,
    collection: Any,
    materials: dict[str, Any],
    is_hero: bool,
) -> Any:
    """Materials: 0=dark_chassis_steel, 1=plasma_core_blue, 2=hydraulic_titanium, 3=warm_amber_beacon."""
    bm = bmesh.new()
    seg_core = 42 if is_hero else 21
    seg_cyl = 14 if is_hero else 8
    arc_para = 10 if is_hero else 6

    # 1. Deep dark-walled sunken pit floor & structural foundation (Z = 7.660..7.720, R = 0..0.892)
    # NO flat glowing white bullseye disc on the pit floor!
    kit.add_cylinder_pts(
        bm,
        (0.0, 0.0, Z_INTERNAL_BASE),
        (0.0, 0.0, 7.720),
        0.892,
        0.892,
        segments=seg_core,
        mat_idx=0,
    )

    # 2. Deep dark sunken pit surround wall (Z = 7.718..8.020, R = 0.420..0.892) + stepped rim collar
    kit.add_ring_annulus(
        bm,
        r_in=0.420,
        r_out=0.892,
        z0=7.718,
        z1=8.020,
        segments=seg_core,
        mat_idx=0,
        inner_mat_idx=0,
    )
    kit.add_ring_annulus(
        bm,
        r_in=0.430,
        r_out=0.845,
        z0=8.018,
        z1=8.065,
        segments=seg_core,
        mat_idx=0,
        inner_mat_idx=0,
    )

    # Dark mechanical central stator spindle rising through pit center (keeps top-down crisp & mechanical)
    kit.add_cylinder_pts(
        bm,
        (0.0, 0.0, 7.718),
        (0.0, 0.0, 8.485),
        0.112,
        0.092,
        segments=seg_cyl,
        mat_idx=0,
    )
    # Brushed-silver mechanical central injector cap crowning the stator spindle (Z = 8.480..8.545)
    kit.add_cylinder_pts(
        bm,
        (0.0, 0.0, 8.480),
        (0.0, 0.0, 8.545),
        0.145,
        0.118,
        segments=seg_cyl,
        mat_idx=2,
    )

    # Multi-tier baffled cobalt-blue (`mat_idx=1`) plasma glow collar & inner emitter core:
    # Radiates unmistakable Sulawesi 03 electric-blue heart in 3/4 views while mechanical baffles keep top-down crisp!
    seg_plasma = 28 if is_hero else 14

    # Tier 1: Deep pit glowing cobalt plasma floor ring (R = 0.165..0.415, Z = 7.722..7.865)
    kit.add_ring_annulus(
        bm,
        r_in=0.165,
        r_out=0.415,
        z0=7.722,
        z1=7.865,
        segments=seg_plasma,
        mat_idx=1,
        inner_mat_idx=1,
    )

    # Tier 2: Mid-throat baffled cobalt-blue plasma glow collar (R = 0.345..0.418, Z = 8.010..8.305)
    # Strictly inside R <= 0.418 so completely clear of the 5 emitters (R_in >= 0.496) & manifold (R >= 0.430)!
    kit.add_ring_annulus(
        bm,
        r_in=0.345,
        r_out=0.418,
        z0=8.010,
        z1=8.305,
        segments=seg_plasma,
        r_in_top=0.352,
        r_out_top=0.416,
        mat_idx=1,
        inner_mat_idx=1,
    )
    # Dark-steel upper baffle bezel lip framing Tier 2 collar cleanly from top-down (Z = 8.302..8.338)
    kit.add_ring_annulus(
        bm,
        r_in=0.338,
        r_out=0.424,
        z0=8.302,
        z1=8.338,
        segments=seg_plasma,
        mat_idx=0,
        inner_mat_idx=0,
    )

    # Tier 3: Elevated tapered cobalt-blue inner emitter core sleeve (R = 0.120..0.240, Z = 7.860..8.455)
    kit.add_ring_annulus(
        bm,
        r_in=0.120,
        r_out=0.240,
        z0=7.860,
        z1=8.455,
        segments=seg_plasma,
        r_in_top=0.105,
        r_out_top=0.205,
        mat_idx=1,
        inner_mat_idx=1,
    )

    # Dark-steel horizontal magnetic containment baffle rings segmenting the Tier 3 plasma emitter core
    baffle_zs = (8.040, 8.210, 8.370) if is_hero else (8.120, 8.350)
    for zb in baffle_zs:
        t_b = (zb - 7.860) / (8.455 - 7.860)
        r_bo = 0.248 - 0.032 * t_b
        kit.add_ring_annulus(
            bm,
            r_in=0.115,
            r_out=r_bo,
            z0=zb,
            z1=zb + 0.034,
            segments=seg_plasma,
            mat_idx=0,
            inner_mat_idx=0,
        )

    # 7 radial dark-steel mechanical stator baffle fins segmenting Tier 1 & Tier 2 plasma cavities
    for k in range(N):
        tk = kit.theta_k(k)
        # Radial stator spoke bridging spindle to outer pit wall across Tier 1
        kit.add_local_box(
            bm,
            r=0.265,
            lat=0.0,
            z=7.900,
            dr=0.315,       # R = 0.1075 .. 0.4225
            dlat=0.038,
            dz=0.340,       # Z = 7.730 .. 8.070
            angle=tk,
            mat_idx=0,
        )
        # Vertical baffle rib caging the Tier 2 cobalt plasma glow collar into 7 sculpted plasma windows
        kit.add_local_box(
            bm,
            r=0.382,
            lat=0.0,
            z=8.170,
            dr=0.088,       # R = 0.338 .. 0.426
            dlat=0.044,
            dz=0.320,       # Z = 8.010 .. 8.330
            angle=tk,
            mat_idx=0,
        )

    # 3. 7 short dark capacitor drums around lower throat (phi_k) + 7 warm-amber perimeter rim vent slots (theta_k)
    for k in range(N):
        pk = kit.phi_k(k)
        c_cap = kit.local_to_world(0.765, 0.0, 7.718, pk)
        kit.add_cylinder_pts(
            bm,
            (c_cap.x, c_cap.y, 7.718),
            (c_cap.x, c_cap.y, 8.085),
            0.092,
            0.092,
            segments=seg_cyl,
            mat_idx=0,
        )
        if is_hero:
            kit.add_cylinder_pts(
                bm,
                (c_cap.x, c_cap.y, 8.083),
                (c_cap.x, c_cap.y, 8.118),
                0.068,
                0.064,
                segments=seg_cyl,
                mat_idx=2,
            )

        # Warm-amber perimeter rim vent slot on theta_k
        tk = kit.theta_k(k)
        kit.add_local_box(
            bm,
            r=0.855,
            lat=0.0,
            z=7.925,
            dr=0.056,       # max R = hypot(0.883, 0.060) = 0.885 <= 0.896
            dlat=0.120,
            dz=0.088,
            angle=tk,
            mat_idx=3,
        )

    # 4. Along [-75 deg, +75 deg]: 5 tilted bright brushed-silver (`mat_idx=2`) concentric-ring bullseye emitter columns
    for deg in (-64.0, -32.0, 0.0, 32.0, 64.0):
        ae = math.radians(deg)
        p_base = kit.local_to_world(0.610, 0.0, 8.055, ae)
        p_knuc = kit.local_to_world(0.575, 0.0, 8.210, ae)
        p_head = kit.local_to_world(0.455, 0.0, 8.695, ae)
        axis_dir = (p_head - p_knuc).normalized()
        p_dish0 = p_head - axis_dir * 0.010
        p_dish1 = p_head + axis_dir * 0.072
        p_ring0 = p_head + axis_dir * 0.055
        p_ring1 = p_head + axis_dir * 0.095
        p_tip1 = p_head + axis_dir * 0.105

        # Dark pedestal base mount
        kit.add_cylinder_pts(bm, p_base, p_knuc, 0.076, 0.064, segments=seg_cyl, mat_idx=0)
        # Tilted bright brushed-silver column shaft
        kit.add_cylinder_pts(bm, p_knuc, p_head, 0.052, 0.044, segments=seg_cyl, mat_idx=2)
        if is_hero:
            # Articulated dark cooling bands along tilted shaft
            for frac_r in (0.28, 0.56, 0.82):
                pr0 = p_knuc.lerp(p_head, frac_r)
                pr1 = pr0 + axis_dir * 0.032
                kit.add_cylinder_pts(bm, pr0, pr1, 0.062, 0.062, segments=seg_cyl, mat_idx=0)

        # Stepped concentric-ring bullseye emitter head (outer silver bezel + dark recess + inner silver ring)
        kit.add_cylinder_pts(bm, p_dish0, p_dish1, 0.088, 0.096, segments=seg_cyl, mat_idx=2)
        kit.add_cylinder_pts(bm, p_ring0, p_ring1, 0.064, 0.060, segments=seg_cyl, mat_idx=0)
        kit.add_cylinder_pts(bm, p_ring1 - axis_dir * 0.012, p_tip1, 0.038, 0.032, segments=seg_cyl, mat_idx=2)

    # Curved dark stepped multi-rail service catwalk parapet backing the 5 emitters ([-75, +75 deg], Z = 8.35..8.93)
    a_p0, a_p1 = math.radians(-75.0), math.radians(75.0)
    # Main catwalk deck apron (Z = 8.35..8.42)
    kit.add_sector_annulus(
        bm,
        r_in=0.680,
        r_out=0.848,
        z0=8.350,
        z1=8.415,
        a0=a_p0,
        a1=a_p1,
        arc_segs=arc_para,
        mat_idx=0,
    )
    if is_hero:
        # Lower stepped catwalk apron shelf (Z = 8.19..8.24)
        kit.add_sector_annulus(
            bm,
            r_in=0.730,
            r_out=0.858,
            z0=8.190,
            z1=8.245,
            a0=a_p0,
            a1=a_p1,
            arc_segs=arc_para,
            mat_idx=0,
        )
    # Two curved horizontal dark guardrails (Z = 8.64..8.68 and Z = 8.89..8.93)
    for z_rail in (8.640, 8.892):
        kit.add_sector_annulus(
            bm,
            r_in=0.798,
            r_out=0.848,
            z0=z_rail,
            z1=z_rail + 0.038,
            a0=a_p0,
            a1=a_p1,
            arc_segs=arc_para,
            mat_idx=0,
        )
    # Vertical stanchion posts anchoring parapet down to upper rim deck (Z = 8.055..8.930)
    stanchion_degs = (-73.0, -44.0, -15.0, 15.0, 44.0, 73.0) if is_hero else (-73.0, -36.5, 0.0, 36.5, 73.0)
    for sd in stanchion_degs:
        as_ = math.radians(sd)
        kit.add_local_box(
            bm,
            r=0.820,
            lat=0.0,
            z=8.492,
            dr=0.044,
            dlat=0.044,
            dz=0.875,       # Z = 8.055 .. 8.930 <= 8.940
            angle=as_,
            mat_idx=0,
        )

    # 5. Opposite side [120 deg, 240 deg]: chunky dark-steel manifold housing + thick curved silver conduit pipe
    # Central chunky dark-steel manifold housing block (180 deg)
    a_man = math.radians(180.0)
    kit.add_local_box(
        bm,
        r=0.585,
        lat=0.0,
        z=8.340,
        dr=0.310,           # R = 0.430 .. 0.740
        dlat=0.440,         # corner R = hypot(0.740, 0.220) = 0.772 <= 0.896
        dz=0.570,           # Z = 8.055 .. 8.625
        angle=a_man,
        mat_idx=0,
    )
    # Stepped brushed-silver top manifold cap + flanking dark switchgear shoulders
    kit.add_local_box(
        bm,
        r=0.580,
        lat=0.0,
        z=8.650,
        dr=0.240,
        dlat=0.340,
        dz=0.056,           # Z = 8.622 .. 8.678
        angle=a_man,
        mat_idx=2,
    )
    for deg_side in (142.0, 218.0):
        asw = math.radians(deg_side)
        kit.add_local_box(
            bm,
            r=0.610,
            lat=0.0,
            z=8.260,
            dr=0.220,
            dlat=0.230,
            dz=0.410,       # Z = 8.055 .. 8.465
            angle=asw,
            mat_idx=0,
        )
        if is_hero:
            kit.add_local_box(
                bm,
                r=0.610,
                lat=0.0,
                z=8.485,
                dr=0.170,
                dlat=0.190,
                dz=0.044,
                angle=asw,
                mat_idx=2,
            )

    # Thick curved bright brushed-silver (`mat_idx=2`) conduit pipe sweeping across [126 deg, 234 deg]
    pipe_segs = 10 if is_hero else 6
    pipe_pts: list[Vector] = []
    for pi in range(pipe_segs + 1):
        u = pi / pipe_segs
        ang_p = math.radians(126.0 + 108.0 * u)
        # Gentle vertical arch cresting over the manifold housing
        z_p = 8.500 + 0.240 * math.sin(math.pi * u)
        r_p = 0.725 if (0.15 < u < 0.85) else 0.700
        pipe_pts.append(kit.local_to_world(r_p, 0.0, z_p, ang_p))

    for pi in range(pipe_segs):
        kit.add_cylinder_pts(bm, pipe_pts[pi], pipe_pts[pi + 1], 0.054, 0.054, segments=seg_cyl, mat_idx=2)
        if is_hero and pi > 0:
            # Dark flanged pipe joint collar at intermediate bends
            p_dir = (pipe_pts[pi + 1] - pipe_pts[pi]).normalized()
            kit.add_cylinder_pts(
                bm,
                pipe_pts[pi] - p_dir * 0.018,
                pipe_pts[pi] + p_dir * 0.018,
                0.068,
                0.068,
                segments=seg_cyl,
                mat_idx=0,
            )

    # Twin vertical thick silver conduit risers anchoring the curved pipe ends down to the rim deck
    for p_end in (pipe_pts[0], pipe_pts[-1]):
        kit.add_cylinder_pts(
            bm,
            (p_end.x, p_end.y, 8.055),
            (p_end.x, p_end.y, p_end.z + 0.020),
            0.054,
            0.054,
            segments=seg_cyl,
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
# Part 6: vector_deflector_louvers (Articulated Revolute Z-Ring)
# ---------------------------------------------------------------------------


def _add_deflector_louver_blade(
    bm: Any,
    *,
    a0: float,
    a1: float,
    arc_segs: int,
    mat_idx: int = 0,
) -> None:
    """Add a closed watertight curved pitched torque-vector blast louver vane.

    Strictly contained in R in [3.930, 4.185], Z in [9.074, 9.340] so rotation
    around Z across any angle has zero collision with static geometry.
    """
    r_bot_in, r_bot_out, z_bot = 4.105, 4.185, 9.074
    r_top_in, r_top_out, z_top = 3.930, 3.998, Z_DEFLECTOR_TOP  # 9.340

    rings: list[list[Vector]] = []
    for i in range(arc_segs + 1):
        a = a0 + (a1 - a0) * (i / arc_segs)
        ca, sa = math.cos(a), math.sin(a)
        twist = (i / arc_segs - 0.5) * 0.018
        ring = [
            Vector(((r_bot_in + twist) * ca, (r_bot_in + twist) * sa, z_bot)),
            Vector(((r_bot_out + twist) * ca, (r_bot_out + twist) * sa, z_bot)),
            Vector(((r_top_out - twist) * ca, (r_top_out - twist) * sa, z_top)),
            Vector(((r_top_in - twist) * ca, (r_top_in - twist) * sa, z_top)),
        ]
        rings.append(ring)
    kit.add_loft_quad_strip(bm, rings, mat_idx=mat_idx)


def _build_vector_deflector_louvers(
    part_spec: dict[str, Any],
    section_id: str,
    collection: Any,
    materials: dict[str, Any],
    is_hero: bool,
    deflector_deg: float = 0.0,
) -> Any:
    """Materials: 0=crown_bronze_alloy, 1=safety_ochre_yellow, 2=dark_chassis_steel."""
    bm = bmesh.new()
    seg_ring = 84 if is_hero else 42
    blade_arc = 4 if is_hero else 2
    seg_cyl = 12 if is_hero else 6

    # 1. Slender rotary carrier ring (R = 4.080..4.208, Z = 8.960..9.080; exact +0.008 m above ledge Z=8.952)
    kit.add_ring_annulus(
        bm,
        r_in=4.080,
        r_out=4.208,
        z0=Z_DEFLECTOR_BOT,
        z1=9.080,
        segments=seg_ring,
        mat_idx=2,
        inner_mat_idx=2,
    )

    # 2. 7 ochre-yellow azimuth index splines on theta_k + 21 angled blast louver blades (3 per sector)
    for k in range(N):
        tk = kit.theta_k(k)
        pk = kit.phi_k(k)

        # Ochre azimuth index spline (R = 4.045..4.208, Z = 8.972..9.120)
        kit.add_sector_annulus(
            bm,
            r_in=4.045,
            r_out=4.208,
            z0=8.972,
            z1=9.120,
            a0=tk - math.radians(2.8),
            a1=tk + math.radians(2.8),
            arc_segs=2 if is_hero else 1,
            mat_idx=1,
        )

        # 3 angled torque-vector blast louver blades per sector (total 21 blades)
        for offset_deg in (-14.0, 0.0, 14.0):
            ac = pk + math.radians(offset_deg)
            half_span = math.radians(5.4)
            _add_deflector_louver_blade(
                bm,
                a0=ac - half_span,
                a1=ac + half_span,
                arc_segs=blade_arc,
                mat_idx=0,
            )
            # Dark actuator hinge knuckle at blade root
            kit.add_sector_annulus(
                bm,
                r_in=4.085,
                r_out=4.195,
                z0=9.076,
                z1=9.128,
                a0=ac - math.radians(1.6),
                a1=ac + math.radians(1.6),
                arc_segs=1,
                mat_idx=2,
            )
            if is_hero:
                # Twin rear hydraulic pitch struts per louver blade (strictly R <= 4.200)
                for s_deg in (-3.2, 3.2):
                    as_ = ac + math.radians(s_deg)
                    p0 = kit.local_to_world(4.190, 0.0, 9.078, as_)
                    p1 = kit.local_to_world(4.060, 0.0, 9.255, as_)
                    kit.add_cylinder_pts(bm, p0, p1, 0.018, 0.015, segments=seg_cyl, mat_idx=2)

        if is_hero:
            # Ochre inner sightline rib on carrier ring & upper aerodynamic tie-arc per sector
            kit.add_sector_annulus(
                bm,
                r_in=4.060,
                r_out=4.090,
                z0=8.985,
                z1=9.055,
                a0=pk - math.radians(18.0),
                a1=pk + math.radians(18.0),
                arc_segs=5,
                mat_idx=1,
            )
            kit.add_sector_annulus(
                bm,
                r_in=3.955,
                r_out=4.000,
                z0=9.295,
                z1=9.335,
                a0=pk - math.radians(19.5),
                a1=pk + math.radians(19.5),
                arc_segs=6,
                mat_idx=2,
            )

    obj = kit.finalize_part(
        bm,
        part_spec=part_spec,
        section_id=section_id,
        collection=collection,
        materials=materials,
    )
    if abs(deflector_deg) > 1e-6:
        obj.rotation_euler = (0.0, 0.0, math.radians(deflector_deg))
    return obj


# ---------------------------------------------------------------------------
# Part 7 (Asset Part 24): crown_cooling_louver_ring
# ---------------------------------------------------------------------------


def _build_crown_cooling_louver_ring(
    part_spec: dict[str, Any],
    section_id: str,
    collection: Any,
    materials: dict[str, Any],
    is_hero: bool,
) -> Any:
    """14-bay recessed horizontal slatted cobalt-blue uplight intake louver ring.

    Materials: 0=dark_chassis_steel, 1=plasma_core_blue, 2=hydraulic_titanium.
    Bounds: Z-cylinder R in [4.218, 4.244], Z in [8.420, 8.920].
    Sits strictly inside `thruster_outer_crown_wall` inner chord apothem (>= 4.2395) via R_out = 4.236,
    and rests +0.008 m above the lower dark louver boxes (Z_top = 8.412) so nearest-neighbor gap = 0.008 m!
    """
    bm = bmesh.new()
    bay_arc = 4 if is_hero else 2
    half_notch_theta = math.radians(4.4)
    half_notch_phi = math.radians(3.8)
    edge_pad = math.radians(0.45)
    jamb_span = math.radians(0.65)

    z_bot = 8.420
    z_top = 8.920
    r_in = 4.218
    r_mid = 4.227
    r_out = 4.236  # strictly < 4.2395 inner wall chord apothem -> zero BVH collision in both std & hero!

    slat_zs = (
        (8.468, 8.532, 8.596, 8.660, 8.724, 8.788, 8.852)
        if is_hero
        else (8.480, 8.588, 8.696, 8.804)
    )

    for k in range(N):
        tk = kit.theta_k(k)
        pk = kit.phi_k(k)
        tk_next = kit.theta_k(k + 1)

        panel_spans = (
            (tk + half_notch_theta + edge_pad, pk - half_notch_phi - edge_pad),
            (pk + half_notch_phi + edge_pad, tk_next - half_notch_theta - edge_pad),
        )
        for a0, a1 in panel_spans:
            inner_a0 = a0 + jamb_span
            inner_a1 = a1 - jamb_span

            # 1. Dark steel vertical framing jamb rails (left & right ends of each blast panel louver bay)
            for ja0, ja1 in ((a0, inner_a0), (inner_a1, a1)):
                kit.add_sector_annulus(
                    bm,
                    r_in=r_in,
                    r_out=r_out,
                    z0=z_bot,
                    z1=z_top,
                    a0=ja0,
                    a1=ja1,
                    arc_segs=1,
                    mat_idx=0,
                    inner_mat_idx=0,
                )

            # 2. Top & bottom dark steel sill/header framing rails (Z=8.420..8.442 & Z=8.898..8.920)
            for zf0, zf1 in ((z_bot, z_bot + 0.022), (z_top - 0.022, z_top)):
                kit.add_sector_annulus(
                    bm,
                    r_in=r_in,
                    r_out=r_out,
                    z0=zf0,
                    z1=zf1,
                    a0=inner_a0 + 0.0005,
                    a1=inner_a1 - 0.0005,
                    arc_segs=bay_arc,
                    mat_idx=0,
                    inner_mat_idx=0,
                )

            # 3. Recessed cobalt-blue plasma uplight backing strip (mat_idx=1) visible between slats from 3/4 views!
            kit.add_sector_annulus(
                bm,
                r_in=r_mid + 0.002,
                r_out=r_out,
                z0=z_bot + 0.024,
                z1=z_top - 0.024,
                a0=inner_a0 + 0.001,
                a1=inner_a1 - 0.001,
                arc_segs=bay_arc,
                mat_idx=1,
                inner_mat_idx=1,
            )

            # 4. Horizontal slatted intake louver vanes pitched upward so cobalt uplight radiates crisply
            slat_h = 0.024 if is_hero else 0.032
            for si, zs in enumerate(slat_zs):
                kit.add_sector_annulus(
                    bm,
                    r_in=r_in,
                    r_out=r_mid,
                    z0=zs,
                    z1=zs + slat_h,
                    a0=inner_a0 + 0.0015,
                    a1=inner_a1 - 0.0015,
                    arc_segs=bay_arc,
                    r_in_top=r_in + 0.004,
                    r_out_top=r_mid,
                    mat_idx=2 if (is_hero and si % 2 == 1) else 0,
                    inner_mat_idx=2 if (is_hero and si % 2 == 1) else 0,
                )

            if is_hero:
                # Hero brushed-titanium vertical divider mullions subdividing each glowing louver bay into thirds
                for frac in (1.0 / 3.0, 2.0 / 3.0):
                    am = inner_a0 + (inner_a1 - inner_a0) * frac
                    mw = math.radians(0.28)
                    kit.add_sector_annulus(
                        bm,
                        r_in=r_in,
                        r_out=r_mid + 0.001,
                        z0=z_bot + 0.023,
                        z1=z_top - 0.023,
                        a0=am - mw,
                        a1=am + mw,
                        arc_segs=1,
                        mat_idx=2,
                        inner_mat_idx=2,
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
    """Deterministically build all 7 Mesh Objects of `30_plasma_thruster`."""
    _ = (interfaces, seed)
    detail = detail or kit.get_detail_profile("standard")
    is_hero = bool(detail.get("is_hero", False))
    deflector_deg = float(detail.get("deflector_deg", 0.0))

    sid = section["id"]
    parts_by_id = {p["id"]: p for p in section.get("parts", [])}
    objs: list[Any] = []

    if "thruster_outer_crown_wall" in parts_by_id:
        objs.append(
            _build_thruster_outer_crown_wall(
                parts_by_id["thruster_outer_crown_wall"], sid, collection, materials, is_hero
            )
        )
    if "crown_exoskeleton_brackets" in parts_by_id:
        objs.append(
            _build_crown_exoskeleton_brackets(
                parts_by_id["crown_exoskeleton_brackets"], sid, collection, materials, is_hero
            )
        )
    if "seven_radial_divider_fins" in parts_by_id:
        objs.append(
            _build_seven_radial_divider_fins(
                parts_by_id["seven_radial_divider_fins"], sid, collection, materials, is_hero
            )
        )
    if "aerospike_sector_clusters" in parts_by_id:
        objs.append(
            _build_aerospike_sector_clusters(
                parts_by_id["aerospike_sector_clusters"], sid, collection, materials, is_hero
            )
        )
    if "central_ignition_core" in parts_by_id:
        objs.append(
            _build_central_ignition_core(
                parts_by_id["central_ignition_core"], sid, collection, materials, is_hero
            )
        )
    if "vector_deflector_louvers" in parts_by_id:
        objs.append(
            _build_vector_deflector_louvers(
                parts_by_id["vector_deflector_louvers"],
                sid,
                collection,
                materials,
                is_hero,
                deflector_deg=deflector_deg,
            )
        )
    if "crown_cooling_louver_ring" in parts_by_id:
        objs.append(
            _build_crown_cooling_louver_ring(
                parts_by_id["crown_cooling_louver_ring"], sid, collection, materials, is_hero
            )
        )

    return objs
