"""Section 20_frame: Rolled bellmouth intake, sculpted bolted exoskeleton truss cage, integrated spine & contoured AGB — v4.2."""

from __future__ import annotations

import math
from typing import Any

import bmesh  # type: ignore

import kit

# Explicit parametric anchors used for precision mating & negative L2 tests
PYLON_BASE_Z = 0.400
INCLUDE_PYLON_SADDLE_FEET = True


def _build_bypass_shroud(part_def: dict[str, Any], collection: Any, materials: dict[str, Any], detail: dict[str, Any]) -> Any:
    bm = bmesh.new()
    seg = int(detail["seg_shroud"])
    is_hero = bool(detail.get("is_hero", False))
    bolt_sides = int(detail["bolt_sides"])

    # 1. Rolled Aerodynamic Bellmouth Intake & Ribbed Fan Containment Casing (X in [-0.920, -0.412], r_in=0.314)
    bellmouth_profile = [
        (-0.920, 0.354),
        (-0.910, 0.338),
        (-0.888, 0.325),
        (-0.855, 0.317),
        # Inner acoustic liner micro-seam step at X=-0.785 (r >= 0.314 -> zero fan clash!)
        (-0.810, 0.314),
        (-0.790, 0.314),
        (-0.786, 0.318),
        (-0.778, 0.318),
        (-0.774, 0.314),
        (-0.412, 0.314),
        (-0.412, 0.374),
        (-0.452, 0.374),
        (-0.460, 0.352),
        (-0.560, 0.352),
        (-0.566, 0.368),
        (-0.588, 0.368),
        (-0.594, 0.352),
        (-0.715, 0.352),
        (-0.722, 0.370),
        (-0.744, 0.370),
        (-0.752, 0.356),
        (-0.845, 0.366),
        (-0.892, 0.375),
        (-0.916, 0.368),
    ]
    kit.add_lathe_x(bm, bellmouth_profile, segments=seg, closed=True)

    # Fan shroud front, mid, and bulkhead bolted flange rings + hero axial containment ribs
    for x_b in (-0.733, -0.577, -0.432):
        if x_b == -0.577 and not is_hero:
            continue
        kit.add_bolt_ring_x(
            bm,
            x_pos=x_b,
            bolt_circle_r=0.361,
            bolt_r=0.0055,
            bolt_len=0.036,
            count=int(detail["bolt_count"]),
            sides=bolt_sides,
            phase_deg=5.0,
        )
    if is_hero:
        # 12 machined longitudinal acoustic containment ribs along fan shroud barrel
        kit.add_radial_box_array_x(
            bm,
            x_center=-0.654,
            x_len=0.112,
            r_inner=0.350,
            r_outer=0.362,
            thickness=0.010,
            count=12,
            phase_deg=15.0,
        )
        # Front intake sensor boss pods + aft trunnion spherical clevis lugs aligning to 4 primary nozzle gimbal cylinders
        kit.add_radial_box_array_x(
            bm,
            x_center=-0.505,
            x_len=0.058,
            r_inner=0.350,
            r_outer=0.370,
            thickness=0.022,
            count=8,
            phase_deg=22.5,
        )
        # 4 aft spherical clevis bridge ears (45/135/225/315 deg, X=0.510..0.554, r=0.365) facing nozzle gimbal cylinders!
        for az_deg in (45.0, 135.0, 225.0, 315.0):
            az = math.radians(az_deg)
            ca, sa = math.cos(az), math.sin(az)
            ty, tz = -sa, ca
            for s_e in (-0.018, 0.018):
                kit.add_box(bm, (0.534, 0.362 * ca + s_e * ty, 0.362 * sa + s_e * tz), (0.042, 0.012, 0.012))
            kit.add_cylinder_between(
                bm,
                (0.542, 0.362 * ca - 0.024 * ty, 0.362 * sa - 0.024 * tz),
                (0.542, 0.362 * ca + 0.024 * ty, 0.362 * sa + 0.024 * tz),
                0.0085,
                0.0085,
                segments=10,
            )

    # 2. Aft Structural Bulkhead Ring (X in [0.462, 0.556], r_in=0.314, r_out=0.374)
    aft_ring_profile = [
        (0.462, 0.314),
        (0.462, 0.374),
        (0.515, 0.374),
        (0.522, 0.348),
        (0.556, 0.348),
        (0.556, 0.314),
    ]
    kit.add_lathe_x(bm, aft_ring_profile, segments=seg, closed=True)
    kit.add_bolt_ring_x(
        bm,
        x_pos=0.488,
        bolt_circle_r=0.360,
        bolt_r=0.0055,
        bolt_len=0.056,
        count=int(detail["bolt_count"]),
        sides=bolt_sides,
    )

    # 3. Open Bolted Aerospace Exoskeleton Truss Cage (X in [-0.445, +0.508], corners at |Y|=0.375, |Z|=0.345)
    ry, rz = 0.375, 0.345
    x_front, x_aft = -0.432, 0.488
    x_mid = 0.5 * (x_front + x_aft)
    cage_len = (x_aft - x_front) + 0.044

    # Four heavy structural corner longitudinal beams (|Y| in [0.353, 0.397], |Z| in [0.323, 0.367])
    for sy in (-1.0, 1.0):
        for sz in (-1.0, 1.0):
            kit.add_box(bm, (x_mid, ry * sy, rz * sz), (cage_len, 0.044, 0.044))
            if is_hero:
                # Sculpted machined stiffening rib rail + mid-span splice flange + rivet rows along corner beams
                kit.add_box(bm, (x_mid, (ry + 0.025) * sy, rz * sz), (cage_len - 0.32, 0.007, 0.018))
                # Mid-beam bolted reinforcement saddle plate + 4 hex bolts
                kit.add_box(bm, (x_mid, (ry + 0.029) * sy, rz * sz), (0.110, 0.008, 0.040))
                for dx_m in (-0.032, 0.032):
                    for dz_m in (-0.011, 0.011):
                        kit.add_hex_bolt(
                            bm,
                            (x_mid + dx_m, (ry + 0.033) * sy, rz * sz + dz_m),
                            (0.0, sy, 0.0),
                            head_r=0.0052,
                            head_h=0.0055,
                            sides=bolt_sides,
                        )
                # Riveted aerospace structural nameplate badge + twin rivet rows + lightening-hole boss rings on corner rails
                kit.add_box(bm, (-0.18, (ry + 0.029) * sy, rz * sz), (0.095, 0.005, 0.028))
                for x_lh in (-0.27, -0.09, 0.15, 0.33):
                    kit.add_cylinder_between(
                        bm,
                        (x_lh, (ry + 0.022) * sy, rz * sz),
                        (x_lh, (ry + 0.029) * sy, rz * sz),
                        0.011,
                        0.009,
                        segments=12,
                    )

    # Front & Rear rigid portal frames + 45-degree octagonal chamfer knee braces + corner bulkhead bridge lugs
    for xp in (x_front, x_aft):
        for sy in (-1.0, 1.0):
            kit.add_box(bm, (xp, ry * sy, 0.0), (0.040, 0.038, (rz - 0.018) * 2.0))
        for sz in (-1.0, 1.0):
            kit.add_box(bm, (xp, 0.0, rz * sz), (0.040, (ry - 0.018) * 2.0, 0.044))
        for sy in (-1.0, 1.0):
            for sz in (-1.0, 1.0):
                kit.add_oriented_beam(
                    bm,
                    (xp, 0.275 * sy, 0.255 * sz),
                    (xp, (ry - 0.010) * sy, (rz - 0.010) * sz),
                    width=0.032,
                    height=0.038,
                    up_hint=(1.0, 0.0, 0.0),
                )
                if is_hero:
                    # 45-deg octagonal corner chamfer knee-brace struts inside portal frame
                    kit.add_oriented_beam(
                        bm,
                        (xp + (0.14 if xp < 0 else -0.14), ry * sy, (rz - 0.018) * sz),
                        (xp + (0.018 if xp < 0 else -0.018), ry * sy, (rz - 0.14) * sz),
                        width=0.022,
                        height=0.026,
                        up_hint=(0.0, sy, 0.0),
                    )

    # Side Exoskeleton Sculpted Diagonal Main Struts, Counter-Braces, Secondary V-Struts, Mid-Rail & Dense Gussets
    for sy in (-1.0, 1.0):
        # Bold main diagonal strut (front-top -> aft-bottom; width along side profile, height along Y <= 0.032!)
        kit.add_oriented_beam(
            bm,
            (x_front + 0.015, ry * sy, rz - 0.015),
            (x_aft - 0.015, ry * sy, -(rz - 0.015)),
            width=0.044,
            height=0.032,
            up_hint=(0.0, sy, 0.0),
        )
        # Continuous counter-diagonal strut (front-bottom -> aft-top)
        kit.add_oriented_beam(
            bm,
            (x_front + 0.015, ry * sy, -(rz - 0.015)),
            (x_aft - 0.015, ry * sy, rz - 0.015),
            width=0.034,
            height=0.026,
            up_hint=(0.0, sy, 0.0),
        )
        # Lower-mid horizontal stabilizer rail (Y-thickness 0.022 < 0.026 counter-diagonal -> zero Cycles coplanar z-fighting!)
        kit.add_box(bm, (x_mid, ry * sy, -0.155), (x_aft - x_front, 0.022, 0.034))
        # Central bolted splice gusset plate (strictly inner-spaced so outer CNC clamp block clears |Y|>=0.398)
        kit.add_box(bm, (x_mid, ry * sy, 0.0), (0.098, 0.036, 0.098))

        if is_hero:
            # Hero secondary vertical sub-struts + upper tension rod + splice gusset bolts along side truss
            for xs_sub in (-0.195, 0.255):
                kit.add_box(bm, (xs_sub, ry * sy, 0.240), (0.022, 0.022, 0.185))
                kit.add_box(bm, (xs_sub, ry * sy, -0.245), (0.022, 0.022, 0.165))
                # Bolted T-gusset patches where sub-struts meet top/bottom rails (strictly |Y|<=0.396)
                for sz_p in (-1.0, 1.0):
                    kit.add_box(bm, (xs_sub, (ry + 0.016) * sy, (rz - 0.038) * sz_p), (0.064, 0.010, 0.052))
                    for dx_s in (-0.018, 0.018):
                        kit.add_hex_bolt(
                            bm,
                            (xs_sub + dx_s, (ry + 0.021) * sy, (rz - 0.038) * sz_p),
                            (0.0, sy, 0.0),
                            head_r=0.0055,
                            head_h=0.006,
                            sides=bolt_sides,
                        )
            # Riveted bolts around central X-splice gusset corners (strictly |Y|<=0.396 clear of mid clamp!)
            for dx_c in (-0.034, 0.034):
                for dz_c in (-0.038, 0.038):
                    kit.add_hex_bolt(
                        bm,
                        (x_mid + dx_c, (ry + 0.016) * sy, dz_c),
                        (0.0, sy, 0.0),
                        head_r=0.0052,
                        head_h=0.0045,
                        sides=bolt_sides,
                    )
            # Recessed diagonal stiffening flange strips along main diagonal strut (height along Y = 0.005 -> |Y|<=0.395!)
            kit.add_oriented_beam(
                bm,
                (x_front + 0.14, (ry + 0.016) * sy, rz - 0.11),
                (x_aft - 0.14, (ry + 0.016) * sy, -(rz - 0.11)),
                width=0.020,
                height=0.005,
                up_hint=(0.0, sy, 0.0),
            )

        # 4 Corner Bolted Gusset Plates + Heavy Cylindrical Trunnion Mount Pins with Giant Slotted Hex Locknuts!
        for xp in (x_front, x_aft):
            for sz in (-1.0, 1.0):
                gx = xp + (0.048 if xp < 0 else -0.048)
                gz = (rz - 0.034) * sz
                # Outer machined corner gusset plate (|Y| in [0.398, 0.412])
                kit.add_box(bm, (gx, (ry + 0.030) * sy, gz), (0.128, 0.014, 0.104))
                # Inner backing clamp plate in hero for authentic double-shear sandwich gusset!
                if is_hero:
                    kit.add_box(bm, (gx, (ry - 0.022) * sy, gz), (0.118, 0.010, 0.094))
                # Heavy outer machined stepped trunnion collar (r=0.030 -> |Z| <= 0.375 <= 0.376!) + giant hex locknut
                kit.add_cylinder_between(
                    bm,
                    (xp, (ry + 0.018) * sy, rz * sz),
                    (xp, (ry + 0.044) * sy, rz * sz),
                    0.030,
                    0.028,
                    segments=20 if is_hero else 10,
                )
                kit.add_cylinder_between(
                    bm,
                    (xp, (ry + 0.043) * sy, rz * sz),
                    (xp, (ry + 0.059) * sy, rz * sz),
                    0.023,
                    0.023,
                    segments=6,
                )
                if is_hero:
                    # Protruding threaded axle stub with cotter-pin boss (|Y| reaches 0.439 <= 0.440)
                    kit.add_cylinder_between(
                        bm,
                        (xp, (ry + 0.058) * sy, rz * sz),
                        (xp, (ry + 0.064) * sy, rz * sz),
                        0.013,
                        0.012,
                        segments=12,
                    )
                # Dense 6-bolt hex matrix on every corner gusset plate in hero (2 in standard)
                bolt_offsets = (
                    [(-0.042, -0.032), (0.0, -0.032), (0.042, -0.032), (-0.042, 0.032), (0.0, 0.032), (0.042, 0.032)]
                    if is_hero
                    else [(-0.024, 0.0), (0.024, 0.0)]
                )
                for dx, dz in bolt_offsets:
                    kit.add_hex_bolt(
                        bm,
                        (gx + dx, (ry + 0.036) * sy, gz + dz),
                        (0.0, sy, 0.0),
                        head_r=0.0072,
                        head_h=0.0075,
                        washer_r=0.0105 if is_hero else None,
                        washer_h=0.0025,
                        sides=bolt_sides,
                    )

    # Top & Bottom Face Diagonal X-Bracing + Transverse Cross-Ribs (|Z| in [0.331, 0.359])
    for sz in (-1.0, 1.0):
        kit.add_oriented_beam(
            bm,
            (x_front + 0.02, -ry + 0.02, rz * sz),
            (x_aft - 0.02, ry - 0.02, rz * sz),
            width=0.032,
            height=0.026,
            up_hint=(0.0, 0.0, sz),
        )
        kit.add_oriented_beam(
            bm,
            (x_front + 0.02, ry - 0.02, rz * sz),
            (x_aft - 0.02, -ry + 0.02, rz * sz),
            width=0.032,
            height=0.026,
            up_hint=(0.0, 0.0, sz),
        )
        kit.add_box(bm, (x_mid, 0.0, rz * sz), (0.105, 0.105, 0.032))
        if is_hero:
            # Central X-plate bolt ring + intermediate lateral tie-bars on top & bottom frames
            for dx_t in (-0.032, 0.032):
                for dy_t in (-0.032, 0.032):
                    kit.add_hex_bolt(bm, (x_mid + dx_t, dy_t, (rz + 0.015) * sz), (0.0, 0.0, sz), head_r=0.006, head_h=0.006, sides=bolt_sides)
            for xt_bar in (-0.18, 0.24):
                kit.add_box(bm, (xt_bar, 0.0, rz * sz), (0.024, (ry - 0.022) * 2.0, 0.022))

    # Hero-tier riveted brass serial data plates & aerospace braided ground straps on upper side longerons (matches engine.jpg!)
    plaque_face_start = len(bm.faces)
    if is_hero:
        for sy in (-1.0, 1.0):
            # Recessed riveted serial specification nameplate seated flush on upper horizontal side truss bar (Z = +rz = 0.345)
            for xp_pl in (-0.18, 0.22):
                kit.add_box(bm, (xp_pl, (ry + 0.020) * sy, rz), (0.088, 0.006, 0.032))
                for dx_r in (-0.036, 0.036):
                    for dz_r in (-0.010, 0.010):
                        kit.add_hex_bolt(bm, (xp_pl + dx_r, (ry + 0.023) * sy, rz + dz_r), (0.0, sy, 0.0), head_r=0.0028, head_h=0.0032, sides=6)
    shot_mode = bool(detail.get("shot_mode", False))
    if is_hero and shot_mode:
        bm.faces.ensure_lookup_table()
        for f_i in range(plaque_face_start, len(bm.faces)):
            bm.faces[f_i].material_index = 1

    ob = kit.finalize_part(bm, part_def=part_def, section_id="20_frame", collection=collection, materials=materials, detail=detail)
    if is_hero and shot_mode:
        ob.data.materials.append(kit.build_brass_nameplate_material())
    return ob


def _build_upper_mount_pylon(part_def: dict[str, Any], collection: Any, materials: dict[str, Any], detail: dict[str, Any]) -> Any:
    bm = bmesh.new()
    is_hero = bool(detail.get("is_hero", False))
    seg_f = int(detail["seg_fine"])
    seg_t = int(detail["seg_tube"])
    z_base = PYLON_BASE_Z

    # 1. Integrated Sculpted Dorsal Aerospace Twin I-Beam Spine with Tapered Ends (X in [-0.44, 0.48])
    for sy in (-1.0, 1.0):
        kit.add_i_beam_x(
            bm,
            x0=-0.425,
            x1=0.475,
            y=0.165 * sy,
            z=z_base,
            width=0.052,
            height=0.050,
            flange_t=0.011,
            web_t=0.014,
            rib_count=7 if is_hero else 2,
        )
        if is_hero:
            # Forward & aft tapered structural nose/tail fairing gussets integrating spine visually into frame
            kit.add_oriented_beam(bm, (-0.445, 0.165 * sy, z_base - 0.022), (-0.365, 0.165 * sy, z_base + 0.022), width=0.036, height=0.018)
            kit.add_oriented_beam(bm, (0.495, 0.165 * sy, z_base - 0.022), (0.420, 0.165 * sy, z_base + 0.022), width=0.036, height=0.018)

    # Machined dorsal cross-bridges + double X-truss diagonal bracing
    for xb in (-0.38, -0.12, 0.16, 0.44):
        kit.add_box(bm, (xb, 0.0, z_base), (0.044, 0.33, 0.036))
    kit.add_oriented_beam(bm, (-0.36, -0.15, z_base), (0.42, 0.15, z_base), width=0.022, height=0.022)
    if is_hero:
        kit.add_oriented_beam(bm, (-0.36, 0.15, z_base), (0.42, -0.15, z_base), width=0.022, height=0.022)
        # Dorsal auxiliary sensor rail & twin pressure lines spanning spine centerline
        for sy_l in (-0.045, 0.045):
            kit.add_swept_tube_3d(
                bm,
                [(-0.38, sy_l, z_base + 0.026), (-0.12, sy_l * 1.4, z_base + 0.030), (0.16, sy_l * 1.4, z_base + 0.030), (0.44, sy_l, z_base + 0.026)],
                radius=0.0065,
                segments=10,
                corner_r=0.025,
                corner_steps=3,
                end_collars=True,
            )

    # 2. Four Forged Aerospace Twin-Ear Clevis Thrust-Mount Lugs + Stepped Cross-Pins & Washer Rings
    for xl in (-0.24, 0.24):
        for sy in (-1.0, 1.0):
            cy = 0.165 * sy
            for dy in (-0.026, 0.026):
                kit.add_box(bm, (xl, cy + dy, z_base + 0.042), (0.072, 0.016, 0.046))
                if is_hero:
                    # Rounded ear crown collar around pin bore
                    kit.add_cylinder_between(bm, (xl, cy + dy - 0.009, z_base + 0.056), (xl, cy + dy + 0.009, z_base + 0.056), 0.024, 0.024, segments=14)
            kit.add_cylinder_between(
                bm,
                (xl, cy - 0.048, z_base + 0.054),
                (xl, cy + 0.048, z_base + 0.054),
                0.013,
                0.013,
                segments=seg_f,
            )
            if is_hero:
                # Hex locknuts on both ends of clevis pin
                kit.add_cylinder_between(bm, (xl, cy + 0.046, z_base + 0.054), (xl, cy + 0.058, z_base + 0.054), 0.018, 0.018, segments=6)
                kit.add_cylinder_between(bm, (xl, cy - 0.058, z_base + 0.054), (xl, cy - 0.046, z_base + 0.054), 0.018, 0.018, segments=6)

    # 3. Aft Heavy Upper Vectoring Gimbal Actuator Mount Clevises + Dorsal Hydraulic Cylinder Barrel (matches engine.jpg top!)
    for sy in (-1.0, 1.0):
        kit.add_box(bm, (0.470, 0.245 * sy, z_base - 0.004), (0.088, 0.095, 0.036))
        kit.add_cylinder_between(
            bm,
            (0.505, 0.205 * sy, z_base - 0.004),
            (0.505, 0.295 * sy, z_base - 0.004),
            0.015,
            0.015,
            segments=seg_f,
        )
        if is_hero:
            # Dorsal pitch-trim hydraulic actuator body mounted cleanly atop the aft dorsal rail (X in [0.16, 0.49])
            kit.add_cylinder_between(bm, (0.20, 0.255 * sy, z_base + 0.032), (0.41, 0.255 * sy, z_base + 0.032), 0.024, 0.024, segments=seg_t)
            kit.add_cylinder_between(bm, (0.19, 0.255 * sy, z_base + 0.032), (0.215, 0.255 * sy, z_base + 0.032), 0.029, 0.029, segments=seg_t)
            kit.add_cylinder_between(bm, (0.40, 0.255 * sy, z_base + 0.032), (0.422, 0.255 * sy, z_base + 0.032), 0.029, 0.029, segments=seg_t)
            kit.add_cylinder_between(bm, (0.42, 0.255 * sy, z_base + 0.032), (0.525, 0.255 * sy, z_base + 0.032), 0.011, 0.011, segments=12)
            # Front pivot bracket anchoring dorsal cylinder to spine
            kit.add_box(bm, (0.18, 0.230 * sy, z_base + 0.015), (0.042, 0.082, 0.036))

    # 4. Four Machined Saddle Clamp Feet resting at Z = 0.368 (exact 0.001 m mate above bypass_shroud top portal Z=0.367!)
    if INCLUDE_PYLON_SADDLE_FEET:
        for xf in (-0.420, 0.470):
            for sy in (-1.0, 1.0):
                kit.add_box(bm, (xf, 0.165 * sy, 0.376), (0.056, 0.068, 0.016))
                if is_hero:
                    for dx in (-0.018, 0.018):
                        for dy in (-0.018, 0.018):
                            kit.add_hex_bolt(bm, (xf + dx, 0.165 * sy + dy, z_base + 0.024), (0.0, 0.0, 1.0), head_r=0.0055, head_h=0.006)

    return kit.finalize_part(bm, part_def=part_def, section_id="20_frame", collection=collection, materials=materials, detail=detail)


def _build_lower_keel_beam(part_def: dict[str, Any], collection: Any, materials: dict[str, Any], detail: dict[str, Any]) -> Any:
    bm = bmesh.new()
    is_hero = bool(detail.get("is_hero", False))
    seg_t = int(detail["seg_tube"])
    seg_f = int(detail["seg_fine"])

    # 1. Contoured Multi-Step Cast-Aluminum Accessory Gearbox (AGB) Housing (Z in [-0.448, -0.382])
    kit.add_box(bm, (-0.05, 0.0, -0.410), (0.72, 0.44, 0.052))
    kit.add_box(bm, (-0.08, 0.0, -0.446), (0.58, 0.34, 0.028))
    kit.add_box(bm, (0.36, 0.0, -0.405), (0.24, 0.56, 0.042))
    if is_hero:
        # Cast AGB perimeter split-case flange lip + cooling/stiffening ribs + bolt perimeter!
        kit.add_box(bm, (-0.05, 0.0, -0.422), (0.74, 0.465, 0.012))
        for bx in (-0.36, -0.24, -0.12, 0.0, 0.12, 0.24):
            for sy in (-1.0, 1.0):
                kit.add_hex_bolt(bm, (bx, 0.222 * sy, -0.428), (0.0, 0.0, -1.0), head_r=0.0055, head_h=0.006)
        # Sculpted angled AGB flank fairings & circular inspection cover plates
        for sy in (-1.0, 1.0):
            kit.add_cylinder_between(bm, (-0.06, 0.215 * sy, -0.410), (-0.06, 0.232 * sy, -0.410), 0.036, 0.032, segments=16)

    # 2. Four Machined Upper Saddle Clamp Feet reaching cleanly to Z=-0.368 (0.001 m mate to bypass_shroud Z=-0.367!)
    for xf in (-0.420, 0.465):
        for sy in (-1.0, 1.0):
            kit.add_box(bm, (xf, 0.195 * sy, -0.377), (0.064, 0.072, 0.018))

    # 3. Cylindrical Air-Turbine Starter Housing on Port underside (X in [-0.44, -0.09], Y=+0.24, Z=-0.448)
    kit.add_cylinder_between(bm, (-0.41, 0.24, -0.448), (-0.11, 0.24, -0.448), 0.048, 0.048, segments=seg_t)
    kit.add_cylinder_between(bm, (-0.44, 0.24, -0.448), (-0.405, 0.24, -0.448), 0.036, 0.048, segments=seg_t)
    kit.add_cylinder_between(bm, (-0.12, 0.24, -0.448), (-0.09, 0.24, -0.448), 0.055, 0.055, segments=seg_t)
    if is_hero:
        # Starter housing cooling bands, 8-bolt front flange ring & starter air supply elbow fitting
        for xr in (-0.34, -0.26, -0.18):
            kit.add_cylinder_between(bm, (xr - 0.006, 0.24, -0.448), (xr + 0.006, 0.24, -0.448), 0.053, 0.053, segments=seg_t)
        for k in range(8):
            a = math.tau * k / 8
            kit.add_hex_bolt(bm, (-0.440, 0.24 + 0.028 * math.cos(a), -0.448 + 0.028 * math.sin(a)), (-1.0, 0.0, 0.0), head_r=0.004, head_h=0.005)
        # Curved oil drain tube from starter housing to central AGB sump
        kit.add_swept_tube_3d(bm, [(-0.26, 0.24, -0.494), (-0.24, 0.16, -0.502), (-0.14, 0.09, -0.460)], radius=0.007, segments=10, corner_r=0.020, end_collars=True)

    # 4. Main Fuel Pump & Hydraulic Pump Twin Cylinders on Starboard underside (Y=-0.24, Z=-0.448)
    kit.add_cylinder_between(bm, (-0.36, -0.24, -0.448), (-0.12, -0.24, -0.448), 0.044, 0.044, segments=seg_t)
    kit.add_cylinder_between(bm, (-0.10, -0.25, -0.446), (0.08, -0.25, -0.446), 0.035, 0.035, segments=seg_t)
    if is_hero:
        # Pump mounting flange collars, hex port bosses & inter-pump jumper conduit
        kit.add_cylinder_between(bm, (-0.135, -0.24, -0.448), (-0.105, -0.24, -0.448), 0.051, 0.051, segments=seg_t)
        kit.add_cylinder_between(bm, (0.065, -0.25, -0.446), (0.095, -0.25, -0.446), 0.042, 0.042, segments=seg_t)
        kit.add_swept_tube_3d(bm, [(-0.24, -0.285, -0.448), (-0.14, -0.312, -0.468), (-0.01, -0.285, -0.446)], radius=0.0075, segments=10, corner_r=0.022, end_collars=True)
        # Dual military circular electrical Cannon-Plug connectors on starboard pump head
        for xp_c in (-0.31, -0.26):
            kit.add_cylinder_between(bm, (xp_c, -0.278, -0.432), (xp_c, -0.315, -0.432), 0.012, 0.011, segments=12)

    # 5. Dual Spin-On Cylindrical Oil Filter Canisters + Hex Drain Bosses (Z in [-0.508, -0.435])
    for sy in (-1.0, 1.0):
        kit.add_cylinder_between(bm, (0.08, 0.145 * sy, -0.502), (0.08, 0.145 * sy, -0.438), 0.032, 0.032, segments=seg_t)
        if is_hero:
            kit.add_cylinder_between(bm, (0.08, 0.145 * sy, -0.448), (0.08, 0.145 * sy, -0.436), 0.038, 0.038, segments=seg_t)
            kit.add_cylinder_between(bm, (0.08, 0.145 * sy, -0.511), (0.08, 0.145 * sy, -0.500), 0.014, 0.014, segments=6)

    # 6. Finned Oil-Cooler Heat Exchanger Block (X in [0.16, 0.44], Y=0.0, Z=-0.456)
    kit.add_box(bm, (0.30, 0.0, -0.448), (0.26, 0.22, 0.036))
    n_fins = int(detail["cooler_fins"])
    for i in range(n_fins):
        fx = 0.185 + 0.23 * (i / max(n_fins - 1, 1))
        kit.add_box(bm, (fx, 0.0, -0.474), (0.007, 0.21, 0.028))

    # 7. Four Forged Twin-Ear Lower Test-Stand Mounting Trunnion Clevises (X=+-0.34, Y=+-0.26, Z in [-0.515, -0.435])
    #    Replaces chunky square blocks with forged twin-ear clevises + stepped main trunnion pins & locknuts!
    for sx in (-0.34, 0.34):
        for sy in (-0.26, 0.26):
            # Upper base mounting pad + twin forged clevis ears
            kit.add_box(bm, (sx, sy, -0.448), (0.096, 0.092, 0.024))
            for dx_e in (-0.030, 0.030):
                kit.add_box(bm, (sx + dx_e, sy, -0.486), (0.022, 0.082, 0.058))
            # Lower seat bar reaching Z=-0.515 (exact 0.001 m mate to test-stand saddle at Z=-0.516!)
            kit.add_box(bm, (sx, sy, -0.507), (0.084, 0.078, 0.016))
            # Heavy transverse trunnion pin + outer hex locknut
            kit.add_cylinder_between(bm, (sx, sy - 0.056, -0.486), (sx, sy + 0.056, -0.486), 0.017, 0.017, segments=seg_f)
            if is_hero:
                s_out = 1.0 if sy > 0 else -1.0
                kit.add_cylinder_between(bm, (sx, sy + 0.052 * s_out, -0.486), (sx, sy + 0.068 * s_out, -0.486), 0.022, 0.022, segments=6)

    # Front forged axial thrust tie-rod clevis lug (X=-0.475..-0.40, Y=0, Z=-0.435) mating shot_mode load-cell shaft!
    kit.add_box(bm, (-0.435, 0.0, -0.435), (0.076, 0.088, 0.056))
    if is_hero:
        kit.add_cylinder_between(bm, (-0.455, -0.054, -0.435), (-0.455, 0.054, -0.435), 0.014, 0.014, segments=12)

    return kit.finalize_part(bm, part_def=part_def, section_id="20_frame", collection=collection, materials=materials, detail=detail)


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
        "bypass_shroud": _build_bypass_shroud,
        "upper_mount_pylon": _build_upper_mount_pylon,
        "lower_keel_beam": _build_lower_keel_beam,
    }
    created: list[Any] = []
    for part_def in section["parts"]:
        created.append(builders[part_def["id"]](part_def, collection, materials, eff_detail))
    return created
