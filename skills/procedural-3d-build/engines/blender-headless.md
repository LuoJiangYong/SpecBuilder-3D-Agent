# Engine Spec: Headless Blender 5.x (`blender`)

本规范定义 `procedural-3d-build` 在无头 Blender 5.x（已在 **Blender 5.3.1** 实测）下的确定性建模与体检契约（部分 Blender 5.x 无头实操细节参考 MIT 开源项目 `cth9191/blender-to-web` 并按本仓库纯契约体系重构）。

---

## 1. 无头调用约定

- 统一使用无头干净模式启动，并**强制携带 `--python-exit-code 1`**（防止 Python 异常被 Blender 吞成退出码 `0`）：

```bash
blender --background --factory-startup --python-exit-code 1 --python <script.py> -- <args...>
```

- 项目入口 `build.py` 必须同时支持：
  1. 被外部调度脚本（如 `scripts/l2_geometry_check.py`）导入并调用 `build_scene(parts_spec: dict, seed: int = 42) -> dict`；
  2. 直接通过 `blender --background --factory-startup --python-exit-code 1 --python build.py -- --parts parts.json --seed 42 [--save-blend <tmp.blend>]` 独立运行。

---

## 2. 确定性几何构造规范

1. **优先使用 `bmesh` API**：
   - 使用 `bmesh.new()`、旋转扫描（lathe）、参数化棱柱/壳体与矩阵变换直接构建顶点和面。
   - 写入 Mesh 前统一执行 `bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)` 焊接接缝，再执行 `bmesh.ops.recalc_face_normals(bm, faces=bm.faces)` 保证法线朝外。
   - 硬表面平滑着色优先采用 `poly.use_smooth = True` 配合 `mesh.set_sharp_from_angle(angle=math.radians(35))`（包裹 `try/except` 兼容不同小版本）。
   - 禁止依赖视图上下文的交互式 `bpy.ops.mesh.*`。
2. **闭合流形与真实空腔**：
   - 每个硬表面实体须为闭合流形网格（`non_manifold_edges == 0`），无零面积退化面，闭合体有向体积 `> 0`。
   - 同心空心壳体（如外涵道机匣、尾喷筒）必须构造真实内外壁与端面封口，保证 L2 `BVHTree.FromPolygons` 实测**零三角网格穿透**。
3. **确定性随机种子**：
   - 任何伪随机细节必须通过 `random.Random(seed)` 派生，禁止使用未锁定种子的全局随机数或墙钟时间影响几何。
4. **零本机绝对路径**：
   - 所有源码路径仅基于 `Path(__file__).resolve().parent` 相对解析，严禁包含盘符或用户主目录绝对路径。

---

## 3. 语义树与命名契约（面向下游保留结构）

为保证 L2 校验准确归因以及下游实时引擎交付完整保留 `parts.json` 语义树：

- **Collection 命名**：每个 `section` 在主场景下创建与 `section["id"]` 完全同名的 Collection（如 `10_core`、`20_frame`、`30_tubes`、`40_nozzle`）。
- **Mesh Object 命名**：每个 `part` 生成唯一 Mesh Object，其 `obj.name` 严格等于 `part["id"]`，仅链接到所属 `<section.id>` Collection。
- **自定义元数据**：写入 `obj["spec_part_id"]`、`obj["spec_section_id"]`、`obj["spec_material_id"]`。
- **评估后网格提取规范（L2 体检）**：使用 `ev = obj.evaluated_get(depsgraph); me = ev.to_mesh(); me.calc_loop_triangles(); ...; ev.to_mesh_clear()` 安全获取带修改器效果的三角网格，避免内存泄漏；BVH 重叠定位热点时取两相交三角形中**较小的三角形重心**，避免长条外壳面把碰撞坐标拉偏。

---

## 4. Blender 5.x PBR 材质与渲染兼容提示

- 创建材质时检查 `if mat.node_tree is None: mat.use_nodes = True`（兼容 Blender 4.x 与 5.x 节点树默认启用行为）。
- 从 `parts.json -> materials` 映射标准 `Principled BSDF`：将 `base_color_hex` 按标准 sRGB → 线性 RGB 公式转换赋给 `Base Color`，映射 `metallic` 与 `roughness`，全局按 `material_id` 复用材质数据块。
- 若后续需要静帧输出，在 Blender 5.x 中设置 `scene.render.image_settings.media_type = "IMAGE"`（包裹 `try/except` 兼容旧版）并指定 `PNG`。
