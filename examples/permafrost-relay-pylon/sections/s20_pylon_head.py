"""Section 20: High-Voltage Insulator Crossarms & Searchlight/Aviation Beacon Crown."""

from __future__ import annotations

from typing import Any

import bmesh  # type: ignore

import kit


def build_section(
    *,
    section: dict[str, Any],
    collection: Any,
    materials: dict[str, Any],
    interfaces: dict[str, Any],
    seed: int = 42,
    detail_tier: str = "standard",
) -> list[Any]:
    del interfaces, seed
    parts = {p["id"]: p for p in section["parts"]}
    sid = section["id"]
    segs = 12 if detail_tier == "hero" else 8
    objs: list[Any] = []

    # 1. insulator_crossarms (0=pylon_dark_steel, 1=ceramic_insulator, 2=pylon_hazard_ochre), Z = 11.808..13.800
    bm = bmesh.new()
    # Central head mast & top saddle plate strictly at Z = 13.800
    kit.add_box(bm, (0.0, 0.0, 12.804), (1.16, 1.16, 1.992), mat_idx=0)
    kit.add_box(bm, (0.0, 0.0, 13.73), (1.36, 1.36, 0.14), mat_idx=0)
    # Twin cantilevered steel crossarms along +/-X (X = -2.46..+2.46) + structural diagonal knee-braces
    for cz in (12.45, 13.38):
        kit.add_box(bm, (0.0, 0.0, cz), (4.88, 0.44, 0.28), mat_idx=0)
        for sx in (-1.0, 1.0):
            kit.add_beam(bm, (sx * 0.56, 0.0, cz - 0.52), (sx * 1.68, 0.0, cz - 0.10), 0.055, segments=6, mat_idx=0)
        for sx in (-2.42, 2.42):
            kit.add_box(bm, (sx, 0.0, cz), (0.12, 0.48, 0.32), mat_idx=2)
            # Hanging glazed ceramic insulator stacks
            kit.add_beam(bm, (sx * 0.90, 0.0, cz - 0.14), (sx * 0.90, 0.0, cz - 0.62), 0.11, segments=segs, mat_idx=1)
            for disc_i in range(3):
                dz = cz - 0.24 - disc_i * 0.15
                kit.add_beam(bm, (sx * 0.90, 0.0, dz - 0.03), (sx * 0.90, 0.0, dz + 0.03), 0.18, segments=segs, mat_idx=1)
    objs.append(kit.finalize_part(bm, part_spec=parts["insulator_crossarms"], section_id=sid, collection=collection, materials=materials))

    # 2. searchlight_beacon_crown (0=pylon_dark_steel, 1=pylon_floodlight_white, 2=pylon_strobe_red), Z = 13.808..14.520
    bm = bmesh.new()
    kit.add_box(bm, (0.0, 0.0, 13.888), (1.12, 1.12, 0.16), mat_idx=0)  # Base strictly Z = 13.808
    # Dual perimeter industrial searchlight pods with louvered glare-hood visors
    for sy in (-0.42, 0.42):
        kit.add_box(bm, (0.0, sy, 14.14), (0.58, 0.36, 0.34), mat_idx=0)
        kit.add_box(bm, (0.31, sy, 14.14), (0.06, 0.30, 0.26), mat_idx=1)
        # Protective upper/lower glare hood & side shrouds
        kit.add_box(bm, (0.36, sy, 14.315), (0.24, 0.40, 0.035), mat_idx=0)
        kit.add_box(bm, (0.34, sy, 13.975), (0.18, 0.40, 0.030), mat_idx=0)
        for dy in (-0.185, 0.185):
            kit.add_box(bm, (0.35, sy + dy, 14.145), (0.20, 0.03, 0.34), mat_idx=0)
    # Central aviation red strobe mast + twin corner lightning-arrester rods (strictly Z <= 14.515)
    kit.add_beam(bm, (0.0, 0.0, 13.96), (0.0, 0.0, 14.38), 0.07, segments=segs, mat_idx=0)
    kit.add_beam(bm, (0.0, 0.0, 14.38), (0.0, 0.0, 14.51), 0.11, segments=segs, mat_idx=2)
    for ly in (-0.46, 0.46):
        kit.add_beam(bm, (-0.42, ly, 13.96), (-0.42, ly, 14.51), 0.022, segments=6, mat_idx=0)
    objs.append(kit.finalize_part(bm, part_spec=parts["searchlight_beacon_crown"], section_id=sid, collection=collection, materials=materials))

    return objs
