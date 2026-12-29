"""Parametric Build123d / OpenCASCADE B-Rep generator for examples/cantilever-bracket-brep.

Reads named parameters strictly from `parts.json` v1.2 (`beam_length_mm`, `beam_width_mm`,
`beam_thickness_mm`, `flange_thickness_mm`, `flange_height_mm`) and exports watertight
`.STEP` (AP214) and `.STL` into the caller-specified output directory.

Run using the isolated Build123d/OCP Python venv.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any


def _param_dict(parts_spec: dict[str, Any]) -> dict[str, float]:
    return {
        p["id"]: float(p["value"])
        for p in parts_spec.get("parameters", [])
        if isinstance(p, dict) and "id" in p and isinstance(p.get("value"), (int, float))
    }


def build_brep(parts_spec: dict[str, Any], output_dir: Path, seed: int = 42) -> dict[str, Any]:
    from build123d import Align, Box, BuildPart, Locations, export_step, export_stl  # type: ignore

    _ = seed
    params = _param_dict(parts_spec)
    beam_len = params.get("beam_length_mm", 100.0)
    beam_w = params.get("beam_width_mm", 30.0)
    beam_t = params.get("beam_thickness_mm", 4.0)
    flange_t = params.get("flange_thickness_mm", 10.0)
    flange_h = params.get("flange_height_mm", 45.0)

    # Monolithic L-bracket fused cleanly in OpenCASCADE B-Rep:
    # - Vertical mounting flange: X in [0, flange_t], Y in [-beam_w/2, beam_w/2], Z in [0, flange_h]
    # - Horizontal cantilever arm: X in [0, flange_t + beam_len], Y in [-beam_w/2, beam_w/2], Z in [0, beam_t]
    with BuildPart() as bp:
        with Locations((flange_t * 0.5, 0.0, flange_h * 0.5)):
            Box(flange_t, beam_w, flange_h, align=(Align.CENTER, Align.CENTER, Align.CENTER))
        total_len = flange_t + beam_len
        with Locations((total_len * 0.5, 0.0, beam_t * 0.5)):
            Box(total_len, beam_w, beam_t, align=(Align.CENTER, Align.CENTER, Align.CENTER))

    solid = bp.part
    output_dir = output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    step_path = output_dir / "cantilever_bracket.step"
    stl_path = output_dir / "cantilever_bracket.stl"
    export_step(solid, str(step_path))
    export_stl(solid, str(stl_path), tolerance=0.05, angular_tolerance=0.1)

    bb = solid.bounding_box()
    return {
        "ok": True,
        "project_id": parts_spec.get("project_id", "cantilever_bracket_brep"),
        "parameters_used": {
            "beam_length_mm": beam_len,
            "beam_width_mm": beam_w,
            "beam_thickness_mm": beam_t,
            "flange_thickness_mm": flange_t,
            "flange_height_mm": flange_h,
        },
        "step_path": str(step_path),
        "stl_path": str(stl_path),
        "step_sha256": hashlib.sha256(step_path.read_bytes()).hexdigest(),
        "volume_mm3": round(float(solid.volume), 4),
        "bbox_min_mm": [round(float(bb.min.X), 4), round(float(bb.min.Y), 4), round(float(bb.min.Z), 4)],
        "bbox_max_mm": [round(float(bb.max.X), 4), round(float(bb.max.Y), 4), round(float(bb.max.Z), 4)],
        "is_valid": bool(solid.is_valid),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build parametric cantilever bracket B-Rep (.STEP + .STL).")
    parser.add_argument("--parts", type=Path, default=Path(__file__).resolve().parent / "parts.json")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args(argv)

    parts_spec = json.loads(args.parts.read_text(encoding="utf-8"))
    rep = build_brep(parts_spec, output_dir=args.output_dir, seed=args.seed)
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
