"""Section 20_frame: Hollow outer bypass shroud, upper mount pylon, and lower keel beam — v2."""

from __future__ import annotations

from typing import Any

import bmesh  # type: ignore

import kit


def _build_bypass_shroud(part_def: dict[str, Any], collection: Any, materials: dict[str, Any], detail: dict[str, Any]) -> Any:
    bm = bmesh.new()
    seg = int(detail["seg_shroud"])
    # Closed hollow cylindrical shell with front/mid/aft heavy bolted flange rings.
    # Inner radius = 0.305 m strictly clears combustor stanchions (r=0.303 m) by 0.002 m.
    # Outer radius = 0.335 m strictly clears pylon/keel/clamp feet at 0.336 m by 0.001 m.
    profile = [
        (-0.518, 0.305),
        (-0.518, 0.335),
        (-0.475, 0.335),
        (-0.468, 0.324),
        (-0.220, 0.324),
        (-0.214, 0.335),
        (-0.186, 0.335),
        (-0.180, 0.324),
        (-0.038, 0.324),
        (-0.032, 0.335),
        (0.032, 0.335),
        (0.038, 0.324),
        (0.180, 0.324),
        (0.186, 0.335),
        (0.214, 0.335),
        (0.220, 0.324),
        (0.468, 0.324),
        (0.475, 0.335),
        (0.518, 0.335),
        (0.518, 0.305),
    ]
    kit.add_lathe_x(bm, profile, segments=seg, closed=True)

    # Front & aft structural flange bolt arrays (recessed cleanly inside r <= 0.334, X in [-0.516, 0.516])
    for x_bolt in (-0.496, 0.496):
        kit.add_bolt_ring_x(
            bm,
            x_pos=x_bolt,
            bolt_circle_r=0.327,
            bolt_r=0.0055,
            bolt_len=0.036,
            count=int(detail["bolt_count"]),
            sides=int(detail["bolt_sides"]),
            phase_deg=15.0,
        )

    return kit.finalize_part(bm, part_def=part_def, section_id="20_frame", collection=collection, materials=materials, detail=detail)


def _build_upper_mount_pylon(part_def: dict[str, Any], collection: Any, materials: dict[str, Any], detail: dict[str, Any]) -> Any:
    bm = bmesh.new()
    # Main pylon spine (keeps exact center=(0.0, 0.0, 0.378) anchor) + upper mount block
    kit.add_box(bm, center=(0.0, 0.0, 0.378), size=(0.66, 0.18, 0.048))
    kit.add_box(bm, center=(0.0, 0.0, 0.436), size=(0.48, 0.12, 0.060))
    # Integral lower saddle feet resting at Z=0.336 (0.001 m precision mate above bypass_shroud r=0.335!)
    for x_foot in (-0.20, 0.0, 0.20):
        kit.add_box(bm, center=(x_foot, 0.0, 0.346), size=(0.056, 0.08, 0.020))
    return kit.finalize_part(
        bm,
        part_def=part_def,
        section_id="20_frame",
        collection=collection,
        materials=materials,
        detail=detail,
        smooth=False,
    )


def _build_lower_keel_beam(part_def: dict[str, Any], collection: Any, materials: dict[str, Any], detail: dict[str, Any]) -> Any:
    bm = bmesh.new()
    # Lower structural keel beam + integral upper saddle feet resting at Z=-0.336 (0.001 m below shroud)
    kit.add_box(bm, center=(0.0, 0.0, -0.376), size=(0.66, 0.16, 0.046))
    kit.add_box(bm, center=(0.0, 0.0, -0.425), size=(0.50, 0.11, 0.044))
    for x_foot in (-0.20, 0.0, 0.20):
        kit.add_box(bm, center=(x_foot, 0.0, -0.346), size=(0.056, 0.08, 0.020))
    return kit.finalize_part(
        bm,
        part_def=part_def,
        section_id="20_frame",
        collection=collection,
        materials=materials,
        detail=detail,
        smooth=False,
    )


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
        "bypass_shroud": _build_bypass_shroud,
        "upper_mount_pylon": _build_upper_mount_pylon,
        "lower_keel_beam": _build_lower_keel_beam,
    }
    created: list[Any] = []
    for part_def in section["parts"]:
        created.append(builders[part_def["id"]](part_def, collection, materials, eff_detail))
    return created
