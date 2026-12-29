"""Deterministic render-job.json initializer for SpecBuilder-3D-Agent compute-render.

Computes exact bundle SHA256, applies quality presets, enforces mandatory
safety gates (`auto_teardown: true`), validates via validate_render_job.py,
and writes a ready-to-execute render-job.json contract.

Pure Python 3.11+ standard library only. Zero cross-skill references.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import shard_planner  # noqa: E402

QUALITY_PRESETS: dict[str, dict[str, Any]] = {
    "smoke": {"renderer": "cycles", "width": 320, "height": 180, "samples": 8, "output_format": "PNG"},
    "draft": {"renderer": "cycles", "width": 960, "height": 540, "samples": 32, "output_format": "PNG"},
    "review": {"renderer": "cycles", "width": 1280, "height": 720, "samples": 64, "output_format": "PNG"},
    "final": {"renderer": "cycles", "width": 1920, "height": 1080, "samples": 128, "output_format": "PNG"},
}


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _load_validator(file_path: Path) -> Any:
    spec = importlib.util.spec_from_file_location("specbuilder_init_rj_val", str(file_path))
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["specbuilder_init_rj_val"] = mod
    spec.loader.exec_module(mod)
    return mod


def init_render_job(
    *,
    bundle_zip: Path,
    output_job_file: Path,
    job_id: str,
    workspace_root: Path | None = None,
    adapter: str = "local",
    preset: str = "smoke",
    frame_start: int = 1,
    frame_end: int = 4,
    frame_step: int = 1,
    max_workers: int = 2,
    output_dir: str = "frames",
    budget_currency: str | None = None,
    budget_cap: float | None = None,
    max_wall_time_minutes: int = 30,
    retry_limit: int = 1,
    contracts_dir: Path | None = None,
) -> dict[str, Any]:
    bundle_resolved = bundle_zip.resolve()
    if not bundle_resolved.is_file():
        return {"ok": False, "errors": [{"code": "BUNDLE_NOT_FOUND", "path": str(bundle_zip), "message": "Bundle zip not found"}]}

    out_resolved = output_job_file.resolve()
    if workspace_root is not None:
        base_root = workspace_root.resolve()
    else:
        base_root = out_resolved.parent
        try:
            bundle_resolved.relative_to(base_root)
        except ValueError:
            try:
                common = Path(os.path.commonpath([str(bundle_resolved), str(out_resolved)])).resolve()
                base_root = common if common.is_dir() else common.parent
            except ValueError:
                base_root = out_resolved.parent
    try:
        bundle_rel = bundle_resolved.relative_to(base_root).as_posix()
    except ValueError:
        return {
            "ok": False,
            "errors": [
                {
                    "code": "BUNDLE_OUTSIDE_WORKSPACE",
                    "path": str(bundle_zip),
                    "message": f"bundle_zip must reside inside workspace_root ({base_root}) so render-job.json stores a safe relative path.",
                }
            ],
        }

    cfg = dict(QUALITY_PRESETS[preset])
    cfg.update({"frame_start": frame_start, "frame_end": frame_end, "frame_step": frame_step})

    strategy = "single_node" if max_workers == 1 else "frame_range"
    eff_currency = budget_currency or ("NONE" if adapter == "local" else "USD")
    eff_cap = budget_cap if budget_cap is not None else (0.0 if adapter == "local" else 10.0)

    job_data: dict[str, Any] = {
        "schema_version": "1.0.0",
        "job_id": job_id,
        "bundle_ref": {
            "path": bundle_rel,
            "sha256": _sha256_file(bundle_resolved),
        },
        "adapter": adapter,
        "render_config": cfg,
        "sharding": {
            "strategy": strategy,
            "max_workers": max_workers,
        },
        "safety": {
            "budget_currency": eff_currency,
            "budget_cap": eff_cap,
            "max_wall_time_minutes": max_wall_time_minutes,
            "auto_teardown": True,
            "retry_limit": retry_limit,
        },
        "output_dir": output_dir,
    }

    cdir = shard_planner.find_contracts_dir(contracts_dir)
    val_mod = _load_validator(cdir / "validators" / "validate_render_job.py")
    issues, stats = val_mod.validate_render_job_data(job_data)
    if issues:
        return {
            "ok": False,
            "errors": [{"code": i.code, "path": i.path, "message": i.message} for i in issues],
        }

    out_resolved.parent.mkdir(parents=True, exist_ok=True)
    out_resolved.write_text(json.dumps(job_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    return {
        "ok": True,
        "output_job_file": str(out_resolved),
        "workspace_root": str(base_root),
        "job_id": job_id,
        "adapter": adapter,
        "preset": preset,
        "bundle_sha256": job_data["bundle_ref"]["sha256"],
        "stats": stats,
        "errors": [],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Initialize a validated render-job.json from a build_bundle.zip.")
    parser.add_argument("--bundle-zip", type=Path, required=True, help="Path to build_bundle.zip inside workspace")
    parser.add_argument("--output", type=Path, required=True, help="Destination path for render-job.json")
    parser.add_argument("--job-id", type=str, required=True)
    parser.add_argument("--workspace-root", type=Path, default=None)
    parser.add_argument("--adapter", type=str, default="local", choices=["local", "higgsfield", "modal", "runpod", "flamenco", "custom"])
    parser.add_argument("--preset", type=str, default="smoke", choices=sorted(QUALITY_PRESETS.keys()))
    parser.add_argument("--frame-start", type=int, default=1)
    parser.add_argument("--frame-end", type=int, default=4)
    parser.add_argument("--frame-step", type=int, default=1)
    parser.add_argument("--max-workers", type=int, default=2)
    parser.add_argument("--output-dir", type=str, default="frames")
    parser.add_argument("--budget-currency", type=str, default=None, choices=["NONE", "USD", "CREDITS"])
    parser.add_argument("--budget-cap", type=float, default=None)
    parser.add_argument("--max-wall-time-minutes", type=int, default=30)
    parser.add_argument("--retry-limit", type=int, default=1)
    parser.add_argument("--contracts-dir", type=Path, default=None)
    args = parser.parse_args(argv)

    rep = init_render_job(
        bundle_zip=args.bundle_zip,
        output_job_file=args.output,
        job_id=args.job_id,
        workspace_root=args.workspace_root,
        adapter=args.adapter,
        preset=args.preset,
        frame_start=args.frame_start,
        frame_end=args.frame_end,
        frame_step=args.frame_step,
        max_workers=args.max_workers,
        output_dir=args.output_dir,
        budget_currency=args.budget_currency,
        budget_cap=args.budget_cap,
        max_wall_time_minutes=args.max_wall_time_minutes,
        retry_limit=args.retry_limit,
        contracts_dir=args.contracts_dir,
    )
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
