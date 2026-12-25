# 对话式路由选项与简报回读模板

开工前按真实可用能力向用户呈现关键分叉选项，绝不将 `planned` 能力表述为当前可执行。

---

## 1. 关键分叉选项清单

### 0. 上游视觉探索与工程蓝图路线（可选 Stage 0，见 [preproduction-visuals.md](preproduction-visuals.md)）
- **路线 A（直出契约 + 确定性蓝图）**：已有清晰尺寸/图纸 → 直接起草 `parts.json`，并用 `scripts/render_blueprint_svg.py` 输出数学闭合的三视图工程蓝图 `.svg`。
- **路线 B（视觉探索先行）**：想法尚模糊 → 先生成无字概念图与无字正交四视图（严禁由生图模型画假尺寸），再换算比例落盘 `parts.json` 并由 `render_blueprint_svg.py` 生成真工程蓝图。生图来源按真实环境三选一：
  - `host_native`：调用当前 Agent 宿主原生生图能力（如 Antigravity `image-generator` 或已接入的生图 MCP 工具）；
  - `external_api`：调用用户已配置的外部生图 CLI/API（凭环境变量运行）；
  - `user_supplied`：使用用户自备本地参考图。

### A. 领域模板路由（`domain_profile`）
- **`mechanical_assembly`（默认）**：机械/工业单体装配（米制，标准法兰与管路）。
- **`consumer_electronics`**：手机/平板/穿戴（毫米制、亚毫米接缝、超椭圆倒角、光学玻璃/屏幕发光槽位，规范见 [profiles/consumer-electronics.md](profiles/consumer-electronics.md)）。
- **`computing_hardware`**：笔记本/台式机/服务器（毫米制、阵列实例 `array_pattern`、转轴 `pivot` 与三态 `articulations`，规范见 [profiles/computing-hardware.md](profiles/computing-hardware.md)）。
- **`heavy_machinery`**：重工业机械/机床/工业机器人（米制、结构载荷传递链连通强检、液压管线最小弯曲半径与多关节位姿防碰撞，规范见 [profiles/heavy-machinery.md](profiles/heavy-machinery.md)）。
- **`industrial_scene`（多资产大场景）**：厂房/产线/机库（采用 `scene.json` 引用多个独立 `build_bundle` 并零拷贝实例化拼装，严禁塞进单一 `parts.json`，规范见 [profiles/industrial-scene.md](profiles/industrial-scene.md)）。
- **`architectural_shell`**：建筑与工业厂房外壳。

### A2. 建模引擎后端（`engine.name`）
- **`blender`（推荐 / 当前可用）**：无头 Blender 5.x（已在 5.3.1 实测），通过 `bmesh` 构建确定性硬表面网格并支持 L2 BVH 碰撞体检，详见 [../engines/blender-headless.md](../engines/blender-headless.md)。
- **`cadquery`（`planned`）**：参数化 B-Rep/STEP 实体内核后端，协议见 [../engines/cadquery-brep.md](../engines/cadquery-brep.md)（当前未安装/未启用，暂不可执行）。
- **`openscad`（`planned`）**：CSG 脚本后端（当前未实现，暂不可执行）。

### B. 物理单位与坐标系（`units` / `coordinate_system`）
- **默认推荐**：`meters` + 右手坐标系（`up_axis: "+Z"`, `forward_axis: "+X"`, `handedness: "right"`），与无头 Blender 原生坐标一致，避免导出换算歧义。
- **备选**：`millimeters`（小型精密零件）或 `+Y` 向上（需在下游转换时显式标注）。

### C. 几何精度与三角面预算档位（`quality_gates.total_triangle_budget`）
- **原型验证档（推荐起步）**：`10,000 – 30,000` 三角面，适合快速验证装配包络、接口配合与 DAG 增量重算。
- **高细节工程档**：`30,000 – 150,000` 三角面，适合精细倒角、螺栓阵列与近景离线渲染。

### D. L3 盲审熔断上限（`quality_gates`）
- **默认推荐**：`max_blind_rounds: 3`，`max_subagent_calls: 24`。
- **快速迭代**：`max_blind_rounds: 2`，`max_subagent_calls: 12`。
- **严苛验收**：`max_blind_rounds: 5`（契约上限），超限即强制熔断移交人工。

---

## 2. 简报回读模板（开工前输出给用户确认）

```markdown
### 建模任务简报回读

- **已选**：
  - 资产类型：`mechanical_assembly`（硬表面参数化装配体）
  - 建模引擎：`blender`（无头确定性构建）
  - 坐标系与单位：右手系 `+Z` 向上、`+X` 朝前，单位 `meters`
- **推断**（将写入 `parts.json -> assumptions`）：
  - <列出基于参考图或工程常识补全的壁厚、圆角、段数等假设>
- **建议**：
  - Section 拆解：`10_<模块A>` / `20_<模块B>` / ...
  - 预算与熔断：`total_triangle_budget = <N>`，`max_blind_rounds = 3`，`max_subagent_calls = 24`
- **未决**（需确认或记入 `conflict_resolutions`）：
  - <列出参考图矛盾或待确认尺寸；若无则写“无”>

确认后我将起草 `parts.json` 并运行 L1 静态闸门校验。
```
