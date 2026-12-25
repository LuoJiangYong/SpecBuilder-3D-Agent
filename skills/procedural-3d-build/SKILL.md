---
name: procedural-3d-build
description: 契约驱动的硬表面参数化 3D 工程建模 Skill。支持可选上游视觉探索（概念图/无字正交图）与确定性三视图工程蓝图，先起草并静态校验 parts.json，再以空间隔离与写审分离模式生成无头建模代码，经 L1/L2/L3 质量漏斗收敛后打包 KB 级 build_bundle.zip。
---

# procedural-3d-build — 契约驱动硬表面 3D 建模路由中枢

本 Skill 负责将尺寸需求、工程简报或参考正交图转化为**确定性、可复现的代码即资产包（`build_bundle`）**，仅通过 `contracts/` 契约层与外部系统解耦协作。

## 1. 适用边界守卫（Scope Guard，首步必检）

- **适用**：硬表面、参数化、可度量拆件的工程/工业/机械/建筑装配体（`asset_class`：`hard_surface_parametric`、`mechanical_assembly`、`architectural`、`industrial_product`）。
- **明确排除**：有机生物、写实角色、自由雕塑、自然布料褶皱等非参数化资产。遇到此类需求时，**立即中止并说明适用边界**，建议转交原生 Mesh 生成管线，禁止用脚本强行拼装低质网格。

## 2. 对话式路由与可选 Stage 0 入口（开工前必做）

按 [routing-options.md](references/routing-options.md) 向用户确认分叉并输出四栏简报回读（**已选 / 推断 / 建议 / 未决**）：
- **上游可选路线（Stage 0，见 [preproduction-visuals.md](references/preproduction-visuals.md)）**：
  - **路线 A（直出契约）**：已有明确尺寸/图纸 → 直接起草 `parts.json` 并用 `scripts/render_blueprint_svg.py` 出数学精确的三视图 CAD 蓝图确认。
  - **路线 B（视觉探索先行）**：仅有模糊想法 → 选用 `host_native`（如当前宿主内置生图能力）、`external_api` 或 `user_supplied` 生成无字概念图与无字正交图 → 换算比例起草 `parts.json` → `render_blueprint_svg.py` 出真工程蓝图（严禁让生图模型幻觉尺寸标注）。
- **领域路由 Profile（按需加载）**：按 `domain_profile` 挂载 [consumer-electronics.md](references/profiles/consumer-electronics.md)（手机/穿戴）或 [computing-hardware.md](references/profiles/computing-hardware.md)（电脑/笔记本），重工机械与大场景见 [routing-options.md](references/routing-options.md)。
- **引擎能力诚实标注**：`blender`（无头 Blender 5.x，见 [blender-headless.md](engines/blender-headless.md)）当前 `ready`；`cadquery`（[cadquery-brep.md](engines/cadquery-brep.md)）、`openscad` 当前为 `planned`。

## 3. 核心工作流与角色隔离

完整流程见 [workflow.md](references/workflow.md)，实战避坑见 [lessons.md](references/lessons.md)：

1. **契约先于几何（L1 + 独立审图）**：Lead 按 [lead.md](references/prompts/lead.md) 起草 `parts.json`，经 `validate_parts.py`、[parts-inspector.md](references/prompts/parts-inspector.md)、`render_blueprint_svg.py` 与独立 [drawing-auditor.md](references/prompts/drawing-auditor.md)（配合 `scripts/audit_blueprint_overlay.py`）确认尺寸与轮廓闭合。
2. **确定性调度与空间隔离建造**：用 `scripts/orchestrator_state.py` 维护 Run Ledger、DAG 分层并行波次、配额硬熔断、Builder 写围栏（`open-fence`/`verify-fence`）与角色上下文信封（`pack-envelope`）；各 Builder 按 [builder.md](references/prompts/builder.md) 仅编辑归属 Section 脚本。
3. **增量 DAG 重算**：变更后运行 `scripts/dag_impact.py` 仅重算最小受影响子图；共享接口或全局坐标变化时触发全量碰撞复验。
4. **L2 确定性几何闸门**：运行 `scripts/l2_geometry_check.py`（支持 Broad-Phase BVH、`--check-floating`、`--check-interfaces`、`--only-section`、细长面与连通分量体检）在无头 Blender 5.x 中校验几何与预算。
5. **L2.5 渲染体检与 L3 隔离盲审**：L2 全绿后用 `scripts/render_preview.py` 出图，经 `scripts/l2_5_render_qa.py` 自动查黑图/构图裁切并生成 `part_id` 编号图，再用 `scripts/make_blind_sheet.py` 驱动 [blind-judge.md](references/prompts/blind-judge.md)；超配额或震荡即由状态机硬熔断移交人工。
6. **确定性打包**：运行 `scripts/pack_bundle.py` 生成符合 [build-bundle.schema.json](../../contracts/schemas/build-bundle.schema.json) 的 KB 级 `build_bundle.zip`（自动剔除参考图/蓝图/审图/评审/信封目录并经 `validate_bundle.py` 校验零绝对路径泄露）。

## 4. 铁律与禁止清单

- 禁止跳过 `parts.json` 与 L1 预检直接写 3D 建模代码；禁止盲信生图模型画出的文字尺寸。
- 禁止 Lead 写几何代码，禁止 Builder 越界改他人脚本；禁止自建自审。
- 禁止将本机绝对路径、参考图、蓝图或盲审答案打入代码包，禁止将 `.blend`/`.zip` 提交进 Git。
