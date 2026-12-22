# GitHub Showcase — Jet Engine v2 实测基准与可视化蓝图

本目录仅保留轻量级、面向 GitHub 读者与技术文章/视频复盘的矢量蓝图与实测指标摘要（所有重型 `.glb` / `.zip` / 高清渲染帧均通过 [`examples/reproduce_jet_engine_demo.py`](../../examples/reproduce_jet_engine_demo.py) 一键生成至 `.gitignore` 屏蔽的本地目录 `output/jet-engine-demo/`，严格遵守 [`AGENTS.md`](../../AGENTS.md) 仓库无重二进制原则）。

---

## 1. Stage 0B 确定性三视图 CAD 工程蓝图（从 `parts.json` 数学直出）

查看矢量工程蓝图：[`jet_engine_blueprint.svg`](jet_engine_blueprint.svg)（仅 ~17 KB，零 AI 幻觉尺寸，与 L1/L2 数值 100% 闭合）。

---

## 2. 本机无头 Blender 5.3.1 实测基准汇总

测试环境：`Intel Core Ultra 7 155H`（16C/22T）+ `31.5 GB RAM` + 无独立渲染 GPU（Blender 5.3.1 Cycles 纯 CPU 模式）。

| 阶段 / 产物 | 实测指标 | 结论 |
| :--- | :--- | :--- |
| **L1 契约静态预检** | 4 Section / 10 Part / 3 Interface / 43 对碰撞检查，`0` 错误 | 秒级拦截几何冲突 |
| **L2 无头几何体检（含悬空检测）** | `8,064` 三角面（`standard` 档）、45 对 BVH 零穿透、`0` 悬空部件（对接间隙 `0.001–0.0014 m`）、`0` 非流形边 | 真实 3D 网格闭合零悬空 |
| **确定性代码包 `build_bundle.zip`** | 压缩后仅 ~15 KB，重复打包 SHA256 字节级一致 | 适配云端 GPU 毫秒级分发 |
| **Skill 2 分片渲染（Cycles）** | 2 分片渲染 4 帧 `320×180` 环绕 PNG，总耗时 `< 2s`，`teardown.workspace_cleaned: true` | 无状态解包与强销毁闭环 |
| **Skill 3 Cycles 纹理烘焙 + GLB** | 10 部件自动 UV + `512×512` `base_color`/`roughness` 烘焙嵌入，`2.79 MB`、`10` Draw Calls、`14/14` 语义节点 `100%` 完整 | Three.js 爆炸拆解开箱即用 |
| **`hero + shot_mode` 1080p 基准帧** | `112,684` 三角面 + 倒角 + 有限盒体积尾焰，`64 samples` + `AgX` 降噪，构建 `0.334s`，CPU 单帧 **`72.019s`** | 实证 500+ 帧电影短片需 Batch 7 云端 GPU 卸载 |

---

## 3. 与参考开源项目（`cth9191/blender-to-web` MIT）的吸收与差距对照

- **已完整吸收并落盘**：Lead/Builder/Inspector/Dual-Blind-Judge 写审分离协议、Blender 5.x 无头 `bmesh` 焊点与法线规范、`BVHTree` 碰撞与悬空体检、程序化磨损与热变色金属着色器、串行渲染锁、诊断视图（`clay`/`wire`/`section`）与 Three.js 明亮棚拍 PMREM + 显式矢量拆解。
- **超越参考仓库的工程护城河**：Draft 2020-12 强契约与 L1 静态碰撞预检、`dag_impact.py` 增量重算防成本爆炸、三 Skill 物理零引用隔离、确定性三视图 CAD SVG 蓝图、纯标准库二进制 GLB 预算/层级校验器与零 Pillow 盲审拼板。
- **尚未拉齐的电影级视觉深化空间（后续按需演进）**：
  1. 几何复杂度：当前为 4 Section / 10 Part（`hero` 档 `112K` 面）的工程标杆；复刻原视频级 252 零件 / `300万` 面需扩展为 7 Section（增加弯曲扫掠管路、多折波纹管、附件齿轮箱、复杂作动连杆与轮式试车台架）。
  2. 动态镜头与火焰：`shot.json` 时间曲线动画（叶片旋转、尾喷瓣片开合、点火过渡）与多层次马赫环（Mach diamond）体积尾焰着色器。
  3. 云端 GPU 实机渲染（Batch 7：`Modal` / `RunPod`）与 Web 端“原片对比 Live WebGL”视觉校验。
