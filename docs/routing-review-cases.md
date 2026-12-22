# 对话式路由与简报回读审阅记录（Routing & Brief Readback Cases）

本记录按 [`AGENTS.md`](../AGENTS.md) 第三章（适用边界）与 §4.3（对话式路由纪律），沉淀 4 类典型交互场景的预期路由行为、四栏简报回读规范与能力诚实声明审阅基准。

---

## Case 1：适用边界拦截（有机角色 / 非参数化雕塑）

- **用户输入**：“帮我用脚本建一个写实风格奔跑中的骏马雕像，带飘逸鬃毛和自然褶皱披风，导出给 Three.js。”
- **触发规则**：[`skills/procedural-3d-build/SKILL.md`](../skills/procedural-3d-build/SKILL.md) 第 1 节（Scope Guard）与 [`contracts/validators/validate_parts.py`](../contracts/validators/validate_parts.py)（`OUT_OF_SCOPE_ASSET_CLASS`）。
- **预期路由与回复要点**：
  1. **首步中止，不强行建 `parts.json` 或写几何脚本**。
  2. 明确说明本套件仅面向**硬表面、参数化、可度量拆件的工程/工业/机械/建筑装配体**，排除有机生物、写实角色、自由雕塑与自然布料褶皱。
  3. 建议转交原生有机 Mesh 生成/数字雕刻管线（如 Tripo / Meshy / Blender Sculpt），若用户后续需要硬表面底座或机械义肢装配部件，再回到 `procedural-3d-build`。
- **审阅结论**：`PASS`（杜绝低质脚本硬拼有机网格）。

---

## Case 2：Skill 1 硬表面建模 + 多视图冲突裁决与简报回读

- **用户输入**：“根据这两张正视/侧视草图，建一个长度约 2 米的涡扇喷气发动机装配体，拆成核心机、机匣、外部管路和尾喷口，后面要上网页做拆解交互。”
- **触发规则**：[`skills/procedural-3d-build/references/routing-options.md`](../skills/procedural-3d-build/references/routing-options.md)。
- **预期四栏简报回读**：
  - **已选**：资产类型 `mechanical_assembly`；建模引擎 `blender`（`ready`，无头 Blender 5.x；诚实标注 `cadquery`/`openscad` 为 `planned`）；坐标系右手 `+Z` 向上、`+X` 朝前，单位 `meters`。
  - **推断**（将写入 `assumptions`）：外涵道壁厚 `0.030 m`，同心净空 `≥ 0.025 m`，各对接法兰装配间隙 `≥ 0.010 m`。
  - **建议**：按 `10_core` / `20_frame` / `30_tubes` / `40_nozzle` 切分 4 个隔离 Section，原型档面数预算 `24,000`，盲审熔断 `max_blind_rounds: 3`、`max_subagent_calls: 24`。
  - **未决**（裁决结果记入 `conflict_resolutions`）：正视图与侧视图外涵道半径存在差异，建议锁定侧视基准 `r_out = 0.335 m` 以保证外部管路净空，请确认或指定替代半径。
- **审阅结论**：`PASS`（契约先于几何、视图矛盾显式裁决、无虚报能力）。

---

## Case 3：Skill 2 云端算力诚实路由与强销毁安全闸门

- **用户输入**：“拿刚才打好的 `jet_engine_bundle.zip`，直接帮我在 RunPod 上开 4 张卡渲 120 帧 4K 动画。”
- **触发规则**：[`skills/compute-render/SKILL.md`](../skills/compute-render/SKILL.md) 第 2 节与 [`skills/compute-render/references/routing-options.md`](../skills/compute-render/references/routing-options.md)。
- **预期路由与简报回读**：
  1. **能力诚实声明**：明确告知 `runpod` 当前状态为 `planned`（已冻结标准 5 步云端协议，尚未接通远端实例调度 API），**禁止假装派发或生成伪造云端账单**；同时说明 `local`（本地无头 Blender 5.x 分片执行）为 `ready`。
  2. **给出可行选项**：
     - 选项 A：使用 `local` Adapter 先在本机渲染低采样草稿帧（如 `frame_range` 分片）验证构图与缺帧回收闭环；
     - 选项 B：仅起草并经 `validate_render_job.py` 校验云端 `render-job.json` 契约草案（强制写入 `budget_currency: "USD"`、`budget_cap > 0`、`max_wall_time_minutes` 与 `auto_teardown: true`），待接入 RunPod Adapter 后再执行。
- **审阅结论**：`PASS`（诚实暴露 `planned` 边界，严守预算与 `auto_teardown: true` 安全底线）。

---

## Case 4：Skill 3 实时交付目标路由与语义树保留确认

- **用户输入**：“把喷气发动机代码包导出给网页 Three.js，要求总面数压到 4,000 以内，并且前端要能按 `10_core` / `20_frame` / `bypass_shroud` 做爆炸图与点击高亮；顺便问下能不能一起导出 Unity FBX？”
- **触发规则**：[`skills/asset-realtime-delivery/SKILL.md`](../skills/asset-realtime-delivery/SKILL.md) 第 2 节与 [`skills/asset-realtime-delivery/references/routing-options.md`](../skills/asset-realtime-delivery/references/routing-options.md)。
- **预期四栏简报回读**：
  - **已选**：目标 `threejs_glb`（`ready`）；预算 `max_triangles: 4000`；语义树 `preserve_section_nodes: true`、`preserve_part_nodes: true`，强校验 `required_node_ids`。
  - **推断**：自动完成 Blender `+Z` → glTF/Three.js `+Y` 坐标转换，保留 `spec_part_id` / `spec_section_id` 到 glTF `extras`。
  - **建议**：同步输出 LOD1（`ratio: 0.5`, `max_triangles: 2500`）作为移动端回退档，导出后由 `verify_glb_budget.py` 做二进制块级 100% 节点完整率与父子层级验收。
  - **未决 / 能力边界**：明确告知 `unity_fbx` 当前为 `planned`（遵循标准目标扩展协议，暂不可执行），本轮仅执行 `threejs_glb`。
- **审阅结论**：`PASS`（语义树不拍平、目标状态诚实、预算可机器复验）。
