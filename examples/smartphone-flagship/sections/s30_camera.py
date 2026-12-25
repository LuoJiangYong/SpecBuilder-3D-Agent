"""Section 30_camera_module: Stepped CNC camera island & triple sapphire lens array."""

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
    ring_segs = 32 if detail_tier == "hero" else 20
    parts_by_id = {p["id"]: p for p in section["parts"]}
    created: list[Any] = []

    # 1. Stepped CNC camera island (Z in [-6.20, -4.60], 0.15 mm seat from back_glass Z=-4.45)
    bm_island = bmesh.new()
    kit.add_rounded_slab(
        bm_island,
        center=(-14.0, 48.0, -5.40),
        size_xyz=(34.0, 36.0, 1.60),
        corner_r=7.0,
        bevel_z=0.25,
        bevel_xy=0.35,
        segs=segs,
        mat_idx=0,
    )
    created.append(
        kit.finalize_part(
            bm_island,
            part_spec=parts_by_id["camera_island"],
            section_id=section["id"],
            collection=collection,
            materials=materials,
        )
    )

    # 2. Triple optical camera rings (mat 0: titanium) + sapphire glass discs (mat 1: sapphire_lens)
    bm_lenses = bmesh.new()
    lens_centers = [
        (-22.0, 56.5),
        (-22.0, 39.5),
        (-6.5, 48.0),
    ]
    for lx, ly in lens_centers:
        # Outer metallic lens bezel ring (Z in [-7.80, -6.35], 0.15 mm off camera_island Z=-6.20)
        kit.add_z_cylinder(
            bm_lenses,
            cx=lx,
            cy=ly,
            z0=-7.80,
            z1=-6.35,
            r_out=7.3,
            r_in=5.9,
            segs=ring_segs,
            mat_idx=0,
        )
        # Recessed sapphire optical disc cleanly inside ring bore (0.15 mm radial clearance, zero overlap)
        kit.add_z_cylinder(
            bm_lenses,
            cx=lx,
            cy=ly,
            z0=-7.55,
            z1=-6.45,
            r_out=5.75,
            r_in=0.0,
            segs=ring_segs,
            mat_idx=1,
        )

    created.append(
        kit.finalize_part(
            bm_lenses,
            part_spec=parts_by_id["triple_lens_array"],
            section_id=section["id"],
            collection=collection,
            materials=materials,
        )
    )

    return created
