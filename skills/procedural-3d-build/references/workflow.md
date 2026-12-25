# procedural-3d-build 端到端工作流规范

本文档定义契约驱动硬表面 3D 建模的 5 个强制阶段、输入输出契约与质量熔断规则。

---

## 阶段 0：边界拦截与简报回读

1. 校验资产类型是否属于硬表面参数化装配体；若属于有机/角色/自由雕塑，立刻停止并向用户说明边界。
2. 依据 [routing-options.md](routing-options.md) 与用户对齐引擎、单位、坐标系、面数预算和熔断阈值，并以 **已选 / 推断 / 建议 / 未决** 四栏回读确认。

---

## 阶段 1：契约起草与 L1 静态算术闸门

- **执行角色**：Lead（见 [prompts/lead.md](prompts/lead.md)）起草，Parts Inspector（见 [prompts/parts-inspector.md](prompts/parts-inspector.md)）复核。
- **单一事实来源**：产出项目根目录下的 `parts.json`，严格符合 [parts.schema.json](../../../contracts/schemas/parts.schema.json)。
- **关键必填要素**：
  - 统一 `units`（`meters` 或 `millimeters`）与右手 `coordinate_system`（默认 `up_axis: "+Z"`, `forward_axis: "+X"`, `handedness: "right"`）。
  - `global_bounds`、按物理包络切分的 `sections`（编号 `10_*`、`20_*`...）、每个 `part` 的 `bounds`、`material_id`、`depends_on` 与 `triangle_budget`。
  - 跨模块配合面显式声明在 `interfaces`（`iface_*`）中。
  - 若存在多视图/尺寸冲突，必须在 `conflict_resolutions` 中显式裁决，禁止静默猜测。
  - 必须设定 `quality_gates`：`max_blind_rounds`（1–5）、`max_subagent_calls`（1–500）、`total_triangle_budget`。
- **L1 确定性门禁与独立审图命令**：

```bash
python contracts/validators/validate_parts.py <project_dir>/parts.json
python skills/procedural-3d-build/scripts/render_blueprint_svg.py <project_dir>/parts.json --output <project_dir>/blueprints/blueprint.svg
python skills/procedural-3d-build/scripts/orchestrator_state.py init --parts <project_dir>/parts.json --ledger <project_dir>/.run_state/ledger.json
```

只有 L1 退出码为 `0` 且经独立 [prompts/drawing-auditor.md](prompts/drawing-auditor.md) 核验尺寸与轮廓闭合后，才允许进入阶段 2。

---

## 阶段 2：确定性调度、写围栏并行建造与 DAG 增量重算

- **执行角色**：每个 Section 分配独立 Builder（见 [prompts/builder.md](prompts/builder.md)），按 `orchestrator_state.py` 计算的 `build_waves` 分层并行执行。
- **机械隔离与写围栏**：
  - 派发前运行 `orchestrator_state.py record-call`、`pack-envelope --role builder` 与 `open-fence` 快照；返回后运行 `verify-fence` 校验 Builder **只改动了归属 `section.script_file`**。
  - 可用 `l2_geometry_check.py --only-section <section.id>` 做单 Section 沙盒预检。
  - 模块间对齐只读取 `parts.json` 的 `interfaces` 坐标与本 Section 包络尺寸，禁止跨模块硬编码内部变量。
  - 顶层 `build.py` 负责初始化干净场景、建立材质库、创建 `<section.id>` Collection 并按依赖序调用各 Section 脚本。
- **增量重算（变更发生时）**：

```bash
# 按显式变更零件或接口计算最小重算子图
python skills/procedural-3d-build/scripts/dag_impact.py <project_dir>/parts.json \
  --changed-parts compressor_stage

# 或对比新旧 parts.json 自动推导影响子图
python skills/procedural-3d-build/scripts/dag_impact.py <project_dir>/parts.json \
  --old-parts <old_parts.json>
```

规则：
- 若输出 `full_collision_recheck_required: false`，只需重跑 `impacted_sections` 对应模块并执行 L2 复验。
- 若输出 `full_collision_recheck_required: true`（涉及 `interfaces`、`coordinate_system`、`units` 或 `global_bounds` 变更），必须重验全局 L1 与全量 L2 碰撞。

---

## 阶段 3：L2 确定性几何闸门（无头真实引擎）

在真实无头 Blender 中完整重建装配体并执行脚本化几何体检：

```bash
python skills/procedural-3d-build/scripts/l2_geometry_check.py \
  --project-dir <project_dir> \
  --parts-spec parts.json \
  --entrypoint build.py \
  --seed 42
```

L2 必须全部通过以下 5 项检查：
1. **语义完整性**：`parts.json` 中每个 `section.id` 均存在同名 Collection，每个 `part.id` 均存在同名 Mesh Object。
2. **实际包围盒越界**：每个 Part 的真实世界空间包围盒不得超过其声明的 `bounds`（默认容差 `1e-4`）及其 `section.envelope` / `global_bounds`。
3. **真实网格穿透（BVH）**：任意两部件三角网格间不得发生真实相交穿透（包含 L1 中用 `allowed_overlaps` 放行的同轴空心壳体，L2 会按真实三角网格验证物理净空）。
4. **拓扑与法线健康**：无非流形边（`non_manifold_edges == 0`）、无零面积退化面、闭合流形体有向体积 `> 0`（法线朝外）。
5. **三角面预算**：单部件与总装三角面数不得超过 `triangle_budget` 与 `total_triangle_budget`。

---

## 阶段 4：L3 隔离盲审与预算熔断

- **启动前置条件**：L1 与 L2 均返回 `ok: true`；L1/L2 未过严禁浪费视觉/推理预算。
- **认知隔离**：由独立 Blind Judge（见 [prompts/blind-judge.md](prompts/blind-judge.md)）审阅多视角渲染图与参考基准，**禁止向其提供建模源码或实现细节**。
- **定向返工**：Blind Judge 输出定位到具体 `part_id` 的缺陷报告 → Lead 更新任务书或修订契约 → 通过 `dag_impact.py` 仅返工受影响 Builder → 重新通过 L1/L2。
- **预算熔断**：达到 `quality_gates.max_blind_rounds` 或累计子 Agent 调用达到 `quality_gates.max_subagent_calls` 仍未收敛时，**立即挂起循环并向用户提交当前缺陷摘要与人工接管建议**。

---

## 阶段 5：确定性打包与契约交付

验证收敛后，打包为无状态、零本机路径的 KB 级代码包（供下游渲染或实时交付消费者按契约消费）：

```bash
python skills/procedural-3d-build/scripts/pack_bundle.py \
  --project-dir <project_dir> \
  --bundle-id <bundle_id> \
  --output-zip <tmp_dir>/build_bundle.zip \
  --output-manifest <tmp_dir>/manifest.json
```

`pack_bundle.py` 会自动执行 L1 校验、绝对路径泄露扫描、生成符合 [build-bundle.schema.json](../../../contracts/schemas/build-bundle.schema.json) 的 `manifest.json` 并调用 `validate_bundle.py` 完成校验，输出字节级确定性压缩包。
