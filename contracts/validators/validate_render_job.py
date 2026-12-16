"""L1 deterministic validator for contracts/schemas/render-job.schema.json."""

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

ALLOWED_ADAPTERS = {"local", "higgsfield", "modal", "runpod", "flamenco", "custom"}
CLOUD_ADAPTERS = {"higgsfield", "modal", "runpod", "custom"}


def validate_render_job_data(data: Any) -> tuple[list[ValidationIssue], dict[str, Any]]:
    issues: list[ValidationIssue] = []
    if not isinstance(data, dict):
        return [ValidationIssue("INVALID_TYPE", "$", "Root render job must be a JSON object")], {}

    required = {
        "schema_version",
        "job_id",
        "bundle_ref",
        "adapter",
        "render_config",
        "sharding",
        "safety",
        "output_dir",
    }
    check_allowed_keys(data, required, required, "$", issues)

    if data.get("schema_version") != "1.0.0":
        issues.append(ValidationIssue("UNSUPPORTED_SCHEMA_VERSION", "$.schema_version", "Expected schema_version '1.0.0'"))

    job_id = data.get("job_id")
    if not isinstance(job_id, str) or not ID_RE.match(job_id):
        issues.append(ValidationIssue("INVALID_ID", "$.job_id", "Invalid job_id"))

    bref = data.get("bundle_ref")
    if isinstance(bref, dict):
        check_allowed_keys(bref, {"path", "sha256"}, {"path", "sha256"}, "$.bundle_ref", issues)
        if not is_safe_relative_path(bref.get("path")):
            issues.append(ValidationIssue("UNSAFE_PATH", "$.bundle_ref.path", "bundle_ref.path must be a safe relative path"))
        if not isinstance(bref.get("sha256"), str) or not SHA256_RE.match(bref["sha256"]):
            issues.append(ValidationIssue("INVALID_SHA256", "$.bundle_ref.sha256", "Invalid bundle_ref.sha256"))
    else:
        issues.append(ValidationIssue("INVALID_TYPE", "$.bundle_ref", "bundle_ref must be an object"))

    adapter = data.get("adapter")
    if adapter not in ALLOWED_ADAPTERS:
        issues.append(ValidationIssue("INVALID_ENUM", "$.adapter", f"adapter must be one of {sorted(ALLOWED_ADAPTERS)}"))

    total_frames = 0
    rc = data.get("render_config")
    if isinstance(rc, dict):
        rc_req = {"renderer", "width", "height", "samples", "output_format", "frame_start", "frame_end", "frame_step"}
        check_allowed_keys(rc, rc_req, rc_req, "$.render_config", issues)
        if rc.get("renderer") not in {"cycles", "eevee", "workbench", "custom"}:
            issues.append(ValidationIssue("INVALID_ENUM", "$.render_config.renderer", "Unsupported renderer"))
        for dim in ("width", "height"):
            v = rc.get(dim)
            if not is_int(v) or not (64 <= v <= 16384):
                issues.append(ValidationIssue("OUT_OF_RANGE", f"$.render_config.{dim}", f"{dim} must be integer in [64, 16384]"))
        samples = rc.get("samples")
        if not is_int(samples) or not (1 <= samples <= 16384):
            issues.append(ValidationIssue("OUT_OF_RANGE", "$.render_config.samples", "samples must be integer in [1, 16384]"))
        if rc.get("output_format") not in {"PNG", "OPEN_EXR", "JPEG"}:
            issues.append(ValidationIssue("INVALID_ENUM", "$.render_config.output_format", "Unsupported output_format"))
        fs, fe, fstep = rc.get("frame_start"), rc.get("frame_end"), rc.get("frame_step")
        if not is_int(fs) or fs < 0:
            issues.append(ValidationIssue("INVALID_NUMBER", "$.render_config.frame_start", "frame_start must be integer >= 0"))
        if not is_int(fe) or fe < 0:
            issues.append(ValidationIssue("INVALID_NUMBER", "$.render_config.frame_end", "frame_end must be integer >= 0"))
        if not is_int(fstep) or fstep < 1:
            issues.append(ValidationIssue("INVALID_NUMBER", "$.render_config.frame_step", "frame_step must be integer >= 1"))
        if is_int(fs) and is_int(fe) and is_int(fstep) and fstep >= 1:
            if fe < fs:
                issues.append(ValidationIssue("INVALID_FRAME_RANGE", "$.render_config", f"frame_end ({fe}) < frame_start ({fs})"))
            else:
                total_frames = ((fe - fs) // fstep) + 1
    else:
        issues.append(ValidationIssue("INVALID_TYPE", "$.render_config", "render_config must be an object"))

    sharding = data.get("sharding")
    if isinstance(sharding, dict):
        check_allowed_keys(sharding, {"strategy", "max_workers"}, {"strategy", "max_workers"}, "$.sharding", issues)
        strat = sharding.get("strategy")
        mw = sharding.get("max_workers")
        if strat not in {"single_node", "frame_range"}:
            issues.append(ValidationIssue("INVALID_ENUM", "$.sharding.strategy", "strategy must be 'single_node' or 'frame_range'"))
        if not is_int(mw) or not (1 <= mw <= 64):
            issues.append(ValidationIssue("OUT_OF_RANGE", "$.sharding.max_workers", "max_workers must be integer in [1, 64]"))
        if strat == "single_node" and is_int(mw) and mw != 1:
            issues.append(ValidationIssue("SHARDING_CONFLICT", "$.sharding.max_workers", "single_node strategy requires max_workers == 1"))
    else:
        issues.append(ValidationIssue("INVALID_TYPE", "$.sharding", "sharding must be an object"))

    # Mandatory safety gates
    safety = data.get("safety")
    if isinstance(safety, dict):
        sreq = {"budget_currency", "budget_cap", "max_wall_time_minutes", "auto_teardown", "retry_limit"}
        check_allowed_keys(safety, sreq, sreq, "$.safety", issues)
        currency = safety.get("budget_currency")
        cap = safety.get("budget_cap")
        wall = safety.get("max_wall_time_minutes")
        auto_td = safety.get("auto_teardown")
        retries = safety.get("retry_limit")

        if currency not in {"NONE", "USD", "CREDITS"}:
            issues.append(ValidationIssue("INVALID_ENUM", "$.safety.budget_currency", "budget_currency must be NONE, USD, or CREDITS"))
        if not is_number(cap) or float(cap) < 0:
            issues.append(ValidationIssue("INVALID_NUMBER", "$.safety.budget_cap", "budget_cap must be >= 0"))
        if not is_int(wall) or not (1 <= wall <= 720):
            issues.append(ValidationIssue("OUT_OF_RANGE", "$.safety.max_wall_time_minutes", "max_wall_time_minutes must be integer in [1, 720]"))
        if auto_td is not True:
            issues.append(ValidationIssue("AUTO_TEARDOWN_REQUIRED", "$.safety.auto_teardown", "safety.auto_teardown must be strictly true"))
        if not is_int(retries) or not (0 <= retries <= 3):
            issues.append(ValidationIssue("OUT_OF_RANGE", "$.safety.retry_limit", "retry_limit must be integer in [0, 3]"))

        if adapter in CLOUD_ADAPTERS:
            if currency == "NONE" or (is_number(cap) and float(cap) <= 0):
                issues.append(
                    ValidationIssue(
                        "CLOUD_BUDGET_CAP_REQUIRED",
                        "$.safety.budget_cap",
                        f"Cloud adapter '{adapter}' requires non-NONE budget_currency and budget_cap > 0",
                    )
                )
    else:
        issues.append(ValidationIssue("INVALID_TYPE", "$.safety", "safety must be an object"))

    if not is_safe_relative_path(data.get("output_dir")):
        issues.append(ValidationIssue("UNSAFE_PATH", "$.output_dir", "output_dir must be a safe relative path"))

    return issues, {"total_frames": total_frames, "adapter": adapter}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate a SpecBuilder-3D-Agent render-job.json file.")
    parser.add_argument("job_file", type=Path, help="Path to render-job.json")
    args = parser.parse_args(argv)

    data, load_issues = load_json_file(args.job_file)
    if load_issues:
        report = format_report("render-job.schema.json", str(args.job_file), load_issues)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 1

    issues, stats = validate_render_job_data(data)
    report = format_report("render-job.schema.json", str(args.job_file), issues, stats)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
