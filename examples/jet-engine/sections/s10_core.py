"""Section 10_core: Axial engine core with twisted airfoil blades & fuel injector bosses — v3."""

from __future__ import annotations

from typing import Any

import bmesh  # type: ignore

import kit


def _build_intake_cone(part_def: dict[str, Any], collection: Any, materials: dict[str, Any], detail: dict[str, Any]) -> Any:
    bm = bmesh.new()
    seg = int(detail["seg_main"])
    # Aerodynamic ogive spinner cone strictly within X in [-0.909, -0.541], r <= 0.19
    profile = [
        (-0.905, 0.0),
        (-0.888, 0.032),
        (-0.825, 0.088),
        (-0.735, 0.142),
        (-0.640, 0.174),
        (-0.598, 0.184),
        (-0.592, 0.172),
        (-0.562, 0.172),
        (-0.558, 0.186),
        (-0.541, 0.186),
        (-0.541, 0.0),
    ]
    kit.add_lathe_x(bm, profile, segments=seg, closed=False)

    # Rear mounting flange hex bolt ring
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
    # Stepped multi-stage rotor drum strictly within X in [-0.540, 0.099], r <= 0.285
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

    # Multi-stage counter-pitched twisted airfoil rotor/stator blades
    stages = int(detail["blade_stages"])
    bcount = int(detail["blade_count"])
    x_lo, x_hi = -0.445, 0.030
    for s_idx in range(stages):
        u = s_idx / max(stages - 1, 1)
        x_pos = x_lo + (x_hi - x_lo) * u
        direction = 1.0 if s_idx % 2 == 0 else -1.0
        kit.add_twisted_airfoil_blades_x(
            bm,
            x_center=x_pos,
            chord=0.046 if stages <= 3 else 0.028,
            thickness=0.010 if stages <= 3 else 0.007,
            r_inner=0.198,
            r_outer=0.279,
            count=bcount,
            pitch_root_deg=26.0 * direction,
            pitch_tip_deg=50.0 * direction,
            phase_deg=(s_idx * 9.0),
        )

    return kit.finalize_part(bm, part_def=part_def, section_id="10_core", collection=collection, materials=materials, detail=detail)


def _build_combustor_core(part_def: dict[str, Any], collection: Any, materials: dict[str, Any], detail: dict[str, Any]) -> Any:
    bm = bmesh.new()
    seg = int(detail["seg_main"])
    # Ribbed annular combustor & turbine core strictly within X in [0.100, 0.559], r <= 0.304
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

    # Circumferential radial fuel injector bosses around forward combustor bay
    kit.add_radial_box_array_x(
        bm,
        x_center=0.195,
        x_len=0.024,
        r_inner=0.234,
        r_outer=0.278,
        thickness=0.018,
        count=12,
        phase_deg=15.0,
    )

    # 6 streamlined radial structural bypass stanchions bridging combustor_core to bypass_shroud (r_out=0.303 -> 0.002 m mate!)
    kit.add_twisted_airfoil_blades_x(
        bm,
        x_center=0.295,
        chord=0.056,
        thickness=0.020,
        r_inner=0.240,
        r_outer=0.303,
        count=6,
        pitch_root_deg=0.0,
        pitch_tip_deg=0.0,
        phase_deg=30.0,
    )

    # Aft turbine flange bolt ring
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
