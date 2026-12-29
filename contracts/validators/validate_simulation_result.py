"""L1 deterministic validator for contracts/schemas/simulation-result.schema.json.

Verifies `strict_real_solve: true`, valid verdicts, 3D hotspot coordinates, and safe relative
artifact paths. Pure Python 3.11+ standard library only.
"""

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
        ValidationIssue,
        check_allowed_keys,
        format_report,
        is_number,
        is_safe_relative_path,
        load_json_file,
    )
else:
    from .common import (
        ID_RE,
        ValidationIssue,
        check_allowed_keys,
        format_report,
        is_number,
        is_safe_relative_path,
        load_json_file,
    )

ALLOWED_STUDY_TYPES = {"rigid_body_kinematics", "static_fea", "modal_fea", "thermal_fea", "buckling_fea", "mujoco_dynamics"}
ALLOWED_SOLVERS = {"blender_bmesh", "gmsh_calculix", "mujoco"}
ALLOWED_VERDICTS = {"PASS", "FAIL", "SOLVER_NOT_READY", "SOLVER_ERROR"}


def validate_simulation_result_data(data: Any) -> tuple[list[ValidationIssue], dict[str, Any]]:
    issues: list[ValidationIssue] = []
    if not isinstance(data, dict):
        return [ValidationIssue("INVALID_TYPE", "$", "Root document must be a JSON object")], {}

    required = {
        "schema_version",
        "job_id",
        "project_id",
        "study_type",
        "solver_adapter",
        "solver_version",
        "strict_real_solve",
        "verdict",
        "summary",
    }
    allowed = required | {"hotspots", "recommended_patches", "artifacts", "errors"}
    check_allowed_keys(data, allowed, required, "$", issues)

    if data.get("schema_version") != "1.0.0":
        issues.append(ValidationIssue("UNSUPPORTED_SCHEMA_VERSION", "$.schema_version", "Expected schema_version '1.0.0'"))

    for idf in ("job_id", "project_id"):
        v = data.get(idf)
        if not isinstance(v, str) or not ID_RE.match(v):
            issues.append(ValidationIssue("INVALID_ID", f"$.{idf}", f"Invalid {idf}"))

    if data.get("study_type") not in ALLOWED_STUDY_TYPES:
        issues.append(ValidationIssue("INVALID_ENUM", "$.study_type", f"study_type must be one of {sorted(ALLOWED_STUDY_TYPES)}"))

    if data.get("solver_adapter") not in ALLOWED_SOLVERS:
        issues.append(ValidationIssue("INVALID_ENUM", "$.solver_adapter", f"solver_adapter must be one of {sorted(ALLOWED_SOLVERS)}"))

    if not isinstance(data.get("solver_version"), str) or not data["solver_version"].strip():
        issues.append(ValidationIssue("INVALID_TYPE", "$.solver_version", "solver_version must be a non-empty string"))

    if data.get("strict_real_solve") is not True:
        issues.append(ValidationIssue("STRICT_REAL_SOLVE_REQUIRED", "$.strict_real_solve", "strict_real_solve must be true"))

    verdict = data.get("verdict")
    if verdict not in ALLOWED_VERDICTS:
        issues.append(ValidationIssue("INVALID_ENUM", "$.verdict", f"verdict must be one of {sorted(ALLOWED_VERDICTS)}"))

    if not isinstance(data.get("summary"), dict):
        issues.append(ValidationIssue("INVALID_TYPE", "$.summary", "summary must be an object"))

    hotspots = data.get("hotspots", [])
    if not isinstance(hotspots, list):
        issues.append(ValidationIssue("INVALID_TYPE", "$.hotspots", "hotspots must be an array"))
        hotspots = []
    else:
        for idx, h in enumerate(hotspots):
            hpath = f"$.hotspots[{idx}]"
            if not isinstance(h, dict):
                issues.append(ValidationIssue("INVALID_TYPE", hpath, "hotspot must be an object"))
                continue
            check_allowed_keys(h, {"part_id", "label", "world_xyz", "metric", "value", "unit", "severity"}, {"label", "world_xyz", "metric", "value", "unit", "severity"}, hpath, issues)
            xyz = h.get("world_xyz")
            if not isinstance(xyz, list) or len(xyz) != 3 or not all(is_number(x) for x in xyz):
                issues.append(ValidationIssue("INVALID_VEC3", f"{hpath}.world_xyz", "world_xyz must be a 3-element numeric vector"))
            if not is_number(h.get("value")):
                issues.append(ValidationIssue("INVALID_NUMBER", f"{hpath}.value", "hotspot value must be numeric"))
            if h.get("severity") not in {"info", "warn", "critical"}:
                issues.append(ValidationIssue("INVALID_ENUM", f"{hpath}.severity", "severity must be info, warn, or critical"))

    if "artifacts" in data:
        arts = data["artifacts"]
        if not isinstance(arts, dict):
            issues.append(ValidationIssue("INVALID_TYPE", "$.artifacts", "artifacts must be an object"))
        else:
            for k, pval in arts.items():
                if not is_safe_relative_path(pval):
                    issues.append(ValidationIssue("UNSAFE_PATH", f"$.artifacts.{k}", f"artifact path '{pval}' must be a safe relative path"))

    patches = data.get("recommended_patches", [])
    if not isinstance(patches, list):
        issues.append(ValidationIssue("INVALID_TYPE", "$.recommended_patches", "recommended_patches must be an array"))
        patches = []

    stats = {
        "verdict": verdict,
        "solver_adapter": data.get("solver_adapter"),
        "hotspot_count": len(hotspots),
        "recommended_patch_count": len(patches),
    }
    return issues, stats


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate simulation-result.json against SpecBuilder contract.")
    parser.add_argument("result_file", type=Path)
    args = parser.parse_args(argv)
    data, load_issues = load_json_file(args.result_file)
    if load_issues:
        print(json.dumps(format_report("simulation-result.schema.json", str(args.result_file), load_issues), indent=2))
        return 1
    issues, stats = validate_simulation_result_data(data)
    rep = format_report("simulation-result.schema.json", str(args.result_file), issues, stats)
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
