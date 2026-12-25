"""Section 20_display: Active emissive OLED panel & beveled transmissive front cover glass."""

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

    # 1. Active OLED panel seated cleanly inside titanium_frame cavity (radial clearance 0.25 mm)
    bm_oled = bmesh.new()
    kit.add_rounded_slab(
        bm_oled,
        center=(0.0, 0.0, 3.20),
        size_xyz=(65.6, 141.2, 1.20),
        corner_r=7.6,
        segs=segs,
        mat_idx=0,
    )
    created.append(
        kit.finalize_part(
            bm_oled,
            part_spec=parts_by_id["oled_display_panel"],
            section_id=section["id"],
            collection=collection,
            materials=materials,
        )
    )

    # 2. Transmissive front cover glass (Z in [4.05, 4.95], 0.15 mm flush seam above frame top Z=3.90)
    bm_glass = bmesh.new()
    kit.add_rounded_slab(
        bm_glass,
        center=(0.0, 0.0, 4.50),
        size_xyz=(69.8, 145.2, 0.90),
        corner_r=9.6,
        bevel_z=0.18,
        bevel_xy=0.35,
        segs=segs,
        mat_idx=0,
    )
    created.append(
        kit.finalize_part(
            bm_glass,
            part_spec=parts_by_id["cover_glass"],
            section_id=section["id"],
            collection=collection,
            materials=materials,
        )
    )

    return created
