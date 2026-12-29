---
name: engineering-simulation
description: 正交独立工程仿真 Skill。消费 build_bundle / .STEP / .STL 与 parts.json 及 simulation-job.json，通过严格真实求解器（Tier S1 Blender bmesh 刚体质量/重心/倾覆/运动学净空、Tier S2 Gmsh+CalculiX 有限元应力/安全系数 FEA、Tier S3 MuJoCo 动力学）产出 simulation-result.json 与参数反改补丁（engineering-review.json）。
---

# engineering-simulation — 真实物理与 FEA 仿真路由中枢

本 Skill 是 `SpecBuilder-3D-Agent` 的第 4 个正交独立 Skill，仅通过 `contracts/` 契约层消费上游几何资产并向参数设计闭环反馈 `simulation-result.json` 与 `engineering-review.json`。

## 1. 铁律：`STRICT_REAL_SOLVE = True`（零伪造红线）

- **严禁伪造物理或应力数值**：禁止用 Python 简化公式或 LLM 估算假装 FEA von Mises 应力、位移或安全系数。
- **缺求解器诚实报错**：若目标求解器（如 `gmsh` / `ccx` / `mujoco`）未在宿主或隔离环境中就绪，脚本必须返回 `verdict: "SOLVER_NOT_READY"` 与结构化错误码 `SOLVER_NOT_READY`，禁止静默降级或编造数据。
- **强制自动清理**：`simulation-job.json -> safety` 必须显式声明 `auto_teardown: true`、`strict_real_solve: true` 与 `max_wall_time_minutes`，沙盒网格/求解目录在 `try/finally` 中强制清理。

## 2. 三层可插拔求解器路由（诚实标注状态）

完整单位换算、边界条件与隔离环境配置见 [references/solvers.md](references/solvers.md)：

| 层级 | 求解器 Adapter | 适用研究类型（`study_type`） | 当前状态 | 执行脚本 |
| :--- | :--- | :--- | :--- | :--- |
| **Tier S1** | `blender_bmesh` | `rigid_body_kinematics`（精确体积/质量/重心/惯量/倾覆角/多关节 BVH 净空 + 水密 `.STL` 导出） | **`ready`**（依赖无头 Blender 5.x） | `scripts/run_rigid_body_kinematics.py` |
| **Tier S2** | `gmsh_calculix` | `static_fea` / `modal_fea` / `thermal_fea` / `buckling_fea`（真实 `gmsh` 四面体网格 + `ccx` 有限元求解） | **`optional`**（探测到 `gmsh`+`ccx` 即 `ready`，否则报 `SOLVER_NOT_READY`） | `scripts/run_calculix_fea.py` |
| **Tier S3** | `mujoco` | `mujoco_dynamics`（多体接触动力学与重力稳定性） | **`planned`** | 规划中 |

## 3. 仿真反改闭环工作流（Loop L3）

1. **契约预检**：用 `contracts/validators/validate_simulation_job.py` 校验 `simulation-job.json`。
2. **执行真实求解器**：
   - 刚体与运动学：`python scripts/run_rigid_body_kinematics.py --job <job.json>`
   - 有限元应力 FEA：`python scripts/run_calculix_fea.py --job <job.json>`
3. **契约验真与反改补丁输出**：
   - 自动校验输出符合 `contracts/schemas/simulation-result.schema.json`。
   - 同时输出符合 `contracts/schemas/engineering-review.schema.json` 的独立评审报告（`domain: "physics"` 或 `"stress_fea"`），将最大应力/失稳热点写入 `spatial_overlays[]`，并在未达目标安全系数（`min_fos < target_fos`）或挠度超限时生成定量参数 `design_patches[]`，交由上游状态机执行增量重算与复验闭环。
