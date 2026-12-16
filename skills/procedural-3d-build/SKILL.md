---
name: procedural-3d-build
description: 契约驱动的硬表面参数化 3D 工程建模 Skill。先起草并静态校验 parts.json 契约，再以空间隔离与写审分离模式生成无头确定性建模代码，经 L1/L2/L3 质量漏斗收敛后打包 KB 级可移植 build_bundle.zip。
---

# procedural-3d-build — 契约驱动硬表面 3D 建模路由中枢

本 Skill 负责将尺寸需求、工程简报或参考正交图转化为**确定性、可复现的代码即资产包（`build_bundle`）**，仅通过 `contracts/` 契约层与外部系统解耦协作。

## 1. 适用边界守卫（Scope Guard，首步必检）

- **适用**：硬表面、参数化、可度量拆件的工程/工业/机械/建筑装配体（对应 `parts.json` 的 `asset_class`：`hard_surface_parametric`、`mechanical_assembly`、`architectural`、`industrial_product`）。
- **明确排除**：有机生物、写实角色、自由雕塑、自然布料褶皱等非参数化资产。遇到此类需求时，**立即中止并说明适用边界**，建议转交原生 Mesh 生成管线，禁止用脚本强行拼装低质网格。

## 2. 对话式路由与简报回读（开工前必做）

在生成第一份 `parts.json` 或建模代码前，按 [routing-options.md](references/routing-options.md) 向用户确认关键分叉并输出简报回读，明确区分四栏：
- **已选**：用户已指定的坐标系、物理单位、核心尺寸与目标引擎。
- **推断**：从参考图或工程常识补全的参数（须同步写入 `parts.json` 的 `assumptions`）。
- **建议**：推荐的 Section 包络拆解、面数预算档位与盲审熔断上限。
- **未决**：存在多视图矛盾或待拍板的关键尺寸（裁决结果须记入 `conflict_resolutions`）。

> 引擎能力诚实标注：`blender`（无头 Blender 5.x，见 [blender-headless.md](engines/blender-headless.md)）当前可执行；`cadquery`、`openscad` 当前为 `planned`，禁止作为可执行后端承诺。

## 3. 核心工作流与角色隔离

完整 5 阶段操作流程见 [workflow.md](references/workflow.md)，实战避坑清单见 [lessons.md](references/lessons.md)，严禁跳过任何闸门：

1. **契约先于几何（L1）**：Lead 按 [lead.md](references/prompts/lead.md) 起草符合 [parts.schema.json](../../contracts/schemas/parts.schema.json) 的 `parts.json`，经 `validate_parts.py` 与独立 [parts-inspector.md](references/prompts/parts-inspector.md) 完成零渲染算术预检。
2. **空间隔离并行建造**：各 Builder 按 [builder.md](references/prompts/builder.md) 仅编辑归属 Section 的 `.py` 脚本，跨模块仅通过 `interfaces` 对齐。
3. **增量 DAG 重算**：变更后运行 `scripts/dag_impact.py` 输出最小重算子图；仅当共享接口、坐标系或全局包络变化时触发全量碰撞复验。
4. **L2 确定性几何闸门**：运行 `scripts/l2_geometry_check.py` 在无头 Blender 5.x 中重建场景，校验包围盒、BVH 真实网格穿透、非流形边、法线朝向与三角面预算。
5. **L3 隔离盲审与熔断**：仅在 L1/L2 全绿后启动 [blind-judge.md](references/prompts/blind-judge.md)；超 `max_blind_rounds` 或 `max_subagent_calls` 立即挂起移交人工。
6. **确定性打包**：运行 `scripts/pack_bundle.py` 生成符合 [build-bundle.schema.json](../../contracts/schemas/build-bundle.schema.json) 的 KB 级 `build_bundle.zip` 与 `manifest.json`，并经 `validate_bundle.py` 校验零本机绝对路径泄露。

## 4. 铁律与禁止清单

- 禁止跳过 `parts.json` 与 L1 预检直接写 3D 建模代码。
- 禁止 Lead 直接编写部件几何，禁止 Builder 越界修改其他 Section 脚本。
- 禁止自建自审；盲审裁判严禁读取源码或历史评审，项目内规则文件命名为 `RULES.md`/`SCORE.md` 防止泄露。
- 禁止将本机绝对路径或参考素材打入代码包，禁止将 `.blend`/`.zip` 等二进制提交进 Git。
