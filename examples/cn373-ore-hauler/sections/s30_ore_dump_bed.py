"""Section 30: CN-373 6-Bay Ribbed Ore Dump Bed, 33-Deg Hydraulic Lift Rams & Rear Bumper."""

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
    objs: list[Any] = []

    # 1. ore_dump_hopper_bed (0=dump_ochre_yellow, 1=cab_dark_armor, 2=crimson_turbine_rim, 3=hydraulic_chrome)
    # Pivot at [-9.65, 0.0, 2.02]; base rests at Z = 1.988 (+0.008 m above trailer deck Z = 1.980)
    bm = bmesh.new()
    # Matte charcoal-black V-beveled lower hopper belly (X = -10.80..+0.90, Z = 1.988..2.88)
    kit.add_box(bm, (-4.95, 0.0, 2.28), (11.65, 3.10, 0.584), mat_idx=1)
    kit.add_box(bm, (-4.95, 0.0, 2.72), (11.65, 3.56, 0.34), mat_idx=1)
    # Optional dark crimson horizontal accent stripe along lower bevel
    for sy in (-1.80, 1.80):
        kit.add_box(bm, (-4.95, sy, 2.72), (11.40, 0.05, 0.14), mat_idx=2)
    # Hollow open-top construction yellow-ochre upper dump walls (Z = 2.88..4.88, |Y| <= 1.88)
    for sy in (-1.74, 1.74):
        kit.add_box(bm, (-4.95, sy, 3.88), (11.65, 0.26, 2.00), mat_idx=0)
    kit.add_box(bm, (0.76, 0.0, 3.88), (0.28, 3.74, 2.00), mat_idx=0)   # Front bulkhead
    kit.add_box(bm, (-10.64, 0.0, 3.65), (0.26, 3.74, 1.54), mat_idx=0) # Rear sloped lip
    kit.add_box(bm, (-4.95, 0.0, 3.00), (11.20, 3.22, 0.24), mat_idx=1) # Inner steel hopper floor
    # EXACT 7 tapered external vertical ribs framing 6 recessed latched bays per side!
    rib_xs = [-10.60 + i * (11.30 / 6.0) for i in range(7)]
    for rx in rib_xs:
        for sy in (-1.90, 1.90):
            kit.add_box(bm, (rx, sy, 3.86), (0.24, 0.11, 2.02), mat_idx=0)
            kit.add_box(bm, (rx, sy, 2.80), (0.30, 0.12, 0.22), mat_idx=1)
    # 6 Recessed access panels + twin latch bars per side between the 7 ribs
    for bi in range(6):
        bx = 0.5 * (rib_xs[bi] + rib_xs[bi + 1])
        for sy in (-1.88, 1.88):
            kit.add_box(bm, (bx, sy, 3.42), (1.12, 0.04, 0.72), mat_idx=1)
            kit.add_box(bm, (bx - 0.30, sy + (0.03 if sy > 0 else -0.03), 3.05), (0.12, 0.04, 0.26), mat_idx=3)
            kit.add_box(bm, (bx + 0.30, sy + (0.03 if sy > 0 else -0.03), 3.05), (0.12, 0.04, 0.26), mat_idx=3)
    # Forward gooseneck cab-guard brow overhanging the fifth-wheel zone (X = +0.85..+3.40, Z = 4.18..4.92)
    kit.add_box(bm, (2.12, 0.0, 4.68), (2.56, 3.68, 0.42), mat_idx=0)
    kit.add_box(bm, (1.50, 0.0, 4.34), (1.35, 3.12, 0.26), mat_idx=1)
    objs.append(kit.finalize_part(bm, part_spec=parts["ore_dump_hopper_bed"], section_id=sid, collection=collection, materials=materials))

    # 2. twin_hydraulic_lift_rams (0=dump_ochre_yellow, 1=hydraulic_chrome, 2=cab_dark_armor)
    # Strictly outside |Y| >= 1.98 m (clear of dump bed |Y| <= 1.96 m during 0-32 deg lift!)
    bm = bmesh.new()
    for sy in (-2.12, 2.12):
        # Lower clevis block resting at Z = 1.988 (+0.008 m above trailer outrigger shelf Z = 1.980)
        kit.add_box(bm, (0.45, sy, 2.10), (0.40, 0.26, 0.224), mat_idx=2)
        # Yellow-ochre outer cylinder angled 33 deg upward-rearward
        p0 = (0.42, sy, 2.18)
        p_mid = (-1.15, sy, 3.12)
        p1 = (-2.45, sy, 3.68)
        kit.add_cylinder_pts(bm, p0, p_mid, 0.145, 0.145, segments=csegs, mat_idx=0)
        kit.add_cylinder_pts(bm, p_mid, p1, 0.088, 0.088, segments=csegs, mat_idx=1)
        kit.add_box(bm, (-2.48, sy, 3.66), (0.28, 0.22, 0.18), mat_idx=2)
    objs.append(kit.finalize_part(bm, part_spec=parts["twin_hydraulic_lift_rams"], section_id=sid, collection=collection, materials=materials))

    # 3. trailer_rear_tailgate (0=cab_dark_armor, 1=dump_ochre_yellow, 2=rail_marker_red)
    bm = bmesh.new()
    # Rear heavy bumper bar at X = -11.518..-10.958 (exact 0.008 m clear of trailer rear beam X = -10.950)
    kit.add_box(bm, (-11.238, 0.0, 1.62), (0.56, 4.18, 0.52), mat_idx=0)
    kit.add_box(bm, (-11.54, 0.0, 1.72), (0.06, 3.85, 0.14), mat_idx=1)
    for ly in (-1.65, -1.25, 1.25, 1.65):
        kit.add_box(bm, (-11.58, ly, 1.50), (0.06, 0.28, 0.14), mat_idx=2)
    objs.append(kit.finalize_part(bm, part_spec=parts["trailer_rear_tailgate"], section_id=sid, collection=collection, materials=materials))

    return objs
