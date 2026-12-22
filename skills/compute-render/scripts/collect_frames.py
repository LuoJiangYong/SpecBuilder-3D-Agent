"""Frame completeness, integrity, and resolution verifier for compute-render.

Verifies every expected frame from render-job.json exists in output_dir,
is non-empty, passes format magic-header checks (and PNG IHDR width/height
verification), and produces a traceable SHA256 frames manifest.

Pure Python 3.11+ standard library only.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import struct
import sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import shard_planner  # noqa: E402

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
JPEG_SIGNATURE = b"\xff\xd8\xff"
EXR_SIGNATURE = b"\x76\x2f\x31\x01"


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _load_validator(name: str, file_path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, str(file_path))
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Failed to load validator: {file_path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def inspect_image_header(path: Path, output_format: str) -> tuple[bool, tuple[int, int] | None, str | None]:
    """Verify magic header bytes and extract (width, height) when PNG."""
    with path.open("rb") as f:
        header = f.read(32)

    if output_format == "PNG":
        if len(header) < 24 or not header.startswith(PNG_SIGNATURE) or header[12:16] != b"IHDR":
            return False, None, "Invalid PNG signature or missing IHDR chunk"
        width, height = struct.unpack(">II", header[16:24])
        return True, (int(width), int(height)), None

    if output_format == "JPEG":
        if len(header) < 3 or not header.startswith(JPEG_SIGNATURE):
            return False, None, "Invalid JPEG magic header"
        return True, None, None

    if output_format == "OPEN_EXR":
        if len(header) < 4 or not header.startswith(EXR_SIGNATURE):
            return False, None, "Invalid OpenEXR magic header"
        return True, None, None

    return False, None, f"Unsupported output_format: {output_format}"


def collect_and_verify_frames(
    job_file: Path,
    *,
    workspace_root: Path | None = None,
    min_bytes: int = 32,
    output_manifest: Path | None = None,
    contracts_dir: Path | None = None,
) -> dict[str, Any]:
    """Verify rendered frame completeness, headers, dimensions, and SHA256 hashes."""
    job_file = job_file.resolve()
    if not job_file.is_file():
        return {"ok": False, "errors": [{"code": "JOB_FILE_NOT_FOUND", "path": str(job_file), "message": "render-job.json not found"}]}

    job_data = json.loads(job_file.read_text(encoding="utf-8"))
    cdir = shard_planner.find_contracts_dir(contracts_dir)
    val_job = _load_validator("specbuilder_cf_validate_render_job", cdir / "validators" / "validate_render_job.py")
    job_issues, _ = val_job.validate_render_job_data(job_data)
    if job_issues:
        return {
            "ok": False,
            "stage": "render_job_contract_check",
            "errors": [{"code": i.code, "path": i.path, "message": i.message} for i in job_issues],
        }

    base_root = (workspace_root or job_file.parent).resolve()
    out_dir = (base_root / job_data["output_dir"]).resolve()
    rc = job_data["render_config"]
    out_fmt = rc["output_format"]
    exp_w, exp_h = int(rc["width"]), int(rc["height"])
    expected_frames = shard_planner.expand_frames(rc)

    missing_frames: list[int] = []
    corrupt_frames: list[dict[str, Any]] = []
    resolution_mismatches: list[dict[str, Any]] = []
    verified_frames: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []

    for f in expected_frames:
        fname = shard_planner.frame_filename(f, out_fmt)
        fpath = out_dir / fname
        if not fpath.is_file():
            missing_frames.append(f)
            continue

        size = fpath.stat().st_size
        if size < min_bytes:
            corrupt_frames.append({"frame": f, "file": fname, "reason": f"File size ({size} bytes) below minimum ({min_bytes})"})
            continue

        hdr_ok, dims, hdr_err = inspect_image_header(fpath, out_fmt)
        if not hdr_ok:
            corrupt_frames.append({"frame": f, "file": fname, "reason": hdr_err or "Corrupt header"})
            continue

        if dims is not None and dims != (exp_w, exp_h):
            resolution_mismatches.append(
                {
                    "frame": f,
                    "file": fname,
                    "actual": list(dims),
                    "expected": [exp_w, exp_h],
                }
            )
            continue

        verified_frames.append(
            {
                "frame": f,
                "file": fname,
                "size_bytes": size,
                "dimensions": list(dims) if dims is not None else [exp_w, exp_h],
                "sha256": _sha256_file(fpath),
            }
        )

    if missing_frames:
        errors.append(
            {
                "code": "MISSING_FRAMES",
                "frames": missing_frames,
                "message": f"Missing {len(missing_frames)} expected frame(s): {missing_frames}",
            }
        )
    if corrupt_frames:
        errors.append(
            {
                "code": "CORRUPT_FRAME",
                "details": corrupt_frames,
                "message": f"Detected {len(corrupt_frames)} corrupt or empty frame(s)",
            }
        )
    if resolution_mismatches:
        errors.append(
            {
                "code": "RESOLUTION_MISMATCH",
                "details": resolution_mismatches,
                "message": f"Detected {len(resolution_mismatches)} frame(s) not matching {exp_w}x{exp_h}",
            }
        )

    report = {
        "ok": len(errors) == 0,
        "job_id": job_data["job_id"],
        "output_dir": str(out_dir),
        "output_format": out_fmt,
        "expected_resolution": [exp_w, exp_h],
        "stats": {
            "expected_count": len(expected_frames),
            "verified_count": len(verified_frames),
            "missing_count": len(missing_frames),
            "corrupt_count": len(corrupt_frames),
            "resolution_mismatch_count": len(resolution_mismatches),
            "total_bytes": sum(v["size_bytes"] for v in verified_frames),
        },
        "missing_frames": missing_frames,
        "corrupt_frames": corrupt_frames,
        "resolution_mismatches": resolution_mismatches,
        "frames": verified_frames,
        "errors": errors,
    }

    if output_manifest is not None and report["ok"]:
        output_manifest.parent.mkdir(parents=True, exist_ok=True)
        output_manifest.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify completeness, integrity, and resolution of rendered frames.")
    parser.add_argument("job_file", type=Path, help="Path to render-job.json")
    parser.add_argument("--workspace-root", type=Path, default=None, help="Base directory for resolving output_dir")
    parser.add_argument("--min-bytes", type=int, default=32, help="Minimum valid file size in bytes")
    parser.add_argument("--output-manifest", type=Path, default=None, help="Optional JSON manifest output path")
    parser.add_argument("--contracts-dir", type=Path, default=None, help="Optional explicit contracts/ directory")
    args = parser.parse_args(argv)

    report = collect_and_verify_frames(
        args.job_file,
        workspace_root=args.workspace_root,
        min_bytes=args.min_bytes,
        output_manifest=args.output_manifest,
        contracts_dir=args.contracts_dir,
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
