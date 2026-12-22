"""Section 40_nozzle: Hollow exhaust diffuser cone and variable nozzle petals ring — v2."""

from __future__ import annotations

from typing import Any

import bmesh  # type: ignore

import kit


def _build_exhaust_diffuser(part_def: dict[str, Any], collection: Any, materials: dict[str, Any], detail: dict[str, Any]) -> Any:
    bm = bmesh.new()
    seg = int(detail["seg_main"])
    # Closed hollow convergent diffuser strictly within X in [0.560, 0.859], r <= 0.32
    # Front lip (0.560) mates combustor_core rear (0.559, r=0.252) at exact 0.001 m gap;
    # Rear lip (0.859) mates nozzle_petals_ring front (0.860) at exact 0.001 m gap!
    profile = [
        (0.560, 0.244),
        (0.560, 0.316),
        (0.605, 0.316),
        (0.616, 0.304),
        (0.859, 0.264),
        (0.859, 0.232),
        (0.616, 0.266),
    ]
    kit.add_lathe_x(bm, profile, segments=seg, closed=True)

    # Bolted inlet flange ring
    kit.add_bolt_ring_x(
        bm,
        x_pos=0.582,
        bolt_circle_r=0.298,
        bolt_r=0.006,
        bolt_len=0.040,
        count=int(detail["bolt_count"]),
        sides=int(detail["bolt_sides"]),
    )
    return kit.finalize_part(bm, part_def=part_def, section_id="40_nozzle", collection=collection, materials=materials, detail=detail)


def _build_nozzle_petals_ring(part_def: dict[str, Any], collection: Any, materials: dict[str, Any], detail: dict[str, Any]) -> Any:
    bm = bmesh.new()
    seg = int(detail["seg_main"])
    petals = int(detail["petal_count"])
    # Hollow convergent-divergent tail collar starting at X=0.860 (0.001 m aft of exhaust_diffuser)
    ring_profile = [
        (0.860, 0.228),
        (0.860, 0.260),
        (0.925, 0.244),
        (0.925, 0.214),
    ]
    kit.add_lathe_x(bm, ring_profile, segments=seg, closed=True)

    # Articulated outer exhaust petals (cleanly mounted aft of collar, strictly within X <= 1.048, r <= 0.278)
    kit.add_radial_box_array_x(
        bm,
        x_center=0.986,
        x_len=0.118,
        r_inner=0.220,
        r_outer=0.268,
        thickness=0.052 if petals <= 12 else 0.026,
        count=petals,
        phase_deg=15.0,
    )
    # Exterior actuator linkage rods mounted over the petals
    kit.add_radial_box_array_x(
        bm,
        x_center=0.918,
        x_len=0.095,
        r_inner=0.256,
        r_outer=0.278,
        thickness=0.014,
        count=max(6, petals // 2),
        phase_deg=0.0,
    )
    return kit.finalize_part(bm, part_def=part_def, section_id="40_nozzle", collection=collection, materials=materials, detail=detail)


def build_section(
    *,
    section: dict[str, Any],
    collection: Any,
    materials: dict[str, Any],
    interfaces: dict[str, Any],
    seed: int = 42,
    detail: dict[str, Any] | None = None,
) -> list[Any]:
    _ = (interfaces, seed)
    eff_detail = detail or kit.get_detail_profile("standard")
    builders = {
        "exhaust_diffuser": _build_exhaust_diffuser,
        "nozzle_petals_ring": _build_nozzle_petals_ring,
    }
    created: list[Any] = []
    for part_def in section["parts"]:
        created.append(builders[part_def["id"]](part_def, collection, materials, eff_detail))
    return created
