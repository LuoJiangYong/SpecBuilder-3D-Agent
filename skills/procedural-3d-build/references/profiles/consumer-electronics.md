# Domain Profile: Consumer Electronics（手机 / 平板 / 穿戴）

本规范定义 `domain_profile: "consumer_electronics"` 的契约约束、几何精度、光学材质与验收标准。

---

## 1. 尺度、公差与坐标系预设

- **默认单位**：`millimeters`（严禁混用米制导致 0.05 mm 缝隙被舍入）。
- **典型公差**：外框与玻璃盖板接缝 `0.05 – 0.20 mm`（对应 `floating_tolerance: 0.35 mm`、`interfaces.tolerance: 0.15 mm`）；禁止零间隙重合面（防止 Z-fighting 和 L2 BVH 误判穿透）。
- **推荐 Section 拆解**：
  - `10_chassis`：超椭圆圆角金属中框、侧边实体按键、底部 I/O 端口槽位、背板玻璃/陶瓷盖板；
  - `20_display`：OLED 发光显示层（带 `decal_slot`）、正面微弧玻璃盖板（`transmission` + `ior`）；
  - `30_camera_module`：阶梯式 CNC 镜头岛、镜圈金属环与蓝宝石光学镜片阵列（使用 `array_pattern`）。

## 2. 几何与引擎路由

- **优先引擎**：`cadquery`（OpenCASCADE B-Rep 精确 G2 圆角/微孔布尔/STEP 导出，需环境已安装，当前状态见 [../../engines/cadquery-brep.md](../../engines/cadquery-brep.md)）。
- **当前默认可执行引擎**：`blender`（无头 Blender 5.x，配合 `kits/electronics_kit.py` 的超椭圆倒角拉伸、阶梯镜头环与光学 PBR 构造器，严禁使用易破面的非流形布尔）。

## 3. 光学材质与实时交付不变量

- 玻璃/蓝宝石镜片显式声明 `transmission`（`0.85–0.96`）、`ior`（`1.45–1.77`）、低 `roughness`（`0.02–0.08`）。
- 阳极氧化/陶瓷背板使用 `coat_weight` 模拟透明清漆反射。
- 屏幕显示面单独成槽位或独立 `part_id`，配置 `emission_color_hex` / `emission_strength` 与 `decal_slot`，保证前端 Three.js 可动态替换壁纸或 UI 视频纹理。

## 4. 专属质量验收点

- **L1**：检查屏幕与中框齐平度、接口 `owner_part_id` / `mating_part_id` 归属、微孔与按键不越界。
- **L2**：开启 `--check-floating --check-interfaces --max-sliver-ratio 0.25`，防止倒角细长面破坏金属高光。
- **L2.5 / L3**：棚拍需高反光柔光箱 + 轮廓光，严检中框倒角高光连续性与镜头同轴度。
