"""Section 30_tubes: External lateral fuel manifold (port +Y) and bleed air duct (starboard -Y)."""

from __future__ import annotations

from typing import Any

import bmesh  # type: ignore

import kit


def _build_lateral_manifold(
    part_def: dict[str, Any],
    collection: Any,
    materials: dict[str, Any],
    *,
    y_sign: float,
) -> Any:
    bm = bmesh.new()
    # Centerline at |Y| = 0.400 m, radius <= 0.042 m -> |Y| in [0.358, 0.442], Z in [-0.042, 0.042]
    # Strictly inside bounds X[-0.42, 0.46], |Y|[0.355, 0.445], Z[-0.08, 0.08]
    cy = 0.400 * y_sign
    profile = [
        (-0.415, 0.0),
        (-0.415, 0.036),
        (-0.375, 0.036),
        (-0.368, 0.025),
        (-0.180, 0.025),
        (-0.174, 0.040),
        (-0.146, 0.040),
        (-0.140, 0.025),
        (0.140, 0.025),
        (0.146, 0.040),
        (0.174, 0.040),
        (0.180, 0.025),
        (0.415, 0.025),
        (0.422, 0.038),
        (0.455, 0.038),
        (0.455, 0.0),
    ]
    kit.add_lathe_x(bm, profile, segments=24, closed=False, center_yz=(cy, 0.0))

    # Secondary upper parallel feeder tube cleanly above the primary tube (Z = +0.056, r = 0.015)
    feeder_profile = [
        (-0.340, 0.0),
        (-0.340, 0.015),
        (0.360, 0.015),
        (0.360, 0.0),
    ]
    kit.add_lathe_x(bm, feeder_profile, segments=16, closed=False, center_yz=(cy, 0.058))

    return kit.finalize_part(bm, part_def=part_def, section_id="30_tubes", collection=collection, materials=materials)


def build_section(
    *,
    section: dict[str, Any],
    collection: Any,
    materials: dict[str, Any],
    interfaces: dict[str, Any],
    seed: int = 42,
) -> list[Any]:
    _ = (interfaces, seed)
    created: list[Any] = []
    for part_def in section["parts"]:
        pid = part_def["id"]
        if pid == "fuel_manifold_port":
            created.append(_build_lateral_manifold(part_def, collection, materials, y_sign=1.0))
        elif pid == "bleed_duct_starboard":
            created.append(_build_lateral_manifold(part_def, collection, materials, y_sign=-1.0))
        else:
            raise KeyError(f"Unsupported part in 30_tubes: {pid}")
    return created
