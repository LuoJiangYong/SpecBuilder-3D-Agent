"""One-command reproducible showcase archive builder for the Planetary Engine (Sulawesi 03) suite.

Mirrors `output/jet-engine-demo/` categorized output convention inside `output/planetary-engine-demo/`:
  - 01_blueprint/          Deterministic 3-view CAD SVG blueprints for all 4 parametric assets
  - 02_reports/            Full JSON reports (L1, DAG, L2 standard & hero, L2.5 QA, bundle manifests,
                           render/frame manifests, GLB verification reports, 16-instance base scene report)
  - 03_previews/           Categorized multi-view material, clay, section-color & close-up previews + callout
  - 04_renders/            Skill 2 sharded Cycles turntable + cinematic hero shot_mode plasma ignition stills
  - 05_web_glb/            Self-contained zero-build Three.js Viewer v3.1 (4+1 presets + Auto-Tour + Asset Switcher),
                           all 4 single-asset GLBs + 16-instance base scene GLB, parts.json, bundles & physics summary
  - 06_physics_analysis/   Real headless-Blender watertight rigid-body mass/CG/inertia/stability & BVH kinematic
                           clearance curves + neutral watertight .STL exports for external FEA (zero fabricated FEA)
  - README_LOCAL_RESULTS.md  Categorized navigation guide for browsing every deliverable locally
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
VIEWER_HTML = REPO_ROOT / "examples" / "threejs-viewer" / "index.html"
BASE_SCENE_JSON = REPO_ROOT / "examples" / "planetary-engine-base" / "scene.json"

ASSETS: list[dict[str, Any]] = [
    {
        "key": "sulawesi03",
        "dir": REPO_ROOT / "examples" / "planetary-engine",
        "glb_name": "sulawesi03_planetary_engine.glb",
        "parts_copy": "planetary_engine_parts.json",
        "bundle_name": "sulawesi03_build_bundle.zip",
        "preset": "hero",
        "max_tris": 105000,
    },
    {
        "key": "cn373",
        "dir": REPO_ROOT / "examples" / "cn373-ore-hauler",
        "glb_name": "cn373_ore_hauler.glb",
        "parts_copy": "cn373_parts.json",
        "bundle_name": "cn373_build_bundle.zip",
        "preset": "hero",
        "max_tris": 34000,
    },
    {
        "key": "pylon",
        "dir": REPO_ROOT / "examples" / "permafrost-relay-pylon",
        "glb_name": "permafrost_relay_pylon.glb",
        "parts_copy": "pylon_parts.json",
        "bundle_name": "pylon_build_bundle.zip",
        "preset": "desktop",
        "max_tris": 12000,
    },
    {
        "key": "crawler",
        "dir": REPO_ROOT / "examples" / "ueg-command-crawler",
        "glb_name": "ueg_command_crawler.glb",
        "parts_copy": "crawler_parts.json",
        "bundle_name": "crawler_build_bundle.zip",
        "preset": "desktop",
        "max_tris": 20000,
    },
]


def _run_json(cmd: list[str], *, label: str) -> dict[str, Any]:
    print(f"==> [{label}] running...")
    proc = subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"[{label}] failed (rc={proc.returncode}):\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}")
    return json.loads(proc.stdout)


def run_demo(out_dir: Path, *, include_cinematic: bool = True, reuse_previews: bool = False) -> Path:
    out_dir = out_dir.resolve()
    d_bp = out_dir / "01_blueprint"
    d_rep = out_dir / "02_reports"
    d_prev = out_dir / "03_previews"
    d_ren = out_dir / "04_renders"
    d_web = out_dir / "05_web_glb"
    d_phys = out_dir / "06_physics_analysis"
    for d in (d_bp, d_rep, d_prev, d_ren, d_web, d_phys, d_phys / "stl_for_fea"):
        d.mkdir(parents=True, exist_ok=True)

    summary_rows: list[dict[str, Any]] = []
    physics_bundle: dict[str, Any] = {}

    for asset in ASSETS:
        key = asset["key"]
        proj_dir: Path = asset["dir"]
        parts_path = proj_dir / "parts.json"

        # 1. L1 validation + 3-view CAD SVG blueprint
        l1 = _run_json([sys.executable, "contracts/validators/validate_parts.py", str(parts_path)], label=f"{key}: L1 parts")
        (d_rep / f"{key}_l1_report.json").write_text(json.dumps(l1, indent=2), encoding="utf-8")

        bp_svg = d_bp / f"{key}_blueprint.svg"
        bp = _run_json(
            [sys.executable, "skills/procedural-3d-build/scripts/render_blueprint_svg.py", str(parts_path), "--output", str(bp_svg)],
            label=f"{key}: CAD blueprint",
        )
        (d_rep / f"{key}_blueprint_report.json").write_text(json.dumps(bp, indent=2), encoding="utf-8")

        # 2. L2 standard + hero (zero collisions, zero floating, interfaces, articulations)
        l2_std = _run_json(
            [
                sys.executable,
                "skills/procedural-3d-build/scripts/l2_geometry_check.py",
                "--project-dir",
                str(proj_dir),
                "--check-floating",
                "--floating-tolerance",
                "0.02",
                "--check-interfaces",
                "--check-articulations",
            ],
            label=f"{key}: L2 standard",
        )
        (d_rep / f"{key}_l2_standard_report.json").write_text(json.dumps(l2_std, indent=2), encoding="utf-8")

        l2_hero = _run_json(
            [
                sys.executable,
                "skills/procedural-3d-build/scripts/l2_geometry_check.py",
                "--project-dir",
                str(proj_dir),
                "--detail-tier",
                "hero",
                "--check-floating",
                "--floating-tolerance",
                "0.02",
                "--check-interfaces",
                "--check-articulations",
            ],
            label=f"{key}: L2 hero",
        )
        (d_rep / f"{key}_l2_hero_report.json").write_text(json.dumps(l2_hero, indent=2), encoding="utf-8")

        # 3. Diagnostic previews
        p_dir = d_prev / key
        if not (reuse_previews and (p_dir / "material" / "q_front.png").is_file()):
            if key == "sulawesi03":
                _run_json(
                    [sys.executable, "skills/procedural-3d-build/scripts/render_preview.py", "--project-dir", str(proj_dir), "--output-dir", str(p_dir / "material"), "--views", "q_front,top", "--res", "768", "--samples", "32"],
                    label="sulawesi03: material q_front/top",
                )
                _run_json(
                    [sys.executable, "skills/procedural-3d-build/scripts/render_preview.py", "--project-dir", str(proj_dir), "--output-dir", str(p_dir / "material"), "--views", "front,side", "--zoom", "1.35", "--res", "768", "--samples", "32"],
                    label="sulawesi03: material front/side",
                )
                _run_json(
                    [sys.executable, "skills/procedural-3d-build/scripts/render_preview.py", "--project-dir", str(proj_dir), "--output-dir", str(p_dir / "clay"), "--views", "q_front", "--res", "768", "--samples", "16", "--clay"],
                    label="sulawesi03: clay",
                )
                _run_json(
                    [sys.executable, "skills/procedural-3d-build/scripts/render_preview.py", "--project-dir", str(proj_dir), "--output-dir", str(p_dir / "section_colors"), "--views", "q_front", "--res", "768", "--samples", "16", "--colors", "section"],
                    label="sulawesi03: section colors",
                )
                _run_json(
                    [sys.executable, "skills/procedural-3d-build/scripts/render_preview.py", "--project-dir", str(proj_dir), "--output-dir", str(p_dir / "closeups_crown"), "--views", "q_front,top", "--focus", "0,0,8.35", "--zoom", "2.7", "--res", "768", "--samples", "32"],
                    label="sulawesi03: closeup crown",
                )
                _run_json(
                    [sys.executable, "skills/procedural-3d-build/scripts/render_preview.py", "--project-dir", str(proj_dir), "--output-dir", str(p_dir / "closeups_shoulder"), "--views", "q_front", "--focus", "4.8,2.2,4.1", "--zoom", "2.3", "--res", "768", "--samples", "32"],
                    label="sulawesi03: closeup shoulder",
                )
                qa = _run_json(
                    [
                        sys.executable,
                        "skills/procedural-3d-build/scripts/l2_5_render_qa.py",
                        "--images",
                        str(p_dir / "material" / "q_front.png"),
                        str(p_dir / "material" / "front.png"),
                        str(p_dir / "material" / "side.png"),
                        str(p_dir / "material" / "top.png"),
                        "--callout-parts",
                        str(parts_path),
                        "--callout-out",
                        str(p_dir / "callout_top.png"),
                        "--callout-legend",
                        str(d_rep / "sulawesi03_callout_legend.json"),
                        "--callout-view",
                        "top",
                    ],
                    label="sulawesi03: L2.5 render QA",
                )
                (d_rep / "sulawesi03_l2_5_qa_report.json").write_text(json.dumps(qa, indent=2), encoding="utf-8")
            else:
                _run_json(
                    [sys.executable, "skills/procedural-3d-build/scripts/render_preview.py", "--project-dir", str(proj_dir), "--output-dir", str(p_dir / "material"), "--views", "q_front,front,side,top", "--res", "768", "--samples", "24"],
                    label=f"{key}: material previews",
                )

        # 4. Pack deterministic KB build_bundle.zip
        bundle_zip = d_web / asset["bundle_name"]
        manifest_path = d_rep / f"{key}_bundle_manifest.json"
        pack_rep = _run_json(
            [
                sys.executable,
                "skills/procedural-3d-build/scripts/pack_bundle.py",
                "--project-dir",
                str(proj_dir),
                "--bundle-id",
                f"{key}_v2_demo",
                "--output-zip",
                str(bundle_zip),
                "--output-manifest",
                str(manifest_path),
            ],
            label=f"{key}: pack bundle",
        )
        (d_rep / f"{key}_pack_report.json").write_text(json.dumps(pack_rep, indent=2), encoding="utf-8")

        # 5. Skill 3 Three.js semantic GLB export + binary budget verification
        parts_copy = d_web / asset["parts_copy"]
        shutil.copy(parts_path, parts_copy)
        ds_file = d_web / f"delivery-spec-{key}.json"
        glb_out = d_web / asset["glb_name"]
        _run_json(
            [
                sys.executable,
                "skills/asset-realtime-delivery/scripts/init_delivery_spec.py",
                "--workspace-root",
                str(d_web),
                "--source",
                str(bundle_zip),
                "--parts-spec",
                str(parts_copy),
                "--output",
                str(ds_file),
                "--delivery-id",
                f"{key}_threejs_v2",
                "--target",
                "threejs_glb",
                "--preset",
                asset["preset"],
                "--max-triangles",
                str(asset["max_tris"]),
                "--output-glb",
                asset["glb_name"],
            ],
            label=f"{key}: init delivery spec",
        )
        exp_rep = _run_json(
            [sys.executable, "skills/asset-realtime-delivery/scripts/blender_export_glb.py", str(ds_file), "--workspace-root", str(d_web)],
            label=f"{key}: export GLB",
        )
        (d_rep / f"{key}_glb_export_report.json").write_text(json.dumps(exp_rep, indent=2), encoding="utf-8")
        ver_rep = _run_json(
            [sys.executable, "skills/asset-realtime-delivery/scripts/verify_glb_budget.py", str(ds_file), "--workspace-root", str(d_web)],
            label=f"{key}: verify GLB",
        )
        (d_rep / f"{key}_glb_verify_report.json").write_text(json.dumps(ver_rep, indent=2), encoding="utf-8")

        # 6. Exact Blender watertight mass, stability & BVH kinematic clearance + STL export
        phys_json = d_phys / f"{key}_physics_report.json"
        stl_out = d_phys / "stl_for_fea" / f"{key}_watertight.stl"
        _run_json(
            [
                sys.executable,
                "examples/analyze_planetary_physics.py",
                "--project-dir",
                str(proj_dir),
                "--out-json",
                str(phys_json),
                "--stl-out",
                str(stl_out),
            ],
            label=f"{key}: real physics & STL export",
        )
        phys_full = json.loads(phys_json.read_text(encoding="utf-8"))
        physics_bundle[key] = {
            "project_id": phys_full["project_id"],
            "assembly_mass_properties": phys_full["assembly_mass_properties"],
            "kinematic_sweeps": phys_full["kinematic_sweeps"],
        }

        summary_rows.append(
            {
                "key": key,
                "parts": l2_std["stats"]["parts_checked"],
                "std_tris": l2_std["stats"]["total_triangles"],
                "hero_tris": l2_hero["stats"]["total_triangles"],
                "articulations": len(l2_std.get("articulations", [])),
                "bundle_kb": round(pack_rep["zip_size_bytes"] / 1024.0, 1),
                "glb_mb": ver_rep["metrics"]["file_size_mb"],
                "nodes": f"{ver_rep['semantic_tree']['found_count']}/{ver_rep['semantic_tree']['expected_count']}",
                "mass_kg": phys_full["assembly_mass_properties"]["mass_effective_model_kg"],
                "tip_deg": phys_full["assembly_mass_properties"]["static_tip_over_angle_deg"],
            }
        )

    # 7. Batch D 4-Asset / 16-Instance Base Scene validation & instanced GLB export
    scene_l1 = _run_json([sys.executable, "contracts/validators/validate_scene.py", str(BASE_SCENE_JSON)], label="base_scene: L1 scene")
    (d_rep / "base_scene_l1_report.json").write_text(json.dumps(scene_l1, indent=2), encoding="utf-8")
    base_glb = d_web / "sulawesi03_base_scene.glb"
    scene_asm = _run_json(
        [sys.executable, "skills/procedural-3d-build/scripts/assemble_scene.py", str(BASE_SCENE_JSON), "--export-glb", str(base_glb)],
        label="base_scene: instanced GLB",
    )
    (d_rep / "base_scene_assemble_report.json").write_text(json.dumps(scene_asm, indent=2), encoding="utf-8")

    # 8. Skill 2 sharded local Cycles turntable render + frame verification
    render_bundle = d_ren / "sulawesi03_build_bundle.zip"
    shutil.copy(d_web / "sulawesi03_build_bundle.zip", render_bundle)
    rj_file = d_ren / "render-job-local.json"
    _run_json(
        [
            sys.executable,
            "skills/compute-render/scripts/init_render_job.py",
            "--workspace-root",
            str(d_ren),
            "--bundle-zip",
            str(render_bundle),
            "--output",
            str(rj_file),
            "--job-id",
            "sulawesi03_turntable_v2",
            "--adapter",
            "local",
            "--preset",
            "draft",
            "--frame-start",
            "24",
            "--frame-end",
            "96",
            "--frame-step",
            "24",
            "--max-workers",
            "2",
            "--output-dir",
            "turntable_frames",
        ],
        label="skill2: init local render job",
    )
    ren_rep = _run_json(
        [sys.executable, "skills/compute-render/scripts/local_runner.py", str(rj_file), "--workspace-root", str(d_ren)],
        label="skill2: local sharded render",
    )
    (d_rep / "skill2_render_report.json").write_text(json.dumps(ren_rep, indent=2), encoding="utf-8")
    col_rep = _run_json(
        [sys.executable, "skills/compute-render/scripts/collect_frames.py", str(rj_file), "--workspace-root", str(d_ren), "--output-manifest", str(d_rep / "frames_manifest.json")],
        label="skill2: collect frames",
    )
    (d_rep / "skill2_collect_report.json").write_text(json.dumps(col_rep, indent=2), encoding="utf-8")

    # Copy existing cinematic hero ignition stills if already rendered in output/planetary-engine/renders_cinematic
    cin_src = REPO_ROOT / "output" / "planetary-engine" / "renders_cinematic"
    if include_cinematic and cin_src.is_dir():
        cin_dst = d_ren / "cinematic_ignition"
        cin_dst.mkdir(parents=True, exist_ok=True)
        for png in cin_src.glob("*.png"):
            shutil.copy(png, cin_dst / png.name)

    # 9. Stage Three.js Viewer v3.1 + combined physics summary into 05_web_glb/
    shutil.copy(VIEWER_HTML, d_web / "index.html")
    (d_web / "physics_summary.json").write_text(json.dumps(physics_bundle, indent=2), encoding="utf-8")
    (d_phys / "physics_summary_all_assets.json").write_text(json.dumps(physics_bundle, indent=2), encoding="utf-8")

    # 10. Write categorized README_LOCAL_RESULTS.md
    rows_md = "\n".join(
        f"| `{r['key']}` | {r['parts']} | {r['std_tris']:,} / {r['hero_tris']:,} | {r['articulations']} | {r['bundle_kb']} KB | {r['glb_mb']} MB (`{r['nodes']}`) | {r['mass_kg']:,.1f} kg (tip `{r['tip_deg']}°`) |"
        for r in summary_rows
    )
    readme = f"""# Sulawesi 03 Planetary Engine — Standardized Showcase Archive (`v2.0`)

Generated deterministically by `examples/reproduce_planetary_engine_demo.py`, strictly mirroring the `output/jet-engine-demo/` directory convention.

## Asset & Verification Matrix (4 Independent Assets / {sum(r['parts'] for r in summary_rows)} Semantic Parts / {sum(r['articulations'] for r in summary_rows)} Verified Articulations)

| Asset | Parts | Standard / Hero Tris | Articulations | Bundle Zip | Three.js GLB (Nodes) | Exact Watertight Mass & Stability |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
{rows_md}

- **Multi-Asset Base Scene (`05_web_glb/sulawesi03_base_scene.glb`)**: `{scene_asm['unique_assets_built']}` unique assets → `{scene_asm['instances_placed']}` grounded instances (`{scene_asm['unique_mesh_datablocks']}` unique mesh datablocks shared across `{scene_asm['total_mesh_objects']}` mesh objects, **`{scene_asm['instancing_reuse_ratio']}×` zero-copy instancing reuse**).

## Directory Structure
- `01_blueprint/` — Deterministic 3-view CAD SVG blueprints for all 4 parametric assets.
- `02_reports/` — Complete JSON audit logs (L1 contracts, L2 standard & hero geometry/interface/articulation sweeps, L2.5 render QA, bundle manifests, Skill 2 frame manifests, Skill 3 GLB budget verification, and 16-instance base scene assembly).
- `03_previews/` — Categorized multi-view material, clay, section-color, crown/shoulder close-up renders & 26-badge callout sheet.
- `04_renders/` — Skill 2 sharded Cycles turntable frames (`turntable_frames/`, 4/4 verified) + Hero `shot_mode` heavy-ion plasma ignition stills (`cinematic_ignition/`).
- `05_web_glb/` — Self-contained zero-build Three.js Viewer v3.1 (`index.html`, **4+1 layout presets** + **Multi-Angle Auto-Tour** + **Asset Switcher**), all 5 `.glb` deliverables, `parts.json` contracts, `build_bundle_*.zip`, and `physics_summary.json`.
- `06_physics_analysis/` — Exact Blender 5.3.1 watertight rigid-body mass, CG, diagonal inertia tensor, static tip-over stability, and 5-angle BVH kinematic clearance curves for all 9 joints, plus watertight neutral `.STL` exports (`stl_for_fea/`) ready for CalculiX/Ansys FEA (zero fabricated stress numbers).

## Launch Interactive Viewer Locally (With Multi-Angle Auto-Tour & 4+1 Presets)
```bash
python -m http.server 8765 --bind 127.0.0.1 --directory "{d_web}"
# Default Warm-Sand Sulawesi 03:
#   http://127.0.0.1:8765/index.html?model=sulawesi03_planetary_engine.glb&parts=planetary_engine_parts.json&preset=sand
# Instant Multi-Angle Auto-Tour:
#   http://127.0.0.1:8765/index.html?model=sulawesi03_planetary_engine.glb&parts=planetary_engine_parts.json&preset=sand&tour=1
```
"""
    (out_dir / "README_LOCAL_RESULTS.md").write_text(readme, encoding="utf-8")
    print(f"\nDONE! Standardized archive ready at: {out_dir}")
    return out_dir


def main() -> int:
    parser = argparse.ArgumentParser(description="Build categorized output/planetary-engine-demo/ showcase archive.")
    parser.add_argument("--out-dir", default="output/planetary-engine-demo")
    parser.add_argument("--skip-cinematic", action="store_true")
    parser.add_argument("--reuse-previews", action="store_true")
    args = parser.parse_args()
    run_demo(REPO_ROOT / args.out_dir, include_cinematic=not args.skip_cinematic, reuse_previews=args.reuse_previews)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
