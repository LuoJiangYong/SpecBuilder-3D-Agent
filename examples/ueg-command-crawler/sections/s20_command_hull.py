"""Section 20: Pressurized Arctic Command Cabin, Rear Cryo-Reactor Pack & Beacon Lightbar."""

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
    louvers = int(detail["louver_count"])
    objs: list[Any] = []

    # 1. pressurized_command_cabin (X = -0.35..+4.55, Y = -2.05..+2.05, Z = 2.028..3.880)
    # Slots: 0=hull_gunmetal, 1=arctic_insulation, 2=hazard_ochre, 3=armored_glass, 4=brushed_titanium, 5=led_floodlight
    bm = bmesh.new()

    # Main faceted arctic command hull profile extruded along Y (base Z=2.028, top Z=3.820; roof plate caps at Z=3.880)
    hull_profile = [
        (-0.34, 2.028),
        (4.18, 2.028),
        (4.50, 2.480),
        (4.36, 2.940),
        (3.86, 3.660),
        (3.52, 3.820),
        (-0.34, 3.820),
    ]
    kit.add_extruded_xz_polygon(bm, hull_profile, 0.0, 3.56, mat_idx=0)

    # Lower armored hull belly skirt & nose bumper fascia (Z = 2.028..2.66, cleanly distinct Z from hull base)
    kit.add_box(bm, (1.88, 0.0, 2.345), (4.36, 3.92, 0.620), mat_idx=0)

    # Prominent Caterpillar ochre UEG hazard beltline along both flanks & front nose apron
    for sy in (-1.98, 1.98):
        kit.add_box(bm, (1.84, sy, 2.46), (4.16, 0.07, 0.24), mat_idx=2)
    kit.add_box(bm, (4.48, 0.0, 2.44), (0.09, 3.40, 0.20), mat_idx=2)

    # Front nose recessed cold-white bumper floodlights (angled forward on lower nose fascia)
    for ly in (-1.28, -0.82, 0.82, 1.28):
        kit.add_box(bm, (4.48, ly, 2.66), (0.10, 0.30, 0.16), mat_idx=0)
        kit.add_box(bm, (4.52, ly, 2.66), (0.04, 0.24, 0.11), mat_idx=5)

    # Arctic white/light-grey thermal insulation side armor cladding panels (3 modular bays per side!)
    for sy_sign in (-1.0, 1.0):
        y_panel = sy_sign * 1.85
        # 3 distinct chamfered thermal cladding bays divided by dark gunmetal vertical ribs
        for bx in (0.34, 1.54, 2.74):
            kit.add_box(bm, (bx, y_panel, 3.16), (1.02, 0.16, 1.04), mat_idx=1)
        for rx in (-0.26, 0.94, 2.14, 3.32):
            kit.add_box(bm, (rx, sy_sign * 1.88, 3.16), (0.14, 0.22, 1.26), mat_idx=0)
        # Side armored observation windows recessed in forward bay (X = 2.40..3.65, Z = 3.04..3.52)
        kit.add_box(bm, (3.00, sy_sign * 1.93, 3.26), (1.16, 0.08, 0.44), mat_idx=0)
        kit.add_box(bm, (3.00, sy_sign * 1.96, 3.26), (1.04, 0.05, 0.34), mat_idx=3)
        # Side thermal radiator louvers in aft bay (X = -0.10..0.80)
        for li in range(louvers):
            lz = 2.86 + li * (0.64 / max(1, louvers - 1))
            kit.add_box(bm, (0.34, sy_sign * 1.95, lz), (0.82, 0.06, 0.045), rot_x=sy_sign * 0.35, mat_idx=4)
        # Crew side airlock door seam & titanium grab handle in mid bay
        kit.add_box(bm, (1.54, sy_sign * 1.95, 2.94), (0.76, 0.05, 0.88), mat_idx=0)
        kit.add_box(bm, (1.54, sy_sign * 1.97, 3.16), (0.58, 0.04, 0.28), mat_idx=3)
        kit.add_cylinder_pts(
            bm, (1.96, sy_sign * 2.00, 2.66), (1.96, sy_sign * 2.00, 3.16), 0.025, 0.025, segments=csegs, mat_idx=4
        )

    # Recessed 3-pane sloped wraparound armored glass bridge windshield (slope atan2(0.50, 0.72) = 34.8 deg)
    wind_tilt = math.radians(-34.8)
    # Recessed dark gunmetal windshield surround bezel cleanly proud of hull slope
    kit.add_box(bm, (4.13, 0.0, 3.30), (0.10, 3.32, 0.78), rot_y=wind_tilt, mat_idx=0)
    # 3 distinct glossy tinted armored bridge windows proud of bezel
    for wy, ww in ((0.0, 1.32), (-1.14, 0.72), (1.14, 0.72)):
        kit.add_box(bm, (4.19, wy, 3.30), (0.05, ww, 0.60), rot_y=wind_tilt, mat_idx=3)
    # Armored vertical window mullions & dual heavy windshield wiper arms
    for my in (-0.72, 0.72):
        kit.add_box(bm, (4.205, my, 3.30), (0.07, 0.095, 0.74), rot_y=wind_tilt, mat_idx=0)
    for wy in (-0.34, 0.34):
        kit.add_box(bm, (4.23, wy, 3.24), (0.025, 0.032, 0.44), rot_y=wind_tilt, rot_x=math.radians(14.0), mat_idx=4)
    # Protective upper glacial brow visor overhanging windshield (Z = 3.69..3.81, below roof cap)
    kit.add_box(bm, (3.88, 0.0, 3.75), (0.58, 3.46, 0.12), mat_idx=0)
    kit.add_box(bm, (4.18, 0.0, 3.75), (0.05, 3.36, 0.07), mat_idx=2)

    # Single clean reinforced roof deck strictly capped at Z = 3.880 (zero coplanar faces!)
    kit.add_box(bm, (1.82, 0.0, 3.850), (4.26, 3.40, 0.060), mat_idx=0)  # Top exactly Z = 3.880
    # Outboard roof equipment rails & arctic thermal deck fairings cleanly outside main deck plate (|Y| = 1.72..1.90)
    for sy_sign in (-1.0, 1.0):
        kit.add_box(bm, (1.40, sy_sign * 1.76, 3.810), (3.20, 0.18, 0.100), mat_idx=1)
        kit.add_box(bm, (1.40, sy_sign * 1.88, 3.830), (3.44, 0.06, 0.090), mat_idx=2)

    objs.append(
        kit.finalize_part(
            bm, part_spec=parts["pressurized_command_cabin"], section_id=sid, collection=collection, materials=materials
        )
    )

    # 2. rear_reactor_generator_pack (X = -4.75..-0.358, Y = -1.98..+1.98, Z = 2.028..3.720)
    # Slots: 0=hull_gunmetal, 1=arctic_insulation, 2=hazard_ochre, 3=brushed_titanium, 4=beacon_red
    bm = bmesh.new()
    # Chamfered armored cryo-turbine core housing (base strictly Z=2.028, top Z=3.620; zero coplanar overlap!)
    kit.add_frustum_box(
        bm,
        (-2.55, 0.0, 2.028),
        (4.36, 3.82),
        (4.14, 3.44),
        1.592,
        mat_idx=0,
    )
    # Single clean upper reactor roof armor plate (Z = 3.620..3.680)
    kit.add_box(bm, (-2.55, 0.0, 3.650), (4.16, 3.40, 0.060), mat_idx=0)
    # Forward arctic insulation reactor hatch deck (Z = 3.680..3.712, cleanly clear of drill saddle)
    kit.add_box(bm, (-1.28, 0.0, 3.696), (1.36, 2.40, 0.032), mat_idx=1)
    # Raised ochre hazard drill-mast mounting saddle strictly capped at Z = 3.720!
    kit.add_box(bm, (-3.34, 0.0, 3.700), (2.48, 1.88, 0.040), mat_idx=2)

    # Side arctic insulation thermal cowls, exterior cryo-sample locker doors & radiator cooling slats
    for sy_sign in (-1.0, 1.0):
        # Mid cryo-turbine radiator slat bank (X = -2.40..-1.05)
        kit.add_box(bm, (-1.72, sy_sign * 1.84, 2.98), (1.34, 0.14, 1.04), mat_idx=0)
        for li in range(louvers):
            lz = 2.58 + li * (0.80 / max(1, louvers - 1))
            kit.add_box(bm, (-1.72, sy_sign * 1.91, lz), (1.20, 0.06, 0.055), rot_x=sy_sign * 0.35, mat_idx=3)
        # Rear exterior cryo-sample storage lockers with arctic insulation doors & ochre hazard latches
        kit.add_box(bm, (-3.62, sy_sign * 1.84, 2.92), (1.88, 0.16, 1.12), mat_idx=1)
        for lx in (-4.18, -3.62, -3.06):
            kit.add_box(bm, (lx, sy_sign * 1.92, 2.92), (0.44, 0.04, 0.92), mat_idx=0)
            kit.add_box(bm, (lx, sy_sign * 1.94, 2.92), (0.34, 0.03, 0.78), mat_idx=1)
            kit.add_box(bm, (lx + 0.12, sy_sign * 1.95, 2.92), (0.05, 0.025, 0.22), mat_idx=2)
        # Continuous ochre lower hazard belt matching command cabin
        kit.add_box(bm, (-2.55, sy_sign * 1.91, 2.46), (4.24, 0.07, 0.22), mat_idx=2)

    # Prominent external twin brushed-titanium cryo-turbine exhaust stacks & heat shields on forward flanks
    for sy_sign in (-1.0, 1.0):
        sy = sy_sign * 1.76
        kit.add_cylinder_pts(bm, (-0.72, sy, 2.52), (-0.72, sy, 3.720), 0.17, 0.15, segments=csegs, mat_idx=3)
        kit.add_cylinder_pts(bm, (-0.72, sy, 3.42), (-0.72, sy, 3.58), 0.20, 0.20, segments=csegs, mat_idx=0)
        kit.add_box(bm, (-0.72, sy_sign * 1.56, 3.12), (0.34, 0.22, 0.88), mat_idx=0)
        # Secondary brushed-titanium cryo-condenser stack paired just aft
        kit.add_cylinder_pts(bm, (-1.04, sy_sign * 1.72, 2.60), (-1.04, sy_sign * 1.72, 3.56), 0.13, 0.13, segments=csegs, mat_idx=1)

    # Rear bulkhead service hatch, cryo-core chute port & twin red tail-lamp bars
    kit.add_box(bm, (-4.70, 0.0, 2.86), (0.08, 2.80, 1.18), mat_idx=1)
    kit.add_box(bm, (-4.72, 0.0, 2.86), (0.06, 1.24, 0.96), mat_idx=0)
    for ly in (-1.38, 1.38):
        kit.add_box(bm, (-4.72, ly, 2.44), (0.05, 0.42, 0.16), mat_idx=4)

    objs.append(
        kit.finalize_part(
            bm, part_spec=parts["rear_reactor_generator_pack"], section_id=sid, collection=collection, materials=materials
        )
    )

    # 3. hull_beacon_lightbar (X = 3.10..4.20, Y = -1.85..+1.85, Z = 3.888..4.180)
    # Slots: 0=hull_gunmetal, 1=led_floodlight, 2=beacon_amber, 3=beacon_red, 4=hazard_ochre
    bm = bmesh.new()
    # Heavy aerodynamic roof lightbar rail resting strictly at Z = 3.888 (+0.008 m above cabin roof Z=3.880)
    kit.add_box(bm, (3.62, 0.0, 3.938), (0.36, 3.36, 0.100), mat_idx=0)
    # Support feet along X = 3.45..3.85 resting at Z = 3.888
    for fy in (-1.56, -0.58, 0.58, 1.56):
        kit.add_box(bm, (3.62, fy, 3.928), (0.48, 0.18, 0.080), mat_idx=0)
    # Ochre UEG top trim strip
    kit.add_box(bm, (3.54, 0.0, 4.000), (0.14, 2.80, 0.036), mat_idx=4)

    # Quad cold-white LED arctic work floodlights aimed forward (+X)
    for ly in (-1.04, -0.36, 0.36, 1.04):
        kit.add_box(bm, (3.84, ly, 4.03), (0.28, 0.44, 0.18), mat_idx=0)
        kit.add_box(bm, (4.00, ly, 4.03), (0.06, 0.36, 0.12), mat_idx=1)
        # Protective top hood visor
        kit.add_box(bm, (3.92, ly, 4.135), (0.34, 0.48, 0.03), mat_idx=0)

    # Roof corner amber hazard strobes & outboard red aviation clearance beacons
    for sy in (-1.62, 1.62):
        kit.add_cylinder_pts(bm, (3.64, sy, 3.988), (3.64, sy, 4.165), 0.11, 0.095, segments=csegs, mat_idx=2)
        kit.add_cylinder_pts(bm, (3.64, sy, 3.940), (3.64, sy, 3.990), 0.13, 0.13, segments=csegs, mat_idx=0)
    for sy in (-1.72, 1.72):
        kit.add_cylinder_pts(bm, (3.26, sy, 3.888), (3.26, sy, 4.060), 0.075, 0.075, segments=csegs, mat_idx=0)
        kit.add_cylinder_pts(bm, (3.26, sy, 4.060), (3.26, sy, 4.165), 0.068, 0.055, segments=csegs, mat_idx=3)

    objs.append(
        kit.finalize_part(
            bm, part_spec=parts["hull_beacon_lightbar"], section_id=sid, collection=collection, materials=materials
        )
    )

    return objs
