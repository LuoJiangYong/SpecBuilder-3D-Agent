"""Section 20: Reactor Core — Sulawesi 03 Equatorial Torque Engine.

Builds the 6 watertight closed-manifold Mesh Objects inside Collection `20_reactor_core`:
1. heptagonal_shoulder_deck     (Z = 4.660..5.052, stepped beveled mantle R_circ = 6.95->6.72 on phi_k)
2. seven_intake_hoods           (Z = 4.660..5.512, x_r = 6.328..7.180, 7x on theta_k w/ ochre X-braces)
3. lower_reactor_drum           (Z = 5.060..6.580, flared ochre-banded base + ribbed waist R <= 5.070)
4. upper_reactor_collar         (Z = 6.588..7.620, deep louvered shroud R = 5.430..5.515 + 14 armor ribs)
5. seven_stabilizer_gantry_arms (Z = 5.520..6.860, R <= 7.12, compact elbow clamps w/ 4x4 / 6x6 vent faces)
6. core_coolant_ring_pipes      (Z = 5.540..7.520, R in [5.080, 5.420], twin rings + 7 phi_k accumulators)

Zero GUI dependencies, deterministic bmesh generation, strictly zero inter-part BVH overlaps
and 0.008 m mating standoffs across all internal and cross-section interfaces.
"""

from __future__ import annotations

import math
from typing import Any

import bmesh  # type: ignore
from mathutils import Vector  # type: ignore

import kit


# ---------------------------------------------------------------------------
# Local Watertight BMesh Helpers (Zero Shared-Vertex / Non-Manifold Traps)
# ---------------------------------------------------------------------------


def _face(bm: Any, verts: list[Any] | tuple[Any, ...], mat_idx: int) -> None:
    try:
        f = bm.faces.new(verts)
        f.material_index = mat_idx
    except ValueError:
        pass


def _add_revolved_profile(
    bm: Any,
    profile_rz_mat: list[tuple[float, float, int]],
    *,
    segments: int = 28,
    angle_offset: float = 0.0,
) -> None:
    """Revolve a closed 2D (r, z, mat_idx) loop around +Z into one watertight hollow manifold.

    `mat_idx` on entry `i` styles the band connecting profile point `i` to `(i + 1) % m`.
    """
    m = len(profile_rz_mat)
    if m < 3 or segments < 3:
        return
    rings: list[list[Any]] = []
    for s in range(segments):
        a = angle_offset + 2.0 * math.pi * s / segments
        ca, sa = math.cos(a), math.sin(a)
        rings.append([bm.verts.new((r * ca, r * sa, z)) for r, z, _ in profile_rz_mat])

    for s in range(segments):
        ns = (s + 1) % segments
        r0, r1 = rings[s], rings[ns]
        for i in range(m):
            ni = (i + 1) % m
            mat_i = profile_rz_mat[i][2]
            _face(bm, (r0[i], r1[i], r1[ni], r0[ni]), mat_i)


def _add_heptagonal_revolved_profile(
    bm: Any,
    profile_spec: list[tuple[str, float, float, int]],
    *,
    sub_per_face: int = 4,
    r_circ_base: float = 7.28,
) -> None:
    """Build one watertight 7-gon hollow manifold (vertices on phi_k, flats perpendicular to theta_k).

    Each entry in `profile_spec` is `(mode, param, z, mat_idx)` where:
    - mode == "hept": `param` scales `r_circ_base` along the exact 7-gon perimeter.
    - mode == "circ": `param` is exact circular radius `R_in` around Z.
    """
    m = len(profile_spec)
    if m < 3 or sub_per_face < 1:
        return

    # Precompute 7 outer corner unit vectors on phi_k(k - 1) .. phi_k(k)
    n_total = kit.N_LEGS * sub_per_face
    rings: list[list[Any]] = []
    for k in range(kit.N_LEGS):
        a0 = kit.theta_k(k) - math.pi / kit.N_LEGS
        a1 = kit.theta_k(k) + math.pi / kit.N_LEGS
        p0x, p0y = r_circ_base * math.cos(a0), r_circ_base * math.sin(a0)
        p1x, p1y = r_circ_base * math.cos(a1), r_circ_base * math.sin(a1)
        for u in range(sub_per_face):
            t = u / sub_per_face
            hx = p0x * (1.0 - t) + p1x * t
            hy = p0y * (1.0 - t) + p1y * t
            ang = a0 + (a1 - a0) * t
            ca, sa = math.cos(ang), math.sin(ang)
            col: list[Any] = []
            for mode, val, z, _ in profile_spec:
                if mode == "hept":
                    col.append(bm.verts.new((hx * val, hy * val, z)))
                else:
                    col.append(bm.verts.new((val * ca, val * sa, z)))
            rings.append(col)

    for s in range(n_total):
        ns = (s + 1) % n_total
        r0, r1 = rings[s], rings[ns]
        for i in range(m):
            ni = (i + 1) % m
            _face(bm, (r0[i], r1[i], r1[ni], r0[ni]), profile_spec[i][3])


def _add_local_rz_prism(
    bm: Any,
    pts_rz: list[tuple[float, float]],
    lat0: float,
    lat1: float,
    angle: float,
    *,
    mat_idx: int = 0,
) -> None:
    """Extrude a closed 2D (r, z) polygon along local lateral axis `lat0..lat1` on ray `angle`."""
    n = len(pts_rz)
    if n < 3 or abs(lat1 - lat0) <= 1e-6:
        return
    l_lo, l_hi = (lat0, lat1) if lat0 < lat1 else (lat1, lat0)
    v0 = [bm.verts.new(kit.local_to_world(r, l_lo, z, angle)) for r, z in pts_rz]
    v1 = [bm.verts.new(kit.local_to_world(r, l_hi, z, angle)) for r, z in pts_rz]
    for i in range(n):
        j = (i + 1) % n
        _face(bm, (v0[i], v0[j], v1[j], v1[i]), mat_idx)
    _face(bm, list(reversed(v0)), mat_idx)
    _face(bm, list(v1), mat_idx)


def _add_local_hollow_frame(
    bm: Any,
    outer_back: list[tuple[float, float, float]],
    inner_back: list[tuple[float, float, float]],
    outer_front: list[tuple[float, float, float]],
    inner_front: list[tuple[float, float, float]],
    angle: float,
    *,
    outer_mat: int = 0,
    inner_mat: int = 2,
    front_mat: int = 0,
) -> None:
    """Build a closed watertight 4-sided hollow cowling frame in local (r, lat, z) coordinates."""
    n = len(outer_back)
    if n < 3:
        return
    bo = [bm.verts.new(kit.local_to_world(r, l, z, angle)) for r, l, z in outer_back]
    bi = [bm.verts.new(kit.local_to_world(r, l, z, angle)) for r, l, z in inner_back]
    fo = [bm.verts.new(kit.local_to_world(r, l, z, angle)) for r, l, z in outer_front]
    fi = [bm.verts.new(kit.local_to_world(r, l, z, angle)) for r, l, z in inner_front]
    for i in range(n):
        j = (i + 1) % n
        _face(bm, (bo[i], bo[j], fo[j], fo[i]), outer_mat)
        _face(bm, (fo[i], fo[j], fi[j], fi[i]), front_mat)
        _face(bm, (fi[i], fi[j], bi[j], bi[i]), inner_mat)
        _face(bm, (bi[i], bi[j], bo[j], bo[i]), outer_mat)


# ---------------------------------------------------------------------------
# Part 1: heptagonal_shoulder_deck
# ---------------------------------------------------------------------------


def _build_heptagonal_shoulder_deck(
    part_spec: dict[str, Any],
    section_id: str,
    collection: Any,
    materials: dict[str, Any],
    detail: dict[str, Any],
) -> Any:
    """Sculpted, stepped-in, beveled armored shoulder mantle Z=4.660..5.052, R_circ=6.95->6.72 on phi_k."""
    bm = bmesh.new()
    is_hero = bool(detail.get("is_hero", False))
    sub = 8 if is_hero else 4
    r_circ = 6.95
    r_in = 3.20

    # Material slots: 0=armor_gunmetal, 1=dark_chassis_steel, 2=safety_ochre_yellow
    # Closed cross-section profile of the sculpted 7-gon armored shoulder mantle:
    # - Flat underside at exact Z=4.660 (R=3.20..6.22 on theta_k, up to 6.91 on phi_k)
    #   mating cleanly with Section 10 central core (R=3.55) & 7 leg crowns at Z=4.652.
    # - Base circumradius R_circ = 6.950 m (apothem = 6.2617 m on theta_k) beveling gently
    #   inward to R_circ = 6.720 m (scale 0.9669, apothem = 6.0545 m) at top Z = 5.052,
    #   cleanly uncovering Section 10's 14 diagonal silver hydraulic shock cylinders and
    #   sunken triangular steel lattice bays on R = 6.50..8.55.
    # - Strictly >= 0.038 m clear of seven_intake_hoods (x_r >= 6.328).
    profile = [
        ("circ", r_in, 4.660, 1),       # Flat underside (Z=4.660) mating Sec 10 at Z=4.652
        ("hept", 0.994, 4.660, 1),      # Lower dark chamfer foot
        ("hept", 1.000, 4.695, 1),      # Base dark steel armored skirt (R_circ=6.95, apothem=6.262)
        ("hept", 1.000, 4.765, 1),      # Lower skirt upper edge
        ("hept", 0.990, 4.785, 1),      # Recessed dark shadow channel bottom
        ("hept", 0.988, 4.815, 0),      # Recessed channel upper step
        ("hept", 0.992, 4.835, 0),      # Main sloped gunmetal armored mantle base
        ("hept", 0.976, 4.960, 1),      # Stepped-in upper armored bevel slope
        ("hept", 0.970, 5.015, 0),      # Upper gunmetal coping shoulder
        ("hept", 0.9669, 5.052, 0),     # Narrowed armored top rim (R_circ=6.720 m at Z=5.052)
        ("circ", r_in + 0.06, 5.052, 1),  # Inner shaft chamfer lip
        ("circ", r_in, 5.015, 1),       # Inner hollow reactor shaft wall
    ]
    _add_heptagonal_revolved_profile(bm, profile, sub_per_face=sub, r_circ_base=r_circ)

    # Sculpted prow armor gussets & radial deck ribs strictly inside Z <= 5.052 and 7-gon envelope
    for k in range(kit.N_LEGS):
        a_phi = kit.phi_k(k)
        # Beveled dark-steel corner prow gusset hugging the stepped phi_k slope (strictly inside apothem 6.262)
        prow_rz = [
            (6.70, 4.675),
            (6.85, 4.675),
            (6.87, 4.750),
            (6.62, 5.048),
            (6.34, 5.048),
            (6.34, 4.985),
        ]
        _add_local_rz_prism(bm, prow_rz, -0.105, 0.105, a_phi, mat_idx=1)

        # Flanking radial stepped deck ribs on each exposed phi_k triangular shoulder prow
        for side in (-1.0, 1.0):
            kit.add_local_box(
                bm, r=6.44, lat=side * 0.24, z=5.036, dr=0.30, dlat=0.09, dz=0.028, angle=a_phi, mat_idx=1
            )

        # Internal reactor shaft radial stiffener lugs (R = 3.205..3.32)
        kit.add_local_box(
            bm, r=3.26, lat=0.0, z=4.856, dr=0.11, dlat=0.14, dz=0.33, angle=a_phi, mat_idx=1
        )

        if is_hero:
            # Hero beveled flank stiffener gussets outside intake hoods (|lat| >= 1.80 > 1.44, x_r <= 6.260)
            a_theta = kit.theta_k(k)
            for lat_off in (-2.32, -1.86, 1.86, 2.32):
                kit.add_local_box(
                    bm, r=6.165, lat=lat_off, z=4.865, dr=0.068, dlat=0.095, dz=0.21,
                    angle=a_theta, pitch=math.radians(-26.0), mat_idx=1
                )
            # Hero armored prow tread ribs & bolted flange studs strictly inside 7-gon top rim (R_circ=6.720)
            for r_bar, dlat_bar in ((6.36, 0.46), (6.47, 0.40), (6.58, 0.28)):
                kit.add_local_box(
                    bm, r=r_bar, lat=0.0, z=5.041, dr=0.040, dlat=dlat_bar, dz=0.020, angle=a_phi, mat_idx=0
                )
            for r_stud in (6.24, 6.42, 6.56):
                for side in (-1.0, 1.0):
                    p_stud = kit.local_to_world(r_stud, side * 0.34, 5.036, a_phi)
                    kit.add_cylinder_pts(
                        bm,
                        (p_stud.x, p_stud.y, 5.036),
                        (p_stud.x, p_stud.y, 5.051),
                        0.022,
                        0.018,
                        segments=6,
                        mat_idx=1,
                    )

    return kit.finalize_part(
        bm, part_spec=part_spec, section_id=section_id, collection=collection, materials=materials
    )


# ---------------------------------------------------------------------------
# Part 2: seven_intake_hoods
# ---------------------------------------------------------------------------


def _build_seven_intake_hoods(
    part_spec: dict[str, Any],
    section_id: str,
    collection: Any,
    materials: dict[str, Any],
    detail: dict[str, Any],
) -> Any:
    """7 tight-integrated trapezoidal armored intake hoods on theta_k w/ ochre X-braces & cheek fairings.

    Clearances:
    - Everywhere Z in [4.660, 5.512]: x_r >= 6.328 m (strictly >= apothem 6.262 + 0.008 m below Z=5.052,
      and strictly 0.018 m outside lower_reactor_drum R <= 6.310 above Z=5.060).
    - Pulled tighter to x_r = 6.328..7.180 so hoods integrate organically into flared drum & shoulder mantle.
    - Exact flat top deck at Z=5.512 (0.008 m below stabilizer clamp arms Z=5.520).
    - Polar radius R = sqrt(x_r^2 + lat^2) <= 7.235 (< 7.450).
    """
    bm = bmesh.new()
    is_hero = bool(detail.get("is_hero", False))
    n_slats = 7 if is_hero else 4
    n_cheek_louvers = 5 if is_hero else 3

    # Material slots: 0=armor_gunmetal, 1=safety_ochre_yellow, 2=dark_chassis_steel
    for k in range(kit.N_LEGS):
        ang = kit.theta_k(k)

        # 1. Forward-sloping trapezoidal armored intake cowling frame (x_r = 6.328..7.180, Z = 4.660..5.512)
        # Flat rear at x_r=6.328 (0.018 m from lower_reactor_drum R=6.310, 0.066 m from shoulder apothem 6.262).
        # Flat armored top deck at Z=5.512 (x_r=6.328..7.000) seating stabilizer clamp arm saddle at Z=5.520.
        # At front bottom corners (r=7.180, |lat|=0.85): R = sqrt(7.18^2 + 0.85^2) = 7.230 <= 7.45!
        outer_back = [
            (6.328, -0.94, 4.660),
            (6.328,  0.94, 4.660),
            (6.328,  0.90, 5.512),
            (6.328, -0.90, 5.512),
        ]
        inner_back = [
            (6.328, -0.76, 4.765),
            (6.328,  0.76, 4.765),
            (6.328,  0.72, 5.355),
            (6.328, -0.72, 5.355),
        ]
        outer_front = [
            (7.180, -0.85, 4.660),
            (7.180,  0.85, 4.660),
            (7.000,  0.82, 5.512),
            (7.000, -0.82, 5.512),
        ]
        inner_front = [
            (7.180, -0.71, 4.765),
            (7.180,  0.71, 4.765),
            (7.035,  0.68, 5.355),
            (7.035, -0.68, 5.355),
        ]
        _add_local_hollow_frame(
            bm, outer_back, inner_back, outer_front, inner_front, ang,
            outer_mat=0, inner_mat=2, front_mat=0
        )

        # 2. Recessed dark intake plenum backplate & angled horizontal louver slats (mat_idx=2)
        kit.add_local_box(
            bm, r=6.420, lat=0.0, z=5.060, dr=0.07, dlat=1.48, dz=0.58, angle=ang, mat_idx=2
        )
        for si in range(n_slats):
            u = (si + 0.5) / n_slats
            z_s = 4.795 + u * (5.325 - 4.795)
            r_s = 6.76 - u * 0.08
            kit.add_local_box(
                bm, r=r_s, lat=0.0, z=z_s, dr=0.24, dlat=1.38, dz=0.034, angle=ang, pitch=math.radians(18.0), mat_idx=2
            )

        # 3. Iconic bold solid ochre-yellow X-shaped structural cross-brace (mat_idx=1)
        # Chunky central hub + 4 razor-sharp radiating diagonal beams spanning corner-to-corner
        hub_r = 7.045
        hub_z = 5.060
        kit.add_local_box(
            bm, r=hub_r, lat=0.0, z=hub_z, dr=0.14, dlat=0.21, dz=0.19, angle=ang, mat_idx=1
        )
        arm_targets = [
            (7.075, -0.70, 4.780),
            (7.075,  0.70, 4.780),
            (6.990,  0.67, 5.340),
            (6.990, -0.67, 5.340),
        ]
        for tr, tl, tz in arm_targets:
            sx = hub_r + (tr - hub_r) * 0.14
            sl = tl * 0.14
            sz = hub_z + (tz - hub_z) * 0.14
            p0 = kit.local_to_world(sx, sl, sz, ang)
            p1 = kit.local_to_world(tr, tl, tz, ang)
            kit.add_strut_beam(bm, p0, p1, width=0.120, depth=0.120, mat_idx=1)

        # 4. Twin angular chamfered louvered wedge cheek fairings flanking L/R (|lat| in [0.87, 1.42], x_r >= 6.328)
        # Inner root embedded cleanly into cowling cheek wall; max polar R = sqrt(7.05^2 + 0.87^2) = 7.104 <= 7.45!
        for side in (-1.0, 1.0):
            l_in = side * 0.87
            l_out = side * 1.42
            ring_in = [
                kit.local_to_world(6.328, l_in, 4.660, ang),
                kit.local_to_world(7.050, l_in, 4.660, ang),
                kit.local_to_world(6.900, l_in, 5.380, ang),
                kit.local_to_world(6.328, l_in, 5.420, ang),
            ]
            ring_out = [
                kit.local_to_world(6.328, l_out, 4.660, ang),
                kit.local_to_world(6.840, l_out, 4.660, ang),
                kit.local_to_world(6.740, l_out, 5.140, ang),
                kit.local_to_world(6.328, l_out, 5.200, ang),
            ]
            if side > 0:
                kit.add_loft_quad_strip(bm, [ring_in, ring_out], mat_idx=0)
            else:
                kit.add_loft_quad_strip(bm, [ring_out, ring_in], mat_idx=0)

            # Dark cheek louver vent strips crisp along sloped front face of each cheek fairing
            for li in range(n_cheek_louvers):
                u = (li + 0.5) / n_cheek_louvers
                z_l = 4.74 + u * 0.36
                r_l = 6.91 - u * 0.09
                kit.add_local_box(
                    bm, r=r_l, lat=side * 1.18, z=z_l, dr=0.06, dlat=0.35, dz=0.032,
                    angle=ang, pitch=math.radians(15.0), mat_idx=2
                )

            if is_hero:
                # Hero cheek top armor rib + front brow bevel fastener block
                kit.add_local_box(
                    bm, r=6.62, lat=side * 1.12, z=5.27, dr=0.36, dlat=0.08, dz=0.06, angle=ang, mat_idx=2
                )
                kit.add_local_box(
                    bm, r=6.93, lat=side * 0.76, z=5.45, dr=0.14, dlat=0.10, dz=0.05, angle=ang, mat_idx=2
                )

        if is_hero:
            # Hero dark top landing pad strips on Z=5.512 deck (recessed cleanly flush <= 5.512)
            for lat_p in (-0.56, 0.56):
                kit.add_local_box(
                    bm, r=6.64, lat=lat_p, z=5.498, dr=0.56, dlat=0.09, dz=0.026, angle=ang, mat_idx=2
                )

    return kit.finalize_part(
        bm, part_spec=part_spec, section_id=section_id, collection=collection, materials=materials
    )


# ---------------------------------------------------------------------------
# Part 3: lower_reactor_drum
# ---------------------------------------------------------------------------


def _build_lower_reactor_drum(
    part_spec: dict[str, Any],
    section_id: str,
    collection: Any,
    materials: dict[str, Any],
    detail: dict[str, Any],
) -> Any:
    """Flared conical collar with ochre hazard band (Z=5.060..5.532) + ribbed reactor waist (Z=5.532..6.580)."""
    bm = bmesh.new()
    is_hero = bool(detail.get("is_hero", False))
    seg = int(detail.get("seg_ring", 28))
    r_in = 3.20

    # Material slots: 0=dark_chassis_steel, 1=armor_gunmetal, 2=safety_ochre_yellow
    # Single closed watertight revolved profile:
    # - Flared conical base collar: Z=5.060..5.532, R_out=6.310 -> 5.650, with continuous Zone 1 ochre band
    # - Recessed cylindrical reactor waist: Z=5.532..6.580, R_out <= 5.068 (< 5.072, clear of R>=5.080)
    profile = [
        (r_in,  5.060, 0),    # Flat bottom seating face (0.008 m above shoulder deck 5.052)
        (6.310, 5.060, 0),    # Base collar outer rim
        (6.310, 5.125, 0),    # Lower dark collar foot
        (6.245, 5.155, 1),    # Lower gunmetal sloped armor apron
        (6.100, 5.250, 2),    # Iconic Zone 1 continuous safety-ochre hazard trim band (mid-slope!)
        (5.930, 5.360, 1),    # Upper gunmetal sloped armor apron
        (5.740, 5.475, 0),    # Top collar bevel
        (5.650, 5.532, 0),    # Flat annular shelf at Z=5.532 (0.008 m below coolant accumulators 5.540)
        (5.068, 5.532, 0),    # Waist lower structural ring
        (5.068, 5.710, 0),    # Step into lower recessed armor panel band
        (4.960, 5.740, 1),    # Lower recessed gunmetal drum skin
        (4.960, 6.020, 0),    # Step out to mid stiffening belt
        (5.068, 6.045, 0),    # Mid dark structural belt
        (5.068, 6.125, 0),    # Step into upper recessed armor panel band
        (4.960, 6.150, 1),    # Upper recessed gunmetal drum skin
        (4.960, 6.420, 0),    # Step out to upper mating flange
        (5.068, 6.445, 0),    # Upper dark mating flange collar
        (5.068, 6.580, 0),    # Flat top mating flange (0.008 m below upper_reactor_collar 6.588)
        (r_in,  6.580, 0),    # Inner hollow reactor core wall
    ]
    _add_revolved_profile(bm, profile, segments=seg, angle_offset=0.0)

    # Vertical structural stiffeners around the recessed cylindrical waist (strictly R <= 5.068!)
    n_ribs = 28 if is_hero else 14
    for i in range(n_ribs):
        a = 2.0 * math.pi * i / n_ribs
        # Lower bay rib (Z = 5.72..6.04, R = 4.94..5.065)
        kit.add_local_box(
            bm, r=5.002, lat=0.0, z=5.880, dr=0.125, dlat=0.095, dz=0.310, angle=a, mat_idx=0
        )
        # Upper bay rib (Z = 6.13..6.44, R = 4.94..5.065)
        kit.add_local_box(
            bm, r=5.002, lat=0.0, z=6.285, dr=0.125, dlat=0.095, dz=0.300, angle=a, mat_idx=0
        )

    if is_hero:
        # Hero horizontal recessed panel access frames & sloped base collar seam ribs
        for k in range(kit.N_LEGS):
            for base_ang in (kit.theta_k(k), kit.phi_k(k)):
                # Sloped radial stiffener cleat on lower & upper apron (keeping ochre band clean)
                kit.add_local_box(
                    bm, r=6.16, lat=0.0, z=5.19, dr=0.09, dlat=0.11, dz=0.09,
                    angle=base_ang, pitch=math.radians(-56.0), mat_idx=0
                )
                kit.add_local_box(
                    bm, r=5.82, lat=0.0, z=5.41, dr=0.09, dlat=0.11, dz=0.09,
                    angle=base_ang, pitch=math.radians(-56.0), mat_idx=0
                )
                # Recessed armor hatch plates between waist ribs (strictly R <= 5.035)
                a_mid = base_ang + math.pi / 14.0
                kit.add_local_box(
                    bm, r=4.995, lat=0.0, z=5.880, dr=0.075, dlat=0.28, dz=0.20, angle=a_mid, mat_idx=1
                )
                kit.add_local_box(
                    bm, r=4.995, lat=0.0, z=6.285, dr=0.075, dlat=0.28, dz=0.20, angle=a_mid, mat_idx=1
                )

    return kit.finalize_part(
        bm, part_spec=part_spec, section_id=section_id, collection=collection, materials=materials
    )


# ---------------------------------------------------------------------------
# Part 4: upper_reactor_collar
# ---------------------------------------------------------------------------


def _build_upper_reactor_collar(
    part_spec: dict[str, Any],
    section_id: str,
    collection: Any,
    materials: dict[str, Any],
    detail: dict[str, Any],
) -> Any:
    """Tall armored louvered radiator collar Z=6.588..7.620, R_in=3.40, R_out=5.515 w/ 14 armor ribs."""
    bm = bmesh.new()
    is_hero = bool(detail.get("is_hero", False))
    seg = int(detail.get("seg_ring", 28))
    arc_segs = int(detail.get("arc_segs", 3))
    r_in = 3.40

    # Material slots: 0=armor_gunmetal, 1=dark_chassis_steel, 2=safety_ochre_yellow, 3=hydraulic_titanium
    # Single closed watertight U-channel / inverted-L revolved profile:
    # - Inner core cylinder: Z=6.588..7.528, R=3.40..5.070 (clear of coolant gallery R>=5.080)
    # - Wide top terrace cornice: Z=7.528..7.620, R=3.40..5.515 (exact flat top Z=7.620)
    # - Outer radiator shroud ring: Z=6.888..7.528, R_in=5.430 (clear of coolant gallery R<=5.420)
    #   with deep recessed louver cavity (R=5.442 -> 73 mm shadow depth) & crisp twin Zone 2 ochre grooves!
    profile = [
        (r_in,  6.588, 1),    # Bottom flange mating lower_reactor_drum (6.580 + 0.008)
        (5.070, 6.588, 1),    # Inner core outer wall (gallery inner wall)
        (5.070, 7.528, 1),    # Gallery ceiling (0.008 m above coolant pipes Z=7.520)
        (5.430, 7.528, 1),    # Outer shroud inner wall (0.010 m outside gallery R=5.420)
        (5.430, 6.888, 1),    # Outer shroud bottom soffit (0.028 m above stabilizer arms Z=6.860)
        (5.512, 6.888, 1),    # Crisp stepped lower dark armor sill
        (5.512, 6.930, 1),    # Lower sill vertical lip into Zone 2a groove
        (5.485, 6.934, 2),    # Zone 2a: razor-sharp lower thin ochre-yellow horizontal accent groove
        (5.485, 6.968, 1),    # Step inward into deep dark radiator louver cavity
        (5.442, 6.972, 1),    # Deep dark radiator louver backing drum (73 mm recess!)
        (5.442, 7.428, 1),    # Deep louver cavity top step outward to Zone 2b groove
        (5.485, 7.432, 2),    # Zone 2b: razor-sharp upper thin ochre-yellow horizontal accent groove
        (5.485, 7.466, 0),    # Upper groove bevel step out to cornice fascia
        (5.512, 7.470, 0),    # Upper gunmetal shroud fascia
        (5.515, 7.525, 0),    # Wide top thruster-seat cornice fascia
        (5.515, 7.620, 0),    # Exact flat top terrace at Z=7.620 (iface_core_to_thruster)
        (4.720, 7.620, 1),    # Inner dark thruster seat ring
        (r_in,  7.620, 1),    # Inner hollow shaft wall
    ]
    _add_revolved_profile(bm, profile, segments=seg, angle_offset=0.0)

    # 14 bold chunky stepped vertical armor ribs (on theta_k & phi_k) framing 14 deep louver bays,
    # with 28 (std: 2/bay) or 70 (hero: 5/bay) crisp deep vertical radiator louver fins between them.
    n_bays = kit.N_LEGS * 2
    fins_per_bay = 5 if is_hero else 2
    louver_dlat = 0.044 if is_hero else 0.064
    bay_span = 2.0 * math.pi / n_bays
    for bi in range(n_bays):
        a_rib = bi * bay_span
        # Bold chunky vertical armor rib spanning lower sill through upper fascia (R=5.442..5.513)
        kit.add_local_box(
            bm, r=5.4775, lat=0.0, z=7.225, dr=0.071, dlat=0.160, dz=0.670, angle=a_rib, mat_idx=0
        )
        # Machined brushed-titanium cornice clamp block crowning each of the 14 ribs (Z <= 7.618)
        kit.add_local_box(
            bm, r=5.462, lat=0.0, z=7.574, dr=0.100, dlat=0.200 if (bi % 2 == 0) else 0.160,
            dz=0.088, angle=a_rib, mat_idx=3
        )
        if is_hero:
            # Hero stepped outer titanium spine bar on each chunky armor rib
            kit.add_local_box(
                bm, r=5.502, lat=0.0, z=7.200, dr=0.024, dlat=0.065, dz=0.490, angle=a_rib, mat_idx=3
            )

        # Deep vertical radiator louver fins strictly inside the recessed bay between ribs
        for fi in range(fins_per_bay):
            a_fin = a_rib + bay_span * (fi + 1) / (fins_per_bay + 1)
            kit.add_local_box(
                bm, r=5.476, lat=0.0, z=7.200, dr=0.066, dlat=louver_dlat, dz=0.452, angle=a_fin, mat_idx=0
            )
            if is_hero and (fi % 2 == 0):
                kit.add_local_box(
                    bm, r=5.506, lat=0.0, z=7.200, dr=0.014, dlat=0.022, dz=0.440, angle=a_fin, mat_idx=3
                )

    # Lower segmented flange skirt (Z=6.588..6.896, R=5.434..5.512) spanning theta_k arcs,
    # notched cleanly around phi_k to showcase the 7 cryogenic accumulators!
    half_arc = math.radians(16.5)
    for k in range(kit.N_LEGS):
        a_c = kit.theta_k(k)
        kit.add_sector_annulus(
            bm,
            r_in=5.434,
            r_out=5.512,
            z0=6.588,
            z1=6.896,
            a0=a_c - half_arc,
            a1=a_c + half_arc,
            arc_segs=arc_segs,
            mat_idx=0,
            inner_mat_idx=1,
        )
        # Stepped lower vertical pilaster root on theta_k connecting lower skirt to main rib (R <= 5.513)
        kit.add_local_box(
            bm, r=5.478, lat=0.0, z=6.742, dr=0.070, dlat=0.170, dz=0.304, angle=a_c, mat_idx=1
        )
        if is_hero:
            # Hero horizontal louver tie-ring mid-height strictly inside recessed cavity
            kit.add_sector_annulus(
                bm,
                r_in=5.450,
                r_out=5.492,
                z0=7.185,
                z1=7.215,
                a0=a_c - math.pi / kit.N_LEGS + 0.02,
                a1=a_c + math.pi / kit.N_LEGS - 0.02,
                arc_segs=arc_segs,
                mat_idx=1,
            )

    return kit.finalize_part(
        bm, part_spec=part_spec, section_id=section_id, collection=collection, materials=materials
    )


# ---------------------------------------------------------------------------
# Part 5: seven_stabilizer_gantry_arms
# ---------------------------------------------------------------------------


def _build_seven_stabilizer_gantry_arms(
    part_spec: dict[str, Any],
    section_id: str,
    collection: Any,
    materials: dict[str, Any],
    detail: dict[str, Any],
) -> Any:
    """7 articulated cantilevered hydraulic clamp arms on theta_k w/ sloped boom, recessed side truss & angled 6x6 clamp head.

    Strict clearances:
    - Z = 5.520..6.872 (exact 0.008 m above seven_intake_hoods 5.512; strictly <= 6.880 contract Z_max & < 6.888 shroud).
    - For Z >= 6.580: x_r >= 5.535 (> 5.515, strictly clear of upper_reactor_collar).
    - For Z in [5.520, 6.580]: inner waist brace x_r >= 5.090 (> 5.068, clear of lower_reactor_drum waist),
      and base saddle at Z=5.520..5.680 sits at x_r = 6.34..6.96 (well clear of flared collar R <= 5.65).
    - Cantilevered angled forward clamp head: max polar radius R <= 7.540 (< 7.650 contract cylinder bound).
    - Canonical 5-zone ochre discipline: mat_idx=3 (safety_ochre_yellow) is intentionally NOT used on clamp heads.
    """
    bm = bmesh.new()
    is_hero = bool(detail.get("is_hero", False))
    seg_cyl = 12 if is_hero else 8
    seg_rod = 10 if is_hero else 6
    n_cells = 6  # Crisp 6x6 square-grid clamp head in both standard and hero tiers!

    # Material slots: 0=armor_gunmetal, 1=dark_chassis_steel, 2=hydraulic_titanium, 3=safety_ochre_yellow
    for k in range(kit.N_LEGS):
        ang = kit.theta_k(k)

        # 1. Heavy base mounting saddle & pivot clevis resting cleanly at Z=5.520 on each intake hood (x_r = 6.34..6.96)
        kit.add_local_box(
            bm, r=6.650, lat=0.0, z=5.575, dr=0.60, dlat=0.82, dz=0.110, angle=ang, mat_idx=1
        )
        for side in (-1.0, 1.0):
            # Twin heavy trunnion anchor cheek blocks rising to main lower pivot
            kit.add_local_box(
                bm, r=6.620, lat=side * 0.44, z=5.655, dr=0.46, dlat=0.13, dz=0.250, angle=ang, mat_idx=0
            )
        # Main lower brushed-titanium pivot drum
        kit.add_cylinder_pts(
            bm,
            kit.local_to_world(6.620, -0.535, 5.735, ang),
            kit.local_to_world(6.620, 0.535, 5.735, ang),
            0.092,
            0.092,
            segments=seg_cyl,
            mat_idx=2,
        )

        # 2. Distinct cantilevered sloped upper boom (rear collar anchor r=5.545, Z=6.87 -> forward knuckle r=7.06, Z=6.68)
        # Rear collar-anchoring yoke strictly at x_r >= 5.545 (> 5.515 upper_reactor_collar)
        kit.add_local_box(
            bm, r=5.675, lat=0.0, z=6.685, dr=0.26, dlat=0.88, dz=0.355, angle=ang, mat_idx=1
        )
        # Twin sculpted tapered sloped upper boom side-cheek girders (|lat| in [0.24, 0.42])
        boom_rz = [
            (5.555, 6.530),
            (6.020, 6.505),
            (7.040, 6.350),
            (7.100, 6.580),
            (6.980, 6.720),
            (5.840, 6.870),
            (5.555, 6.865),
        ]
        for side in (-1.0, 1.0):
            l0 = 0.24 if side > 0 else -0.42
            l1 = 0.42 if side > 0 else -0.24
            _add_local_rz_prism(bm, boom_rz, l0, l1, ang, mat_idx=0)

        # Recessed dark structural central boom web spine & upper knuckle pivot axle
        boom_web_rz = [
            (5.640, 6.560),
            (6.980, 6.400),
            (6.960, 6.670),
            (5.820, 6.825),
        ]
        _add_local_rz_prism(bm, boom_web_rz, -0.14, 0.14, ang, mat_idx=1)

        # Articulated mid-boom & rear-yoke brushed-titanium trunnion pins
        for pr, pz, prad, plen in (
            (5.760, 6.680, 0.088, 0.475),
            (6.920, 6.545, 0.082, 0.465),
        ):
            kit.add_cylinder_pts(
                bm,
                kit.local_to_world(pr, -plen, pz, ang),
                kit.local_to_world(pr, plen, pz, ang),
                prad,
                prad,
                segments=seg_cyl,
                mat_idx=2,
            )

        # 3. Recessed side hydraulic truss & twin articulated piston linkage (open negative space beneath boom!)
        # Lower waist anchor bracket on lower_reactor_drum waist (x_r = 5.09..5.27, Z = 5.66..5.90, strictly > 5.068!)
        kit.add_local_box(
            bm, r=5.180, lat=0.0, z=5.780, dr=0.18, dlat=0.68, dz=0.24, angle=ang, mat_idx=1
        )
        for side in (-1.0, 1.0):
            # Lower diagonal articulated compression strut from base saddle up to rear waist/mid-boom truss node
            p_sad = kit.local_to_world(6.62, side * 0.34, 5.74, ang)
            p_mid_truss = kit.local_to_world(6.18, side * 0.33, 6.52, ang)
            kit.add_strut_beam(bm, p_sad, p_mid_truss, 0.115, 0.125, mat_idx=0)

            # Inner diagonal hydraulic brace from drum waist up to mid-boom truss node (dark barrel + chrome piston)
            lat_in = side * 0.22
            p_w0 = kit.local_to_world(5.18, lat_in, 5.79, ang)
            p_w_mid = kit.local_to_world(5.72, lat_in, 6.18, ang)
            p_w1 = kit.local_to_world(6.22, lat_in, 6.54, ang)
            kit.add_cylinder_pts(bm, p_w0, p_w_mid, 0.064, 0.064, segments=seg_rod, mat_idx=1)
            kit.add_cylinder_pts(bm, p_w_mid, p_w1, 0.040, 0.040, segments=seg_rod, mat_idx=2)

            # Outer recessed side hydraulic clamp-head actuator piston from base saddle forward to clamp head clevis!
            lat_out = side * 0.39
            p_h0 = kit.local_to_world(6.62, lat_out, 5.74, ang)
            p_h_mid = kit.local_to_world(6.88, lat_out, 6.02, ang)
            p_h1 = kit.local_to_world(7.14, lat_out, 6.26, ang)
            kit.add_cylinder_pts(bm, p_h0, p_h_mid, 0.058, 0.056, segments=seg_rod, mat_idx=1)
            kit.add_cylinder_pts(bm, p_h_mid, p_h1, 0.036, 0.036, segments=seg_rod, mat_idx=2)

            # Horizontal lower tie strut triangulating waist anchor to base saddle
            p_tie0 = kit.local_to_world(5.22, side * 0.28, 5.76, ang)
            p_tie1 = kit.local_to_world(6.50, side * 0.32, 5.66, ang)
            kit.add_strut_beam(bm, p_tie0, p_tie1, 0.072, 0.080, mat_idx=1)

            if is_hero:
                # Machined titanium cylinder gland collars on both inner & outer hydraulic actuators
                kit.add_cylinder_pts(
                    bm,
                    p_w0.lerp(p_w_mid, 0.86),
                    p_w0.lerp(p_w_mid, 1.04),
                    0.078,
                    0.078,
                    segments=seg_rod,
                    mat_idx=2,
                )
                kit.add_cylinder_pts(
                    bm,
                    p_h0.lerp(p_h_mid, 0.86),
                    p_h0.lerp(p_h_mid, 1.04),
                    0.072,
                    0.072,
                    segments=seg_rod,
                    mat_idx=2,
                )
                # Recessed side X-truss diagonal linking waist anchor to lower forward knuckle
                p_x0 = kit.local_to_world(5.20, side * 0.24, 6.18, ang)
                p_x1 = kit.local_to_world(6.05, side * 0.28, 6.56, ang)
                kit.add_strut_beam(bm, p_x0, p_x1, 0.044, 0.048, mat_idx=2)
                # Dorsal brushed-titanium hydraulic feed pipe atop sloped upper boom (strictly Z <= 6.875)
                p_d0 = kit.local_to_world(5.86, side * 0.16, 6.850, ang)
                p_d1 = kit.local_to_world(6.95, side * 0.16, 6.705, ang)
                kit.add_cylinder_pts(bm, p_d0, p_d1, 0.024, 0.024, segments=8, mat_idx=2)

        # 4. Angled forward 6x6 square-grid clamp head (pitched +14 deg forward-downward, R <= 7.54 < 7.65!)
        # Center of angled head housing at (r=7.18, z=6.42); pitched so front grid face angles outward-downward
        head_pitch = math.radians(14.0)
        cp, sp = math.cos(head_pitch), math.sin(head_pitch)

        def _head_pt(du: float, lat_h: float, dv: float) -> Vector:
            # Local frame on pitched head: +du points outward-downward along normal, +dv points upward-outward
            r_w = 7.18 + du * cp + dv * sp
            z_w = 6.42 - du * sp + dv * cp
            return kit.local_to_world(r_w, lat_h, z_w, ang)

        # Sculpted trapezoidal armored clamp head shroud (du = -0.26..+0.14, |lat| = 0.44, dv = -0.25..+0.25)
        r_back = [
            _head_pt(-0.26, -0.44, -0.22),
            _head_pt(-0.26,  0.44, -0.22),
            _head_pt(-0.26,  0.44,  0.22),
            _head_pt(-0.26, -0.44,  0.22),
        ]
        r_front = [
            _head_pt(0.14, -0.40, -0.26),
            _head_pt(0.14,  0.40, -0.26),
            _head_pt(0.14,  0.40,  0.26),
            _head_pt(0.14, -0.40,  0.26),
        ]
        kit.add_loft_quad_strip(bm, [r_back, r_front], mat_idx=0)

        # Recessed dark plenum backplate behind 6x6 grid face (du = 0.14..0.175)
        c_plenum = _head_pt(0.158, 0.0, 0.0)
        kit.add_box(bm, (c_plenum.x, c_plenum.y, c_plenum.z), (0.036, 0.62, 0.44), rot_z=ang, pitch_y=head_pitch, mat_idx=1)

        # Crisp brushed-silver perimeter bezel frame (du = 0.14..0.245 -> max R = hypot(7.42, 0.34) = 7.428 <= 7.65!)
        # Slight du & height offset between horizontal and vertical rails prevents remove_doubles corner welding!
        for dv_b in (-0.230, 0.230):
            cb = _head_pt(0.195, 0.0, dv_b)
            kit.add_box(bm, (cb.x, cb.y, cb.z), (0.105, 0.68, 0.048), rot_z=ang, pitch_y=head_pitch, mat_idx=2)
        for lat_b in (-0.316, 0.316):
            cb = _head_pt(0.193, lat_b, 0.0)
            kit.add_box(bm, (cb.x, cb.y, cb.z), (0.101, 0.048, 0.408), rot_z=ang, pitch_y=head_pitch, mat_idx=2)

        # Crisp 6x6 square-grid mullions (5 vertical + 5 horizontal bars, slightly offset in du for zero coplanar edges)
        bar_t = 0.018 if is_hero else 0.022
        lat_span = 0.584
        dv_span = 0.412
        for ci in range(1, n_cells):
            u = ci / n_cells
            l_pos = -lat_span * 0.5 + u * lat_span
            cv = _head_pt(0.196, l_pos, 0.0)
            kit.add_box(bm, (cv.x, cv.y, cv.z), (0.048, bar_t, dv_span), rot_z=ang, pitch_y=head_pitch, mat_idx=2)
            dv_pos = -dv_span * 0.5 + u * dv_span
            ch = _head_pt(0.214, 0.0, dv_pos)
            kit.add_box(bm, (ch.x, ch.y, ch.z), (0.048, lat_span, bar_t), rot_z=ang, pitch_y=head_pitch, mat_idx=2)

        if is_hero:
            # Hero side clamp-head armor bumper ears & lower hydraulic clevis bracket
            for side in (-1.0, 1.0):
                ce = _head_pt(0.08, side * 0.435, 0.0)
                kit.add_box(bm, (ce.x, ce.y, ce.z), (0.24, 0.055, 0.38), rot_z=ang, pitch_y=head_pitch, mat_idx=1)
                cf = _head_pt(-0.08, side * 0.455, 0.0)
                kit.add_box(bm, (cf.x, cf.y, cf.z), (0.07, 0.032, 0.34), rot_z=ang, pitch_y=head_pitch, mat_idx=2)

    return kit.finalize_part(
        bm, part_spec=part_spec, section_id=section_id, collection=collection, materials=materials
    )


# ---------------------------------------------------------------------------
# Part 6: core_coolant_ring_pipes
# ---------------------------------------------------------------------------


def _build_core_coolant_ring_pipes(
    part_spec: dict[str, Any],
    section_id: str,
    collection: Any,
    materials: dict[str, Any],
    detail: dict[str, Any],
) -> Any:
    """Twin 360 deg cryogenic coolant rings & 7 phi_k accumulators strictly inside R=[5.080, 5.420], Z=[5.540, 7.520]."""
    bm = bmesh.new()
    is_hero = bool(detail.get("is_hero", False))
    seg_major = int(detail.get("seg_ring", 28))
    seg_minor = 12 if is_hero else 6
    seg_cyl = 16 if is_hero else 8

    # Material slots: 0=hydraulic_titanium, 1=dark_chassis_steel, 2=safety_ochre_yellow
    # 1. Twin 360-degree pressurized cryogenic coolant ring manifolds (R in [5.165, 5.335], Z in [6.965, 7.445])
    for z_ring in (7.050, 7.360):
        kit.add_torus_ring(
            bm,
            r_major=5.250,
            r_minor=0.085,
            z_center=z_ring,
            seg_major=seg_major,
            seg_minor=seg_minor,
            mat_idx=0,
        )

    # Ring clamp brackets distributed around the twin manifolds (R in [5.145, 5.355])
    n_clamps = 28 if is_hero else 14
    for i in range(n_clamps):
        a = 2.0 * math.pi * i / n_clamps
        kit.add_local_box(
            bm, r=5.250, lat=0.0, z=7.205, dr=0.205, dlat=0.055, dz=0.495, angle=a, mat_idx=1
        )

    # 2. Seven vertical cylindrical cryogenic pressure accumulators + clamp collars on bisector axes phi_k
    # Center R = 5.25 m, cylinder r = 0.14 m => R in [5.11, 5.39], clamp collars r = 0.156 => R in [5.094, 5.406]
    # Base Z = 5.540 (exact 0.008 m above lower_reactor_drum flared collar shelf Z=5.532!)
    # Upper standoff Z = 7.520 (exact 0.008 m below upper_reactor_collar gallery ceiling Z=7.528!)
    for k in range(kit.N_LEGS):
        a_phi = kit.phi_k(k)
        cx, cy = 5.250 * math.cos(a_phi), 5.250 * math.sin(a_phi)

        # Base mounting flange foot (Z = 5.540..5.615)
        kit.add_cylinder_pts(bm, (cx, cy, 5.540), (cx, cy, 5.615), 0.156, 0.152, segments=seg_cyl, mat_idx=1)

        # Main vertical cryogenic pressure accumulator tank (Z = 5.605..6.955)
        kit.add_cylinder_pts(bm, (cx, cy, 5.605), (cx, cy, 6.955), 0.140, 0.140, segments=seg_cyl, mat_idx=0)

        # Structural clamp collars along accumulator height
        for z0, z1, r_c, m_c in (
            (5.960, 6.040, 0.156, 1),
            (6.210, 6.300, 0.150, 2),  # Ochre cryogenic hazard band
            (6.470, 6.550, 0.156, 1),
            (6.860, 6.960, 0.156, 1),
        ):
            kit.add_cylinder_pts(bm, (cx, cy, z0), (cx, cy, z1), r_c, r_c, segments=seg_cyl, mat_idx=m_c)

        # Upper vertical riser pipe bridging accumulator into both torus manifolds & ceiling pad (Z = 6.950..7.520)
        kit.add_cylinder_pts(bm, (cx, cy, 6.950), (cx, cy, 7.475), 0.068, 0.068, segments=seg_cyl, mat_idx=0)
        kit.add_cylinder_pts(bm, (cx, cy, 7.465), (cx, cy, 7.520), 0.105, 0.105, segments=seg_cyl, mat_idx=1)

        if is_hero:
            # Twin thin auxiliary bypass cryogenic lines flanking each accumulator
            # Check polar radius: sqrt(5.25^2 + 0.185^2) + 0.030 = 5.283 <= 5.42; min = 5.220 >= 5.08!
            for side in (-1.0, 1.0):
                p_bot = kit.local_to_world(5.250, side * 0.185, 5.580, a_phi)
                p_top = kit.local_to_world(5.250, side * 0.185, 7.360, a_phi)
                kit.add_cylinder_pts(bm, p_bot, p_top, 0.030, 0.030, segments=8, mat_idx=0)
            # Single continuous horizontal cross-tie bridge at mid-height (zero shared-endcap non-manifold)
            t0 = kit.local_to_world(5.250, -0.185, 6.510, a_phi)
            t1 = kit.local_to_world(5.250,  0.185, 6.510, a_phi)
            kit.add_cylinder_pts(bm, t0, t1, 0.024, 0.024, segments=8, mat_idx=1)

    return kit.finalize_part(
        bm, part_spec=part_spec, section_id=section_id, collection=collection, materials=materials
    )


# ---------------------------------------------------------------------------
# Section Entrypoint
# ---------------------------------------------------------------------------


_PART_BUILDERS = {
    "heptagonal_shoulder_deck": _build_heptagonal_shoulder_deck,
    "seven_intake_hoods": _build_seven_intake_hoods,
    "lower_reactor_drum": _build_lower_reactor_drum,
    "upper_reactor_collar": _build_upper_reactor_collar,
    "seven_stabilizer_gantry_arms": _build_seven_stabilizer_gantry_arms,
    "core_coolant_ring_pipes": _build_core_coolant_ring_pipes,
}


def build_section(
    section: dict[str, Any],
    collection: Any,
    materials: dict[str, Any],
    interfaces: dict[str, Any],
    seed: int = 42,
    detail: dict[str, Any] | None = None,
) -> list[Any]:
    """Build all 6 parts of `20_reactor_core` deterministically."""
    _ = (interfaces, seed)
    detail_cfg = detail if detail is not None else kit.get_detail_profile("standard")
    section_id = section["id"]
    objs: list[Any] = []
    for part_spec in section.get("parts", []):
        pid = part_spec["id"]
        builder = _PART_BUILDERS.get(pid)
        if builder is None:
            raise KeyError(f"Unknown part_id '{pid}' in section '{section_id}'")
        objs.append(builder(part_spec, section_id, collection, materials, detail_cfg))
    return objs
