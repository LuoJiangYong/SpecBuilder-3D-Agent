# SpecBuilder-3D-Agent 实施方案与实施批次规划

> **定位**：本仓库的系统性实施方案与 Phase 0 → Phase 4 演进路线图（同步并收敛自项目启动前的第一性原理规划稿，已按已验收基线与实机环境更新）。  
> **治理依据**：根目录最高治理文件 [`AGENTS.md`](../AGENTS.md) 与契约目录 [`contracts/README.md`](../contracts/README.md)。

---

## 1. 方法论裁剪清单（继承 vs 舍弃）

按“高内聚、低耦合、可扩展、无真实痛点不抽象”原则，确立本仓库的工程纪律：

| 维度 | 决策 | 具体执行方式 |
| :--- | :--- | :--- |
| **五条开发宪法 + AI 编码四原则** | **严格继承** | 落盘于 [`AGENTS.md`](../AGENTS.md)（高内聚、低耦合、可扩展、可追溯、极简优先；先想再写、精准手术、按功能控批次、目标驱动）。 |
| **工作流脚本化原则** | **严格继承** | 凡是易遗漏、参数确定、下游强消费的环节（契约校验、数学碰撞预检、DAG 影响分析、代码包打包、无头 Blender L2 几何检查、仓库边界校验），全部沉淀为 Python 3.11+ 标准库优先的确定性脚本。 |
| **SKILL.md 中心短、辐射厚** | **严格继承** | 每个独立 Skill 的 `SKILL.md` 严格控制在 `≤3500 chars`，只保留适用边界拦截、对话式简报回读触发点、主工作流路由与禁止清单；角色提示词、经验教训与引擎规范全部下沉至 `references/` 与 `engines/`/`adapters/`/`targets/`。 |
| **对话式选项与简报回读** | **严格继承** | 关键分叉点按真实可用能力呈现选项，明确区分 **已选 / 推断 / 建议 / 未决**；未实现后端/适配器诚实标注为 `planned`。 |
| **Phase + 审批门控功能批次 + CI 演进** | **严格继承** | 按完整功能结果规划批次（禁止无限拆微批次）；批内可按工程检查点做多次原子提交，每批完成后验证精确 SHA 的远端 CI（0 annotations）并停在验收边界。 |
| **跨 Agent `memory/` 目录** | **明确舍弃** | 不维护 `memory/`。以实时仓库、`contracts/`、Git 历史与 `scripts/verify_repo.py` 作为唯一事实来源，杜绝第二事实来源漂移。 |
| **手写三层 YAML 元数据** | **明确舍弃** | 不手写 `registry.yaml` / `dependencies.yaml`，由 `scripts/verify_repo.py` 自动化扫描跨 Skill 零引用、死链、凭证与禁用二进制。 |

---

## 2. 第一性原理六问（核心锚定）

| 维度 | 针对 `SpecBuilder-3D-Agent` 的工程答案 |
| :--- | :--- |
| **1. 用户结果** | 将高失败率的一句话 AI 3D 建模转化为**可复现、可度量、可局部增量重算、可卸载至云端 GPU、可按目标实时引擎交付**的硬表面 3D 资产工程流水线。 |
| **2. 不可变约束** | ① **契约先行**：无通过 L1 数学预检的 `parts.json` 禁止建模；<br>② **代码即资产**：建模输出必须是无头、幂等、确定性代码包（`build_bundle.zip`），而非仅靠 GUI 产生的黑盒二进制；<br>③ **物理与逻辑隔离**：3 个 Skill 严禁互相引用内部文件，仅通过 `contracts/` 通信；<br>④ **安全与成本硬闸门**：禁止凭证/重二进制入仓、盲审受轮次与调用上限熔断、云渲染强制声明 `budget_cap` / `max_wall_time_minutes` / `auto_teardown: true`；<br>⑤ **适用边界**：面向硬表面/参数化工程装配，有机生物/写实角色/自由雕塑主动拦截分流。 |
| **3. 最小机制** | **输入**：参考图/正交图/尺寸需求 → **处理**：L1 算术预检 → 模块化并行代码建模 → DAG 增量影响分析 → 无头真实引擎 L2 几何体检 → L3 隔离盲审 → 可选无状态分片渲染 / 语义保留实时交付 → **输出**：`parts.json`、`build_bundle.zip`、渲染帧集、Three.js GLB 资产。 |
| **4. 真实瓶颈** | ① LLM 隐空间缺乏欧氏几何一致性；<br>② 单上下文既建又审引发确认偏误与注意力退化；<br>③ 缺乏 `depends_on` DAG 导致局部微调触发全量返工与成本爆炸；<br>④ GB 级 `.blend` 难以跨节点分发，离线高模难以直接满足网页实时预算。 |
| **5. 架构选型** | **Monorepo + 3 正交独立 Skill + 1 套纯数据契约（`contracts/`）**：同仓保障契约与校验器原子同步，同时由 `scripts/verify_repo.py` 强制零跨 Skill 引用，保证删除任意两个 Skill 后剩余单个 Skill 仍可独立运行。 |
| **6. 成功证明** | ① 仓库边界与全套契约正负向测试 100% 通过且远端 CI 精确 0 annotations；<br>② 以视频同源的真实参数化喷气发动机样机 **`examples/jet-engine/`** 贯穿 Phase 1 → Phase 4，在本地真实无头 **Blender 5.3.1** 上跑通契约预检、模块化构建、DAG 增量分析、L2 几何检测、KB 级确定性打包、本地分片渲染与 Three.js GLB 语义树保留交付。 |

---

## 3. 对抗式审查（失败侧防护）

| 审查面 | 高危失败路径 | 硬性防护（契约 / 脚本 / 宪法） |
| :--- | :--- | :--- |
| **几何与输入** | 多视图矛盾或需求模糊时 Agent 静默猜测导致全局错位 | `parts.schema.json` 强制包含 `units`、`coordinate_system`、`assumptions` 与 `conflict_resolutions`；`validate_parts.py` 在写代码前拦截包络越界、AABB/同轴圆柱静碰与净空违规。 |
| **成本与收敛** | L3 盲审陷入无限返工循环烧穿预算 | 强制通过 `dag_impact.py` 按 `depends_on`/`interfaces` 计算最小重算子图；`quality_gates` 硬编码 `max_blind_rounds`（1–5）与 `max_subagent_calls`（1–500），超限强制挂起移交人工。 |
| **云算力与资金风险** | 远端 GPU 异常中断但实例未销毁导致持续扣费 | `render-job.schema.json` 与 `validate_render_job.py` 强制要求 `budget_cap`、`max_wall_time_minutes` 与 `auto_teardown: true`，缺失安全字段直接拒绝执行。 |
| **跨 Skill 隐性耦合** | 一个 Skill 直接读取或 import 另一个 Skill 的脚本或文档 | `scripts/verify_repo.py` 静态扫描 `skills/<A>/` 内所有文件，命中指向 `skills/<B>` 的引用立即阻断 CI（`CROSS_SKILL_REFERENCE`）。 |
| **代码包确定性漂移** | 代码包夹带本机绝对路径、未锁定随机种子或二进制污染 | `pack_bundle.py` 与 `validate_bundle.py` 强制固定 `deterministic_seed`、记录全文件 `sha256`、扫描禁止本机绝对路径（`ABSOLUTE_PATH_LEAK`）并生成固定时间戳/排序的字节级确定性压缩包。 |
| **仓库与隐私边界** | API Key、Token、`.blend`/`.glb`/`.zip` 产物误提交入仓 | `.gitignore` 屏蔽运行产物；`scripts/verify_repo.py` 强制执行凭证模式扫描与禁用二进制扩展名拦截。 |

---

## 4. 上游开源实战参考与解耦吸收约定

本仓库在建模实战规范与后续实时导出要点上，只读参考了开源 MIT 仓库 **`cth9191/blender-to-web`**（MIT License，含 `blender-by-parts` 与 `blender-to-web`）的一线实战经验，并严格执行以下吸收边界：

- **选择性吸收**：无头 Blender 建模的 `bmesh` / 通用几何工具函数组织方式、反确认偏误的盲审提示词隔离话术、真实 Blender 渲染/坐标系/法线/材质踩坑教训，以及高模减面烘焙与语义节点保留要点。
- **彻底解耦重构**：绝不照搬上游对特定云渲染厂商、特定大模型或双 Skill 紧耦合的硬编码；全面落地本仓库新增的 L1 确定性数学碰撞预检、DAG 增量影响分析、预算/轮次熔断器、跨 Skill 零引用铁律与可插拔 Adapter 协议。
- **合规致谢**：在借鉴了具体思路的文档及根目录 [`README.md`](../README.md) 中明确注明 MIT 参考来源。

---

## 5. 目标架构与脚本化边界

### 5.1 仓库目录蓝图

```text
SpecBuilder-3D-Agent/
├── AGENTS.md                           # 最高治理文件：5 条第一性原理公理 + 开发宪法 + 适用边界
├── README.md                           # 架构总览、阶段进度、本地质量门与参考致谢
├── docs/
│   └── implementation-plan.md          # 本文件：实施方案、裁剪决策与批次路线图
├── .gitignore                          # 屏蔽临时产物、渲染帧、大型二进制、环境变量
├── .github/workflows/ci.yml            # GitHub Actions 质量门（actions/checkout@v7 + setup-python@v7）
│
├── contracts/                          # 【纯数据契约层】唯一合法跨 Skill 通信介质
│   ├── README.md                       # 契约清单、读写矩阵与同步规则
│   ├── schemas/                        # parts / build-bundle / render-job / delivery-spec (Draft 2020-12)
│   └── validators/                     # Python 3.11+ 纯标准库 L1 确定性校验器
│
├── scripts/
│   ├── verify_repo.py                  # 宪法边界门禁：零跨 Skill 引用、SKILL.md 长度、死链、凭证、禁用二进制
│   └── run_tests.py                    # 统一本地/CI 质量门入口
│
├── skills/                             # 【3 个正交独立 Skill】
│   ├── procedural-3d-build/            # Skill 1（Phase 1）：契约建模、DAG 增量重算、L2 几何检查与打包
│   ├── compute-render/                 # Skill 2（Phase 2）：无状态代码包分片渲染与安全销毁
│   └── asset-realtime-delivery/        # Skill 3（Phase 3）：语义树保留减面、烘焙与 Three.js GLB 交付
│
├── examples/
│   └── jet-engine/                     # 贯穿 Phase 1 → Phase 4 的真实喷气发动机参数化装配样机（纯代码，零二进制）
└── tests/                              # 契约、守卫、Skill 单测与本地真实 Blender 5.3.1 集成测试
```

### 5.2 运行环境与真机验证基线

- **脚本运行时**：Python 3.11+（本机已验证 Python `3.14.3`；CI 运行 Python `3.12`），坚持标准库优先、零第三方重依赖。
- **真实 3D 引擎**：本机全程对接真实无头 **Blender 5.3.1**（`--background --factory-startup --python`）执行建模、L2 几何检查、分片渲染与 GLB 导出，不以空壳 Mock 替代真机验证；GitHub Actions 无 Blender 环境下保持纯契约/脚本测试全量绿灯并优雅跳过 Blender 专属集成用例。

---

## 6. 实施批次路线图（Phase 0 → Phase 4）

| Batch / Phase | 目标范围与核心功能结果 | 状态 |
| :--- | :--- | :--- |
| **Batch 0（Phase 0）** | 根治理 `AGENTS.md`、4 份核心契约 Schema、4 个 L1 确定性校验器、`verify_repo.py` / `run_tests.py`、21 项单测与 GitHub Actions CI（0 annotations） | `complete`（已验收基线 `a72751f`） |
| **Batch 1（Phase 1）** | Skill 1 `procedural-3d-build` 路由/工作流/角色提示词/踩坑教训/无头 Blender 5.x 规范、`dag_impact.py`、`pack_bundle.py`、`l2_geometry_check.py`、真实喷气发动机样机 `examples/jet-engine/` 及本地 Blender 5.3.1 正负向闭环测试 | `complete` |
| **Batch 2（Phase 2）** | Skill 2 `compute-render`：消费 `build_bundle.zip` + `render-job.json` 在本地无头 Blender 5.3.1 真实分片渲染喷气发动机 + 标准云端 GPU Adapter 扩展协议与安全销毁闸门 | `complete` |
| **Batch 3（Phase 3）** | Skill 3 `asset-realtime-delivery`：消费喷气发动机资产与 `parts.json` 语义树，执行减面烘焙并导出 Three.js GLB + 面数/体积/节点完整率校验 | `complete` |
| **Batch 4（Phase 4）** | 三 Skill 端到端契约串联、单 Skill 独立可运行验证（删除任意两个 Skill 后单跑通过）、对话式路由审阅与安装指南收口 | `complete` |
