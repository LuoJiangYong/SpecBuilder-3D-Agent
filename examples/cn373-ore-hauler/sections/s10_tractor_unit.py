"""Section 10: CN-373 6x6 Tractor Chassis, Front Steer Bogie, Split-Nose Cab, Engine Nacelle & Lighting Stack."""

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
    wsegs = int(detail["wheel_segs"])
    spokes = int(detail["spokes"])
    csegs = int(detail["cyl_segs"])
    tlugs = int(detail["tire_lugs"])
    hbolts = int(detail["hub_bolts"])
    is_hero = bool(detail["is_hero"])
    objs: list[Any] = []

    # -------------------------------------------------------------------------
    # 1. tractor_chassis_axles
    # Slots: 0=cab_dark_armor, 1=tire_rubber, 2=crimson_turbine_rim,
    #        3=dump_ochre_yellow, 4=rail_marker_red, 5=gunmetal_undercarriage, 6=hydraulic_chrome
    # -------------------------------------------------------------------------
    bm = bmesh.new()
    # Twin longitudinal heavy I-beam frame rails:
    # Rear/mid zone (X=1.12..5.96, Z=0.88..1.48) + high-clearance front zone over steer axle (X=5.96..8.76, Z=1.06..1.48)
    for sy in (-0.82, 0.82):
        # Rear/mid web + upper/lower I-beam flanges
        kit.add_box(bm, (3.54, sy, 1.18), (4.84, 0.20, 0.56), mat_idx=5)
        kit.add_box(bm, (3.54, sy, 1.44), (4.84, 0.38, 0.08), mat_idx=0)
        kit.add_box(bm, (3.54, sy, 0.92), (4.84, 0.38, 0.08), mat_idx=5)
        # Front arched I-beam section strictly Z >= 1.06 (clear of front steer axle beam Z <= 0.96 & wheels |Y'| >= 1.22)
        kit.add_box(bm, (7.36, sy, 1.27), (2.82, 0.20, 0.38), mat_idx=5)
        kit.add_box(bm, (7.36, sy, 1.44), (2.82, 0.36, 0.08), mat_idx=0)
        kit.add_box(bm, (7.36, sy, 1.10), (2.82, 0.36, 0.08), mat_idx=5)

    # Transverse heavy crossmembers (avoiding the kingpin turret at X=7.35, r=0.28)
    for cx in (1.28, 2.80, 4.45, 5.88, 8.48):
        kit.add_box(bm, (cx, 0.0, 1.32), (0.22, 1.36, 0.26), mat_idx=5)

    # Front chassis kingpin bolster crossmember: exact bottom Z = 1.460 (+0.008 m above steer kingpin Z = 1.452)
    kit.add_box(bm, (7.35, 0.0, 1.566), (0.76, 1.28, 0.212), mat_idx=5)

    # Upper armored flatbed deck: front cab/nacelle zone strictly topped at Z = 1.672 (X = 3.60..8.96),
    # rear fifth-wheel zone stepped down to Z = 1.664 (X = 1.12..3.62, slightly narrower Y=3.08 -> zero shared edges)
    kit.add_box(bm, (6.28, 0.0, 1.576), (5.36, 3.12, 0.192), mat_idx=0)
    kit.add_box(bm, (2.37, 0.0, 1.572), (2.50, 3.08, 0.184), mat_idx=0)

    # Front wheel-arch armored fenders strictly above steered wheel tops (Z = 1.50..1.668, |Y| = 1.57..2.15, no coplanar overlap w/ deck)
    for sy in (-1.86, 1.86):
        kit.add_box(bm, (7.35, sy, 1.584), (2.58, 0.58, 0.168), mat_idx=0)
        kit.add_box(bm, (7.35, sy + (0.295 if sy > 0 else -0.295), 1.584), (2.42, 0.036, 0.065), mat_idx=4)

    # Side armored fuel/equipment pods between Axle 1 (steered X_min=6.085) & Axle 2 (tire X_max=4.37)
    # Strictly X = 4.48..5.94 -> >= 0.11 m clear on both ends!
    for sy in (-1.78, 1.78):
        kit.add_box(bm, (5.21, sy, 1.14), (1.44, 0.60, 0.78), mat_idx=0)
        kit.add_box(bm, (5.21, sy + (0.31 if sy > 0 else -0.31), 1.26), (1.30, 0.036, 0.20), mat_idx=3)
        kit.add_box(bm, (5.21, sy + (0.31 if sy > 0 else -0.31), 0.94), (1.28, 0.036, 0.065), mat_idx=4)

    # Rear tandem armored fenders & red LED side-rail skirts (X = 1.14..4.42, |Y| = 1.57..2.15)
    for sy in (-1.86, 1.86):
        kit.add_box(bm, (2.78, sy, 1.584), (3.28, 0.58, 0.168), mat_idx=0)
        kit.add_box(bm, (2.78, sy + (0.295 if sy > 0 else -0.295), 1.584), (3.12, 0.04, 0.075), mat_idx=4)
        # Angled wheel-arch mud-splash guard flaps framing rear tandem bogie (clear of tires)
        kit.add_box(bm, (1.16, sy, 1.38), (0.045, 0.56, 0.28), rot_y=math.radians(10.0), mat_idx=1)
        kit.add_box(bm, (4.41, sy, 1.38), (0.045, 0.56, 0.28), rot_y=math.radians(-10.0), mat_idx=1)
        # Tandem walking-beam suspension equalizer bars between Axle 2 (3.65) and Axle 3 (1.95)
        kit.add_box(bm, (2.80, sy * 0.64, 0.76), (1.88, 0.14, 0.16), mat_idx=5)

    # Fifth-wheel saddle reinforced pad (top strictly Z = 1.672, proud above rear deck Z = 1.664)
    kit.add_cylinder_pts(bm, (2.80, 0.0, 1.58), (2.80, 0.0, 1.672), 0.76, 0.72, segments=csegs, mat_idx=5)

    # Front heavy armored dozer bumper (X = 8.74..9.10, strictly ahead of steered front wheel X_max = 8.615)
    kit.add_box(bm, (8.92, 0.0, 1.18), (0.36, 4.24, 0.58), mat_idx=0)
    # Lower angled dozer bash-plate skid (|Y| <= 1.18, X = 8.70..9.08, Z = 0.64..0.92)
    kit.add_prism_xz(
        bm,
        [(8.72, 0.66), (8.94, 0.66), (9.08, 0.90), (8.72, 0.90)],
        -1.18,
        1.18,
        mat_idx=5,
    )
    # Ochre-yellow hazard trim strip on bumper brow
    kit.add_box(bm, (9.085, 0.0, 1.42), (0.03, 4.10, 0.10), mat_idx=3)
    # Central recessed recovery winch drum, steel cable spool wraps & chrome fairlead rollers
    kit.add_cylinder_pts(bm, (8.96, -0.44, 1.16), (8.96, 0.44, 1.16), 0.155, 0.155, segments=csegs, mat_idx=3)
    coil_count = 9 if is_hero else 5
    for ci in range(coil_count):
        cy = -0.34 + ci * (0.68 / max(1, coil_count - 1))
        kit.add_cylinder_pts(bm, (8.96, cy - 0.022, 1.16), (8.96, cy + 0.022, 1.16), 0.178, 0.178, segments=csegs, mat_idx=6)
    kit.add_cylinder_pts(bm, (9.09, -0.46, 1.16), (9.09, 0.46, 1.16), 0.035, 0.035, segments=8, mat_idx=6)
    # Dual heavy forged tow shackles on front bumper (X <= 9.13)
    for ty in (-1.02, 1.02):
        kit.add_box(bm, (9.06, ty, 1.06), (0.14, 0.16, 0.20), mat_idx=2)
        kit.add_cylinder_pts(bm, (9.08, ty - 0.11, 1.02), (9.08, ty + 0.11, 1.02), 0.038, 0.038, segments=8, mat_idx=6)

    # Rear Tandem Drive Axles (Axle 2 at X=3.65, Axle 3 at X=1.95; grounded at Z=0.0)
    for ax in (3.65, 1.95):
        kit.add_cylinder_pts(bm, (ax, -1.62, 0.72), (ax, 1.62, 0.72), 0.165, 0.165, segments=csegs, mat_idx=5)
        kit.add_cylinder_pts(bm, (ax - 0.18, 0.0, 0.72), (ax + 0.18, 0.0, 0.72), 0.25, 0.25, segments=csegs, mat_idx=5)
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
            bm, part_spec=parts["tractor_chassis_axles"], section_id=sid, collection=collection, materials=materials
        )
    )

    # -------------------------------------------------------------------------
    # 2. front_steer_axle_bogie (NEW — Articulation #2 front_axle_steering +/-16 deg around [7.35, 0, 0.72])
    # Slots: 0=gunmetal_undercarriage, 1=tire_rubber, 2=crimson_turbine_rim, 3=cab_dark_armor, 4=hydraulic_chrome
    # -------------------------------------------------------------------------
    bm = bmesh.new()
    ax = 7.35
    # Heavy cast-steel front steer axle beam (Z = 0.56..0.88, strictly below front frame rails Z >= 1.06)
    kit.add_cylinder_pts(bm, (ax, -1.52, 0.72), (ax, 1.52, 0.72), 0.16, 0.16, segments=csegs, mat_idx=0)
    # Front drive differential housing
    kit.add_cylinder_pts(bm, (ax - 0.18, 0.0, 0.72), (ax + 0.18, 0.0, 0.72), 0.24, 0.24, segments=csegs, mat_idx=0)
    # Steering knuckle housings & chrome tie-rod actuator bar behind axle beam
    for sy in (-1.36, 1.36):
        kit.add_box(bm, (ax, sy, 0.74), (0.34, 0.22, 0.34), mat_idx=3)
    kit.add_cylinder_pts(bm, (ax - 0.26, -1.32, 0.64), (ax - 0.26, 1.32, 0.64), 0.042, 0.042, segments=8, mat_idx=4)
    kit.add_cylinder_pts(bm, (ax + 0.22, -1.10, 0.78), (ax + 0.22, 1.10, 0.78), 0.055, 0.055, segments=8, mat_idx=0)
    # Vertical center kingpin turret & upper collar strictly topped at Z = 1.452 (-0.008 m under chassis bolster Z = 1.460)
    # Centered on rotation axis (7.35, 0.0) with r <= 0.34 so +/-16 deg rotation stays completely clear of rails |Y| >= 0.62
    kit.add_cylinder_pts(bm, (ax, 0.0, 0.86), (ax, 0.0, 1.38), 0.24, 0.22, segments=csegs, mat_idx=0)
    kit.add_cylinder_pts(bm, (ax, 0.0, 1.38), (ax, 0.0, 1.452), 0.34, 0.34, segments=csegs, mat_idx=4)
    # Axle 1 dual deep-dish 10-spoke crimson turbine wheels (grounded at Z = 0.0, top Z = 1.44)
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
            hub_mat=3,
            segments=wsegs,
            spokes=spokes,
            tire_lugs=tlugs,
            hub_bolts=hbolts,
        )

    objs.append(
        kit.finalize_part(
            bm, part_spec=parts["front_steer_axle_bogie"], section_id=sid, collection=collection, materials=materials
        )
    )

    # -------------------------------------------------------------------------
    # 3. split_nose_cab_body (Starboard Crew Cab + Central Boarding Canyon w/ Ochre-Orange Ladder + Rear Gantry)
    # Slots: 0=cab_dark_armor, 1=dump_ochre_yellow, 2=cab_armored_glass, 3=hydraulic_chrome,
    #        4=crimson_turbine_rim, 5=boarding_ladder_orange, 6=gunmetal_undercarriage
    # -------------------------------------------------------------------------
    bm = bmesh.new()
    # Starboard (Y = -2.08..-0.28) multi-faceted armored crew cab shell resting at Z = 1.680, roof deck at Z = 4.432
    # (proud roof mounting rail + ochre ID plate sit at Z = 4.432..4.460 with ZERO coplanar overlap!)
    cab_profile = [
        (4.96, 1.680),
        (9.08, 1.680),
        (9.12, 3.05),
        (8.94, 4.18),
        (8.84, 4.432),
        (4.96, 4.432),
    ]
    kit.add_prism_xz(bm, cab_profile, -2.08, -0.28, mat_idx=0)
    # Front roof mounting rail topped strictly at Z = 4.460 (X = 8.48..8.96) so roof lightbar mates at exact 0.008 m (Z = 4.468)
    kit.add_box(bm, (8.72, -1.18, 4.442), (0.48, 1.78, 0.036), mat_idx=6)
    # Rear roof top ochre-yellow identification armor plate (X = 5.14..8.28, Z = 4.426..4.458, cleanly separated from front rail!)
    kit.add_box(bm, (6.71, -1.18, 4.442), (3.14, 1.46, 0.032), mat_idx=1)
    # Side roof rail armor strips for cyan corner beacons (Z_top = 4.460)
    kit.add_box(bm, (7.38, -2.00, 4.442), (0.28, 0.14, 0.036), mat_idx=6)
    # Protruding armored sun visor brow over windshield
    kit.add_prism_xz(
        bm,
        [(8.74, 4.18), (9.16, 4.12), (9.18, 4.24), (8.76, 4.38)],
        -2.04,
        -0.32,
        mat_idx=0,
    )
    # Recessed sloped armored windshield glass + central steel mullion + horizontal blast guard bars + wipers
    win_angle = math.radians(-10.0)
    kit.add_box(bm, (9.03, -1.18, 3.60), (0.09, 1.54, 0.86), rot_y=win_angle, mat_idx=2)
    kit.add_box(bm, (9.08, -1.18, 3.60), (0.06, 0.08, 0.90), rot_y=win_angle, mat_idx=0)
    for bz in (3.32, 3.84):
        kit.add_box(bm, (9.11, -1.18, bz), (0.045, 1.62, 0.048), rot_y=win_angle, mat_idx=6)
    # Dual articulated heavy windshield wiper arms & rubber blades
    for wy in (-1.58, -0.78):
        kit.add_box(bm, (9.11, wy, 3.50), (0.028, 0.032, 0.46), rot_y=win_angle, rot_x=math.radians(16.0), mat_idx=6)
        kit.add_cylinder_pts(bm, (9.12, wy + 0.06, 3.22), (9.16, wy + 0.06, 3.22), 0.026, 0.022, segments=6, mat_idx=3)
    # Starboard side armored viewport window + recessed door frame
    kit.add_box(bm, (7.72, -2.095, 3.60), (1.35, 0.045, 0.72), mat_idx=2)
    kit.add_box(bm, (6.05, -2.095, 3.60), (1.10, 0.045, 0.56), mat_idx=2)
    # UEG ochre-yellow + crimson hazard side stripes along starboard cab
    kit.add_box(bm, (7.02, -2.10, 2.86), (3.94, 0.045, 0.54), mat_idx=1)
    kit.add_box(bm, (7.02, -2.10, 2.50), (3.94, 0.045, 0.14), mat_idx=4)
    # Starboard exterior chrome grab rails & dual-strut heavy wing-mirror assembly
    for gx in (6.82, 8.62):
        kit.add_cylinder_pts(bm, (gx, -2.14, 2.25), (gx, -2.14, 3.45), 0.024, 0.024, segments=8, mat_idx=3)
    for mz in (3.52, 3.92):
        kit.add_cylinder_pts(bm, (8.72, -2.06, mz), (8.78, -2.17, mz), 0.018, 0.018, segments=6, mat_idx=3)
    kit.add_box(bm, (8.78, -2.165, 3.72), (0.11, 0.06, 0.46), mat_idx=0)
    kit.add_box(bm, (8.73, -2.165, 3.72), (0.025, 0.05, 0.40), mat_idx=2)

    # Central deep vertical boarding canyon (Y = -0.26..+0.24, strictly clear of port nacelle Y >= 0.28!)
    kit.add_box(bm, (6.72, -0.02, 1.84), (3.50, 0.48, 0.32), mat_idx=6)
    # Canyon rear bulkhead door & recessed catwalk steps
    kit.add_box(bm, (5.10, -0.02, 3.05), (0.28, 0.48, 2.40), mat_idx=0)
    # Unmistakable OCHRE-ORANGE vertical crew boarding ladder at front of boarding canyon
    for ly in (-0.18, 0.16):
        kit.add_box(bm, (8.62, ly, 3.10), (0.075, 0.055, 2.56), mat_idx=5)
    for rz in range(8):
        kit.add_box(bm, (8.62, -0.01, 1.96 + rz * 0.32), (0.055, 0.32, 0.048), mat_idx=5)
    # Top safety boarding handrail arch
    kit.add_box(bm, (8.40, -0.18, 4.34), (0.48, 0.045, 0.045), mat_idx=5)
    kit.add_box(bm, (8.40, 0.16, 4.34), (0.48, 0.045, 0.045), mat_idx=5)

    # Rear heavy inverted-U roll-bar safety gantry frame behind cab (X = 3.82..4.88, clear of port nacelle X >= 4.96!)
    for gy in (-1.84, 1.84):
        kit.add_box(bm, (4.54, gy, 3.06), (0.38, 0.30, 2.76), mat_idx=0)
        kit.add_box(bm, (4.54, gy + (0.16 if gy > 0 else -0.16), 3.10), (0.18, 0.04, 2.20), mat_idx=1)
    kit.add_box(bm, (4.54, 0.0, 4.38), (0.42, 3.98, 0.28), mat_idx=0)
    kit.add_box(bm, (4.54, 0.0, 4.53), (0.34, 3.60, 0.05), mat_idx=1)
    # Twin rear vertical pressurized cryo/air vessels + protective rack behind gantry
    for ty in (-0.96, 0.96):
        kit.add_cylinder_pts(bm, (4.06, ty, 1.70), (4.06, ty, 3.55), 0.32, 0.32, segments=csegs, mat_idx=3)
        for band_z in (2.15, 2.65, 3.15):
            kit.add_cylinder_pts(bm, (4.06, ty, band_z - 0.04), (4.06, ty, band_z + 0.04), 0.34, 0.34, segments=csegs, mat_idx=0)
    if is_hero:
        # Extra protective gantry mesh cross-bracing & cab step rungs
        for bz in (2.35, 3.25, 3.95):
            kit.add_box(bm, (4.54, 0.0, bz), (0.14, 3.35, 0.10), mat_idx=6)

    objs.append(
        kit.finalize_part(
            bm, part_spec=parts["split_nose_cab_body"], section_id=sid, collection=collection, materials=materials
        )
    )

    # -------------------------------------------------------------------------
    # 4. cab_engine_nacelle_radiator (NEW — Port Offset Diesel-Fusion Engine Pod + Louvers + Twin Exhaust Stacks)
    # Slots: 0=cab_dark_armor, 1=gunmetal_undercarriage, 2=hydraulic_chrome, 3=dump_ochre_yellow, 4=crimson_turbine_rim
    # Strictly X = 4.96..8.94, Y = 0.30..2.15, Z = 1.680..4.64 (0.008 m above chassis deck Z = 1.672)
    # -------------------------------------------------------------------------
    bm = bmesh.new()
    # Main faceted port engine hood body resting at exact Z = 1.680
    hood_profile = [
        (5.04, 1.680),
        (8.88, 1.680),
        (8.92, 2.95),
        (8.62, 3.74),
        (7.70, 3.94),
        (5.04, 3.94),
    ]
    kit.add_prism_xz(bm, hood_profile, 0.32, 2.08, mat_idx=0)
    # Recessed dark radiator intake core behind front slats
    kit.add_box(bm, (8.82, 1.20, 2.68), (0.14, 1.48, 1.62), mat_idx=1)
    # 7 Angled front radiator intake louver slats (signature armored intake grille!)
    louver_tilt = math.radians(18.0)
    for li in range(7):
        lz = 1.98 + li * 0.24
        lx = 8.885 if lz <= 3.00 else (8.885 - (lz - 3.00) * 0.30)
        kit.add_box(bm, (lx, 1.20, lz), (0.09, 1.46, 0.06), rot_y=louver_tilt, mat_idx=2)
    # Vertical side radiator grille frame rails
    for ry in (0.44, 1.96):
        kit.add_box(bm, (8.86, ry, 2.70), (0.12, 0.08, 1.68), mat_idx=1)
    # Port exterior ochre-yellow & crimson hazard accent stripes + recessed engine service louvers
    kit.add_box(bm, (6.96, 2.10, 2.84), (3.62, 0.045, 0.50), mat_idx=3)
    kit.add_box(bm, (6.96, 2.10, 2.50), (3.62, 0.045, 0.13), mat_idx=4)
    for si in range(5):
        kit.add_box(bm, (6.15 + si * 0.42, 2.11, 3.38), (0.28, 0.04, 0.34), mat_idx=1)
    # Upper deck armored cooling hatch & dual heavy cylindrical air cleaner canisters w/ snorkels
    kit.add_box(bm, (6.90, 1.20, 3.98), (2.40, 1.32, 0.10), mat_idx=1)
    for ay in (0.68, 1.72):
        kit.add_cylinder_pts(bm, (5.85, ay, 4.10), (7.35, ay, 4.10), 0.19, 0.19, segments=csegs, mat_idx=1)
        kit.add_cylinder_pts(bm, (7.33, ay, 4.10), (7.52, ay, 4.10), 0.184, 0.12, segments=csegs, mat_idx=2)
        kit.add_cylinder_pts(bm, (5.85, ay, 3.92), (5.85, ay, 4.10), 0.12, 0.12, segments=8, mat_idx=0)
    # Twin vertical chrome-shielded exhaust stacks behind port engine hood (X = 5.26, Y = 1.36 & 1.84, Z = 2.15..4.62)
    for ey in (1.36, 1.84):
        # Lower muffler drum
        kit.add_cylinder_pts(bm, (5.26, ey, 2.18), (5.26, ey, 3.45), 0.17, 0.17, segments=csegs, mat_idx=1)
        # Upper polished chrome exhaust riser + perforated heat-shield collar
        kit.add_cylinder_pts(bm, (5.26, ey, 3.43), (5.26, ey, 4.50), 0.122, 0.122, segments=csegs, mat_idx=2)
        kit.add_cylinder_pts(bm, (5.26, ey, 3.58), (5.26, ey, 4.26), 0.155, 0.155, segments=csegs, mat_idx=2)
        # Angled exhaust rain-deflector tip (kept inside X >= 4.96 and Z <= 4.64)
        kit.add_cylinder_pts(bm, (5.26, ey, 4.46), (5.08, ey, 4.55), 0.112, 0.100, segments=csegs, mat_idx=2)
        if is_hero:
            for cz in (3.72, 3.95, 4.18):
                kit.add_cylinder_pts(bm, (5.26, ey, cz - 0.025), (5.26, ey, cz + 0.025), 0.165, 0.165, segments=csegs, mat_idx=0)

    objs.append(
        kit.finalize_part(
            bm, part_spec=parts["cab_engine_nacelle_radiator"], section_id=sid, collection=collection, materials=materials
        )
    )

    # -------------------------------------------------------------------------
    # 5. tractor_lighting_stack (Front Bumper Quad Floodlights + Roof Lightbar + Twin Cyan Corner Beacons)
    # Slots: 0=headlight_cold_white, 1=cab_cyan_beacon, 2=cab_dark_armor
    # -------------------------------------------------------------------------
    bm = bmesh.new()
    # Roof lightbar mounting chassis strictly at Z = 4.468 (+0.008 m above cab roof Z = 4.460)
    kit.add_box(bm, (8.82, -1.18, 4.534), (0.28, 1.56, 0.132), mat_idx=2)
    # 4 Roof cold-white LED work floodlights
    for ly in (-1.68, -1.35, -1.01, -0.68):
        kit.add_box(bm, (8.98, ly, 4.55), (0.07, 0.22, 0.11), mat_idx=0)
    # Signature twin cyan-blue LED corner cab beacons on roof eaves (+ side marker beacon)
    for bx, by in ((8.82, -2.02), (8.82, -0.34), (7.38, -2.02)):
        kit.add_box(bm, (bx, by, 4.542), (0.18, 0.15, 0.148), mat_idx=2)
        kit.add_box(bm, (bx, by, 4.68), (0.14, 0.12, 0.13), mat_idx=1)
    # Front bumper quad cold-white LED floodlight pods (X = 9.108..9.24, +0.008 m ahead of bumper face X = 9.100)
    for fy in (-1.80, -1.44, 1.44, 1.80):
        kit.add_box(bm, (9.158, fy, 1.18), (0.10, 0.28, 0.22), mat_idx=2)
        kit.add_box(bm, (9.222, fy, 1.18), (0.035, 0.22, 0.16), mat_idx=0)

    objs.append(
        kit.finalize_part(
            bm, part_spec=parts["tractor_lighting_stack"], section_id=sid, collection=collection, materials=materials
        )
    )

    return objs
