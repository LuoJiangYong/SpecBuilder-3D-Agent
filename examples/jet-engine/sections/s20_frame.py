"""Section 20_frame: Bellmouth bolted bypass shroud, sculpted pylon with clevis lugs, and finned keel sump — v3."""

from __future__ import annotations

from typing import Any

import bmesh  # type: ignore

import kit


def _build_bypass_shroud(part_def: dict[str, Any], collection: Any, materials: dict[str, Any], detail: dict[str, Any]) -> Any:
    bm = bmesh.new()
    seg = int(detail["seg_shroud"])
    # Bellmouth double-walled hollow bypass casing with 4 machined circumferential bolted flange rings
    profile = [
        (-0.518, 0.305),
        (-0.518, 0.335),
        (-0.475, 0.335),
        (-0.468, 0.323),
        (-0.220, 0.323),
        (-0.214, 0.335),
        (-0.186, 0.335),
        (-0.180, 0.323),
        (-0.038, 0.323),
        (-0.032, 0.335),
        (0.032, 0.335),
        (0.038, 0.323),
        (0.180, 0.323),
        (0.186, 0.335),
        (0.214, 0.335),
        (0.220, 0.323),
        (0.468, 0.323),
        (0.475, 0.335),
        (0.518, 0.335),
        (0.518, 0.305),
    ]
    kit.add_lathe_x(bm, profile, segments=seg, closed=True)

    # Front, mid, and aft structural flange bolt arrays
    for x_bolt in (-0.496, 0.0, 0.496):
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

    # 8 longitudinal stiffening stringer ribs along casing bays (avoiding 0/90/180/270 deg pylon/tube lanes!)
    for bay_x, bay_len in ((-0.344, 0.22), (0.344, 0.22)):
        kit.add_radial_box_array_x(
            bm,
            x_center=bay_x,
            x_len=bay_len,
            r_inner=0.320,
            r_outer=0.333,
            thickness=0.012,
            count=8,
            phase_deg=22.5,
        )

    return kit.finalize_part(bm, part_def=part_def, section_id="20_frame", collection=collection, materials=materials, detail=detail)


def _build_upper_mount_pylon(part_def: dict[str, Any], collection: Any, materials: dict[str, Any], detail: dict[str, Any]) -> Any:
    bm = bmesh.new()
    # Main pylon spine (preserves exact center=(0.0, 0.0, 0.378) anchor) + upper mount housing
    kit.add_box(bm, center=(0.0, 0.0, 0.378), size=(0.66, 0.18, 0.048))
    kit.add_box(bm, center=(0.0, 0.0, 0.422), size=(0.52, 0.13, 0.044))
    # Twin aerospace clevis thrust-mount lugs at top (Z in [0.440, 0.468])
    for x_lug in (-0.18, 0.18):
        kit.add_box(bm, center=(x_lug, -0.042, 0.454), size=(0.085, 0.022, 0.028))
        kit.add_box(bm, center=(x_lug, 0.042, 0.454), size=(0.085, 0.022, 0.028))
        # Clevis cross-pin bridging the twin ears
        kit.add_box(bm, center=(x_lug, 0.0, 0.456), size=(0.020, 0.112, 0.020))
    # Side structural stiffening gussets
    for gx in (-0.24, -0.08, 0.08, 0.24):
        kit.add_box(bm, center=(gx, 0.0, 0.402), size=(0.018, 0.165, 0.036))
    # Integral lower saddle feet resting at Z=0.336 (0.001 m precision mate above bypass_shroud!)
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
    # Twin-rail structural keel & accessory gearbox sump
    kit.add_box(bm, center=(0.0, 0.0, -0.376), size=(0.66, 0.16, 0.046))
    kit.add_box(bm, center=(0.0, 0.0, -0.422), size=(0.48, 0.12, 0.050))
    # Oil cooler / heat-exchanger cooling fins along underside
    for fx in (-0.18, -0.11, -0.04, 0.04, 0.11, 0.18):
        kit.add_box(bm, center=(fx, 0.0, -0.436), size=(0.012, 0.15, 0.024))
    # Integral upper saddle feet resting at Z=-0.336 (0.001 m below bypass_shroud!)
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
