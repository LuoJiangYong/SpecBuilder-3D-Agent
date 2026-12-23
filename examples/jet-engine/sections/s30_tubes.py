"""Section 30_tubes: High-density bypass ducts, 6-tube staggered harnesses, braided wraps & valve banks — v4.2."""

from __future__ import annotations

import math
from typing import Any

import bmesh  # type: ignore

import kit


def _build_lateral_systems(
    part_def: dict[str, Any],
    collection: Any,
    materials: dict[str, Any],
    detail: dict[str, Any],
    *,
    y_sign: float,
) -> Any:
    bm = bmesh.new()
    is_hero = bool(detail.get("is_hero", False))
    seg_big = int(detail["seg_tube"])
    seg_fine = int(detail["seg_fine"])
    folds = 10 if is_hero else int(detail["bellows_folds"])
    bolt_sides = int(detail["bolt_sides"])

    # -----------------------------------------------------------------------
    # 1. TWO LARGE METALLIC BYPASS / BLEED TRANSFER DUCTS INSIDE OPEN BAY
    #    Positioned at |Y|=0.304, Z=+-0.118 (clear of core r<=0.236 & truss |Y|>=0.360)
    # -----------------------------------------------------------------------
    duct_specs = [
        (0.118, -0.055 if y_sign > 0 else 0.045),
        (-0.118, 0.085 if y_sign > 0 else -0.075),
    ]
    for dz, bel_x in duct_specs:
        duct_path = [
            (-0.409, 0.302 * y_sign, dz),
            (-0.365, 0.304 * y_sign, dz),
            (0.020, 0.304 * y_sign, dz),
            (0.415, 0.304 * y_sign, dz),
            (0.459, 0.302 * y_sign, dz),
        ]
        kit.add_swept_tube_3d(
            bm,
            duct_path,
            radius=0.030,
            segments=seg_big,
            corner_r=0.025,
            corner_steps=4 if is_hero else 2,
        )

        # Bolted front & aft bulkhead mating flange collars + hero 6-bolt flange rings
        for x_fl, x_fl2, x_b in ((-0.409, -0.392, -0.392), (0.442, 0.459, 0.442)):
            kit.add_cylinder_between(
                bm,
                (x_fl, 0.302 * y_sign, dz),
                (x_fl2, 0.303 * y_sign, dz),
                0.039,
                0.039,
                segments=seg_big,
            )
            if is_hero:
                dir_x = 1.0 if x_fl < 0 else -1.0
                for k in range(6):
                    a = math.tau * k / 6 + 0.3
                    kit.add_hex_bolt(
                        bm,
                        (x_b, 0.303 * y_sign + 0.034 * math.cos(a), dz + 0.034 * math.sin(a)),
                        (dir_x, 0.0, 0.0),
                        head_r=0.0038,
                        head_h=0.005,
                        sides=bolt_sides,
                    )

        # 10-fold (hero) / 6-fold (std) corrugated metal bellows expansion joint + twin V-band collars
        kit.add_bellows_x(
            bm,
            x_start=bel_x - 0.072,
            x_end=bel_x + 0.072,
            r_inner=0.031,
            r_outer=0.042,
            folds=folds,
            segments=seg_big,
            center_yz=(0.304 * y_sign, dz),
        )

        # Twin heavy V-band coupling clamps with bolted pinch ears & radial support struts mating side truss
        for xc in (-0.245, 0.265):
            kit.add_cylinder_between(
                bm,
                (xc - 0.013, 0.304 * y_sign, dz),
                (xc + 0.013, 0.304 * y_sign, dz),
                0.039,
                0.039,
                segments=seg_big,
            )
            if is_hero:
                # V-band twin pinch ears + transverse clamping T-bolt
                s_z = 1.0 if dz > 0 else -1.0
                kit.add_box(bm, (xc, 0.304 * y_sign, dz + 0.041 * s_z), (0.022, 0.020, 0.014))
                kit.add_cylinder_between(bm, (xc, 0.288 * y_sign, dz + 0.043 * s_z), (xc, 0.320 * y_sign, dz + 0.043 * s_z), 0.004, 0.004, segments=6)
                # Pressure tap sensor boss + thin capillary sensing line hugging duct top/bottom
                kit.add_cylinder_between(bm, (xc + 0.045, 0.304 * y_sign, dz), (xc + 0.045, 0.304 * y_sign, dz + 0.048 * s_z), 0.006, 0.005, segments=6)
            kit.add_box(bm, (xc, 0.337 * y_sign, dz), (0.020, 0.042, 0.024))

    # -----------------------------------------------------------------------
    # 2. HIGH-DENSITY 6-TUBE STAGGERED CONTOURED HYDRAULIC & FUEL HARNESS (|Y| in [0.410, 0.464])
    #    4 primary parallel rigid tubes + 2 hero high-pressure staggered upper/lower crossover lines
    # -----------------------------------------------------------------------
    # Split-body machined CNC manifold & clamp blocks mating outer exoskeleton posts (|Y|=0.398 -> 0.001 m mate!)
    kit.add_box(bm, (-0.422, 0.422 * y_sign, 0.030), (0.048, 0.048, 0.152))
    kit.add_box(bm, (0.028, 0.418 * y_sign, 0.010), (0.044, 0.040, 0.132))
    kit.add_box(bm, (0.502, 0.420 * y_sign, -0.025), (0.056, 0.044, 0.142))

    if is_hero:
        # Two additional intermediate split-bar tube clamps + outer cover cap plates with hex bolts!
        for x_cl, z_cl, h_cl in ((-0.215, 0.052, 0.118), (0.265, -0.028, 0.118)):
            kit.add_box(bm, (x_cl, 0.432 * y_sign, z_cl), (0.022, 0.032, h_cl))
            for dz_b in (-h_cl * 0.42, h_cl * 0.42):
                kit.add_hex_bolt(bm, (x_cl, 0.448 * y_sign, z_cl + dz_b), (0.0, y_sign, 0.0), head_r=0.0048, head_h=0.0055, sides=bolt_sides)
        for xb, zb in (
            (-0.422, 0.092), (-0.422, -0.032), (-0.422, 0.030),
            (0.028, 0.064), (0.028, -0.044),
            (0.502, 0.032), (0.502, -0.082), (0.502, -0.025),
        ):
            kit.add_hex_bolt(bm, (xb, 0.446 * y_sign, zb), (0.0, y_sign, 0.0), head_r=0.006, head_h=0.007, washer_r=0.0085, washer_h=0.0032, sides=bolt_sides)

    # 4 slim parallel curved rigid steel lines sweeping across exterior side + aft bulkhead feed elbows
    z_offsets = (0.042, 0.014, -0.014, -0.042)
    for idx, zo in enumerate(z_offsets):
        y_lane = (0.426 + (0.012 if idx % 2 == 0 else 0.0)) * y_sign
        tube_pts = [
            (-0.402, 0.424 * y_sign, 0.030 + zo),
            (-0.280, y_lane, 0.055 + zo * 0.92),
            (-0.110, y_lane, 0.048 + zo * 0.92),
            (0.028, 0.422 * y_sign, 0.010 + zo * 0.90),
            (0.220, y_lane, -0.022 + zo * 0.90),
            (0.380, y_lane, -0.036 + zo * 0.90),
            (0.478, 0.422 * y_sign, -0.025 + zo * 0.90),
        ]
        kit.add_swept_tube_3d(
            bm,
            tube_pts,
            radius=0.0068,
            segments=seg_fine,
            corner_r=0.038,
            corner_steps=4 if is_hero else 2,
            end_collars=is_hero,
        )
        # Aft nozzle-feed elbow turning cleanly inward to mate aft bulkhead/diffuser ring
        kit.add_swept_tube_3d(
            bm,
            [
                (0.526, 0.420 * y_sign, -0.025 + zo * 0.90),
                (0.542, 0.412 * y_sign, -0.025 + zo * 0.90),
                (0.545, 0.360 * y_sign, -0.020 + zo * 0.85),
            ],
            radius=0.0068,
            segments=seg_fine,
            corner_r=0.012,
            corner_steps=3 if is_hero else 1,
            end_collars=is_hero,
        )

    # Hero-tier 2 staggered outer high-pressure crossover lines with braided sleeve rings & hex AN couplings!
    if is_hero:
        hp_upper = [
            (-0.402, 0.432 * y_sign, 0.082),
            (-0.260, 0.452 * y_sign, 0.145),
            (-0.040, 0.456 * y_sign, 0.172),
            (0.220, 0.456 * y_sign, 0.155),
            (0.410, 0.448 * y_sign, 0.095),
            (0.484, 0.424 * y_sign, 0.028),
        ]
        kit.add_swept_tube_3d(bm, hp_upper, radius=0.0075, segments=10, corner_r=0.048, corner_steps=4, end_collars=True)
        # Inline hex union coupling on upper HP line
        kit.add_cylinder_between(bm, (0.065, 0.456 * y_sign, 0.166), (0.098, 0.456 * y_sign, 0.164), 0.012, 0.012, segments=6)

        # Twin parallel lower braided flex loops with periodic stainless steel tie-bands!
        for k_fl, (dy_fl, dz_fl, rad_fl) in enumerate(((0.008, -0.026, 0.0085),)):
            flex2 = [
                (-0.402, (0.422 + dy_fl) * y_sign, -0.055),
                (-0.270, (0.444 + dy_fl) * y_sign, -0.178 + dz_fl),
                (-0.060, (0.448 + dy_fl) * y_sign, -0.222 + dz_fl),
                (0.200, (0.448 + dy_fl) * y_sign, -0.222 + dz_fl),
                (0.400, (0.442 + dy_fl) * y_sign, -0.172 + dz_fl),
                (0.482, (0.422 + dy_fl) * y_sign, -0.090),
            ]
            kit.add_swept_tube_3d(bm, flex2, radius=rad_fl, segments=10, corner_r=0.048, corner_steps=4, end_collars=True)
        # Real twin-ring cylindrical arc P-clamps seated dead-center on the flat horizontal span X in [-0.06, +0.18]!
        for x_tb in (-0.05, 0.065, 0.18):
            kit.add_cylinder_between(bm, (x_tb - 0.009, 0.440 * y_sign, -0.195), (x_tb + 0.009, 0.440 * y_sign, -0.195), 0.0155, 0.0155, segments=14)
            kit.add_cylinder_between(bm, (x_tb - 0.009, 0.456 * y_sign, -0.248), (x_tb + 0.009, 0.456 * y_sign, -0.248), 0.0135, 0.0135, segments=14)
            kit.add_oriented_beam(bm, (x_tb, 0.440 * y_sign, -0.195), (x_tb, 0.456 * y_sign, -0.248), width=0.012, height=0.008, up_hint=(1.0, 0.0, 0.0))
            kit.add_hex_bolt(bm, (x_tb, 0.455 * y_sign, -0.222), (0.0, y_sign, 0.0), head_r=0.0042, head_h=0.005, sides=bolt_sides)
        # Periodic metallic braided crimp rings strictly seated along the flat span X in [-0.05, +0.18]
        for x_br in (0.005, 0.125):
            kit.add_cylinder_between(bm, (x_br - 0.004, 0.440 * y_sign, -0.195), (x_br + 0.004, 0.440 * y_sign, -0.195), 0.0128, 0.0128, segments=12)
            kit.add_cylinder_between(bm, (x_br - 0.004, 0.456 * y_sign, -0.248), (x_br + 0.004, 0.456 * y_sign, -0.248), 0.0108, 0.0108, segments=12)

    # Secondary lower braided flex loop (present in both standard & hero)
    flex_pts = [
        (-0.402, 0.422 * y_sign, -0.035),
        (-0.290, 0.436 * y_sign, -0.145),
        (-0.080, 0.440 * y_sign, -0.195),
        (0.180, 0.440 * y_sign, -0.195),
        (0.390, 0.434 * y_sign, -0.145),
        (0.482, 0.420 * y_sign, -0.082),
    ]
    kit.add_swept_tube_3d(
        bm,
        flex_pts,
        radius=0.0105,
        segments=max(8, seg_fine),
        corner_r=0.048,
        corner_steps=4 if is_hero else 2,
        end_collars=is_hero,
    )

    # -----------------------------------------------------------------------
    # 3. HERO FRONT & AFT MULTI-HOSE CONTOURED VERTICAL WRAPS (Matches engine.jpg dense front hoses!)
    #    Tucked cleanly at |Y| in [0.340, 0.348] (between bypass ducts |Y|<=0.334 & truss |Y|>=0.353!)
    # -----------------------------------------------------------------------
    if is_hero:
        # Front 5-hose dense braided wrap behind front bulkhead
        for dx_v in (-0.372, -0.352, -0.332, -0.312, -0.292):
            v_pts = [
                (dx_v, 0.275 * y_sign, 0.220),
                (dx_v, 0.344 * y_sign, 0.165),
                (dx_v, 0.346 * y_sign, 0.0),
                (dx_v, 0.344 * y_sign, -0.165),
                (dx_v, 0.275 * y_sign, -0.220),
            ]
            kit.add_swept_tube_3d(bm, v_pts, radius=0.0058, segments=8, corner_r=0.030, corner_steps=3, end_collars=True)
        # Retaining strap clamp + bolted front circumferential arc bleed conduit & capillary sensing bridge!
        kit.add_box(bm, (-0.332, 0.346 * y_sign, 0.0), (0.098, 0.016, 0.018))
        # Front circumferential arc bleed conduit wrapping closely behind front bulkhead (matches step3-parts.jpg!)
        arc_pts = [
            (-0.394, 0.278 * y_sign, 0.210),
            (-0.394, 0.322 * y_sign, 0.155),
            (-0.394, 0.344 * y_sign, 0.060),
            (-0.394, 0.344 * y_sign, -0.060),
            (-0.394, 0.322 * y_sign, -0.155),
            (-0.394, 0.278 * y_sign, -0.210),
        ]
        kit.add_swept_tube_3d(bm, arc_pts, radius=0.0072, segments=10, corner_r=0.028, corner_steps=3, end_collars=True)
        # Fine capillary cross-connect sensing line between upper & lower bypass ducts with hex T-junction boss!
        cap_pts = [
            (0.145, 0.312 * y_sign, 0.088),
            (0.145, 0.338 * y_sign, 0.042),
            (0.145, 0.338 * y_sign, -0.042),
            (0.145, 0.312 * y_sign, -0.088),
        ]
        kit.add_swept_tube_3d(bm, cap_pts, radius=0.0040, segments=6, corner_r=0.012, corner_steps=2, end_collars=True)
        kit.add_cylinder_between(bm, (0.145, 0.332 * y_sign, -0.008), (0.145, 0.332 * y_sign, 0.008), 0.0085, 0.0085, segments=6)

        # Aft 4-hose dense curved conduit wrap ahead of aft bulkhead
        for dx_a in (0.332, 0.352, 0.372, 0.392):
            a_pts = [
                (dx_a, 0.285 * y_sign, 0.205),
                (dx_a, 0.344 * y_sign, 0.145),
                (dx_a, 0.346 * y_sign, 0.0),
                (dx_a, 0.344 * y_sign, -0.145),
                (dx_a, 0.285 * y_sign, -0.205),
            ]
            kit.add_swept_tube_3d(bm, a_pts, radius=0.0055, segments=8, corner_r=0.030, corner_steps=3, end_collars=True)
        kit.add_box(bm, (0.362, 0.346 * y_sign, 0.0), (0.080, 0.016, 0.018))

    # -----------------------------------------------------------------------
    # 4. ASYMMETRIC PORT VS. STARBOARD INDUSTRIAL INSTRUMENTATION & VALVE BANKS IN MID BAY
    # -----------------------------------------------------------------------
    if y_sign > 0:
        # PORT: Finned Aluminum ECU / Fuel Control Box + 3 Military Cannon Plugs + 4-Gang Solenoid Valve Bank!
        kit.add_box(bm, (-0.15, 0.308, 0.0), (0.148, 0.056, 0.088))
        n_ribs = 9 if is_hero else 4
        for i in range(n_ribs):
            rx = -0.210 + 0.12 * (i / max(n_ribs - 1, 1))
            kit.add_box(bm, (rx, 0.340, 0.0), (0.0055, 0.016, 0.080))
        if is_hero:
            # 3 Circular military aviation Cannon-Plug electrical connectors on ECU forward flank
            for z_cp in (-0.024, 0.0, 0.024):
                kit.add_cylinder_between(bm, (-0.242, 0.308, z_cp), (-0.222, 0.308, z_cp), 0.011, 0.010, segments=12)
            # 4-Gang Fuel Metering Solenoid Valve Bank (matches step3-parts.jpg dense valve rack!)
            kit.add_box(bm, (0.06, 0.308, 0.0), (0.135, 0.044, 0.046))
            for xs_v in (0.012, 0.044, 0.076, 0.108):
                kit.add_cylinder_between(bm, (xs_v, 0.308, 0.020), (xs_v, 0.308, 0.054), 0.012, 0.011, segments=12)
                kit.add_cylinder_between(bm, (xs_v, 0.308, 0.052), (xs_v, 0.308, 0.060), 0.006, 0.006, segments=6)
                # Fine capillary jumper from each solenoid valve upward into upper bypass manifold rail
                kit.add_swept_tube_3d(bm, [(xs_v, 0.322, 0.010), (xs_v, 0.336, 0.058), (xs_v, 0.312, 0.088)], radius=0.0038, segments=6, corner_r=0.010)

        # Forward ECU feed conduit into front bulkhead
        kit.add_swept_tube_3d(
            bm,
            [(-0.408, 0.305, 0.0), (-0.310, 0.322, 0.0), (-0.220, 0.308, 0.0)],
            radius=0.0075,
            segments=seg_fine,
            corner_r=0.022,
            corner_steps=3 if is_hero else 2,
            end_collars=is_hero,
        )
        # 3-Way fuel distributor junction block & twin jumper tubes connecting to ECU + aft bulkhead return
        kit.add_box(bm, (0.22, 0.306, -0.005), (0.095, 0.054, 0.072))
        for dz_j in (-0.018, 0.018):
            kit.add_swept_tube_3d(
                bm,
                [(-0.08, 0.312, dz_j), (0.06, 0.330, dz_j), (0.175, 0.310, dz_j - 0.004)],
                radius=0.0062,
                segments=seg_fine,
                corner_r=0.025,
                corner_steps=3 if is_hero else 2,
                end_collars=is_hero,
            )
        if is_hero:
            # Aft return line from distributor block cleanly into aft bulkhead
            kit.add_swept_tube_3d(bm, [(0.265, 0.306, -0.005), (0.355, 0.320, -0.005), (0.458, 0.302, -0.005)], radius=0.0075, segments=8, corner_r=0.022, end_collars=True)
    else:
        # STARBOARD: Pressurized Accumulator Bottle + Pressure Gauge + Bleed Regulator Valve + Dual Sensor Pods!
        kit.add_cylinder_between(bm, (-0.23, -0.305, 0.0), (0.04, -0.305, 0.0), 0.036, 0.036, segments=seg_big)
        kit.add_cylinder_between(bm, (-0.26, -0.305, 0.0), (-0.225, -0.305, 0.0), 0.018, 0.036, segments=seg_big)
        kit.add_cylinder_between(bm, (0.035, -0.305, 0.0), (0.07, -0.305, 0.0), 0.036, 0.018, segments=seg_big)
        # Forward accumulator feeder line plugging cleanly into front bulkhead
        kit.add_swept_tube_3d(
            bm,
            [(-0.408, -0.305, 0.0), (-0.335, -0.320, 0.0), (-0.258, -0.305, 0.0)],
            radius=0.0085,
            segments=seg_fine,
            corner_r=0.022,
            corner_steps=3 if is_hero else 2,
            end_collars=is_hero,
        )
        # Mounting strap collars around accumulator
        for xs in (-0.17, -0.02):
            kit.add_cylinder_between(bm, (xs - 0.010, -0.305, 0.0), (xs + 0.010, -0.305, 0.0), 0.041, 0.041, segments=seg_big)
        if is_hero:
            # Side-mounted circular analog pressure gauge dial + relief valve tee on accumulator
            kit.add_cylinder_between(bm, (-0.095, -0.335, 0.0), (-0.095, -0.352, 0.0), 0.018, 0.018, segments=16)
            kit.add_cylinder_between(bm, (-0.095, -0.351, 0.0), (-0.095, -0.355, 0.0), 0.014, 0.014, segments=16)

        # Bleed-air pressure regulator valve dome + sensor junction box + aft discharge line
        kit.add_box(bm, (0.22, -0.308, 0.0), (0.094, 0.056, 0.074))
        kit.add_cylinder_between(bm, (0.22, -0.308, 0.034), (0.22, -0.308, 0.068), 0.026, 0.020, segments=seg_big)
        if is_hero:
            # Regulator diaphragm flange ring, 6 bolts, top adjustment stem & aft line into aft bulkhead
            kit.add_cylinder_between(bm, (0.22, -0.308, 0.044), (0.22, -0.308, 0.052), 0.032, 0.032, segments=16)
            kit.add_cylinder_between(bm, (0.22, -0.308, 0.066), (0.22, -0.308, 0.082), 0.008, 0.008, segments=6)
            kit.add_swept_tube_3d(bm, [(0.265, -0.308, 0.0), (0.355, -0.320, 0.0), (0.458, -0.302, 0.0)], radius=0.008, segments=8, corner_r=0.022, end_collars=True)
            # Dual sensor manifold jumper lines branching to lower bypass duct
            kit.add_swept_tube_3d(bm, [(0.19, -0.326, -0.034), (0.19, -0.338, -0.078), (0.19, -0.312, -0.090)], radius=0.005, segments=8, corner_r=0.012, end_collars=True)

        # Transfer line linking accumulator directly into bleed valve
        kit.add_swept_tube_3d(
            bm,
            [(0.065, -0.305, 0.0), (0.125, -0.318, 0.008), (0.178, -0.308, 0.0)],
            radius=0.008,
            segments=seg_fine,
            corner_r=0.022,
            corner_steps=3 if is_hero else 2,
            end_collars=is_hero,
        )

    return kit.finalize_part(bm, part_def=part_def, section_id="30_tubes", collection=collection, materials=materials, detail=detail)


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
    created: list[Any] = []
    for part_def in section["parts"]:
        pid = part_def["id"]
        if pid == "fuel_manifold_port":
            created.append(_build_lateral_systems(part_def, collection, materials, eff_detail, y_sign=1.0))
        elif pid == "bleed_duct_starboard":
            created.append(_build_lateral_systems(part_def, collection, materials, eff_detail, y_sign=-1.0))
        else:
            raise KeyError(f"Unsupported part in 30_tubes: {pid}")
    return created
