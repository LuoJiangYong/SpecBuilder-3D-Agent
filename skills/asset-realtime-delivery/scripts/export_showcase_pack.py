"""Generic contract-driven Three.js / WB-1 Workbench Showcase Pack exporter (Skill 3).

Consumes ONLY contract artifacts (`build_bundle.zip` or `.blend`, `parts.json`, optional
2D SVG drawings, and optional `engineering-review.json` / `simulation-result.json`):
  1. Runs `init_delivery_spec.py` (with automatic draw-call estimation & optional headroom).
  2. Runs `blender_export_glb.py` (headless Blender semantic-preserving GLB export).
  3. Runs `verify_glb_budget.py` (budgets, semantic tree & non-zero pivot verification).
  4. Packages `models/`, `contracts/`, `drawings/`, `reviews/` and `showcase_manifest.json`
     for zero-config consumption by the Three.js Interactive Engineering Workbench.

Pure Python 3.11+ stdlib only. Zero cross-skill references.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import blender_export_glb  # noqa: E402
import init_delivery_spec  # noqa: E402
import verify_glb_budget  # noqa: E402


def export_showcase_pack(
    *,
    assets: list[dict[str, Any]],
    output_dir: Path,
    workspace_root: Path | None = None,
    preset: str = "desktop",
    auto_draw_call_headroom: bool = True,
    dry_run: bool = False,
    blender_bin: str | None = None,
    contracts_dir: Path | None = None,
) -> dict[str, Any]:
    """Build & verify a multi-asset showcase directory + showcase_manifest.json."""
    out_dir = output_dir.resolve()
    models_dir = out_dir / "models"
    contracts_out = out_dir / "contracts"
    drawings_out = out_dir / "drawings"
    reviews_out = out_dir / "reviews"
    specs_out = out_dir / "specs"
    for d in (models_dir, contracts_out, drawings_out, reviews_out, specs_out):
        d.mkdir(parents=True, exist_ok=True)

    exported_entries: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []

    for item in assets:
        aid = str(item["asset_id"])
        src_path = Path(item["source_path"]).resolve()
        parts_path = Path(item["parts_spec_path"]).resolve() if item.get("parts_spec_path") else None
        asset_preset = str(item.get("preset", preset))
        max_tris = item.get("max_triangles")

        spec_file = specs_out / f"{aid}_delivery_spec.json"
        glb_rel = f"models/{aid}.glb"

        # Stage lightweight contract/bundle into out_dir when source/parts span different OS drives (e.g. C: vs D:)
        staged_parts_path: Path | None = None
        if parts_path and parts_path.is_file():
            staged_parts_path = contracts_out / f"{aid}_parts.json"
            shutil.copy2(parts_path, staged_parts_path)

        effective_src = src_path
        effective_ws = workspace_root
        if effective_ws is None:
            try:
                effective_src.relative_to(out_dir)
                effective_ws = out_dir
            except ValueError:
                staged_src = specs_out / f"{aid}{src_path.suffix}"
                shutil.copy2(src_path, staged_src)
                effective_src = staged_src
                effective_ws = out_dir

        init_rep = init_delivery_spec.init_delivery_spec(
            source_path=effective_src,
            output_spec_file=spec_file,
            delivery_id=f"showcase_{aid}",
            parts_spec_file=staged_parts_path if staged_parts_path else parts_path,
            workspace_root=effective_ws,
            target="threejs_glb",
            preset=asset_preset,
            max_triangles=int(max_tris) if max_tris is not None else None,
            auto_draw_call_headroom=auto_draw_call_headroom,
            output_glb_rel=glb_rel,
            contracts_dir=contracts_dir,
        )
        if not init_rep["ok"]:
            errors.extend(init_rep["errors"])
            continue

        resolved_ws = Path(init_rep["workspace_root"]).resolve()
        # Adjust output_path in spec so GLB writes into out_dir/models/<aid>.glb relative to resolved_ws
        spec_data = json.loads(spec_file.read_text(encoding="utf-8"))
        target_glb_abs = (models_dir / f"{aid}.glb").resolve()
        try:
            spec_data["output_path"] = target_glb_abs.relative_to(resolved_ws).as_posix()
        except ValueError:
            # If output_dir is outside resolved_ws, export relative to out_dir with copied source/parts
            spec_data["output_path"] = glb_rel
        spec_file.write_text(json.dumps(spec_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        exp_rep = blender_export_glb.export_glb(
            spec_file,
            workspace_root=resolved_ws,
            blender_bin=blender_bin,
            dry_run=dry_run,
            contracts_dir=contracts_dir,
        )
        if not exp_rep["ok"]:
            errors.extend(exp_rep["errors"])
            continue

        ver_rep: dict[str, Any] | None = None
        actual_glb = Path(exp_rep["output_path"]).resolve()
        if not dry_run:
            ver_rep = verify_glb_budget.verify_glb_against_spec(
                spec_file,
                glb_override=actual_glb,
                parts_override=parts_path,
                workspace_root=resolved_ws,
                contracts_dir=contracts_dir,
            )
            if not ver_rep["ok"]:
                errors.extend(ver_rep["errors"])
                continue
            if actual_glb != target_glb_abs and actual_glb.is_file():
                shutil.copy2(actual_glb, target_glb_abs)

        entry: dict[str, Any] = {
            "asset_id": aid,
            "label": item.get("label", aid.replace("_", " ").upper()),
            "glb": f"models/{aid}.glb",
            "estimated_draw_calls": init_rep["estimated_draw_calls"],
            "dry_run": dry_run,
        }
        if ver_rep is not None:
            entry["metrics"] = ver_rep["metrics"]
            entry["semantic_tree"] = ver_rep["semantic_tree"]

        if parts_path and parts_path.is_file():
            dst_parts = contracts_out / f"{aid}_parts.json"
            shutil.copy2(parts_path, dst_parts)
            entry["parts"] = f"contracts/{dst_parts.name}"

        if item.get("blueprint_svg"):
            bp_src = Path(item["blueprint_svg"]).resolve()
            if bp_src.is_file():
                dst_bp = drawings_out / f"{aid}_blueprint.svg"
                shutil.copy2(bp_src, dst_bp)
                entry["blueprint_svg"] = f"drawings/{dst_bp.name}"

        if item.get("drawing_2d_svg"):
            d2_src = Path(item["drawing_2d_svg"]).resolve()
            if d2_src.is_file():
                dst_d2 = drawings_out / f"{aid}_drawing_2d.svg"
                shutil.copy2(d2_src, dst_d2)
                entry["drawing_2d_svg"] = f"drawings/{dst_d2.name}"

        if item.get("review_json"):
            rv_src = Path(item["review_json"]).resolve()
            if rv_src.is_file():
                dst_rv = reviews_out / f"{aid}_review.json"
                shutil.copy2(rv_src, dst_rv)
                entry["review_json"] = f"reviews/{dst_rv.name}"

        exported_entries.append(entry)

    manifest = {
        "schema_version": "1.0.0",
        "asset_count": len(exported_entries),
        "assets": exported_entries,
    }
    manifest_path = out_dir / "showcase_manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    return {
        "ok": len(errors) == 0 and len(exported_entries) == len(assets),
        "output_dir": str(out_dir),
        "manifest_path": str(manifest_path),
        "asset_count": len(exported_entries),
        "assets": exported_entries,
        "errors": errors,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Export a verified multi-asset Three.js showcase/WB-1 pack.")
    parser.add_argument("--config", type=Path, default=None, help="JSON file with {'assets': [...]}")
    parser.add_argument("--source", type=Path, default=None, help="Single asset source (.zip or .blend)")
    parser.add_argument("--parts-spec", type=Path, default=None, help="Single asset parts.json")
    parser.add_argument("--asset-id", type=str, default="asset_01")
    parser.add_argument("--blueprint-svg", type=Path, default=None)
    parser.add_argument("--review-json", type=Path, default=None)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--workspace-root", type=Path, default=None)
    parser.add_argument("--preset", type=str, default="desktop", choices=["mobile", "desktop", "hero"])
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--blender-bin", type=str, default=None)
    parser.add_argument("--contracts-dir", type=Path, default=None)
    args = parser.parse_args(argv)

    if args.config is not None:
        cfg = json.loads(args.config.read_text(encoding="utf-8"))
        assets = cfg.get("assets", [])
    elif args.source is not None:
        assets = [
            {
                "asset_id": args.asset_id,
                "source_path": str(args.source),
                "parts_spec_path": str(args.parts_spec) if args.parts_spec else None,
                "blueprint_svg": str(args.blueprint_svg) if args.blueprint_svg else None,
                "review_json": str(args.review_json) if args.review_json else None,
            }
        ]
    else:
        parser.error("Provide --config <manifest.json> or --source <bundle.zip|.blend>")

    rep = export_showcase_pack(
        assets=assets,
        output_dir=args.output_dir,
        workspace_root=args.workspace_root,
        preset=args.preset,
        dry_run=args.dry_run,
        blender_bin=args.blender_bin,
        contracts_dir=args.contracts_dir,
    )
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
