"""Section 40_nozzle: Hollow exhaust diffuser cone and variable nozzle petals ring."""

from __future__ import annotations

from typing import Any

import bmesh  # type: ignore

import kit


def _build_exhaust_diffuser(part_def: dict[str, Any], collection: Any, materials: dict[str, Any]) -> Any:
    bm = bmesh.new()
    # Closed hollow convergent diffuser strictly within X in [0.57, 0.85], r <= 0.32
    profile = [
        (0.574, 0.255),
        (0.574, 0.316),
        (0.610, 0.316),
        (0.620, 0.304),
        (0.846, 0.278),
        (0.846, 0.244),
        (0.620, 0.268),
    ]
    kit.add_lathe_x(bm, profile, segments=32, closed=True)
    return kit.finalize_part(bm, part_def=part_def, section_id="40_nozzle", collection=collection, materials=materials)


def _build_nozzle_petals_ring(part_def: dict[str, Any], collection: Any, materials: dict[str, Any]) -> Any:
    bm = bmesh.new()
    # Hollow convergent-divergent tail collar strictly within X in [0.86, 1.05], r <= 0.29
    ring_profile = [
        (0.864, 0.228),
        (0.864, 0.254),
        (0.925, 0.242),
        (0.925, 0.214),
    ]
    kit.add_lathe_x(bm, ring_profile, segments=32, closed=True)

    # 12 articulated outer exhaust petals aft of collar (X in [0.935, 1.045], r in [0.220, 0.268])
    kit.add_radial_box_array_x(
        bm,
        x_center=0.990,
        x_len=0.108,
        r_inner=0.222,
        r_outer=0.268,
        thickness=0.055,
        count=12,
        phase_deg=15.0,
    )
    return kit.finalize_part(bm, part_def=part_def, section_id="40_nozzle", collection=collection, materials=materials)


def build_section(
    *,
    section: dict[str, Any],
    collection: Any,
    materials: dict[str, Any],
    interfaces: dict[str, Any],
    seed: int = 42,
) -> list[Any]:
    _ = (interfaces, seed)
    builders = {
        "exhaust_diffuser": _build_exhaust_diffuser,
        "nozzle_petals_ring": _build_nozzle_petals_ring,
    }
    created: list[Any] = []
    for part_def in section["parts"]:
        created.append(builders[part_def["id"]](part_def, collection, materials))
    return created
