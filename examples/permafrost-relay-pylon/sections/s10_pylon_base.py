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
    kit.add_box(bm, (0.0, 0.0, 0.86), (4.42, 4.42, 0.08), mat_idx=2)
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
    # Mid-height service landing deck (Z = 7.64) + crown collar strictly topped at Z = 11.800
    kit.add_box(bm, (0.0, 0.0, 7.64), (2.28, 2.28, 0.14), mat_idx=0)
    kit.add_box(bm, (0.0, 0.0, 7.73), (2.30, 2.30, 0.05), mat_idx=1)
    kit.add_box(bm, (0.0, 0.0, 11.72), (1.48, 1.48, 0.16), mat_idx=0)
    objs.append(kit.finalize_part(bm, part_spec=parts["lattice_tower_mast"], section_id=sid, collection=collection, materials=materials))

    return objs
