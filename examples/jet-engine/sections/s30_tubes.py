"""Section 30_tubes: External lateral fuel manifold (port +Y) and bleed air duct (starboard -Y) — v2."""

from __future__ import annotations

from typing import Any

import bmesh  # type: ignore

import kit


def _build_lateral_manifold(
    part_def: dict[str, Any],
    collection: Any,
    materials: dict[str, Any],
    detail: dict[str, Any],
    *,
    y_sign: float,
) -> Any:
    bm = bmesh.new()
    seg = int(detail["seg_tube"])
    # Main manifold tube at |Y| = 0.400 m, strictly inside |Y| in [0.336, 0.445]
    cy = 0.400 * y_sign
    profile = [
        (-0.415, 0.0),
        (-0.415, 0.036),
        (-0.375, 0.036),
        (-0.368, 0.025),
        (-0.214, 0.025),
        (-0.208, 0.040),
        (-0.192, 0.040),
        (-0.186, 0.025),
        (-0.020, 0.025),
        (-0.014, 0.040),
        (0.014, 0.040),
        (0.020, 0.025),
        (0.186, 0.025),
        (0.192, 0.040),
        (0.208, 0.040),
        (0.214, 0.025),
        (0.415, 0.025),
        (0.422, 0.038),
        (0.455, 0.038),
        (0.455, 0.0),
    ]
    kit.add_lathe_x(bm, profile, segments=seg, closed=False, center_yz=(cy, 0.0))

    # Secondary upper parallel feeder tube
    feeder_profile = [
        (-0.340, 0.0),
        (-0.340, 0.015),
        (0.360, 0.015),
        (0.360, 0.0),
    ]
    kit.add_lathe_x(bm, feeder_profile, segments=max(12, seg // 2), closed=False, center_yz=(cy, 0.058))

    # Three structural clamp mounting brackets bridging manifold to bypass_shroud flange rings (|Y|=0.336, 0.001 m mate!)
    for x_clamp in (-0.200, 0.0, 0.200):
        # Bracket foot from |Y|=0.336 to |Y|=0.380 (center |Y|=0.358, width 0.044)
        kit.add_box(bm, center=(x_clamp, 0.358 * y_sign, 0.0), size=(0.026, 0.044, 0.032))
        # Vertical bridge strap linking main tube to upper feeder tube
        kit.add_box(bm, center=(x_clamp, cy, 0.032), size=(0.020, 0.022, 0.048))

    return kit.finalize_part(bm, part_def=part_def, section_id="30_tubes", collection=collection, materials=materials, detail=detail)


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
    created: list[Any] = []
    for part_def in section["parts"]:
        pid = part_def["id"]
        if pid == "fuel_manifold_port":
            created.append(_build_lateral_manifold(part_def, collection, materials, eff_detail, y_sign=1.0))
        elif pid == "bleed_duct_starboard":
            created.append(_build_lateral_manifold(part_def, collection, materials, eff_detail, y_sign=-1.0))
        else:
            raise KeyError(f"Unsupported part in 30_tubes: {pid}")
    return created
