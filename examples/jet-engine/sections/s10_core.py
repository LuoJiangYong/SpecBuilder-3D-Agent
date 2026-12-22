"""Section 10_core: Axial engine core (intake_cone, compressor_stage, combustor_core) — v2."""

from __future__ import annotations

from typing import Any

import bmesh  # type: ignore

import kit


def _build_intake_cone(part_def: dict[str, Any], collection: Any, materials: dict[str, Any], detail: dict[str, Any]) -> Any:
    bm = bmesh.new()
    seg = int(detail["seg_main"])
    # Aerodynamic stepped nose spinner cone strictly within X in [-0.909, -0.541], r <= 0.19
    # Rear mating lip at X=-0.541 leaves exact 0.001 m precision mate to compressor_stage (-0.540).
    profile = [
        (-0.905, 0.0),
        (-0.885, 0.034),
        (-0.790, 0.108),
        (-0.675, 0.160),
        (-0.600, 0.184),
        (-0.594, 0.172),
        (-0.562, 0.172),
        (-0.558, 0.186),
        (-0.541, 0.186),
        (-0.541, 0.0),
    ]
    kit.add_lathe_x(bm, profile, segments=seg, closed=False)

    # Rear mounting flange bolt ring (strictly inside X <= -0.541, r <= 0.186)
    kit.add_bolt_ring_x(
        bm,
        x_pos=-0.554,
        bolt_circle_r=0.175,
        bolt_r=0.006,
        bolt_len=0.012,
        count=int(detail["bolt_count"]),
        sides=int(detail["bolt_sides"]),
    )
    return kit.finalize_part(bm, part_def=part_def, section_id="10_core", collection=collection, materials=materials, detail=detail)


def _build_compressor_stage(part_def: dict[str, Any], collection: Any, materials: dict[str, Any], detail: dict[str, Any]) -> Any:
    bm = bmesh.new()
    seg = int(detail["seg_main"])
    # Multi-stage rotor hub strictly within X in [-0.540, 0.099], r <= 0.285
    # Front lip (-0.540) mates intake_cone (-0.541); rear lip (0.099) mates combustor_core (0.100).
    hub_profile = [
        (-0.540, 0.0),
        (-0.540, 0.195),
        (-0.510, 0.212),
        (-0.460, 0.212),
        (-0.454, 0.196),
        (-0.310, 0.218),
        (-0.304, 0.202),
        (-0.145, 0.224),
        (-0.139, 0.208),
        (0.050, 0.228),
        (0.099, 0.220),
        (0.099, 0.0),
    ]
    kit.add_lathe_x(bm, hub_profile, segments=seg, closed=False)

    stages = int(detail["blade_stages"])
    bcount = int(detail["blade_count"])
    x_lo, x_hi = -0.440, 0.030
    for s_idx in range(stages):
        u = s_idx / max(stages - 1, 1)
        x_pos = x_lo + (x_hi - x_lo) * u
        kit.add_radial_box_array_x(
            bm,
            x_center=x_pos,
            x_len=0.036 if stages <= 3 else 0.022,
            r_inner=0.205,
            r_outer=0.280,
            thickness=0.011 if stages <= 3 else 0.007,
            count=bcount,
            phase_deg=(s_idx * 7.5),
        )

    return kit.finalize_part(bm, part_def=part_def, section_id="10_core", collection=collection, materials=materials, detail=detail)


def _build_combustor_core(part_def: dict[str, Any], collection: Any, materials: dict[str, Any], detail: dict[str, Any]) -> Any:
    bm = bmesh.new()
    seg = int(detail["seg_main"])
    # Ribbed annular combustor & turbine core strictly within X in [0.100, 0.559], r <= 0.304
    # Front lip (0.100) mates compressor_stage (0.099); rear lip (0.559) mates exhaust_diffuser (0.560).
    profile = [
        (0.100, 0.0),
        (0.100, 0.230),
        (0.130, 0.258),
        (0.165, 0.258),
        (0.175, 0.238),
        (0.255, 0.238),
        (0.265, 0.258),
        (0.315, 0.258),
        (0.325, 0.238),
        (0.415, 0.238),
        (0.425, 0.256),
        (0.485, 0.256),
        (0.515, 0.252),
        (0.559, 0.252),
        (0.559, 0.0),
    ]
    kit.add_lathe_x(bm, profile, segments=seg, closed=False)

    # 6 radial structural bypass stanchions bridging combustor_core (r=0.245) to bypass_shroud inner wall (r_in=0.305)
    # Stanchion tip at r=0.303 leaves exact 0.002 m precision mate with zero BVH overlap and zero floating sections!
    kit.add_radial_box_array_x(
        bm,
        x_center=0.290,
        x_len=0.044,
        r_inner=0.242,
        r_outer=0.303,
        thickness=0.022,
        count=6,
        phase_deg=30.0,
    )

    # Rear turbine flange bolt ring
    kit.add_bolt_ring_x(
        bm,
        x_pos=0.542,
        bolt_circle_r=0.240,
        bolt_r=0.006,
        bolt_len=0.014,
        count=int(detail["bolt_count"]),
        sides=int(detail["bolt_sides"]),
    )
    return kit.finalize_part(bm, part_def=part_def, section_id="10_core", collection=collection, materials=materials, detail=detail)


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
        "intake_cone": _build_intake_cone,
        "compressor_stage": _build_compressor_stage,
        "combustor_core": _build_combustor_core,
    }
    created: list[Any] = []
    for part_def in section["parts"]:
        created.append(builders[part_def["id"]](part_def, collection, materials, eff_detail))
    return created
