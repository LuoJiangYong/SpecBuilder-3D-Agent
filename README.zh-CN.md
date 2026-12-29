<div align="center">

# SpecBuilder-3D-Agent

**基于第一性原理的契约驱动、代码即资产、算力/仿真/交付正交的硬表面 3D 工程化多智能体套件**

[English](README.md) · **简体中文** · **[🌐 在线实时 3D 交互体验（GitHub Pages）](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=sulawesi03)** · [交互页 4+1 版式画廊](docs/showcase/VIEWER_GALLERY.md) · [涡扇发动机画廊](docs/showcase/GALLERY.md) · [真机实测基准](docs/showcase/README.md) · [治理宪法 (`AGENTS.md`)](AGENTS.md)

[![Quality Gate](https://github.com/LuoJiangYong/SpecBuilder-3D-Agent/actions/workflows/ci.yml/badge.svg)](https://github.com/LuoJiangYong/SpecBuilder-3D-Agent/actions/workflows/ci.yml)
[![Tests](https://img.shields.io/badge/tests-120%2F120%20passing-brightgreen)](scripts/run_tests.py)
[![Python](https://img.shields.io/badge/python-3.11%2B%20%E7%BA%AF%E6%A0%87%E5%87%86%E5%BA%93-blue)](contracts/README.md)
[![Blender](https://img.shields.io/badge/Blender-4.5%20%7C%205.3%20%E6%97%A0%E5%A4%B4%E5%AE%9E%E6%B5%8B-orange)](examples/README.md)
[![Modal GPU](https://img.shields.io/badge/%E4%BA%91%E7%AB%AF%20GPU-Modal%20A10G%20%2F%20L4-purple)](skills/compute-render/adapters/modal.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

<br/>

> **仅凭一个 `44.4 KB` 的确定性 Python 代码包，构建 `454,204` 面零碰撞加力涡扇发动机** —— 经 L1/L2 数学与 BVH 水密体检零穿插、零悬空，通过 Modal 云端 18 分片 `NVIDIA A10G` 仅花 **`$2.04 USD`** 产出 **15 秒 30fps 1080p 电影级有声大片**（**较本机 CPU 提速 59×**），并一键交付 **`4.16 MB` Cycles PBR 烘焙版 Three.js 实时爆炸拆解 GLB**。

<a href="https://github.com/LuoJiangYong/SpecBuilder-3D-Agent/releases/download/v0.4.4-showcase/jet_engine_v44_cinema_15s_30fps_with_sfx.mp4">
  <img src="docs/showcase/img/hero_preview.gif" alt="Jet Engine v4.4 电影大片四镜混剪预览（点击观看完整 1080p 30fps 有声成片）" width="820" />
</a>

**🎬 [点击观看 / 下载完整 15 秒 1080p 30fps 有声大片（含同步涡扇加力声浪，18.3 MB）](https://github.com/LuoJiangYong/SpecBuilder-3D-Agent/releases/download/v0.4.4-showcase/jet_engine_v44_cinema_15s_30fps_with_sfx.mp4)** · **🔄 [10 秒 360° 无缝环绕片（19.8 MB）](https://github.com/LuoJiangYong/SpecBuilder-3D-Agent/releases/download/v0.4.4-showcase/jet_engine_v4_360_1080p_24fps.mp4)** · **⚡ [4.16 MB 烘焙版 Three.js GLB](https://github.com/LuoJiangYong/SpecBuilder-3D-Agent/releases/download/v0.4.4-showcase/jet_engine_v4_baked.glb)**

**🖼️ [进入完整视觉画廊：查看全部 9 张工业白模 + 5 张大片剧照 + 4 张 Three.js 拆解图 →](docs/showcase/GALLERY.md)** · **📐 [Stage 0B 三视图 CAD 矢量蓝图 (SVG)](docs/showcase/jet_engine_blueprint.svg)**

</div>

---

## 全新交互页 v3.1（4+1 工业版式预设）与《行星发动机》旗舰多资产套件

> **全新上线**：零构建 Three.js 实时工程交互验收页（[`examples/threejs-viewer/index.html`](examples/threejs-viewer/index.html)）全面驱动 **《苏拉威西 03 行星发动机》多资产套件**（**4 类独立参数化资产 / 50 语义部件 / 9 组实测防碰关节 / 16 实例冰原基地场景 `2.92×` 零拷贝复用**）。内置 **4+1 套一键切换工业版式**、**6 章节多角度自动漫游（Auto Tour）**、**2D 矢量工程图双向联动**、**3D→2D 细引线标注**、**Ghost-Wire 外壳透视线框**、**PCF 地面接触柔影** 与 **Blender 水密刚体物理/关节净空遥测**。

**🌐 点击下方任意版式图片，即可直接打开 GitHub Pages 浏览器实时 3D 操控体验** · **[🎬 一键自动漫游](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=sulawesi03&tour=1)** · **[🖼️ 静态高清画廊与三视图蓝图 →](docs/showcase/VIEWER_GALLERY.md)**

| 1. `sand` — 浅米色工程志（默认） | 2. `monograph` — 冷白技术图鉴 + 3D 引线标注 |
| :---: | :---: |
| [<img src="docs/showcase/img/viewer_v3_01_sand.jpg" alt="点击进入浅米色工程志实时交互" width="410"/>](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=sulawesi03) | [<img src="docs/showcase/img/viewer_v3_02_monograph.jpg" alt="点击进入冷白技术图鉴实时交互" width="410"/>](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=monograph&asset=sulawesi03) |
| **[▶ 在线打开 `sand` 交互](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=sulawesi03)** · 浅米色 `#EDE6D6` · 7 折 84 喷口 2D 双向图 · 实时物理（`4/4 CLEAR`） | **[▶ 在线打开 `monograph` 交互](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=monograph&asset=sulawesi03)** · 冷白棚拍 `#ECEEF0` · `150.0 TW` KPI · 7 组 3D→2D 引线 |

| 3. `lab` — 科研蓝图工作台 + Ghost-Wire | 4. `kinematics` — 运动学控制台 + 40% 实时爆炸拆解 |
| :---: | :---: |
| [<img src="docs/showcase/img/viewer_v3_03_lab_cad.jpg" alt="点击进入科研蓝图工作台实时交互" width="410"/>](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=lab&asset=sulawesi03) | [<img src="docs/showcase/img/viewer_v3_04_kinematics.jpg" alt="点击进入运动学控制台实时交互" width="410"/>](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=kinematics&asset=sulawesi03&explode=40) |
| **[▶ 在线打开 `lab` 交互](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=lab&asset=sulawesi03)** · 制图方格 · 角标准星 · 环形预算仪表 · 外壳线框透视 | **[▶ 在线打开 `kinematics` 交互](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=kinematics&asset=sulawesi03&explode=40)** · 暖米白底 · 地面定位环 · 操作日志 · 40% 爆炸态 |

| 演出态 · `night` 极夜重离子等离子点火 | 5 资产一键切换 · CN-373（12 部件）与极地指挥车（8 部件） |
| :---: | :---: |
| [<img src="docs/showcase/img/viewer_v3_05_night_ignition.jpg" alt="点击进入极夜重离子点火实时交互" width="410"/>](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=night&asset=sulawesi03&ignition=1) | [<img src="docs/showcase/img/viewer_v3_07_cn373.jpg" alt="点击进入 CN-373 重型运矿车实时交互" width="410"/>](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=cn373) |
| **[▶ 在线打开极夜点火](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=night&asset=sulawesi03&ignition=1)** · **[▶ 自动漫游](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=sulawesi03&tour=1)** | **[▶ CN-373（12P）](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=cn373)** · **[▶ 极地指挥车（8P）](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=crawler)** · **[▶ 基地大场景（16）](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=base_scene)** · **[▶ 涡扇发动机](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=monograph&asset=jet_engine)** |

---

## 全链路视觉演进（仓库零重二进制污染）

下方所有成果均从仅 `44.4 KB` 的纯 Python + JSON 契约源码确定性编译而成 —— **仓库内不提交任何 `.blend`、`.glb`、`.zip` 或 `.mp4` 大文件**。

| 1. Stage 0B 三视图蓝图（SVG） | 2. L2 工业白模验收（全 9 视角） | 3. Modal GPU 15 秒电影大片 | 4. Three.js 语义爆炸拆解 |
| :---: | :---: | :---: | :---: |
| [<img src="docs/showcase/jet_engine_blueprint.svg" alt="Stage 0B 矢量三视图蓝图" width="210"/>](docs/showcase/jet_engine_blueprint.svg) | [<img src="docs/showcase/img/clay_01_q_front.jpg" alt="工业级白模渲染" width="210"/>](docs/showcase/GALLERY.md#2-industrial-clay-white-model-acceptance-pack-all-9-views) | [<img src="docs/showcase/img/cinema_05_hangar_epic.jpg" alt="Modal A10G 电影大片" width="210"/>](docs/showcase/GALLERY.md#1-cinema-film-keyframes-all-5-1080p-shots) | [<img src="docs/showcase/img/threejs_02_exploded_85.jpg" alt="Three.js 85% 爆炸拆解" width="210"/>](docs/showcase/GALLERY.md#3-threejs-real-time-webgl-semantic-teardown-all-4-views) |
| 从 `parts.json` 数学直出，零 AI 尺寸幻觉（`18 KB`） | `454,204` 面 · **0 碰撞 · 0 悬空 · 0 非流形边** | 450 帧 @ 30fps · 36 片尾喷真联动 · 6 颗马赫钻石 · **`$2.04`** | `4.16 MB` · `21,368` 面 · `10` Draw Calls · `14/14` 语义完整 |

---

## 为什么做 SpecBuilder-3D-Agent？（五大第一性原理）

传统 AI 生成硬表面工业装配体常见四大死穴：2D 参考图丢失深度导致尺寸失控、单提示词硬写导致部件穿模、GB 级 `.blend` 文件无法并发上云、生成者自审产生确认偏误。本仓库根宪法 [`AGENTS.md`](AGENTS.md) 强制落地五条工程公理：

1. **契约先于几何**：禁止从自然语言直接盲生网格；先降维为可计算的 [`parts.json`](contracts/schemas/parts.schema.json)（坐标系、包络、接口、面数预算、依赖图），通过 L1 静态数学碰撞预检并输出 Stage 0B 三视图 CAD 蓝图后再建模。
2. **资产即代码与确定性**：无头、幂等、确定性的 Python/`bmesh` 模块 + `deterministic_seed` + `sha256` 清单才是资产本体，`.blend`/`.glb`/渲染帧均只是编译产物。任意算力节点拿到 `44.4 KB` 代码包即可 100% 复现一致几何。
3. **空间隔离与增量 DAG**：按物理包络切分模块（`sections/s10..s40`），Lead 管契约、Builder 管包络内脚本；局部修改经 [`dag_impact.py`](skills/procedural-3d-build/scripts/dag_impact.py) 仅重算受影响子图。
4. **检验分离与成本递增漏斗**：严禁自建自审——**L1** 纯数学闸门（零耗时零花费）→ **L2** 无头 Blender 实际网格 BVH 碰撞/悬空/流形体检 → **L3** 防源码泄露盲审拼板。
5. **资产、算力、仿真与交付正交（跨 Skill 零引用铁律）**：4 个物理独立 Skill 仅通过 [`contracts/`](contracts/README.md) 下的纯数据契约协作，CI 自动化隔离测试已验证**删除任意三个 Skill 目录后，剩余单个 Skill 仍可独立运行**。

```text
[参考图 / 正交图 / 参数化变量定义]
              │
              ▼  contracts/schemas/parts.schema.json (v1.2 + 变量图 + GD&T 公差链)
┌────────────────────────────────────────────────────────────────────────────┐
│ Skill 1: skills/procedural-3d-build/                              [ready]  │
│ 5 可控 Loop (L0..L4) · 10 独立评审插件 · rev_N 版本回滚 · 并发写入围栏      │
│ Blender Mesh 与 OpenCASCADE/Build123d B-Rep · 真 3D→2D HLR SVG & 多层 DXF │
│ WB-3 本地实时工程工作台（127.0.0.1 SSE 热更、自动重编 3D、光照与微纹理面板）│
└────────────────────────────────────────────────────────────────────────────┘
              │
              ▼  contracts/schemas/build-bundle.schema.json / .STEP / .STL
    ┌─────────┼───────────────────────────┐
    ▼         ▼                           ▼
┌───────────────────────────┐ ┌─────────────────────────────┐ ┌────────────────────────────────┐
│ Skill 2: compute-render/  │ │ Skill 3:                    │ │ Skill 4:                       │
│ [ready: local + modal]    │ │ asset-realtime-delivery/    │ │ engineering-simulation/        │
│ 分片渲染 + 严格 CFR MP4   │ │ [ready: threejs_glb + 烘焙] │ │ [ready: Blender BVH + CalculiX]│
│ 预算硬门禁 & auto_teardown│ │ 语义树 GLB + 通用展示打包    │ │ 真实 Gmsh/CCX FEA → 自动反改补丁│
└───────────────────────────┘ └─────────────────────────────┘ └────────────────────────────────┘
                                                                             │
                                          design_patch (engineering-review) ─┘  (rev_N → rev_N+1 真闭环)
```

---

## 确定性代码工程升级与真实 FEA 应力反改闭环（v1.2 / WB-3）

- **参数化变量图与 5 个用户可控 Loop（`L0`–`L4`）**：[`parts.json` v1.2](contracts/schemas/parts.schema.json) 支持沙箱公式变量（`parameters`）、共享基准面/曲线（`datums`）、GD&T 公差链（`tolerance_chains`）与追加式修订快照（`rev_0000`, `rev_0001`, …），支持变量锁（`lock-param`）与时光机回滚（`rewind`）。
- **10 个解耦可扩展多智能体评审插件**：[`skills/procedural-3d-build/reviewers/registry.json`](skills/procedural-3d-build/reviewers/registry.json) 覆盖概念图、跨视角一致性、CAD 工程蓝图、几何、轮廓、物理、材质、灯光、FEA 应力与渲染管线，由 [`score_aggregator.py`](skills/procedural-3d-build/scripts/score_aggregator.py) 统一聚合（Hard-Veto 一票否决 + `>1.5` 分歧仲裁）。
- **真实 3D→2D 工程图纸导出**：支持无头 Blender 真实 HLR 消隐与剖视图 SVG（[`export_2d_drawing_blender.py`](skills/procedural-3d-build/scripts/export_2d_drawing_blender.py)）以及 OpenCASCADE B-Rep → 分层 R2018 `.DXF` + `.SVG`（[`export_2d_drawing_brep.py`](skills/procedural-3d-build/scripts/export_2d_drawing_brep.py)）。
- **真实开源 B-Rep + CalculiX FEA 应力反改闭环（`STRICT_REAL_SOLVE`）**：已在 [`examples/cantilever-bracket-brep/`](examples/cantilever-bracket-brep/parts.json) 上以零授权隔离环境（`Build123d + ezdxf + Gmsh + CalculiX ccx`）端到端实机验证：
  - `rev_0000`（梁厚 `4.0 mm`，`1,129` 个 `C3D10` 二阶四面体，Al 6061-T6 末端 `-1200 N`）：真实 CalculiX 峰值 Von Mises 应力 `1405.89 MPa`、`FoS = 0.196 < 2.0` → **`HARD_VETO`** → 定量输出 `design_patch`（`4.0 → 15.0 mm`）。
  - `rev_0001`（梁厚 `15.0 mm`，`1,572` 个 `C3D10` 单元，同步重出 `.STEP` / `.DXF`）：真实 CalculiX 峰值应力降至 `120.24 MPa`、`FoS = 2.295 ≥ 2.0`、挠度 `0.817 mm` → **`PASS`**。
- **WB-3 本地实时工程工作台（`v4.1`）**：通过纯标准库 [`workbench_bridge.py`](skills/procedural-3d-build/scripts/workbench_bridge.py)（严格绑定 `127.0.0.1` + 白名单 `--rebuild-cmd` / `--simulate-cmd` 钩子）连接浏览器交互页，支持滑块调参/一键应用 FEA 补丁并自动重编 3D 模型与 2D 图纸、实时光照与程序化 PBR 表面微纹理调节、5-Loop 门禁审批与 `rev_N` 时光机回滚。

---

## 本机 CPU vs Modal 云端 GPU 真机实测基准

基于开源标杆样机 [`examples/jet-engine/`](examples/jet-engine/parts.json)（**Jet Engine v4.4** 开放桁架加力涡扇 + 重型轨式试车台 + 暗调工业机库）：
- **本机环境**：Intel Core Ultra 7 155H（16C/22T）+ 31.5 GB RAM + 无独立显卡（Blender `5.3.1` Cycles 纯 CPU）。
- **云端环境**：Modal 无状态临时容器（Blender `4.5.3 LTS` Linux x64 + `NVIDIA A10G` 24GB CUDA），内建预算硬门禁与 `auto_teardown: true` 强销毁。

| 阶段 / 实测任务 | 实测指标 | 结论 |
| :--- | :--- | :--- |
| **L1 契约静态预检** | 4 Section / 10 Part / 3 Interface，**`0` 错误** | 启动 Blender 前秒级拦截越界/穿模/环依赖 |
| **L2 无头体检（`standard` 档）** | `21,368` 面（≤ 24,000）、45 对 BVH **零碰撞**、**零悬空**（`0.0008–0.002 m`）、**零非流形边** | 水密闭合，面向实时 WebGL 交付 |
| **L2 无头体检（`hero` 档）** | 引擎本体 **`454,204`** 面（含试车台与机库超 `53 万+` 面）、45 对 BVH **零碰撞**、**零悬空**、**零非流形边** | 电影级机械密度 100% 数学自洽 |
| **确定性源码包 `build_bundle.zip`** | 8 文件（契约+动画曲线+脚本），仅 **`44.4 KB`**（`45,493 B`），重复打包 SHA256 字节级一致 | 告别 GB 级 `.blend` 上传，毫秒级分发上云 |
| **本机 CPU 单帧基准（`1080p 64spp`）** | 构建 `3.53s` · **单帧渲染 `123.403s`**（若串行渲 450 帧需约 **`15.4 小时`**） | 实证多帧大片必须卸载云端 GPU |
| **Modal `4 × A10G`（8 帧基准）** | 单帧均耗 **`7.63s`**（`frame_0065` `7.806s`）、端到端 **`48.75s`**、费用 **`$0.0273 USD`** | **单帧提速 `15.8×` · 端到端吞吐提速 `20.3×`** |
| **Modal Gate 1 定妆（5 张分镜）** | `5 × A10G` 并行渲 5 张 1080p 64spp（含运动模糊+辉光），耗时 **`38.0s`**、费用 **`$0.0238 USD`** | 先花 2 美分逐镜定妆，杜绝全片返工 |
| **Modal Gate 2 — 15 秒 30fps 大片** | `18` 分片 × `25` 帧 `A10G` 渲 **450 帧**（4 镜 7-DOF 运镜、36 片尾喷真联动、6 颗尖锐马赫钻石），端到端 **`15m 39s`**、实测费用 **`$2.0445 USD`**、严格 CFR MP4 **`18.00 MB`**（有声版 `18.33 MB`） | **较本机 CPU 提速 ~59×**，约 ¥15 出 15 秒案例大片 |
| **Skill 3 Three.js 烘焙 GLB** | `jet_engine_v4_baked.glb`：**`4.16 MB`**、`21,368` 面、`10` Draw Calls、`14/14` 语义节点 `100%` 完整、嵌入 `20` 张 `512px` Cycles 烘焙贴图 | 浏览器零构建开箱爆炸拆解与单件高亮 |

---

## 精选成品预览（点击直达全套画廊）

点击任意图片即可跳转至 **[完整视觉画廊（`docs/showcase/GALLERY.md`）](docs/showcase/GALLERY.md)**，一站浏览 **全部 9 张工业白模**、**全部 5 张电影剧照**、**全部 4 张 Three.js 实时 WebGL 拆解截图** 及 **两部完整 1080p 视频下载直链**。

| Shot 1 · 26 叶宽弦风扇真实物理运动模糊 | Shot 3 · 36 片尾喷真联动大张与炙热火焰稳定器 | Shot 4 · 暗调工业机库与 6 颗尖锐马赫钻石 |
| :---: | :---: | :---: |
| [<img src="docs/showcase/img/cinema_01_intake.jpg" alt="Shot 1 进气风扇运动模糊" width="280"/>](docs/showcase/GALLERY.md#1-cinema-film-keyframes-all-5-1080p-shots) | [<img src="docs/showcase/img/cinema_04_afterburner.jpg" alt="Shot 3 尾喷加力点火" width="280"/>](docs/showcase/GALLERY.md#1-cinema-film-keyframes-all-5-1080p-shots) | [<img src="docs/showcase/img/cinema_05_hangar_epic.jpg" alt="Shot 4 机库全景" width="280"/>](docs/showcase/GALLERY.md#1-cinema-film-keyframes-all-5-1080p-shots) |

| 工业白模 · 后 3/4 开放外骨骼桁架 | 工业白模 · 尾喷鱼鳞瓣片与花篮螺杆特写 | Three.js WebGL · 语义树青色单件高亮 |
| :---: | :---: | :---: |
| [<img src="docs/showcase/img/clay_02_q_rear.jpg" alt="工业白模后 3/4" width="280"/>](docs/showcase/GALLERY.md#2-industrial-clay-white-model-acceptance-pack-all-9-views) | [<img src="docs/showcase/img/clay_06_nozzle_actuators.jpg" alt="工业白模尾喷特写" width="280"/>](docs/showcase/GALLERY.md#2-industrial-clay-white-model-acceptance-pack-all-9-views) | [<img src="docs/showcase/img/threejs_03_selected_nozzle.jpg" alt="Three.js 语义高亮" width="280"/>](docs/showcase/GALLERY.md#3-threejs-real-time-webgl-semantic-teardown-all-4-views) |

---

## 按需安装与一分钟快速体验

兼容 **Codex、Claude Code、Antigravity、Hermes** 等标准 `SKILL.md` Agent 宿主；核心脚本仅依赖 **Python 3.11+ 标准库**（仅上云时需 `modal` SDK；真实建模/渲染/烘焙导出需 **Blender 4.5 / 5.x**）。

### 方式 A：整套克隆与一键全链路复现
```bash
git clone https://github.com/LuoJiangYong/SpecBuilder-3D-Agent.git
cd SpecBuilder-3D-Agent

# 1. 运行仓库宪法边界检查 + 全部 120 项单测、单 Skill 物理隔离测试、Blender 与真实 FEA 闭环测试
python scripts/run_tests.py

# 2. 体验一：一键生成《苏拉威西 03 行星发动机》4 资产分类归档并启动 v4.1 多版式交互页（含自动漫游）
python examples/reproduce_planetary_engine_demo.py --out-dir output/planetary-engine-demo
python -m http.server 8765 --bind 127.0.0.1 --directory output/planetary-engine-demo/05_web_glb
# 浏览器打开（默认浅米色 + 自动漫游）：http://127.0.0.1:8765/index.html?model=sulawesi03_planetary_engine.glb&parts=planetary_engine_parts.json&preset=sand&tour=1

# 3. 体验二：一键生成 Jet Engine v4.4 展示包（蓝图、L2 体检、多视角预览、Cycles 烘焙 GLB）
python examples/reproduce_jet_engine_demo.py --out-dir output/jet-engine-demo
python -m http.server 8765 --bind 127.0.0.1 --directory output/jet-engine-demo/05_web_glb
# 浏览器打开：http://127.0.0.1:8765/index.html?model=jet_engine_v4_baked.glb&preset=monograph

# 4. 体验三：启动 WB-3 本地实时工程工作台（调参热更、自动重编 3D、光照/纹理面板、FEA 与回滚）
python skills/procedural-3d-build/scripts/workbench_bridge.py --project-dir examples/cantilever-bracket-brep --port 8765
# 浏览器打开：http://127.0.0.1:8765/?bridge=1
```

### 方式 B：单 Skill 按需独立安装（零锁定）
得益于跨 Skill 零引用铁律，只需拷贝 `contracts/` + 任意单个 Skill 目录即可独立运行：
- 仅需契约建模、2D 图纸、多智能体评审与本地工作台：`contracts/` + `skills/procedural-3d-build/`
- 仅需本地 / Modal 云端 GPU 分片渲染与 MP4 封装：`contracts/` + `skills/compute-render/`
- 仅需 Three.js GLB 语义减面、展示包与 Cycles 烘焙导出：`contracts/` + `skills/asset-realtime-delivery/`
- 仅需无头运动学碰撞与真实 Gmsh/CalculiX FEA 应力反改：`contracts/` + `skills/engineering-simulation/`

### Modal 云端 GPU 分片渲染 + 严格 CFR MP4 封装
```bash
pip install "modal[api-proxy-support]"   # 无本地代理时直接 pip install modal
modal setup                              # 凭据保存在本机 ~/.modal.toml，严禁入仓

# 1. 零扣费预演（校验契约 + SHA256 + 预算上限门禁）
python skills/compute-render/scripts/modal_runner.py render-job.json --gpu A10G --detail-tier hero --shot-mode --dry-run

# 2. 派发 KB 级代码包至 Modal 多路并行 GPU（强制 auto_teardown: true 自动停机销毁）
python skills/compute-render/scripts/modal_runner.py render-job.json --gpu A10G --detail-tier hero --shot-mode --show-progress

# 3. 逐帧完整性校验 + 封装严格 CFR 30fps H.264 MP4
python skills/compute-render/scripts/collect_frames.py render-job.json
python skills/compute-render/scripts/assemble_video.py render-job.json --fps 30 --crf 16 --output-mp4 output.mp4
```

---

## 文档导航

- **最高治理宪法**：[`AGENTS.md`](AGENTS.md)
- **交互页 v3.1（4+1 预设）与行星发动机完整画廊**：[`docs/showcase/VIEWER_GALLERY.md`](docs/showcase/VIEWER_GALLERY.md)
- **涡扇发动机视觉画廊（9 白模 / 5 大片 / 4 Three.js / 视频直链）**：[`docs/showcase/GALLERY.md`](docs/showcase/GALLERY.md)
- **实测基准与技术对照**：[`docs/showcase/README.md`](docs/showcase/README.md)
- **本地示例与复现指南**：[`examples/README.md`](examples/README.md)
- **跨 Skill 纯数据契约与校验器**：[`contracts/README.md`](contracts/README.md)
- **实施方案与架构复盘**：[`docs/implementation-plan.md`](docs/implementation-plan.md) · [`docs/architecture-retrospective-and-roadmap.md`](docs/architecture-retrospective-and-roadmap.md)

---

## 致谢与开源协议

- 无头 Blender `bmesh` 实践、算术复核、反确认偏误盲审协议与 Open-Spine 涡扇美学灵感部分参考 [`cth9191/blender-to-web`](https://github.com/cth9191/blender-to-web)（MIT License；经核查上游仓库不含喷气发动机 `.py`/`.blend` 源码，本仓库 [`examples/jet-engine/`](examples/jet-engine/parts.json) 为完全开源、契约校验闭合、100% 确定性复现的从零工程实现）。
- 本项目基于 [MIT License](LICENSE) 开源。
