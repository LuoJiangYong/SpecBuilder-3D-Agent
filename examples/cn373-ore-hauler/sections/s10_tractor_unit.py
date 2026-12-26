"""Section 10: CN-373 6x6 Tractor Chassis, Asymmetric Split-Nose Cab & Lighting Stack."""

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
    objs: list[Any] = []

    # 1. tractor_chassis_axles (0=cab_dark_armor, 1=tire_rubber, 2=crimson_turbine_rim, 3=dump_ochre_yellow, 4=rail_marker_red)
    bm = bmesh.new()
    # Twin longitudinal main frame rails + deck (Z = 0.78..1.672, X = 1.12..9.04)
    for sy in (-0.82, 0.82):
        kit.add_box(bm, (5.08, sy, 1.18), (7.92, 0.44, 0.76), mat_idx=0)
    # Upper flatbed deck strictly topped at Z = 1.672
    kit.add_box(bm, (5.08, 0.0, 1.566), (7.94, 3.16, 0.212), mat_idx=0)
    # Side armored fuel/equipment pods between Axle 1 (7.35) & Axle 2 (3.65)
    for sy in (-1.78, 1.78):
        kit.add_box(bm, (5.52, sy, 1.12), (2.05, 0.62, 0.86), mat_idx=0)
        kit.add_box(bm, (5.52, sy + (0.315 if sy > 0 else -0.315), 1.24), (1.88, 0.04, 0.22), mat_idx=3)
    # Rear tandem fenders & continuous red LED clearance strips (X >= 1.14 clear of trailer X=1.05)
    for sy in (-1.82, 1.82):
        kit.add_box(bm, (2.92, sy, 1.56), (3.56, 0.66, 0.16), mat_idx=0)
        kit.add_box(bm, (2.92, sy + (0.34 if sy > 0 else -0.34), 1.56), (3.40, 0.04, 0.08), mat_idx=4)
    # Front bumper bar + recovery winch drum (X_max <= 9.08)
    kit.add_box(bm, (8.90, 0.0, 1.12), (0.28, 4.18, 0.56), mat_idx=0)
    kit.add_cylinder_pts(bm, (8.88, -0.45, 1.14), (8.88, 0.45, 1.14), 0.19, 0.19, segments=csegs, mat_idx=3)
    # 3 Axles / 6 Heavy Mining Wheels (grounded at Z = 0.0!)
    for ax in (7.35, 3.65, 1.95):
        kit.add_cylinder_pts(bm, (ax, -1.65, 0.72), (ax, 1.65, 0.72), 0.18, 0.18, segments=csegs, mat_idx=0)
        for wy in (-1.76, 1.76):
            kit.add_mining_wheel(
                bm, x=ax, y_center=wy, z_center=0.72, radius=0.72, width=0.56,
                tire_mat=1, rim_mat=2, hub_mat=0, segments=wsegs, spokes=spokes
            )
    objs.append(kit.finalize_part(bm, part_spec=parts["tractor_chassis_axles"], section_id=sid, collection=collection, materials=materials))

    # 2. split_nose_cab_body (0=cab_dark_armor, 1=dump_ochre_yellow, 2=cab_armored_glass, 3=hydraulic_chrome, 4=crimson_turbine_rim)
    bm = bmesh.new()
    # Starboard (Y < 0) full-height faceted armored crew cab (X = 4.95..9.05, Y = -2.10..-0.28, Z = 1.68..4.46)
    kit.add_box(bm, (7.00, -1.19, 3.07), (4.06, 1.80, 2.78), mat_idx=0)
    # Recessed armored windshield + guard bars
    kit.add_box(bm, (9.05, -1.19, 3.55), (0.08, 1.56, 0.84), mat_idx=2)
    for bz in (3.30, 3.80):
        kit.add_box(bm, (9.12, -1.19, bz), (0.04, 1.62, 0.05), mat_idx=0)
    # Yellow/red UEG hazard side stripe along starboard cab
    kit.add_box(bm, (7.00, -2.115, 2.95), (3.85, 0.04, 0.56), mat_idx=1)
    kit.add_box(bm, (7.00, -2.115, 2.58), (3.85, 0.04, 0.14), mat_idx=4)
    kit.add_box(bm, (7.00, -1.19, 4.435), (3.92, 1.74, 0.03), mat_idx=1)
    # Central recessed boarding canyon floor & vertical orange-yellow front boarding ladder (Y in [-0.26, +0.34])
    kit.add_box(bm, (6.50, 0.04, 1.86), (3.10, 0.54, 0.36), mat_idx=0)
    for ly in (-0.16, 0.22):
        kit.add_box(bm, (8.65, ly, 3.05), (0.08, 0.06, 2.50), mat_idx=1)
    for rz in range(7):
        kit.add_box(bm, (8.65, 0.03, 1.98 + rz * 0.34), (0.06, 0.30, 0.05), mat_idx=1)
    # Port (Y > 0) offset armored engine & power nacelle (X = 5.10..8.85, Y = 0.36..2.08, Z = 1.68..3.95)
    kit.add_box(bm, (6.95, 1.22, 2.81), (3.70, 1.70, 2.26), mat_idx=0)
    kit.add_box(bm, (8.85, 1.22, 2.75), (0.08, 1.44, 1.56), mat_idx=3)  # Front louver grille
    kit.add_box(bm, (6.95, 2.095, 2.85), (3.55, 0.04, 0.48), mat_idx=1)
    # Tall vertical exhaust stack behind port engine pod
    kit.add_cylinder_pts(bm, (5.25, 1.65, 3.96), (5.25, 1.65, 4.54), 0.16, 0.16, segments=csegs, mat_idx=3)
    # Rear inverted-U heavy roll-bar gantry & twin cryo tanks behind cab (X = 3.85..4.92)
    kit.add_box(bm, (4.55, -1.78, 2.95), (0.36, 0.32, 2.54), mat_idx=0)
    kit.add_box(bm, (4.55, 1.78, 2.95), (0.36, 0.32, 2.54), mat_idx=0)
    kit.add_box(bm, (4.55, 0.0, 4.38), (0.42, 3.88, 0.30), mat_idx=0)
    for ty in (-0.85, 0.85):
        kit.add_cylinder_pts(bm, (4.12, ty, 1.70), (4.12, ty, 3.35), 0.34, 0.34, segments=csegs, mat_idx=3)
    objs.append(kit.finalize_part(bm, part_spec=parts["split_nose_cab_body"], section_id=sid, collection=collection, materials=materials))

    # 3. tractor_lighting_stack (0=headlight_cold_white, 1=cab_cyan_beacon, 2=cab_dark_armor)
    bm = bmesh.new()
    # Roof brow cool-white work floodlights (strictly Z = 4.468..4.78, +0.008 m above cab roof Z = 4.460)
    kit.add_box(bm, (8.88, -1.19, 4.53), (0.28, 1.58, 0.124), mat_idx=2)
    for ly in (-1.68, -1.35, -1.03, -0.70):
        kit.add_box(bm, (9.04, ly, 4.56), (0.06, 0.22, 0.11), mat_idx=0)
    # Vivid cyan-blue LED corner beacons on roof eaves
    for bx, by in ((8.86, -2.02), (8.86, -0.36), (7.40, -2.02)):
        kit.add_box(bm, (bx, by, 4.54), (0.18, 0.14, 0.14), mat_idx=2)
        kit.add_box(bm, (bx, by, 4.68), (0.14, 0.12, 0.12), mat_idx=1)
    objs.append(kit.finalize_part(bm, part_spec=parts["tractor_lighting_stack"], section_id=sid, collection=collection, materials=materials))

    return objs
