"""Section 30: CN-373 6-Bay Ribbed Ore Dump Bed, 33-Deg Chrome Hydraulic Rams, Rear Bumper & Swinging Tailgate."""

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
    csegs = int(detail["cyl_segs"])
    is_hero = bool(detail["is_hero"])
    objs: list[Any] = []

    # -------------------------------------------------------------------------
    # 1. ore_dump_hopper_bed (Articulation #1 dump_bed_hydraulic_tilt 0..36 deg around [-10.78, 0.0, 2.02])
    # Slots: 0=dump_ochre_yellow, 1=cab_dark_armor, 2=crimson_turbine_rim,
    #        3=hydraulic_chrome, 4=gunmetal_undercarriage
    # Base rests strictly at Z = 1.988 (+0.008 m above trailer deck Z = 1.980).
    # All lower geometry stays X >= -10.76 (clear during 32 deg tilt!).
    # Upper rear tailgate hinge bosses reach exact X = -10.792 at Z = 4.44..4.66 (+0.008 m from swing gate X = -10.800).
    # -------------------------------------------------------------------------
    bm = bmesh.new()
    # Twin longitudinal under-bed subframe runners resting at Z = 1.988
    for sy in (-1.12, 1.12):
        kit.add_box(bm, (-4.94, sy, 2.118), (11.64, 0.30, 0.260), mat_idx=4)
    # Matte charcoal-black V-beveled lower hopper belly (X = -10.76..+0.88, Z = 2.06..2.92)
    kit.add_tapered_box(
        bm,
        z0=2.06,
        z1=2.92,
        x0_bot=-10.74,
        x1_bot=0.86,
        y0_bot=-1.46,
        y1_bot=1.46,
        x0_top=-10.76,
        x1_top=0.88,
        y0_top=-1.84,
        y1_top=1.84,
        mat_idx=1,
    )
    # Signature dark crimson lower bevel stripe
    for sy in (-1.82, 1.82):
        kit.add_box(bm, (-4.94, sy, 2.82), (11.44, 0.045, 0.14), mat_idx=2)

    # Hollow open-top yellow-ochre upper 6-bay mining hopper walls (Z = 2.92..4.88, |Y| <= 1.86)
    for sy in (-1.73, 1.73):
        kit.add_box(bm, (-4.94, sy, 3.90), (11.64, 0.24, 1.96), mat_idx=0)
        # Top tubular gunwale rail along upper hopper edge
        kit.add_box(bm, (-4.94, sy, 4.90), (11.68, 0.30, 0.10), mat_idx=0)
    # Front armored bulkhead wall (Y=±1.825 cleanly embedded inside side walls Y=±1.61..±1.85 -> zero shared edge)
    kit.add_box(bm, (0.74, 0.0, 3.90), (0.26, 3.65, 1.96), mat_idx=0)
    # Rear sloped floor spill lip (open dump mouth above Z=3.14 closed by swinging rear tailgate!)
    kit.add_box(bm, (-10.56, 0.0, 3.00), (0.40, 3.70, 0.26), mat_idx=1)
    # Inner steel hopper floor + longitudinal & transverse heavy interior wear ribs + angled corner gussets!
    kit.add_box(bm, (-4.94, 0.0, 2.98), (11.24, 3.24, 0.18), mat_idx=1)
    for wy in (-1.20, -0.60, 0.0, 0.60, 1.20):
        kit.add_box(bm, (-4.94, wy, 3.11), (10.90, 0.09, 0.10), mat_idx=4)
    for wx in (-9.40, -7.60, -5.80, -4.00, -2.20, -0.40):
        kit.add_box(bm, (wx, 0.0, 3.09), (0.10, 3.16, 0.07), mat_idx=4)
        for side in (-1.0, 1.0):
            # Interior side-wall ore-impact deflector gusset knees bridging floor to side walls
            kit.add_box(bm, (wx, side * 1.48, 3.28), (0.10, 0.24, 0.36), rot_x=side * 0.58, mat_idx=4)
            # Upper internal wall reinforcement rub bar below gunwale
            kit.add_box(bm, (wx, side * 1.59, 4.38), (0.12, 0.06, 0.84), mat_idx=1)

    # Upper rear tailgate hinge bosses reaching exact X = -10.792 (mating with swing gate at X = -10.800)
    for hy in (-1.70, 1.70):
        kit.add_box(bm, (-10.716, hy, 4.55), (0.152, 0.30, 0.26), mat_idx=4)
        kit.add_cylinder_pts(bm, (-10.72, hy - 0.18, 4.55), (-10.72, hy + 0.18, 4.55), 0.055, 0.055, segments=8, mat_idx=3)
    # Rear upper tie arch beam over dump mouth (Z = 4.62..4.92, X = -10.76..-10.52)
    kit.add_box(bm, (-10.64, 0.0, 4.78), (0.24, 3.74, 0.28), mat_idx=0)

    # EXACT 7 chunky tapered external vertical ribs framing 6 recessed latched bays per side!
    rib_xs = [-10.60 + i * (11.30 / 6.0) for i in range(7)]
    for rx in rib_xs:
        for side in (-1.0, 1.0):
            # Tapered vertical rib: thicker at base, sleeker at top, strictly |Y| <= 1.95
            y_in = side * 1.84
            y_out_bot = side * 1.955
            y_out_top = side * 1.925
            y0_b, y1_b = (y_in, y_out_bot) if side > 0 else (y_out_bot, y_in)
            y0_t, y1_t = (y_in, y_out_top) if side > 0 else (y_out_top, y_in)
            kit.add_tapered_box(
                bm,
                z0=2.88,
                z1=4.90,
                x0_bot=rx - 0.15,
                x1_bot=rx + 0.15,
                y0_bot=y0_b,
                y1_bot=y1_b,
                x0_top=rx - 0.11,
                x1_top=rx + 0.11,
                y0_top=y0_t,
                y1_top=y1_t,
                mat_idx=0,
            )
            # Lower charcoal rib gusset foot
            kit.add_box(bm, (rx, side * 1.89, 2.80), (0.34, 0.13, 0.20), mat_idx=1)

    # 6 Recessed side latch pockets + twin chrome locking bars per side between the 7 ribs
    for bi in range(6):
        bx = 0.5 * (rib_xs[bi] + rib_xs[bi + 1])
        for side in (-1.0, 1.0):
            kit.add_box(bm, (bx, side * 1.865, 3.52), (1.16, 0.04, 0.86), mat_idx=1)
            kit.add_box(bm, (bx, side * 1.885, 3.92), (1.12, 0.03, 0.07), mat_idx=4)
            kit.add_box(bm, (bx - 0.30, side * 1.895, 3.12), (0.11, 0.045, 0.28), mat_idx=3)
            kit.add_box(bm, (bx + 0.30, side * 1.895, 3.12), (0.11, 0.045, 0.28), mat_idx=3)
            if is_hero:
                # Pocket corner tie-down bolts & upper reinforcement rib
                kit.add_box(bm, (bx, side * 1.88, 4.46), (1.16, 0.045, 0.12), mat_idx=0)

    # Angled forward gooseneck cab-guard canopy overhanging fifth-wheel zone (X = +0.74..+3.42, Z = 4.18..4.95)
    brow_profile = [
        (0.74, 4.24),
        (1.96, 4.44),
        (3.42, 4.62),
        (3.42, 4.86),
        (2.15, 4.95),
        (0.74, 4.95),
    ]
    kit.add_prism_xz(bm, brow_profile, -1.84, 1.84, mat_idx=0)
    # Underside steel gusset ribs supporting the gooseneck canopy
    for gy in (-1.40, -0.52, 0.52, 1.40):
        kit.add_prism_xz(
            bm,
            [(0.78, 3.96), (2.25, 4.46), (2.25, 4.56), (0.78, 4.30)],
            gy - 0.06,
            gy + 0.06,
            mat_idx=1,
        )

    objs.append(
        kit.finalize_part(
            bm, part_spec=parts["ore_dump_hopper_bed"], section_id=sid, collection=collection, materials=materials
        )
    )

    # -------------------------------------------------------------------------
    # 2. twin_hydraulic_lift_rams (Multi-stage polished chrome 33-deg telescopic hydraulic lift pistons)
    # Slots: 0=dump_ochre_yellow, 1=hydraulic_chrome, 2=cab_dark_armor, 3=gunmetal_undercarriage
    # Strictly outside |Y| >= 1.985 m (clear of dump bed |Y| <= 1.96 m during 0..32 deg lift!)
    # -------------------------------------------------------------------------
    bm = bmesh.new()
    for side in (-1.0, 1.0):
        sy = side * 2.12
        # Lower clevis trunnion mount block resting at exact Z = 1.988 (+0.008 m above trailer shelf Z = 1.980)
        kit.add_box(bm, (0.45, sy, 2.118), (0.42, 0.25, 0.260), mat_idx=2)
        kit.add_cylinder_pts(bm, (0.45, sy - 0.14, 2.18), (0.45, sy + 0.14, 2.18), 0.055, 0.055, segments=8, mat_idx=1)
        # Stage 1: Heavy yellow-ochre outer barrel cylinder angled ~33 deg upward-rearward
        p0 = (0.42, sy, 2.18)
        p_s1 = (-0.78, sy, 2.92)
        p_s2 = (-1.66, sy, 3.36)
        p_s3 = (-2.48, sy, 3.74)
        kit.add_cylinder_pts(bm, p0, p_s1, 0.148, 0.148, segments=csegs, mat_idx=0)
        # Gland seal collar on Stage 1
        kit.add_cylinder_pts(bm, (-0.70, sy, 2.87), (-0.82, sy, 2.94), 0.168, 0.168, segments=csegs, mat_idx=3)
        # Stage 2: Polished chrome intermediate telescopic sleeve
        kit.add_cylinder_pts(bm, p_s1, p_s2, 0.114, 0.114, segments=csegs, mat_idx=1)
        kit.add_cylinder_pts(bm, (-1.60, sy, 3.33), (-1.70, sy, 3.38), 0.132, 0.132, segments=csegs, mat_idx=3)
        # Stage 3: Polished chrome inner piston rod
        kit.add_cylinder_pts(bm, p_s2, p_s3, 0.080, 0.080, segments=csegs, mat_idx=1)
        # Upper trunnion clevis head + pin
        kit.add_box(bm, (-2.50, sy, 3.74), (0.28, 0.22, 0.20), mat_idx=2)
        kit.add_cylinder_pts(bm, (-2.50, sy - 0.13, 3.74), (-2.50, sy + 0.13, 3.74), 0.05, 0.05, segments=8, mat_idx=1)
        # Hydraulic pressure & return hose manifold block + twin armored feed pipes along outboard flank
        kit.add_box(bm, (0.36, sy + side * 0.15, 2.34), (0.22, 0.08, 0.16), mat_idx=3)
        kit.add_cylinder_pts(
            bm, (0.32, sy + side * 0.16, 2.36), (-0.72, sy + side * 0.16, 2.98), 0.026, 0.026, segments=8, mat_idx=1
        )
        kit.add_cylinder_pts(
            bm, (0.38, sy + side * 0.16, 2.28), (-0.66, sy + side * 0.16, 2.90), 0.026, 0.026, segments=8, mat_idx=2
        )
        if is_hero:
            # Clamp collars securing manifold pipes to outer barrel
            for t in (0.30, 0.65):
                cx = p0[0] + t * (p_s1[0] - p0[0])
                cz = p0[2] + t * (p_s1[2] - p0[2])
                kit.add_box(bm, (cx, sy + side * 0.12, cz), (0.08, 0.14, 0.24), mat_idx=3)

    objs.append(
        kit.finalize_part(
            bm, part_spec=parts["twin_hydraulic_lift_rams"], section_id=sid, collection=collection, materials=materials
        )
    )

    # -------------------------------------------------------------------------
    # 3. trailer_rear_tailgate (Rear Armored Crash Bumper, Mudflaps, Quad Tail/Brake Lamps & Tow Pintle)
    # Slots: 0=cab_dark_armor, 1=dump_ochre_yellow, 2=rail_marker_red, 3=tire_rubber, 4=gunmetal_undercarriage
    # -------------------------------------------------------------------------
    bm = bmesh.new()
    # Main rear armored crash bumper beam at X = -11.52..-10.958 (exact 0.008 m clear of trailer rear beam X = -10.950)
    kit.add_box(bm, (-11.239, 0.0, 1.66), (0.562, 4.24, 0.52), mat_idx=0)
    # Upper ochre-yellow hazard deflector strip
    kit.add_box(bm, (-11.535, 0.0, 1.82), (0.05, 4.02, 0.14), mat_idx=1)
    # Lower steel underride guard bar
    kit.add_box(bm, (-11.34, 0.0, 1.32), (0.20, 3.60, 0.14), mat_idx=4)
    # Dual heavy hanging rubber mudflaps behind rear tridem tires (strictly Z >= 1.16 inside section envelope!)
    for my in (-1.76, 1.76):
        kit.add_box(bm, (-11.06, my, 1.29), (0.06, 0.62, 0.26), mat_idx=3)
    # Quad recessed red tail/brake lamps with armored steel cages
    for ly in (-1.72, -1.32, 1.32, 1.72):
        kit.add_box(bm, (-11.55, ly, 1.56), (0.08, 0.30, 0.16), mat_idx=4)
        kit.add_box(bm, (-11.585, ly, 1.56), (0.035, 0.24, 0.11), mat_idx=2)
    # Central forged rear tow pintle hook & flanking D-ring recovery mounts
    kit.add_box(bm, (-11.55, 0.0, 1.56), (0.14, 0.32, 0.24), mat_idx=4)
    kit.add_cylinder_pts(bm, (-11.62, -0.09, 1.56), (-11.62, 0.09, 1.56), 0.042, 0.042, segments=8, mat_idx=4)
    for sy in (-0.54, 0.54):
        kit.add_box(bm, (-11.56, sy, 1.56), (0.12, 0.12, 0.16), mat_idx=1)

    objs.append(
        kit.finalize_part(
            bm, part_spec=parts["trailer_rear_tailgate"], section_id=sid, collection=collection, materials=materials
        )
    )

    # -------------------------------------------------------------------------
    # 4. rear_tailgate_swing_gate (NEW — Articulation #3 rear_tailgate_swing 0..40 deg around [-10.78, 0.0, 4.55])
    # Slots: 0=dump_ochre_yellow, 1=cab_dark_armor, 2=crimson_turbine_rim,
    #        3=hydraulic_chrome, 4=gunmetal_undercarriage
    # Strictly X <= -10.800 (exact 0.008 m clear of bed hinge bosses X = -10.792) and Z <= 4.550 so 0..40 deg swings
    # cleanly outward rearward with zero collision!
    # -------------------------------------------------------------------------
    bm = bmesh.new()
    # Heavy armored ochre-yellow retaining tailgate panel (X = -10.962..-10.804, Y = -1.76..+1.76, Z = 3.08..4.546)
    kit.add_box(bm, (-10.883, 0.0, 3.813), (0.158, 3.52, 1.466), mat_idx=0)
    # Charcoal-black lower heavy ore impact wear skirt
    kit.add_box(bm, (-10.975, 0.0, 3.24), (0.045, 3.44, 0.32), mat_idx=1)
    # 3 Horizontal box-section stiffening beams across rear exterior face
    for bz in (3.28, 3.82, 4.38):
        kit.add_box(bm, (-11.02, 0.0, bz), (0.14, 3.56, 0.15), mat_idx=0)
    # 4 Vertical box-section stiffening ribs framing rear gate panels (cleanly embedded, no coplanar overlap)
    for ry in (-1.56, -0.52, 0.52, 1.56):
        kit.add_box(bm, (-11.025, ry, 3.82), (0.14, 0.14, 1.38), mat_idx=1)
    # Twin top-hinge trunnion arms & pivot collars mating at exact X = -10.800, Z = 4.44..4.550
    for hy in (-1.70, 1.70):
        kit.add_box(bm, (-10.91, hy, 4.475), (0.22, 0.28, 0.150), mat_idx=4)
        kit.add_cylinder_pts(bm, (-10.96, hy - 0.17, 4.48), (-10.96, hy + 0.17, 4.48), 0.055, 0.055, segments=8, mat_idx=3)
    # Twin side mechanical locking dogs & latch hooks (crimson/chrome) on lower corners
    for side in (-1.0, 1.0):
        kit.add_box(bm, (-10.96, side * 1.82, 3.26), (0.24, 0.12, 0.30), mat_idx=2)
        kit.add_cylinder_pts(
            bm, (-11.02, side * 1.76, 3.20), (-11.02, side * 1.89, 3.20), 0.042, 0.042, segments=8, mat_idx=3
        )
    # Rear crimson/charcoal industrial chevron plate on center panel
    kit.add_box(bm, (-11.095, 0.0, 3.82), (0.03, 0.92, 0.36), mat_idx=2)
    if is_hero:
        # Upper and lower reinforcement gusset plates on hinge arms
        for hy in (-1.04, 0.0, 1.04):
            kit.add_box(bm, (-11.06, hy, 4.10), (0.08, 0.10, 0.42), mat_idx=4)
            kit.add_box(bm, (-11.06, hy, 3.55), (0.08, 0.10, 0.42), mat_idx=4)

    objs.append(
        kit.finalize_part(
            bm, part_spec=parts["rear_tailgate_swing_gate"], section_id=sid, collection=collection, materials=materials
        )
    )

    return objs
