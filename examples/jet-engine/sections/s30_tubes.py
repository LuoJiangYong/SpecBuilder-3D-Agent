"""Section 30_tubes: Curved 3D swept manifolds, 6-fold bellows expansion joints, sensor boxes & clamp brackets — v3."""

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
    cy = 0.402 * y_sign

    # 1. Main swept 3D curved manifold pipe (smooth S-jog bends strictly inside |Y| in [0.336, 0.445], Z in [-0.075, 0.075])
    main_path = [
        (-0.410, 0.382 * y_sign, -0.024),
        (-0.340, 0.402 * y_sign, -0.018),
        (-0.200, 0.404 * y_sign, -0.004),
        (-0.060, 0.404 * y_sign, 0.0),
        (0.060, 0.404 * y_sign, 0.0),
        (0.200, 0.404 * y_sign, -0.004),
        (0.350, 0.398 * y_sign, -0.016),
        (0.450, 0.380 * y_sign, -0.022),
    ]
    kit.add_swept_tube_3d(bm, main_path, radius=0.021, segments=seg)

    # 2. 6-fold corrugated expansion bellows joint centered at X=0.0 on the straight run
    kit.add_bellows_x(
        bm,
        x_start=-0.056,
        x_end=0.056,
        r_inner=0.023,
        r_outer=0.036,
        folds=6,
        segments=seg,
        center_yz=(0.404 * y_sign, 0.0),
    )

    # 3. Secondary curved braided flex conduit routing above the main pipe
    upper_path = [
        (-0.360, 0.384 * y_sign, 0.036),
        (-0.200, 0.406 * y_sign, 0.054),
        (0.000, 0.412 * y_sign, 0.058),
        (0.200, 0.406 * y_sign, 0.052),
        (0.380, 0.386 * y_sign, 0.034),
    ]
    kit.add_swept_tube_3d(bm, upper_path, radius=0.012, segments=max(8, seg - 2))

    # 4. Accessory valve / pressure transducer junction box (port = fuel distributor, starboard = bleed relief valve)
    box_x = -0.105 if y_sign > 0 else 0.110
    kit.add_box(bm, center=(box_x, 0.398 * y_sign, -0.038), size=(0.072, 0.056, 0.044))

    # 5. Three bolted T-clamp collars & structural mounting feet mating bypass_shroud flange rings (|Y|=0.336, 0.001 m mate!)
    for x_clamp in (-0.200, 0.0, 0.200):
        # Clamp band ring around main pipe
        kit.add_box(bm, center=(x_clamp, 0.404 * y_sign, -0.002), size=(0.024, 0.064, 0.062))
        # Mounting foot reaching cleanly inward to |Y|=0.336 (0.001 m from bypass_shroud r=0.335!)
        kit.add_box(bm, center=(x_clamp, 0.358 * y_sign, 0.0), size=(0.026, 0.044, 0.032))
        # Vertical bridge strap linking main pipe clamp to upper braided conduit
        kit.add_box(bm, center=(x_clamp, cy, 0.030), size=(0.018, 0.022, 0.052))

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
