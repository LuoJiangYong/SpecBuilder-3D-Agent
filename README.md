<div align="center">

# SpecBuilder-3D-Agent

**把硬表面 3D 建模做成确定性代码工程：契约驱动、多智能体独立评审、真实 FEA 应力反改闭环与实时交互工程工作台**

**简体中文** · [English](README.en.md) · **[🌐 在线体验 WB-3 交互工作台 (GitHub Pages)](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=sulawesi03)** · **[🔥 直达 FEA 应力反改闭环](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=bracket_fea)** · [WB-3 工作台画廊](docs/showcase/VIEWER_GALLERY.md) · [涡扇大片画廊](docs/showcase/GALLERY.md) · [实测基准](docs/showcase/README.md) · [治理宪法 (`AGENTS.md`)](AGENTS.md)

[![Quality Gate](https://github.com/LuoJiangYong/SpecBuilder-3D-Agent/actions/workflows/ci.yml/badge.svg)](https://github.com/LuoJiangYong/SpecBuilder-3D-Agent/actions/workflows/ci.yml)
[![Tests](https://img.shields.io/badge/tests-121%2F121%20passing-brightgreen)](scripts/run_tests.py)
[![Skills](https://img.shields.io/badge/orthogonal%20skills-4%20independent-0f766e)](AGENTS.md)
[![Python](https://img.shields.io/badge/python-3.11%2B%20%E7%BA%AF%E6%A0%87%E5%87%86%E5%BA%93-blue)](contracts/README.md)
[![CAD & FEA](https://img.shields.io/badge/CAD%2FFEA-Blender%20%7C%20Build123d%20%7C%20CalculiX-orange)](skills/engineering-simulation/SKILL.md)
[![Modal GPU](https://img.shields.io/badge/%E4%BA%91%E7%AB%AF%20GPU-Modal%20A10G%20%2F%20L4-purple)](skills/compute-render/adapters/modal.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

<br/>

> **从概念定妆 → 2D 工程蓝图 → 双引擎代码建模（Blender Mesh / OpenCASCADE B-Rep）→ 3D→2D 消隐图纸（SVG / DXF）→ 真实 CalculiX 有限元应力反改闭环 → Modal 云端 59× GPU 渲染 → WB-3 实时交互工作台**。  
> 仅凭 **`44.4 KB`** 确定性 Python 代码包即可编出 **`454,204` 面零碰撞加力涡扇**，**`$2.04 USD`** 云端出 **15 秒 1080p 30fps 有声大片**；零授权开源 `Build123d + Gmsh + CalculiX` 实机跑通 **`1405.89 MPa HARD_VETO → 自动加厚反改 → 120.24 MPa PASS`** 全自动工程闭环。

<a href="https://github.com/LuoJiangYong/SpecBuilder-3D-Agent/releases/download/v0.4.4-showcase/jet_engine_v44_cinema_15s_30fps_with_sfx.mp4">
  <img src="docs/showcase/img/hero_preview.gif" alt="Jet Engine v4.4 电影大片四镜混剪预览（点击观看完整 1080p 30fps 有声成片）" width="820" />
</a>

**🌐 [立即打开 GitHub Pages 交互工作台（7 资产 + 光影微纹理 + FEA 闭环）](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=sulawesi03)** · **🔥 [直达悬臂支架 FEA 反改闭环](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=bracket_fea)** · **🎬 [15s 1080p 有声大片 (18.3 MB)](https://github.com/LuoJiangYong/SpecBuilder-3D-Agent/releases/download/v0.4.4-showcase/jet_engine_v44_cinema_15s_30fps_with_sfx.mp4)** · **⚡ [4.16 MB 烘焙 GLB](https://github.com/LuoJiangYong/SpecBuilder-3D-Agent/releases/download/v0.4.4-showcase/jet_engine_v4_baked.glb)**

</div>

---

## 为什么不是“AI 抽卡 3D”？核心工程优势对比

| 维度 | 传统 AI 文生/图生 3D | SpecBuilder-3D-Agent（确定性代码工程） |
| :--- | :--- | :--- |
| **尺度与配合精度** | 2D 视角丢失深度，装配体频繁穿模、悬空、比例失控 | **契约先于几何（`parts.json` v1.2）**：统一坐标系、公差链（Worst-Case / RSS）、L1 数学碰撞 + L2 无头 BVH 体检，**0 碰撞 / 0 悬空 / 0 非流形** |
| **局部修改与复现** | 改一个尺寸整模型重抽卡，无法精确控制单参数 | **命名参数图 + 变量锁 + 增量 DAG**：改单一参数精确重算受影响子图，支持 `rev_NNNN` 快照与 **时光机回滚（Rewind）** |
| **质量评审机制** | 生成者自查存在确认偏误，单次视觉模型成本高 | **写审分离 + 10 个解耦评审插件**：L1（0s/$0）→ L2 几何 → 10 维度独立打分 + **Hard-Veto 一票否决** + `>1.5` 分歧仲裁 |
| **2D 工程图纸** | 无结构化图纸，难以对接制造与审图 | **双向 2D 工程图**：契约多页蓝图 SVG、无头 Blender 真 3D→2D HLR/剖视图 SVG、OpenCASCADE 分层 R2018 **`.DXF`** |
| **物理与应力仿真** | 几乎无真实力学验证，或纯 LLM 编造应力数字 | **`STRICT_REAL_SOLVE` 真实求解器**：无头刚体运动学扫掠 + 真实 **Gmsh + CalculiX FEA**，超标自动输出定量 `design_patch` 反改图纸与 3D |
| **算力分发与交付** | GB 级 `.blend` 难同步、本地渲染动辄十余小时 | **KB 级源码包（`44.4 KB`）无状态上云**：Modal 18×A10G **提速 ~59×**，强制预算上限与 `auto_teardown: true` |
| **人机交互工作台** | 一次性黑盒脚本，过程不可见、不可插手 | **WB-3 实时工程工作台 v4.1**：GitHub Pages 零安装全交互 + 本地 `127.0.0.1` SSE 桥接（调参即重编 3D、一键 FEA、光照/微纹理实时微调） |

---

## 全新 · WB-3 实时工程工作台 v4.1（GitHub Pages 直接可玩）

零构建 Three.js 实时工程工作台（[`examples/threejs-viewer/index.html`](examples/threejs-viewer/index.html)）已全面升级为 **默认中文无衬线 + `中 / EN` 一键切换**，内置 **GitHub Pages 静态全交互沙箱（免部署直接体验完整闭环）** 与 **本地 `workbench_bridge.py` 真机实时联动**：

- **7 套一键切换资产**：苏拉威西 03 行星发动机（26 件）、CN-373 重型运矿车（12 件）、极地信号塔（4 件）、极地指挥车（8 件）、16 实例冰原基地场景、Jet Engine v4.4 烘焙涡扇（10 件），以及新增 **`07 · 悬臂支架 FEA 闭环 (B-Rep)`**。
- **6 大右侧工程抽屉**：**`平面`**（2D 双向联动）、**`蓝图`**（全资产预编译 2D SVG + 全屏放大检视）、**`参数`**（实时中文参数滑块、变量锁定、共享基准公式求值、自动重编 3D）、**`光影`**（5 套棚拍灯光 + 11 项光照与离线程序化 PBR 表面微纹理 + CAD 锐边折痕）、**`评审`**（3D 空间热点 Pin、硬否决与 **`应用并重编 3D`** 一键反改）、**`闭环`**（5-Loop 门禁审批、10 评审插件开关与 `rev_N` 时光机回滚）。

| 1. `rev_0000`（`4 mm`）真实 FEA 一票否决 (`HARD_VETO`) | 2. `rev_0001+`（`15 mm`）一键应用补丁重编 + 转绿 (`PASS`) |
| :---: | :---: |
| [<img src="docs/showcase/img/wb3_01_fea_veto.jpg" alt="WB-3 FEA 一票否决在线体验" width="410"/>](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=bracket_fea) | [<img src="docs/showcase/img/wb3_02_fea_pass.jpg" alt="WB-3 FEA 通过与微纹理在线体验" width="410"/>](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=bracket_fea&tab=review) |
| **[▶ 在线体验 FEA 闭环（Pages 沙箱）](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=bracket_fea)** · 红色 3D 根部应力 Pin（`1405.89 MPa`）· 点击 **`应用并重编 3D`** 当场加厚悬臂梁 | **[▶ 在线体验光影与微纹理面板](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=bracket_fea&tab=look)** · 应力降至 `120.24 MPa`（`FoS 2.30`）· `通过 PASS 9.5/10` · 金属拉丝 + CAD 折痕 |

| 3. 中文实时参数调节、变量锁与共享基准求值 | 4. 旗舰多资产 · 苏拉威西 03（4+1 工业版式 + 自动漫游） |
| :---: | :---: |
| [<img src="docs/showcase/img/wb3_03_params_zh.jpg" alt="WB-3 中文参数面板" width="410"/>](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=bracket_fea&tab=params) | [<img src="docs/showcase/img/viewer_v3_01_sand.jpg" alt="苏拉威西 03 浅米色工程志" width="410"/>](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=sulawesi03) |
| **[▶ 直达参数面板](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=bracket_fea&tab=params)** · 契约中文 `label` · `悬臂梁长度/宽度/厚度` · 共享基准实时求值（`1125.0`） | **[▶ 苏拉威西 03](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=sulawesi03)** · **[▶ 自动漫游](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=sulawesi03&tour=1)** · **[▶ 极夜点火](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=night&asset=sulawesi03&ignition=1)** · **[▶ 涡扇](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=monograph&asset=jet_engine)** · **[▶ EN](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=bracket_fea&lang=en)** |

> 🖼️ **[查看完整 WB-3 工作台画廊（全部 4+1 版式、CN-373、极地指挥车与蓝图）→](docs/showcase/VIEWER_GALLERY.md)**

---

## 四正交独立 Skill 架构、可控 Loop 与多智能体评审

本仓库由治理宪法 [`AGENTS.md`](AGENTS.md) 强制守护五大第一性原理与 **跨 Skill 零引用铁律**——CI 自动化隔离测试验证：**删除任意三个 Skill 目录后，剩余单个 Skill 仍可基于 [`contracts/`](contracts/README.md) 独立运行**。

```text
[参考图 / 美术方向 / 参数化规格需求]
                  │
                  ▼  contracts/schemas/parts.schema.json (v1.2 变量图 / 基准 / GD&T 公差链)
┌──────────────────────────────────────────────────────────────────────────────┐
│ Skill 1: skills/procedural-3d-build/                               [ready]   │
│ · 5 个用户可控 Loop (L0 视觉定妆 → L1 蓝图 → L2 建模出图 → L3 仿真 → L4 渲染) │
│ · 10 个解耦多智能体评审插件 (Hard-Veto + >1.5 分歧仲裁) + 并发写入围栏         │
│ · 双引擎建模：Blender Mesh 视觉装配 + Build123d/OpenCASCADE 精密 B-Rep CAD    │
│ · 真 3D→2D 消隐图纸 (Blender HLR/剖面 SVG & OpenCASCADE 分层 R2018 .DXF)     │
│ · WB-3 本地实时工程工作台桥接器 (127.0.0.1 SSE + 白名单重编/仿真钩子 + 回滚)  │
└──────────────────────────────────────────────────────────────────────────────┘
                  │
                  ▼  contracts/schemas/build-bundle.schema.json / .STEP / .STL
    ┌─────────────┼───────────────────────────┐
    ▼             ▼                           ▼
┌───────────────────────────┐ ┌─────────────────────────────┐ ┌────────────────────────────────┐
│ Skill 2: compute-render/  │ │ Skill 3:                    │ │ Skill 4:                       │
│ [ready: local + modal]    │ │ asset-realtime-delivery/    │ │ engineering-simulation/        │
│ 无状态分片渲染 + CFR MP4  │ │ [ready: threejs_glb + 烘焙] │ │ [ready: Blender BVH + CalculiX]│
│ 预算硬门禁 & auto_teardown│ │ 语义树 GLB + 通用展示打包    │ │ 真实 Gmsh/CCX FEA → 自动反改补丁│
└───────────────────────────┘ └─────────────────────────────┘ └────────────────────────────────┘
                                                                             │
                                          design_patch (engineering-review) ─┘ (rev_N → rev_N+1 真闭环)
```

### 10 个解耦可扩展独立评审插件（[`reviewers/registry.json`](skills/procedural-3d-build/reviewers/registry.json)）
由 [`score_aggregator.py`](skills/procedural-3d-build/scripts/score_aggregator.py) 统一聚合，任一环节可按需单独开关：
- **前期与图纸**：`concept_art`（概念美术）、`cross_view`（多视角一致性）、`blueprint_cad`（CAD 工程蓝图尺寸/公差）
- **几何与物理**：`geometry`（拓扑与流形）、`contour`（轮廓剪影还原）、`physics`（重心/倾覆/关节净空）、`stress_fea`（真实有限元安全系数）
- **材质与渲染**：`material`（PBR 材质表现）、`lighting`（光影构图）、`render_pipeline`（采样/色彩/交付管线）

---

## 真实开源 B-Rep + CalculiX FEA 应力反改闭环（实机实测）

基于零授权开源隔离环境（`Build123d 0.12.0` + `cadquery-ocp` + `ezdxf 1.4.4` + 官方独立 `Gmsh 4.13.1` + `CalculiX ccx 2.22`，全部位于仓库外、零 Git 污染），在 [`examples/cantilever-bracket-brep/`](examples/cantilever-bracket-brep/parts.json)（Al 6061-T6 悬臂支架，屈服强度 `276 MPa`，末端载荷 `-1200 N`，目标安全系数 `FoS ≥ 2.0`）上端到端实机跑通：

| 修订版 | 梁厚 `beam_thickness_mm` | 实体体积 / `.DXF` | CalculiX 二阶四面体 (`C3D10`) | 实测最大 Von Mises 应力 | 最小安全系数 `FoS` | 最大挠度 | 门禁判定与动作 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **`rev_0000`** | `4.0 mm` | `25,500 mm³` / `55.6 KB` | `1,129` 单元 / `2,417` 节点 | **`1405.89 MPa`** | **`0.196`** (`< 2.0`) | `36.96 mm` | **`HARD_VETO`** → 输出定量 `design_patch` (`4.0 → 15.0 mm`) |
| **`rev_0001`** | `15.0 mm` | `58,500 mm³` / `55.5 KB` | `1,572` 单元 / `3,129` 节点 | **`120.24 MPa`** | **`2.295`** (`≥ 2.0`) | `0.82 mm` | **`PASS`**（`.STEP` / `.DXF` / `.GLB` / FEA 全链同步闭合） |

---

## 旗舰视觉演进与 Modal 云端 GPU 真机基准

基于开源标杆样机 [`examples/jet-engine/`](examples/jet-engine/parts.json)（**Jet Engine v4.4**，本机 CPU Intel Ultra 7 155H vs Modal 云端无状态 `NVIDIA A10G` CUDA 容器，强制 `auto_teardown: true`）：

| 1. Stage 0B CAD 蓝图（SVG） | 2. L2 工业白模（9 视角） | 3. Modal GPU 15s 大片 | 4. Three.js 语义拆解 GLB |
| :---: | :---: | :---: | :---: |
| [<img src="docs/showcase/jet_engine_blueprint.svg" alt="Stage 0B CAD 蓝图" width="210"/>](docs/showcase/jet_engine_blueprint.svg) | [<img src="docs/showcase/img/clay_01_q_front.jpg" alt="工业级白模" width="210"/>](docs/showcase/GALLERY.md#2-industrial-clay-white-model-acceptance-pack-all-9-views) | [<img src="docs/showcase/img/cinema_05_hangar_epic.jpg" alt="Modal A10G 大片" width="210"/>](docs/showcase/GALLERY.md#1-cinema-film-keyframes-all-5-1080p-shots) | [<img src="docs/showcase/img/threejs_02_exploded_85.jpg" alt="Three.js 拆解" width="210"/>](docs/showcase/GALLERY.md#3-threejs-real-time-webgl-semantic-teardown-all-4-views) |
| 纯数学直出 `18 KB` | `454,204` 面 · **0 碰 0 悬空** | 450 帧 30fps · **`$2.04`** | `4.16 MB` · `14/14` 语义节点 |

| 阶段 / 实测任务 | 实测指标 | 工程结论 |
| :--- | :--- | :--- |
| **确定性源码包 `build_bundle.zip`** | 8 文件仅 **`44.4 KB`**，重复打包 SHA256 字节级一致 | 告别 GB 级 `.blend`，毫秒级分发上云 |
| **本机 CPU 单帧（1080p 64spp）** | 构建 `3.53s` · **渲染 `123.403s / 帧`**（450 帧需 ~`15.4 小时`） | 实证多帧电影渲染必须卸载云端 GPU |
| **Modal `4 × A10G`（8 帧基准）** | 单帧均耗 **`7.63s`**、端到端 **`48.75s`**、费用 **`$0.0273 USD`** | **单帧提速 `15.8×` · 吞吐提速 `20.3×`** |
| **Modal Gate 2 — 15s 30fps 大片** | `18 × A10G` 渲 **450 帧**，总耗时 **`15m 39s`**，实测 **`$2.0445 USD`**，CFR MP4 `18.33 MB`（含音效） | **较本机 CPU 提速 ~59×**，约 ¥15 出成片 |
| **《苏拉威西 03》多资产套件** | **4 套独立资产 / 50 语义部件 / 9 关节净空 / 16 实例场景 `2.92×` 复用** | 完整工程资产库与场景级装配验证 |

---

## 1 分钟快速上手

兼容 **Codex、Claude Code、Antigravity、Hermes** 等标准 `SKILL.md` Agent 宿主；核心框架仅依赖 **Python 3.11+ 标准库**（Blender 4.5/5.x、Build123d/CalculiX、Modal 均按需可选）。

### 方式 A：整仓克隆、全量门禁与本地 WB-3 工作台
```bash
git clone https://github.com/LuoJiangYong/SpecBuilder-3D-Agent.git
cd SpecBuilder-3D-Agent

# 1. 运行宪法边界校验 + 全部 121 项单测、4-Skill 独立删除隔离测试、Blender 与真实 FEA 闭环测试
python scripts/run_tests.py

# 2. 启动 WB-3 本地实时工程工作台（调参、变量锁、蓝图热更、光照微纹理、5-Loop 与版本回滚）
python skills/procedural-3d-build/scripts/workbench_bridge.py --project-dir examples/cantilever-bracket-brep --port 8765
# 浏览器打开：http://127.0.0.1:8765/?bridge=1
# （如需“调参 APPLY 即自动调用本机 Build123d 重编 3D + 一键跑 CalculiX FEA”，通过 --rebuild-cmd 与 --simulate-cmd 注入白名单钩子即可）

# 3. 本地一键构建零依赖 GitHub Pages 同款全交互站点
python scripts/build_pages_site.py --out-dir output/pages-preview --fetch-releases
python -m http.server 8766 --bind 127.0.0.1 --directory output/pages-preview
# 浏览器打开：http://127.0.0.1:8766/?preset=sand&asset=bracket_fea
```

### 方式 B：单 Skill 按需独立安装（零锁定）
得益于跨 Skill 零引用铁律，只需拷贝 `contracts/` + 任意单个 Skill 目录即可独立运行：
- 仅需契约建模、2D 工程图、10 评审插件与本地工作台：`contracts/` + `skills/procedural-3d-build/`
- 仅需本地 / Modal 云端 GPU 分片渲染与 CFR MP4 封装：`contracts/` + `skills/compute-render/`
- 仅需 Three.js GLB 语义减面、展示包与 Cycles PBR 烘焙：`contracts/` + `skills/asset-realtime-delivery/`
- 仅需无头运动学扫掠与真实 Gmsh/CalculiX FEA 应力反改：`contracts/` + `skills/engineering-simulation/`

### 方式 C：Modal 云端 GPU 分片渲染
```bash
pip install "modal[api-proxy-support]"   # 无代理时直接 pip install modal
modal setup                              # 凭据保存在本机 ~/.modal.toml，严禁入仓

python skills/compute-render/scripts/modal_runner.py render-job.json --gpu A10G --detail-tier hero --shot-mode --dry-run
python skills/compute-render/scripts/modal_runner.py render-job.json --gpu A10G --detail-tier hero --shot-mode --show-progress
python skills/compute-render/scripts/collect_frames.py render-job.json
python skills/compute-render/scripts/assemble_video.py render-job.json --fps 30 --crf 16 --output-mp4 output.mp4
```

---

## 文档导航与开源协议

- **最高治理宪法**：[`AGENTS.md`](AGENTS.md)
- **WB-3 交互工作台 v4.1 与多资产画廊**：[`docs/showcase/VIEWER_GALLERY.md`](docs/showcase/VIEWER_GALLERY.md)
- **涡扇发动机视觉画廊（9 白模 / 5 大片 / 4 Three.js / 视频直链）**：[`docs/showcase/GALLERY.md`](docs/showcase/GALLERY.md)
- **实测基准与技术对照**：[`docs/showcase/README.md`](docs/showcase/README.md)
- **本地示例与复现指南**：[`examples/README.md`](examples/README.md) · **纯数据契约 (`Draft 2020-12`)**：[`contracts/README.md`](contracts/README.md)
- **实施方案与架构复盘**：[`docs/implementation-plan.md`](docs/implementation-plan.md) · [`docs/architecture-retrospective-and-roadmap.md`](docs/architecture-retrospective-and-roadmap.md)
- **致谢与协议**：部分无头 Blender `bmesh` 实践与开放桁架涡扇美学灵感参考 [`cth9191/blender-to-web`](https://github.com/cth9191/blender-to-web)（MIT License；本仓库 [`examples/jet-engine/`](examples/jet-engine/parts.json) 为完全开源、从零编写的契约化确定性实现）。本项目采用 [MIT License](LICENSE) 开源。
