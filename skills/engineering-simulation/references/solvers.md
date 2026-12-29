# 工程仿真求解器协议、单位制与隔离环境规范

本规范定义 `engineering-simulation`（Skill 4）各求解器 Adapter 的物理单位、环境探测顺序与 `STRICT_REAL_SOLVE = True` 验收规则。

---

## 1. CalculiX / Gmsh 工程单位制（严禁单位混用）

`.STEP` CAD 实体与 CalculiX（`ccx`）静力学/热学默认采用 **mm-N-MPa-tonne** 一致工程单位制：

| 物理量 | `parts.json` 字段 | CalculiX `.inp` 单位 | 换算公式 |
| :--- | :--- | :--- | :--- |
| 长度 | `millimeters`（或 `meters × 1000`） | `mm` | `mm` |
| 集中载荷 / 分布力 | `load_cases[].force_n` | `N` | `N` |
| 弹性模量 $E$ | `materials[].youngs_modulus_gpa` | `MPa` (`N/mm²`) | `youngs_modulus_gpa * 1000.0` |
| 屈服强度 / von Mises 应力 | `materials[].yield_strength_mpa` | `MPa` (`N/mm²`) | `MPa` |
| 密度 $\rho$ | `materials[].density_kg_m3` | `tonne/mm³` | `density_kg_m3 * 1e-12` |
| 安全系数 FoS | `targets.min_fos` | 无量纲 | `yield_strength_mpa / max_von_mises_mpa` |

---

## 2. 二进制与隔离环境自动探测顺序（零硬编码本机路径）

1. **Blender（Tier S1）**：`--blender-bin` → 环境变量 `BLENDER_BIN` → `PATH` → 系统标准安装目录。
2. **Gmsh（Tier S2 网格器）**：`--gmsh-bin` → 环境变量 `GMSH_BIN` → `PATH` → `~/.cache/specbuilder_cae_tools/gmsh*/gmsh(.exe)`。
3. **CalculiX `ccx`（Tier S2 有限元求解器）**：`--ccx-bin` → 环境变量 `CCX_BIN` → `PATH` → `~/.cache/specbuilder_cae_tools/calculix*/**/ccx*(.exe)`。
4. 若未探测到有效二进制，必须诚实返回 `verdict: "SOLVER_NOT_READY"` 与 `errors: [{"code": "SOLVER_NOT_READY", ...}]`，绝不回退到伪造估算值。

---

## 3. 从真实 FEA 热点生成定量 `design_patches`

当实测 `min_fos < targets.min_fos` 且 `load_cases[0].target_param_on_fail` 指向 `parts.json` 中的可调截面/壁厚参数（如 `beam_thickness_mm`）时：
- 依据弯曲应力 $\sigma \propto 1/t^2$ 的物理尺度律，提出保守一阶缩放因子：
  $$k = \max\left(1.15,\; \sqrt{\frac{\text{target\_fos}}{\max(\text{min\_fos}, 0.05)}} \times 1.12\right)$$
- 生成 `operation: "set"` 补丁并严格钳位至该参数在 `parts.json` 中声明的 `[min, max]` 范围，连同峰应力节点坐标 `world_xyz`（写入 `spatial_overlays[]`）一并封装为标准 `engineering-review.json`（`domain: "stress_fea"`, `verdict: "HARD_VETO"`）。
- 上游应用补丁重建 3D 几何与 2D 图纸后，必须重新跑完真实 `gmsh + ccx` 求解器并实测 `min_fos >= targets.min_fos` 方可判定 `PASS`。
