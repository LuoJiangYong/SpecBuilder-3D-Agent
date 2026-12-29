"""L1 deterministic validator for contracts/schemas/scene.schema.json.

Checks:
1. Schema structure, coordinate system, safe relative asset paths, and budget caps.
2. Referential integrity across asset_catalog, zones, and placements.
3. Transformed world-space AABB containment inside scene_bounds.
4. Grounding check for grounded=true placements against ground_z.
5. Pairwise instance collision detection.
6. Safety corridor intrusion detection (no placed equipment may encroach on corridors).

Pure Python 3.11+ standard library only.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from common import (  # type: ignore
        ID_RE,
        SHA256_RE,
        ValidationIssue,
        check_allowed_keys,
        format_report,
        is_int,
        is_number,
        load_json_file,
    )
else:
    from .common import (
        ID_RE,
        SHA256_RE,
        ValidationIssue,
        check_allowed_keys,
        format_report,
        is_int,
        is_number,
        load_json_file,
    )

EPS = 1e-6


def _is_relative_asset_path(value: Any) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    if value.startswith(("/", "\\")):
        return False
    if len(value) >= 2 and value[1] == ":":
        return False
    return True


def _validate_vec3(value: Any, path: str, issues: list[ValidationIssue]) -> list[float] | None:
    if not isinstance(value, list) or len(value) != 3 or not all(is_number(v) for v in value):
        issues.append(ValidationIssue("INVALID_VEC3", path, "Expected 3-element numeric vector"))
        return None
    return [float(v) for v in value]


def _validate_aabb(box: Any, path: str, issues: list[ValidationIssue]) -> tuple[list[float], list[float]] | None:
    if not isinstance(box, dict):
        issues.append(ValidationIssue("INVALID_BOUNDS", path, "AABB must be an object"))
        return None
    check_allowed_keys(box, {"shape", "min", "max"}, {"shape", "min", "max"}, path, issues)
    if box.get("shape") != "aabb":
        issues.append(ValidationIssue("INVALID_BOUNDS_SHAPE", f"{path}.shape", "Expected shape 'aabb'"))
        return None
    bmin = _validate_vec3(box.get("min"), f"{path}.min", issues)
    bmax = _validate_vec3(box.get("max"), f"{path}.max", issues)
    if bmin is None or bmax is None:
        return None
    for idx, axis in enumerate(("X", "Y", "Z")):
        if bmin[idx] >= bmax[idx]:
            issues.append(ValidationIssue("DEGENERATE_BOUNDS", path, f"AABB min[{axis}] >= max[{axis}]"))
            return None
    return bmin, bmax


def _transform_aabb(
    local_min: list[float],
    local_max: list[float],
    pos: list[float],
    rot_deg: list[float],
    scale: float,
) -> tuple[list[float], list[float]]:
    rx, ry, rz = [math.radians(a) for a in rot_deg]
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    rm = [
        [cz * cy, cz * sy * sx - sz * cx, cz * sy * cx + sz * sx],
        [sz * cy, sz * sy * sx + cz * cx, sz * sy * cx - cz * sx],
        [-sy, cy * sx, cy * cx],
    ]
    corners = [
        (x * scale, y * scale, z * scale)
        for x in (local_min[0], local_max[0])
        for y in (local_min[1], local_max[1])
        for z in (local_min[2], local_max[2])
    ]
    xs, ys, zs = [], [], []
    for px, py, pz in corners:
        wx = rm[0][0] * px + rm[0][1] * py + rm[0][2] * pz + pos[0]
        wy = rm[1][0] * px + rm[1][1] * py + rm[1][2] * pz + pos[1]
        wz = rm[2][0] * px + rm[2][1] * py + rm[2][2] * pz + pos[2]
        xs.append(wx)
        ys.append(wy)
        zs.append(wz)
    return [min(xs), min(ys), min(zs)], [max(xs), max(ys), max(zs)]


def _aabb_penetration(min1: list[float], max1: list[float], min2: list[float], max2: list[float]) -> float:
    """Return >0 overlap depth if two AABBs strictly penetrate, else <=0."""
    overlaps = [min(max1[i], max2[i]) - max(min1[i], min2[i]) for i in range(3)]
    return min(overlaps)


def validate_scene_data(data: Any) -> tuple[list[ValidationIssue], dict[str, Any]]:
    issues: list[ValidationIssue] = []
    if not isinstance(data, dict):
        return [ValidationIssue("INVALID_TYPE", "$", "Root scene document must be a JSON object")], {}

    required = {
        "schema_version",
        "scene_id",
        "units",
        "coordinate_system",
        "scene_bounds",
        "asset_catalog",
        "placements",
        "budgets",
    }
    allowed = required | {"domain_profile", "scale_mode", "scale_notes", "ground_z", "zones", "corridors", "camera_bookmarks"}
    check_allowed_keys(data, allowed, required, "$", issues)

    if data.get("schema_version") not in {"1.0.0", "1.1.0"}:
        issues.append(ValidationIssue("UNSUPPORTED_SCHEMA_VERSION", "$.schema_version", "Expected schema_version '1.0.0' or '1.1.0'"))

    scale_mode = data.get("scale_mode", "true_physical")
    if scale_mode not in {"true_physical", "showcase_diorama"}:
        issues.append(ValidationIssue("INVALID_ENUM", "$.scale_mode", "scale_mode must be 'true_physical' or 'showcase_diorama'"))
    if "scale_notes" in data and not isinstance(data["scale_notes"], str):
        issues.append(ValidationIssue("INVALID_TYPE", "$.scale_notes", "scale_notes must be a string"))

    scene_id = data.get("scene_id")
    if not isinstance(scene_id, str) or not ID_RE.match(scene_id):
        issues.append(ValidationIssue("INVALID_ID", "$.scene_id", "Invalid scene_id"))

    if data.get("units") != "meters":
        issues.append(ValidationIssue("INVALID_ENUM", "$.units", "Scene units must be 'meters'"))

    if "domain_profile" in data and data["domain_profile"] not in {"industrial_scene", "architectural_shell"}:
        issues.append(ValidationIssue("INVALID_ENUM", "$.domain_profile", "Invalid scene domain_profile"))

    ground_z = float(data.get("ground_z", 0.0)) if is_number(data.get("ground_z", 0.0)) else 0.0

    coord = data.get("coordinate_system")
    if isinstance(coord, dict):
        check_allowed_keys(coord, {"up_axis", "forward_axis", "handedness"}, {"up_axis", "forward_axis", "handedness"}, "$.coordinate_system", issues)
    else:
        issues.append(ValidationIssue("INVALID_TYPE", "$.coordinate_system", "coordinate_system must be an object"))

    scene_bounds = _validate_aabb(data.get("scene_bounds"), "$.scene_bounds", issues)

    # Asset catalog
    catalog: dict[str, tuple[list[float], list[float]]] = {}
    raw_cat = data.get("asset_catalog")
    if not isinstance(raw_cat, list) or len(raw_cat) == 0:
        issues.append(ValidationIssue("INVALID_LIST", "$.asset_catalog", "asset_catalog must be a non-empty array"))
    else:
        for idx, item in enumerate(raw_cat):
            cpath = f"$.asset_catalog[{idx}]"
            if not isinstance(item, dict):
                issues.append(ValidationIssue("INVALID_TYPE", cpath, "Catalog entry must be an object"))
                continue
            check_allowed_keys(item, {"asset_id", "source_type", "path", "sha256", "local_bounds"}, {"asset_id", "source_type", "path", "local_bounds"}, cpath, issues)
            aid = item.get("asset_id")
            if not isinstance(aid, str) or not ID_RE.match(aid):
                issues.append(ValidationIssue("INVALID_ID", f"{cpath}.asset_id", "Invalid asset_id"))
                continue
            if aid in catalog:
                issues.append(ValidationIssue("DUPLICATE_ID", f"{cpath}.asset_id", f"Duplicate asset_id '{aid}'"))
                continue
            if item.get("source_type") not in {"project_dir", "build_bundle"}:
                issues.append(ValidationIssue("INVALID_ENUM", f"{cpath}.source_type", "source_type must be 'project_dir' or 'build_bundle'"))
            if not _is_relative_asset_path(item.get("path")):
                issues.append(ValidationIssue("INVALID_PATH", f"{cpath}.path", "Asset path must be relative (no absolute host path)"))
            if "sha256" in item and (not isinstance(item["sha256"], str) or not SHA256_RE.match(item["sha256"])):
                issues.append(ValidationIssue("INVALID_SHA256", f"{cpath}.sha256", "Invalid sha256"))
            lb = _validate_aabb(item.get("local_bounds"), f"{cpath}.local_bounds", issues)
            if lb is not None:
                catalog[aid] = lb

    # Zones
    zone_ids: set[str] = set()
    for idx, z in enumerate(data.get("zones", [])):
        zpath = f"$.zones[{idx}]"
        if not isinstance(z, dict):
            issues.append(ValidationIssue("INVALID_TYPE", zpath, "Zone must be an object"))
            continue
        check_allowed_keys(z, {"id", "name", "bounds"}, {"id", "name", "bounds"}, zpath, issues)
        zid = z.get("id")
        if isinstance(zid, str) and ID_RE.match(zid):
            zone_ids.add(zid)
        else:
            issues.append(ValidationIssue("INVALID_ID", f"{zpath}.id", "Invalid zone id"))
        _validate_aabb(z.get("bounds"), f"{zpath}.bounds", issues)

    # Safety corridors
    corridors: list[tuple[str, list[float], list[float]]] = []
    for idx, c in enumerate(data.get("corridors", [])):
        cpath = f"$.corridors[{idx}]"
        if not isinstance(c, dict):
            issues.append(ValidationIssue("INVALID_TYPE", cpath, "Corridor must be an object"))
            continue
        check_allowed_keys(c, {"id", "name", "bounds"}, {"id", "name", "bounds"}, cpath, issues)
        cid = c.get("id")
        cb = _validate_aabb(c.get("bounds"), f"{cpath}.bounds", issues)
        if isinstance(cid, str) and ID_RE.match(cid) and cb is not None:
            corridors.append((cid, cb[0], cb[1]))
        elif not isinstance(cid, str) or not ID_RE.match(cid):
            issues.append(ValidationIssue("INVALID_ID", f"{cpath}.id", "Invalid corridor id"))

    # Budgets
    max_instances: int | None = None
    max_unique: int | None = None
    budgets = data.get("budgets")
    if isinstance(budgets, dict):
        check_allowed_keys(budgets, {"max_instances", "max_unique_assets"}, {"max_instances", "max_unique_assets"}, "$.budgets", issues)
        if not is_int(budgets.get("max_instances")) or budgets["max_instances"] < 1:
            issues.append(ValidationIssue("OUT_OF_RANGE", "$.budgets.max_instances", "max_instances must be >= 1"))
        else:
            max_instances = budgets["max_instances"]
        if not is_int(budgets.get("max_unique_assets")) or budgets["max_unique_assets"] < 1:
            issues.append(ValidationIssue("OUT_OF_RANGE", "$.budgets.max_unique_assets", "max_unique_assets must be >= 1"))
        else:
            max_unique = budgets["max_unique_assets"]
    else:
        issues.append(ValidationIssue("INVALID_TYPE", "$.budgets", "budgets must be an object"))

    # Placements
    placed_boxes: list[tuple[str, str, list[float], list[float]]] = []
    seen_inst: set[str] = set()
    placements = data.get("placements")
    if not isinstance(placements, list) or len(placements) == 0:
        issues.append(ValidationIssue("INVALID_LIST", "$.placements", "placements must be a non-empty array"))
    else:
        for idx, pl in enumerate(placements):
            ppath = f"$.placements[{idx}]"
            if not isinstance(pl, dict):
                issues.append(ValidationIssue("INVALID_TYPE", ppath, "Placement must be an object"))
                continue
            check_allowed_keys(
                pl,
                {"instance_id", "asset_id", "position", "rotation_euler_deg", "scale", "zone_id", "grounded"},
                {"instance_id", "asset_id", "position", "rotation_euler_deg"},
                ppath,
                issues,
            )
            iid = pl.get("instance_id")
            if not isinstance(iid, str) or not ID_RE.match(iid):
                issues.append(ValidationIssue("INVALID_ID", f"{ppath}.instance_id", "Invalid instance_id"))
                continue
            if iid in seen_inst:
                issues.append(ValidationIssue("DUPLICATE_ID", f"{ppath}.instance_id", f"Duplicate instance_id '{iid}'"))
                continue
            seen_inst.add(iid)

            aid = pl.get("asset_id")
            if aid not in catalog:
                issues.append(ValidationIssue("UNKNOWN_ASSET_REF", f"{ppath}.asset_id", f"Unknown asset_id '{aid}'"))
                continue

            if "zone_id" in pl and pl["zone_id"] not in zone_ids:
                issues.append(ValidationIssue("UNKNOWN_ZONE_REF", f"{ppath}.zone_id", f"Unknown zone_id '{pl['zone_id']}'"))

            pos = _validate_vec3(pl.get("position"), f"{ppath}.position", issues)
            rot = _validate_vec3(pl.get("rotation_euler_deg"), f"{ppath}.rotation_euler_deg", issues)
            scale = pl.get("scale", 1.0)
            if not is_number(scale) or float(scale) <= 0:
                issues.append(ValidationIssue("INVALID_NUMBER", f"{ppath}.scale", "scale must be > 0"))
                continue
            if scale_mode == "true_physical" and abs(float(scale) - 1.0) > EPS and "scale_mode" in data:
                issues.append(
                    ValidationIssue(
                        "TRUE_PHYSICAL_SCALE_MISMATCH",
                        f"{ppath}.scale",
                        f"Instance '{iid}' uses scale={scale} in explicit 'true_physical' mode; switch scale_mode to 'showcase_diorama' if display rescaling is intentional.",
                    )
                )
            if pos is None or rot is None:
                continue

            lmin, lmax = catalog[aid]
            wmin, wmax = _transform_aabb(lmin, lmax, pos, rot, float(scale))
            placed_boxes.append((iid, ppath, wmin, wmax))

            if scene_bounds is not None:
                smin, smax = scene_bounds
                for ax_i, ax_name in enumerate(("X", "Y", "Z")):
                    if wmin[ax_i] < smin[ax_i] - EPS or wmax[ax_i] > smax[ax_i] + EPS:
                        issues.append(
                            ValidationIssue(
                                "INSTANCE_OUT_OF_SCENE_BOUNDS",
                                ppath,
                                f"Instance '{iid}' exceeds scene_bounds on axis {ax_name}",
                            )
                        )

            if pl.get("grounded", True) and abs(wmin[2] - ground_z) > 0.05:
                issues.append(
                    ValidationIssue(
                        "INSTANCE_NOT_GROUNDED",
                        ppath,
                        f"Grounded instance '{iid}' bottom Z={wmin[2]:.4f} deviates from ground_z={ground_z:.4f}",
                    )
                )

            for cid, cmin, cmax in corridors:
                pen = _aabb_penetration(wmin, wmax, cmin, cmax)
                if pen > EPS:
                    issues.append(
                        ValidationIssue(
                            "CORRIDOR_INTRUSION",
                            ppath,
                            f"Instance '{iid}' intrudes into safety corridor '{cid}' (depth={pen:.4f} m)",
                        )
                    )

    # Pairwise instance collision check
    for i in range(len(placed_boxes)):
        id1, p1, min1, max1 = placed_boxes[i]
        for j in range(i + 1, len(placed_boxes)):
            id2, p2, min2, max2 = placed_boxes[j]
            pen = _aabb_penetration(min1, max1, min2, max2)
            if pen > EPS:
                issues.append(
                    ValidationIssue(
                        "INSTANCE_COLLISION",
                        f"{p1}<->{p2}",
                        f"Scene instances '{id1}' and '{id2}' collide (penetration={pen:.4f} m)",
                    )
                )

    if max_instances is not None and len(placed_boxes) > max_instances:
        issues.append(
            ValidationIssue(
                "INSTANCE_BUDGET_EXCEEDED",
                "$.budgets.max_instances",
                f"Placed instances ({len(placed_boxes)}) exceeds max_instances ({max_instances})",
            )
        )
    if max_unique is not None and len(catalog) > max_unique:
        issues.append(
            ValidationIssue(
                "UNIQUE_ASSET_BUDGET_EXCEEDED",
                "$.budgets.max_unique_assets",
                f"Unique assets ({len(catalog)}) exceeds max_unique_assets ({max_unique})",
            )
        )

    # Optional camera_bookmarks (v1.1+)
    bookmarks = data.get("camera_bookmarks", [])
    if not isinstance(bookmarks, list):
        issues.append(ValidationIssue("INVALID_TYPE", "$.camera_bookmarks", "camera_bookmarks must be an array"))
    else:
        bm_ids: set[str] = set()
        for bidx, bm in enumerate(bookmarks):
            bpath = f"$.camera_bookmarks[{bidx}]"
            if not isinstance(bm, dict):
                issues.append(ValidationIssue("INVALID_TYPE", bpath, "camera_bookmark must be an object"))
                continue
            check_allowed_keys(bm, {"id", "name", "position", "target", "scale_mode"}, {"id", "name", "position", "target"}, bpath, issues)
            bid = bm.get("id")
            if not isinstance(bid, str) or not ID_RE.match(bid):
                issues.append(ValidationIssue("INVALID_ID", f"{bpath}.id", "Invalid camera_bookmark id"))
            elif bid in bm_ids:
                issues.append(ValidationIssue("DUPLICATE_ID", f"{bpath}.id", f"Duplicate camera_bookmark id '{bid}'"))
            else:
                bm_ids.add(bid)
            _validate_vec3(bm.get("position"), f"{bpath}.position", issues)
            _validate_vec3(bm.get("target"), f"{bpath}.target", issues)
            if "scale_mode" in bm and bm["scale_mode"] not in {"true_physical", "showcase_diorama"}:
                issues.append(ValidationIssue("INVALID_ENUM", f"{bpath}.scale_mode", "Invalid bookmark scale_mode"))

    diorama_scaled = sum(1 for pl in (placements if isinstance(placements, list) else []) if isinstance(pl, dict) and is_number(pl.get("scale", 1.0)) and abs(float(pl.get("scale", 1.0)) - 1.0) > EPS)

    stats = {
        "unique_assets": len(catalog),
        "instances": len(placed_boxes),
        "zones": len(zone_ids),
        "corridors": len(corridors),
        "scale_mode": scale_mode,
        "diorama_scaled_instances": diorama_scaled,
        "camera_bookmarks": len(bookmarks) if isinstance(bookmarks, list) else 0,
    }
    return issues, stats


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate a SpecBuilder-3D-Agent scene.json contract (L1).")
    parser.add_argument("scene_file", type=Path, help="Path to scene.json")
    args = parser.parse_args(argv)

    data, load_issues = load_json_file(args.scene_file)
    if load_issues:
        print(json.dumps(format_report("scene.schema.json", str(args.scene_file), load_issues), ensure_ascii=False, indent=2))
        return 1

    issues, stats = validate_scene_data(data)
    rep = format_report("scene.schema.json", str(args.scene_file), issues, stats)
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
