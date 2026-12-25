"""Deterministic Code-as-Asset bundle packer for SpecBuilder-3D-Agent.

Packages a modular procedural 3D project directory into a portable, KB-sized
deterministic build_bundle.zip + manifest.json conforming strictly to
contracts/schemas/build-bundle.schema.json, running L1 parts pre-check and
host absolute-path leak verification before emitting the archive.

Pure Python 3.11+ standard library only.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sys
import zipfile
from pathlib import Path
from typing import Any

FIXED_ZIP_DATETIME = (2020, 1, 1, 0, 0, 0)
DEFAULT_CREATED_AT = "2020-01-01T00:00:00Z"
SKIP_DIR_NAMES = {
    "__pycache__",
    ".git",
    ".pytest_cache",
    ".venv",
    "venv",
    "node_modules",
    "renders",
    "previews",
    "logs",
    "out",
    "tmp",
    "dist",
    "concepts",
    "views",
    "refs",
    "review",
    "blueprints",
    "audit",
    "envelopes",
}
FORBIDDEN_BUNDLE_EXTS = {".blend", ".blend1", ".glb", ".gltf", ".fbx", ".obj", ".stl", ".usd", ".usdz", ".zip", ".mp4", ".mov", ".exr", ".pyc", ".pyo"}
INCLUDED_TEXT_EXTS = {".py", ".json", ".md", ".txt", ".toml", ".yaml", ".yml"}


def _find_contracts_dir(explicit: Path | None = None) -> Path:
    if explicit is not None:
        return explicit.resolve()
    cur = Path(__file__).resolve()
    for parent in [cur.parent, *cur.parents]:
        cand = parent / "contracts"
        if (cand / "validators" / "validate_parts.py").is_file() and (cand / "validators" / "validate_bundle.py").is_file():
            return cand
    raise FileNotFoundError("Could not locate contracts/validators directory; pass --contracts-dir explicitly.")


def _load_module(name: str, file_path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, str(file_path))
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Failed to load module from {file_path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _collect_bundle_files(project_dir: Path) -> list[Path]:
    collected: list[Path] = []
    for path in sorted(project_dir.rglob("*")):
        rel_parts = path.relative_to(project_dir).parts
        if any(part in SKIP_DIR_NAMES or part.startswith(".") for part in rel_parts):
            continue
        if not path.is_file():
            continue
        ext = path.suffix.lower()
        if ext in FORBIDDEN_BUNDLE_EXTS:
            continue
        if ext in INCLUDED_TEXT_EXTS:
            collected.append(path)
    return sorted(collected, key=lambda p: p.relative_to(project_dir).as_posix())


def pack_project_bundle(
    project_dir: Path,
    *,
    output_zip: Path,
    bundle_id: str,
    parts_spec_rel: str = "parts.json",
    entrypoint_rel: str = "build.py",
    engine_name: str = "blender",
    engine_version_range: str = ">=4.2,<6.0",
    deterministic_seed: int = 42,
    max_bundle_size_bytes: int = 10 * 1024 * 1024,
    parameters: dict[str, Any] | None = None,
    created_at: str = DEFAULT_CREATED_AT,
    output_manifest: Path | None = None,
    contracts_dir: Path | None = None,
) -> dict[str, Any]:
    """Validate project, build manifest.json, validate portability, and emit deterministic zip."""
    project_dir = project_dir.resolve()
    if not project_dir.is_dir():
        return {"ok": False, "errors": [{"code": "PROJECT_DIR_NOT_FOUND", "path": str(project_dir), "message": "Project directory not found"}]}

    cdir = _find_contracts_dir(contracts_dir)
    val_parts = _load_module("specbuilder_validate_parts", cdir / "validators" / "validate_parts.py")
    val_bundle = _load_module("specbuilder_validate_bundle", cdir / "validators" / "validate_bundle.py")

    parts_file = project_dir / parts_spec_rel
    if not parts_file.is_file():
        return {"ok": False, "errors": [{"code": "PARTS_SPEC_NOT_FOUND", "path": parts_spec_rel, "message": f"Missing {parts_spec_rel} in project_dir"}]}

    parts_data = json.loads(parts_file.read_text(encoding="utf-8"))
    parts_issues, parts_stats = val_parts.validate_parts_data(parts_data)
    if parts_issues:
        return {
            "ok": False,
            "stage": "l1_parts_check",
            "errors": [{"code": i.code, "path": i.path, "message": i.message} for i in parts_issues],
            "parts_stats": parts_stats,
        }

    entry_file = project_dir / entrypoint_rel
    if not entry_file.is_file():
        return {"ok": False, "errors": [{"code": "ENTRYPOINT_NOT_FOUND", "path": entrypoint_rel, "message": f"Missing entrypoint {entrypoint_rel}"}]}

    # Collect files and ensure all declared section scripts are present
    source_files = _collect_bundle_files(project_dir)
    rel_set = {p.relative_to(project_dir).as_posix() for p in source_files}
    missing_scripts = [
        sec["script_file"]
        for sec in parts_data.get("sections", [])
        if sec.get("script_file") not in rel_set
    ]
    if missing_scripts:
        return {
            "ok": False,
            "errors": [
                {"code": "MISSING_SECTION_SCRIPT", "path": sf, "message": f"Declared section script missing: {sf}"}
                for sf in missing_scripts
            ],
        }

    file_entries: list[dict[str, Any]] = []
    total_size = 0
    for fpath in source_files:
        rel = fpath.relative_to(project_dir).as_posix()
        size = fpath.stat().st_size
        total_size += size
        file_entries.append({"path": rel, "sha256": _sha256_file(fpath), "size_bytes": size})

    parts_rel_posix = Path(parts_spec_rel).as_posix()
    entry_rel_posix = Path(entrypoint_rel).as_posix()
    parts_sha = next(e["sha256"] for e in file_entries if e["path"] == parts_rel_posix)

    manifest: dict[str, Any] = {
        "schema_version": "1.0.0",
        "bundle_id": bundle_id,
        "project_id": parts_data["project_id"],
        "parts_spec_path": parts_rel_posix,
        "parts_spec_sha256": parts_sha,
        "engine": {
            "name": engine_name,
            "version_range": engine_version_range,
        },
        "entrypoint": entry_rel_posix,
        "deterministic_seed": deterministic_seed,
        "parameters": parameters or {},
        "files": file_entries,
        "total_size_bytes": total_size,
        "max_bundle_size_bytes": max_bundle_size_bytes,
        "created_at": created_at,
    }

    # Validate manifest & on-disk portability (catches ABSOLUTE_PATH_LEAK, BUNDLE_TOO_LARGE, etc.)
    bundle_issues, bundle_stats = val_bundle.validate_bundle_data(manifest, bundle_root=project_dir)
    if bundle_issues:
        return {
            "ok": False,
            "stage": "bundle_contract_check",
            "errors": [{"code": i.code, "path": i.path, "message": i.message} for i in bundle_issues],
            "stats": bundle_stats,
        }

    manifest_bytes = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")

    output_zip.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output_zip, mode="w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        # 1. Write manifest.json with fixed timestamp & normalized Unix mode
        m_info = zipfile.ZipInfo("manifest.json", date_time=FIXED_ZIP_DATETIME)
        m_info.compress_type = zipfile.ZIP_DEFLATED
        m_info.external_attr = 0o644 << 16
        zf.writestr(m_info, manifest_bytes)

        # 2. Write every source file in deterministic sorted order
        for fpath in source_files:
            rel = fpath.relative_to(project_dir).as_posix()
            z_info = zipfile.ZipInfo(rel, date_time=FIXED_ZIP_DATETIME)
            z_info.compress_type = zipfile.ZIP_DEFLATED
            z_info.external_attr = 0o644 << 16
            zf.writestr(z_info, fpath.read_bytes())

    if output_manifest is not None:
        output_manifest.parent.mkdir(parents=True, exist_ok=True)
        output_manifest.write_bytes(manifest_bytes)

    zip_bytes = output_zip.read_bytes()
    return {
        "ok": True,
        "bundle_id": bundle_id,
        "project_id": parts_data["project_id"],
        "output_zip": str(output_zip),
        "output_manifest": str(output_manifest) if output_manifest else None,
        "zip_size_bytes": len(zip_bytes),
        "zip_sha256": _sha256_bytes(zip_bytes),
        "manifest_sha256": _sha256_bytes(manifest_bytes),
        "file_count": len(file_entries),
        "uncompressed_size_bytes": total_size,
        "deterministic_seed": deterministic_seed,
        "errors": [],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Pack a modular 3D project into a deterministic build_bundle.zip.")
    parser.add_argument("--project-dir", type=Path, required=True, help="Source project directory containing parts.json and build.py")
    parser.add_argument("--output-zip", type=Path, required=True, help="Destination path for build_bundle.zip")
    parser.add_argument("--output-manifest", type=Path, default=None, help="Optional destination path for standalone manifest.json")
    parser.add_argument("--bundle-id", type=str, required=True, help="Bundle identifier matching ^[a-z0-9][a-z0-9_-]{1,63}$")
    parser.add_argument("--parts-spec", type=str, default="parts.json", help="Relative path to parts.json inside project-dir")
    parser.add_argument("--entrypoint", type=str, default="build.py", help="Relative path to entrypoint .py inside project-dir")
    parser.add_argument("--engine-name", type=str, default="blender", choices=["blender", "cadquery", "openscad", "custom"])
    parser.add_argument("--engine-version-range", type=str, default=">=4.2,<6.0")
    parser.add_argument("--seed", type=int, default=42, help="Deterministic build seed")
    parser.add_argument("--max-size-bytes", type=int, default=10 * 1024 * 1024, help="Max uncompressed bundle size in bytes")
    parser.add_argument("--created-at", type=str, default=DEFAULT_CREATED_AT, help="ISO timestamp for manifest determinism")
    parser.add_argument("--contracts-dir", type=Path, default=None, help="Optional explicit path to contracts/ directory")
    args = parser.parse_args(argv)

    report = pack_project_bundle(
        args.project_dir,
        output_zip=args.output_zip,
        output_manifest=args.output_manifest,
        bundle_id=args.bundle_id,
        parts_spec_rel=args.parts_spec,
        entrypoint_rel=args.entrypoint,
        engine_name=args.engine_name,
        engine_version_range=args.engine_version_range,
        deterministic_seed=args.seed,
        max_bundle_size_bytes=args.max_size_bytes,
        created_at=args.created_at,
        contracts_dir=args.contracts_dir,
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
