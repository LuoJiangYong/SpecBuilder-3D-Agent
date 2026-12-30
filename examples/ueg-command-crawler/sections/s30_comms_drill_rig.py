"""Section 30: Azimuth Lidar/Comms Dual-Dish Turret & Rear Hinged Cryo-Core Drilling Derrick."""

from __future__ import annotations

import math
from typing import Any

import bmesh  # type: ignore

import kit


def build_section(
    *,
    section: dict[str, Any],
    collection: Any,
    materials: dict[str, Any],
    interfaces: dict[str, Any],
    seed: int = 42,
    detail: dict[str, Any] | None = None,
) -> list[Any]:
    del interfaces, seed
    detail = detail or kit.get_detail_profile("standard")
    parts = {p["id"]: p for p in section["parts"]}
    sid = section["id"]
    csegs = int(detail["cyl_segs"])
    rsegs = int(detail["ring_segs"])
    dsegs = int(detail["dish_segs"])
    drings = int(detail["dish_rings"])
    bays = int(detail["truss_bays"])
    objs: list[Any] = []

    tx, ty = 1.40, 0.0

    # 1. turret_azimuth_ring (X = 0.60..2.20, Y = -0.80..+0.80, Z = 3.888..4.080)
    # Slots: 0=hull_gunmetal, 1=brushed_titanium, 2=hazard_ochre
    bm = bmesh.new()
    # Lower bolted base flange resting strictly at Z = 3.888 (+0.008 m above cabin roof Z=3.880)
    kit.add_cylinder_pts(bm, (tx, ty, 3.888), (tx, ty, 3.968), 0.76, 0.74, segments=rsegs, mat_idx=0)
    # Ochre hazard warning collar band
    kit.add_cylinder_pts(bm, (tx, ty, 3.968), (tx, ty, 4.020), 0.70, 0.70, segments=rsegs, mat_idx=2)
    # Machined titanium upper slewing bearing raceway strictly topped at Z = 4.080!
    kit.add_cylinder_pts(bm, (tx, ty, 4.020), (tx, ty, 4.080), 0.64, 0.62, segments=rsegs, mat_idx=1)
    # Perimeter mounting bolt bosses around flange
    bolt_count = 12 if detail["is_hero"] else 8
    for i in range(bolt_count):
        a = 2.0 * math.pi * i / bolt_count
        bx = tx + 0.71 * math.cos(a)
        by = ty + 0.71 * math.sin(a)
        kit.add_cylinder_pts(bm, (bx, by, 3.940), (bx, by, 4.000), 0.036, 0.036, segments=6, mat_idx=1)
    objs.append(
        kit.finalize_part(
            bm, part_spec=parts["turret_azimuth_ring"], section_id=sid, collection=collection, materials=materials
        )
    )

    # 2. orbital_lidar_turret (X = 0.15..2.65, Y = -1.25..+1.25, Z = 4.088..5.100, pivot=[1.4, 0.0, 4.088])
    # Slots: 0=hull_gunmetal, 1=arctic_insulation, 2=brushed_titanium, 3=hazard_ochre, 4=armored_glass, 5=beacon_amber
    bm = bmesh.new()
    # Slewing turret pedestal base strictly resting at Z = 4.088 (+0.008 m above turret ring Z=4.080)
    kit.add_cylinder_pts(bm, (tx, ty, 4.088), (tx, ty, 4.240), 0.56, 0.52, segments=rsegs, mat_idx=0)
    # Armored octagonal/chamfered sensor turret housing
    kit.add_frustum_box(bm, (tx - 0.04, ty, 4.240), (1.02, 0.94), (0.86, 0.80), 0.52, mat_idx=0)
    # Arctic thermal insulation top cap & rear counterweight electronics pack
    kit.add_box(bm, (tx - 0.04, ty, 4.78), (0.76, 0.74, 0.10), mat_idx=1)
    kit.add_box(bm, (tx - 0.58, ty, 4.50), (0.34, 0.76, 0.42), mat_idx=1)
    kit.add_box(bm, (tx - 0.76, ty, 4.50), (0.04, 0.68, 0.14), mat_idx=3)

    # Forward optical lidar & multi-spectral laser rangefinder turret head (+X) + armored shroud cheeks
    kit.add_box(bm, (tx + 0.56, ty, 4.52), (0.46, 0.66, 0.38), mat_idx=0)
    kit.add_box(bm, (tx + 0.78, ty, 4.52), (0.06, 0.56, 0.28), mat_idx=4)  # Tinted optical viewport
    for sy_sh in (-0.36, 0.36):
        kit.add_box(bm, (tx + 0.66, sy_sh, 4.52), (0.44, 0.055, 0.36), mat_idx=0)
    kit.add_box(bm, (tx + 0.68, ty, 4.725), (0.48, 0.76, 0.045), mat_idx=3)  # Top sensor glare hood
    # Rear armored power/data conduit arches linking counterweight pack into turret base
    for cy in (-0.28, 0.28):
        kit.add_cylinder_pts(bm, (tx - 0.56, cy, 4.32), (tx - 0.42, cy, 4.18), 0.036, 0.036, segments=8, mat_idx=2)
    # Twin titanium lidar optical barrels protruding forward
    for ly in (-0.16, 0.16):
        kit.add_cylinder_pts(bm, (tx + 0.74, ly, 4.52), (tx + 0.94, ly, 4.52), 0.095, 0.085, segments=csegs, mat_idx=2)
        kit.add_cylinder_pts(bm, (tx + 0.93, ly, 4.52), (tx + 0.97, ly, 4.52), 0.068, 0.068, segments=csegs, mat_idx=4)
    # Top turret amber strobe & telemetry whip mast
    kit.add_cylinder_pts(bm, (tx - 0.18, 0.0, 4.82), (tx - 0.18, 0.0, 4.98), 0.06, 0.055, segments=csegs, mat_idx=0)
    kit.add_cylinder_pts(bm, (tx - 0.18, 0.0, 4.98), (tx - 0.18, 0.0, 5.08), 0.055, 0.045, segments=csegs, mat_idx=5)

    # Dual lateral satellite communications parabolic dishes (port primary + starboard secondary)
    # Port (+Y) high-gain orbital uplink dish
    kit.add_cylinder_pts(bm, (tx - 0.06, 0.42, 4.52), (tx - 0.06, 0.74, 4.58), 0.09, 0.075, segments=csegs, mat_idx=0)
    kit.add_box(bm, (tx - 0.06, 0.74, 4.62), (0.24, 0.16, 0.24), mat_idx=3)
    kit.add_parabolic_dish(
        bm,
        (tx - 0.02, 0.76, 4.66),
        (0.75, 0.22, 0.48),
        radius=0.38,
        depth=0.14,
        thickness=0.04,
        segments=dsegs,
        rings=drings,
        front_mat=2,
        back_mat=1,
    )
    # Feedhorn needle on port dish
    kit.add_cylinder_pts(bm, (tx - 0.02, 0.76, 4.66), (tx + 0.26, 0.84, 4.84), 0.025, 0.018, segments=8, mat_idx=0)
    kit.add_cylinder_pts(bm, (tx + 0.24, 0.83, 4.83), (tx + 0.30, 0.85, 4.87), 0.052, 0.036, segments=8, mat_idx=3)

    # Starboard (-Y) secondary deep-space cryo-telemetry dish
    kit.add_cylinder_pts(bm, (tx - 0.06, -0.42, 4.52), (tx - 0.06, -0.74, 4.58), 0.09, 0.075, segments=csegs, mat_idx=0)
    kit.add_box(bm, (tx - 0.06, -0.74, 4.62), (0.24, 0.16, 0.24), mat_idx=3)
    kit.add_parabolic_dish(
        bm,
        (tx - 0.02, -0.76, 4.66),
        (0.75, -0.22, 0.48),
        radius=0.34,
        depth=0.12,
        thickness=0.04,
        segments=dsegs,
        rings=drings,
        front_mat=2,
        back_mat=1,
    )
    kit.add_cylinder_pts(bm, (tx - 0.02, -0.76, 4.66), (tx + 0.24, -0.83, 4.82), 0.024, 0.016, segments=8, mat_idx=0)
    kit.add_cylinder_pts(bm, (tx + 0.22, -0.82, 4.81), (tx + 0.28, -0.84, 4.85), 0.048, 0.034, segments=8, mat_idx=3)

    objs.append(
        kit.finalize_part(
            bm, part_spec=parts["orbital_lidar_turret"], section_id=sid, collection=collection, materials=materials
        )
    )

    # 3. cryo_core_drill_mast (X = -5.20..-2.05, Y = -1.00..+1.00, Z = 3.728..5.080, pivot=[-2.2, 0.0, 3.728])
    # Strictly all vertices satisfy X <= -2.20 and Z >= 3.728 so positive Y-axis rotation (+0..+45 deg)
    # pitches the entire derrick cleanly upward & rearward with mathematically guaranteed ZERO collision!
    # Slots: 0=hazard_ochre, 1=hull_gunmetal, 2=brushed_titanium, 3=beacon_red
    bm = bmesh.new()
    px, pz = -2.20, 3.728

    # Heavy hinge trunnion base plate & twin clevis blocks resting strictly at Z = 3.728 (+0.008 m above reactor Z=3.720)
    kit.add_box(bm, (px - 0.34, 0.0, pz + 0.060), (0.68, 1.56, 0.120), mat_idx=1)
    for sy in (-0.64, 0.64):
        kit.add_box(bm, (px - 0.22, sy, pz + 0.180), (0.42, 0.20, 0.240), mat_idx=1)
        kit.add_cylinder_pts(bm, (px - 0.22, sy - 0.14, pz + 0.22), (px - 0.22, sy + 0.14, pz + 0.22), 0.085, 0.085, segments=csegs, mat_idx=2)

    # 4-chord open industrial truss ice-core drilling derrick angled rearward-upward (~19 deg at stowed 0 deg state)
    # Base chord anchors at X = -2.38, Tip anchors at X = -4.96 (length ~ 2.74 m)
    x0, x1 = -2.38, -4.96
    z0_lo, z0_hi = pz + 0.18, pz + 0.56
    z1_lo, z1_hi = pz + 0.86, pz + 1.24
    y0, y1 = 0.44, 0.36
    chord_r = 0.048
    brace_r = 0.028

    # 4 corner longitudinal truss chords (Caterpillar ochre!)
    corners = [
        ((x0, -y0, z0_lo), (x1, -y1, z1_lo)),  # bottom-starboard
        ((x0,  y0, z0_lo), (x1,  y1, z1_lo)),  # bottom-port
        ((x0, -y0, z0_hi), (x1, -y1, z1_hi)),  # top-starboard
        ((x0,  y0, z0_hi), (x1,  y1, z1_hi)),  # top-port
    ]
    for c0, c1 in corners:
        kit.add_cylinder_pts(bm, c0, c1, chord_r, chord_r, segments=csegs, mat_idx=0)

    def _lerp3(a: tuple[float, float, float], b: tuple[float, float, float], t: float) -> tuple[float, float, float]:
        return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)

    # Cross-frames & X-bracing diagonals along all 4 truss faces
    for bi in range(bays + 1):
        t = bi / bays
        p_bs = _lerp3(corners[0][0], corners[0][1], t)
        p_bp = _lerp3(corners[1][0], corners[1][1], t)
        p_ts = _lerp3(corners[2][0], corners[2][1], t)
        p_tp = _lerp3(corners[3][0], corners[3][1], t)
        # Perimeter frame ring at bay station
        for u, v in ((p_bs, p_bp), (p_bp, p_tp), (p_tp, p_ts), (p_ts, p_bs)):
            kit.add_cylinder_pts(bm, u, v, brace_r, brace_r, segments=6, mat_idx=0)
        if bi < bays:
            tn = (bi + 1) / bays
            n_bs = _lerp3(corners[0][0], corners[0][1], tn)
            n_bp = _lerp3(corners[1][0], corners[1][1], tn)
            n_ts = _lerp3(corners[2][0], corners[2][1], tn)
            n_tp = _lerp3(corners[3][0], corners[3][1], tn)
            # Alternating diagonals on left, right, top, bottom faces
            if bi % 2 == 0:
                diags = ((p_bs, n_ts), (p_bp, n_tp), (p_ts, n_tp), (p_bs, n_bp))
            else:
                diags = ((p_ts, n_bs), (p_tp, n_bp), (p_tp, n_ts), (p_bp, n_bs))
            for u, v in diags:
                kit.add_cylinder_pts(bm, u, v, brace_r * 0.85, brace_r * 0.85, segments=6, mat_idx=1)

    # Twin hydraulic pitch actuator struts flanking the derrick base (X <= -2.20, Z >= 3.728)
    for sy in (-0.64, 0.64):
        p_hyd0 = (px - 0.56, sy, pz + 0.14)
        p_hydm = (px - 1.18, sy, pz + 0.44)
        p_hyd1 = (px - 1.72, sy, pz + 0.68)
        kit.add_cylinder_pts(bm, p_hyd0, p_hydm, 0.082, 0.082, segments=csegs, mat_idx=0)
        kit.add_cylinder_pts(bm, p_hydm, p_hyd1, 0.048, 0.048, segments=csegs, mat_idx=2)
        # Bracket linking hydraulic tip to derrick side chord
        kit.add_box(bm, (px - 1.72, sy * 0.78, pz + 0.68), (0.18, 0.34, 0.16), mat_idx=1)

    # Central rotary ice-core drill motor gearbox, brushed titanium coring barrel & auger head
    d0 = (x0 - 0.10, 0.0, 0.5 * (z0_lo + z0_hi))
    d1 = (x1 - 0.08, 0.0, 0.5 * (z1_lo + z1_hi))
    kit.add_cylinder_pts(bm, d0, d1, 0.115, 0.105, segments=csegs, mat_idx=2)
    # Rotary drive motor block riding mid-mast
    dm = _lerp3(d0, d1, 0.32)
    kit.add_box(bm, dm, (0.48, 0.52, 0.36), rot_y=math.radians(14.0), mat_idx=1)
    kit.add_box(bm, (dm[0], 0.0, dm[2] + 0.14), (0.36, 0.56, 0.10), rot_y=math.radians(14.0), mat_idx=0)
    # Core extraction crown & fluted titanium auger bit tip at mast head (X >= -5.18, Z <= 5.06)
    kit.add_box(bm, (x1, 0.0, 0.5 * (z1_lo + z1_hi)), (0.20, 0.84, 0.48), rot_y=math.radians(14.0), mat_idx=1)
    kit.add_cylinder_pts(bm, d1, (x1 - 0.14, 0.0, 0.5 * (z1_lo + z1_hi) + 0.04), 0.135, 0.055, segments=csegs, mat_idx=2)
    # Masthead red aviation strobe beacon (strictly Z <= 5.06)
    kit.add_cylinder_pts(bm, (x1 + 0.04, 0.0, z1_hi), (x1 + 0.04, 0.0, z1_hi + 0.10), 0.065, 0.052, segments=csegs, mat_idx=3)

    objs.append(
        kit.finalize_part(
            bm, part_spec=parts["cryo_core_drill_mast"], section_id=sid, collection=collection, materials=materials
        )
    )

    return objs
