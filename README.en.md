<div align="center">

# SpecBuilder-3D-Agent

**Turning Hard-Surface 3D into Deterministic Code Engineering: Contract-First Modeling, Multi-Agent Independent Review, Real FEA Closed-Loop & Interactive WebGL Workbench**

[简体中文](README.md) · **English** · **[🌐 Live Interactive WB-3 Workbench (GitHub Pages)](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=sulawesi03&lang=en)** · **[🔥 Live FEA Closed-Loop Demo](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=bracket_fea&lang=en)** · [Workbench Gallery](docs/showcase/VIEWER_GALLERY.md) · [Jet Engine Gallery](docs/showcase/GALLERY.md) · [Benchmarks](docs/showcase/README.md) · [Constitution (`AGENTS.md`)](AGENTS.md)

[![Quality Gate](https://github.com/LuoJiangYong/SpecBuilder-3D-Agent/actions/workflows/ci.yml/badge.svg)](https://github.com/LuoJiangYong/SpecBuilder-3D-Agent/actions/workflows/ci.yml)
[![Tests](https://img.shields.io/badge/tests-121%2F121%20passing-brightgreen)](scripts/run_tests.py)
[![Skills](https://img.shields.io/badge/orthogonal%20skills-4%20independent-0f766e)](AGENTS.md)
[![Python](https://img.shields.io/badge/python-3.11%2B%20stdlib--only-blue)](contracts/README.md)
[![CAD & FEA](https://img.shields.io/badge/CAD%2FFEA-Blender%20%7C%20Build123d%20%7C%20CalculiX-orange)](skills/engineering-simulation/SKILL.md)
[![Modal GPU](https://img.shields.io/badge/cloud%20GPU-Modal%20A10G%20%2F%20L4-purple)](skills/compute-render/adapters/modal.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

<br/>

> **Concept Lock → 2D CAD Blueprints → Dual-Engine Code Modeling (Blender Mesh / OpenCASCADE B-Rep) → True 3D→2D HLR Drawings (SVG / DXF) → Real CalculiX FEA Reverse-Patch Closed Loop → 59× Cloud GPU Cinema Rendering → Interactive WB-3 Engineering Workbench.**  
> Compile a **`454,204`-triangle zero-collision afterburning turbofan** from a **`44.4 KB`** deterministic Python bundle (**15s 1080p 30fps film w/ SFX for `$2.04 USD`** on Modal `18 × A10G`), and close a real zero-license `Build123d + Gmsh + CalculiX` FEA loop (**`1405.89 MPa HARD_VETO → parametric design_patch → 120.24 MPa PASS`**).

<a href="https://github.com/LuoJiangYong/SpecBuilder-3D-Agent/releases/download/v0.4.4-showcase/jet_engine_v44_cinema_15s_30fps_with_sfx.mp4">
  <img src="docs/showcase/img/hero_preview.gif" alt="Jet Engine v4.4 Cinema — 4-Shot Montage Preview (Click for Full 1080p 30fps Film with SFX)" width="820" />
</a>

**🌐 [Launch WB-3 Interactive Workbench (7 Assets · Lighting/Textures · FEA Loop)](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=sulawesi03&lang=en)** · **🔥 [Try Live FEA Closed Loop](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=bracket_fea&lang=en)** · **🎬 [15s 1080p Film w/ SFX (18.3 MB)](https://github.com/LuoJiangYong/SpecBuilder-3D-Agent/releases/download/v0.4.4-showcase/jet_engine_v44_cinema_15s_30fps_with_sfx.mp4)** · **⚡ [4.16 MB Baked GLB](https://github.com/LuoJiangYong/SpecBuilder-3D-Agent/releases/download/v0.4.4-showcase/jet_engine_v4_baked.glb)**

</div>

---

## Why Deterministic Code Engineering Beats "Prompt-and-Pray" 3D

| Dimension | Typical Generative 3D | SpecBuilder-3D-Agent (Deterministic Code Engineering) |
| :--- | :--- | :--- |
| **Dimensional & Fit Integrity** | 2D-to-3D loses depth; intersections, floating parts, drifted scale | **Contract Before Geometry (`parts.json` v1.2)**: unified frame, GD&T tolerance chains (Worst-Case / RSS), L1 math + L2 BVH audit (**0 collisions / 0 floating / 0 non-manifold**) |
| **Localized Edits & Reproducibility** | Tweaking one dimension regenerates the entire mesh unpredictably | **Named Variable Graph + Param Locks + Incremental DAG**: edit a single parameter, recompute only impacted subgraphs, snapshot `rev_NNNN` & **Time-Travel Rewind** |
| **Review & Governance** | Self-review confirmation bias; expensive blind VLM retries | **Epistemic Isolation + 10 Decoupled Reviewer Plugins**: L1 (`0s/$0`) → L2 geometry → 10-domain scoring + **Hard-Veto** + `>1.5`-spread arbitration |
| **2D Engineering Drawings** | No structured CAD drawings for manufacturing or sign-off | **Real 2D CAD Exports**: multipage contract SVG, headless Blender true 3D→2D HLR/section SVG, and OpenCASCADE layered R2018 **`.DXF`** |
| **Physics & Stress Verification** | No mechanical verification or hallucinated stress numbers | **`STRICT_REAL_SOLVE` Real Solvers**: headless rigid-body/BVH kinematics + real **Gmsh + CalculiX FEA** emitting quantitative `design_patch` revisions |
| **Cloud Compute Offload** | Multi-GB `.blend` files stall cloud scaling; local CPU takes hours | **Stateless KB Code Bundles (`44.4 KB`)**: Modal `18 × A10G` achieves **~59× speedup** with mandatory USD budget cap & `auto_teardown: true` |
| **Interactive Workbench** | Black-box one-shot scripts with zero live control | **WB-3 Engineering Workbench v4.1**: full interactive GitHub Pages sandbox + local `127.0.0.1` SSE bridge (live param rebuild, 1-click FEA, lighting & PBR micro-textures) |

---

## Interactive WB-3 Engineering Workbench v4.1 (Live on GitHub Pages)

Zero-build Three.js console ([`examples/threejs-viewer/index.html`](examples/threejs-viewer/index.html)) featuring **ZH / EN 1-click language switch**, **GitHub Pages Interactive Sandbox** (no backend required), and **Local `workbench_bridge.py` Live Loop**:

- **7 Switchable Assets**: Sulawesi 03 Planetary Engine (`26P`), CN-373 Ore Hauler (`12P`), Permafrost Relay Pylon (`4P`), UEG Command Crawler (`8P`), 16-Instance Base Scene, Jet Engine v4.4 (`10P`), and **`07 · Cantilever Bracket FEA Closed-Loop (B-Rep)`**.
- **6 Right-Side Engineering Drawers**: **`Plan`** (2-way 2D sync), **`SVG`** (pre-compiled 2D CAD blueprints for every asset + full-screen lightbox), **`Params`** (live sliders, lock/unlock, shared datum evaluation, auto-3D rebuild), **`Look`** (5 studio lighting rigs + 11 lighting & offline procedural PBR micro-texture controls + CAD creases), **`Review`** (3D hotspot pins, Hard-Veto & **`Apply & Rebuild`**), **`Loops`** (5 controllable Loop gates, 10 reviewer toggles & `rev_N` time-travel rewind).

| 1. `rev_0000` (`4 mm`) Real CalculiX FEA `HARD_VETO` | 2. `rev_0001+` (`15 mm`) 1-Click Patch Rebuild → `PASS` |
| :---: | :---: |
| [<img src="docs/showcase/img/wb3_01_fea_veto.jpg" alt="WB-3 FEA Hard Veto Live Demo" width="410"/>](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=bracket_fea&lang=en) | [<img src="docs/showcase/img/wb3_02_fea_pass.jpg" alt="WB-3 FEA Pass & Brushed Metal Live Demo" width="410"/>](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=bracket_fea&tab=review&lang=en) |
| **[▶ Launch FEA Closed Loop (Pages)](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=bracket_fea&lang=en)** · Red 3D root stress pin (`1405.89 MPa`) · Click **`Apply & Rebuild`** to thicken the beam live | **[▶ Launch Look-Dev & Micro-Textures](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=bracket_fea&tab=look&lang=en)** · Stress drops to `120.24 MPa` (`FoS 2.30`) · `PASS 9.5/10` · Brushed Metal + CAD Creases |

| 3. Live Parameters, Locks & Shared Datum Evaluation | 4. Flagship Multi-Asset · Sulawesi 03 (4+1 Presets & Auto-Tour) |
| :---: | :---: |
| [<img src="docs/showcase/img/wb3_03_params_zh.jpg" alt="WB-3 Live Parameters Panel" width="410"/>](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=bracket_fea&tab=params&lang=en) | [<img src="docs/showcase/img/viewer_v3_01_sand.jpg" alt="Sulawesi 03 Warm Sand Monograph" width="410"/>](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=sulawesi03&lang=en) |
| **[▶ Open Params Drawer](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=bracket_fea&tab=params&lang=en)** · Contract display labels · Live `root_section_modulus` evaluation (`1125.0`) | **[▶ Sulawesi 03](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=sulawesi03&lang=en)** · **[▶ Auto-Tour](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=sulawesi03&tour=1&lang=en)** · **[▶ Night Ignition](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=night&asset=sulawesi03&ignition=1&lang=en)** · **[▶ Jet Engine](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=monograph&asset=jet_engine&lang=en)** |

> 🖼️ **[Explore Full WB-3 Workbench Gallery (All 4+1 Presets, CN-373, Crawler & Blueprints) →](docs/showcase/VIEWER_GALLERY.md)**

---

## 4 Orthogonal Skills, 5 Controllable Loops & 10 Reviewer Plugins

Governed by [`AGENTS.md`](AGENTS.md) with CI-enforced **Zero Cross-Skill References**: deleting any three skills leaves the remaining skill 100% runnable over [`contracts/`](contracts/README.md).

```text
[Reference Images / Art Direction / Parametric Specifications]
                  │
                  ▼  contracts/schemas/parts.schema.json (v1.2 Variables / Datums / GD&T)
┌──────────────────────────────────────────────────────────────────────────────┐
│ Skill 1: skills/procedural-3d-build/                               [ready]   │
│ · 5 User-Controllable Loops (L0 Visual → L1 Blueprint → L2 Build → L3 → L4) │
│ · 10 Decoupled Multi-Agent Reviewers (Hard-Veto + >1.5 Spread Arbitration)  │
│ · Dual Modeling Engines: Blender Mesh & OpenCASCADE / Build123d B-Rep CAD    │
│ · True 3D→2D HLR Drawings (Blender SVG & OpenCASCADE Layered R2018 .DXF)     │
│ · WB-3 Local Workbench Bridge (127.0.0.1 SSE + Whitelisted Hooks + Rewind)   │
└──────────────────────────────────────────────────────────────────────────────┘
                  │
                  ▼  contracts/schemas/build-bundle.schema.json / .STEP / .STL
    ┌─────────────┼───────────────────────────┐
    ▼             ▼                           ▼
┌───────────────────────────┐ ┌─────────────────────────────┐ ┌────────────────────────────────┐
│ Skill 2: compute-render/  │ │ Skill 3:                    │ │ Skill 4:                       │
│ [ready: local + modal]    │ │ asset-realtime-delivery/    │ │ engineering-simulation/        │
│ Sharded Render + CFR MP4  │ │ [ready: threejs_glb + bake] │ │ [ready: Blender BVH + CalculiX]│
│ Budget Gate & auto_teardown│ │ Semantic GLB + Showcase Pack│ │ Real Gmsh/CCX FEA → Auto-Patch │
└───────────────────────────┘ └─────────────────────────────┘ └────────────────────────────────┘
                                                                             │
                                          design_patch (engineering-review) ─┘ (rev_N → rev_N+1 Closed Loop)
```

---

## Real Open-Source B-Rep + CalculiX FEA Closed Loop (Measured)

Verified end-to-end on [`examples/cantilever-bracket-brep/`](examples/cantilever-bracket-brep/parts.json) (Al 6061-T6 cantilever bracket, yield `276 MPa`, `-1200 N` tip load, target `FoS ≥ 2.0`) using an isolated zero-license stack (`Build123d 0.12.0` + `cadquery-ocp` + `ezdxf 1.4.4` + `Gmsh 4.13.1` + `CalculiX ccx 2.22`, zero fabricated numbers):

| Revision | `beam_thickness_mm` | Solid Volume / `.DXF` | CalculiX Mesh (`C3D10`) | Peak von Mises | Min `FoS` | Max Deflection | Verdict & Closed-Loop Action |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **`rev_0000`** | `4.0 mm` | `25,500 mm³` / `55.6 KB` | `1,129` elems / `2,417` nodes | **`1405.89 MPa`** | **`0.196`** (`< 2.0`) | `36.96 mm` | **`HARD_VETO`** → emits `design_patch` (`4.0 → 15.0 mm`) |
| **`rev_0001`** | `15.0 mm` | `58,500 mm³` / `55.5 KB` | `1,572` elems / `3,129` nodes | **`120.24 MPa`** | **`2.295`** (`≥ 2.0`) | `0.82 mm` | **`PASS`** (`.STEP` / `.DXF` / `.GLB` / FEA synced) |

---

## Flagship Visual Pipeline & Modal Cloud GPU Benchmarks

Measured on [`examples/jet-engine/`](examples/jet-engine/parts.json) (**Jet Engine v4.4**, Local Intel Core Ultra 7 155H CPU vs Modal ephemeral `NVIDIA A10G` CUDA containers with `auto_teardown: true`):

| 1. Stage 0B Blueprint (SVG) | 2. L2 Studio Clay (9 Views) | 3. Modal GPU 15s Film | 4. Three.js Exploded GLB |
| :---: | :---: | :---: | :---: |
| [<img src="docs/showcase/jet_engine_blueprint.svg" alt="Stage 0B CAD Blueprint" width="210"/>](docs/showcase/jet_engine_blueprint.svg) | [<img src="docs/showcase/img/clay_01_q_front.jpg" alt="Industrial Clay White Model" width="210"/>](docs/showcase/GALLERY.md#2-industrial-clay-white-model-acceptance-pack-all-9-views) | [<img src="docs/showcase/img/cinema_05_hangar_epic.jpg" alt="Modal A10G Cinema Film" width="210"/>](docs/showcase/GALLERY.md#1-cinema-film-keyframes-all-5-1080p-shots) | [<img src="docs/showcase/img/threejs_02_exploded_85.jpg" alt="Three.js Exploded Teardown" width="210"/>](docs/showcase/GALLERY.md#3-threejs-real-time-webgl-semantic-teardown-all-4-views) |
| Pure math `18 KB` SVG | `454,204` tris · **0 collisions** | 450 frames @ 30fps · **`$2.04`** | `4.16 MB` · `14/14` semantic nodes |

| Stage / Workload | Measured Result | Engineering Takeaway |
| :--- | :--- | :--- |
| **Deterministic Bundle (`build_bundle.zip`)** | 8 files, **`44.4 KB`**, byte-identical SHA256 | Instant cloud offload; zero GB `.blend` uploads |
| **Local CPU (1080p 64spp)** | Build `3.53s` · **Render `123.403s / frame`** (~`15.4 hours` for 450 frames) | Proves multi-frame cinema belongs on cloud GPUs |
| **Modal `4 × A10G` (8-Frame Bench)** | Avg **`7.63s / frame`**, wall **`48.75s`**, cost **`$0.0273 USD`** | **15.8× single-frame · 20.3× wall-clock speedup** |
| **Modal Gate 2 — 15s 30fps Film** | `18 × A10G` × `25` frames (**450 frames**), wall **`15m 39s`**, **`$2.0445 USD`**, `18.33 MB` MP4 w/ SFX | **~59× faster than local CPU** |
| **Sulawesi 03 Multi-Asset Suite** | **4 parametric assets / 50 semantic parts / 9 verified joints / 16-instance base scene (`2.92×` reuse)** | Full scene-scale assembly & rigid-body telemetry |

---

## 1-Minute Quickstart

Compatible with **Codex, Claude Code, Antigravity, Hermes**, and any `SKILL.md` host. Core framework uses **Python 3.11+ stdlib only**.

### Option A: Full Monorepo & Local WB-3 Workbench
```bash
git clone https://github.com/LuoJiangYong/SpecBuilder-3D-Agent.git
cd SpecBuilder-3D-Agent

# 1. Run constitutional repo checks + all 121 unit, 4-skill isolation, Blender & real FEA tests
python scripts/run_tests.py

# 2. Launch WB-3 Local Interactive Engineering Workbench (live params, locks, 2D SVG, look-dev, 5-loop & rewind)
python skills/procedural-3d-build/scripts/workbench_bridge.py --project-dir examples/cantilever-bracket-brep --port 8765
# Open: http://127.0.0.1:8765/?bridge=1&lang=en
# (Pass --rebuild-cmd and --simulate-cmd to wire whitelisted Build123d / CalculiX live closed-loop hooks)

# 3. Build the zero-dependency GitHub Pages interactive site locally
python scripts/build_pages_site.py --out-dir output/pages-preview --fetch-releases
python -m http.server 8766 --bind 127.0.0.1 --directory output/pages-preview
# Open: http://127.0.0.1:8766/?preset=sand&asset=bracket_fea&lang=en
```

### Option B: Standalone Single-Skill Install (Zero Lock-In)
Copy `contracts/` plus **any single skill** you need:
- Modeling, 2D Drawings, 10 Reviewers & Local Workbench: `contracts/` + `skills/procedural-3d-build/`
- Sharded Local / Modal GPU Rendering & CFR MP4: `contracts/` + `skills/compute-render/`
- Three.js GLB Semantic Decimation, Showcase Pack & Cycles Baking: `contracts/` + `skills/asset-realtime-delivery/`
- Headless Kinematics & Real Gmsh/CalculiX FEA Reverse-Patching: `contracts/` + `skills/engineering-simulation/`

---

## Documentation & License

- **Constitution**: [`AGENTS.md`](AGENTS.md) · **Contracts (`Draft 2020-12`)**: [`contracts/README.md`](contracts/README.md)
- **WB-3 Workbench v4.1 Gallery**: [`docs/showcase/VIEWER_GALLERY.md`](docs/showcase/VIEWER_GALLERY.md) · **Jet Engine Gallery**: [`docs/showcase/GALLERY.md`](docs/showcase/GALLERY.md) · **Benchmarks**: [`docs/showcase/README.md`](docs/showcase/README.md)
- **Examples**: [`examples/README.md`](examples/README.md) · **Architecture & Plan**: [`docs/implementation-plan.md`](docs/implementation-plan.md) · [`docs/architecture-retrospective-and-roadmap.md`](docs/architecture-retrospective-and-roadmap.md)
- Released under the [MIT License](LICENSE). Open-Spine turbofan aesthetics & headless `bmesh` practices drew inspiration from [`cth9191/blender-to-web`](https://github.com/cth9191/blender-to-web) (MIT).
