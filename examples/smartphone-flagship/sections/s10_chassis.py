"""Section 10_chassis: Hollow superellipse titanium mid-frame, side buttons & ceramic back plate."""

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
    segs = 10 if detail_tier == "hero" else 6
    parts_by_id = {p["id"]: p for p in section["parts"]}
    created: list[Any] = []

    # 1. Hollow titanium mid-frame (71.5 x 147.0 x 7.8 mm, Z in [-3.9, 3.9]) + tactile side buttons
    bm_frame = bmesh.new()
    kit.add_hollow_frame(
        bm_frame,
        center=(0.0, 0.0, 0.0),
        outer_xyz=(71.5, 147.0, 7.8),
        wall=2.6,
        corner_r=10.5,
        segs=segs,
        mat_idx=0,
    )
    # Power button (+X right edge) & dual volume rockers (slightly proud of outer X=35.75, non-overlapping frame wall)
    for by, blen in ((18.0, 18.0), (42.0, 12.0), (57.0, 12.0)):
        kit.add_rounded_slab(
            bm_frame,
            center=(36.25, by, 0.0),
            size_xyz=(0.75, blen, 2.4),
            corner_r=0.35,
            segs=4,
            mat_idx=0,
        )
    created.append(
        kit.finalize_part(
            bm_frame,
            part_spec=parts_by_id["titanium_frame"],
            section_id=section["id"],
            collection=collection,
            materials=materials,
        )
    )

    # 2. Frosted ceramic back plate (Z in [-4.45, -4.05], 0.15 mm flush seam from frame bottom Z=-3.90)
    bm_back = bmesh.new()
    kit.add_rounded_slab(
        bm_back,
        center=(0.0, 0.0, -4.25),
        size_xyz=(69.8, 145.2, 0.40),
        corner_r=9.6,
        bevel_z=0.10,
        bevel_xy=0.25,
        segs=segs,
        mat_idx=0,
    )
    created.append(
        kit.finalize_part(
            bm_back,
            part_spec=parts_by_id["back_glass"],
            section_id=section["id"],
            collection=collection,
            materials=materials,
        )
    )

    return created
