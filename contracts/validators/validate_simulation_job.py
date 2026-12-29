"""L1 deterministic validator for contracts/schemas/simulation-job.schema.json.

Enforces mandatory safety gates (`strict_real_solve: true`, `auto_teardown: true`,
bounded `max_wall_time_minutes`) and safe relative paths.

Pure Python 3.11+ standard library only.
"""

from __future__ import annotations

import argparse
import json
import re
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

PARAM_ID_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9_]{0,63}$")
ALLOWED_STUDY_TYPES = {"rigid_body_kinematics", "static_fea", "modal_fea", "thermal_fea", "buckling_fea", "mujoco_dynamics"}
ALLOWED_SOLVERS = {"blender_bmesh", "gmsh_calculix", "mujoco"}
ALLOWED_SOURCE_TYPES = {"project_dir", "build_bundle", "step_file", "stl_file"}
ALLOWED_FACES = {"x_min", "x_max", "y_min", "y_max", "z_min", "z_max"}


def validate_simulation_job_data(data: Any) -> tuple[list[ValidationIssue], dict[str, Any]]:
    issues: list[ValidationIssue] = []
    if not isinstance(data, dict):
        return [ValidationIssue("INVALID_TYPE", "$", "Root document must be a JSON object")], {}

    required = {
        "schema_version",
        "job_id",
        "project_id",
        "study_type",
        "solver_adapter",
        "source_ref",
        "parts_spec_path",
        "safety",
    }
    allowed = required | {"load_cases", "targets", "material_override", "output_dir"}
    check_allowed_keys(data, allowed, required, "$", issues)

    if data.get("schema_version") != "1.0.0":
        issues.append(ValidationIssue("UNSUPPORTED_SCHEMA_VERSION", "$.schema_version", "Expected schema_version '1.0.0'"))

    for idf in ("job_id", "project_id"):
        v = data.get(idf)
        if not isinstance(v, str) or not ID_RE.match(v):
            issues.append(ValidationIssue("INVALID_ID", f"$.{idf}", f"Invalid {idf}"))

    study = data.get("study_type")
    if study not in ALLOWED_STUDY_TYPES:
        issues.append(ValidationIssue("INVALID_ENUM", "$.study_type", f"study_type must be one of {sorted(ALLOWED_STUDY_TYPES)}"))

    solver = data.get("solver_adapter")
    if solver not in ALLOWED_SOLVERS:
        issues.append(ValidationIssue("INVALID_ENUM", "$.solver_adapter", f"solver_adapter must be one of {sorted(ALLOWED_SOLVERS)}"))

    sref = data.get("source_ref")
    if isinstance(sref, dict):
        check_allowed_keys(sref, {"type", "path", "sha256"}, {"type", "path"}, "$.source_ref", issues)
        if sref.get("type") not in ALLOWED_SOURCE_TYPES:
            issues.append(ValidationIssue("INVALID_ENUM", "$.source_ref.type", f"source_ref.type must be one of {sorted(ALLOWED_SOURCE_TYPES)}"))
        if not is_safe_relative_path(sref.get("path")):
            issues.append(ValidationIssue("UNSAFE_PATH", "$.source_ref.path", "source_ref.path must be a safe relative path"))
        if "sha256" in sref and (not isinstance(sref["sha256"], str) or not SHA256_RE.match(sref["sha256"])):
            issues.append(ValidationIssue("INVALID_SHA256", "$.source_ref.sha256", "Invalid sha256"))
    else:
        issues.append(ValidationIssue("INVALID_TYPE", "$.source_ref", "source_ref must be an object"))

    if not is_safe_relative_path(data.get("parts_spec_path")):
        issues.append(ValidationIssue("UNSAFE_PATH", "$.parts_spec_path", "parts_spec_path must be a safe relative path"))

    if "output_dir" in data and not is_safe_relative_path(data["output_dir"]):
        issues.append(ValidationIssue("UNSAFE_PATH", "$.output_dir", "output_dir must be a safe relative path"))

    # Safety gates (non-negotiable)
    safety = data.get("safety")
    if isinstance(safety, dict):
        check_allowed_keys(safety, {"max_wall_time_minutes", "auto_teardown", "strict_real_solve"}, {"max_wall_time_minutes", "auto_teardown", "strict_real_solve"}, "$.safety", issues)
        mwt = safety.get("max_wall_time_minutes")
        if not is_int(mwt) or not (1 <= mwt <= 240):
            issues.append(ValidationIssue("OUT_OF_RANGE", "$.safety.max_wall_time_minutes", "max_wall_time_minutes must be in [1, 240]"))
        if safety.get("auto_teardown") is not True:
            issues.append(ValidationIssue("AUTO_TEARDOWN_REQUIRED", "$.safety.auto_teardown", "auto_teardown must be true"))
        if safety.get("strict_real_solve") is not True:
            issues.append(ValidationIssue("STRICT_REAL_SOLVE_REQUIRED", "$.safety.strict_real_solve", "strict_real_solve must be true (fabricated physics prohibited)"))
    else:
        issues.append(ValidationIssue("INVALID_TYPE", "$.safety", "safety must be an object"))

    # Load cases
    lcs = data.get("load_cases", [])
    if not isinstance(lcs, list):
        issues.append(ValidationIssue("INVALID_TYPE", "$.load_cases", "load_cases must be an array"))
        lcs = []
    else:
        seen_lc: set[str] = set()
        for idx, lc in enumerate(lcs):
            lpath = f"$.load_cases[{idx}]"
            if not isinstance(lc, dict):
                issues.append(ValidationIssue("INVALID_TYPE", lpath, "load_case must be an object"))
                continue
            check_allowed_keys(lc, {"id", "fixed_face", "load_face", "force_n", "load_dof", "gravity_m_s2", "target_param_on_fail"}, {"id"}, lpath, issues)
            lcid = lc.get("id")
            if not isinstance(lcid, str) or not ID_RE.match(lcid):
                issues.append(ValidationIssue("INVALID_ID", f"{lpath}.id", "Invalid load_case id"))
            elif lcid in seen_lc:
                issues.append(ValidationIssue("DUPLICATE_ID", f"{lpath}.id", f"Duplicate load_case id '{lcid}'"))
            else:
                seen_lc.add(lcid)
            if "fixed_face" in lc and lc["fixed_face"] not in ALLOWED_FACES:
                issues.append(ValidationIssue("INVALID_ENUM", f"{lpath}.fixed_face", "Invalid fixed_face"))
            if "load_face" in lc and lc["load_face"] not in ALLOWED_FACES:
                issues.append(ValidationIssue("INVALID_ENUM", f"{lpath}.load_face", "Invalid load_face"))
            if "force_n" in lc and not is_number(lc["force_n"]):
                issues.append(ValidationIssue("INVALID_NUMBER", f"{lpath}.force_n", "force_n must be numeric"))
            if "load_dof" in lc and (not is_int(lc["load_dof"]) or lc["load_dof"] not in {0, 1, 2, 3}):
                issues.append(ValidationIssue("INVALID_ENUM", f"{lpath}.load_dof", "load_dof must be 0, 1, 2, or 3"))
            if "gravity_m_s2" in lc and (not is_number(lc["gravity_m_s2"]) or float(lc["gravity_m_s2"]) < 0.0):
                issues.append(ValidationIssue("INVALID_NUMBER", f"{lpath}.gravity_m_s2", "gravity_m_s2 must be >= 0"))
            if "target_param_on_fail" in lc and (not isinstance(lc["target_param_on_fail"], str) or not PARAM_ID_RE.match(lc["target_param_on_fail"])):
                issues.append(ValidationIssue("INVALID_ID", f"{lpath}.target_param_on_fail", "Invalid target_param_on_fail"))

    # Targets
    if "targets" in data:
        tgt = data["targets"]
        if not isinstance(tgt, dict):
            issues.append(ValidationIssue("INVALID_TYPE", "$.targets", "targets must be an object"))
        else:
            check_allowed_keys(tgt, {"min_fos", "max_deflection_mm", "min_tip_over_angle_deg", "mesh_size_mm"}, set(), "$.targets", issues)
            for pf in ("min_fos", "max_deflection_mm", "mesh_size_mm"):
                if pf in tgt and (not is_number(tgt[pf]) or float(tgt[pf]) <= 0.0):
                    issues.append(ValidationIssue("OUT_OF_RANGE", f"$.targets.{pf}", f"{pf} must be > 0"))
            if "min_tip_over_angle_deg" in tgt and (not is_number(tgt["min_tip_over_angle_deg"]) or float(tgt["min_tip_over_angle_deg"]) < 0.0):
                issues.append(ValidationIssue("OUT_OF_RANGE", "$.targets.min_tip_over_angle_deg", "min_tip_over_angle_deg must be >= 0"))

    # Material override
    if "material_override" in data:
        mo = data["material_override"]
        if not isinstance(mo, dict):
            issues.append(ValidationIssue("INVALID_TYPE", "$.material_override", "material_override must be an object"))
        else:
            check_allowed_keys(mo, {"material_id", "density_kg_m3", "youngs_modulus_gpa", "poisson_ratio", "yield_strength_mpa"}, set(), "$.material_override", issues)
            for pf in ("density_kg_m3", "youngs_modulus_gpa", "yield_strength_mpa"):
                if pf in mo and (not is_number(mo[pf]) or float(mo[pf]) <= 0.0):
                    issues.append(ValidationIssue("OUT_OF_RANGE", f"$.material_override.{pf}", f"{pf} must be > 0"))
            if "poisson_ratio" in mo and (not is_number(mo["poisson_ratio"]) or not (0.0 <= float(mo["poisson_ratio"]) < 0.5)):
                issues.append(ValidationIssue("OUT_OF_RANGE", "$.material_override.poisson_ratio", "poisson_ratio must be in [0, 0.5)"))

    stats = {
        "study_type": study,
        "solver_adapter": solver,
        "load_case_count": len(lcs),
    }
    return issues, stats


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate simulation-job.json against SpecBuilder contract.")
    parser.add_argument("job_file", type=Path)
    args = parser.parse_args(argv)
    data, load_issues = load_json_file(args.job_file)
    if load_issues:
        print(json.dumps(format_report("simulation-job.schema.json", str(args.job_file), load_issues), indent=2))
        return 1
    issues, stats = validate_simulation_job_data(data)
    rep = format_report("simulation-job.schema.json", str(args.job_file), issues, stats)
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
