"""Deterministic frame shard planner for SpecBuilder-3D-Agent compute-render.

Validates render-job.json against contracts/schemas/render-job.schema.json and
splits the requested frame range into balanced contiguous shards, with optional
--skip-existing support for idempotent resume.

Pure Python 3.11+ standard library only.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

FORMAT_EXT_MAP = {
    "PNG": ".png",
    "OPEN_EXR": ".exr",
    "JPEG": ".jpg",
}


def find_contracts_dir(explicit: Path | None = None) -> Path:
    if explicit is not None:
        return explicit.resolve()
    cur = Path(__file__).resolve()
    for parent in [cur.parent, *cur.parents]:
        cand = parent / "contracts"
        if (cand / "validators" / "validate_render_job.py").is_file():
            return cand
    raise FileNotFoundError("Could not locate contracts/validators directory; pass --contracts-dir explicitly.")


def _load_validator(name: str, file_path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, str(file_path))
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Failed to load validator module: {file_path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def frame_filename(frame: int, output_format: str) -> str:
    ext = FORMAT_EXT_MAP.get(output_format, ".png")
    return f"frame_{frame:04d}{ext}"


def expand_frames(render_config: dict[str, Any]) -> list[int]:
    fs = int(render_config["frame_start"])
    fe = int(render_config["frame_end"])
    fstep = int(render_config["frame_step"])
    return list(range(fs, fe + 1, fstep))


def plan_shards(
    job_data: dict[str, Any],
    *,
    skip_existing_dir: Path | None = None,
    contracts_dir: Path | None = None,
) -> dict[str, Any]:
    """Validate render-job data and produce deterministic balanced frame shards."""
    cdir = find_contracts_dir(contracts_dir)
    val_mod = _load_validator("specbuilder_validate_render_job", cdir / "validators" / "validate_render_job.py")
    issues, _ = val_mod.validate_render_job_data(job_data)
    if issues:
        return {
            "ok": False,
            "stage": "render_job_contract_check",
            "errors": [{"code": i.code, "path": i.path, "message": i.message} for i in issues],
            "shards": [],
        }

    rc = job_data["render_config"]
    sharding = job_data["sharding"]
    out_fmt = rc["output_format"]
    all_frames = expand_frames(rc)

    skipped_frames: list[int] = []
    pending_frames: list[int] = []
    if skip_existing_dir is not None and skip_existing_dir.is_dir():
        for f in all_frames:
            fpath = skip_existing_dir / frame_filename(f, out_fmt)
            if fpath.is_file() and fpath.stat().st_size > 0:
                skipped_frames.append(f)
            else:
                pending_frames.append(f)
    else:
        pending_frames = list(all_frames)

    strategy = sharding["strategy"]
    max_workers = int(sharding["max_workers"])

    shards: list[dict[str, Any]] = []
    if pending_frames:
        if strategy == "single_node":
            worker_count = 1
        else:
            worker_count = min(max_workers, len(pending_frames))

        base_size, rem = divmod(len(pending_frames), worker_count)
        cursor = 0
        for idx in range(worker_count):
            take = base_size + (1 if idx < rem else 0)
            chunk = pending_frames[cursor : cursor + take]
            cursor += take
            shards.append(
                {
                    "shard_id": f"shard_{idx:02d}",
                    "worker_index": idx,
                    "frames": chunk,
                    "frame_count": len(chunk),
                    "expected_files": [frame_filename(f, out_fmt) for f in chunk],
                }
            )

    return {
        "ok": True,
        "errors": [],
        "job_id": job_data["job_id"],
        "adapter": job_data["adapter"],
        "strategy": strategy,
        "max_workers": max_workers,
        "output_format": out_fmt,
        "total_frames": len(all_frames),
        "all_frames": all_frames,
        "skipped_frames": skipped_frames,
        "pending_frames": pending_frames,
        "shard_count": len(shards),
        "shards": shards,
        "safety": job_data["safety"],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Plan deterministic frame shards for a render-job.json contract.")
    parser.add_argument("job_file", type=Path, help="Path to render-job.json")
    parser.add_argument("--skip-existing", type=Path, default=None, help="Optional output directory to skip already rendered frames")
    parser.add_argument("--contracts-dir", type=Path, default=None, help="Optional explicit path to contracts/ directory")
    args = parser.parse_args(argv)

    if not args.job_file.is_file():
        print(json.dumps({"ok": False, "errors": [{"code": "FILE_NOT_FOUND", "path": str(args.job_file), "message": "render-job.json not found"}]}, indent=2))
        return 1

    job_data = json.loads(args.job_file.read_text(encoding="utf-8"))
    report = plan_shards(job_data, skip_existing_dir=args.skip_existing, contracts_dir=args.contracts_dir)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
