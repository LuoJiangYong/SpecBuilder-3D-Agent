"""Deterministic assembly entrypoint for examples/jet-engine.

Supports both:
1. Direct invocation from L2 check / downstream scripts via `build_scene(parts_spec, seed=42)`.
2. Standalone headless Blender CLI execution:
   `blender --background --factory-startup --python-exit-code 1 --python build.py -- --parts parts.json --seed 42`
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
    spec = importlib.util.spec_from_file_location(f"jet_section_{section_id}", str(script_path))
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load section script: {script_rel}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def build_scene(parts_spec: dict[str, Any], seed: int = 42) -> dict[str, Any]:
    """Deterministically build all sections defined in parts_spec into the active Blender scene."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0 if parts_spec.get("units", "meters") == "meters" else 0.001

    materials = kit.build_materials(parts_spec)
    interfaces = {iface["id"]: iface for iface in parts_spec.get("interfaces", [])}
    built_parts: list[str] = []

    for section in sorted(parts_spec.get("sections", []), key=lambda s: s["id"]):
        sid = section["id"]
        coll = kit.ensure_collection(sid)
        mod = _load_section_module(sid, section["script_file"])
        objs = mod.build_section(
            section=section,
            collection=coll,
            materials=materials,
            interfaces=interfaces,
            seed=seed,
        )
        built_parts.extend(ob.name for ob in objs)

    return {
        "project_id": parts_spec.get("project_id", ""),
        "seed": seed,
        "sections_built": len(parts_spec.get("sections", [])),
        "parts_built": built_parts,
    }


def main(argv: list[str] | None = None) -> int:
    raw = list(sys.argv[1:]) if argv is None else list(argv)
    if "--" in raw:
        raw = raw[raw.index("--") + 1 :]

    parser = argparse.ArgumentParser(description="Build jet-engine prototype scene in headless Blender.")
    parser.add_argument("--parts", type=str, default="parts.json", help="Relative path to parts.json")
    parser.add_argument("--seed", type=int, default=42, help="Deterministic build seed")
    parser.add_argument("--save-blend", type=str, default="", help="Optional .blend output path")
    args = parser.parse_args(raw)

    parts_path = Path(args.parts)
    if not parts_path.is_absolute():
        parts_path = PROJECT_ROOT / parts_path
    parts_spec = json.loads(parts_path.read_text(encoding="utf-8"))
    summary = build_scene(parts_spec, seed=args.seed)

    if args.save_blend:
        out_path = Path(args.save_blend)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(out_path))
        summary["saved_blend"] = str(out_path)

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
