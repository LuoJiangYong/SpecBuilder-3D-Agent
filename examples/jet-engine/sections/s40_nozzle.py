"""Section 40_nozzle: Hydraulic-actuated exhaust diffuser and tapered feathered turkey-feather nozzle petals — v3."""

from __future__ import annotations

from typing import Any

import bmesh  # type: ignore

import kit


def _build_exhaust_diffuser(part_def: dict[str, Any], collection: Any, materials: dict[str, Any], detail: dict[str, Any]) -> Any:
    bm = bmesh.new()
    seg = int(detail["seg_main"])
    # Closed hollow convergent ribbed diffuser strictly within X in [0.560, 0.859], r <= 0.32
    profile = [
        (0.560, 0.244),
        (0.560, 0.316),
        (0.602, 0.316),
        (0.612, 0.296),
        (0.715, 0.286),
        (0.722, 0.298),
        (0.742, 0.298),
        (0.748, 0.280),
        (0.859, 0.264),
        (0.859, 0.232),
        (0.612, 0.264),
    ]
    kit.add_lathe_x(bm, profile, segments=seg, closed=True)

    # Bolted inlet mating flange ring
    kit.add_bolt_ring_x(
        bm,
        x_pos=0.580,
        bolt_circle_r=0.298,
        bolt_r=0.006,
        bolt_len=0.040,
        count=int(detail["bolt_count"]),
        sides=int(detail["bolt_sides"]),
    )

    # 6 exterior hydraulic vectoring actuator cylinders mounted circumferentially (strictly within r <= 0.316)
    kit.add_radial_box_array_x(
        bm,
        x_center=0.735,
        x_len=0.175,
        r_inner=0.284,
        r_outer=0.315,
        thickness=0.026,
        count=6,
        phase_deg=0.0,
    )
    return kit.finalize_part(bm, part_def=part_def, section_id="40_nozzle", collection=collection, materials=materials, detail=detail)


def _build_nozzle_petals_ring(part_def: dict[str, Any], collection: Any, materials: dict[str, Any], detail: dict[str, Any]) -> Any:
    bm = bmesh.new()
    seg = int(detail["seg_main"])
    petals = int(detail["petal_count"])
    # Hollow actuation sync collar starting at X=0.860 (0.001 m aft of exhaust_diffuser)
    ring_profile = [
        (0.860, 0.228),
        (0.860, 0.262),
        (0.905, 0.262),
        (0.916, 0.246),
        (0.916, 0.214),
    ]
    kit.add_lathe_x(bm, ring_profile, segments=seg, closed=True)

    # Outer secondary actuation sync ring
    sync_ring = [
        (0.875, 0.266),
        (0.875, 0.282),
        (0.898, 0.282),
        (0.898, 0.266),
    ]
    kit.add_lathe_x(bm, sync_ring, segments=seg, closed=True)

    # 16-24 convergent feathered turkey-feather exhaust petals tapering cleanly inward from X=0.908 to X=1.048!
    kit.add_tapered_petals_x(
        bm,
        x_start=0.908,
        x_end=1.048,
        r_start_in=0.226,
        r_start_out=0.258,
        r_end_in=0.194,
        r_end_out=0.218,
        width_start=0.068 if petals <= 16 else 0.046,
        width_end=0.048 if petals <= 16 else 0.032,
        count=petals,
        phase_deg=0.0,
    )

    # Angled actuator pushrod linkages connecting sync ring to petal hinge lugs (offset by half step to avoid clashes!)
    kit.add_tapered_petals_x(
        bm,
        x_start=0.882,
        x_end=0.985,
        r_start_in=0.262,
        r_start_out=0.278,
        r_end_in=0.226,
        r_end_out=0.240,
        width_start=0.012,
        width_end=0.010,
        count=petals,
        phase_deg=(180.0 / petals),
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
