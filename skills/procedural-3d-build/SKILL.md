---
name: procedural-3d-build
description: 契约驱动的硬表面参数化 3D 代码工程 Skill。支持双层用户路由、可控五环 Loop（视觉锁稿/工程蓝图/模型与2D图纸/仿真反改/质感渲染）、命名参数与安全表达式求解、解耦多领域独立评审聚合，经 L1/L2/L3 漏斗收敛并打包确定性 build_bundle.zip。
---

# procedural-3d-build — 确定性 3D 代码工程路由中枢

本 Skill 将尺寸简报、参考素材库或概念图转化为**参数化、可复现、可变量反改的代码即资产包（`build_bundle`）**，仅通过 `contracts/` 契约层与外部系统解耦协作。

## 1. 适用边界守卫（Scope Guard，首步必检）

- **适用**：硬表面、参数化、可度量拆件的工程/工业/机械/建筑装配体（`asset_class`：`hard_surface_parametric`、`mechanical_assembly`、`architectural`、`industrial_product`）。
- **明确排除**：有机生物、写实角色、自由雕塑、自然布料褶皱等非参数化资产。遇到此类需求时，**立即中止并说明适用边界**，建议转交原生 Mesh 管线，禁止脚本硬拼低质网格。

## 2. 双层对话式路由与可选 Stage 0（开工前必做）

按 [routing-options.md](references/routing-options.md) 采用**两层渐进路由**并输出四栏简报回读（**已选 / 推断 / 建议 / 未决**）：
- **第一层（4 选 1 工程预设）**：`quick_prototype`、`visual_showcase`、`precision_engineering`、`hero_fidelity`（支持开启 Hero 关键段双 Builder 赛马）。
- **4 条输入入口（Stage 0，见 [preproduction-visuals.md](references/preproduction-visuals.md)）**：
  - `E1` 直出契约；`E2` 原创视觉探索（无字概念图→正交四视图）；`E3` IP/既有参考库高保真直锁（只读挂载本地高清官方图，仅补生成缺失视角）；`E4` 多资产大场景（`scene.json`）。
- **第二层（按需展开）**：5 个可控 Loop（`L0`–`L4`）的 `manual_gate / auto_until_pass / skip` 策略、评审员开关与建模内核路由（`blender` 当前 `ready`；`cadquery` / `openscad` 当前 `planned`）。

## 3. 核心确定性工程闭环

完整流程见 [workflow.md](references/workflow.md)，实战避坑见 [lessons.md](references/lessons.md)：

1. **参数化契约先于几何（L1 + 审图）**：Lead 按 [lead.md](references/prompts/lead.md) 起草 `parts.json`（支持 `v1.2` 命名 `parameters`、`datums` 与结构化 `allowed_overlaps`），经 `validate_parts.py`、`scripts/resolve_params.py`、[parts-inspector.md](references/prompts/parts-inspector.md)、`render_blueprint_svg.py` 与 [drawing-auditor.md](references/prompts/drawing-auditor.md) 确认。
2. **可控状态机与并发隔离建造**：用 `scripts/orchestrator_state.py` 维护 Run Ledger、五环闸门（`approve-gate`/`set-loop-mode`）、多槽位并发写围栏（`open-fence`/`verify-fence`）、事件流（`events.jsonl`）与版本快照回滚（`apply-patch`/`rewind`）；Builder 按 [builder.md](references/prompts/builder.md) 仅改归属 Section 脚本。
3. **变量级增量 DAG 重算**：`design_patches` 修改参数/基准后，运行 `scripts/dag_impact.py` 沿 `param -> datum -> part -> section -> drawing_sheet` 仅重算最小子图。
4. **L2 确定性几何闸门**：运行 `scripts/l2_geometry_check.py`（BVH、浮空、接口、运动学扫描与拓扑体检）。
5. **L2.5 渲染体检 + 解耦多领域评审聚合**：`scripts/render_preview.py` 出图后经 `scripts/l2_5_render_qa.py`（含宽长比自适应覆盖率）体检，再经 `scripts/make_blind_sheet.py` 驱动独立评审并用 `scripts/score_aggregator.py` 执行一票否决、分歧仲裁与参数冲突拦截，回写 `record-review`。
6. **确定性打包**：运行 `scripts/pack_bundle.py` 输出零绝对路径泄露的 KB 级 `build_bundle.zip`。

## 4. 铁律与禁止清单

- 禁止跳过 `parts.json` 与 L1 预检直接写建模代码；禁止让生图模型幻觉尺寸标注。
- 禁止 Lead 写几何、禁止 Builder 越界写他人或公共文件、禁止自建自审。
- 禁止将本机绝对路径、参考图、蓝图或盲审答案打入代码包，禁止将 `.blend`/`.zip` 提交进 Git。
