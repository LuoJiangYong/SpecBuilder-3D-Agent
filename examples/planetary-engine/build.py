"""Deterministic assembly entrypoint for Sulawesi 03 Equatorial Torque Engine.

Supports both:
1. Direct invocation from L2 geometry check / downstream scripts via:
   `build_scene(parts_spec, seed=42, detail_tier="standard", shot_mode=False, frame=72, include_plume=True)`
2. Standalone headless Blender CLI execution:
   `blender --background --factory-startup --python-exit-code 1 --python build.py -- --parts parts.json --seed 42 [--detail-tier hero] [--shot-mode] [--frame 72]`
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

import bpy  # type: ignore

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import kit  # noqa: E402


def _load_section_module(section_id: str, script_rel: str) -> Any:
    script_path = PROJECT_ROOT / script_rel
    spec = importlib.util.spec_from_file_location(f"pe_section_{section_id}", str(script_path))
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load section script: {script_rel}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def build_scene(
    parts_spec: dict[str, Any],
    seed: int = 42,
    *,
    detail_tier: str = "standard",
    shot_mode: bool = False,
    frame: int = 72,
    include_plume: bool = True,
) -> dict[str, Any]:
    """Deterministically build all 4 sections (26 parts) defined in parts_spec."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0 if parts_spec.get("units", "meters") == "meters" else 0.001

    kit.apply_contract_parameters(parts_spec)
    detail = kit.get_detail_profile(detail_tier)
    if shot_mode:
        shot_spec = kit.load_shot_spec()
        detail["shot_mode"] = True
        detail["frame"] = int(frame)
        detail["plasma_intensity"] = kit.curve_value(shot_spec, "plasma_intensity", frame, default=1.0)
        detail["deflector_deg"] = kit.curve_value(shot_spec, "deflector_deg", frame, default=0.0)
        detail["crane_slew_deg"] = kit.curve_value(shot_spec, "crane_slew_deg", frame, default=0.0)
    else:
        detail["shot_mode"] = False
        detail["plasma_intensity"] = 0.0
        detail["deflector_deg"] = 0.0
        detail["crane_slew_deg"] = 0.0

    materials = kit.build_materials(parts_spec)
    interfaces = {iface["id"]: iface for iface in parts_spec.get("interfaces", [])}
    built_parts: list[str] = []

    for section in sorted(parts_spec.get("sections", []), key=lambda s: s["id"]):
        sid = section["id"]
        if not (PROJECT_ROOT / section["script_file"]).is_file():
            continue
        coll = kit.ensure_collection(sid)
        mod = _load_section_module(sid, section["script_file"])
        objs = mod.build_section(
            section=section,
            collection=coll,
            materials=materials,
            interfaces=interfaces,
            seed=seed,
            detail=detail,
        )
        built_parts.extend(ob.name for ob in objs)

    staging_objs: list[str] = []
    if shot_mode:
        staging_objs = [
            ob.name for ob in kit.build_shot_staging(frame=frame, detail=detail, include_plume=include_plume)
        ]

    return {
        "project_id": parts_spec.get("project_id", ""),
        "domain_profile": parts_spec.get("domain_profile", "heavy_machinery"),
        "seed": seed,
        "detail_tier": detail_tier,
        "shot_mode": shot_mode,
        "frame": frame,
        "sections_built": len(parts_spec.get("sections", [])),
        "parts_built": built_parts,
        "staging_objects": staging_objs,
    }


def main(argv: list[str] | None = None) -> int:
    raw = list(sys.argv[1:]) if argv is None else list(argv)
    if "--" in raw:
        raw = raw[raw.index("--") + 1 :]

    parser = argparse.ArgumentParser(description="Build Sulawesi 03 Planetary Engine in headless Blender.")
    parser.add_argument("--parts", type=str, default="parts.json")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--detail-tier", type=str, default="standard", choices=["standard", "hero"])
    parser.add_argument("--shot-mode", action="store_true", help="Mount permafrost tundra & heavy-ion plasma beam")
    parser.add_argument("--no-plume", action="store_true", help="Omit volumetric plasma beam")
    parser.add_argument("--frame", type=int, default=72)
    parser.add_argument("--save-blend", type=str, default="")
    args = parser.parse_args(raw)

    parts_path = Path(args.parts)
    if not parts_path.is_absolute():
        parts_path = PROJECT_ROOT / parts_path
    parts_spec = json.loads(parts_path.read_text(encoding="utf-8"))
    summary = build_scene(
        parts_spec,
        seed=args.seed,
        detail_tier=args.detail_tier,
        shot_mode=args.shot_mode,
        frame=args.frame,
        include_plume=not args.no_plume,
    )

    if args.save_blend:
        out_path = Path(args.save_blend)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(out_path))
        summary["saved_blend"] = str(out_path)

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
