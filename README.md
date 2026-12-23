# SpecBuilder-3D-Agent

基于第一性原理的**契约驱动、代码即资产、算力与交付解耦**的硬表面 3D 工程化多智能体 Skill 套件。

核心治理、实施方案、复盘、体验指南与路由审阅记录详见：
- 最高治理宪法：[`AGENTS.md`](AGENTS.md)
- 一键体验与本地演示归档：[`examples/README.md`](examples/README.md) · [`docs/showcase/README.md`](docs/showcase/README.md)
- 完整实施方案：[`docs/implementation-plan.md`](docs/implementation-plan.md)
- 架构复盘与后续演进路线：[`docs/architecture-retrospective-and-roadmap.md`](docs/architecture-retrospective-and-roadmap.md)
- 对话式路由审阅记录：[`docs/routing-review-cases.md`](docs/routing-review-cases.md)
- 跨 Skill 纯数据契约：[`contracts/README.md`](contracts/README.md)

---

## 架构总览（Monorepo：3 正交 Skill + 1 纯数据契约）

```text
[参考图 / 正交图 / 尺寸需求]
              │
              ▼  contracts/schemas/parts.schema.json
┌───────────────────────────────────────────────────┐
│ Skill 1: skills/procedural-3d-build/   [ready]    │
│ 契约预检 → 模块化并行代码建模 → L2/L3 校验与打包    │
└───────────────────────────────────────────────────┘
              │
              ▼  contracts/schemas/build-bundle.schema.json (KB级代码包)
       ┌──────┴──────┐
       ▼             ▼
┌──────────────────────────┐   ┌──────────────────────────────────┐
│ Skill 2:                 │   │ Skill 3:                         │
│ skills/compute-render/   │   │ skills/asset-realtime-delivery/  │
│ [ready]                  │   │ [ready]                          │
│ 无状态分片渲染与安全销毁  │   │ 语义树保留减面与实时引擎交付     │
└──────────────────────────┘   └──────────────────────────────────┘
```

- **高内聚**：三个 Skill 分别负责“建模收敛”“算力渲染”“实时交付”，互不越界。
- **低耦合**：三个 Skill 严禁互相引用内部文件，仅通过 [`contracts/`](contracts/README.md) 下的纯数据契约协作；自动化隔离测试已验证**删除任意两个 Skill 目录后，剩余单个 Skill 仍可独立运行**。
- **可扩展**：建模后端（`engines/`）、云算力供应商（`adapters/`）与交付目标（`targets/`）均通过插件化规范扩展。

---

## 实施里程碑总览（Phase 0 → Phase 4 全闭环）

| Phase | 范围 | 状态 |
| :--- | :--- | :--- |
| **Phase 0** | 根治理 `AGENTS.md`、4 份核心契约 Schema、L1 确定性校验器、仓库边界 CI 门禁 | `complete` |
| **Phase 1** | Skill 1 [`procedural-3d-build`](skills/procedural-3d-build/SKILL.md) + 喷气发动机样机 `examples/jet-engine/`（无头 Blender 5.3.1 闭环） | `complete` |
| **Phase 2** | Skill 2 [`compute-render`](skills/compute-render/SKILL.md)（`local` 无头分片渲染 + 标准云端扩展协议） | `complete` |
| **Phase 3** | Skill 3 [`asset-realtime-delivery`](skills/asset-realtime-delivery/SKILL.md)（`threejs_glb` 语义保留减面导出与预算验收） | `complete` |
| **Phase 4** | 三 Skill 端到端契约串联验证、单 Skill 独立隔离测试、对话式路由审阅与安装收口 | `complete` |
| **Batch 5 (Wave 1 + Stage 0)** | 上游可选视觉/CAD 蓝图路由（`render_blueprint_svg.py`）、L2 悬空体检、L3 预览/防泄露盲审拼板、Skill 2/3 契约初始化脚本 | `complete` |
| **Batch 6 (Wave 2A)** | Jet Engine v2→v3（扭转翼型叶片、3D 弯曲扫掠管+波纹管、24 片收敛尾喷瓣片、轮式试车台架、`shot.json` 曲线与马赫环体积尾焰）、Skill 3 真实 Cycles 材质烘焙与 [`Three.js 拆解验收页`](examples/threejs-viewer/index.html) | `complete` |
| **Batch 7 (Jet Engine v4.3 + Modal Cloud GPU)** | 工业级开放桁架加力涡扇 **Jet Engine v4.3**（`hero` 451k 引擎 / 531k 含重型轨式试车台、零碰撞零悬空、热蓝钛尾喷与马赫环体积尾焰）+ Skill 2 [`modal`](skills/compute-render/adapters/modal.md) 云端 GPU 分片适配器（4 路 `NVIDIA A10G` 实机 8 帧 1080p 64spp `48.7s` / `$0.027 USD` / `auto_teardown` 闭环） | `complete` |

---

## 按需安装指南（通用标准 `SKILL.md`）

兼容 Codex、Claude Code、Antigravity、Hermes 等标准 Agent Skill 宿主；所有脚本仅依赖 **Python 3.11+ 标准库**，运行真实 3D 建模/渲染/GLB 导出需安装 **Blender 5.x**（已在 **Blender 5.3.1** 全链路实测）。

### 方式 A：整套安装（完整三段流水线）

直接克隆本仓库并将 `skills/` 注册至你的 Agent 宿主 Skill 目录（保留同级 `contracts/` 目录）：

```bash
git clone https://github.com/LuoJiangYong/SpecBuilder-3D-Agent.git
cd SpecBuilder-3D-Agent
python scripts/run_tests.py
```

### 方式 B：单 Skill 按需独立安装

由于跨 Skill 零引用，你可以**只复制 `contracts/` + 任意单个 `skills/<name>/`** 到目标目录即可独立运行：

- 仅需契约驱动建模与打包：拷贝 `contracts/` + `skills/procedural-3d-build/`
- 仅需消费代码包执行分片渲染：拷贝 `contracts/` + `skills/compute-render/`
- 仅需离线资产语义保留导出 Three.js GLB：拷贝 `contracts/` + `skills/asset-realtime-delivery/`

> 如自定义放置 `contracts/` 位置，所有脚本均支持通过 `--contracts-dir <path>` 显式指定契约目录；自定义 Blender 路径可通过 `--blender-bin <path>` 或环境变量 `BLENDER_BIN` 指定。

---

## 快速验证与本地质量门

```bash
# 1. 全仓库宪法边界检查 + 全部单测、单 Skill 独立测试与三 Skill 无头 Blender 5.3.1 端到端串联测试
python scripts/run_tests.py

# 2. Skill 1：喷气发动机样机 L1 契约校验 → 三视图蓝图 → DAG 增量分析 → L2 无头体检 → L3 预览/盲审拼板 → KB 级打包
python contracts/validators/validate_parts.py examples/jet-engine/parts.json
python skills/procedural-3d-build/scripts/render_blueprint_svg.py examples/jet-engine/parts.json --output dist/blueprint.svg
python skills/procedural-3d-build/scripts/dag_impact.py examples/jet-engine/parts.json --changed-parts exhaust_diffuser
python skills/procedural-3d-build/scripts/l2_geometry_check.py --project-dir examples/jet-engine --seed 42
python skills/procedural-3d-build/scripts/render_preview.py --project-dir examples/jet-engine --output-dir dist/previews --views q_front,side --colors section
python skills/procedural-3d-build/scripts/pack_bundle.py \
  --project-dir examples/jet-engine \
  --bundle-id jet_engine_v1 \
  --output-zip dist/jet_engine_bundle.zip

# 3. Skill 2：一键初始化 render-job.json → 无状态分片渲染与缺帧验收
python skills/compute-render/scripts/init_render_job.py --bundle-zip dist/jet_engine_bundle.zip --job-id jet_render_v1 --output dist/render-job.json
python skills/compute-render/scripts/local_runner.py dist/render-job.json
python skills/compute-render/scripts/collect_frames.py dist/render-job.json

# 4. Skill 3：一键初始化 delivery-spec.json → 语义保留减面导出与 GLB 预算验收
python skills/asset-realtime-delivery/scripts/init_delivery_spec.py --source dist/jet_engine_bundle.zip --delivery-id jet_glb_v1 --output dist/delivery-spec.json --max-triangles 4000
python skills/asset-realtime-delivery/scripts/blender_export_glb.py dist/delivery-spec.json
python skills/asset-realtime-delivery/scripts/verify_glb_budget.py dist/delivery-spec.json
```

---

## 致谢与参考来源

- 无头 Blender 5.x `bmesh` 建模实践、Parts Inspector 算术复核、反确认偏误盲审协议与 Web 3D 减面避坑经验部分参考开源项目 [`cth9191/blender-to-web`](https://github.com/cth9191/blender-to-web)（MIT License），并已严格按本仓库 [`AGENTS.md`](AGENTS.md) 第一性原理完成纯契约解耦重构。
