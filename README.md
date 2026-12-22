# SpecBuilder-3D-Agent

基于第一性原理的**契约驱动、代码即资产、算力与交付解耦**的硬表面 3D 工程化多智能体 Skill 套件。

核心治理与实施方案详见 [`AGENTS.md`](AGENTS.md) 与 [`docs/implementation-plan.md`](docs/implementation-plan.md)。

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
- **低耦合**：三个 Skill 严禁互相引用内部文件，仅通过 [`contracts/`](contracts/README.md) 下的纯数据契约协作，可整套使用，亦可单独安装任意一个。
- **可扩展**：建模后端（`engines/`）、云算力供应商（`adapters/`）与交付目标（`targets/`）均通过插件化规范扩展。

---

## 当前实施进度

| Phase | 范围 | 状态 |
| :--- | :--- | :--- |
| **Phase 0** | 根治理 `AGENTS.md`、4 份核心契约 Schema、L1 确定性校验器、仓库边界 CI 门禁 | `complete` |
| **Phase 1** | Skill 1 [`procedural-3d-build`](skills/procedural-3d-build/SKILL.md) + 喷气发动机样机 `examples/jet-engine/`（无头 Blender 5.3.1 闭环） | `complete` |
| **Phase 2** | Skill 2 [`compute-render`](skills/compute-render/SKILL.md)（`local` 无头分片渲染 + 标准云端扩展协议） | `complete` |
| **Phase 3** | Skill 3 [`asset-realtime-delivery`](skills/asset-realtime-delivery/SKILL.md)（`threejs_glb` 语义保留减面导出与预算验收） | `complete` |
| **Phase 4** | 端到端契约串联验证、对话式路由案例审阅与安装收口 | `planned` |

---

## 快速验证与本地质量门

要求：Python 3.11+（纯标准库，零第三方重依赖）；运行真实 L2 几何检查需本机安装 Blender 5.x（已在 **Blender 5.3.1** 实测）。

```bash
# 1. 全仓库宪法边界检查 + 全部单测（本机有 Blender 时自动运行真实无头 Blender L2 闭环测试）
python scripts/run_tests.py

# 2. 单独验证喷气发动机样机完整 Skill 1 闭环
python contracts/validators/validate_parts.py examples/jet-engine/parts.json
python skills/procedural-3d-build/scripts/dag_impact.py examples/jet-engine/parts.json --changed-parts exhaust_diffuser
python skills/procedural-3d-build/scripts/l2_geometry_check.py --project-dir examples/jet-engine --seed 42
python skills/procedural-3d-build/scripts/pack_bundle.py \
  --project-dir examples/jet-engine \
  --bundle-id jet_engine_v1 \
  --output-zip dist/jet_engine_bundle.zip

# 3. 单独验证 Skill 2 无状态分片渲染与缺帧校验（消费 build_bundle.zip + render-job.json）
python skills/compute-render/scripts/shard_planner.py path/to/render-job.json
python skills/compute-render/scripts/local_runner.py path/to/render-job.json
python skills/compute-render/scripts/collect_frames.py path/to/render-job.json

# 4. 单独验证 Skill 3 语义保留减面导出与 Three.js GLB 预算验收（消费 delivery-spec.json + parts.json）
python skills/asset-realtime-delivery/scripts/blender_export_glb.py path/to/delivery-spec.json
python skills/asset-realtime-delivery/scripts/verify_glb_budget.py path/to/delivery-spec.json
```

---

## 致谢与参考来源

- 无头 Blender 5.x `bmesh` 建模实践、Parts Inspector 算术复核与反确认偏误盲审经验部分参考开源项目 [`cth9191/blender-to-web`](https://github.com/cth9191/blender-to-web)（MIT License），并已严格按本仓库 [`AGENTS.md`](AGENTS.md) 第一性原理完成纯契约解耦重构。
