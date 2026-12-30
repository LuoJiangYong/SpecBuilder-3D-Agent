# Examples — 四大 Skill 正交标杆工程与可复现资产套件

本目录提供**零重二进制污染、可一键复现**的参数化 3D 工程标杆样例，完整覆盖 `SpecBuilder-3D-Agent` 的 **4 个正交 Skill**（`procedural-3d-build`、`compute-render`、`asset-realtime-delivery`、`engineering-simulation`）与顶层 **WB-3 交互工作台（[`workbench/`](../workbench/index.html)）**。成品图与演示直链见 **[`docs/showcase/GALLERY.md`](../docs/showcase/GALLERY.md)**。

---

## Tier 1 — 旗舰工程套件（Flagship Benchmark Suites）

| 路径 | 契约版本与定位 | 核心指标与能力验证 | 入仓策略 |
| :--- | :--- | :--- | :--- |
| [`examples/planetary-engine/`](planetary-engine/parts.json) | **《流浪地球》苏拉威西 03 转向行星发动机**（`parts.schema v1.2.0` + `heavy_machinery`，1:1000 工程缩比米制；含锁定盲审标尺 [`rubric.md`](planetary-engine/rubric.md)） | 4 Section / **26 语义部件** / 13 种带真实密度与弹性模量的材质 / 6 个显式参数 + 4 基准 + 2 公差链 / **12 精确接口** / **4 组关节防碰**；经 Skill 4 Tier S1 实测总有效质量 `1,978.5 t`、倾覆角 `77.69°`、地基承压 `33.26 kPa` | ✅ 纯净源码入仓 |
| [`examples/cn373-ore-hauler/`](cn373-ore-hauler/parts.json) | **CN-373 重型运矿车**（`parts.schema v1.2.0` + `heavy_machinery`） | 3 Section / **12 语义部件** / 11 材质 / 3 参数 + 1 公差链 / **3 组关节防碰**（前轴转向 `±16°`、矿斗举升 `0–36°`、顶铰尾门 `0–40°`） | ✅ 纯净源码入仓 |
| [`examples/permafrost-relay-pylon/`](permafrost-relay-pylon/parts.json) | **冻土高压供电与探照中继铁塔**（`parts.schema v1.2.0` + `heavy_machinery`） | 2 Section / **4 语义部件** / 6 材质 / 2 参数 + 1 公差链；阶梯基座、X 桁架、双层瓷瓶横担与探照警示灯 | ✅ 纯净源码入仓 |
| [`examples/ueg-command-crawler/`](ueg-command-crawler/parts.json) | **UEG 极地移动指挥与冰芯钻探履带车**（`parts.schema v1.2.0` + `heavy_machinery`） | 3 Section / **8 语义部件** / 9 材质 / 3 参数 + 1 公差链 / **2 组关节防碰**（顶置雷达转塔 `±150°`、后部钻探塔 `0–45°`） | ✅ 纯净源码入仓 |
| [`examples/planetary-engine-base/scene.json`](planetary-engine-base/scene.json) | **苏拉威西 03 冻土基地多资产大场景**（`scene.schema v1.1.0`，`scale_mode: showcase_diorama`） | 4 类资产 / **16 实例** / 2 条物流走廊 / 5 组相机书签；50 独特网格零拷贝复用至 146 对象（**`2.92×`** 复用率） | ✅ 纯净契约入仓 |
| [`examples/jet-engine/`](jet-engine/parts.json) | **加力涡扇发动机 Jet Engine v4.4**（`parts.schema v1.2.0`，含 `shot.json`） | `standard` 档 21,368 面 / `hero` 档 454,204 面（含轨式试车台与机库超 53 万面），36 片尾喷真联动、烧红火焰稳定器、6 颗尖锐马赫钻石与 15s 四镜运镜 | ✅ 纯净源码入仓（打包仅 `44.4 KB`） |

---

## Tier 2 — 单能力基准样例（Single-Capability Benchmarks）

| 路径 | 契约与领域 | 核心验证能力 | 入仓策略 |
| :--- | :--- | :--- | :--- |
| [`examples/cantilever-bracket-brep/`](cantilever-bracket-brep/parts.json) | **B-Rep 悬臂支架 + 真实 CalculiX FEA 闭环**（`parts.schema v1.2.0` + `mechanical_cad` + `build123d`） | 演示 Skill 4 Tier S2（Gmsh C3D10 四面体网格 + CalculiX `ccx` 真实静力求解）：`4 mm` 薄梁实测 `FoS = 0.20` 触发 `HARD_VETO` 与 `design_patches` → 自动加厚至 `15 mm` 复算 `FoS = 2.30 PASS` | ✅ 纯净源码入仓 |
| [`examples/smartphone-flagship/`](smartphone-flagship/parts.json) | **消费电子旗舰手机**（`parts.schema v1.1.0` + `consumer_electronics`，毫米制） | 空心超椭圆钛合金中框、清漆背板、发光 OLED 面板、`KHR_materials_transmission` 透射玻璃盖板、阶梯镜头岛与维修掀开 `articulations` | ✅ 纯净源码入仓 |
| [`examples/industrial-robot-arm/`](industrial-robot-arm/parts.json) | **六轴重载工业机械臂**（`heavy_machinery`，米制） | L1 载荷连通链强检（`ground_base` → 转台 → 大臂 → 前臂 → 夹爪）与 L2 `--check-articulations` 肩关节扫掠零碰撞校验 | ✅ 纯净源码入仓 |
| [`examples/automated-factory-cell/scene.json`](automated-factory-cell/scene.json) | **自动化工业产线单元**（`scene.schema v1.0.0`） | 复用 4 台重载机械臂 + 1 台涡扇发动机，校验安全物流通道净空与接地，30 对象共享 15 网格零拷贝实例化导出 | ✅ 纯净契约入仓 |

---

## Tier 3 — 交互工作台与一键复现脚本（Workbench & Repro Scripts）

| 路径 | 职责 | 入仓策略 |
| :--- | :--- | :--- |
| [`workbench/index.html`](../workbench/index.html) | **顶层零构建 WB-3 交互工作台（Native ES Modules）**：拆分 `styles/` 与 9 个 `js/` 模块，内置 **4+1 版式预设**、**多角度 Auto-Tour**、`showcase_manifest.json` 驱动资产切换、真实地面接触柔影、2D CAD 蓝图与 3D 双向联动、Skill 4 物理/FEA 遥测解析与本地实时参数推演（`workbench_bridge.py`） | ✅ 核心产品入仓 |
| [`examples/threejs-viewer/index.html`](threejs-viewer/index.html) | 兼容历史外链的轻量重定向桩（保留全部 `?query` 与 `#hash` 自动跳转至 `../../workbench/index.html`） | ✅ 兼容桩入仓 |
| [`examples/reproduce_planetary_engine_demo.py`](reproduce_planetary_engine_demo.py) | 一键生成 `output/planetary-engine-demo/` 全分类归档（`01_blueprint` 含多页蓝图与 `web` 级 3D→2D HLR → `05_web_glb` 含完整 `workbench/` + `showcase_manifest.json` → `06_physics_analysis` 由 Skill 4 `run_rigid_body_kinematics.py` 统一产出标准 `simulation-result.json` 与 `.stl`） | ✅ 脚本入仓 |
| [`examples/reproduce_jet_engine_demo.py`](reproduce_jet_engine_demo.py) | 一键复现 Jet Engine v4.4 全链路归档（蓝图、L1/L2 报告、多视角预览、盲审拼板、代码包、分片渲染帧、Cycles 烘焙 `.glb` 与完整 `workbench/`）至 `output/jet-engine-demo/` | ✅ 脚本入仓 |
| `output/*-demo/` | 运行复现脚本后生成的本地归档（含 `.zip`/`.glb`/`.stl`/渲染帧，已被 `.gitignore` 屏蔽，不污染 Git） | ❌ 本地生成 / Release 托管 |

> 注：历史独立脚本 `examples/analyze_planetary_physics.py` 已在 Batch 3 正式退役，全部能力已收敛至标准 Skill 4 求解器 [`skills/engineering-simulation/scripts/run_rigid_body_kinematics.py`](../skills/engineering-simulation/scripts/run_rigid_body_kinematics.py)。

---

## 一分钟本地体验完整闭环

要求：Python 3.11+（零第三方依赖）与本机 Blender 4.5 / 5.x（已在 **Blender 5.3.1** 全链路实测）。

```bash
# 方式 A：复现《流浪地球》苏拉威西 03 全套 4 资产 + 16 实例大场景 + Skill 4 刚体物理/关节净空
python examples/reproduce_planetary_engine_demo.py --out-dir output/planetary-engine-demo
python -m http.server 8765 --bind 127.0.0.1 --directory output/planetary-engine-demo/05_web_glb
# 浏览器打开：http://127.0.0.1:8765/index.html?model=sulawesi03_planetary_engine.glb&parts=planetary_engine_parts.json&preset=sand

# 方式 B：复现 Jet Engine v4.4 全链路预览、本地分片渲染与 Cycles 烘焙版 GLB
python examples/reproduce_jet_engine_demo.py --out-dir output/jet-engine-demo
python -m http.server 8765 --bind 127.0.0.1 --directory output/jet-engine-demo/05_web_glb
# 浏览器打开：http://127.0.0.1:8765/index.html?model=jet_engine_v4_baked.glb&parts=parts.json

# 方式 C：启动实时参数推演桥接（WB-3 Live Patch & Rewind）
python skills/procedural-3d-build/scripts/workbench_bridge.py --project-dir examples/planetary-engine --port 8766
```

如需云端 GPU 并行渲染电影级高帧率成片并封装严格 CFR MP4，详见 [`skills/compute-render/adapters/modal.md`](../skills/compute-render/adapters/modal.md)。
