# SpecBuilder-3D-Agent — Complete Visual Gallery / 完整成品视觉画廊

[← Back to English README](../../README.md) · [← 返回中文 README](../../README.zh-CN.md) · **[Interactive Viewer v3.1 (4+1 Presets) & Planetary Engine Gallery →](VIEWER_GALLERY.md)** · [Benchmarks & Audit (`docs/showcase/README.md`)](README.md)

> Every visual asset below was deterministically compiled from the **`44.4 KB`** open-source code bundle [`examples/jet-engine/`](../../examples/jet-engine/parts.json) (**Jet Engine v4.4**, `454,204` hero engine triangles, **0 collisions / 0 floating / 0 non-manifold**). Full-resolution `.mp4` films and the `.glb` deliverable are hosted cleanly as GitHub Release assets (`v0.4.4-showcase`) so Git history stays lightweight.

---

## 0. Full-HD Cinema Films & Interactive GLB (GitHub Release `v0.4.4-showcase`)

| Deliverable | Spec | Cloud Cost / Speed | Direct Link |
| :--- | :--- | :--- | :--- |
| **🎬 15s Flagship Cinema Film (with Synced Turbofan SFX)** | `1920×1080` · `30.0fps CFR` · `450 frames` · `18.33 MB` · H.264 + 48kHz Stereo AAC | Modal `18 × A10G` · `15m 39s` (**~59× vs CPU**) · **`$2.04 USD`** | **[▶ Watch / Download MP4](https://github.com/LuoJiangYong/SpecBuilder-3D-Agent/releases/download/v0.4.4-showcase/jet_engine_v44_cinema_15s_30fps_with_sfx.mp4)** |
| **🔄 10s Seamless 360° Orbit Film** | `1920×1080` · `24.0fps` · `240 frames` · `19.76 MB` · H.264 | Modal `10 × A10G` · `10m 30s` (**~50× vs CPU**) · **`$0.77 USD`** | **[▶ Watch / Download MP4](https://github.com/LuoJiangYong/SpecBuilder-3D-Agent/releases/download/v0.4.4-showcase/jet_engine_v4_360_1080p_24fps.mp4)** |
| **⚡ Cycles PBR-Baked Three.js GLB** | `21,368` tris · `10` draw calls · `14/14` semantic nodes · `20` baked `512px` maps · `4.16 MB` | Headless Blender 5.3.1 local export (`< 20s`) | **[⬇ Download GLB](https://github.com/LuoJiangYong/SpecBuilder-3D-Agent/releases/download/v0.4.4-showcase/jet_engine_v4_baked.glb)** |

---

## 1. Cinema Film Keyframes (All 5 1080p Shots)

Rendered on **5 parallel Modal `NVIDIA A10G` GPUs** in **`38.0s`** for **`$0.0238 USD`** (Cycles CUDA, `64 samples`, AgX, real physical Motion Blur, DoF & Compositor Fog Glow).

| Shot 1 (`f0045` · `1.5s`) — Intake Fan Motion Blur | Shot 2 (`f0135` · `4.5s`) — Copper Harnesses & Bellows Flyby |
| :---: | :---: |
| ![Shot 1 Intake Awaken](img/cinema_01_intake.jpg) | ![Shot 2 Mechanical Flyby](img/cinema_02_pipes.jpg) |
| *Worm's-eye dolly push-in · 26 wide-chord titanium blades with real Cycles sub-frame motion blur* | *High-dive broadside tracking slider · razor-sharp focus on 6-tube copper harnesses, 10-fold bellows & CNC clamps* |

| Shot 3a (`f0225` · `7.5s`) — Pre-Ignition Nozzle & Glow | Shot 3b (`f0315` · `10.5s`) — Live 36-Flap Expansion & Ignition |
| :---: | :---: |
| ![Shot 3a Pre-Ignition](img/cinema_03_pre_ignition.jpg) | ![Shot 3b Full Afterburner Ignition](img/cinema_04_afterburner.jpg) |
| *Iridescent heat-blued 3-step shingled flaps + 18 turnbuckle linkages opening as internal liner heats up* | *36 flaps & pushrods fully expanded · 3-ring incandescent V-gutter flameholder visible inside blazing supersonic core* |

<div align="center">

**Shot 4 (`f0405` · `13.5s`) — Dark Industrial Test-Cell Hangar & 6-Diamond Mach Shock Chain**

![Shot 4 Dark Hangar Epic](img/cinema_05_hangar_epic.jpg)

*Wide 32mm crane pullback revealing oiled concrete floor reflections, matte yellow safety perimeter markings, weathered nitrogen cylinders, steel blast-wall columns, and 6 elongated Mach shock diamonds inside a translucent violet-blue shear sheath.*

</div>

---

## 2. Industrial Clay White-Model Acceptance Pack (All 9 Views)

Geometry-only studio clay inspection pack verifying silhouette, mechanical density, actuator linkages, rail test-stand seating, section separation, and watertight mesh topology (**`454,204` hero engine tris · `531,720` w/ test stand · 0 collisions · 0 floating · 0 non-manifold**).

| 01 · Front 3/4 Open-Spine Profile | 02 · Rear 3/4 Nozzle & Truss Cage | 03 · Full Side Orthographic Profile |
| :---: | :---: | :---: |
| ![Clay 01 Front 3/4](img/clay_01_q_front.jpg) | ![Clay 02 Rear 3/4](img/clay_02_q_rear.jpg) | ![Clay 03 Side Profile](img/clay_03_side_profile.jpg) |

| 04 · Closeup: Bellmouth & 26-Blade Fan | 05 · Closeup: Copper Pipes, Bellows & AGB | 06 · Closeup: Nozzle Flaps & Turnbuckles |
| :---: | :---: | :---: |
| ![Clay 04 Intake Fan](img/clay_04_intake_fan.jpg) | ![Clay 05 Tubes and AGB](img/clay_05_tubes_agb.jpg) | ![Clay 06 Nozzle Actuators](img/clay_06_nozzle_actuators.jpg) |

| 07 · Closeup: Heavy Rail Test Stand & HPU | 08 · Diagnostic: 4-Section Color Coding | 09 · Diagnostic: Watertight Wireframe |
| :---: | :---: | :---: |
| ![Clay 07 Rail Test Stand](img/clay_07_test_stand.jpg) | ![Clay 08 Section Colors](img/clay_08_section_colors.jpg) | ![Clay 09 Wireframe Topology](img/clay_09_wireframe.jpg) |

---

## 3. Three.js Real-Time WebGL Semantic Teardown (All 4 Views)

Live captures from [`examples/threejs-viewer/index.html`](../../examples/threejs-viewer/index.html) loading `jet_engine_v4_baked.glb` (`4.16 MB`, `21,368` tris, `10` draw calls, `14/14` semantic nodes, `20` embedded Cycles-baked PBR maps).

| 01 · Assembled `0%` (Studio PMREM Reflections) | 02 · Semantic Exploded Teardown `85%` |
| :---: | :---: |
| ![Three.js Assembled](img/threejs_01_assembled.jpg) | ![Three.js Exploded 85%](img/threejs_02_exploded_85.jpg) |

| 03 · Interactive Semantic Node Highlight (`nozzle_petals_ring`) | 04 · Real-Time Wireframe Engineering Topology |
| :---: | :---: |
| ![Three.js Selected Nozzle](img/threejs_03_selected_nozzle.jpg) | ![Three.js Wireframe](img/threejs_04_wireframe.jpg) |

---

## 4. Stage 0B Deterministic 3-View CAD Blueprint (SVG)

Generated purely by math from [`examples/jet-engine/parts.json`](../../examples/jet-engine/parts.json) via [`render_blueprint_svg.py`](../../skills/procedural-3d-build/scripts/render_blueprint_svg.py) (`18.0 KB`, zero AI hallucination dimensions, 100% locked to L1/L2 numerical bounds).

![Stage 0B Jet Engine CAD Blueprint](jet_engine_blueprint.svg)
