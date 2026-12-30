"""Section 10: Quad Articulated Permafrost Track Pontoons, Suspension Frame & Arctic Ice-Plow."""

from __future__ import annotations

import math
from typing import Any

import bmesh  # type: ignore

import kit


def _add_track_pod(
    bm: Any,
    *,
    x_center: float,
    y_center: float,
    wheel_segs: int,
    cyl_segs: int,
    grouser_count: int,
) -> None:
    """Build one complete articulated heavy permafrost track pontoon (Z = 0.000..1.480).

    Material slots for armored_track_pontoons:
      0=track_steel_rubber, 1=hull_gunmetal, 2=hazard_ochre, 3=brushed_titanium
    """
    out_sign = 1.0 if y_center >= 0.0 else -1.0
    half_len = 1.64  # total pod track length = 3.28 m
    track_w = 0.78

    # Outer rubber/steel track belt silhouette (trapezoidal permafrost crawler profile, Z = 0.000..1.160)
    belt_profile = [
        (x_center - 1.12, 0.000),
        (x_center + 1.12, 0.000),
        (x_center + half_len, 0.560),
        (x_center + 1.38, 1.140),
        (x_center - 1.38, 1.140),
        (x_center - half_len, 0.560),
    ]
    kit.add_extruded_xz_polygon(bm, belt_profile, y_center, track_w, mat_idx=0)

    # Raised transverse permafrost ice-cleat grouser shoes along bottom, top, and angled ramps
    for i in range(grouser_count):
        frac = i / max(1, grouser_count - 1)
        gx = x_center - 1.06 + frac * 2.12
        # Bottom cleats touching Z=0.000..0.045
        kit.add_box(bm, (gx, y_center, 0.022), (0.09, track_w + 0.04, 0.044), mat_idx=0)
        # Top track return cleats
        tx = x_center - 1.28 + frac * 2.56
        kit.add_box(bm, (tx, y_center, 1.158), (0.09, track_w + 0.04, 0.044), mat_idx=0)
    # Angled ramp cleats on front and rear slopes
    for sgn in (-1.0, 1.0):
        for r_frac in (0.33, 0.67):
            rx = x_center + sgn * (1.12 + r_frac * (half_len - 1.12))
            rz = r_frac * 0.560
            kit.add_box(bm, (rx, y_center, rz + 0.02), (0.08, track_w + 0.04, 0.05), rot_y=-sgn * 0.80, mat_idx=0)

    # Heavy gunmetal bogie core & outboard recessed armor shield beam
    bogie_profile = [
        (x_center - 1.04, 0.160),
        (x_center + 1.04, 0.160),
        (x_center + 1.46, 0.580),
        (x_center + 1.26, 0.980),
        (x_center - 1.26, 0.980),
        (x_center - 1.46, 0.580),
    ]
    kit.add_extruded_xz_polygon(bm, bogie_profile, y_center, track_w + 0.06, mat_idx=1)

    # Outboard armor side-skirt trim & ochre hazard band along bogie spine
    y_out = y_center + out_sign * (track_w * 0.5 + 0.045)
    kit.add_box(bm, (x_center, y_out, 0.66), (2.28, 0.05, 0.24), mat_idx=1)
    kit.add_box(bm, (x_center, y_out + out_sign * 0.025, 0.66), (1.96, 0.024, 0.10), mat_idx=2)

    # Twin ochre heavy drive & idler sprockets at front/rear apex (Z = 0.60)
    for sx in (-1.22, 1.22):
        kit.add_cylinder_pts(
            bm,
            (x_center + sx, y_center - track_w * 0.54, 0.60),
            (x_center + sx, y_center + track_w * 0.54, 0.60),
            0.34,
            0.34,
            segments=wheel_segs,
            mat_idx=2,
        )
        kit.add_cylinder_pts(
            bm,
            (x_center + sx, y_center - track_w * 0.58, 0.60),
            (x_center + sx, y_center + track_w * 0.58, 0.60),
            0.16,
            0.16,
            segments=cyl_segs,
            mat_idx=3,
        )

    # 4 lower road wheels with titanium hubcaps
    for rx in (-0.84, -0.28, 0.28, 0.84):
        kit.add_cylinder_pts(
            bm,
            (x_center + rx, y_center - track_w * 0.52, 0.34),
            (x_center + rx, y_center + track_w * 0.52, 0.34),
            0.24,
            0.24,
            segments=wheel_segs,
            mat_idx=1,
        )
        kit.add_cylinder_pts(
            bm,
            (x_center + rx, y_center - track_w * 0.56, 0.34),
            (x_center + rx, y_center + track_w * 0.56, 0.34),
            0.11,
            0.11,
            segments=cyl_segs,
            mat_idx=3,
        )

    # Armored beveled top mudguard hood (Z = 1.20..1.38)
    kit.add_frustum_box(
        bm,
        (x_center, y_center, 1.20),
        (3.16, 0.90),
        (2.68, 0.82),
        0.18,
        mat_idx=1,
    )
    # Ochre corner bumper strips on mudguard edges
    for sx in (-1.42, 1.42):
        kit.add_box(bm, (x_center + sx, y_center, 1.24), (0.16, 0.88, 0.08), mat_idx=2)

    # Machined suspension turret mounting pedestal strictly topped at Z = 1.480!
    kit.add_box(bm, (x_center, y_center, 1.430), (1.08, 0.68, 0.100), mat_idx=1)
    kit.add_cylinder_pts(
        bm,
        (x_center, y_center, 1.380),
        (x_center, y_center, 1.480),
        0.30,
        0.28,
        segments=wheel_segs,
        mat_idx=3,
    )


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
    csegs = int(detail["cyl_segs"])
    grousers = int(detail["grouser_count"])
    objs: list[Any] = []

    # 1. armored_track_pontoons (Z = 0.000..1.480)
    # Slots: 0=track_steel_rubber, 1=hull_gunmetal, 2=hazard_ochre, 3=brushed_titanium
    bm = bmesh.new()
    pod_xs = (2.40, -2.65)
    pod_ys = (-1.68, 1.68)
    for px in pod_xs:
        for py in pod_ys:
            _add_track_pod(bm, x_center=px, y_center=py, wheel_segs=wsegs, cyl_segs=csegs, grouser_count=grousers)
        # Heavy articulated transverse torsion axle & central differential gearbox linking port/starboard pods
        kit.add_cylinder_pts(bm, (px, -1.32, 0.66), (px, 1.32, 0.66), 0.17, 0.17, segments=csegs, mat_idx=1)
        kit.add_box(bm, (px, 0.0, 0.68), (0.62, 0.72, 0.56), mat_idx=1)
        kit.add_box(bm, (px, 0.0, 1.18), (0.56, 0.58, 0.60), mat_idx=1)  # Central vertical differential tower to Z=1.480
        kit.add_cylinder_pts(bm, (px, 0.0, 1.24), (px, 0.0, 1.480), 0.22, 0.22, segments=csegs, mat_idx=3)
    # Longitudinal belly skid-plate spine connecting front & rear axle housings
    kit.add_box(bm, (-0.125, 0.0, 0.66), (5.05, 0.64, 0.24), mat_idx=1)
    kit.add_box(bm, (-0.125, 0.0, 0.52), (4.60, 0.54, 0.08), mat_idx=2)
    objs.append(
        kit.finalize_part(
            bm, part_spec=parts["armored_track_pontoons"], section_id=sid, collection=collection, materials=materials
        )
    )

    # 2. chassis_suspension_frame (Z = 1.488..2.020)
    # Slots: 0=hull_gunmetal, 1=hazard_ochre, 2=brushed_titanium, 3=track_steel_rubber
    bm = bmesh.new()
    # Twin longitudinal heavy box-girder spine rails (Z = 1.488..2.020, X = -4.85..+4.42)
    for sy in (-0.86, 0.86):
        kit.add_box(bm, (-0.215, sy, 1.754), (9.27, 0.44, 0.532), mat_idx=0)
    # Flat machined top mounting deck strictly topped at Z = 2.020 (full hull width Y = +/-1.96)
    kit.add_box(bm, (-0.215, 0.0, 1.940), (9.32, 3.92, 0.160), mat_idx=0)
    # Center belly structural bridge resting at Z = 1.488 over differential towers
    kit.add_box(bm, (-0.125, 0.0, 1.674), (6.40, 1.28, 0.372), mat_idx=0)

    # Quad articulated bogie suspension yokes & twin titanium hydraulic coil-over dampers (bottom strictly at Z=1.488)
    for px in pod_xs:
        for py in pod_ys:
            out_s = 1.0 if py > 0 else -1.0
            # Bogie turret yoke plate resting at Z = 1.488 (+0.008 m above track pedestal Z=1.480)
            kit.add_box(bm, (px, py, 1.568), (1.16, 0.72, 0.160), mat_idx=0)
            kit.add_box(bm, (px, py - out_s * 0.35, 1.76), (0.96, 0.94, 0.24), mat_idx=0)
            # Twin brushed titanium hydraulic suspension cylinders per track pod (bottom rim >= 1.515 > 1.488)
            for dx in (-0.34, 0.34):
                kit.add_cylinder_pts(
                    bm, (px + dx, py, 1.565), (px + dx, py - out_s * 0.22, 1.94), 0.080, 0.080, segments=csegs, mat_idx=2
                )
            # Heavy wheel-arch flare apron above each track pod
            kit.add_box(bm, (px, py, 1.95), (3.18, 0.94, 0.13), mat_idx=0)
            kit.add_box(bm, (px, py + out_s * 0.46, 1.95), (2.90, 0.04, 0.10), mat_idx=1)

    # Central side boarding catwalk steps & cryo-utility tool lockers between front/rear tracks (X = -0.88..+0.64)
    for sy in (-1.74, 1.74):
        out_s = 1.0 if sy > 0 else -1.0
        kit.add_box(bm, (-0.12, sy, 1.78), (1.48, 0.72, 0.36), mat_idx=0)
        # Boarding stair treads & ochre grip strips (strictly |Y| <= 2.1825 <= 2.20)
        for step_i in range(2):
            sz = 1.54 + step_i * 0.22
            kit.add_box(bm, (-0.12, sy + out_s * (0.34 - step_i * 0.08), sz), (1.10, 0.18, 0.06), mat_idx=3)
            kit.add_box(bm, (-0.12, sy + out_s * (0.43 - step_i * 0.08), sz), (1.10, 0.025, 0.05), mat_idx=1)

    # Angled V-wedge Arctic Ice-Plow / Snow-Dozer Blade at front nose (strictly X<=5.24, |Y|<=2.16, Z in 1.49..2.01)
    for sy_sign in (-1.0, 1.0):
        # Twin dual-tier titanium hydraulic push-rams & gland collars linking front chassis to plow wings
        kit.add_cylinder_pts(
            bm, (4.35, sy_sign * 0.86, 1.66), (4.80, sy_sign * 1.08, 1.64), 0.078, 0.062, segments=csegs, mat_idx=2
        )
        kit.add_cylinder_pts(
            bm, (4.35, sy_sign * 0.86, 1.88), (4.82, sy_sign * 1.06, 1.88), 0.064, 0.050, segments=csegs, mat_idx=2
        )
        kit.add_cylinder_pts(
            bm, (4.54, sy_sign * 0.95, 1.65), (4.60, sy_sign * 0.98, 1.65), 0.092, 0.092, segments=csegs, mat_idx=1
        )
        kit.add_cylinder_pts(
            bm, (4.38, sy_sign * 0.42, 1.74), (4.94, sy_sign * 0.22, 1.74), 0.052, 0.052, segments=csegs, mat_idx=0
        )
        # Left/Right swept ice-breaker wedge blades meeting at front center prow
        wing_angle = -sy_sign * math.radians(17.0)
        kit.add_box(
            bm, (4.78, sy_sign * 0.98, 1.755), (0.18, 2.06, 0.44), rot_z=wing_angle, rot_y=math.radians(8.0), mat_idx=0
        )
        # Ochre hazard upper snow-deflector lip & hardened cutting edge along plow wings
        kit.add_box(
            bm, (4.81, sy_sign * 0.98, 1.965), (0.20, 2.02, 0.075), rot_z=wing_angle, mat_idx=1
        )
        kit.add_box(
            bm, (4.75, sy_sign * 0.98, 1.535), (0.18, 2.02, 0.065), rot_z=wing_angle, mat_idx=2
        )
    # Central reinforced V-prow ice-splitter spine
    kit.add_box(bm, (5.10, 0.0, 1.755), (0.16, 0.24, 0.48), mat_idx=1)

    # Rear armored recovery bumper & tow shackles (X = -5.18..-4.82)
    kit.add_box(bm, (-4.98, 0.0, 1.76), (0.36, 3.60, 0.44), mat_idx=0)
    kit.add_box(bm, (-5.17, 0.0, 1.84), (0.04, 3.24, 0.14), mat_idx=1)
    for sy in (-1.15, 1.15):
        kit.add_box(bm, (-5.14, sy, 1.68), (0.10, 0.18, 0.16), mat_idx=2)

    objs.append(
        kit.finalize_part(
            bm, part_spec=parts["chassis_suspension_frame"], section_id=sid, collection=collection, materials=materials
        )
    )

    return objs
