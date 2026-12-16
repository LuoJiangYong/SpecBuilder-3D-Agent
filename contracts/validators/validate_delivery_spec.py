"""L1 deterministic validator for contracts/schemas/delivery-spec.schema.json."""

from __future__ import annotations

import argparse
import json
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
        is_safe_relative_path,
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
        is_safe_relative_path,
        load_json_file,
    )

ALLOWED_TARGETS = {"threejs_glb", "unity_fbx", "unreal_fbx", "usdz"}
ALLOWED_TEX_SIZES = {256, 512, 1024, 2048, 4096}
ALLOWED_BAKE_MAPS = {"base_color", "roughness", "metallic", "normal", "ao"}


def validate_delivery_spec_data(
    data: Any,
    parts_data: dict[str, Any] | None = None,
) -> tuple[list[ValidationIssue], dict[str, Any]]:
    issues: list[ValidationIssue] = []
    if not isinstance(data, dict):
        return [ValidationIssue("INVALID_TYPE", "$", "Root delivery spec must be a JSON object")], {}

    required = {
        "schema_version",
        "delivery_id",
        "source_ref",
        "parts_spec_path",
        "target",
        "budgets",
        "semantic_tree",
        "output_path",
    }
    allowed = required | {"lod_levels", "material_baking"}
    check_allowed_keys(data, allowed, required, "$", issues)

    if data.get("schema_version") != "1.0.0":
        issues.append(ValidationIssue("UNSUPPORTED_SCHEMA_VERSION", "$.schema_version", "Expected schema_version '1.0.0'"))

    did = data.get("delivery_id")
    if not isinstance(did, str) or not ID_RE.match(did):
        issues.append(ValidationIssue("INVALID_ID", "$.delivery_id", "Invalid delivery_id"))

    sref = data.get("source_ref")
    if isinstance(sref, dict):
        check_allowed_keys(sref, {"type", "path", "sha256"}, {"type", "path", "sha256"}, "$.source_ref", issues)
        if sref.get("type") not in {"build_bundle", "blend_file"}:
            issues.append(ValidationIssue("INVALID_ENUM", "$.source_ref.type", "source_ref.type must be 'build_bundle' or 'blend_file'"))
        if not is_safe_relative_path(sref.get("path")):
            issues.append(ValidationIssue("UNSAFE_PATH", "$.source_ref.path", "source_ref.path must be a safe relative path"))
        if not isinstance(sref.get("sha256"), str) or not SHA256_RE.match(sref["sha256"]):
            issues.append(ValidationIssue("INVALID_SHA256", "$.source_ref.sha256", "Invalid source_ref.sha256"))
    else:
        issues.append(ValidationIssue("INVALID_TYPE", "$.source_ref", "source_ref must be an object"))

    if not is_safe_relative_path(data.get("parts_spec_path")):
        issues.append(ValidationIssue("UNSAFE_PATH", "$.parts_spec_path", "parts_spec_path must be a safe relative path"))

    if data.get("target") not in ALLOWED_TARGETS:
        issues.append(ValidationIssue("INVALID_ENUM", "$.target", f"target must be one of {sorted(ALLOWED_TARGETS)}"))

    max_tris: int | None = None
    budgets = data.get("budgets")
    if isinstance(budgets, dict):
        check_allowed_keys(
            budgets,
            {"max_triangles", "max_file_size_mb", "max_draw_calls", "max_texture_size"},
            {"max_triangles", "max_file_size_mb", "max_texture_size"},
            "$.budgets",
            issues,
        )
        mt = budgets.get("max_triangles")
        if not is_int(mt) or mt < 100:
            issues.append(ValidationIssue("OUT_OF_RANGE", "$.budgets.max_triangles", "max_triangles must be integer >= 100"))
        else:
            max_tris = mt
        mfs = budgets.get("max_file_size_mb")
        if not is_number(mfs) or float(mfs) <= 0:
            issues.append(ValidationIssue("INVALID_NUMBER", "$.budgets.max_file_size_mb", "max_file_size_mb must be > 0"))
        if "max_draw_calls" in budgets and (not is_int(budgets["max_draw_calls"]) or budgets["max_draw_calls"] < 1):
            issues.append(ValidationIssue("OUT_OF_RANGE", "$.budgets.max_draw_calls", "max_draw_calls must be integer >= 1"))
        if budgets.get("max_texture_size") not in ALLOWED_TEX_SIZES:
            issues.append(ValidationIssue("INVALID_ENUM", "$.budgets.max_texture_size", f"max_texture_size must be in {sorted(ALLOWED_TEX_SIZES)}"))
    else:
        issues.append(ValidationIssue("INVALID_TYPE", "$.budgets", "budgets must be an object"))

    st = data.get("semantic_tree")
    req_nodes: list[str] = []
    if isinstance(st, dict):
        check_allowed_keys(
            st,
            {"preserve_section_nodes", "preserve_part_nodes", "required_node_ids"},
            {"preserve_section_nodes", "preserve_part_nodes"},
            "$.semantic_tree",
            issues,
        )
        for flag in ("preserve_section_nodes", "preserve_part_nodes"):
            if not isinstance(st.get(flag), bool):
                issues.append(ValidationIssue("INVALID_TYPE", f"$.semantic_tree.{flag}", f"{flag} must be boolean"))
        rn = st.get("required_node_ids", [])
        if not isinstance(rn, list) or not all(isinstance(x, str) and x.strip() for x in rn):
            issues.append(ValidationIssue("INVALID_TYPE", "$.semantic_tree.required_node_ids", "required_node_ids must be an array of non-empty strings"))
        else:
            req_nodes = rn
    else:
        issues.append(ValidationIssue("INVALID_TYPE", "$.semantic_tree", "semantic_tree must be an object"))

    # Optional cross-check against parts.json
    if parts_data is not None and req_nodes:
        known_nodes: set[str] = set()
        for sec in parts_data.get("sections", []):
            if isinstance(sec, dict):
                if isinstance(sec.get("id"), str):
                    known_nodes.add(sec["id"])
                for p in sec.get("parts", []):
                    if isinstance(p, dict) and isinstance(p.get("id"), str):
                        known_nodes.add(p["id"])
        for node_id in req_nodes:
            if node_id not in known_nodes:
                issues.append(
                    ValidationIssue(
                        "UNKNOWN_SEMANTIC_NODE",
                        "$.semantic_tree.required_node_ids",
                        f"Required semantic node '{node_id}' not found in parts.json sections or parts",
                    )
                )

    lods = data.get("lod_levels", [])
    if not isinstance(lods, list):
        issues.append(ValidationIssue("INVALID_TYPE", "$.lod_levels", "lod_levels must be an array"))
    else:
        prev_level = -1
        prev_ratio = 2.0
        prev_tris: int | None = None
        for idx, lod in enumerate(lods):
            lpath = f"$.lod_levels[{idx}]"
            if not isinstance(lod, dict):
                issues.append(ValidationIssue("INVALID_TYPE", lpath, "LOD entry must be an object"))
                continue
            check_allowed_keys(lod, {"level", "ratio", "max_triangles"}, {"level", "ratio", "max_triangles"}, lpath, issues)
            lv, ratio, ltris = lod.get("level"), lod.get("ratio"), lod.get("max_triangles")
            if not is_int(lv) or not (0 <= lv <= 5):
                issues.append(ValidationIssue("OUT_OF_RANGE", f"{lpath}.level", "LOD level must be integer in [0, 5]"))
            elif lv <= prev_level:
                issues.append(ValidationIssue("LOD_ORDER_ERROR", f"{lpath}.level", "LOD levels must be strictly ascending"))
            else:
                prev_level = lv

            if not is_number(ratio) or not (0.0 < float(ratio) <= 1.0):
                issues.append(ValidationIssue("OUT_OF_RANGE", f"{lpath}.ratio", "LOD ratio must be in (0, 1]"))
            elif float(ratio) >= prev_ratio:
                issues.append(ValidationIssue("LOD_RATIO_NOT_DESCENDING", f"{lpath}.ratio", "LOD ratios must be strictly descending"))
            else:
                prev_ratio = float(ratio)

            if not is_int(ltris) or ltris < 100:
                issues.append(ValidationIssue("OUT_OF_RANGE", f"{lpath}.max_triangles", "LOD max_triangles must be integer >= 100"))
            else:
                if max_tris is not None and ltris > max_tris:
                    issues.append(ValidationIssue("LOD_EXCEEDS_BUDGET", f"{lpath}.max_triangles", f"LOD max_triangles ({ltris}) exceeds budgets.max_triangles ({max_tris})"))
                if prev_tris is not None and ltris >= prev_tris:
                    issues.append(ValidationIssue("LOD_TRIS_NOT_DESCENDING", f"{lpath}.max_triangles", "LOD max_triangles must be strictly descending"))
                prev_tris = ltris

    mb = data.get("material_baking")
    if mb is not None:
        if not isinstance(mb, dict):
            issues.append(ValidationIssue("INVALID_TYPE", "$.material_baking", "material_baking must be an object"))
        else:
            check_allowed_keys(mb, {"enabled", "bake_maps"}, {"enabled"}, "$.material_baking", issues)
            enabled = mb.get("enabled")
            bmaps = mb.get("bake_maps", [])
            if not isinstance(enabled, bool):
                issues.append(ValidationIssue("INVALID_TYPE", "$.material_baking.enabled", "enabled must be boolean"))
            if not isinstance(bmaps, list) or not all(m in ALLOWED_BAKE_MAPS for m in bmaps):
                issues.append(ValidationIssue("INVALID_ENUM", "$.material_baking.bake_maps", f"bake_maps must only contain {sorted(ALLOWED_BAKE_MAPS)}"))
            elif enabled is True and len(bmaps) == 0:
                issues.append(ValidationIssue("EMPTY_BAKE_MAPS", "$.material_baking.bake_maps", "bake_maps cannot be empty when material_baking.enabled is true"))

    if not is_safe_relative_path(data.get("output_path")):
        issues.append(ValidationIssue("UNSAFE_PATH", "$.output_path", "output_path must be a safe relative path"))

    return issues, {"target": data.get("target"), "lod_count": len(lods) if isinstance(lods, list) else 0}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate a SpecBuilder-3D-Agent delivery-spec.json file.")
    parser.add_argument("spec_file", type=Path, help="Path to delivery-spec.json")
    parser.add_argument("--parts-spec", type=Path, default=None, help="Optional parts.json to verify required semantic node IDs")
    args = parser.parse_args(argv)

    data, load_issues = load_json_file(args.spec_file)
    if load_issues:
        report = format_report("delivery-spec.schema.json", str(args.spec_file), load_issues)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 1

    parts_data = None
    if args.parts_spec is not None:
        parts_data, p_issues = load_json_file(args.parts_spec)
        if p_issues:
            report = format_report("delivery-spec.schema.json", str(args.spec_file), p_issues)
            print(json.dumps(report, ensure_ascii=False, indent=2))
            return 1

    issues, stats = validate_delivery_spec_data(data, parts_data=parts_data)
    report = format_report("delivery-spec.schema.json", str(args.spec_file), issues, stats)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
