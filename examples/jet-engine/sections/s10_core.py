"""Section 10_core: Axial engine core (intake_cone, compressor_stage, combustor_core)."""

from __future__ import annotations

from typing import Any

import bmesh  # type: ignore

import kit


def _build_intake_cone(part_def: dict[str, Any], collection: Any, materials: dict[str, Any]) -> Any:
    bm = bmesh.new()
    # Closed stepped nose spinner cone strictly within X in [-0.91, -0.56], r <= 0.18
    profile = [
        (-0.905, 0.0),
        (-0.885, 0.032),
        (-0.790, 0.105),
        (-0.675, 0.158),
        (-0.600, 0.176),
        (-0.595, 0.168),
        (-0.565, 0.168),
        (-0.565, 0.0),
    ]
    kit.add_lathe_x(bm, profile, segments=32, closed=False)
    return kit.finalize_part(bm, part_def=part_def, section_id="10_core", collection=collection, materials=materials)


def _build_compressor_stage(part_def: dict[str, Any], collection: Any, materials: dict[str, Any]) -> Any:
    bm = bmesh.new()
    # Multi-stage rotor hub strictly within X in [-0.54, 0.09], r <= 0.28
    hub_profile = [
        (-0.535, 0.0),
        (-0.535, 0.185),
        (-0.505, 0.205),
        (-0.460, 0.205),
        (-0.455, 0.190),
        (-0.310, 0.215),
        (-0.305, 0.200),
        (-0.145, 0.220),
        (-0.140, 0.205),
        (0.045, 0.225),
        (0.085, 0.210),
        (0.085, 0.0),
    ]
    kit.add_lathe_x(bm, hub_profile, segments=32, closed=False)

    # Three axial compressor blade stages (clean non-overlapping closed radial fins up to r=0.275)
    for x_pos, r_in, count, phase in (
        (-0.415, 0.208, 16, 0.0),
        (-0.225, 0.218, 18, 10.0),
        (-0.045, 0.224, 18, 5.0),
    ):
        kit.add_radial_box_array_x(
            bm,
            x_center=x_pos,
            x_len=0.042,
            r_inner=r_in,
            r_outer=0.276,
            thickness=0.012,
            count=count,
            phase_deg=phase,
        )

    return kit.finalize_part(bm, part_def=part_def, section_id="10_core", collection=collection, materials=materials)


def _build_combustor_core(part_def: dict[str, Any], collection: Any, materials: dict[str, Any]) -> Any:
    bm = bmesh.new()
    # Ribbed annular combustor & turbine core strictly within X in [0.10, 0.55], r <= 0.26
    profile = [
        (0.105, 0.0),
        (0.105, 0.225),
        (0.130, 0.256),
        (0.165, 0.256),
        (0.175, 0.236),
        (0.255, 0.236),
        (0.265, 0.256),
        (0.315, 0.256),
        (0.325, 0.236),
        (0.415, 0.236),
        (0.425, 0.252),
        (0.485, 0.252),
        (0.510, 0.230),
        (0.545, 0.215),
        (0.545, 0.0),
    ]
    kit.add_lathe_x(bm, profile, segments=32, closed=False)
    return kit.finalize_part(bm, part_def=part_def, section_id="10_core", collection=collection, materials=materials)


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
        "intake_cone": _build_intake_cone,
        "compressor_stage": _build_compressor_stage,
        "combustor_core": _build_combustor_core,
    }
    created: list[Any] = []
    for part_def in section["parts"]:
        builder = builders[part_def["id"]]
        created.append(builder(part_def, collection, materials))
    return created
