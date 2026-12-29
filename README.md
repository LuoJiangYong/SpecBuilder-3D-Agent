<div align="center">

# SpecBuilder-3D-Agent

**Contract-First, Asset-as-Code, Compute-, Simulation- & Delivery-Orthogonal Multi-Agent Engineering Suite for Hard-Surface 3D**

**English** · [简体中文](README.zh-CN.md) · **[🌐 Live Interactive 3D Viewer (GitHub Pages)](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=sulawesi03)** · [Viewer v3.1 Gallery](docs/showcase/VIEWER_GALLERY.md) · [Jet Engine Gallery](docs/showcase/GALLERY.md) · [Benchmarks](docs/showcase/README.md) · [Constitution (`AGENTS.md`)](AGENTS.md)

[![Quality Gate](https://github.com/LuoJiangYong/SpecBuilder-3D-Agent/actions/workflows/ci.yml/badge.svg)](https://github.com/LuoJiangYong/SpecBuilder-3D-Agent/actions/workflows/ci.yml)
[![Tests](https://img.shields.io/badge/tests-120%2F120%20passing-brightgreen)](scripts/run_tests.py)
[![Python](https://img.shields.io/badge/python-3.11%2B%20stdlib--only-blue)](contracts/README.md)
[![Blender](https://img.shields.io/badge/Blender-4.5%20%7C%205.3%20headless-orange)](examples/README.md)
[![Modal GPU](https://img.shields.io/badge/cloud%20GPU-Modal%20A10G%20%2F%20L4-purple)](skills/compute-render/adapters/modal.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

<br/>

> **Build a 454,204-triangle afterburning turbofan from a `44.4 KB` deterministic Python code bundle** — L1/L2 verified for zero collisions & zero floating parts, rendered into a **15-second 30fps 1080p film** across 18 Modal `NVIDIA A10G` shards for **`$2.04 USD`** (**59× faster than local CPU**), and delivered as a **`4.16 MB` Cycles-baked Three.js exploded GLB**.

<a href="https://github.com/LuoJiangYong/SpecBuilder-3D-Agent/releases/download/v0.4.4-showcase/jet_engine_v44_cinema_15s_30fps_with_sfx.mp4">
  <img src="docs/showcase/img/hero_preview.gif" alt="Jet Engine v4.4 Cinema — 4-Shot Montage Preview (Click for Full 1080p 30fps Film with SFX)" width="820" />
</a>

**🎬 [Watch / Download Full 15s 1080p 30fps Cinema Film (with Turbofan SFX, 18.3 MB)](https://github.com/LuoJiangYong/SpecBuilder-3D-Agent/releases/download/v0.4.4-showcase/jet_engine_v44_cinema_15s_30fps_with_sfx.mp4)** · **🔄 [10s 360° Orbit Film (19.8 MB)](https://github.com/LuoJiangYong/SpecBuilder-3D-Agent/releases/download/v0.4.4-showcase/jet_engine_v4_360_1080p_24fps.mp4)** · **⚡ [4.16 MB Baked Three.js GLB](https://github.com/LuoJiangYong/SpecBuilder-3D-Agent/releases/download/v0.4.4-showcase/jet_engine_v4_baked.glb)**

**🖼️ [Explore Complete Gallery: All 9 Clay White-Models + 5 Cinema Stills + 4 Three.js Views →](docs/showcase/GALLERY.md)** · **📐 [Stage 0B CAD Blueprint (SVG)](docs/showcase/jet_engine_blueprint.svg)**

</div>

---

## Interactive WebGL Viewer v3.1 — 4+1 Industrial Layout Presets & Multi-Asset Flagship Suite

> **NEW**: Zero-build Three.js engineering console ([`examples/threejs-viewer/index.html`](examples/threejs-viewer/index.html)) powering the **Sulawesi 03 Planetary Engine Multi-Asset Suite** (**4 independent parametric assets / 50 semantic parts / 9 verified articulations / 16-instance permafrost base scene with `2.92×` zero-copy reuse**). Features **4+1 switchable layout presets**, **6-chapter Multi-Angle Auto-Tour**, **2-way 2D SVG schematic sync**, **3D→2D leader-line callouts**, **Ghost-Wire shading**, **real PCF ground shadows**, and **exact Blender watertight rigid-body & BVH joint-clearance telemetry**.

**🌐 Click any preview below to launch the Live Real-Time 3D WebGL Viewer directly in your browser (GitHub Pages)** · **[🎬 Auto-Tour Mode](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=sulawesi03&tour=1)** · **[🖼️ Static Gallery & CAD Blueprints →](docs/showcase/VIEWER_GALLERY.md)**

| 1. `sand` — Warm Sand Technical Monograph (Default) | 2. `monograph` — Cool Alabaster + 3D Leader Callouts |
| :---: | :---: |
| [<img src="docs/showcase/img/viewer_v3_01_sand.jpg" alt="Launch Preset 1 Sand Live in Browser" width="410"/>](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=sulawesi03) | [<img src="docs/showcase/img/viewer_v3_02_monograph.jpg" alt="Launch Preset 2 Monograph Live in Browser" width="410"/>](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=monograph&asset=sulawesi03) |
| **[▶ Launch `sand` Live](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=sulawesi03)** · Warm `#EDE6D6` · 2-way 7-fold SVG · real physics (`4/4 CLEAR`) | **[▶ Launch `monograph` Live](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=monograph&asset=sulawesi03)** · Alabaster `#ECEEF0` · `150.0 TW` KPI · 7 live 3D→2D callouts |

| 3. `lab` — Blueprint CAD Workbench + Ghost-Wire | 4. `kinematics` — Live 40% Exploded Teardown & Log |
| :---: | :---: |
| [<img src="docs/showcase/img/viewer_v3_03_lab_cad.jpg" alt="Launch Preset 3 Lab CAD Live in Browser" width="410"/>](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=lab&asset=sulawesi03) | [<img src="docs/showcase/img/viewer_v3_04_kinematics.jpg" alt="Launch Preset 4 Kinematics Live in Browser" width="410"/>](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=kinematics&asset=sulawesi03&explode=40) |
| **[▶ Launch `lab` Live](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=lab&asset=sulawesi03)** · Drafting grid · corner reticles · donut gauge · Ghost-Wire shell | **[▶ Launch `kinematics` Live](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=kinematics&asset=sulawesi03&explode=40)** · Putty off-white · floor reticle · live command log · 40% exploded |

| Bonus · `night` + Heavy-Ion Plasma Ignition | Multi-Asset Switcher · CN-373 (`12P`) & Command Crawler (`8P`) |
| :---: | :---: |
| [<img src="docs/showcase/img/viewer_v3_05_night_ignition.jpg" alt="Launch Night Plasma Ignition Live in Browser" width="410"/>](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=night&asset=sulawesi03&ignition=1) | [<img src="docs/showcase/img/viewer_v3_07_cn373.jpg" alt="Launch CN-373 Ore Hauler Live in Browser" width="410"/>](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=cn373) |
| **[▶ Launch `night` Ignition](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=night&asset=sulawesi03&ignition=1)** · **[▶ Auto-Tour](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=sulawesi03&tour=1)** | **[▶ CN-373 (`12P`)](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=cn373)** · **[▶ Crawler (`8P`)](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=crawler)** · **[▶ Base Scene (`16`)](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=base_scene)** · **[▶ Jet Engine](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=monograph&asset=jet_engine)** |

---

## End-to-End Visual Pipeline (Zero Binary Bloat in Git)

Every image below is deterministically compiled from pure Python + JSON contracts (`44.4 KB` total) — **no `.blend`, `.glb`, `.zip`, or `.mp4` is ever committed to Git**.

| 1. Stage 0B CAD Blueprint (SVG) | 2. L2 Studio Clay Acceptance (9 Views) | 3. Modal GPU 15s Cinema Film | 4. Three.js Live Exploded GLB |
| :---: | :---: | :---: | :---: |
| [<img src="docs/showcase/jet_engine_blueprint.svg" alt="Stage 0B CAD Blueprint SVG" width="210"/>](docs/showcase/jet_engine_blueprint.svg) | [<img src="docs/showcase/img/clay_01_q_front.jpg" alt="Industrial Clay White Model" width="210"/>](docs/showcase/GALLERY.md#2-industrial-clay-white-model-acceptance-pack-all-9-views) | [<img src="docs/showcase/img/cinema_05_hangar_epic.jpg" alt="Modal A10G Cinema Render" width="210"/>](docs/showcase/GALLERY.md#1-cinema-film-keyframes-all-5-1080p-shots) | [<img src="docs/showcase/img/threejs_02_exploded_85.jpg" alt="Three.js 85% Exploded Teardown" width="210"/>](docs/showcase/GALLERY.md#3-threejs-real-time-webgl-semantic-teardown-all-4-views) |
| Pure math 3-view SVG straight from `parts.json` (`18 KB`) | `454,204` hero tris · **0 collisions · 0 floating · 0 non-manifold** | 450 frames @ 30fps · 36 live flaps · 6 Mach diamonds · **`$2.04`** | `4.16 MB` · `21,368` tris · `10` draw calls · `14/14` semantic nodes |

---

## Why SpecBuilder-3D-Agent? (Five First Principles)

Most AI-to-3D workflows fail on industrial/mechanical assemblies because 2D images lose depth, monolithic prompts cause parts to intersect, GB-sized `.blend` files cannot scale across cloud GPUs, and self-review suffers from confirmation bias. [`AGENTS.md`](AGENTS.md) enforces five non-negotiable engineering axioms:

1. **Contract Before Geometry** — Never generate meshes directly from natural language. Compile specs into a machine-verified [`parts.json`](contracts/schemas/parts.schema.json) (coordinate frame, bounds, interfaces, triangle budgets, dependency DAG) and pass L1 math collision checks + Stage 0B CAD SVG blueprint before writing any geometry code.
2. **Asset-as-Code & Determinism** — Headless, idempotent Python/`bmesh` modules + `deterministic_seed` + file `sha256` manifest are the source of truth. `.blend`, `.glb`, and `.png`/`.mp4` are pure build artifacts. Any cloud worker reproduces identical geometry from a `44.4 KB` `build_bundle.zip`.
3. **Spatial Isolation & Incremental DAG** — Divide assemblies by physical envelopes (`sections/s10..s40`). Lead owns contracts; Builders own only their section envelope; edits recompute only affected subgraphs via [`dag_impact.py`](skills/procedural-3d-build/scripts/dag_impact.py).
4. **Epistemic Isolation & Verification Funnel** — Strict write/verify separation across rising-cost gates: **L1** static math (`0s`, `$0`) → **L2** headless Blender BVH collision, floating-gap & manifold audit → **L3** leak-proof blind A/B visual judge.
5. **Orthogonal Skills (Zero Cross-Skill References)** — Four physically independent Agent Skills communicating **only** through pure data contracts in [`contracts/`](contracts/README.md). Automated CI verifies that **deleting any three skills leaves the remaining skill 100% runnable**.

```text
[Reference Images / Orthographic Specs / Parametric Variables]
                  │
                  ▼  contracts/schemas/parts.schema.json (v1.2 + GD&T + Parameters)
┌──────────────────────────────────────────────────────────────────────────┐
│ Skill 1: skills/procedural-3d-build/                         [ready]     │
│ 5 Controllable Loops (L0..L4) · 10 Decoupled Reviewers · Rev Time-Travel │
│ Blender Mesh & OpenCASCADE/Build123d B-Rep · 3D→2D HLR SVG & Layered DXF │
│ WB-2/3 Local Interactive Workbench Bridge (127.0.0.1 SSE + Live Patch)   │
└──────────────────────────────────────────────────────────────────────────┘
                  │
                  ▼  contracts/schemas/build-bundle.schema.json / .STEP / .STL
    ┌─────────────┼──────────────────────────┐
    ▼             ▼                          ▼
┌───────────────────────────┐ ┌─────────────────────────────┐ ┌────────────────────────────────┐
│ Skill 2: compute-render/  │ │ Skill 3:                    │ │ Skill 4:                       │
│ [ready: local + modal]    │ │ asset-realtime-delivery/    │ │ engineering-simulation/        │
│ Sharded Render + CFR MP4  │ │ [ready: threejs_glb + bake] │ │ [ready: Blender BVH + CalculiX]│
│ Mandatory auto_teardown   │ │ Semantic GLB + Showcase Pack│ │ Real Gmsh/CCX FEA → Auto-Patch │
└───────────────────────────┘ └─────────────────────────────┘ └────────────────────────────────┘
                                                                             │
                                         design_patch (engineering-review) ──┘  (Closed-Loop rev_N → rev_N+1)
```

---

## Deterministic Code-Engineering & Real FEA Closed Loop (v1.2 / WB-2/3)

- **Parametric Variable Graph & 5 Controllable Loops (`L0`–`L4`)**: [`parts.json` v1.2](contracts/schemas/parts.schema.json) adds sandboxed formula variables (`parameters`), datum planes/curves, GD&T `tolerance_chains`, and append-only revision snapshots (`rev_0000`, `rev_0001`, …) with parameter locking (`lock-param`) and time-travel rollback (`rewind`).
- **10 Decoupled Multi-Agent Reviewer Plugins**: [`skills/procedural-3d-build/reviewers/registry.json`](skills/procedural-3d-build/reviewers/registry.json) covers concept art, cross-view, CAD blueprint, geometry, contour, physics, material, lighting, stress FEA, and render pipeline — aggregated with Hard-Veto & `>1.5`-spread arbitration via [`score_aggregator.py`](skills/procedural-3d-build/scripts/score_aggregator.py).
- **Real 3D→2D Engineering Drawings**: Headless Blender HLR/section SVG ([`export_2d_drawing_blender.py`](skills/procedural-3d-build/scripts/export_2d_drawing_blender.py)) and OpenCASCADE B-Rep → layered R2018 `.DXF` + `.SVG` ([`export_2d_drawing_brep.py`](skills/procedural-3d-build/scripts/export_2d_drawing_brep.py)).
- **Real Open-Source B-Rep + CalculiX FEA Reverse-Patch Loop (`STRICT_REAL_SOLVE`)**: Verified end-to-end on [`examples/cantilever-bracket-brep/`](examples/cantilever-bracket-brep/parts.json) with isolated `Build123d + ezdxf + Gmsh + CalculiX ccx` (zero fabricated stress values):
  - `rev_0000` (`beam_thickness_mm = 4.0 mm`, `1,129 C3D10` quadratic tetrahedra, `-1200 N` Al 6061-T6): real CalculiX `max_von_mises = 1405.89 MPa`, `min_fos = 0.196 < 2.0` → **`HARD_VETO`** → emits quantitative `design_patch` (`4.0 → 15.0 mm`).
  - `rev_0001` (`beam_thickness_mm = 15.0 mm`, `1,572 C3D10` elements, rebuilt `.STEP` & `.DXF`): real CalculiX `max_von_mises = 120.24 MPa`, `min_fos = 2.295 ≥ 2.0`, `deflection = 0.817 mm` → **`PASS`**.
- **WB-2/3 Local Interactive Workbench (`v4.0`)**: Launch [`workbench_bridge.py`](skills/procedural-3d-build/scripts/workbench_bridge.py) (`127.0.0.1` loopback, zero external dependencies) to drive live parameter sliders, lock variables, approve/reopen `L0–L4` gates, toggle reviewer plugins, rewind revisions, and hot-reload 2D blueprints & 3D viewports over SSE.

---

## Real-World Benchmarks (Local CPU vs Modal Cloud GPU)

Measured on the open-source flagship prototype [`examples/jet-engine/`](examples/jet-engine/parts.json) (**Jet Engine v4.4** — Open-Spine afterburning turbofan + heavy rail test stand + dark industrial test-cell hangar):
- **Local Machine**: Intel Core Ultra 7 155H (16C/22T), 31.5 GB RAM, CPU-only Blender `5.3.1` Cycles.
- **Cloud GPU**: Stateless ephemeral Modal containers (Blender `4.5.3 LTS` Linux x64 + `NVIDIA A10G` 24 GB CUDA), strict `budget_cap` pre-flight gate & `auto_teardown: true`.

| Stage / Workload | Measured Result | Engineering Takeaway |
| :--- | :--- | :--- |
| **L1 Contract Static Gate** | 4 sections / 10 parts / 3 interfaces, **`0` errors** | Catches bounds/budget/cycle bugs before Blender launches |
| **L2 Headless Geometry (`standard`)** | `21,368` tris (`≤ 24,000`), 45 BVH pairs **0 collisions**, **0 floating** (`0.0008–0.002 m`), **0 non-manifold** | Watertight WebGL-ready baseline |
| **L2 Headless Geometry (`hero`)** | **`454,204`** engine tris (`531K+` w/ test stand), 45 BVH pairs **0 collisions**, **0 floating**, **0 non-manifold** | Film-grade mechanical density, mathematically watertight |
| **Code Bundle (`build_bundle.zip`)** | 8 files (`parts.json` + `shot.json` + Python), **`44.4 KB`** (`45,493 B`), byte-identical SHA256 | Zero GB `.blend` uploads; instant cloud offload |
| **Local CPU 1080p 64spp (`frame_0065`)** | Build `3.53s` · **Render `123.403s / frame`** (~`15.4 hours` for 450 frames) | Proves why multi-frame cinema needs cloud GPU offload |
| **Modal `4 × A10G` (8-Frame Bench)** | Avg **`7.63s / frame`** (`frame_0065`: `7.806s`), wall **`48.75s`**, cost **`$0.0273 USD`** | **15.8× single-frame · 20.3× wall-clock speedup** |
| **Modal Gate 1 Look-Dev (5 Stills)** | `5 × A10G` 1080p 64spp (Motion Blur + Fog Glow), wall **`38.0s`**, cost **`$0.0238 USD`** | Inspect every shot for 2¢ before full render |
| **Modal Gate 2 — 15s 30fps Cinema Film** | `18` shards × `25` frames `A10G` (**450 frames**, 4-shot 7-DOF rig, 36 live flaps, 6 Mach diamonds), wall **`15m 39s`**, cost **`$2.0445 USD`**, CFR MP4 **`18.00 MB`** (`18.33 MB` w/ SFX) | **~59× faster than CPU**; 15s cinema showcase for ~$2 |
| **Skill 3 Three.js Baked GLB** | `jet_engine_v4_baked.glb`: **`4.16 MB`**, `21,368` tris, `10` draw calls, `14/14` semantic nodes (`100%`), `20` baked `512px` PBR maps | Instant browser teardown & node highlighting |

---

## Visual Highlights Preview

Click any thumbnail to open the **[Complete Visual Gallery (`docs/showcase/GALLERY.md`)](docs/showcase/GALLERY.md)** containing **all 9 studio clay white-models**, **all 5 cinema look-dev stills**, **all 4 Three.js WebGL captures**, and **direct video/GLB links**.

| Spinning 26-Blade Fan (Cycles Motion Blur) | Live 36-Flap Nozzle & Incandescent Flameholder | 6-Diamond Mach Plume & Dark Hangar |
| :---: | :---: | :---: |
| [<img src="docs/showcase/img/cinema_01_intake.jpg" alt="Shot 1 Intake Fan Motion Blur" width="280"/>](docs/showcase/GALLERY.md#1-cinema-film-keyframes-all-5-1080p-shots) | [<img src="docs/showcase/img/cinema_04_afterburner.jpg" alt="Shot 3 Nozzle Ignition" width="280"/>](docs/showcase/GALLERY.md#1-cinema-film-keyframes-all-5-1080p-shots) | [<img src="docs/showcase/img/cinema_05_hangar_epic.jpg" alt="Shot 4 Hangar Epic" width="280"/>](docs/showcase/GALLERY.md#1-cinema-film-keyframes-all-5-1080p-shots) |

| Studio Clay — Rear 3/4 Open-Spine Truss | Studio Clay — Nozzle & Turnbuckle Actuators | Three.js Live WebGL — Semantic Highlight |
| :---: | :---: | :---: |
| [<img src="docs/showcase/img/clay_02_q_rear.jpg" alt="Clay Rear 3/4" width="280"/>](docs/showcase/GALLERY.md#2-industrial-clay-white-model-acceptance-pack-all-9-views) | [<img src="docs/showcase/img/clay_06_nozzle_actuators.jpg" alt="Clay Nozzle Closeup" width="280"/>](docs/showcase/GALLERY.md#2-industrial-clay-white-model-acceptance-pack-all-9-views) | [<img src="docs/showcase/img/threejs_03_selected_nozzle.jpg" alt="Three.js Cyan Highlight" width="280"/>](docs/showcase/GALLERY.md#3-threejs-real-time-webgl-semantic-teardown-all-4-views) |

---

## Modular Installation & 1-Minute Quickstart

Compatible with **Codex, Claude Code, Antigravity, Hermes**, and any standard `SKILL.md` agent host. All scripts use **Python 3.11+ stdlib only** (optional `modal` SDK only when offloading to Modal cloud GPUs; **Blender 4.5 / 5.x** required for headless 3D execution).

### Option A: Full Monorepo Install
```bash
git clone https://github.com/LuoJiangYong/SpecBuilder-3D-Agent.git
cd SpecBuilder-3D-Agent

# Run constitutional repo checks + all 120 unit, isolation, headless Blender & FEA tests
python scripts/run_tests.py

# Option 1 — Reproduce the Sulawesi 03 Planetary Engine 4-asset categorized archive + Viewer v4.0
python examples/reproduce_planetary_engine_demo.py --out-dir output/planetary-engine-demo
python -m http.server 8765 --bind 127.0.0.1 --directory output/planetary-engine-demo/05_web_glb
# Open (Warm Sand default): http://127.0.0.1:8765/index.html?model=sulawesi03_planetary_engine.glb&parts=planetary_engine_parts.json&preset=sand&tour=1

# Option 2 — Reproduce the Jet Engine v4.4 showcase pack (blueprint, L2, previews, Cycles-baked GLB)
python examples/reproduce_jet_engine_demo.py --out-dir output/jet-engine-demo
python -m http.server 8765 --bind 127.0.0.1 --directory output/jet-engine-demo/05_web_glb
# Open: http://127.0.0.1:8765/index.html?model=jet_engine_v4_baked.glb&preset=monograph

# Option 3 — Launch WB-2/3 Local Interactive Engineering Workbench (live params, loops, reviewers, rewind)
python skills/procedural-3d-build/scripts/workbench_bridge.py --project-dir examples/cantilever-bracket-brep --port 8765
# Open: http://127.0.0.1:8765/?bridge=1
```

### Option B: Standalone Single-Skill Install (Zero Lock-In)
Because cross-skill references are strictly forbidden and enforced by CI, copy `contracts/` plus **any single skill** you need:
- Modeling, 2D Drawings, Reviewers & Local Workbench only: `contracts/` + `skills/procedural-3d-build/`
- Sharded Local / Modal GPU Rendering & MP4 Assembly only: `contracts/` + `skills/compute-render/`
- Three.js GLB Semantic Decimation, Showcase Pack & Cycles Baking only: `contracts/` + `skills/asset-realtime-delivery/`
- Headless Kinematics & Real Gmsh/CalculiX FEA Reverse-Patching only: `contracts/` + `skills/engineering-simulation/`

### Cloud GPU Rendering + CFR MP4 Assembly (Modal)
```bash
pip install "modal[api-proxy-support]"   # or `pip install modal` if no local proxy
modal setup                              # stores credentials locally in ~/.modal.toml

# 1. Zero-cost preflight & USD budget gate dry-run
python skills/compute-render/scripts/modal_runner.py render-job.json --gpu A10G --detail-tier hero --shot-mode --dry-run

# 2. Dispatch stateless KB bundle to parallel Modal GPUs (auto_teardown: true enforced)
python skills/compute-render/scripts/modal_runner.py render-job.json --gpu A10G --detail-tier hero --shot-mode --show-progress

# 3. Verify every frame & encode universal CFR H.264 MP4
python skills/compute-render/scripts/collect_frames.py render-job.json
python skills/compute-render/scripts/assemble_video.py render-job.json --fps 30 --crf 16 --output-mp4 output.mp4
```

---

## Documentation & Governance Map

- **Constitution & First Principles**: [`AGENTS.md`](AGENTS.md)
- **Interactive Viewer v3.1 (4+1 Presets) & Planetary Engine Showcase**: [`docs/showcase/VIEWER_GALLERY.md`](docs/showcase/VIEWER_GALLERY.md)
- **Jet Engine Visual Gallery (All Clay / Cinema / Three.js / Video Links)**: [`docs/showcase/GALLERY.md`](docs/showcase/GALLERY.md)
- **Measured Benchmarks & Technical Audit**: [`docs/showcase/README.md`](docs/showcase/README.md)
- **Local Demo & Examples Guide**: [`examples/README.md`](examples/README.md)
- **Pure Data Contracts (`Draft 2020-12` Schemas & Validators)**: [`contracts/README.md`](contracts/README.md)
- **Implementation Plan & Architecture Retrospective**: [`docs/implementation-plan.md`](docs/implementation-plan.md) · [`docs/architecture-retrospective-and-roadmap.md`](docs/architecture-retrospective-and-roadmap.md)

---

## Acknowledgements & License

- Headless Blender `bmesh` practices, arithmetic part inspection, anti-confirmation-bias blind review, and Open-Spine turbofan aesthetics drew inspiration from [`cth9191/blender-to-web`](https://github.com/cth9191/blender-to-web) (MIT License; note that the upstream repo does not include jet-engine `.py`/`.blend` source code — [`examples/jet-engine/`](examples/jet-engine/parts.json) here is a ground-up open-source, contract-verified, deterministically reproducible implementation).
- Released under the [MIT License](LICENSE).
