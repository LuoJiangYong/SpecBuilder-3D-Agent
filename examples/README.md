# Examples — 端到端喷气发动机样机（v4.4）与 Three.js 拆解验收

本目录提供一套**零重二进制污染、可一键复现**的工业级加力涡扇发动机参数化标杆工程，完整演示 `SpecBuilder-3D-Agent` 的三段正交流水线。完整成品图与视频直链见 **[`docs/showcase/GALLERY.md`](../docs/showcase/GALLERY.md)**。

---

## 目录结构

| 路径 | 职责 | 是否提交进 Git |
| :--- | :--- | :--- |
| [`examples/jet-engine/`](jet-engine/parts.json) | 纯净 Code-as-Asset 加力涡扇 **Jet Engine v4.4** 源码（`parts.json`、`shot.json`、`kit.py`、`build.py`、`sections/s10..s40.py`）：`standard` 档 21,368 面 / `hero` 档 454,204 面（含重型轨式试车台与机库超 53 万面），含 36 片尾喷真联动、烧红火焰稳定器、6 颗尖锐马赫钻石与 15s 30fps 四镜运镜 | ✅ 源码入仓（打包仅 `44.4 KB`） |
| [`examples/smartphone-flagship/`](smartphone-flagship/parts.json) | **消费电子（手机）样机**（`parts.schema v1.1.0` + `domain_profile: consumer_electronics`，毫米制）：空心超椭圆钛合金中框、清漆背板、发光 OLED 面板、透射玻璃盖板（`KHR_materials_transmission`）、阶梯镜头岛与三摄蓝宝石阵列，含维修掀开 `pivot` 与 `articulations` | ✅ 源码入仓 |
| [`examples/industrial-robot-arm/`](industrial-robot-arm/parts.json) | **重工业机械（重载机械臂）样机**（`domain_profile: heavy_machinery`，米制）：通过 L1 载荷连通链强检（`ground_base` → 转台 → 大臂 → 前臂 → 夹爪）与 L2 `--check-articulations` 多角度肩关节扫掠零碰撞校验 | ✅ 源码入仓 |
| [`examples/automated-factory-cell/scene.json`](automated-factory-cell/scene.json) | **多资产工业大场景装配示例**（`scene.schema.json v1.0.0`）：复用 4 台重载机械臂 + 1 台涡扇发动机，校验安全物流通道净空与接地，在无头 Blender 中实现 30 对象共享 15 个 Mesh 数据块的零拷贝实例化 GLB 导出 | ✅ 契约入仓 |
| [`examples/planetary-engine/`](planetary-engine/parts.json) | **《流浪地球》苏拉威西 03 转向行星发动机（Planetary Engine v2）旗舰标杆工程**（`parts.schema v1.1.0` + `domain_profile: heavy_machinery`，1:1000 工程缩比米制）：4 Section / **26 语义部件** / **12 精确接口** / **4 组关节防碰**（偏流环 `±20°`、坑坝吊臂 `±120°`、中心点火环 `±180°`、轨道雷达阵 `±120°`），含切向双圆舱盖、关节式 6×6 稳像机械臂、加粗 84 喷口与内壁钴蓝百叶环 | ✅ 源码入仓 |
| [`examples/cn373-ore-hauler/`](cn373-ore-hauler/parts.json) | **CN-373 重型运矿车（v2 精修版）**（`domain_profile: heavy_machinery`）：3 Section / **12 语义部件** / **3 组关节防碰**（前轴转向 `±16°`、矿斗举升 `0–36°`、顶铰后尾门 `0–40°`），非对称双体劈裂车头 + 橙黄直梯 + 7 道百叶动力舱 + 车底低温油箱与备胎 | ✅ 源码入仓 |
| [`examples/permafrost-relay-pylon/`](permafrost-relay-pylon/parts.json) | **冻土高压供电与探照中继铁塔**（`domain_profile: heavy_machinery`）：2 Section / **4 语义部件**，阶梯混凝土基座、X 桁架塔身、双层瓷瓶横担与双探照灯+红航空警示灯 | ✅ 源码入仓 |
| [`examples/ueg-command-crawler/`](ueg-command-crawler/parts.json) | **UEG 极地移动指挥与冰芯钻探履带车**（`domain_profile: heavy_machinery`）：3 Section / **8 语义部件** / **2 组关节防碰**（顶置双碟激光雷达转塔 `±150°`、后部冰芯钻探塔 `0–45°`），四履带浮箱 + V 型破冰铲 + 装甲指挥舱 | ✅ 源码入仓 |
| [`examples/planetary-engine-base/scene.json`](planetary-engine-base/scene.json) | **苏拉威西 03 冻土基地多资产大场景**（`scene.schema.json v1.0.0`）：1 座行星发动机 + 6 台 CN-373 + 6 座探照中继塔 + 3 台极地指挥车 = **4 类资产 / 16 实例**，50 独特网格零拷贝复用至 146 对象（**`2.92×`** 复用率） | ✅ 契约入仓 |
| [`examples/threejs-viewer/index.html`](threejs-viewer/index.html) | 零构建 Three.js v3.1 多版式工业交互验收页：内置 **4+1 版式预设**（`sand` 浅米色默认 / `monograph` / `lab` / `kinematics` / `night`）、**多角度自动漫游（Auto Tour）**、5 资产一键切换下拉框、真实地面接触柔影、3D→2D 细引线标注、2D 矢量图双向联动、`SOLID/GLASS/GHOST/WIRE` 着色与实时物理遥测栏 | ✅ 源码入仓 |
| [`examples/reproduce_planetary_engine_demo.py`](reproduce_planetary_engine_demo.py) | 一键生成 `output/planetary-engine-demo/` 全分类归档（`01_blueprint` → `06_physics_analysis`，含 `analyze_planetary_physics.py` 水密刚体物理与关节净空分析及 `.stl` 导出） | ✅ 脚本入仓 |
| [`examples/reproduce_jet_engine_demo.py`](reproduce_jet_engine_demo.py) | 一键全链路复现脚本：把蓝图、L1/L2 报告、多视角预览、盲审拼板、代码包、分片渲染帧、Cycles 烘焙 `.glb` 与交互页输出至 `output/jet-engine-demo/` | ✅ 脚本入仓 |
| `output/jet-engine-demo/` | 运行脚本或云端渲染后生成的完整本地归档（含 `.zip`/`.glb`/`.mp4`/渲染帧，已被 `.gitignore` 屏蔽不污染 Git） | ❌ 本地生成 / Release 托管 |

---

## 一分钟本地体验完整闭环

要求：Python 3.11+（零第三方依赖）与本机 Blender 4.5 / 5.x（已在 **Blender 5.3.1** 全链路实测）。

```bash
# 1. 一键复现全链路预览、报告、本地分片渲染帧与 Cycles 烘焙版 Three.js GLB
python examples/reproduce_jet_engine_demo.py --out-dir output/jet-engine-demo

# （可选）额外在本地 CPU 渲染 1080p 高密基准帧（纯 CPU 约 ~120s）
python examples/reproduce_jet_engine_demo.py --out-dir output/jet-engine-demo --include-hero-frame

# 2. 启动本地静态服务，在浏览器体验 Three.js 语义树爆炸拆解
python -m http.server 8765 --bind 127.0.0.1 --directory output/jet-engine-demo/05_web_glb
# 浏览器打开：http://127.0.0.1:8765/index.html?model=jet_engine_v4_baked.glb
```

如需云端 GPU 并行渲染 15 秒 30fps 电影大片并封装严格 CFR MP4，详见 [`skills/compute-render/adapters/modal.md`](../skills/compute-render/adapters/modal.md)。
