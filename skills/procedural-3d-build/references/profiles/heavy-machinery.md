# Domain Profile: Heavy Machinery（重工业机械 / 工程车辆 / 机床 / 工业机器人）

本规范定义 `domain_profile: "heavy_machinery"` 的载荷传递链、液压管线、多关节运动包络与工业材质验收规范。

---

## 1. 尺度、公差与结构角色

- **默认单位**：`meters`，典型重型机械装配间隙 `0.003 – 0.010 m`。
- **结构载荷传递链（Load-Path Connectivity，L1 强制检查）**：
  - 必须至少存在一个 `structural_role: "ground_base"` 接地基座（如底盘、履带架、机床床身或机器人底座）；
  - 所有非 `cosmetic` 部件必须通过 `depends_on` 或共享 `interfaces` 与 `ground_base` 构成连通图；任何断链结构件会在 L1 被 `LOAD_PATH_DISCONNECTED` 拦截。
- **推荐 Section 拆解**：
  - `10_pedestal` / `10_undercarriage`：接地基座与回转支承；
  - `20_arm_boom` / `20_gantry`：主受力箱梁、加强筋与液压伺服缸；
  - `30_wrist_tooling` / `30_end_effector`：执行器、夹爪、铲斗或主轴头。

## 2. 运动学与液压管线规范

- **多自由度关节（`articulations`）**：所有俯仰臂、回转台、伸缩缸须声明 `pivot`、`axis`、`min_value`/`max_value` 与 `check_states`，并在 L2 启用 `--check-articulations` 验证各极限位姿零网格穿透。
- **软管与电缆拖链**：使用 `kits/machinery_kit.py` 扫掠生成，中心线最小弯曲半径必须 `>= 1.5 × 管外径` 防止内壁自交捏瘪。

## 3. 渲染与实时交付联动

- **Skill 2（`compute-render`）**：建议配工业试验场/厂房硬光与人物/标尺比例参考。
- **Skill 3（`asset-realtime-delivery`）**：保留各关节精确 `pivot` 坐标与 `<section.id> -> <part.id>` 父子层级，支持前端实时驱动关节姿态演示；复杂磨损漆面按需开启 Cycles PBR 纹理烘焙。
