"""One-command reproducible showcase runner for examples/jet-engine.

Generates the complete local demonstration & media archive inside an ignored
output directory (default: `output/jet-engine-demo/`), keeping the Git working
tree 100% clean while giving users, article authors, and GitHub visitors every
artifact in one organized folder:
  - 01_blueprint/    Deterministic 3-view CAD blueprint SVG
  - 02_reports/      L1, DAG, L2 (zero-collision + zero-floating), pack, render, GLB JSON reports
  - 03_previews/     Multi-view material, clay, section-color previews & leak-proof A/B blind sheet
  - 04_renders/      Sharded Cycles turntable frames + optional hero 1080p volumetric shot
  - 05_web_glb/      Cycles-baked Three.js .glb + zero-build interactive teardown viewer
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
JET_ENGINE_DIR = REPO_ROOT / "examples" / "jet-engine"
WORKBENCH_DIR = REPO_ROOT / "workbench"


def _find_blender_binary(explicit: str | None = None) -> str:
    if explicit:
        p = Path(explicit)
        if p.is_file():
            return str(p)
        found = shutil.which(explicit)
        if found:
            return found
    env_bin = os.environ.get("BLENDER_BIN")
    if env_bin:
        p = Path(env_bin)
        if p.is_file():
            return str(p)
        found = shutil.which(env_bin)
        if found:
            return found
    on_path = shutil.which("blender")
    if on_path:
        return on_path
    prog = os.environ.get("ProgramFiles")
    if prog:
        bf = Path(prog) / "Blender Foundation"
        if bf.is_dir():
            for exe in sorted(bf.glob("Blender */blender.exe"), reverse=True):
                if exe.is_file():
                    return str(exe)
    for cand in (
        Path("/Applications/Blender.app/Contents/MacOS/Blender"),
        Path("/usr/bin/blender"),
        Path("/usr/local/bin/blender"),
    ):
        if cand.is_file():
            return str(cand)
    return "blender"


def _run_json(cmd: list[str], *, label: str) -> dict[str, Any]:
    print(f"==> [{label}] running...")
    proc = subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"[{label}] failed (rc={proc.returncode}):\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}")
    return json.loads(proc.stdout)


def run_showcase(
    out_dir: Path,
    *,
    include_hero_frame: bool = False,
    bake_texture_size: int = 512,
    turntable_frames: int = 4,
    blender_bin: str | None = None,
) -> Path:
    out_dir = out_dir.resolve()
    d_bp = out_dir / "01_blueprint"
    d_rep = out_dir / "02_reports"
    d_prev = out_dir / "03_previews"
    d_ren = out_dir / "04_renders"
    d_web = out_dir / "05_web_glb"
    for d in (d_bp, d_rep, d_prev, d_ren, d_web):
        d.mkdir(parents=True, exist_ok=True)

    b_args = ["--blender-bin", blender_bin] if blender_bin else []

    # 1. L1 contract validation + Stage 0B CAD blueprint SVG + DAG incremental check
    l1_rep = _run_json([sys.executable, "contracts/validators/validate_parts.py", str(JET_ENGINE_DIR / "parts.json")], label="1/8 L1 parts gate")
    (d_rep / "l1_parts_report.json").write_text(json.dumps(l1_rep, indent=2), encoding="utf-8")

    bp_svg = d_bp / "jet_engine_blueprint.svg"
    bp_rep = _run_json(
        [sys.executable, "skills/procedural-3d-build/scripts/render_blueprint_svg.py", str(JET_ENGINE_DIR / "parts.json"), "--output", str(bp_svg)],
        label="2/8 Stage 0B CAD blueprint SVG",
    )
    (d_rep / "blueprint_report.json").write_text(json.dumps(bp_rep, indent=2), encoding="utf-8")

    dag_rep = _run_json(
        [sys.executable, "skills/procedural-3d-build/scripts/dag_impact.py", str(JET_ENGINE_DIR / "parts.json"), "--changed-parts", "exhaust_diffuser"],
        label="3/8 DAG incremental impact",
    )
    (d_rep / "dag_impact_report.json").write_text(json.dumps(dag_rep, indent=2), encoding="utf-8")

    # 2. L2 headless Blender geometry check (0 collisions + 0 floating parts)
    l2_rep = _run_json(
        [
            sys.executable,
            "skills/procedural-3d-build/scripts/l2_geometry_check.py",
            "--project-dir",
            str(JET_ENGINE_DIR),
            "--check-floating",
            "--floating-tolerance",
            "0.004",
            *b_args,
        ],
        label="4/8 L2 headless Blender check",
    )
    (d_rep / "l2_geometry_report.json").write_text(json.dumps(l2_rep, indent=2), encoding="utf-8")

    # 3. Diagnostic multi-view previews & leak-proof blind A/B sheet
    prev_mat_dir = d_prev / "material"
    prev_clay_dir = d_prev / "clay"
    prev_sec_dir = d_prev / "section_colors"
    _run_json(
        [
            sys.executable,
            "skills/procedural-3d-build/scripts/render_preview.py",
            "--project-dir",
            str(JET_ENGINE_DIR),
            "--output-dir",
            str(prev_mat_dir),
            "--views",
            "q_front,side,front,top",
            "--res",
            "640",
            "--samples",
            "24",
            *b_args,
        ],
        label="5/8 Multi-view material previews",
    )
    _run_json(
        [
            sys.executable,
            "skills/procedural-3d-build/scripts/render_preview.py",
            "--project-dir",
            str(JET_ENGINE_DIR),
            "--output-dir",
            str(prev_clay_dir),
            "--views",
            "q_front",
            "--res",
            "640",
            "--samples",
            "16",
            "--clay",
            *b_args,
        ],
        label="5b/8 Clay diagnostic preview",
    )
    _run_json(
        [
            sys.executable,
            "skills/procedural-3d-build/scripts/render_preview.py",
            "--project-dir",
            str(JET_ENGINE_DIR),
            "--output-dir",
            str(prev_sec_dir),
            "--views",
            "q_front",
            "--res",
            "640",
            "--samples",
            "16",
            "--colors",
            "section",
            *b_args,
        ],
        label="5c/8 Section-color diagnostic preview",
    )
    blind_rep = _run_json(
        [
            sys.executable,
            "skills/procedural-3d-build/scripts/make_blind_sheet.py",
            "--candidate",
            str(prev_mat_dir / "q_front.png"),
            "--reference",
            str(prev_sec_dir / "q_front.png"),
            "--out-dir",
            str(d_prev / "blind_round1"),
            "--key-out",
            str(d_rep / "blind_round1_key.json"),
            "--round-name",
            "round1",
        ],
        label="5d/8 Leak-proof A/B blind sheet",
    )
    (d_rep / "blind_sheet_report.json").write_text(json.dumps(blind_rep, indent=2), encoding="utf-8")

    # 4. Pack deterministic KB-sized build_bundle.zip
    bundle_zip = d_web / "jet_engine_v4_bundle.zip"
    pack_rep = _run_json(
        [
            sys.executable,
            "skills/procedural-3d-build/scripts/pack_bundle.py",
            "--project-dir",
            str(JET_ENGINE_DIR),
            "--bundle-id",
            "jet_engine_v4_demo",
            "--output-zip",
            str(bundle_zip),
            "--output-manifest",
            str(d_rep / "bundle_manifest.json"),
        ],
        label="6/8 Pack build_bundle.zip",
    )
    (d_rep / "bundle_pack_report.json").write_text(json.dumps(pack_rep, indent=2), encoding="utf-8")

    # 5. Skill 2: Initialize render-job.json -> sharded Cycles turntable render -> collect_frames
    render_bundle = d_ren / "jet_engine_v4_bundle.zip"
    shutil.copy(bundle_zip, render_bundle)
    rj_file = d_ren / "render-job.json"
    _run_json(
        [
            sys.executable,
            "skills/compute-render/scripts/init_render_job.py",
            "--bundle-zip",
            str(render_bundle),
            "--output",
            str(rj_file),
            "--job-id",
            "jet_engine_v4_turntable",
            "--preset",
            "smoke",
            "--frame-start",
            "1",
            "--frame-end",
            str(turntable_frames),
            "--max-workers",
            "2",
            "--output-dir",
            "turntable_frames",
        ],
        label="7a/8 Init render-job.json",
    )
    ren_rep = _run_json(
        [sys.executable, "skills/compute-render/scripts/local_runner.py", str(rj_file), *b_args],
        label="7b/8 Sharded Cycles turntable render",
    )
    (d_rep / "render_report.json").write_text(json.dumps(ren_rep, indent=2), encoding="utf-8")
    col_rep = _run_json(
        [
            sys.executable,
            "skills/compute-render/scripts/collect_frames.py",
            str(rj_file),
            "--output-manifest",
            str(d_rep / "frames_manifest.json"),
        ],
        label="7c/8 Verify rendered frames",
    )
    (d_rep / "collect_frames_report.json").write_text(json.dumps(col_rep, indent=2), encoding="utf-8")

    # 6. Skill 3: Cycles PBR baked Three.js GLB export + binary GLB verification + modular WB-3 workbench copy
    shutil.copy2(JET_ENGINE_DIR / "parts.json", d_web / "parts.json")
    shutil.copy2(WORKBENCH_DIR / "index.html", d_web / "index.html")
    for sub in ("styles", "js"):
        if (WORKBENCH_DIR / sub).is_dir():
            shutil.copytree(WORKBENCH_DIR / sub, d_web / sub, dirs_exist_ok=True)
    shutil.copy2(bp_svg, d_web / "jet_engine_blueprint.svg")
    (d_web / "showcase_manifest.json").write_text(
        json.dumps(
            {
                "schema_version": "1.0.0",
                "workbench_version": "4.1-wb3",
                "asset_count": 1,
                "assets": [
                    {
                        "asset_id": "jet_engine",
                        "label": "Jet Engine v4.4 Turbofan (10 parts)",
                        "glb": "jet_engine_v4_baked.glb",
                        "parts_spec": "parts.json",
                        "blueprint_svg": "jet_engine_blueprint.svg",
                    }
                ],
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    ds_file = d_web / "delivery-spec.json"
    _run_json(
        [
            sys.executable,
            "skills/asset-realtime-delivery/scripts/init_delivery_spec.py",
            "--source",
            str(bundle_zip),
            "--parts-spec",
            str(d_web / "parts.json"),
            "--output",
            str(ds_file),
            "--delivery-id",
            "jet_engine_v4_threejs",
            "--preset",
            "mobile",
            "--max-triangles",
            "22000",
            "--output-glb",
            "jet_engine_v4_baked.glb",
        ],
        label="8a/8 Init delivery-spec.json",
    )
    # Enable real Cycles PBR texture baking in the generated spec
    ds_data = json.loads(ds_file.read_text(encoding="utf-8"))
    ds_data["budgets"]["max_texture_size"] = bake_texture_size
    ds_data["material_baking"] = {"enabled": True, "bake_maps": ["base_color", "roughness"]}
    ds_file.write_text(json.dumps(ds_data, indent=2) + "\n", encoding="utf-8")

    exp_rep = _run_json(
        [sys.executable, "skills/asset-realtime-delivery/scripts/blender_export_glb.py", str(ds_file), *b_args],
        label="8b/8 Export Cycles-baked Three.js GLB",
    )
    (d_rep / "glb_export_report.json").write_text(json.dumps(exp_rep, indent=2), encoding="utf-8")
    ver_rep = _run_json(
        [sys.executable, "skills/asset-realtime-delivery/scripts/verify_glb_budget.py", str(ds_file)],
        label="8c/8 Verify binary GLB budget & semantic tree",
    )
    (d_rep / "glb_verify_report.json").write_text(json.dumps(ver_rep, indent=2), encoding="utf-8")

    # Optional hero 1080p volumetric afterburner frame
    hero_out = d_ren / "hero_1080p_64spp.png"
    hero_note = (
        f"Present: `{hero_out.name}`"
        if hero_out.is_file()
        else "Skipped (pass --include-hero-frame to render hero 1080p Mach-diamond afterburner & test-stand shot)"
    )
    if include_hero_frame:
        hero_cmd = [
            _find_blender_binary(blender_bin),
            "--background",
            "--factory-startup",
            "--python-exit-code",
            "1",
            "--python-expr",
            (
                "import json, sys, time; from pathlib import Path; import bpy; from mathutils import Vector; "
                f"sys.path.insert(0, {str(JET_ENGINE_DIR)!r}); import build; "
                f"ps = json.loads(Path({str(JET_ENGINE_DIR / 'parts.json')!r}).read_text(encoding='utf-8')); "
                "build.build_scene(ps, seed=42, detail_tier='hero', shot_mode=True, frame=65); "
                "s = bpy.context.scene; w = bpy.data.worlds.new('hw'); s.world = w; "
                "w.use_nodes = True if w.node_tree is None else w.use_nodes; "
                "bg = next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND'); "
                "bg.inputs['Color'].default_value = (0.03, 0.04, 0.06, 1.0); bg.inputs['Strength'].default_value = 0.45\n"
                "c = Vector((0.28, 0.0, -0.22))\n"
                "for nm, loc, pwr, sz in (('k',(2.8,-3.6,2.4),1800,2.6),('f',(-2.8,-2.2,1.2),620,3.4),('r',(1.2,3.4,2.0),1400,2.2)):\n"
                "  ld = bpy.data.lights.new(nm,'AREA'); ld.energy=pwr; ld.size=sz; lo=bpy.data.objects.new(nm,ld); lo.location=loc; lo.rotation_euler=(c-Vector(loc)).to_track_quat('-Z','Y').to_euler(); s.collection.objects.link(lo)\n"
                "cd = bpy.data.cameras.new('hc'); cd.lens=46.0; co=bpy.data.objects.new('hc',cd); co.location=(2.58,-3.12,0.52); co.rotation_euler=(c-co.location).to_track_quat('-Z','Y').to_euler(); s.collection.objects.link(co); s.camera=co; "
                "s.render.engine='CYCLES'; s.cycles.device='CPU'; s.cycles.samples=64; s.cycles.use_adaptive_sampling=True; s.cycles.use_denoising=True; "
                "s.render.resolution_x=1920; s.render.resolution_y=1080; s.render.resolution_percentage=100; "
                "s.render.image_settings.file_format='PNG'; s.render.image_settings.color_mode='RGB'; "
                f"s.render.filepath={str(hero_out)!r}; bpy.ops.render.render(write_still=True)"
            ),
        ]
        subprocess.run(hero_cmd, check=True)
        hero_note = f"Rendered: `{hero_out.name}`"

    summary_md = f"""# Jet Engine v4.4 Local Showcase Pack

Generated deterministically by `examples/reproduce_jet_engine_demo.py`.

## Directory Contents
- `01_blueprint/jet_engine_blueprint.svg` — Stage 0B deterministic 3-view CAD blueprint (`{bp_rep['size_bytes']}` bytes)
- `02_reports/` — Full JSON audit reports (L1, DAG, L2 zero-collision/zero-floating, bundle manifest, frames manifest, GLB budget)
- `03_previews/` — Multi-view material (`q_front/side/front/top`), clay, section-color diagnostics & leak-proof blind A/B sheet
- `04_renders/` — Skill 2 sharded Cycles turntable (`{col_rep['stats']['verified_count']}` verified PNGs) + Hero shot ({hero_note})
- `05_web_glb/` — Skill 3 Cycles-baked `jet_engine_v4_baked.glb` (`{ver_rep['metrics']['file_size_mb']} MB`, `{ver_rep['metrics']['total_triangles']}` tris, `{ver_rep['metrics']['max_texture_dimension']}px` baked maps, `14/14` semantic nodes `100%`) + modular WB-3 Workbench (`index.html`, `styles/`, `js/`, `showcase_manifest.json`)

## Open Interactive WB-3 Workbench Locally
```bash
python -m http.server 8765 --bind 127.0.0.1 --directory "{d_web}"
# Then open: http://127.0.0.1:8765/index.html?model=jet_engine_v4_baked.glb&parts=parts.json
```
"""
    (out_dir / "README_LOCAL_RESULTS.md").write_text(summary_md, encoding="utf-8")
    print(f"\nDONE! Complete local showcase pack written to: {out_dir}")
    return out_dir


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Reproduce the complete Jet Engine v4.4 showcase pack locally.")
    parser.add_argument("--out-dir", type=Path, default=REPO_ROOT / "output" / "jet-engine-demo")
    parser.add_argument("--include-hero-frame", action="store_true", help="Also render the hero 1080p Mach-diamond afterburner & test-stand shot")
    parser.add_argument("--bake-texture-size", type=int, default=512, choices=[256, 512, 1024])
    parser.add_argument("--turntable-frames", type=int, default=4)
    parser.add_argument("--blender-bin", type=str, default=None)
    args = parser.parse_args(argv)

    run_showcase(
        args.out_dir,
        include_hero_frame=args.include_hero_frame,
        bake_texture_size=args.bake_texture_size,
        turntable_frames=args.turntable_frames,
        blender_bin=args.blender_bin,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
