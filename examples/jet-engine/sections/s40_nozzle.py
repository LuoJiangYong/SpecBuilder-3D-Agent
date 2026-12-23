"""Section 40_nozzle: H-section twin-ring bulkhead, dual hydraulic manifold rings, bellcrank linkages & 3-step shingled petals — v4.2."""

from __future__ import annotations

import math
from typing import Any

import bmesh  # type: ignore

import kit


def _build_exhaust_diffuser(part_def: dict[str, Any], collection: Any, materials: dict[str, Any], detail: dict[str, Any]) -> Any:
    bm = bmesh.new()
    seg = int(detail["seg_main"])
    seg_t = int(detail["seg_tube"])
    seg_f = int(detail["seg_fine"])
    is_hero = bool(detail.get("is_hero", False))
    shot_mode = bool(detail.get("shot_mode", False))
    aperture = max(0.0, min(1.0, float(detail.get("nozzle_aperture", 0.0)))) if shot_mode else 0.0
    fh_heat = max(0.0, min(1.0, float(detail.get("flameholder_heat", 0.0)))) if shot_mode else 0.0
    bolt_sides = int(detail["bolt_sides"])
    webs = int(detail["bulkhead_webs"])

    # 1. Stepped hollow afterburner diffuser casing (X in [0.560, 0.900], r_in ~ 0.250..0.266, r_out ~ 0.305..0.352)
    shell_profile = [
        (0.560, 0.250),
        (0.560, 0.352),
        (0.592, 0.352),
        (0.600, 0.312),
        (0.680, 0.310),
        (0.688, 0.324),
        (0.712, 0.324),
        (0.720, 0.308),
        (0.865, 0.302),
        (0.900, 0.296),
        (0.900, 0.264),
        (0.600, 0.254),
    ]
    kit.add_lathe_x(bm, shell_profile, segments=seg, closed=True)

    # Bolted inlet flange ring (X=0.578, bolt_len=0.032 -> X_min=0.562 >= 0.560)
    kit.add_bolt_ring_x(
        bm,
        x_pos=0.578,
        bolt_circle_r=0.334,
        bolt_r=0.0055,
        bolt_len=0.032,
        count=int(detail["bolt_count"]),
        sides=bolt_sides,
    )

    # 2. Internal Afterburner Flameholder Assembly (directly matching engine-nozzle.jpg deep interior!)
    # Record face count before/after so in shot_mode we can assign the dynamic molten flameholder glow material!
    fh_face_start = len(bm.faces)
    bullet_profile = [
        (0.585, 0.0),
        (0.585, 0.108),
        (0.660, 0.102),
        (0.745, 0.072),
        (0.815, 0.028),
        (0.832, 0.022),
        (0.832, 0.014),
        (0.805, 0.014),
        (0.805, 0.0),
    ]
    kit.add_lathe_x(bm, bullet_profile, segments=max(16, seg // 2), closed=False)

    # 3 concentric V-gutter flameholder rings stepped cleanly aft + hero serrated flame-stabilizer teeth!
    ring_seg = 48 if is_hero else 16
    for xr, rr in ((0.690, 0.125), (0.760, 0.176), (0.830, 0.224)):
        kit.add_v_gutter_ring_x(bm, x_center=xr, radius=rr, width=0.026, radial_h=0.020, segments=ring_seg)
        if is_hero:
            # Serrated radial flame-stabilizer tooth bosses along each V-gutter ring!
            kit.add_radial_box_array_x(
                bm,
                x_center=xr + 0.008,
                x_len=0.010,
                r_inner=rr - 0.014,
                r_outer=rr + 0.014,
                thickness=0.008,
                count=24,
                phase_deg=7.5,
            )

    # 6 (std) / 8 (hero) radial fuel spray-bar struts tying bullet cone, all 3 V-gutter rings & diffuser inner wall
    kit.add_radial_box_array_x(
        bm,
        x_center=0.755,
        x_len=0.165,
        r_inner=0.072,
        r_outer=0.258,
        thickness=0.014,
        count=8 if is_hero else 6,
        phase_deg=0.0,
    )

    # Hero-tier dense ribbed internal thermal liner rings + fuel spray-bar injector bosses + bullet nose ribs
    if is_hero:
        for xl in (0.62, 0.66, 0.70, 0.74, 0.78, 0.82, 0.86, 0.885):
            liner_prof = [(xl - 0.005, 0.250), (xl - 0.005, 0.262), (xl + 0.005, 0.262), (xl + 0.005, 0.250)]
            kit.add_lathe_x(bm, liner_prof, segments=seg, closed=True)
        # Axial internal liner cooling strips around inner circumference
        kit.add_radial_box_array_x(
            bm,
            x_center=0.750,
            x_len=0.260,
            r_inner=0.249,
            r_outer=0.258,
            thickness=0.007,
            count=24,
            phase_deg=7.5,
        )
    if shot_mode and fh_heat > 0.02:
        bm.faces.ensure_lookup_table()
        for f_idx in range(fh_face_start, len(bm.faces)):
            bm.faces[f_idx].material_index = 1

    # 3. Heavy Machined H-Section Twin-Ring Slotted Actuation Bulkhead (X in [0.786, 0.858], r_outer=0.426!)
    kit.add_slotted_bulkhead_ring_x(
        bm,
        x_start=0.786,
        x_end=0.858,
        r_inner_a=0.304,
        r_inner_b=0.336,
        r_outer_a=0.384,
        r_outer_b=0.424,
        web_count=webs,
        bolt_sides=bolt_sides,
        seg=seg,
    )
    if is_hero:
        # Outer rim front/aft stepped H-flange lips + secondary perimeter bolt ring on front bulkhead face!
        for x_lip in (0.786, 0.844):
            lip_prof = [(x_lip, 0.422), (x_lip, 0.432), (x_lip + 0.014, 0.432), (x_lip + 0.014, 0.422)]
            kit.add_lathe_x(bm, lip_prof, segments=seg, closed=True)
        # Forward face flange bolts opposite the aft face bolts
        for idx in range(webs):
            ang = math.tau * idx / webs
            kit.add_hex_bolt(
                bm,
                (0.787, 0.404 * math.cos(ang), 0.404 * math.sin(ang)),
                (-1.0, 0.0, 0.0),
                head_r=0.009,
                head_h=0.009,
                washer_r=0.013,
                washer_h=0.003,
                sides=bolt_sides,
            )

    # Aft twin-ear clevis mounting bosses on bulkhead webs at r=0.360 reaching X=0.866 (0.002 m mate to pushrods!)
    petal_n = int(detail["petal_count"])
    for idx in range(petal_n):
        ang = math.tau * idx / petal_n
        ca, sa = math.cos(ang), math.sin(ang)
        cy, cz = 0.360 * ca, 0.360 * sa
        kit.add_cylinder_between(bm, (0.842, cy, cz), (0.866, cy, cz), 0.010, 0.009, segments=seg_f)

    # 4. Four Heavy Primary Hydraulic Vectoring Gimbal Cylinders (45/135/225/315 deg, X in [0.575, 0.822])
    for az_deg in (45.0, 135.0, 225.0, 315.0):
        az = math.radians(az_deg)
        ca, sa = math.cos(az), math.sin(az)
        cy, cz = 0.368 * ca, 0.368 * sa
        kit.add_cylinder_between(bm, (0.580, cy, cz), (0.725, cy, cz), 0.026, 0.026, segments=seg_t)
        kit.add_cylinder_between(bm, (0.575, cy, cz), (0.600, cy, cz), 0.032, 0.032, segments=seg_t)
        kit.add_cylinder_between(bm, (0.714, cy, cz), (0.736, cy, cz), 0.031, 0.031, segments=seg_t)
        kit.add_cylinder_between(bm, (0.732, cy, cz), (0.822, cy, cz), 0.0125, 0.0125, segments=seg_f)
        if is_hero:
            # Front spherical clevis eye aligning cleanly toward bypass_shroud aft trunnion clevis (X>=0.562!)
            kit.add_cylinder_between(bm, (0.563, cy, cz), (0.578, cy, cz), 0.016, 0.016, segments=12)
            # Cylinder gland seal nut + twin hydraulic port fittings + curved external feed line along cylinder top
            kit.add_cylinder_between(bm, (0.735, cy, cz), (0.752, cy, cz), 0.020, 0.018, segments=6)
            kit.add_swept_tube_3d(
                bm,
                [
                    (0.608, 0.398 * ca, 0.398 * sa),
                    (0.625, 0.415 * ca, 0.415 * sa),
                    (0.700, 0.415 * ca, 0.415 * sa),
                    (0.715, 0.398 * ca, 0.398 * sa),
                ],
                radius=0.0055,
                segments=8,
                corner_r=0.012,
                end_collars=True,
            )

    # 5. Hero-tier Dual Circumferential Hydraulic Supply/Return Manifold Rings + 18 Perimeter Flap Actuators!
    if is_hero:
        # Twin circumferential high/low-pressure hydraulic distribution rings (matches engine-nozzle.jpg!)
        for x_mr, r_mr in ((0.648, 0.366), (0.734, 0.370)):
            mr_prof = [(x_mr - 0.006, r_mr - 0.006), (x_mr - 0.006, r_mr + 0.006), (x_mr + 0.006, r_mr + 0.006), (x_mr + 0.006, r_mr - 0.006)]
            kit.add_lathe_x(bm, mr_prof, segments=seg, closed=True)
        for idx in range(petal_n):
            ang = math.tau * idx / petal_n
            ca, sa = math.cos(ang), math.sin(ang)
            ty, tz = -sa, ca
            cy, cz = 0.340 * ca, 0.340 * sa
            # Perimeter nozzle-flap hydraulic actuator barrel + gland nut + live-actuated piston rod into bulkhead
            kit.add_cylinder_between(bm, (0.625, cy, cz), (0.768, cy, cz), 0.0145, 0.0145, segments=12)
            kit.add_cylinder_between(bm, (0.622, cy, cz), (0.638, cy, cz), 0.0175, 0.0175, segments=12)
            kit.add_cylinder_between(bm, (0.762, cy, cz), (0.778, cy, cz), 0.0175, 0.0175, segments=6)
            rod_tip_x = 0.800 + 0.022 * aperture
            kit.add_cylinder_between(bm, (0.774, cy, cz), (rod_tip_x, cy, cz), 0.0085, 0.0085, segments=8)
            # Dual hex hydraulic T-fitting jumper stubs connecting both manifold rings into each actuator barrel!
            for x_f, r_f in ((0.648, 0.366), (0.734, 0.370)):
                kit.add_cylinder_between(bm, (x_f, cy, cz), (x_f, r_f * ca, r_f * sa), 0.0055, 0.0055, segments=6)
                kit.add_cylinder_between(bm, (x_f, (r_f - 0.014) * ca, (r_f - 0.014) * sa), (x_f, (r_f - 0.004) * ca, (r_f - 0.004) * sa), 0.009, 0.009, segments=6)
            # Forward twin-ear clevis bracket on bulkhead aft face + live bellcrank rocker arm inside bulkhead window!
            for s_ear in (-0.012, 0.012):
                kit.add_box(bm, (0.858, 0.360 * ca + s_ear * ty, 0.360 * sa + s_ear * tz), (0.014, 0.008, 0.008))
            kit.add_oriented_beam(
                bm,
                (rod_tip_x, 0.340 * ca, 0.340 * sa),
                (0.848 + 0.008 * aperture, (0.376 + 0.006 * aperture) * ca, (0.376 + 0.006 * aperture) * sa),
                width=0.010,
                height=0.014,
                up_hint=(0.0, ty, tz),
            )

    ob = kit.finalize_part(bm, part_def=part_def, section_id="40_nozzle", collection=collection, materials=materials, detail=detail)
    if shot_mode and fh_heat > 0.02:
        ob.data.materials.append(kit.build_flameholder_glow_material(heat=fh_heat))
    return ob


def _build_nozzle_petals_ring(part_def: dict[str, Any], collection: Any, materials: dict[str, Any], detail: dict[str, Any]) -> Any:
    bm = bmesh.new()
    seg = int(detail["seg_main"])
    seg_f = int(detail["seg_fine"])
    is_hero = bool(detail.get("is_hero", False))
    shot_mode = bool(detail.get("shot_mode", False))
    aperture = max(0.0, min(1.0, float(detail.get("nozzle_aperture", 0.0)))) if shot_mode else 0.0
    petals = int(detail["petal_count"])

    # Live kinematic nozzle expansion: r_end_pri opens from 0.236m (tight convergent) to 0.286m (full afterburner!)
    r_start_pri = 0.292
    r_end_pri = 0.236 + 0.050 * aperture
    r_start_sec = 0.278
    r_end_sec = 0.222 + 0.048 * aperture

    def _flap_r(x_val: float) -> float:
        u = (x_val - 0.916) / (1.248 - 0.916)
        return r_start_pri + (r_end_pri - r_start_pri) * u

    # 1. Aft Petal Hinge Ring & Inner Sync Collar (starts at X=0.902, exact 0.002 m aft of exhaust_diffuser X=0.900!)
    hinge_collar = [
        (0.902, 0.262),
        (0.902, 0.296),
        (0.934, 0.296),
        (0.942, 0.284),
        (0.942, 0.258),
    ]
    kit.add_lathe_x(bm, hinge_collar, segments=seg, closed=True)

    # Hero-tier secondary floating synchronization linkage ring translating cleanly with nozzle actuation!
    x_sync = 0.948 + 0.014 * aperture
    r_sync = 0.318 + 0.014 * aperture
    if is_hero:
        sync_prof = [(x_sync - 0.006, r_sync - 0.006), (x_sync - 0.006, r_sync + 0.006), (x_sync + 0.006, r_sync + 0.006), (x_sync + 0.006, r_sync - 0.006)]
        kit.add_lathe_x(bm, sync_prof, segments=seg, closed=True)

    # 2. Primary Outer Convergent-Divergent 3-Step Shingled Turkey-Feather Flaps!
    w0_pri = (math.tau * r_start_pri / petals) * 0.84
    w1_pri = (math.tau * 0.236 / petals) * 0.82
    kit.add_turkey_feather_flaps_x(
        bm,
        x_start=0.916,
        x_end=1.248,
        r_start=r_start_pri,
        r_end=r_end_pri,
        thickness=0.0095,
        width_start=w0_pri,
        width_end=w1_pri,
        count=petals,
        phase_deg=0.0,
        segmented_panels=is_hero,
        dorsal_rib=is_hero,
        edge_flanges=is_hero,
        rivets=is_hero,
    )

    # 3. Secondary Inner Interleaved Seal Flaps (offset by half pitch 180/N, tucked radially inside!)
    w0_sec = (math.tau * r_start_sec / petals) * 0.68
    w1_sec = (math.tau * 0.222 / petals) * 0.68
    kit.add_turkey_feather_flaps_x(
        bm,
        x_start=0.918,
        x_end=1.214,
        r_start=r_start_sec,
        r_end=r_end_sec,
        thickness=0.0075,
        width_start=w0_sec,
        width_end=w1_sec,
        count=petals,
        phase_deg=(180.0 / petals),
        segmented_panels=is_hero,
        dorsal_rib=False,
        edge_flanges=False,
    )

    # 4. Multi-Stage Articulated Pushrod Linkages, Bellcrank Yokes, Turnbuckles, Locknuts & Dorsal Clevis Brackets!
    r_lug = _flap_r(1.040) + 0.008
    r_shingle2 = _flap_r(1.138) + 0.005
    r_fwd_hinge = _flap_r(0.968) + 0.004
    for idx in range(petals):
        ang = math.tau * idx / petals
        ca, sa = math.cos(ang), math.sin(ang)
        ty, tz = -sa, ca

        p_front = (0.871, 0.360 * ca, 0.360 * sa)
        p_rear = (1.040, r_lug * ca, r_lug * sa)
        # Main machined actuator pushrod shaft (live kinematic vector from bulkhead to moving dorsal lug!)
        kit.add_cylinder_between(bm, p_front, p_rear, 0.0052, 0.0052, segments=seg_f)
        # Central hexagonal turnbuckle barrel sleeve interpolated along exact pushrod axis
        def _lerp_rod(frac: float) -> tuple[float, float, float]:
            return (
                p_front[0] + (p_rear[0] - p_front[0]) * frac,
                p_front[1] + (p_rear[1] - p_front[1]) * frac,
                p_front[2] + (p_rear[2] - p_front[2]) * frac,
            )

        kit.add_cylinder_between(bm, _lerp_rod(0.30), _lerp_rod(0.64), 0.0095, 0.0095, segments=6)

        # Forged twin-ear dorsal hinge clevis saddle seated solidly onto moving primary flap surface
        p_lug0 = (1.024, (r_lug - 0.010) * ca, (r_lug - 0.010) * sa)
        p_lug1 = (1.052, (r_lug + 0.010) * ca, (r_lug + 0.010) * sa)
        kit.add_oriented_beam(bm, p_lug0, p_lug1, width=0.020, height=0.015, up_hint=(0.0, ca, sa))

        if is_hero:
            # Front & rear turnbuckle jam-nuts along exact pushrod axis
            kit.add_cylinder_between(bm, _lerp_rod(0.26), _lerp_rod(0.31), 0.0115, 0.0115, segments=6)
            kit.add_cylinder_between(bm, _lerp_rod(0.63), _lerp_rod(0.68), 0.0115, 0.0115, segments=6)
            # Secondary triangular drag-link strut connecting live mid-sync ring down to flap forward hinge
            kit.add_cylinder_between(bm, (x_sync, r_sync * ca, r_sync * sa), (0.968, r_fwd_hinge * ca, r_fwd_hinge * sa), 0.0045, 0.0045, segments=8)
            # Aft secondary trailing stiffener strut from moving dorsal lug down to second shingle step
            kit.add_cylinder_between(bm, (1.044, (r_lug + 0.004) * ca, (r_lug + 0.004) * sa), (1.138, r_shingle2 * ca, r_shingle2 * sa), 0.0040, 0.0040, segments=8)
            # Twin-ear rear dorsal clevis flanks + transverse pivot pin
            for s_e in (-0.011, 0.011):
                kit.add_box(bm, (1.040, r_lug * ca + s_e * ty, r_lug * sa + s_e * tz), (0.024, 0.006, 0.006))
            kit.add_cylinder_between(
                bm,
                (1.040, r_lug * ca - 0.017 * ty, r_lug * sa - 0.017 * tz),
                (1.040, r_lug * ca + 0.017 * ty, r_lug * sa + 0.017 * tz),
                0.0048,
                0.0048,
                segments=8,
            )
            # Front spherical rod-end eye + transverse clevis pivot pin at bulkhead
            kit.add_cylinder_between(
                bm,
                (0.873, 0.360 * ca - 0.015 * ty, 0.360 * sa - 0.015 * tz),
                (0.873, 0.360 * ca + 0.015 * ty, 0.360 * sa + 0.015 * tz),
                0.0052,
                0.0052,
                segments=8,
            )

    return kit.finalize_part(bm, part_def=part_def, section_id="40_nozzle", collection=collection, materials=materials, detail=detail)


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
        "exhaust_diffuser": _build_exhaust_diffuser,
        "nozzle_petals_ring": _build_nozzle_petals_ring,
    }
    created: list[Any] = []
    for part_def in section["parts"]:
        created.append(builders[part_def["id"]](part_def, collection, materials, eff_detail))
    return created
