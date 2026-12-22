"""Deterministic delivery-spec.json initializer for asset-realtime-delivery.

Computes exact source SHA256, extracts semantic section/part node IDs from
parts.json (on disk or inside build_bundle.zip), applies WebGL budget presets,
validates via validate_delivery_spec.py, and writes a ready-to-execute contract.

Pure Python 3.11+ standard library only. Zero cross-skill references.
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

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import verify_glb_budget  # noqa: E402

BUDGET_PRESETS: dict[str, dict[str, Any]] = {
    "mobile": {"max_triangles": 15000, "max_file_size_mb": 5.0, "max_draw_calls": 25, "max_texture_size": 1024},
    "desktop": {"max_triangles": 50000, "max_file_size_mb": 15.0, "max_draw_calls": 60, "max_texture_size": 2048},
    "hero": {"max_triangles": 250000, "max_file_size_mb": 40.0, "max_draw_calls": 120, "max_texture_size": 4096},
}


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _load_validator(file_path: Path) -> Any:
    spec = importlib.util.spec_from_file_location("specbuilder_init_ds_val", str(file_path))
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["specbuilder_init_ds_val"] = mod
    spec.loader.exec_module(mod)
    return mod


def _read_parts_from_bundle(bundle_zip: Path) -> dict[str, Any] | None:
    with zipfile.ZipFile(bundle_zip, "r") as zf:
        if "manifest.json" not in zf.namelist():
            return None
        manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
        parts_rel = manifest.get("parts_spec_path", "parts.json")
        if parts_rel not in zf.namelist():
            return None
        return json.loads(zf.read(parts_rel).decode("utf-8"))


def init_delivery_spec(
    *,
    source_path: Path,
    output_spec_file: Path,
    delivery_id: str,
    parts_spec_file: Path | None = None,
    workspace_root: Path | None = None,
    target: str = "threejs_glb",
    preset: str = "desktop",
    max_triangles: int | None = None,
    preserve_section_nodes: bool = True,
    preserve_part_nodes: bool = True,
    with_lods: bool = False,
    output_glb_rel: str = "out/model.glb",
    contracts_dir: Path | None = None,
) -> dict[str, Any]:
    src_resolved = source_path.resolve()
    if not src_resolved.is_file():
        return {"ok": False, "errors": [{"code": "SOURCE_NOT_FOUND", "path": str(source_path), "message": "Source file not found"}]}

    out_resolved = output_spec_file.resolve()
    base_root = (workspace_root or out_resolved.parent).resolve()

    try:
        src_rel = src_resolved.relative_to(base_root).as_posix()
    except ValueError:
        return {
            "ok": False,
            "errors": [
                {
                    "code": "SOURCE_OUTSIDE_WORKSPACE",
                    "path": str(source_path),
                    "message": f"source must reside inside workspace_root ({base_root}) for safe relative paths.",
                }
            ],
        }

    src_type = "build_bundle" if src_resolved.suffix.lower() == ".zip" else "blend_file"
    parts_data: dict[str, Any] | None = None
    parts_rel = "parts.json"

    if parts_spec_file is not None:
        pf_resolved = parts_spec_file.resolve()
        if not pf_resolved.is_file():
            return {"ok": False, "errors": [{"code": "PARTS_SPEC_NOT_FOUND", "path": str(parts_spec_file), "message": "parts.json not found"}]}
        try:
            parts_rel = pf_resolved.relative_to(base_root).as_posix()
        except ValueError:
            return {
                "ok": False,
                "errors": [
                    {
                        "code": "PARTS_OUTSIDE_WORKSPACE",
                        "path": str(parts_spec_file),
                        "message": f"parts.json must reside inside workspace_root ({base_root})",
                    }
                ],
            }
        parts_data = json.loads(pf_resolved.read_text(encoding="utf-8"))
    elif src_type == "build_bundle":
        parts_data = _read_parts_from_bundle(src_resolved)

    required_nodes: list[str] = []
    if parts_data is not None:
        if preserve_section_nodes:
            required_nodes.extend(sec["id"] for sec in parts_data.get("sections", []))
        if preserve_part_nodes:
            for sec in parts_data.get("sections", []):
                required_nodes.extend(part["id"] for part in sec.get("parts", []))

    budgets = dict(BUDGET_PRESETS[preset])
    if max_triangles is not None:
        budgets["max_triangles"] = int(max_triangles)

    spec_data: dict[str, Any] = {
        "schema_version": "1.0.0",
        "delivery_id": delivery_id,
        "source_ref": {
            "type": src_type,
            "path": src_rel,
            "sha256": _sha256_file(src_resolved),
        },
        "parts_spec_path": parts_rel,
        "target": target,
        "budgets": budgets,
        "semantic_tree": {
            "preserve_section_nodes": preserve_section_nodes,
            "preserve_part_nodes": preserve_part_nodes,
            "required_node_ids": required_nodes,
        },
        "output_path": output_glb_rel,
    }

    if with_lods:
        mt = int(budgets["max_triangles"])
        spec_data["lod_levels"] = [
            {"level": 0, "ratio": 1.0, "max_triangles": mt},
            {"level": 1, "ratio": 0.5, "max_triangles": max(100, int(mt * 0.55))},
        ]

    cdir = verify_glb_budget.find_contracts_dir(contracts_dir)
    val_mod = _load_validator(cdir / "validators" / "validate_delivery_spec.py")
    issues, stats = val_mod.validate_delivery_spec_data(spec_data, parts_data=parts_data)
    if issues:
        return {
            "ok": False,
            "errors": [{"code": i.code, "path": i.path, "message": i.message} for i in issues],
        }

    out_resolved.parent.mkdir(parents=True, exist_ok=True)
    out_resolved.write_text(json.dumps(spec_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    return {
        "ok": True,
        "output_spec_file": str(out_resolved),
        "delivery_id": delivery_id,
        "target": target,
        "preset": preset,
        "source_sha256": spec_data["source_ref"]["sha256"],
        "required_node_count": len(required_nodes),
        "stats": stats,
        "errors": [],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Initialize a validated delivery-spec.json from a build_bundle.zip or .blend.")
    parser.add_argument("--source", type=Path, required=True, help="Path to build_bundle.zip or .blend inside workspace")
    parser.add_argument("--output", type=Path, required=True, help="Destination path for delivery-spec.json")
    parser.add_argument("--delivery-id", type=str, required=True)
    parser.add_argument("--parts-spec", type=Path, default=None, help="Optional path to parts.json inside workspace")
    parser.add_argument("--workspace-root", type=Path, default=None)
    parser.add_argument("--target", type=str, default="threejs_glb", choices=["threejs_glb", "unity_fbx", "unreal_fbx", "usdz"])
    parser.add_argument("--preset", type=str, default="desktop", choices=sorted(BUDGET_PRESETS.keys()))
    parser.add_argument("--max-triangles", type=int, default=None)
    parser.add_argument("--no-part-nodes", action="store_true", help="Set preserve_part_nodes=false (merge by section)")
    parser.add_argument("--with-lods", action="store_true", help="Include LOD0/LOD1 entries")
    parser.add_argument("--output-glb", type=str, default="out/model.glb")
    parser.add_argument("--contracts-dir", type=Path, default=None)
    args = parser.parse_args(argv)

    rep = init_delivery_spec(
        source_path=args.source,
        output_spec_file=args.output,
        delivery_id=args.delivery_id,
        parts_spec_file=args.parts_spec,
        workspace_root=args.workspace_root,
        target=args.target,
        preset=args.preset,
        max_triangles=args.max_triangles,
        preserve_part_nodes=not args.no_part_nodes,
        with_lods=args.with_lods,
        output_glb_rel=args.output_glb,
        contracts_dir=args.contracts_dir,
    )
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
