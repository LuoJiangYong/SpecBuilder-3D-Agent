"""Section 20: CN-373 Fifth-Wheel Coupler, 4-Axle 8-Wheel Trailer Frame & Under-Frame Cryo-Fuel Tanks."""

from __future__ import annotations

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
    wsegs = int(detail["wheel_segs"])
    spokes = int(detail["spokes"])
    csegs = int(detail["cyl_segs"])
    tlugs = int(detail["tire_lugs"])
    hbolts = int(detail["hub_bolts"])
    is_hero = bool(detail["is_hero"])
    objs: list[Any] = []

    # -------------------------------------------------------------------------
    # 1. fifth_wheel_coupler
    # Slots: 0=cab_dark_armor, 1=hydraulic_chrome, 2=dump_ochre_yellow, 3=gunmetal_undercarriage
    # -------------------------------------------------------------------------
    bm = bmesh.new()
    # Heavy circular turntable saddle resting at exact Z = 1.680 (+0.008 m above tractor deck Z = 1.672)
    kit.add_cylinder_pts(bm, (2.80, 0.0, 1.680), (2.80, 0.0, 1.92), 0.66, 0.62, segments=csegs, mat_idx=0)
    kit.add_cylinder_pts(bm, (2.80, 0.0, 1.92), (2.80, 0.0, 2.12), 0.34, 0.32, segments=csegs, mat_idx=1)
    # Locking jaws & side pivot trunnion ears
    for sy in (-0.64, 0.64):
        kit.add_box(bm, (2.80, sy, 1.82), (0.46, 0.16, 0.24), mat_idx=3)
    # Twin heavy boxed gooseneck stabilizer hitch arms running back to X = 1.058 (+0.008 m clear of trailer X = 1.050)
    for sy in (-0.88, 0.88):
        kit.add_box(bm, (1.96, sy, 1.92), (1.80, 0.32, 0.36), mat_idx=0)
        kit.add_box(bm, (1.96, sy, 2.14), (1.76, 0.16, 0.08), mat_idx=2)
        # Diagonal hydraulic steering/damping stabilizer links
        kit.add_cylinder_pts(bm, (2.42, sy * 0.56, 1.90), (1.30, sy * 0.88, 1.90), 0.055, 0.055, segments=8, mat_idx=1)
    # Rear coupler crossbeam bulkhead at X = 1.058..1.38
    kit.add_box(bm, (1.219, 0.0, 1.90), (0.322, 2.16, 0.24), mat_idx=3)
    # Twin arched hydraulic & pneumatic tractor-trailer umbilical jumper hoses w/ chrome quick-couplings
    hose_segs = 6 if is_hero else 4
    for uy, h_mat in ((-0.32, 2), (0.0, 0), (0.32, 2)):
        pts_h = [
            (2.58 - (1.40 * i / hose_segs), uy, 2.08 + 0.16 * (1.0 - (2.0 * i / hose_segs - 1.0) ** 2))
            for i in range(hose_segs + 1)
        ]
        for a_pt, b_pt in zip(pts_h, pts_h[1:]):
            kit.add_cylinder_pts(bm, a_pt, b_pt, 0.032, 0.032, segments=8, mat_idx=h_mat)
        kit.add_cylinder_pts(bm, (1.16, uy, 2.02), (1.16, uy, 2.12), 0.048, 0.048, segments=8, mat_idx=1)

    objs.append(
        kit.finalize_part(
            bm, part_spec=parts["fifth_wheel_coupler"], section_id=sid, collection=collection, materials=materials
        )
    )

    # -------------------------------------------------------------------------
    # 2. trailer_bogie_chassis
    # Slots: 0=cab_dark_armor, 1=tire_rubber, 2=crimson_turbine_rim,
    #        3=dump_ochre_yellow, 4=rail_marker_red, 5=gunmetal_undercarriage
    # -------------------------------------------------------------------------
    bm = bmesh.new()
    # Twin longitudinal main I-beam semi-trailer rails (X = -10.950..+1.050):
    # Strictly bottom at Z = 1.480 across mid-bay (X = -4.45..-1.55) to mate cleanly at +0.008 m above cryo tanks Z = 1.472!
    for sy in (-0.90, 0.90):
        # Upper full-length spine beam (Z = 1.480..1.780)
        kit.add_box(bm, (-4.95, sy, 1.630), (11.98, 0.36, 0.300), mat_idx=5)
        # Deeper end-section suspension subframes outside the tank bay (front X=-1.52..+1.02, rear X=-10.92..-4.48)
        kit.add_box(bm, (-0.25, sy, 1.28), (2.54, 0.38, 0.42), mat_idx=5)
        kit.add_box(bm, (-7.70, sy, 1.28), (6.44, 0.38, 0.42), mat_idx=5)

    # Transverse heavy crossmembers framing the mid-bay tank well
    for cx in (0.85, -1.52, -4.48, -6.10, -7.80, -9.80, -10.80):
        kit.add_box(bm, (cx, 0.0, 1.64), (0.24, 1.60, 0.28), mat_idx=5)

    # Upper flatbed deck topped strictly at Z = 1.980 for iface_trailer_to_bed & iface_trailer_to_rams
    kit.add_box(bm, (-4.95, 0.0, 1.880), (12.00, 3.92, 0.200), mat_idx=0)
    # Outrigger hydraulic lift clevis shelves ahead of Axle 4 (X = 0.22..0.86, |Y| = 1.92..2.24, Z_top = 1.980)
    for sy in (-2.08, 2.08):
        kit.add_box(bm, (0.45, sy, 1.820), (0.64, 0.32, 0.320), mat_idx=5)

    # Ribbed wheel-arch mudguards over Axle 4 (-0.75) and Tridem Axles 5-7 (-5.25..-8.65), Z = 1.50..1.78
    for sy in (-1.82, 1.82):
        # Lead Axle 4 arch
        kit.add_box(bm, (-0.75, sy, 1.64), (1.56, 0.64, 0.24), mat_idx=0)
        # Tridem Axles 5-7 full-span ribbed mudguard
        kit.add_box(bm, (-6.95, sy, 1.64), (5.04, 0.64, 0.24), mat_idx=0)
        for rx in (-9.35, -7.80, -6.10, -4.55, -1.45, -0.05):
            kit.add_box(bm, (rx, sy + (0.32 if sy > 0 else -0.32), 1.64), (0.14, 0.06, 0.26), mat_idx=5)
        # Tridem suspension walking-beam equalizer bars connecting Axles 5, 6, 7
        kit.add_box(bm, (-6.95, sy * 0.64, 0.78), (3.80, 0.14, 0.18), mat_idx=5)

    # Full-length trailer side-rail ochre-yellow hazard trim & bright red LED clearance light strips
    for sy in (-1.98, 1.98):
        kit.add_box(bm, (-4.95, sy, 1.86), (11.86, 0.06, 0.16), mat_idx=3)
        kit.add_box(bm, (-4.95, sy + (0.045 if sy > 0 else -0.045), 1.72), (11.68, 0.04, 0.075), mat_idx=4)

    # Rear hinge saddle structural gusset brackets underneath deck at X = -10.95..-10.55 (no coplanar overlap w/ deck)
    for sy in (-1.12, 1.12):
        kit.add_box(bm, (-10.75, sy, 1.66), (0.40, 0.36, 0.22), mat_idx=5)

    # 4 Trailer Axles / 8 Heavy Mining Wheels (Axle 4 lead + Axles 5-6-7 tridem, grounded at Z = 0.0)
    for ax in (-0.75, -5.25, -6.95, -8.65):
        kit.add_cylinder_pts(bm, (ax, -1.62, 0.72), (ax, 1.62, 0.72), 0.165, 0.165, segments=csegs, mat_idx=5)
        kit.add_cylinder_pts(bm, (ax - 0.16, 0.0, 0.72), (ax + 0.16, 0.0, 0.72), 0.23, 0.23, segments=csegs, mat_idx=5)
        for wy in (-1.76, 1.76):
            kit.add_mining_wheel(
                bm,
                x=ax,
                y_center=wy,
                z_center=0.72,
                radius=0.72,
                width=0.56,
                tire_mat=1,
                rim_mat=2,
                hub_mat=0,
                segments=wsegs,
                spokes=spokes,
                tire_lugs=tlugs,
                hub_bolts=hbolts,
            )

    objs.append(
        kit.finalize_part(
            bm, part_spec=parts["trailer_bogie_chassis"], section_id=sid, collection=collection, materials=materials
        )
    )

    # -------------------------------------------------------------------------
    # 3. chassis_cryo_fuel_tanks (NEW — Under-Frame Cryo-Fuel Tanks, Hydraulic Reservoir, Air Bottles & Spare Wheel Cradle)
    # Slots: 0=gunmetal_undercarriage, 1=cab_dark_armor, 2=dump_ochre_yellow,
    #        3=hydraulic_chrome, 4=tire_rubber, 5=crimson_turbine_rim
    # Mounted strictly in mid-bay X = -4.35..-1.65, Z = 0.52..1.472 (-0.008 m under trailer rails Z = 1.480)
    # -------------------------------------------------------------------------
    bm = bmesh.new()
    # Upper mounting hanger beams (Z = 1.36..1.460) + proud twin longitudinal mating pads (Z_top = 1.472)
    # directly under trailer main I-beams (Z = 1.480 -> exact 0.008 m standoff, zero coplanar overlap)
    for hx in (-4.18, -3.00, -1.82):
        kit.add_box(bm, (hx, 0.0, 1.410), (0.24, 3.62, 0.100), mat_idx=0)
    for my in (-0.90, 0.90):
        kit.add_box(bm, (-3.00, my, 1.422), (2.40, 0.32, 0.100), mat_idx=0)
    for hy in (-1.44, 1.44):
        kit.add_box(bm, (-3.00, hy, 1.34), (2.56, 0.22, 0.12), mat_idx=0)

    # Starboard (Y < 0): Armored cryo-fuel saddle tank assembly with hazard rub bars & filler neck
    kit.add_box(bm, (-3.00, -1.48, 1.00), (2.58, 0.78, 0.66), mat_idx=1)
    kit.add_box(bm, (-3.00, -1.89, 1.04), (2.42, 0.05, 0.22), mat_idx=2)
    for strap_x in (-4.05, -3.35, -2.65, -1.95):
        kit.add_box(bm, (strap_x, -1.48, 1.00), (0.08, 0.82, 0.70), mat_idx=0)
    kit.add_cylinder_pts(bm, (-2.05, -1.86, 1.24), (-2.05, -1.94, 1.24), 0.075, 0.075, segments=8, mat_idx=3)

    # Port (Y > 0): Cylindrical hydraulic reservoir drum (forward) + stacked compressed-air accumulator bottles (rear)
    kit.add_cylinder_pts(bm, (-2.96, 1.48, 1.00), (-1.72, 1.48, 1.00), 0.33, 0.33, segments=csegs, mat_idx=0)
    for band_x in (-2.76, -2.34, -1.92):
        kit.add_cylinder_pts(bm, (band_x - 0.04, 1.48, 1.00), (band_x + 0.04, 1.48, 1.00), 0.355, 0.355, segments=csegs, mat_idx=3)
    # Armored rub rail guarding hydraulic drum
    kit.add_box(bm, (-2.34, 1.88, 1.00), (1.26, 0.06, 0.16), mat_idx=2)
    # 4 Stacked compressed-air accumulator bottles (2x2 array at X = -4.28..-3.12, Y = 1.24 & 1.64, Z = 0.82 & 1.18)
    for by in (1.24, 1.64):
        for bz in (0.82, 1.18):
            kit.add_cylinder_pts(bm, (-4.28, by, bz), (-3.14, by, bz), 0.145, 0.145, segments=csegs, mat_idx=3)
            kit.add_cylinder_pts(bm, (-4.32, by, bz), (-4.26, by, bz), 0.08, 0.140, segments=csegs, mat_idx=2)
    # Rear manifold end-bracket clamping all 4 air bottles
    kit.add_box(bm, (-3.14, 1.44, 1.00), (0.12, 0.72, 0.66), mat_idx=1)

    # Center Belly (Y = -0.80..+0.80): Under-slung heavy spare mining wheel cradle + horizontal spare OTR tire & crimson rim
    for cy in (-0.76, 0.76):
        kit.add_box(bm, (-3.00, cy, 0.96), (1.76, 0.10, 0.76), mat_idx=0)
    kit.add_box(bm, (-3.00, 0.0, 0.54), (1.72, 1.62, 0.07), mat_idx=0)
    kit.add_mining_wheel(
        bm,
        x=-3.00,
        y_center=0.0,
        z_center=0.88,
        radius=0.66,
        width=0.52,
        tire_mat=4,
        rim_mat=5,
        hub_mat=1,
        segments=wsegs,
        spokes=spokes,
        axis_vertical=True,
    )
    if is_hero:
        # Hydraulic supply lines connecting reservoir & air bottles
        kit.add_cylinder_pts(bm, (-3.14, 1.44, 1.32), (-1.78, 1.44, 1.32), 0.032, 0.032, segments=8, mat_idx=3)

    objs.append(
        kit.finalize_part(
            bm, part_spec=parts["chassis_cryo_fuel_tanks"], section_id=sid, collection=collection, materials=materials
        )
    )

    return objs
