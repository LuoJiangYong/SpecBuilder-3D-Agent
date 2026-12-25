"""Section 30_wrist_tooling: Cantilever box forearm & ISO parallel jaw gripper."""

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
    segs = 28 if detail_tier == "hero" else 18
    parts_by_id = {p["id"]: p for p in section["parts"]}
    created: list[Any] = []

    # 1. Forearm boom (Z in [1.485, 1.715], X in [-0.12, 0.920], 0.005 m above lower_arm_boom Z=1.480)
    bm_fore = bmesh.new()
    kit.add_box(bm_fore, center=(0.40, 0.0, 1.60), size_xyz=(1.04, 0.16, 0.23), mat_idx=0)
    created.append(
        kit.finalize_part(
            bm_fore,
            part_spec=parts_by_id["forearm_boom"],
            section_id=section["id"],
            collection=collection,
            materials=materials,
        )
    )

    # 2. ISO wrist flange + heavy parallel chrome gripper jaws (X in [0.925, 1.160], 0.005 m off forearm X=0.920)
    bm_wrist = bmesh.new()
    kit.add_cylinder(bm_wrist, p0=(0.925, 0.0, 1.60), p1=(1.005, 0.0, 1.60), radius=0.075, segments=segs, mat_idx=0)
    kit.add_box(bm_wrist, center=(1.025, 0.0, 1.60), size_xyz=(0.036, 0.26, 0.09), mat_idx=0)
    # Parallel chrome gripper fingers
    kit.add_box(bm_wrist, center=(1.102, 0.095, 1.60), size_xyz=(0.115, 0.032, 0.065), mat_idx=1)
    kit.add_box(bm_wrist, center=(1.102, -0.095, 1.60), size_xyz=(0.115, 0.032, 0.065), mat_idx=1)
    created.append(
        kit.finalize_part(
            bm_wrist,
            part_spec=parts_by_id["wrist_gripper"],
            section_id=section["id"],
            collection=collection,
            materials=materials,
        )
    )

    return created
