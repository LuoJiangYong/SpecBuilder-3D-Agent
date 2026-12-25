"""Section 10_pedestal: Anchored bolted floor pedestal & rotating slew turret."""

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
    detail_tier: str = "standard",
) -> list[Any]:
    segs = 32 if detail_tier == "hero" else 20
    parts_by_id = {p["id"]: p for p in section["parts"]}
    created: list[Any] = []

    # 1. Ground pedestal (Z in [0.0, 0.420], R <= 0.35 m)
    bm_base = bmesh.new()
    kit.add_cylinder(bm_base, p0=(0.0, 0.0, 0.0), p1=(0.0, 0.0, 0.065), radius=0.35, segments=segs, mat_idx=0)
    kit.add_cylinder(bm_base, p0=(0.0, 0.0, 0.067), p1=(0.0, 0.0, 0.375), radius=0.22, segments=segs, mat_idx=0)
    kit.add_cylinder(bm_base, p0=(0.0, 0.0, 0.377), p1=(0.0, 0.0, 0.420), radius=0.26, segments=segs, mat_idx=0)
    # 8 perimeter anchor bolts on base flange (non-overlapping top face)
    for i in range(8):
        a = 2.0 * math.pi * i / 8.0
        bx, by = 0.295 * math.cos(a), 0.295 * math.sin(a)
        kit.add_cylinder(bm_base, p0=(bx, by, 0.067), p1=(bx, by, 0.095), radius=0.018, segments=6, mat_idx=0)
    created.append(
        kit.finalize_part(
            bm_base,
            part_spec=parts_by_id["ground_pedestal"],
            section_id=section["id"],
            collection=collection,
            materials=materials,
        )
    )

    # 2. Rotating slew turret housing (Z in [0.425, 0.640], flat top deck at Z=0.640)
    bm_turret = bmesh.new()
    kit.add_cylinder(bm_turret, p0=(0.0, 0.0, 0.425), p1=(0.0, 0.0, 0.485), radius=0.24, segments=segs, mat_idx=0)
    kit.add_box(bm_turret, center=(0.0, 0.0, 0.563), size_xyz=(0.36, 0.34, 0.154), mat_idx=0)
    created.append(
        kit.finalize_part(
            bm_turret,
            part_spec=parts_by_id["turret_housing"],
            section_id=section["id"],
            collection=collection,
            materials=materials,
        )
    )

    return created
