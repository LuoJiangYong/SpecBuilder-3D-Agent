"""Section 20_frame: Hollow outer bypass shroud, upper mount pylon, and lower keel beam."""

from __future__ import annotations

from typing import Any

import bmesh  # type: ignore

import kit


def _build_bypass_shroud(part_def: dict[str, Any], collection: Any, materials: dict[str, Any]) -> Any:
    bm = bmesh.new()
    # Closed hollow cylindrical shell with front/mid/aft structural flange rings.
    # Inner radius >= 0.305 m strictly clears 10_core (r <= 0.28 m) for zero L2 BVH penetration!
    # Outer radius <= 0.335 m, X in [-0.518, 0.518] strictly within part.bounds.
    profile = [
        (-0.518, 0.305),
        (-0.518, 0.334),
        (-0.475, 0.334),
        (-0.468, 0.324),
        (-0.045, 0.324),
        (-0.038, 0.334),
        (0.038, 0.334),
        (0.045, 0.324),
        (0.468, 0.324),
        (0.475, 0.334),
        (0.518, 0.334),
        (0.518, 0.305),
    ]
    kit.add_lathe_x(bm, profile, segments=36, closed=True)
    return kit.finalize_part(bm, part_def=part_def, section_id="20_frame", collection=collection, materials=materials)


def _build_upper_mount_pylon(part_def: dict[str, Any], collection: Any, materials: dict[str, Any]) -> Any:
    bm = bmesh.new()
    # Stepped upper structural mount pylon strictly within X[-0.34,0.34], Y[-0.10,0.10], Z[0.35,0.47]
    kit.add_box(bm, center=(0.0, 0.0, 0.378), size=(0.66, 0.18, 0.048))
    kit.add_box(bm, center=(0.0, 0.0, 0.436), size=(0.48, 0.12, 0.060))
    return kit.finalize_part(
        bm,
        part_def=part_def,
        section_id="20_frame",
        collection=collection,
        materials=materials,
        smooth=False,
    )


def _build_lower_keel_beam(part_def: dict[str, Any], collection: Any, materials: dict[str, Any]) -> Any:
    bm = bmesh.new()
    # Stepped lower keel beam strictly within X[-0.34,0.34], Y[-0.09,0.09], Z[-0.45,-0.35]
    kit.add_box(bm, center=(0.0, 0.0, -0.376), size=(0.66, 0.16, 0.046))
    kit.add_box(bm, center=(0.0, 0.0, -0.425), size=(0.50, 0.11, 0.044))
    return kit.finalize_part(
        bm,
        part_def=part_def,
        section_id="20_frame",
        collection=collection,
        materials=materials,
        smooth=False,
    )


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
        "bypass_shroud": _build_bypass_shroud,
        "upper_mount_pylon": _build_upper_mount_pylon,
        "lower_keel_beam": _build_lower_keel_beam,
    }
    created: list[Any] = []
    for part_def in section["parts"]:
        created.append(builders[part_def["id"]](part_def, collection, materials))
    return created
