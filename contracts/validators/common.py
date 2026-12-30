"""Shared helpers for SpecBuilder-3D-Agent L1 contract validators (stdlib only)."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,63}$")
SHORT_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
SECTION_ID_RE = re.compile(r"^[0-9]{2}_[a-z0-9_]{1,60}$")
IFACE_ID_RE = re.compile(r"^iface_[a-z0-9_]{1,58}$")
HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
PY_REL_PATH_RE = re.compile(r"^[a-zA-Z0-9_./-]+\.py$")

HOST_ABS_PATH_PATTERNS = [
    re.compile(r"(?<![A-Za-z0-9_])[A-Za-z]:\\"),
    re.compile(r"(?<![A-Za-z0-9_])[A-Za-z]:/(?:Users|Program Files|Windows|codex|hermes|knowledge)", re.IGNORECASE),
    re.compile(r"(?<![A-Za-z0-9_])/(?:Users|home|Volumes|mnt/[a-z])/"),
]


@dataclass
class ValidationIssue:
    code: str
    path: str
    message: str


def is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def is_safe_relative_path(value: Any) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    if value.startswith(("/", "\\")) or re.match(r"^[A-Za-z]:", value):
        return False
    parts = re.split(r"[\\/]+", value)
    return ".." not in parts and all(part != "" for part in parts)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json_file(path: Path) -> tuple[Any | None, list[ValidationIssue]]:
    if not path.exists():
        return None, [ValidationIssue("FILE_NOT_FOUND", str(path), f"File does not exist: {path}")]
    try:
        return json.loads(path.read_text(encoding="utf-8-sig")), []
    except json.JSONDecodeError as exc:
        return None, [ValidationIssue("INVALID_JSON", str(path), f"JSON parse error: {exc}")]


def check_allowed_keys(
    obj: dict[str, Any],
    allowed: set[str],
    required: set[str],
    path: str,
    issues: list[ValidationIssue],
) -> None:
    for key in sorted(required):
        if key not in obj:
            issues.append(ValidationIssue("MISSING_REQUIRED_FIELD", f"{path}.{key}", f"Missing required field '{key}'"))
    for key in sorted(obj.keys()):
        if key not in allowed:
            issues.append(ValidationIssue("UNEXPECTED_FIELD", f"{path}.{key}", f"Unexpected field '{key}'"))


def format_report(contract_name: str, target: str, issues: list[ValidationIssue], stats: dict[str, Any] | None = None) -> dict[str, Any]:
    return {
        "contract": contract_name,
        "target": target,
        "ok": len(issues) == 0,
        "issue_count": len(issues),
        "issues": [asdict(i) for i in issues],
        "stats": stats or {},
    }
