"""Section 20_arm_boom: Articulated shoulder drum, welded box boom & hydraulic servo cylinder."""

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
    segs = 32 if detail_tier == "hero" else 20
    parts_by_id = {p["id"]: p for p in section["parts"]}

    # Shoulder drum centered at pivot [0, 0, 0.74] with R=0.095 -> Z_min=0.645 (0.005 m clearance over turret Z=0.640)
    # Rotating +-20 deg about Y through [0, 0, 0.74] keeps drum strictly >= Z=0.645 (zero turret collision!)
    bm_boom = bmesh.new()
    kit.add_cylinder(
        bm_boom,
        p0=(0.0, -0.17, 0.74),
        p1=(0.0, 0.17, 0.74),
        radius=0.095,
        segments=segs,
        mat_idx=0,
    )
    # Main welded steel box boom rising from Z=0.838 to Z=1.480
    kit.add_box(bm_boom, center=(0.0, 0.0, 1.159), size_xyz=(0.15, 0.18, 0.642), mat_idx=0)
    # Side hydraulic barrel + chrome piston rod (mat_idx=1) mounted cleanly beside the boom
    kit.add_cylinder(
        bm_boom,
        p0=(0.125, 0.0, 0.85),
        p1=(0.125, 0.0, 1.18),
        radius=0.036,
        segments=16,
        mat_idx=0,
    )
    kit.add_cylinder(
        bm_boom,
        p0=(0.125, 0.0, 1.182),
        p1=(0.125, 0.0, 1.44),
        radius=0.020,
        segments=16,
        mat_idx=1,
    )

    obj = kit.finalize_part(
        bm_boom,
        part_spec=parts_by_id["lower_arm_boom"],
        section_id=section["id"],
        collection=collection,
        materials=materials,
    )
    return [obj]
