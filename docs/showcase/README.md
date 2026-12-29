# GitHub Showcase — Jet Engine v4.4 实测基准与 Modal 云端 GPU 对比

> 🖼️ **完整成品视觉画廊（9 张工业白模 + 5 张电影分镜剧照 + 4 张 Three.js 拆解图 + 高清视频直链）**：见 **[`GALLERY.md`](GALLERY.md)** · [中文主页 (`README.md`)](../../README.md) · [English README](../../README.en.md)

本目录仅保留轻量级、面向 GitHub 读者与技术文章/视频复盘的矢量蓝图、轻量压缩预览图与实测指标摘要（所有重型 `.glb` / `.zip` / 高清 `.mp4` 均托管于 [GitHub Release `v0.4.4-showcase`](https://github.com/LuoJiangYong/SpecBuilder-3D-Agent/releases/tag/v0.4.4-showcase) 或通过 [`examples/reproduce_jet_engine_demo.py`](../../examples/reproduce_jet_engine_demo.py) 一键生成至 `.gitignore` 屏蔽的本地目录 `output/jet-engine-demo/`，严格遵守 [`AGENTS.md`](../../AGENTS.md) 仓库无重二进制原则）。

---

## 1. Stage 0B 确定性三视图 CAD 工程蓝图（从 `parts.json` 数学直出）

查看矢量工程蓝图：[`jet_engine_blueprint.svg`](jet_engine_blueprint.svg)（`18.0 KB`，零 AI 幻觉尺寸，与 L1/L2 数值 100% 闭合）。

---

## 2. 本机无头 Blender 5.3.1 与 Modal 云端 GPU 实测基准汇总

- **本机 CPU 环境**：`Intel Core Ultra 7 155H`（16C/22T）+ `31.5 GB RAM` + 无独立渲染 GPU（Blender 5.3.1 Cycles 纯 CPU 模式）。
- **云端 GPU 环境**：Modal 无状态临时容器（Blender `4.5.3 LTS` Linux x64 + `4 × NVIDIA A10G` 24GB VRAM / Cycles `CUDA` 硬件加速 + 强制 `auto_teardown: true`）。

| 阶段 / 产物 | 实测指标 | 结论 |
| :--- | :--- | :--- |
| **L1 契约静态预检** | 4 Section / 10 Part / 3 Interface，`0` 错误（`parts.json` v4 契约） | 秒级拦截几何冲突 |
| **L2 无头几何体检（`standard` 档）** | `21,368` 三角面（`≤ 24,000` 预算）、45 对 BVH 零穿透、`0` 悬空部件（对接间隙 `0.00082–0.002 m`）、`0` 非流形边、`0` 退化面 | 真实 3D 网格闭合零悬空 |
| **L2 无头几何体检（`hero` 档）** | 引擎本体 **`451,148`** 三角面（含重型轨式试车台 **`531,720`** 三角面）、45 对 BVH 零穿透、`0` 悬空、`0` 非流形边、`0` 退化面 | 电影级高密几何 100% 水密零穿插 |
| **确定性代码包 `build_bundle.zip`** | 8 文件含 `shot.json`，压缩后仅 **`40.4 KB`**（`41,335` 字节），重复打包 SHA256 字节级一致 | 适配云端 GPU 毫秒级分发 |
| **Skill 2 本地分片渲染（Cycles）** | 2 分片渲染 4 帧 `320×180` 环绕 PNG，总耗时 `< 3s`，`teardown.workspace_cleaned: true` | 无状态解包与强销毁闭环 |
| **Skill 3 Cycles 纹理烘焙 + GLB** | 10 部件自动 UV + `512×512` `base_color`/`roughness` 烘焙嵌入，**`4.16 MB`**、`21,368` 面、`10` Draw Calls、`14/14` 语义节点 `100%` 完整 | Three.js 爆炸拆解开箱即用 |
| **本机 CPU 单帧基准（v4.3 `hero + shot_mode`）** | `1920×1080` / `64 samples` / `AgX` 降噪（531k 面 + 轴向热蓝钛尾喷 + 马赫环体积尾焰），构建 `3.528s`，**单帧渲染 `123.403s`**（8 帧串行需 ~`16.5 分钟`） | 本机 CPU 仅适合单帧定妆，不适合多帧成片 |
| **Modal 云端 GPU 实机分片（8 帧基准）** | 将 `40.4 KB` 代码包派发至 **4 路并行 `NVIDIA A10G`** 渲染 **8 帧 `1920×1080` `64 samples` PNG**：单帧均耗 **`7.63s`**（`frame_0065` 实测 `7.806s` vs 本机 `123.403s`），端到端总耗时 **`48.749s`**（含拉起/下载/销毁），4 容器累计 GPU 时长 `89.287s`，实测费用 **`$0.02732 USD`**（< 3 美分），`collect_frames.py` 校验 `8/8` 通过、`ephemeral_app_stopped: true` | **单帧提速 `15.8×`、8 帧端到端吞吐提速 `20.3×`**，零云端残留 |
| **Modal 云端 10 秒 360° 电影成片（v4.3 方案 B）** | 将 `40.6 KB` 代码包派发至 **10 路并行 `NVIDIA A10G`** 渲染 **240 帧 `1920×1080` `64 samples`**（每路 24 帧，云端渲染 `230.8–264.7s`，累计 `2505.7 GPU·s`，实测总费用 **`$0.76676 USD`**），`collect_frames.py` `240/240` 全通过后由 `assemble_video.py` 封装为 **`19.76 MB`** `10.0s @ 24fps` 无缝 360° `.mp4` | 对比本机 CPU（~`8.2 小时`）实现 **~50× 渲染提速**，不足 `$0.80` 出成片 |
| **Modal 云端 15 秒多镜电影大片（v4.4 案例版）** | 将 `44.4 KB` 代码包（7-DOF 4 镜连续样条运镜 + Cycles 物理运动模糊 + 36 片尾喷瓣片/18 连杆真联动 + 烧红火焰稳定器 + 6 颗尖锐马赫钻石链 + Compositor `Fog Glow` + 暗调工业机库）派发至 **18 分片 `NVIDIA A10G`** 渲染 **450 帧 `1920×1080` `64 samples`**（累计 `6681.5 GPU·s`，端到端 `15m 39s`，实测费用 **`$2.04454 USD`**），`collect_frames.py` `450/450` 全通过后由 `assemble_video.py` 严格 **CFR `30.0fps`** 封装为 **`18.00 MB`** `15.0s` `.mp4` | 对比本机 CPU（~`15.4 小时`）实现 **~59× 端到端提速**，零卡顿零云端残留 |

---

## 3. Jet Engine v4.3 工业级几何与着色升级清单

- **进气与核心机（`10_core`）**：渐缩抛物线整流罩 + 防冰前缘缝 + 动平衡螺钉环 + 26 片前掠扭转宽弦风扇叶（带中跨阻尼凸台）+ 进口导叶（IGV）+ 阶梯收腰压气机 + 环形燃烧室与喷嘴座。
- **开放外骨骼桁架与附件齿轮箱（`20_frame`）**：卷边声学衬套进气唇口 + 加强筋包容机匣 + 45° 对角斜撑/6 螺栓双剪角板/耳轴开放桁架笼 + 顶置双俯仰作动脊梁 + 异形附件齿轮箱（AGB：起动机/燃油泵/油冷器/Cannon 航空插头/双耳锻造吊耳）。
- **高密双舷管束与控制阀组（`30_tubes`）**：双 10 折波纹旁通大管 + 6 管错层外挂铜管束（分体 CNC 管夹）+ 双下垂编织软管（3 组双环弧形 P-Clamp）+ 前 5 管/后 4 管竖向包裹管 + 左舷 ECU/四联电磁阀组 + 右舷带压力表蓄能器/放气调节阀。
- **矢量可调尾喷口与加力燃烧室（`40_nozzle`）**：H 截面双环开槽作动隔框 + 双环液压供回油总管（36 T 型接头）+ 4 粗矢量作动筒 + 18 周向作动筒与窗内摇臂连杆 + 18 主/18 副交错三段鱼鳞瓣片（带 144 铆钉与侧边翻边）+ 中环同步拉杆 + 内部 3 环锯齿 V 型火焰稳定器与炙热红橙光效 + 轴向虹彩热蓝钛着色器（草金→青铜→紫罗兰→钴蓝→焦黑）+ 径向柔和衰减马赫环超音速尾焰。
- **重型轨式试车台架（`shot_mode`）**：双钢轨与 6 孔法兰轮转向架 + 8 螺栓前推力测力传感器塔与推力拉杆 + 腹下液压动力单元（HPU）+ 贴框多路液压硬管 + 黄色安全防撞护杠。

---

## 4. 与参考开源项目（`cth9191/blender-to-web` MIT）的吸收与超越

- **已完整吸收并落盘**：Open-Spine 工业美学造型、Lead/Builder/Inspector/Dual-Blind-Judge 写审分离协议、Blender 5.x 无头 `bmesh` 焊点与法线规范、`BVHTree` 碰撞与悬空体检、热变色金属与体积尾焰着色器、白模多视角验收工作流与 Three.js 明亮棚拍 PMREM 拆解。
- **超越参考仓库的工程护城河**：Draft 2020-12 强契约与 L1 静态碰撞预检、`dag_impact.py` 增量重算防成本爆炸、三 Skill 物理零引用隔离、确定性三视图 CAD SVG 蓝图、纯标准库二进制 GLB 预算/层级校验器、零 Pillow 盲审拼板，以及 **`40.4 KB` 代码包一键卸载 Modal 云端 GPU 并行渲染 + 预算硬门禁 + 强销毁闭环**。
- **上游源码核查事实**：`cth9191/blender-to-web` 开源仓库**未包含**视频中喷气发动机的 `.py`/`.blend` 源码（仅含 `docs/img/engine*.jpg` 展示截图）。本仓库 `examples/jet-engine/` v4.3 为完全开源、L1/L2 零碰撞零悬空、可 100% 确定性复现的参数化加力涡扇标杆实现。
