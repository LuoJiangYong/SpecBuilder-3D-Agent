"""Section 20: CN-373 Fifth-Wheel Coupler & 4-Axle 8-Wheel Dump Semi-Trailer Frame."""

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

    # 1. fifth_wheel_coupler (0=cab_dark_armor, 1=hydraulic_chrome, 2=dump_ochre_yellow)
    bm = bmesh.new()
    # Heavy circular turntable kingpin resting at exact Z = 1.680 (+0.008 m above tractor deck Z = 1.672)
    kit.add_cylinder_pts(bm, (2.80, 0.0, 1.680), (2.80, 0.0, 1.92), 0.65, 0.62, segments=csegs, mat_idx=0)
    kit.add_cylinder_pts(bm, (2.80, 0.0, 1.92), (2.80, 0.0, 2.08), 0.34, 0.34, segments=csegs, mat_idx=1)
    # Twin inclined hitch arms running cleanly back to X = 1.058 (+0.008 m clear of trailer bulkhead X = 1.050)
    for sy in (-0.88, 0.88):
        kit.add_box(bm, (1.96, sy, 1.92), (1.80, 0.32, 0.36), mat_idx=0)
        kit.add_box(bm, (1.96, sy, 2.14), (1.76, 0.14, 0.08), mat_idx=2)
    kit.add_box(bm, (1.218, 0.0, 1.88), (0.32, 2.12, 0.20), mat_idx=0)
    objs.append(kit.finalize_part(bm, part_spec=parts["fifth_wheel_coupler"], section_id=sid, collection=collection, materials=materials))

    # 2. trailer_bogie_chassis (0=cab_dark_armor, 1=tire_rubber, 2=crimson_turbine_rim, 3=dump_ochre_yellow, 4=rail_marker_red)
    bm = bmesh.new()
    # Twin longitudinal heavy box-section semi-trailer beams (X = -10.950..+1.050, Z = 1.05..1.980)
    for sy in (-0.92, 0.92):
        kit.add_box(bm, (-4.95, sy, 1.48), (11.98, 0.46, 0.78), mat_idx=0)
    # Upper flatbed platform topped strictly at Z = 1.980 for iface_trailer_to_bed & iface_trailer_to_rams
    kit.add_box(bm, (-4.95, 0.0, 1.88), (12.00, 3.92, 0.20), mat_idx=0)
    # Outrigger hydraulic lift clevis shelves ahead of Axle 4 (X = 0.25..0.85, Y = ±2.06, Z_top = 1.980)
    for sy in (-2.04, 2.04):
        kit.add_box(bm, (0.45, sy, 1.82), (0.62, 0.36, 0.32), mat_idx=0)
    # Mid-trailer armored equipment / air-tank pods between Axle 4 (-0.75) and Axle 5 (-5.25)
    for sy in (-1.62, 1.62):
        kit.add_box(bm, (-3.00, sy, 1.24), (2.75, 0.68, 0.78), mat_idx=0)
        kit.add_box(bm, (-3.00, sy + (0.35 if sy > 0 else -0.35), 1.42), (2.60, 0.04, 0.16), mat_idx=3)
    # Full-length trailer side-rail hazard striping & intense red LED clearance light strips
    for sy in (-1.98, 1.98):
        kit.add_box(bm, (-4.95, sy, 1.86), (11.80, 0.06, 0.16), mat_idx=3)
        kit.add_box(bm, (-4.95, sy + (0.04 if sy > 0 else -0.04), 1.72), (11.60, 0.04, 0.07), mat_idx=4)
    # 4 Trailer Axles / 8 Heavy Mining Wheels (Axle 4 lead + Axles 5-6-7 rear tridem, grounded at Z = 0.0!)
    for ax in (-0.75, -5.25, -6.95, -8.65):
        kit.add_cylinder_pts(bm, (ax, -1.65, 0.72), (ax, 1.65, 0.72), 0.18, 0.18, segments=csegs, mat_idx=0)
        for wy in (-1.76, 1.76):
            kit.add_mining_wheel(
                bm, x=ax, y_center=wy, z_center=0.72, radius=0.72, width=0.56,
                tire_mat=1, rim_mat=2, hub_mat=0, segments=wsegs, spokes=spokes
            )
    objs.append(kit.finalize_part(bm, part_spec=parts["trailer_bogie_chassis"], section_id=sid, collection=collection, materials=materials))

    return objs
