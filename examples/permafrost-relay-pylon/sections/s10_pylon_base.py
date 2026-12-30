"""Section 10: Permafrost Concrete Anchor Plinth & 4-Leg Steel Lattice Mast."""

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
    detail_tier: str = "standard",
) -> list[Any]:
    del interfaces, seed
    parts = {p["id"]: p for p in section["parts"]}
    sid = section["id"]
    segs = 10 if detail_tier == "hero" else 6
    objs: list[Any] = []

    # 1. anchor_concrete_pad (0=pylon_concrete, 1=pylon_dark_steel, 2=pylon_hazard_ochre)
    bm = bmesh.new()
    kit.add_box(bm, (0.0, 0.0, 0.42), (4.72, 4.72, 0.84), mat_idx=0)
    kit.add_box(bm, (0.0, 0.0, 1.12), (3.92, 3.92, 0.56), mat_idx=0)  # Top exactly Z = 1.400
    for sx in (-1.55, 1.55):
        for sy in (-1.55, 1.55):
            kit.add_box(bm, (sx, sy, 1.34), (0.64, 0.64, 0.12), mat_idx=1)
            # 4 Corner anchor-bolt hex nuts & gusset collars per footing pad (strictly Z <= 1.400!)
            for bx in (-0.23, 0.23):
                for by in (-0.23, 0.23):
                    kit.add_beam(bm, (sx + bx, sy + by, 1.28), (sx + bx, sy + by, 1.400), 0.036, segments=6, mat_idx=1)
    kit.add_box(bm, (0.0, 0.0, 0.86), (4.42, 4.42, 0.08), mat_idx=2)
    # Perimeter concrete frost-drainage curb ribs on base plinth
    for sgn in (-1.0, 1.0):
        kit.add_box(bm, (sgn * 2.18, 0.0, 0.86), (0.14, 4.20, 0.08), mat_idx=0)
        kit.add_box(bm, (0.0, sgn * 2.18, 0.86), (4.20, 0.14, 0.08), mat_idx=0)
    objs.append(kit.finalize_part(bm, part_spec=parts["anchor_concrete_pad"], section_id=sid, collection=collection, materials=materials))

    # 2. lattice_tower_mast (0=pylon_dark_steel, 1=pylon_hazard_ochre), Z = 1.408..11.800
    bm = bmesh.new()
    tiers = [(1.48, 1.55), (3.52, 1.34), (5.58, 1.14), (7.64, 0.95), (9.68, 0.78), (11.71, 0.64)]
    # Base plates at exact Z = 1.408
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            kit.add_box(bm, (sx * 1.55, sy * 1.55, 1.468), (0.42, 0.42, 0.12), mat_idx=0)
    # 4 tapered corner legs + X-braced horizontal & diagonal lattice bays
    for ti in range(len(tiers) - 1):
        z0, w0 = tiers[ti]
        z1, w1 = tiers[ti + 1]
        c0 = [(-w0, -w0, z0), (w0, -w0, z0), (w0, w0, z0), (-w0, w0, z0)]
        c1 = [(-w1, -w1, z1), (w1, -w1, z1), (w1, w1, z1), (-w1, w1, z1)]
        for i in range(4):
            kit.add_beam(bm, c0[i], c1[i], 0.11, segments=segs, mat_idx=0)
            j = (i + 1) % 4
            kit.add_beam(bm, c1[i], c1[j], 0.065, segments=segs, mat_idx=0)
            kit.add_beam(bm, c0[i], c1[j], 0.055, segments=segs, mat_idx=0)
            kit.add_beam(bm, c0[j], c1[i], 0.055, segments=segs, mat_idx=0)
    # Mid-height service landing deck (Z = 7.64) + safety handrail + crown collar strictly topped at Z = 11.800
    kit.add_box(bm, (0.0, 0.0, 7.64), (2.28, 2.28, 0.14), mat_idx=0)
    kit.add_box(bm, (0.0, 0.0, 7.73), (2.30, 2.30, 0.05), mat_idx=1)
    # 4-sided perimeter safety handrail on mid service deck (Z = 7.75..8.58, strictly |X|,|Y| <= 1.15)
    for sx in (-1.08, 1.08):
        for sy in (-1.08, 1.08):
            kit.add_beam(bm, (sx, sy, 7.74), (sx, sy, 8.58), 0.032, segments=6, mat_idx=0)
    for rz, r_mat in ((8.16, 0), (8.56, 1)):
        for sgn in (-1.08, 1.08):
            kit.add_beam(bm, (-1.08, sgn, rz), (1.08, sgn, rz), 0.026, segments=6, mat_idx=r_mat)
            kit.add_beam(bm, (sgn, -1.08, rz), (sgn, 1.08, rz), 0.026, segments=6, mat_idx=r_mat)
    # Internal vertical steel maintenance access ladder + safety cage hoops (X = 0.0..0.46, Z = 1.54..11.60)
    for ly in (-0.22, 0.22):
        kit.add_beam(bm, (0.34, ly, 1.54), (0.34, ly, 11.60), 0.026, segments=6, mat_idx=1)
    rung_step = 0.50 if detail_tier == "hero" else 0.72
    zr = 1.80
    while zr <= 11.40:
        kit.add_beam(bm, (0.34, -0.22, zr), (0.34, 0.22, zr), 0.018, segments=6, mat_idx=1)
        zr += rung_step
    for hz in (3.60, 5.20, 6.80, 9.20, 10.80):
        kit.add_box(bm, (0.14, 0.0, hz), (0.44, 0.56, 0.045), mat_idx=0)
    kit.add_box(bm, (0.0, 0.0, 11.72), (1.48, 1.48, 0.16), mat_idx=0)
    objs.append(kit.finalize_part(bm, part_spec=parts["lattice_tower_mast"], section_id=sid, collection=collection, materials=materials))

    return objs
