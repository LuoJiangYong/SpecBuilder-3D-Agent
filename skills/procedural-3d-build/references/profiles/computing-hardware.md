# Domain Profile: Computing Hardware（笔记本 / 台式机 / 服务器 / 显示器）

本规范定义 `domain_profile: "computing_hardware"` 的模块化装配、重复阵列与转轴运动学验收规范。

---

## 1. 尺度、公差与 Section 拆解

- **默认单位**：`millimeters`，典型装配间隙 `0.15 – 0.50 mm`。
- **推荐 Section 拆解（以笔记本/工作站为例）**：
  - `10_base_deck`：底壳（D 面）、掌托与键盘承托板（C 面）、侧边 I/O 端口（USB-C/HDMI/散热出风口）；
  - `20_input_thermal`：键盘键帽阵列（使用 `array_pattern: grid`）、触控板、内部散热鳍片排与双风扇模组；
  - `30_hinge_lid`：阻尼转轴（声明 `iface_hinge_axis`）、A 面金属上盖、B 面窄边框与发光屏幕（必须声明精确 `pivot` 与 `articulations`）。

## 2. 阵列实例与转轴运动学规则

- **契约级阵列（`array_pattern`）**：超过 8 个重复标准件（键帽、散热鳍片、机箱散热孔、螺钉阵）必须使用 `array_pattern` 声明，禁止手写上百个重复 `part` 拖垮契约与 L2。
- **三态开合校验（`articulations`）**：可动盖板或侧透面板必须声明 `joint_type: "revolute"`、`axis`、`pivot` 与 `check_states`（如 `[0, 115, 180]` 度），确保合盖、常用工作角与最大开合角下屏幕与底壳/转轴均零穿透。

## 3. 实时交付不变量（Skill 3 联动）

- 转轴与屏幕盖板节点必须在 GLB 中保留精确 `pivot` 轴心（通过 `spec_pivot` 元数据与节点局部原点），支撑网页端直接驱动开合动画。
- 键帽、鳍片等重复件优先复用网格数据块降低 Draw Calls。
