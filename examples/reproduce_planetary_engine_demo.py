"""One-command reproducible showcase archive builder for the Planetary Engine (Sulawesi 03) suite.

Mirrors `output/jet-engine-demo/` categorized output convention inside `output/planetary-engine-demo/`:
  - 01_blueprint/          Deterministic 3-view CAD SVG blueprints (plus multi-page & lightweight web 3D->2D HLR
                           engineering drawings for Sulawesi 03)
  - 02_reports/            Full JSON reports (L1, DAG, L2 standard & hero, L2.5 QA, bundle manifests,
                           render/frame manifests, GLB verification reports, 16-instance base scene report)
  - 03_previews/           Categorized multi-view material, clay, section-color & close-up previews + callout
  - 04_renders/            Skill 2 sharded Cycles turntable + optional self-contained hero shot_mode ignition still
  - 05_web_glb/            Self-contained zero-build WB-3 Workbench (`workbench/` native ES modules +
                           `showcase_manifest.json`), all 4 single-asset GLBs + 16-instance base scene GLB,
                           v1.2 `parts.json` contracts, bundles & Skill 4 `physics_summary.json`
  - 06_physics_analysis/   Skill 4 Tier S1 (`run_rigid_body_kinematics.py`) contract-validated watertight mass,
                           CG, inertia tensor, static stability, BVH kinematic clearance curves & neutral `.stl`
                           handoff meshes (zero fabricated values)
  - README_LOCAL_RESULTS.md  Categorized navigation guide for browsing every deliverable locally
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
WORKBENCH_DIR = REPO_ROOT / "workbench"
BASE_SCENE_JSON = REPO_ROOT / "examples" / "planetary-engine-base" / "scene.json"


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

ASSETS: list[dict[str, Any]] = [
    {
        "key": "sulawesi03",
        "label": "01 · Sulawesi 03 Planetary Engine (26 parts)",
        "dir": REPO_ROOT / "examples" / "planetary-engine",
        "glb_name": "sulawesi03_planetary_engine.glb",
        "parts_copy": "planetary_engine_parts.json",
        "bundle_name": "sulawesi03_build_bundle.zip",
        "preset": "hero",
        "max_tris": 105000,
    },
    {
        "key": "cn373",
        "label": "02 · CN-373 Heavy Ore Hauler (12 parts)",
        "dir": REPO_ROOT / "examples" / "cn373-ore-hauler",
        "glb_name": "cn373_ore_hauler.glb",
        "parts_copy": "cn373_parts.json",
        "bundle_name": "cn373_build_bundle.zip",
        "preset": "hero",
        "max_tris": 34000,
    },
    {
        "key": "pylon",
        "label": "03 · Permafrost Relay Pylon (4 parts)",
        "dir": REPO_ROOT / "examples" / "permafrost-relay-pylon",
        "glb_name": "permafrost_relay_pylon.glb",
        "parts_copy": "pylon_parts.json",
        "bundle_name": "pylon_build_bundle.zip",
        "preset": "desktop",
        "max_tris": 12000,
    },
    {
        "key": "crawler",
        "label": "04 · UEG Command Crawler (8 parts)",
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


def _copy_workbench(dest_dir: Path) -> None:
    shutil.copy2(WORKBENCH_DIR / "index.html", dest_dir / "index.html")
    for sub in ("styles", "js"):
        src = WORKBENCH_DIR / sub
        if src.is_dir():
            shutil.copytree(src, dest_dir / sub, dirs_exist_ok=True)


def run_demo(
    out_dir: Path,
    *,
    include_cinematic: bool = False,
    reuse_previews: bool = False,
    blender_bin: str | None = None,
) -> Path:
    out_dir = out_dir.resolve()
    d_bp = out_dir / "01_blueprint"
    d_rep = out_dir / "02_reports"
    d_prev = out_dir / "03_previews"
    d_ren = out_dir / "04_renders"
    d_web = out_dir / "05_web_glb"
    d_phys = out_dir / "06_physics_analysis"
    for d in (d_bp, d_rep, d_prev, d_ren, d_web, d_phys, d_phys / "stl_for_fea"):
        d.mkdir(parents=True, exist_ok=True)

    b_args = ["--blender-bin", blender_bin] if blender_bin else []
    summary_rows: list[dict[str, Any]] = []
    physics_bundle: dict[str, Any] = {}
    manifest_assets: list[dict[str, Any]] = []

    for asset in ASSETS:
        key = asset["key"]
        proj_dir: Path = asset["dir"]
        parts_path = proj_dir / "parts.json"
        parts_data = json.loads(parts_path.read_text(encoding="utf-8-sig"))
        project_id = str(parts_data["project_id"])

        # 1. L1 validation + 3-view CAD SVG blueprint (+ multipage & lightweight web 2D HLR for Sulawesi 03)
        l1 = _run_json([sys.executable, "contracts/validators/validate_parts.py", str(parts_path)], label=f"{key}: L1 parts")
        (d_rep / f"{key}_l1_report.json").write_text(json.dumps(l1, indent=2), encoding="utf-8")

        bp_svg = d_bp / f"{key}_blueprint.svg"
        bp_cmd = [
            sys.executable,
            "skills/procedural-3d-build/scripts/render_blueprint_svg.py",
            str(parts_path),
            "--output",
            str(bp_svg),
        ]
        if key == "sulawesi03":
            bp_cmd.extend(["--multipage-dir", str(d_bp / "sulawesi03_multipage")])
        bp = _run_json(bp_cmd, label=f"{key}: CAD blueprint")
        (d_rep / f"{key}_blueprint_report.json").write_text(json.dumps(bp, indent=2), encoding="utf-8")
        shutil.copy2(bp_svg, d_web / f"{key}_blueprint.svg")

        if key == "sulawesi03":
            hlr_dir = d_bp / "sulawesi03_2d_hlr"
            hlr = _run_json(
                [
                    sys.executable,
                    "skills/procedural-3d-build/scripts/export_2d_drawing_blender.py",
                    "--project-dir",
                    str(proj_dir),
                    "--output-dir",
                    str(hlr_dir),
                    "--detail-profile",
                    "web",
                    *b_args,
                ],
                label="sulawesi03: 3D->2D HLR web drawing",
            )
            (d_rep / "sulawesi03_2d_hlr_report.json").write_text(json.dumps(hlr, indent=2), encoding="utf-8")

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
                *b_args,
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
                *b_args,
            ],
            label=f"{key}: L2 hero",
        )
        (d_rep / f"{key}_l2_hero_report.json").write_text(json.dumps(l2_hero, indent=2), encoding="utf-8")

        # 3. Diagnostic previews
        p_dir = d_prev / key
        if not (reuse_previews and (p_dir / "material" / "q_front.png").is_file()):
            if key == "sulawesi03":
                _run_json(
                    [sys.executable, "skills/procedural-3d-build/scripts/render_preview.py", "--project-dir", str(proj_dir), "--output-dir", str(p_dir / "material"), "--views", "q_front,top", "--res", "768", "--samples", "32", *b_args],
                    label="sulawesi03: material q_front/top",
                )
                _run_json(
                    [sys.executable, "skills/procedural-3d-build/scripts/render_preview.py", "--project-dir", str(proj_dir), "--output-dir", str(p_dir / "material"), "--views", "front,side", "--zoom", "1.35", "--res", "768", "--samples", "32", *b_args],
                    label="sulawesi03: material front/side",
                )
                _run_json(
                    [sys.executable, "skills/procedural-3d-build/scripts/render_preview.py", "--project-dir", str(proj_dir), "--output-dir", str(p_dir / "clay"), "--views", "q_front", "--res", "768", "--samples", "16", "--clay", *b_args],
                    label="sulawesi03: clay",
                )
                _run_json(
                    [sys.executable, "skills/procedural-3d-build/scripts/render_preview.py", "--project-dir", str(proj_dir), "--output-dir", str(p_dir / "section_colors"), "--views", "q_front", "--res", "768", "--samples", "16", "--colors", "section", *b_args],
                    label="sulawesi03: section colors",
                )
                _run_json(
                    [sys.executable, "skills/procedural-3d-build/scripts/render_preview.py", "--project-dir", str(proj_dir), "--output-dir", str(p_dir / "closeups_crown"), "--views", "q_front,top", "--focus", "0,0,8.35", "--zoom", "2.7", "--res", "768", "--samples", "32", *b_args],
                    label="sulawesi03: closeup crown",
                )
                _run_json(
                    [sys.executable, "skills/procedural-3d-build/scripts/render_preview.py", "--project-dir", str(proj_dir), "--output-dir", str(p_dir / "closeups_shoulder"), "--views", "q_front", "--focus", "4.8,2.2,4.1", "--zoom", "2.3", "--res", "768", "--samples", "32", *b_args],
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
                    [sys.executable, "skills/procedural-3d-build/scripts/render_preview.py", "--project-dir", str(proj_dir), "--output-dir", str(p_dir / "material"), "--views", "q_front,front,side,top", "--res", "768", "--samples", "24", *b_args],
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
        shutil.copy2(parts_path, parts_copy)
        ds_file = d_web / f"delivery-spec-{key}.json"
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
            [sys.executable, "skills/asset-realtime-delivery/scripts/blender_export_glb.py", str(ds_file), "--workspace-root", str(d_web), *b_args],
            label=f"{key}: export GLB",
        )
        (d_rep / f"{key}_glb_export_report.json").write_text(json.dumps(exp_rep, indent=2), encoding="utf-8")
        ver_rep = _run_json(
            [sys.executable, "skills/asset-realtime-delivery/scripts/verify_glb_budget.py", str(ds_file), "--workspace-root", str(d_web)],
            label=f"{key}: verify GLB",
        )
        (d_rep / f"{key}_glb_verify_report.json").write_text(json.dumps(ver_rep, indent=2), encoding="utf-8")

        # 6. Skill 4 Tier S1 exact rigid-body mass, inertia, stability & BVH kinematic sweep + watertight STL
        sim_job_path = d_phys / f"{key}_simulation_job.json"
        sim_res_path = d_phys / f"{key}_simulation_result.json"
        sim_rev_path = d_phys / f"{key}_physics_review.json"
        sim_job_doc = {
            "schema_version": "1.0.0",
            "job_id": f"{key}_tier_s1_demo",
            "project_id": project_id,
            "study_type": "rigid_body_kinematics",
            "solver_adapter": "blender_bmesh",
            "source_ref": {"type": "build_bundle", "path": f"05_web_glb/{asset['bundle_name']}"},
            "parts_spec_path": f"05_web_glb/{asset['parts_copy']}",
            "output_dir": "06_physics_analysis/stl_for_fea",
            "targets": {"min_tip_over_angle_deg": 25.0},
            "safety": {"max_wall_time_minutes": 5, "auto_teardown": True, "strict_real_solve": True},
        }
        sim_job_path.write_text(json.dumps(sim_job_doc, indent=2) + "\n", encoding="utf-8")
        _run_json(
            [
                sys.executable,
                "skills/engineering-simulation/scripts/run_rigid_body_kinematics.py",
                "--job",
                str(sim_job_path),
                "--workspace-root",
                str(out_dir),
                "--output-result",
                str(sim_res_path),
                "--output-review",
                str(sim_rev_path),
                *b_args,
            ],
            label=f"{key}: Skill 4 Tier S1 physics & STL",
        )
        sim_result = json.loads(sim_res_path.read_text(encoding="utf-8-sig"))
        stl_name = (sim_result.get("artifacts") or {}).get("watertight_stl")
        if stl_name:
            src_stl = d_phys / "stl_for_fea" / stl_name
            dst_stl = d_phys / "stl_for_fea" / f"{key}_watertight.stl"
            if src_stl.is_file() and src_stl != dst_stl:
                shutil.move(str(src_stl), str(dst_stl))
            if dst_stl.is_file():
                sim_result["artifacts"]["watertight_stl"] = f"stl_for_fea/{dst_stl.name}"
                sim_res_path.write_text(json.dumps(sim_result, indent=2) + "\n", encoding="utf-8")

        physics_bundle[key] = sim_result
        s1_sum = sim_result["summary"]
        manifest_assets.append(
            {
                "asset_id": key,
                "label": asset["label"],
                "glb": asset["glb_name"],
                "parts_spec": asset["parts_copy"],
                "blueprint_svg": f"{key}_blueprint.svg",
            }
        )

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
                "mass_kg": s1_sum["mass_kg"],
                "tip_deg": s1_sum["static_tip_over_angle_deg"],
            }
        )

    # 7. Batch D 4-Asset / 16-Instance Base Scene validation & instanced GLB export
    scene_l1 = _run_json([sys.executable, "contracts/validators/validate_scene.py", str(BASE_SCENE_JSON)], label="base_scene: L1 scene")
    (d_rep / "base_scene_l1_report.json").write_text(json.dumps(scene_l1, indent=2), encoding="utf-8")
    base_glb = d_web / "sulawesi03_base_scene.glb"
    scene_asm = _run_json(
        [sys.executable, "skills/procedural-3d-build/scripts/assemble_scene.py", str(BASE_SCENE_JSON), "--export-glb", str(base_glb), *b_args],
        label="base_scene: instanced GLB",
    )
    (d_rep / "base_scene_assemble_report.json").write_text(json.dumps(scene_asm, indent=2), encoding="utf-8")
    manifest_assets.append(
        {
            "asset_id": "base_scene",
            "label": "05 · Sulawesi 03 Base Scene (16 instances)",
            "glb": "sulawesi03_base_scene.glb",
            "blueprint_svg": "sulawesi03_blueprint.svg",
        }
    )

    # 8. Skill 2 sharded local Cycles turntable render + frame verification
    render_bundle = d_ren / "sulawesi03_build_bundle.zip"
    shutil.copy2(d_web / "sulawesi03_build_bundle.zip", render_bundle)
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
        [sys.executable, "skills/compute-render/scripts/local_runner.py", str(rj_file), "--workspace-root", str(d_ren), *b_args],
        label="skill2: local sharded render",
    )
    (d_rep / "skill2_render_report.json").write_text(json.dumps(ren_rep, indent=2), encoding="utf-8")
    col_rep = _run_json(
        [sys.executable, "skills/compute-render/scripts/collect_frames.py", str(rj_file), "--workspace-root", str(d_ren), "--output-manifest", str(d_rep / "frames_manifest.json")],
        label="skill2: collect frames",
    )
    (d_rep / "skill2_collect_report.json").write_text(json.dumps(col_rep, indent=2), encoding="utf-8")

    # Optional self-contained headless Blender hero shot_mode ignition still (zero hidden legacy dir dependency)
    cin_note = "Skipped (pass --include-cinematic to render hero shot_mode heavy-ion plasma ignition frame)"
    if include_cinematic:
        cin_dst = d_ren / "cinematic_ignition"
        cin_dst.mkdir(parents=True, exist_ok=True)
        cin_out = cin_dst / "sulawesi03_ignition_hero.png"
        pe_dir = REPO_ROOT / "examples" / "planetary-engine"
        resolved_blender = _find_blender_binary(blender_bin)
        cin_cmd = [
            resolved_blender,
            "--background",
            "--factory-startup",
            "--python-exit-code",
            "1",
            "--python-expr",
            (
                "import json, sys; from pathlib import Path; import bpy; from mathutils import Vector; "
                f"sys.path.insert(0, {str(pe_dir)!r}); import build; "
                f"ps = json.loads(Path({str(pe_dir / 'parts.json')!r}).read_text(encoding='utf-8-sig')); "
                "build.build_scene(ps, seed=42, detail_tier='hero', shot_mode=True, frame=72, include_plume=True); "
                "s = bpy.context.scene; w = bpy.data.worlds.new('pw'); s.world = w; "
                "w.use_nodes = True if w.node_tree is None else w.use_nodes; "
                "nt = w.node_tree; nt.nodes.clear(); "
                "out = nt.nodes.new('ShaderNodeOutputWorld'); bg = nt.nodes.new('ShaderNodeBackground'); "
                "tc = nt.nodes.new('ShaderNodeTexCoord'); sep = nt.nodes.new('ShaderNodeSeparateXYZ'); "
                "rp = nt.nodes.new('ShaderNodeValToRGB'); "
                "rp.color_ramp.elements[0].position = 0.0; rp.color_ramp.elements[0].color = (0.045, 0.075, 0.13, 1.0); "
                "em = rp.color_ramp.elements.new(0.16); em.color = (0.018, 0.036, 0.068, 1.0); "
                "rp.color_ramp.elements[-1].position = 0.55; rp.color_ramp.elements[-1].color = (0.006, 0.012, 0.025, 1.0); "
                "nt.links.new(tc.outputs['Generated'], sep.inputs['Vector']); nt.links.new(sep.outputs['Z'], rp.inputs['Fac']); "
                "nt.links.new(rp.outputs['Color'], bg.inputs['Color']); bg.inputs['Strength'].default_value = 0.72\n"
                "nt.links.new(bg.outputs['Background'], out.inputs['Surface'])\n"
                "c = Vector((0.0, 0.0, 5.4))\n"
                "for nm, loc, pwr, sz, col in (('k',(28.0,-32.0,22.0),48000,14.0,(0.86,0.94,1.0)),('f',(-30.0,-20.0,12.0),18000,18.0,(0.68,0.84,1.0)),('r',(-14.0,34.0,18.0),26000,14.0,(0.52,0.78,1.0))):\n"
                "  ld = bpy.data.lights.new(nm,'AREA'); ld.energy=pwr; ld.size=sz; ld.color=col; lo=bpy.data.objects.new(nm,ld); lo.location=loc; lo.rotation_euler=(c-Vector(loc)).to_track_quat('-Z','Y').to_euler(); s.collection.objects.link(lo)\n"
                "cd = bpy.data.cameras.new('hc'); cd.lens=35.0; cd.clip_end=500.0; co=bpy.data.objects.new('hc',cd); co.location=(23.5,-26.5,11.2); co.rotation_euler=(c-co.location).to_track_quat('-Z','Y').to_euler(); s.collection.objects.link(co); s.camera=co; "
                "s.render.engine='CYCLES'; s.cycles.device='CPU'; s.cycles.samples=48; s.cycles.use_adaptive_sampling=True; s.cycles.use_denoising=True; "
                "s.render.resolution_x=1280; s.render.resolution_y=720; s.render.resolution_percentage=100; "
                "s.render.image_settings.file_format='PNG'; s.render.image_settings.color_mode='RGB'; "
                "s.view_settings.view_transform='AgX'; s.view_settings.look='AgX - Medium High Contrast'; "
                f"s.render.filepath={str(cin_out)!r}; bpy.ops.render.render(write_still=True)"
            ),
        ]
        subprocess.run(cin_cmd, cwd=str(REPO_ROOT), check=True)
        cin_note = f"Rendered: `cinematic_ignition/{cin_out.name}`"

    # 9. Stage modular WB-3 Workbench (`workbench/`) + showcase_manifest.json + Skill 4 physics summary into 05_web_glb/
    _copy_workbench(d_web)
    manifest_doc = {
        "schema_version": "1.0.0",
        "workbench_version": "4.1-wb3",
        "physics_summary": "physics_summary.json",
        "asset_count": len(manifest_assets),
        "assets": manifest_assets,
    }
    (d_web / "showcase_manifest.json").write_text(json.dumps(manifest_doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (d_web / "physics_summary.json").write_text(json.dumps(physics_bundle, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (d_phys / "physics_summary_all_assets.json").write_text(json.dumps(physics_bundle, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # 10. Write categorized README_LOCAL_RESULTS.md
    rows_md = "\n".join(
        f"| `{r['key']}` | {r['parts']} | {r['std_tris']:,} / {r['hero_tris']:,} | {r['articulations']} | {r['bundle_kb']} KB | {r['glb_mb']} MB (`{r['nodes']}`) | {r['mass_kg']:,.1f} kg (tip `{r['tip_deg']}°`) |"
        for r in summary_rows
    )
    readme = f"""# Sulawesi 03 Planetary Engine — Standardized Showcase Archive (`v4.1-wb3`)

Generated deterministically by `examples/reproduce_planetary_engine_demo.py`, strictly mirroring the `output/jet-engine-demo/` directory convention and powered by all 4 orthogonal Skills (`procedural-3d-build`, `compute-render`, `asset-realtime-delivery`, `engineering-simulation`) + top-level `workbench/`.

## Asset & Verification Matrix (4 Independent Assets / {sum(r['parts'] for r in summary_rows)} Semantic Parts / {sum(r['articulations'] for r in summary_rows)} Verified Articulations)

| Asset | Parts | Standard / Hero Tris | Articulations | Bundle Zip | Three.js GLB (Nodes) | Skill 4 Tier S1 Mass & Stability |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
{rows_md}

- **Multi-Asset Base Scene (`05_web_glb/sulawesi03_base_scene.glb`)**: `{scene_asm['unique_assets_built']}` unique assets → `{scene_asm['instances_placed']}` grounded instances (`{scene_asm['unique_mesh_datablocks']}` unique mesh datablocks shared across `{scene_asm['total_mesh_objects']}` mesh objects, **`{scene_asm['instancing_reuse_ratio']}×` zero-copy instancing reuse**).

## Directory Structure
- `01_blueprint/` — Deterministic 3-view CAD SVG blueprints for all 4 parametric assets, plus multi-page blueprint (`sulawesi03_multipage/`) and lightweight `web` 3D→2D HLR engineering drawing (`sulawesi03_2d_hlr/`).
- `02_reports/` — Complete JSON audit logs (L1 v1.2 contracts, L2 standard & hero geometry/interface/articulation sweeps, L2.5 render QA, bundle manifests, Skill 2 frame manifests, Skill 3 GLB budget verification, and 16-instance base scene assembly).
- `03_previews/` — Categorized multi-view material, clay, section-color, crown/shoulder close-up renders & 26-badge callout sheet.
- `04_renders/` — Skill 2 sharded Cycles turntable frames (`turntable_frames/`, 4/4 verified) + optional Hero `shot_mode` plasma ignition still ({cin_note}).
- `05_web_glb/` — Self-contained zero-build **WB-3 Interactive Workbench v4.1** (`index.html`, `styles/`, `js/`, `showcase_manifest.json`), all 5 `.glb` deliverables, v1.2 `parts.json` contracts, `build_bundle_*.zip`, and Skill 4 `physics_summary.json`.
- `06_physics_analysis/` — Skill 4 Tier S1 (`run_rigid_body_kinematics.py`) contract-validated `simulation-job.json`, `simulation-result.json`, `physics_review.json`, and watertight `.STL` handoff meshes (`stl_for_fea/`, zero fabricated values).

## Launch Interactive WB-3 Workbench Locally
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
    parser.add_argument("--include-cinematic", action="store_true", help="Also render hero shot_mode heavy-ion plasma ignition still")
    parser.add_argument("--reuse-previews", action="store_true")
    parser.add_argument("--blender-bin", type=str, default=None)
    args = parser.parse_args()
    run_demo(
        REPO_ROOT / args.out_dir,
        include_cinematic=args.include_cinematic,
        reuse_previews=args.reuse_previews,
        blender_bin=args.blender_bin,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
