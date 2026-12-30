"""Zero-Git-bloat GitHub Pages static site builder for SpecBuilder-3D-Agent WB-3 Workbench.

Pure Python 3.11+ standard library only. Runs both in `.github/workflows/pages.yml`
and locally for offline Pages verification (`--skip-releases`):
  - Copies `examples/threejs-viewer/index.html` -> `<out>/index.html`
  - Copies pure JSON contracts -> `<out>/contracts/`
  - Generates deterministic 2D CAD SVG blueprints for every showcase asset -> `<out>/drawings/`
  - Synthesizes binary glTF 2.0 `.glb` models (`cantilever_bracket_rev0.glb` @ 4mm &
    `cantilever_bracket_rev1.glb` @ 15mm) directly from `parts.json` parameters -> `<out>/models/`
  - Emits real measured CalculiX FEA review artifacts (rev_0000 HARD_VETO & rev_0001 PASS)
    for GitHub Pages closed-loop playback -> `<out>/reviews/`
  - Optionally generates `docs/showcase/cantilever_bracket_blueprint.svg` (`--sync-showcase-svg`)
"""

from __future__ import annotations

import argparse
import copy
import importlib.util
import json
import shutil
import struct
import sys
import urllib.request
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
WORKBENCH_DIR = REPO_ROOT / "workbench"
VIEWER_HTML = WORKBENCH_DIR / "index.html"
BLUEPRINT_SCRIPT = REPO_ROOT / "skills" / "procedural-3d-build" / "scripts" / "render_blueprint_svg.py"

RELEASE_PE = "https://github.com/LuoJiangYong/SpecBuilder-3D-Agent/releases/download/v0.5.0-planetary-engine"
RELEASE_JET = "https://github.com/LuoJiangYong/SpecBuilder-3D-Agent/releases/download/v0.4.4-showcase"

RELEASE_MODELS: list[tuple[str, str]] = [
    (f"{RELEASE_PE}/sulawesi03_planetary_engine.glb", "models/sulawesi03_planetary_engine.glb"),
    (f"{RELEASE_PE}/cn373_ore_hauler.glb", "models/cn373_ore_hauler.glb"),
    (f"{RELEASE_PE}/permafrost_relay_pylon.glb", "models/permafrost_relay_pylon.glb"),
    (f"{RELEASE_PE}/ueg_command_crawler.glb", "models/ueg_command_crawler.glb"),
    (f"{RELEASE_PE}/sulawesi03_base_scene.glb", "models/sulawesi03_base_scene.glb"),
    (f"{RELEASE_PE}/physics_summary.json", "data/physics_summary.json"),
    (f"{RELEASE_JET}/jet_engine_v4_baked.glb", "models/jet_engine_v4_baked.glb"),
]


def _load_blueprint_mod() -> Any:
    spec = importlib.util.spec_from_file_location("pages_bp", str(BLUEPRINT_SCRIPT))
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["pages_bp"] = mod
    spec.loader.exec_module(mod)
    return mod


def _box_mesh_arrays(
    xmin: float, xmax: float, ymin: float, ymax: float, zmin: float, zmax: float
) -> tuple[list[tuple[float, float, float]], list[tuple[float, float, float]], list[tuple[float, float]], list[int]]:
    """Build 24-vertex, 12-triangle axis-aligned box in glTF +Y up meters with exact face normals & UVs."""
    faces = [
        # +X
        ((1.0, 0.0, 0.0), [(xmax, ymin, zmax), (xmax, ymin, zmin), (xmax, ymax, zmin), (xmax, ymax, zmax)]),
        # -X
        ((-1.0, 0.0, 0.0), [(xmin, ymin, zmin), (xmin, ymin, zmax), (xmin, ymax, zmax), (xmin, ymax, zmin)]),
        # +Y
        ((0.0, 1.0, 0.0), [(xmin, ymax, zmax), (xmax, ymax, zmax), (xmax, ymax, zmin), (xmin, ymax, zmin)]),
        # -Y
        ((0.0, -1.0, 0.0), [(xmin, ymin, zmin), (xmax, ymin, zmin), (xmax, ymin, zmax), (xmin, ymin, zmax)]),
        # +Z
        ((0.0, 0.0, 1.0), [(xmin, ymin, zmax), (xmax, ymin, zmax), (xmax, ymax, zmax), (xmin, ymax, zmax)]),
        # -Z
        ((0.0, 0.0, -1.0), [(xmax, ymin, zmin), (xmin, ymin, zmin), (xmin, ymax, zmin), (xmax, ymax, zmin)]),
    ]
    positions: list[tuple[float, float, float]] = []
    normals: list[tuple[float, float, float]] = []
    uvs: list[tuple[float, float]] = []
    indices: list[int] = []
    uv_quad = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    for nrm, verts in faces:
        base = len(positions)
        for v, uv in zip(verts, uv_quad):
            positions.append(v)
            normals.append(nrm)
            uvs.append(uv)
        indices.extend([base, base + 1, base + 2, base, base + 2, base + 3])
    return positions, normals, uvs, indices


def write_bracket_glb(parts_spec: dict[str, Any], out_glb: Path) -> dict[str, Any]:
    """Deterministically compile parametric cantilever bracket to a valid binary glTF 2.0 (.glb) using stdlib only."""
    pmap = {
        p["id"]: float(p["value"])
        for p in parts_spec.get("parameters", [])
        if isinstance(p, dict) and "id" in p and isinstance(p.get("value"), (int, float))
    }
    beam_len = pmap.get("beam_length_mm", 100.0) / 1000.0
    beam_w = pmap.get("beam_width_mm", 30.0) / 1000.0
    beam_t = pmap.get("beam_thickness_mm", 4.0) / 1000.0
    flange_t = pmap.get("flange_thickness_mm", 10.0) / 1000.0
    flange_h = pmap.get("flange_height_mm", 45.0) / 1000.0

    # CAD (+Z up) -> glTF (+Y up): X->X, Z->Y, -Y->Z
    parts_defs = [
        (
            "wall_mount_flange",
            (0.0, flange_t, 0.0, flange_h, -beam_w * 0.5, beam_w * 0.5),
            [164 / 255.0, 176 / 255.0, 189 / 255.0, 1.0],
        ),
        (
            "cantilever_beam_body",
            (flange_t, flange_t + beam_len, 0.0, beam_t, -beam_w * 0.5, beam_w * 0.5),
            [196 / 255.0, 208 / 255.0, 220 / 255.0, 1.0],
        ),
    ]

    bin_buf = bytearray()
    buffer_views: list[dict[str, Any]] = []
    accessors: list[dict[str, Any]] = []
    materials: list[dict[str, Any]] = []
    meshes: list[dict[str, Any]] = []
    nodes: list[dict[str, Any]] = []

    def _append_chunk(raw: bytes, target: int) -> int:
        while len(bin_buf) % 4 != 0:
            bin_buf.append(0)
        offset = len(bin_buf)
        bin_buf.extend(raw)
        bv_idx = len(buffer_views)
        buffer_views.append({"buffer": 0, "byteOffset": offset, "byteLength": len(raw), "target": target})
        return bv_idx

    for idx, (name, bounds, rgba) in enumerate(parts_defs):
        pos, nrm, uvs, inds = _box_mesh_arrays(*bounds)
        pos_bytes = b"".join(struct.pack("<3f", *p) for p in pos)
        nrm_bytes = b"".join(struct.pack("<3f", *n) for n in nrm)
        uv_bytes = b"".join(struct.pack("<2f", *u) for u in uvs)
        ind_bytes = b"".join(struct.pack("<H", i) for i in inds)

        bv_pos = _append_chunk(pos_bytes, 34962)
        bv_nrm = _append_chunk(nrm_bytes, 34962)
        bv_uv = _append_chunk(uv_bytes, 34962)
        bv_ind = _append_chunk(ind_bytes, 34963)

        pmin = [min(p[c] for p in pos) for c in range(3)]
        pmax = [max(p[c] for p in pos) for c in range(3)]

        acc_pos = len(accessors)
        accessors.append({"bufferView": bv_pos, "componentType": 5126, "count": len(pos), "type": "VEC3", "min": pmin, "max": pmax})
        acc_nrm = len(accessors)
        accessors.append({"bufferView": bv_nrm, "componentType": 5126, "count": len(nrm), "type": "VEC3"})
        acc_uv = len(accessors)
        accessors.append({"bufferView": bv_uv, "componentType": 5126, "count": len(uvs), "type": "VEC2"})
        acc_ind = len(accessors)
        accessors.append({"bufferView": bv_ind, "componentType": 5123, "count": len(inds), "type": "SCALAR"})

        materials.append(
            {
                "name": f"{name}_al_6061_t6",
                "pbrMetallicRoughness": {
                    "baseColorFactor": rgba,
                    "metallicFactor": 0.84,
                    "roughnessFactor": 0.30,
                },
            }
        )
        meshes.append(
            {
                "name": name,
                "primitives": [
                    {
                        "attributes": {"POSITION": acc_pos, "NORMAL": acc_nrm, "TEXCOORD_0": acc_uv},
                        "indices": acc_ind,
                        "material": idx,
                    }
                ],
            }
        )
        nodes.append({"name": name, "mesh": idx})

    while len(bin_buf) % 4 != 0:
        bin_buf.append(0)

    gltf_doc = {
        "asset": {"version": "2.0", "generator": "SpecBuilder-3D-Agent pages stdlib glb"},
        "scene": 0,
        "scenes": [{"name": "cantilever_bracket_brep", "nodes": list(range(len(nodes)))}],
        "nodes": nodes,
        "meshes": meshes,
        "materials": materials,
        "buffers": [{"byteLength": len(bin_buf)}],
        "bufferViews": buffer_views,
        "accessors": accessors,
    }
    json_bytes = json.dumps(gltf_doc, separators=(",", ":")).encode("utf-8")
    while len(json_bytes) % 4 != 0:
        json_bytes += b" "

    total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_buf)
    header = struct.pack("<3I", 0x46546C67, 2, total_len)
    chunk0 = struct.pack("<2I", len(json_bytes), 0x4E4F534A) + json_bytes
    chunk1 = struct.pack("<2I", len(bin_buf), 0x004E4942) + bytes(bin_buf)

    out_glb.parent.mkdir(parents=True, exist_ok=True)
    out_glb.write_bytes(header + chunk0 + chunk1)
    return {"path": str(out_glb), "bytes": total_len, "beam_thickness_mm": round(beam_t * 1000.0, 2)}


def _build_measured_fea_reviews() -> tuple[dict[str, Any], dict[str, Any]]:
    """Real measured Gmsh + CalculiX ccx 2.22 FEA reports from Batch H host verification."""
    rev0 = {
        "schema_version": "1.0.0",
        "review_id": "sim_fea_cantilever_rev0",
        "project_id": "cantilever_bracket_brep",
        "stage": "stage3_simulation",
        "round": 1,
        "reviewer_id": "stress_fea_solver",
        "domain": "stress_fea",
        "verdict": "HARD_VETO",
        "overall_score": 1.0,
        "criteria_scores": {"safety_factor_margin": 1.0, "stiffness_deflection": 1.0},
        "hard_vetoes": [
            {
                "code": "FOS_BELOW_TARGET",
                "part_id": "cantilever_bracket_body",
                "message": "Minimum safety factor 0.20 < target 2.00 (peak von Mises 1405.89 MPa vs Al 6061-T6 yield 276.0 MPa; 1,129 C3D10 elements)",
            }
        ],
        "spatial_findings": [
            {
                "part_id": "cantilever_bracket_body",
                "severity": "critical",
                "observation": "Real CalculiX C3D10 peak von Mises stress 1405.89 MPa (FoS=0.20, deflection 36.96 mm) at root node 1260",
                "world_xyz": [10.0, 0.0, 4.0],
            }
        ],
        "design_patches": [
            {
                "patch_id": "fea_reinforce_beam_thickness_mm",
                "target_param": "beam_thickness_mm",
                "operation": "set",
                "new_value": 15.0,
                "rationale": "Real CalculiX FEA measured peak von Mises=1405.89 MPa (FoS=0.20 < target 2.00, max_defl=36.959 mm); reinforce beam_thickness_mm 4.0 -> 15.0 mm.",
            }
        ],
        "spatial_overlays": [
            {
                "kind": "stress_hotspot",
                "label": "Peak 1406MPa (FoS 0.20)",
                "world_xyz": [10.0, 0.0, 4.0],
                "severity": "critical",
                "part_id": "cantilever_bracket_body",
                "value": 1405.89,
                "unit": "MPa",
            }
        ],
        "evidence_files": [],
    }
    rev1 = {
        "schema_version": "1.0.0",
        "review_id": "sim_fea_cantilever_rev1",
        "project_id": "cantilever_bracket_brep",
        "stage": "stage3_simulation",
        "round": 2,
        "reviewer_id": "stress_fea_solver",
        "domain": "stress_fea",
        "verdict": "PASS",
        "overall_score": 9.5,
        "criteria_scores": {"safety_factor_margin": 9.76, "stiffness_deflection": 9.0},
        "hard_vetoes": [],
        "spatial_findings": [
            {
                "part_id": "cantilever_bracket_body",
                "severity": "minor",
                "observation": "Real CalculiX C3D10 peak von Mises stress reduced to 120.24 MPa (FoS=2.30 >= 2.00, deflection 0.817 mm; 1,572 C3D10 elements) at node 694",
                "world_xyz": [12.1109, 9.8949, 15.0],
            }
        ],
        "design_patches": [],
        "spatial_overlays": [
            {
                "kind": "stress_hotspot",
                "label": "Peak 120MPa (FoS 2.30)",
                "world_xyz": [12.1109, 9.8949, 15.0],
                "severity": "info",
                "part_id": "cantilever_bracket_body",
                "value": 120.24,
                "unit": "MPa",
            }
        ],
        "evidence_files": [],
    }
    return rev0, rev1


def build_pages_site(
    out_dir: Path,
    *,
    fetch_releases: bool = False,
    sync_showcase_svg: bool = False,
) -> dict[str, Any]:
    bp_mod = _load_blueprint_mod()
    out_dir = out_dir.resolve()
    for sub in ("models", "contracts", "drawings", "reviews", "data"):
        (out_dir / sub).mkdir(parents=True, exist_ok=True)
    (out_dir / ".nojekyll").write_text("", encoding="utf-8")

    # 1. Copy modular WB-3 interactive workbench (index.html + styles/ + js/)
    shutil.copy2(VIEWER_HTML, out_dir / "index.html")
    for static_sub in ("styles", "js"):
        src_sub = WORKBENCH_DIR / static_sub
        dst_sub = out_dir / static_sub
        if src_sub.is_dir():
            shutil.copytree(src_sub, dst_sub, dirs_exist_ok=True)

    # 2. Contracts + deterministic 2D CAD SVG blueprints for every showcase asset
    contract_sources = [
        ("sulawesi03", REPO_ROOT / "examples" / "planetary-engine" / "parts.json", "planetary_engine_parts.json", "sulawesi03_blueprint.svg"),
        ("cn373", REPO_ROOT / "examples" / "cn373-ore-hauler" / "parts.json", "cn373_parts.json", "cn373_blueprint.svg"),
        ("pylon", REPO_ROOT / "examples" / "permafrost-relay-pylon" / "parts.json", "pylon_parts.json", "pylon_blueprint.svg"),
        ("crawler", REPO_ROOT / "examples" / "ueg-command-crawler" / "parts.json", "crawler_parts.json", "crawler_blueprint.svg"),
        ("jet_engine", REPO_ROOT / "examples" / "jet-engine" / "parts.json", "jet_engine_parts.json", "jet_engine_blueprint.svg"),
    ]
    drawings_built: list[str] = []
    for _key, src_parts, dst_parts_name, dst_svg_name in contract_sources:
        shutil.copy2(src_parts, out_dir / "contracts" / dst_parts_name)
        parts_obj = json.loads(src_parts.read_text(encoding="utf-8"))
        bp_mod.render_blueprint_svg(parts_obj, output_svg=out_dir / "drawings" / dst_svg_name)
        drawings_built.append(f"drawings/{dst_svg_name}")

    # 3. Cantilever Bracket B-Rep + Real CalculiX FEA Closed-Loop (rev_0000 @ 4mm & rev_0001 @ 15mm)
    bracket_src = REPO_ROOT / "examples" / "cantilever-bracket-brep" / "parts.json"
    bracket_r0 = json.loads(bracket_src.read_text(encoding="utf-8"))
    bracket_r1 = copy.deepcopy(bracket_r0)
    for p in bracket_r1.get("parameters", []):
        if p.get("id") == "beam_thickness_mm":
            p["value"] = 15.0

    (out_dir / "contracts" / "cantilever_bracket_rev0_parts.json").write_text(
        json.dumps(bracket_r0, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (out_dir / "contracts" / "cantilever_bracket_rev1_parts.json").write_text(
        json.dumps(bracket_r1, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    bp_mod.render_blueprint_svg(bracket_r0, output_svg=out_dir / "drawings" / "cantilever_bracket_rev0.svg")
    bp_mod.render_blueprint_svg(bracket_r1, output_svg=out_dir / "drawings" / "cantilever_bracket_rev1.svg")
    drawings_built.extend(["drawings/cantilever_bracket_rev0.svg", "drawings/cantilever_bracket_rev1.svg"])

    if sync_showcase_svg:
        shutil.copy2(
            out_dir / "drawings" / "cantilever_bracket_rev0.svg",
            REPO_ROOT / "docs" / "showcase" / "cantilever_bracket_blueprint.svg",
        )

    glb0 = write_bracket_glb(bracket_r0, out_dir / "models" / "cantilever_bracket_rev0.glb")
    glb1 = write_bracket_glb(bracket_r1, out_dir / "models" / "cantilever_bracket_rev1.glb")

    rev0_json, rev1_json = _build_measured_fea_reviews()
    (out_dir / "reviews" / "cantilever_bracket_rev0_review.json").write_text(
        json.dumps(rev0_json, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (out_dir / "reviews" / "cantilever_bracket_rev1_review.json").write_text(
        json.dumps(rev1_json, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    # 4. Emit contract-driven showcase_manifest.json for zero-hardcoding workbench discovery
    manifest_doc = {
        "schema_version": "1.0.0",
        "workbench_version": "4.1-wb3",
        "physics_summary": "data/physics_summary.json",
        "asset_count": 7,
        "assets": [
            {
                "asset_id": "sulawesi03",
                "label": "01 · Sulawesi 03 Planetary Engine (26 parts)",
                "glb": "models/sulawesi03_planetary_engine.glb",
                "parts_spec": "contracts/planetary_engine_parts.json",
                "blueprint_svg": "drawings/sulawesi03_blueprint.svg",
            },
            {
                "asset_id": "cn373",
                "label": "02 · CN-373 Heavy Ore Hauler (12 parts)",
                "glb": "models/cn373_ore_hauler.glb",
                "parts_spec": "contracts/cn373_parts.json",
                "blueprint_svg": "drawings/cn373_blueprint.svg",
            },
            {
                "asset_id": "pylon",
                "label": "03 · Permafrost Relay Pylon (4 parts)",
                "glb": "models/permafrost_relay_pylon.glb",
                "parts_spec": "contracts/pylon_parts.json",
                "blueprint_svg": "drawings/pylon_blueprint.svg",
            },
            {
                "asset_id": "crawler",
                "label": "04 · UEG Command Crawler (8 parts)",
                "glb": "models/ueg_command_crawler.glb",
                "parts_spec": "contracts/crawler_parts.json",
                "blueprint_svg": "drawings/crawler_blueprint.svg",
            },
            {
                "asset_id": "base_scene",
                "label": "05 · Sulawesi 03 Base Scene (16 instances)",
                "glb": "models/sulawesi03_base_scene.glb",
                "blueprint_svg": "drawings/sulawesi03_blueprint.svg",
            },
            {
                "asset_id": "jet_engine",
                "label": "06 · Jet Engine v4.4 Turbofan (10 parts)",
                "glb": "models/jet_engine_v4_baked.glb",
                "parts_spec": "contracts/jet_engine_parts.json",
                "blueprint_svg": "drawings/jet_engine_blueprint.svg",
            },
            {
                "asset_id": "bracket_fea",
                "label": "07 · Cantilever Bracket B-Rep + CalculiX FEA",
                "glb": "models/cantilever_bracket_rev0.glb",
                "parts_spec": "contracts/cantilever_bracket_rev0_parts.json",
                "blueprint_svg": "drawings/cantilever_bracket_rev0.svg",
                "blueprint_svg_rev1": "drawings/cantilever_bracket_rev1.svg",
                "review_json": "reviews/cantilever_bracket_rev0_review.json",
                "review_json_rev1": "reviews/cantilever_bracket_rev1_review.json",
            },
        ],
    }
    (out_dir / "showcase_manifest.json").write_text(
        json.dumps(manifest_doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    # 5. Optionally fetch GitHub Release GLBs & physics summary (used in GitHub Pages CI)
    downloaded: list[str] = []
    if fetch_releases:
        for url, rel in RELEASE_MODELS:
            dest = out_dir / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            req = urllib.request.Request(url, headers={"User-Agent": "SpecBuilder-3D-Agent-Pages/4.1"})
            with urllib.request.urlopen(req, timeout=60) as resp:
                dest.write_bytes(resp.read())
            downloaded.append(rel)

    return {
        "ok": True,
        "out_dir": str(out_dir),
        "manifest_path": "showcase_manifest.json",
        "drawings_built": drawings_built,
        "bracket_glbs": [glb0, glb1],
        "reviews_built": ["reviews/cantilever_bracket_rev0_review.json", "reviews/cantilever_bracket_rev1_review.json"],
        "release_assets_downloaded": downloaded,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build zero-Git-bloat GitHub Pages static site for SpecBuilder-3D-Agent.")
    parser.add_argument("--out-dir", type=Path, required=True, help="Output directory (e.g. _site)")
    parser.add_argument("--fetch-releases", action="store_true", help="Download flagship .glb & physics assets from GitHub Releases")
    parser.add_argument("--sync-showcase-svg", action="store_true", help="Also copy cantilever_bracket_blueprint.svg into docs/showcase/")
    args = parser.parse_args(argv)

    rep = build_pages_site(args.out_dir, fetch_releases=args.fetch_releases, sync_showcase_svg=args.sync_showcase_svg)
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
