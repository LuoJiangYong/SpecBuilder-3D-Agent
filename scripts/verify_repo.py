"""Repository constitutional guardrail verifier for SpecBuilder-3D-Agent.

Shared by local development and GitHub Actions CI. Checks:
1. Required root governance files & valid JSON schemas.
2. Zero cross-skill internal reference iron law (skills/<A> must never reference skills/<B>).
3. SKILL.md router length budget (<= 3500 chars by default).
4. Local relative Markdown link integrity (no dead links).
5. Credential/secret pattern scan.
6. Forbidden heavy binary / runtime artifact scan.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

REQUIRED_ROOT_FILES = [
    "AGENTS.md",
    ".gitignore",
    "README.md",
    "contracts/README.md",
    "contracts/schemas/parts.schema.json",
    "contracts/schemas/engineering-review.schema.json",
    "contracts/schemas/build-bundle.schema.json",
    "contracts/schemas/render-job.schema.json",
    "contracts/schemas/delivery-spec.schema.json",
    "contracts/schemas/scene.schema.json",
    "contracts/schemas/simulation-job.schema.json",
    "contracts/schemas/simulation-result.schema.json",
]

SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", ".venv", "venv", "node_modules"}
LOCAL_RUNTIME_DIRS = {"dist", "build", "output", "renders", "tmp", ".cache"}
TEXT_EXTS = {".md", ".py", ".json", ".yml", ".yaml", ".toml", ".txt", ".sh", ".ps1", ".js", ".css", ".html"}
FORBIDDEN_BINARY_EXTS = {".blend", ".blend1", ".glb", ".gltf", ".fbx", ".obj", ".stl", ".usd", ".usdz", ".zip", ".mp4", ".mov", ".exr"}
MAX_REPO_FILE_BYTES = 2 * 1024 * 1024
SKILL_MD_CHAR_LIMIT = 3500

MD_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")
SKILL_REF_RE = re.compile(r"skills/([a-z0-9][a-z0-9_-]*)(?:/|['\"`)\s]|$)")

SECRET_PATTERNS = [
    ("OPENAI_OR_API_KEY", re.compile(r"\bsk-[A-Za-z0-9]{20,}\b")),
    ("GITHUB_TOKEN", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b")),
    ("AWS_ACCESS_KEY", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("PRIVATE_KEY_HEADER", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
]


def _tracked_runtime_dirs(repo_root: Path) -> set[str]:
    """Return runtime dir names that contain git-tracked files (must still be scanned)."""
    if not (repo_root / ".git").exists():
        return set(LOCAL_RUNTIME_DIRS)
    tracked: set[str] = set()
    for dname in LOCAL_RUNTIME_DIRS:
        if not (repo_root / dname).is_dir():
            continue
        proc = subprocess.run(
            ["git", "ls-files", dname],
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            tracked.add(dname)
    return tracked


def _iter_repo_files(repo_root: Path) -> list[Path]:
    tracked_runtime = _tracked_runtime_dirs(repo_root)
    ignored_runtime = LOCAL_RUNTIME_DIRS - tracked_runtime
    result: list[Path] = []
    for path in repo_root.rglob("*"):
        rel_parts = path.relative_to(repo_root).parts
        if any(part in SKIP_DIRS for part in rel_parts):
            continue
        if rel_parts and rel_parts[0] in ignored_runtime:
            continue
        if path.is_file():
            result.append(path)
    return sorted(result)


def verify_repository(repo_root: Path) -> dict[str, Any]:
    errors: list[dict[str, str]] = []

    # 1. Required governance files & valid JSON schemas
    for rel in REQUIRED_ROOT_FILES:
        fpath = repo_root / rel
        if not fpath.is_file():
            errors.append({"code": "MISSING_GOVERNANCE_FILE", "path": rel, "message": f"Required file missing: {rel}"})
        elif rel.endswith(".json"):
            try:
                parsed = json.loads(fpath.read_text(encoding="utf-8"))
                if "$schema" not in parsed or "2020-12" not in str(parsed["$schema"]):
                    errors.append({"code": "INVALID_JSON_SCHEMA_HEADER", "path": rel, "message": "Schema must declare Draft 2020-12 $schema"})
            except json.JSONDecodeError as exc:
                errors.append({"code": "INVALID_JSON", "path": rel, "message": str(exc)})

    files = _iter_repo_files(repo_root)
    skills_root = repo_root / "skills"
    skill_names = sorted(p.name for p in skills_root.iterdir() if p.is_dir()) if skills_root.is_dir() else []

    for fpath in files:
        rel_posix = fpath.relative_to(repo_root).as_posix()

        # 6. Forbidden binaries & oversized files
        if fpath.suffix.lower() in FORBIDDEN_BINARY_EXTS:
            errors.append({"code": "FORBIDDEN_BINARY_COMMIT", "path": rel_posix, "message": f"Forbidden binary artifact in repo: {fpath.suffix}"})
        if fpath.stat().st_size > MAX_REPO_FILE_BYTES:
            errors.append({"code": "OVERSIZED_FILE", "path": rel_posix, "message": f"File exceeds {MAX_REPO_FILE_BYTES} bytes"})

        if fpath.suffix.lower() not in TEXT_EXTS:
            continue

        text = fpath.read_text(encoding="utf-8", errors="ignore")

        # 5. Secret scan (skip tests intentionally constructing fake patterns if annotated)
        if "verify_repo: ignore-secret-fixture" not in text:
            for sname, spat in SECRET_PATTERNS:
                if spat.search(text):
                    errors.append({"code": f"SECRET_LEAK_{sname}", "path": rel_posix, "message": f"Potential secret matched pattern {sname}"})

        # 2. Cross-skill zero reference iron law
        rel_parts = fpath.relative_to(repo_root).parts
        if len(rel_parts) >= 2 and rel_parts[0] == "skills":
            own_skill = rel_parts[1]
            for match in SKILL_REF_RE.finditer(text):
                ref_skill = match.group(1)
                if ref_skill != own_skill:
                    errors.append(
                        {
                            "code": "CROSS_SKILL_REFERENCE",
                            "path": rel_posix,
                            "message": f"Skill '{own_skill}' illegally references another skill 'skills/{ref_skill}'",
                        }
                    )

        # 3. SKILL.md router budget check
        if len(rel_parts) == 3 and rel_parts[0] == "skills" and rel_parts[2] == "SKILL.md":
            if len(text) > SKILL_MD_CHAR_LIMIT:
                errors.append(
                    {
                        "code": "SKILL_MD_TOO_LONG",
                        "path": rel_posix,
                        "message": f"SKILL.md length ({len(text)}) exceeds router budget ({SKILL_MD_CHAR_LIMIT} chars)",
                    }
                )

        # 4. Relative markdown link check
        if fpath.suffix.lower() == ".md":
            # Strip fenced code blocks before checking links
            cleaned = re.sub(r"```.*?```", "", text, flags=re.DOTALL)
            for m in MD_LINK_RE.finditer(cleaned):
                target = m.group(1).strip()
                if not target or target.startswith(("http://", "https://", "mailto:", "#", "file://")):
                    continue
                target_no_anchor = target.split("#", 1)[0]
                if not target_no_anchor:
                    continue
                resolved = (fpath.parent / target_no_anchor).resolve()
                if not resolved.exists():
                    errors.append(
                        {
                            "code": "DEAD_MARKDOWN_LINK",
                            "path": rel_posix,
                            "message": f"Broken relative link '{target}'",
                        }
                    )

    return {
        "repo_root": str(repo_root),
        "ok": len(errors) == 0,
        "files_scanned": len(files),
        "skills_found": skill_names,
        "error_count": len(errors),
        "errors": errors,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify SpecBuilder-3D-Agent repository constitution and boundaries.")
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[1], help="Repository root path")
    args = parser.parse_args(argv)

    report = verify_repository(args.repo_root.resolve())
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
