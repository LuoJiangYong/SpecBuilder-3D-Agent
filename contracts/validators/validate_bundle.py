"""L1 deterministic validator for contracts/schemas/build-bundle.schema.json."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from common import (  # type: ignore
        HOST_ABS_PATH_PATTERNS,
        ID_RE,
        PY_REL_PATH_RE,
        SHA256_RE,
        ValidationIssue,
        check_allowed_keys,
        format_report,
        is_int,
        is_safe_relative_path,
        load_json_file,
        sha256_file,
    )
else:
    from .common import (
        HOST_ABS_PATH_PATTERNS,
        ID_RE,
        PY_REL_PATH_RE,
        SHA256_RE,
        ValidationIssue,
        check_allowed_keys,
        format_report,
        is_int,
        is_safe_relative_path,
        load_json_file,
        sha256_file,
    )

TEXT_SCAN_EXTS = {".py", ".json", ".toml", ".yaml", ".yml", ".md", ".txt"}


def validate_bundle_data(data: Any, bundle_root: Path | None = None) -> tuple[list[ValidationIssue], dict[str, Any]]:
    issues: list[ValidationIssue] = []
    if not isinstance(data, dict):
        return [ValidationIssue("INVALID_TYPE", "$", "Root manifest must be a JSON object")], {}

    required = {
        "schema_version",
        "bundle_id",
        "project_id",
        "parts_spec_path",
        "parts_spec_sha256",
        "engine",
        "entrypoint",
        "deterministic_seed",
        "files",
        "total_size_bytes",
        "max_bundle_size_bytes",
    }
    allowed = required | {"parameters", "created_at"}
    check_allowed_keys(data, allowed, required, "$", issues)

    if data.get("schema_version") != "1.0.0":
        issues.append(ValidationIssue("UNSUPPORTED_SCHEMA_VERSION", "$.schema_version", "Expected schema_version '1.0.0'"))

    for field in ("bundle_id", "project_id"):
        val = data.get(field)
        if not isinstance(val, str) or not ID_RE.match(val):
            issues.append(ValidationIssue("INVALID_ID", f"$.{field}", f"{field} must match ^[a-z0-9][a-z0-9_-]{{1,63}}$"))

    parts_path = data.get("parts_spec_path")
    if not is_safe_relative_path(parts_path):
        issues.append(ValidationIssue("UNSAFE_PATH", "$.parts_spec_path", "parts_spec_path must be a safe relative path"))

    parts_sha = data.get("parts_spec_sha256")
    if not isinstance(parts_sha, str) or not SHA256_RE.match(parts_sha):
        issues.append(ValidationIssue("INVALID_SHA256", "$.parts_spec_sha256", "Expected 64-char lowercase hex SHA256"))

    engine = data.get("engine")
    if isinstance(engine, dict):
        check_allowed_keys(engine, {"name", "version_range"}, {"name", "version_range"}, "$.engine", issues)
        if engine.get("name") not in {"blender", "cadquery", "openscad", "custom"}:
            issues.append(ValidationIssue("INVALID_ENUM", "$.engine.name", "Unsupported engine name"))
        if not isinstance(engine.get("version_range"), str) or not engine["version_range"].strip():
            issues.append(ValidationIssue("INVALID_TYPE", "$.engine.version_range", "version_range must be non-empty string"))
    else:
        issues.append(ValidationIssue("INVALID_TYPE", "$.engine", "engine must be an object"))

    entrypoint = data.get("entrypoint")
    if not isinstance(entrypoint, str) or not PY_REL_PATH_RE.match(entrypoint) or not is_safe_relative_path(entrypoint):
        issues.append(ValidationIssue("UNSAFE_PATH", "$.entrypoint", "entrypoint must be a safe relative .py path"))

    seed = data.get("deterministic_seed")
    if not is_int(seed) or seed < 0:
        issues.append(ValidationIssue("INVALID_SEED", "$.deterministic_seed", "deterministic_seed must be integer >= 0"))

    total_size = data.get("total_size_bytes")
    max_size = data.get("max_bundle_size_bytes")
    if not is_int(total_size) or total_size < 1:
        issues.append(ValidationIssue("INVALID_NUMBER", "$.total_size_bytes", "total_size_bytes must be integer >= 1"))
    if not is_int(max_size) or not (1024 <= max_size <= 52428800):
        issues.append(ValidationIssue("OUT_OF_RANGE", "$.max_bundle_size_bytes", "max_bundle_size_bytes must be in [1024, 52428800]"))
    if is_int(total_size) and is_int(max_size) and total_size > max_size:
        issues.append(
            ValidationIssue(
                "BUNDLE_TOO_LARGE",
                "$.total_size_bytes",
                f"total_size_bytes ({total_size}) exceeds max_bundle_size_bytes ({max_size})",
            )
        )

    files = data.get("files")
    file_entries: dict[str, dict[str, Any]] = {}
    computed_total = 0
    if not isinstance(files, list) or len(files) == 0:
        issues.append(ValidationIssue("INVALID_LIST", "$.files", "files must be a non-empty array"))
    else:
        for idx, entry in enumerate(files):
            fpath = f"$.files[{idx}]"
            if not isinstance(entry, dict):
                issues.append(ValidationIssue("INVALID_TYPE", fpath, "File entry must be an object"))
                continue
            check_allowed_keys(entry, {"path", "sha256", "size_bytes"}, {"path", "sha256", "size_bytes"}, fpath, issues)
            rel = entry.get("path")
            if not is_safe_relative_path(rel):
                issues.append(ValidationIssue("UNSAFE_PATH", f"{fpath}.path", f"Unsafe file path '{rel}'"))
                continue
            if rel in file_entries:
                issues.append(ValidationIssue("DUPLICATE_PATH", f"{fpath}.path", f"Duplicate file entry '{rel}'"))
                continue
            fsha = entry.get("sha256")
            if not isinstance(fsha, str) or not SHA256_RE.match(fsha):
                issues.append(ValidationIssue("INVALID_SHA256", f"{fpath}.sha256", "Invalid SHA256"))
            fsize = entry.get("size_bytes")
            if not is_int(fsize) or fsize < 0:
                issues.append(ValidationIssue("INVALID_NUMBER", f"{fpath}.size_bytes", "size_bytes must be integer >= 0"))
            else:
                computed_total += fsize
            file_entries[rel] = entry

    if is_int(total_size) and file_entries and computed_total != total_size:
        issues.append(
            ValidationIssue(
                "SIZE_MISMATCH",
                "$.total_size_bytes",
                f"Manifest total_size_bytes ({total_size}) != sum of file sizes ({computed_total})",
            )
        )

    if isinstance(entrypoint, str) and entrypoint not in file_entries:
        issues.append(ValidationIssue("MISSING_ENTRYPOINT_IN_FILES", "$.entrypoint", f"Entrypoint '{entrypoint}' not listed in files"))
    if isinstance(parts_path, str) and parts_path not in file_entries:
        issues.append(ValidationIssue("MISSING_PARTS_IN_FILES", "$.parts_spec_path", f"parts_spec_path '{parts_path}' not listed in files"))
    elif isinstance(parts_path, str) and parts_path in file_entries and isinstance(parts_sha, str):
        if file_entries[parts_path].get("sha256") != parts_sha:
            issues.append(
                ValidationIssue(
                    "PARTS_SHA256_MISMATCH",
                    "$.parts_spec_sha256",
                    "parts_spec_sha256 does not match corresponding entry in files",
                )
            )

    # Optional on-disk verification & portability scan
    disk_checked = 0
    if bundle_root is not None:
        if not bundle_root.is_dir():
            issues.append(ValidationIssue("BUNDLE_ROOT_NOT_FOUND", str(bundle_root), f"Bundle root directory not found: {bundle_root}"))
        else:
            for rel, entry in file_entries.items():
                target = bundle_root / rel
                if not target.is_file():
                    issues.append(ValidationIssue("BUNDLE_FILE_MISSING", rel, f"File missing on disk: {target}"))
                    continue
                disk_checked += 1
                actual_size = target.stat().st_size
                if actual_size != entry.get("size_bytes"):
                    issues.append(ValidationIssue("BUNDLE_FILE_SIZE_MISMATCH", rel, f"Disk size {actual_size} != manifest {entry.get('size_bytes')}"))
                actual_sha = sha256_file(target)
                if actual_sha != entry.get("sha256"):
                    issues.append(ValidationIssue("BUNDLE_FILE_SHA_MISMATCH", rel, f"Disk SHA256 {actual_sha} != manifest {entry.get('sha256')}"))
                if target.suffix.lower() in TEXT_SCAN_EXTS:
                    text = target.read_text(encoding="utf-8", errors="ignore")
                    for pat in HOST_ABS_PATH_PATTERNS:
                        match = pat.search(text)
                        if match:
                            issues.append(
                                ValidationIssue(
                                    "ABSOLUTE_PATH_LEAK",
                                    rel,
                                    f"Bundle file contains non-portable host absolute path pattern '{match.group(0)}'",
                                )
                            )
                            break

    stats = {
        "file_count": len(file_entries),
        "computed_total_bytes": computed_total,
        "disk_checked_files": disk_checked,
    }
    return issues, stats


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate a SpecBuilder-3D-Agent build-bundle manifest.")
    parser.add_argument("manifest_file", type=Path, help="Path to build-bundle manifest JSON")
    parser.add_argument("--bundle-root", type=Path, default=None, help="Optional unpacked bundle directory to verify hashes and portability")
    args = parser.parse_args(argv)

    data, load_issues = load_json_file(args.manifest_file)
    if load_issues:
        report = format_report("build-bundle.schema.json", str(args.manifest_file), load_issues)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 1

    issues, stats = validate_bundle_data(data, bundle_root=args.bundle_root)
    report = format_report("build-bundle.schema.json", str(args.manifest_file), issues, stats)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
