"""L1 deterministic validator for contracts/schemas/engineering-review.schema.json.

Validates single-domain reviewer outputs and aggregated multi-reviewer reports:
  1. Schema structure, required fields, enums, and numeric score ranges [0, 10].
  2. Verdict consistency with hard_vetoes (cannot PASS when hard_vetoes is non-empty).
  3. Safe relative evidence_files paths (zero host absolute path leaks).
  4. Design patch structure and optional cross-checks against parts.json (param & part IDs).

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
        HOST_ABS_PATH_PATTERNS,
        ID_RE,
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
        HOST_ABS_PATH_PATTERNS,
        ID_RE,
        ValidationIssue,
        check_allowed_keys,
        format_report,
        is_int,
        is_number,
        is_safe_relative_path,
        load_json_file,
    )

PARAM_ID_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9_]{0,63}$")

ALLOWED_STAGES = {
    "stage0_concept",
    "stage0_ortho",
    "stage1_blueprint",
    "stage2_geometry",
    "stage2_drawing",
    "stage3_simulation",
    "stage4_lookdev",
    "stage4_render_pipeline",
}
ALLOWED_DOMAINS = {
    "concept_art",
    "cross_view",
    "blueprint_cad",
    "geometry",
    "contour",
    "physics",
    "material",
    "lighting",
    "stress_fea",
    "render_pipeline",
    "aggregated",
}
ALLOWED_VERDICTS = {"PASS", "REVISE", "HARD_VETO", "ARBITRATION_REQUIRED"}
ALLOWED_FINDING_SEVERITIES = {"critical", "major", "minor"}
ALLOWED_PATCH_OPS = {"set", "delta", "scale", "replace_datum", "script_fix"}
ALLOWED_OVERLAY_KINDS = {"defect", "stress_hotspot", "clearance_pin", "datum_note", "review_pin"}
ALLOWED_OVERLAY_SEVERITIES = {"info", "warn", "critical"}


def _validate_vec3(value: Any, path: str, issues: list[ValidationIssue]) -> None:
    if not isinstance(value, list) or len(value) != 3 or not all(is_number(v) for v in value):
        issues.append(ValidationIssue("INVALID_VEC3", path, "Expected 3-element numeric vector"))


def _has_host_abs_path(text: str) -> bool:
    return any(pat.search(text) for pat in HOST_ABS_PATH_PATTERNS)


def validate_engineering_review_data(
    data: Any,
    *,
    parts_data: dict[str, Any] | None = None,
) -> tuple[list[ValidationIssue], dict[str, Any]]:
    issues: list[ValidationIssue] = []
    if not isinstance(data, dict):
        return [ValidationIssue("INVALID_TYPE", "$", "Root document must be a JSON object")], {}

    top_required = {
        "schema_version",
        "review_id",
        "project_id",
        "stage",
        "round",
        "reviewer_id",
        "domain",
        "verdict",
        "overall_score",
        "criteria_scores",
    }
    top_allowed = top_required | {
        "hard_vetoes",
        "spatial_findings",
        "design_patches",
        "spatial_overlays",
        "evidence_files",
        "source_reviews",
        "disagreements",
        "parameter_conflicts",
        "notes",
    }
    check_allowed_keys(data, top_allowed, top_required, "$", issues)

    if data.get("schema_version") != "1.0.0":
        issues.append(ValidationIssue("UNSUPPORTED_SCHEMA_VERSION", "$.schema_version", "Expected schema_version '1.0.0'"))

    for id_field in ("review_id", "project_id", "reviewer_id"):
        val = data.get(id_field)
        if not isinstance(val, str) or not ID_RE.match(val):
            issues.append(ValidationIssue("INVALID_ID", f"$.{id_field}", f"{id_field} must match ^[a-z0-9][a-z0-9_-]{{1,63}}$"))

    if data.get("stage") not in ALLOWED_STAGES:
        issues.append(ValidationIssue("INVALID_ENUM", "$.stage", f"stage must be one of {sorted(ALLOWED_STAGES)}"))

    rnd = data.get("round")
    if not is_int(rnd) or not (1 <= rnd <= 50):
        issues.append(ValidationIssue("OUT_OF_RANGE", "$.round", "round must be an integer in [1, 50]"))

    if data.get("domain") not in ALLOWED_DOMAINS:
        issues.append(ValidationIssue("INVALID_ENUM", "$.domain", f"domain must be one of {sorted(ALLOWED_DOMAINS)}"))

    verdict = data.get("verdict")
    if verdict not in ALLOWED_VERDICTS:
        issues.append(ValidationIssue("INVALID_ENUM", "$.verdict", f"verdict must be one of {sorted(ALLOWED_VERDICTS)}"))

    overall = data.get("overall_score")
    if not is_number(overall) or not (0.0 <= float(overall) <= 10.0):
        issues.append(ValidationIssue("OUT_OF_RANGE", "$.overall_score", "overall_score must be in [0, 10]"))

    cscores = data.get("criteria_scores")
    if not isinstance(cscores, dict) or len(cscores) == 0:
        issues.append(ValidationIssue("INVALID_CRITERIA_SCORES", "$.criteria_scores", "criteria_scores must be a non-empty object"))
    else:
        for k, v in cscores.items():
            if not isinstance(k, str) or not k.strip():
                issues.append(ValidationIssue("INVALID_KEY", "$.criteria_scores", "Criterion name must be a non-empty string"))
            if not is_number(v) or not (0.0 <= float(v) <= 10.0):
                issues.append(ValidationIssue("OUT_OF_RANGE", f"$.criteria_scores.{k}", "Criterion score must be in [0, 10]"))

    known_parts: set[str] | None = None
    known_params: set[str] | None = None
    if isinstance(parts_data, dict):
        known_parts = {
            p["id"]
            for s in parts_data.get("sections", [])
            if isinstance(s, dict)
            for p in s.get("parts", [])
            if isinstance(p, dict) and "id" in p
        }
        known_params = {
            p["id"]
            for p in parts_data.get("parameters", [])
            if isinstance(p, dict) and "id" in p
        }

    # hard_vetoes
    vetoes = data.get("hard_vetoes", [])
    if not isinstance(vetoes, list):
        issues.append(ValidationIssue("INVALID_TYPE", "$.hard_vetoes", "hard_vetoes must be an array"))
        vetoes = []
    else:
        for idx, v in enumerate(vetoes):
            vpath = f"$.hard_vetoes[{idx}]"
            if not isinstance(v, dict):
                issues.append(ValidationIssue("INVALID_TYPE", vpath, "hard_veto must be an object"))
                continue
            check_allowed_keys(v, {"code", "severity", "part_id", "view", "message"}, {"code", "message"}, vpath, issues)
            if not isinstance(v.get("code"), str) or not v["code"].strip():
                issues.append(ValidationIssue("INVALID_TYPE", f"{vpath}.code", "code must be a non-empty string"))
            if not isinstance(v.get("message"), str) or not v["message"].strip():
                issues.append(ValidationIssue("INVALID_TYPE", f"{vpath}.message", "message must be a non-empty string"))
            if "severity" in v and v["severity"] not in {"critical", "blocking"}:
                issues.append(ValidationIssue("INVALID_ENUM", f"{vpath}.severity", "severity must be 'critical' or 'blocking'"))
            if known_parts is not None and "part_id" in v and v["part_id"] not in known_parts:
                issues.append(ValidationIssue("UNKNOWN_PART_REF", f"{vpath}.part_id", f"Unknown part_id '{v['part_id']}'"))

    if vetoes and verdict == "PASS":
        issues.append(
            ValidationIssue(
                "VETO_VERDICT_CONFLICT",
                "$.verdict",
                "verdict cannot be 'PASS' when hard_vetoes is non-empty",
            )
        )

    # spatial_findings
    findings = data.get("spatial_findings", [])
    if not isinstance(findings, list):
        issues.append(ValidationIssue("INVALID_TYPE", "$.spatial_findings", "spatial_findings must be an array"))
        findings = []
    else:
        for idx, f in enumerate(findings):
            fpath = f"$.spatial_findings[{idx}]"
            if not isinstance(f, dict):
                issues.append(ValidationIssue("INVALID_TYPE", fpath, "spatial_finding must be an object"))
                continue
            check_allowed_keys(
                f,
                {"id", "part_id", "section_id", "view", "severity", "direction", "observation", "suggested_action", "world_xyz", "screen_uv"},
                {"severity", "observation"},
                fpath,
                issues,
            )
            if f.get("severity") not in ALLOWED_FINDING_SEVERITIES:
                issues.append(ValidationIssue("INVALID_ENUM", f"{fpath}.severity", f"severity must be one of {sorted(ALLOWED_FINDING_SEVERITIES)}"))
            if not isinstance(f.get("observation"), str) or not f["observation"].strip():
                issues.append(ValidationIssue("INVALID_TYPE", f"{fpath}.observation", "observation must be a non-empty string"))
            if "world_xyz" in f:
                _validate_vec3(f["world_xyz"], f"{fpath}.world_xyz", issues)
            if "screen_uv" in f:
                uv = f["screen_uv"]
                if not isinstance(uv, list) or len(uv) != 2 or not all(is_number(x) and 0.0 <= float(x) <= 1.0 for x in uv):
                    issues.append(ValidationIssue("INVALID_UV", f"{fpath}.screen_uv", "screen_uv must be 2 numbers in [0, 1]"))
            if known_parts is not None and "part_id" in f and f["part_id"] not in known_parts:
                issues.append(ValidationIssue("UNKNOWN_PART_REF", f"{fpath}.part_id", f"Unknown part_id '{f['part_id']}'"))

    # design_patches
    patches = data.get("design_patches", [])
    if not isinstance(patches, list):
        issues.append(ValidationIssue("INVALID_TYPE", "$.design_patches", "design_patches must be an array"))
        patches = []
    else:
        patch_ids: set[str] = set()
        for idx, p in enumerate(patches):
            ppath = f"$.design_patches[{idx}]"
            if not isinstance(p, dict):
                issues.append(ValidationIssue("INVALID_TYPE", ppath, "design_patch must be an object"))
                continue
            check_allowed_keys(
                p,
                {
                    "patch_id",
                    "target_param",
                    "target_part_id",
                    "operation",
                    "old_value",
                    "new_value",
                    "delta",
                    "unit",
                    "rationale",
                    "expected_effect",
                    "priority",
                    "source_reviewer",
                },
                {"patch_id", "operation", "rationale"},
                ppath,
                issues,
            )
            pid = p.get("patch_id")
            if not isinstance(pid, str) or not pid.strip():
                issues.append(ValidationIssue("INVALID_ID", f"{ppath}.patch_id", "patch_id must be a non-empty string"))
            elif pid in patch_ids:
                issues.append(ValidationIssue("DUPLICATE_ID", f"{ppath}.patch_id", f"Duplicate patch_id '{pid}'"))
            else:
                patch_ids.add(pid)
            op = p.get("operation")
            if op not in ALLOWED_PATCH_OPS:
                issues.append(ValidationIssue("INVALID_ENUM", f"{ppath}.operation", f"operation must be one of {sorted(ALLOWED_PATCH_OPS)}"))
            if not isinstance(p.get("rationale"), str) or not p["rationale"].strip():
                issues.append(ValidationIssue("INVALID_TYPE", f"{ppath}.rationale", "rationale must be a non-empty string"))
            if "priority" in p and p["priority"] not in {"p0", "p1", "p2"}:
                issues.append(ValidationIssue("INVALID_ENUM", f"{ppath}.priority", "priority must be p0, p1, or p2"))
            if "target_param" in p:
                tp = p["target_param"]
                if not isinstance(tp, str) or not PARAM_ID_RE.match(tp):
                    issues.append(ValidationIssue("INVALID_ID", f"{ppath}.target_param", "Invalid target_param identifier"))
                elif known_params is not None and tp not in known_params:
                    issues.append(ValidationIssue("UNKNOWN_PARAM_REF", f"{ppath}.target_param", f"Unknown parameter '{tp}'"))
            if "target_part_id" in p:
                tpart = p["target_part_id"]
                if not isinstance(tpart, str) or not ID_RE.match(tpart):
                    issues.append(ValidationIssue("INVALID_ID", f"{ppath}.target_part_id", "Invalid target_part_id"))
                elif known_parts is not None and tpart not in known_parts:
                    issues.append(ValidationIssue("UNKNOWN_PART_REF", f"{ppath}.target_part_id", f"Unknown part '{tpart}'"))
            if op in {"set", "scale"} and "new_value" not in p:
                issues.append(ValidationIssue("MISSING_PATCH_VALUE", ppath, f"Patch operation '{op}' requires 'new_value'"))
            if op == "delta" and not is_number(p.get("delta")):
                issues.append(ValidationIssue("MISSING_PATCH_VALUE", f"{ppath}.delta", "Patch operation 'delta' requires numeric 'delta'"))

    # spatial_overlays
    overlays = data.get("spatial_overlays", [])
    if not isinstance(overlays, list):
        issues.append(ValidationIssue("INVALID_TYPE", "$.spatial_overlays", "spatial_overlays must be an array"))
        overlays = []
    else:
        for idx, ov in enumerate(overlays):
            opath = f"$.spatial_overlays[{idx}]"
            if not isinstance(ov, dict):
                issues.append(ValidationIssue("INVALID_TYPE", opath, "spatial_overlay must be an object"))
                continue
            check_allowed_keys(
                ov,
                {"id", "kind", "label", "world_xyz", "severity", "part_id", "value", "unit", "source_reviewer"},
                {"kind", "label", "world_xyz", "severity"},
                opath,
                issues,
            )
            if ov.get("kind") not in ALLOWED_OVERLAY_KINDS:
                issues.append(ValidationIssue("INVALID_ENUM", f"{opath}.kind", f"kind must be one of {sorted(ALLOWED_OVERLAY_KINDS)}"))
            if not isinstance(ov.get("label"), str) or not ov["label"].strip():
                issues.append(ValidationIssue("INVALID_TYPE", f"{opath}.label", "label must be a non-empty string"))
            _validate_vec3(ov.get("world_xyz"), f"{opath}.world_xyz", issues)
            if ov.get("severity") not in ALLOWED_OVERLAY_SEVERITIES:
                issues.append(ValidationIssue("INVALID_ENUM", f"{opath}.severity", f"severity must be one of {sorted(ALLOWED_OVERLAY_SEVERITIES)}"))
            if "value" in ov and not is_number(ov["value"]):
                issues.append(ValidationIssue("INVALID_NUMBER", f"{opath}.value", "overlay value must be numeric"))
            if known_parts is not None and "part_id" in ov and ov["part_id"] not in known_parts:
                issues.append(ValidationIssue("UNKNOWN_PART_REF", f"{opath}.part_id", f"Unknown part_id '{ov['part_id']}'"))

    # evidence_files
    ev_files = data.get("evidence_files", [])
    if not isinstance(ev_files, list):
        issues.append(ValidationIssue("INVALID_TYPE", "$.evidence_files", "evidence_files must be an array"))
        ev_files = []
    else:
        for idx, ef in enumerate(ev_files):
            epath = f"$.evidence_files[{idx}]"
            if not is_safe_relative_path(ef) or _has_host_abs_path(str(ef)):
                issues.append(ValidationIssue("UNSAFE_EVIDENCE_PATH", epath, f"evidence file '{ef}' must be a safe relative path"))

    # source_reviews (aggregated reports)
    src_reviews = data.get("source_reviews", [])
    if not isinstance(src_reviews, list):
        issues.append(ValidationIssue("INVALID_TYPE", "$.source_reviews", "source_reviews must be an array"))
        src_reviews = []
    else:
        for idx, sr in enumerate(src_reviews):
            spath = f"$.source_reviews[{idx}]"
            if not isinstance(sr, dict):
                issues.append(ValidationIssue("INVALID_TYPE", spath, "source_review must be an object"))
                continue
            check_allowed_keys(sr, {"reviewer_id", "domain", "overall_score", "verdict", "weight"}, {"reviewer_id", "domain", "overall_score", "verdict"}, spath, issues)
            if not is_number(sr.get("overall_score")) or not (0.0 <= float(sr["overall_score"]) <= 10.0):
                issues.append(ValidationIssue("OUT_OF_RANGE", f"{spath}.overall_score", "overall_score must be in [0, 10]"))
            if sr.get("verdict") not in ALLOWED_VERDICTS:
                issues.append(ValidationIssue("INVALID_ENUM", f"{spath}.verdict", f"verdict must be one of {sorted(ALLOWED_VERDICTS)}"))
            if "weight" in sr and (not is_number(sr["weight"]) or float(sr["weight"]) <= 0.0):
                issues.append(ValidationIssue("INVALID_NUMBER", f"{spath}.weight", "weight must be > 0"))

    stats = {
        "stage": data.get("stage"),
        "domain": data.get("domain"),
        "verdict": verdict,
        "overall_score": float(overall) if is_number(overall) else None,
        "criteria_count": len(cscores) if isinstance(cscores, dict) else 0,
        "hard_veto_count": len(vetoes),
        "finding_count": len(findings),
        "design_patch_count": len(patches),
        "spatial_overlay_count": len(overlays),
        "source_review_count": len(src_reviews),
    }
    return issues, stats


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate engineering-review.json against SpecBuilder contract.")
    parser.add_argument("review_file", type=Path, help="Path to engineering-review.json")
    parser.add_argument("--parts", type=Path, default=None, help="Optional parts.json for part/parameter cross-checks")
    args = parser.parse_args(argv)

    data, load_issues = load_json_file(args.review_file)
    if load_issues:
        report = format_report("engineering-review.schema.json", str(args.review_file), load_issues)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 1

    parts_data = None
    if args.parts is not None:
        parts_data, p_issues = load_json_file(args.parts)
        if p_issues:
            report = format_report("engineering-review.schema.json", str(args.review_file), p_issues)
            print(json.dumps(report, ensure_ascii=False, indent=2))
            return 1

    issues, stats = validate_engineering_review_data(data, parts_data=parts_data)
    report = format_report("engineering-review.schema.json", str(args.review_file), issues, stats)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
