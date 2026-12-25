# SpecBuilder-3D-Agent 上下游工作流、用户路由复盘与后续演进分析

> **基线范围**：Phase 0 → Phase 4 全链路收口基线（仓库共 58+ 跟踪文件、3 个正交独立 Skill、4 份 Draft 2020-12 契约、54/54 自动化测试全绿、本机 **Blender 5.3.1** 实机全链路验证、GitHub Actions `Quality Gate` 0 annotations）。  
> **治理依据**：[`AGENTS.md`](../AGENTS.md) 五大第一性原理公理与开发宪法。

---

## 一、全链路上下游工作流复盘

### 1.1 端到端数据流与边界全景

整个系统严格遵循**“契约先于几何、资产即代码、空间隔离与增量 DAG、检验分离漏斗、资产/算力/交付正交”**五条公理。三个 Skill 彼此零内部引用，全部通过 [`contracts/`](../contracts/README.md) 下的 4 份纯数据契约解耦串联：

```mermaid
flowchart TD
    U["上游输入\n自然语言尺寸简报 / 概念图 / 多视角正交图"] --> SG{"适用边界守卫\n硬表面参数化装配?"}
    SG -- "否（有机/角色/雕塑/自然布料）" --> REJ["主动中止并分流\n建议原生 Mesh 生成管线"]
    SG -- "是" --> RB1["Skill 1 简报回读\n已选 / 推断 / 建议 / 未决"]

    subgraph S1["Skill 1: procedural-3d-build（契约建模与质量收敛）"]
        RB1 --> LEAD["Lead 起草 parts.json\n含 assumptions & conflict_resolutions"]
        LEAD --> L1["L1 静态算术闸门\nvalidate_parts.py + Parts Inspector 7项核查"]
        L1 -- "失败" --> LEAD
        L1 -- "通过" --> BUILD["空间隔离并行 Builder\nsections/s*.py + kit.py + build.py"]
        BUILD --> DAG["局部变更时触发\ndag_impact.py 最小重算子图"]
        DAG --> L2["L2 无头真实引擎几何闸门\nl2_geometry_check.py（Blender 5.3.1）\n语义树 / AABB / BVH穿透 / 非流形与法线 / 面数"]
        L2 -- "定位 part_id 返工" --> DAG
        L2 -- "通过" --> L3["L3 隔离盲审（协议规范）\n双盲裁判 + max_blind_rounds 熔断"]
        L3 -- "按 part_id 返工" --> DAG
        L3 -- "通过 / 达人工交接点" --> PACK["确定性打包\npack_bundle.py + validate_bundle.py"]
    end

    PACK --> C2["契约产物: build_bundle.zip（KB级）\n+ manifest.json + parts.json"]

    subgraph S2["Skill 2: compute-render（无状态分片渲染）"]
        C2 --> RJ["render-job.json\nvalidate_render_job.py（强检 auto_teardown）"]
        RJ --> SP["shard_planner.py\n均衡连续分片 + --skip-existing"]
        SP --> LR["local_runner.py（Blender 5.3.1）\nSHA256校验 → 隔离解包 → 自动棚拍渲染 → try/finally强清理"]
        LR --> CF["collect_frames.py\n缺帧 / 魔数 / PNG IHDR尺寸 / SHA256清单"]
    end

    subgraph S3["Skill 3: asset-realtime-delivery（实时引擎交付）"]
        C2 --> DS["delivery-spec.json + parts.json\nvalidate_delivery_spec.py 交叉校验"]
        DS --> EXP["blender_export_glb.py（Blender 5.3.1）\n隔离解包 → Empty语义父子层级 / 按区合并 → 护件减面 → GLB + LOD"]
        EXP --> VGB["verify_glb_budget.py（纯标准库解析二进制GLB）\n体积 / 三角面 / Draw Calls / 贴图 / 100%语义节点与父子层级"]
    end

    CF --> OUT1["离线交付物\n高保真静帧 / 环绕序列 + frames_manifest.json"]
    VGB --> OUT2["实时交付物\nThree.js .glb（+ LOD）可拆解/爆炸视图资产"]
```

### 1.2 实机闭环量化证据（`examples/jet-engine/` × Blender 5.3.1）

| 流水线环节 | 确定性脚本 / 契约 | 真实喷气发动机样机实测结果 |
| :--- | :--- | :--- |
| **L1 静态预检** | [`validate_parts.py`](../contracts/validators/validate_parts.py) | 4 Section / 10 Part / 3 Interface / 43 对碰撞与净空检查，0 问题 |
| **DAG 增量分析** | [`dag_impact.py`](../skills/procedural-3d-build/scripts/dag_impact.py) | 修改 `exhaust_diffuser` 仅重算 `40_nozzle`（2/10 部件，`full_collision_recheck_required: false`）；修改共享接口自动提升为全量复验 |
| **L2 无头几何体检** | [`l2_geometry_check.py`](../skills/procedural-3d-build/scripts/l2_geometry_check.py) | Blender 5.3.1 重建 `5,712 / 24,000` 三角面、45 对 BVH 网格零穿透（含空心 `bypass_shroud` 对核心机的真实物理净空）、0 非流形边、全部有向体积 `> 0`；注入穿透/越界精确拦截并定位 `part_id` |
| **KB 级确定性打包** | [`pack_bundle.py`](../skills/procedural-3d-build/scripts/pack_bundle.py) | 压缩后仅 `10,916 bytes`（~10.7 KB，7 文件），同种子同源码重复打包 `zip_sha256` 字节级一致，绝对路径泄露拦截率 100% |
| **无状态分片渲染** | [`local_runner.py`](../skills/compute-render/scripts/local_runner.py) + [`collect_frames.py`](../skills/compute-render/scripts/collect_frames.py) | 仅消费 `build_bundle.zip` + `render-job.json`，2 分片 Cycles 渲染 4 帧环绕 PNG，IHDR 分辨率与 4 帧独立哈希全过，`--skip-existing` 精准单帧续渲，正常与异常路径均验证 `workspace_cleaned: true` |
| **语义保留 GLB 交付** | [`blender_export_glb.py`](../skills/asset-realtime-delivery/scripts/blender_export_glb.py) + [`verify_glb_budget.py`](../skills/asset-realtime-delivery/scripts/verify_glb_budget.py) | 护件减面 `5,712 → 3,678`（LOD0 `0.122 MB`）与 `2,296`（LOD1 `0.072 MB`），二进制 GLB 解析实测 14/14 语义节点完整率 `100%` 且 `<section.id> → <part.id>` 父子层级 0 破坏；按 Section 合并模式可将 Draw Calls 由 10 降至 5 |
| **物理隔离与宪法守卫** | [`verify_repo.py`](../scripts/verify_repo.py) + [`test_end_to_end_pipeline.py`](../tests/test_end_to_end_pipeline.py) | 删除任意两个 Skill 后剩余单个 Skill 全部独立跑通；54/54 单测全绿，CI `Quality Gate` 0 annotations |

---

## 二、用户路由与交互机制复盘

### 2.1 当前用户入口路由决策树

本套件同时支持**全链路顺序使用**与**按需单 Skill 切入**，路由规则全部收敛在 3 份精简 `SKILL.md`（字符数 `2,314` / `1,920` / `2,117`，均远低于 `3,500 chars` 上限）中：

```mermaid
flowchart LR
    REQ["用户发起 3D 需求"] --> Q1{"已有合规\nbuild_bundle.zip / .blend?"}
    Q1 -- "否（从想法/参考图起步）" --> Q2{"属于硬表面参数化装配?"}
    Q2 -- "否" --> STOP["拦截分流：不走脚本拼装\n建议原生 Mesh/雕刻管线"]
    Q2 -- "是" --> S1R["进入 Skill 1: procedural-3d-build\n四栏简报回读 → 确认 engine(blender:ready)"]

    Q1 -- "是" --> Q3{"用户目标产物?"}
    Q3 -- "高质量渲染图 / 动画序列" --> S2R["进入 Skill 2: compute-render\n简报回读 → 确认 adapter(local:ready / 云端:planned)\n强校验 auto_teardown & budget_cap"]
    Q3 -- "网页/引擎实时交互资产" --> S3R["进入 Skill 3: asset-realtime-delivery\n简报回读 → 确认 target(threejs_glb:ready / 其他:planned)\n确认语义节点树与面数/体积预算"]
    Q3 -- "两者都要" --> BOTH["以 build_bundle.zip 为唯一交接点\n并行/顺序进入 Skill 2 与 Skill 3"]
```

### 2.2 路由设计的优势与客观短板审计

#### 做得扎实的方面
1. **极低上下文税与清晰分层**：每个 `SKILL.md` 只负责路由边界、四栏简报回读、能力状态诚实声明与禁止清单；工作流细节、提示词、实战教训与 Adapter 规范全部按需加载。
2. **诚实能力门禁**：所有未实现的后端（`cadquery` / `openscad`、`modal` / `runpod` / `higgsfield` / `flamenco`、`unity_fbx` / `unreal_fbx` / `usdz`）在文档与脚本层双重拦死（`ADAPTER_NOT_READY` / `TARGET_NOT_READY`），彻底杜绝“假装已上线”。
3. **脚本化确定性反馈**：所有校验与执行脚本均输出结构化 JSON 与明确错误码，Agent 可依据精确 `part_id`、`missing_frames`、`missing_nodes` 做定向修复，而非盲猜。

#### 当前客观存在的短板与真实摩擦点
| 编号 | 短板 / 摩擦点 | 具体表现 | 影响面 |
| :--- | :--- | :--- | :--- |
| **G1** | **L3 盲审仍缺确定性出图与拼板脚本** | `blind-judge.md` 的隔离规则与熔断参数已完备，但 Skill 1 尚未提供多视角标准预览出图脚本（`--clay` / `--wire` / `--colors section` + 本地串行锁）和随机 A/B 盲审拼板脚本（自动把答案 `key` 隔离在盲审目录外）。 | 真实高细节项目进入 L3 视觉迭代时，Agent 需临时手写预览/拼板代码。 |
| **G2** | **L2 体检尚未覆盖“悬空孤立件”与接口接触验证** | 当前 `l2_geometry_check.py` 严查了包围盒、BVH 穿透、非流形、法线与面数，但尚未检查“应连接部件是否真实接触或留出过大悬空缝隙”（`BVHTree.find_nearest`）。 | 复杂多件装配中，若某支架/管路偏离设计位产生悬空，L2 不会报警，只能等 L3 视觉发现。 |
| **G3** | **契约 JSON 起草缺少轻量初始化脚手架** | 进入 Skill 2/3 时，需要手工或由 Agent 拼装 `render-job.json` / `delivery-spec.json` 并填写入包 `sha256`。 | 增加对话轮次摩擦，且 Agent 易填错相对路径或忘记刷新最新 `zip_sha256`。 |
| **G4** | **材质烘焙与 Three.js 真实浏览器视觉验收未打通** | `delivery-spec.schema.json` 已定义 `material_baking`，但 `blender_export_glb.py` 目前以无损 Principled BSDF 标量 PBR 导出为主，尚未实现按 Section 合并 UV + Cycles 纹理烘焙；同时缺少最小 Three.js 浏览器爆炸图视觉冒烟页。 | 遇到强依赖程序化磨损/划痕节点材质的高模时，直接导出 GLB 会丢失程序化细节；前端金属反光与爆炸图方向需人工打开验证。 |
| **G5** | **云端 GPU Adapter 尚未接入首个真实厂商** | 协议 `cloud-adapter-protocol.md` 已冻结，但尚无面向 Modal 或 RunPod 的真实执行脚本。 | 面对 100+ 帧 1080p/4K 高采样 Cycles 渲染时仍受本机算力上限约束。 |
| **G6** | **跨三 Skill 串联缺少“纯文档总路由速查卡”** | 三个 Skill 各自解耦是正确架构，但当用户一次提出“建 + 渲 + 导 GLB”复合需求时，尚无一页式的“跨 Skill 串联执行剧本（Playbook）”指引 Agent 如何以最短路径接力。 | 新手用户或初次接入的 Agent 宿主可能需要多读几份文档才能串起全流程。 |

---

## 三、后续演进分析与分波次建议

遵循 [`AGENTS.md`](../AGENTS.md) §4.1 **“极简优先（No abstraction before pain is real）”** 与 **“可扩展（通过 `engines/` / `adapters/` / `targets/` 增量扩展，不重写主干）”** 原则，建议按以下三波次按需演进：

### Wave 1（✅ 已在 Batch 5 完成 — 确定性工程底座与 Stage 0 上游路由）

> **最新进度**：以下 Wave 1 全部工具及 Stage 0 上游双轨路由（`preproduction-visuals.md` + `render_blueprint_svg.py`）已在 **Batch 5** 全部落地并经无头 Blender 5.3.1 与 CI 实测验收。

1. **L2 接触与悬空体检升级（Skill 1）**
   - 在 [`l2_geometry_check.py`](../skills/procedural-3d-build/scripts/l2_geometry_check.py) 中新增可选 `--check-floating` / 接口对接距离检查：利用 `BVHTree.find_nearest` 报告每个部件到最近邻部件的真实物理间隙，并与 `interfaces[*].tolerance` 对比，将“悬空支架/未接法兰”前移到零 LLM 成本的 L2 拦截。
2. **L3 视觉预览与防泄露盲审拼板脚本（Skill 1）**
   - 新增 `skills/procedural-3d-build/scripts/render_preview.py`（支持 `front/side/top/q_front`、`--clay`、`--wire`、`--colors section`、`--focus x,y,z --zoom N` 及本地文件锁排队防多 Builder 争抢 GPU）。
   - 新增 `skills/procedural-3d-build/scripts/make_blind_sheet.py`（输入候选图与可选参考图，随机打乱左右顺序输出中性命名拼板，并将 `key.json` 严格写入盲审目录之外，从工具层保证零泄露）。
3. **轻量契约初始化脚本（Skill 2 & Skill 3 各自独立内置）**
   - 在 `skills/compute-render/scripts/` 增加 `init_render_job.py`（输入 `build_bundle.zip` 自动算 `sha256` 并套用 `draft/review/final` 档位生成合法 `render-job.json`）。
   - 在 `skills/asset-realtime-delivery/scripts/` 增加 `init_delivery_spec.py`（输入 `build_bundle.zip` + `parts.json` 自动算 `sha256`、自动提取 `required_node_ids` 生成合法 `delivery-spec.json`）。
   - **收益**：保持零跨 Skill 耦合，同时将 Agent 手写契约出错率降至接近 0。

### Wave 2（Wave 2A 已在 Batch 6 完成，云端 GPU 待 Batch 7 落地）

> **最新进度**：Jet Engine v2（零悬空连接、程序化做旧/热变色金属、`standard`/`hero` 双档与 `shot_mode` 体积尾焰）、Skill 3 真实 Cycles PBR 纹理烘焙及轻量 `examples/threejs-viewer/index.html` 浏览器拆解验收页已在 **Batch 6** 落地实测；首个云端 GPU Adapter（Modal / RunPod）留待 Batch 7。

4. **接入首个真实云端 GPU Adapter（Skill 2，建议优先 `Modal` 或 `RunPod`）**
   - **选型建议**：
     - 优先 **`Modal`**：Python 原生声明式镜像（直接安装官方 Blender 5.x Linux 无头包）、按秒计费、容器退出即自动销毁，天然契合 `auto_teardown: true` 与 KB 级 `build_bundle.zip` 无状态分发；
     - 备选 **`RunPod`**：适合大批量单卡常驻分片渲染，需显式在 `try/finally` 调用 Pod Terminate API 并附销毁回执校验。
   - **工程要求**：严格按 [`cloud-adapter-protocol.md`](../skills/compute-render/adapters/cloud-adapter-protocol.md) 落地 `estimate()` → `provision()` → `dispatch_shard()` → `fetch_and_verify()` → `teardown()`，CI 用 Mock 测全生命周期与异常强销毁，本地按用户单次批准做小额真机冒烟。
5. **Cycles 程序化材质烘焙 + 最小 Three.js 浏览器验收页（Skill 3）**
   - 在 [`blender_export_glb.py`](../skills/asset-realtime-delivery/scripts/blender_export_glb.py) 中补齐 `material_baking.enabled == true` 路径：按 Section 合并 UV 展开（Smart UV Project / Lightmap Pack）、按 `budgets.max_texture_size` 烘焙 `base_color` / `roughness` / `metallic` / `normal` 并嵌入 GLB，同时由 `verify_glb_budget.py` 校验内嵌贴图边长。
   - 提供一个轻量独立的 `examples/threejs-viewer/` 静态 HTML（仅用于本地验收，不含重型前端框架），加载导出的 `.glb` 并内置柔和棚拍环境光、按 `parts.json` 顺序驱动爆炸视图滑块，验证 `getObjectByName("10_core")` / `bypass_shroud` 在真实 WebGL 渲染下无黑金属、无穿插。
6. **喷气发动机样机高细节实战演进（`examples/jet-engine/` v2）**
   - 以现有 10 部件骨架为基础，运用 `dag_impact.py` 实操一次真实局部高细节升级（添加螺栓法兰、外涵道加强筋、管路卡箍支架、程序化金属磨损材质），形成一套可复现的“局部改动不引发全量返工”的标杆案例与基准耗时数据。

### Wave 3（明确需求驱动 — 多引擎生态扩展）

7. **制造级 CAD 引擎后端（`cadquery`）**：仅当业务出现 3D 打印 / CNC 加工 / STEP 实体导出需求时，在 `skills/procedural-3d-build/engines/` 新增 `cadquery.md` 与对应 L2 B-Rep 实体校验脚本。
8. **多目标引擎交付（`unity_fbx` / `unreal_fbx` / `usdz`）**：遵循 [`target-adapter-protocol.md`](../skills/asset-realtime-delivery/targets/target-adapter-protocol.md) 按目标逐个落地坐标系、缩放单位与节点树校验器。

---

## 四、明确克制清单（Anti-Roadmap）

为防止架构腐化与过度工程，后续演进中应持续守住以下克制边界：

1. **绝不合并或打通三 Skill 内部代码**：宁可在两个 Skill 里各写 30 行小工具函数（如查找 Blender 路径、计算文件 SHA256），也不引入跨 Skill 共享内部包破坏“单 Skill 独立可运行”铁律。
2. **绝不为假想需求提前接入多家云渲染厂商**：在第一家云端 Adapter 经过真实项目账单验证前，不并行开发 3–4 家云商代码。
3. **绝不引入重型 Python 第三方依赖**：核心校验器、DAG、打包、分片与 GLB 解析继续坚持 Python 3.11+ 标准库，确保任何 Agent 环境开箱即用。
4. **绝不跨界硬做有机雕塑/写实角色**：坚持硬表面参数化装配第一性原理，非参数化资产继续由 Scope Guard 清晰分流。

---

## 五、Batch A – Batch D 演进落地记录（治理底座与多领域路由扩展）

在 Post-Phase 4 之后，仓库按独立架构审计结论完成了四个高杠杆工程批次的全量实机落地，并同步演进 GitHub Actions `Quality Gate`：

1. **Batch A（多智能体治理、独立审图与 L2/L2.5 深度体检）**
   - [`orchestrator_state.py`](../skills/procedural-3d-build/scripts/orchestrator_state.py)：确定性 Run Ledger 状态机、DAG 分层并行波次、配额硬熔断（`CIRCUIT_BREAKER_TRIPPED`）、Builder SHA256 写围栏（`BUILDER_SCOPE_VIOLATION`）、角色物理上下文信封（`pack-envelope`）与盲审停滞/震荡检测。
   - [`drawing-auditor.md`](../skills/procedural-3d-build/references/prompts/drawing-auditor.md) + [`audit_blueprint_overlay.py`](../skills/procedural-3d-build/scripts/audit_blueprint_overlay.py)：独立图纸与轮廓对齐审核，输出红/青差异叠加 PNG 与 IoU/宽高比指标。
   - [`l2_geometry_check.py`](../skills/procedural-3d-build/scripts/l2_geometry_check.py) + [`l2_5_render_qa.py`](../skills/procedural-3d-build/scripts/l2_5_render_qa.py)：升级 AABB Broad-Phase BVH、接口贴合实测（`--check-interfaces`）、单 Section 沙盒（`--only-section`）、细长面与连通分量体检，以及零 LLM 渲染黑图/裁切检查与 `part_id` 编号标注图。
2. **Batch B（契约 v1.1 与消费电子 / 电脑路由）**
   - 向上兼容扩展 [`parts.schema.json`](../contracts/schemas/parts.schema.json) 至 `1.1.0`（`domain_profile`、`obb`、光学/发光/丝印材质、接口所有权、`array_pattern`、`pivot`、`articulations`）。
   - 落地 [`consumer-electronics.md`](../skills/procedural-3d-build/references/profiles/consumer-electronics.md)、[`computing-hardware.md`](../skills/procedural-3d-build/references/profiles/computing-hardware.md)、[`cadquery-brep.md`](../skills/procedural-3d-build/engines/cadquery-brep.md)（诚实标注 `planned`）、[`electronics_kit.py`](../skills/procedural-3d-build/kits/electronics_kit.py) 与毫米级智能手机样机 [`examples/smartphone-flagship/`](../examples/smartphone-flagship/parts.json)（经无头 Blender 5.3.1 导出的 GLB 实测含 `KHR_materials_transmission` / `KHR_materials_clearcoat` 与 100% 语义树）。
3. **Batch C（重工业机械路由、载荷连通链与多关节扫掠）**
   - 在 [`validate_parts.py`](../contracts/validators/validate_parts.py) 增加重工 `LOAD_PATH_DISCONNECTED` 载荷连通链检查；在 [`l2_geometry_check.py`](../skills/procedural-3d-build/scripts/l2_geometry_check.py) 增加 `--check-articulations` 刚体链多位姿 BVH 防碰撞检验。
   - 落地 [`heavy-machinery.md`](../skills/procedural-3d-build/references/profiles/heavy-machinery.md)、[`machinery_kit.py`](../skills/procedural-3d-build/kits/machinery_kit.py) 与重载工业机械臂样机 [`examples/industrial-robot-arm/`](../examples/industrial-robot-arm/parts.json)。
4. **Batch D（多资产实例化大场景装配）**
   - 新增正交契约 [`scene.schema.json`](../contracts/schemas/scene.schema.json) 与校验器 [`validate_scene.py`](../contracts/validators/validate_scene.py)（场景边界、接地、实例碰撞、安全通道净空），并加入 [`verify_repo.py`](../scripts/verify_repo.py) 宪法守卫。
   - 落地 [`industrial-scene.md`](../skills/procedural-3d-build/references/profiles/industrial-scene.md)、无头实例化装配器 [`assemble_scene.py`](../skills/procedural-3d-build/scripts/assemble_scene.py) 与自动化产线场景 [`examples/automated-factory-cell/scene.json`](../examples/automated-factory-cell/scene.json)（4 台机械臂 + 1 台涡扇发动机，30 对象共享 15 个 glTF Mesh 数据块）。
