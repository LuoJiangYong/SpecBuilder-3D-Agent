# Target Adapter: Three.js glTF 2.0 Binary (`threejs_glb`) — [ready]

- **状态**：`ready`（当前已实现并经真实无头 **Blender 5.3.1** 实测）
- **导出脚本**：`scripts/blender_export_glb.py`
- **验收脚本**：`scripts/verify_glb_budget.py`
- **适用契约**：`delivery-spec.schema.json`（`target: "threejs_glb"`）

---

## 1. 导出规格与 Three.js 兼容性

1. **格式与坐标**：导出单文件自包含 glTF 2.0 二进制 `.glb`，开启 `export_yup=True` 自动将 Blender 右手 `+Z` 向上转换为 Three.js 原生右手 `+Y` 向上，物理单位保持 `meters`（`1 unit = 1 m`）。
2. **显式语义节点树**：
   - 每个 `section.id` 导出为 glTF Group/Empty 节点（如 `10_core`、`20_frame`、`30_tubes`、`40_nozzle`）。
   - 每个 `part.id` 导出为对应 Section 下的 Mesh 子节点（如 `intake_cone`、`bypass_shroud`），在 Three.js 中可直接通过 `gltf.scene.getObjectByName("bypass_shroud")` 精准控制显示、剖切或爆炸偏移。
   - 保留 `spec_part_id` / `spec_section_id` / `spec_material_id` 到 glTF `extras`（Three.js 中读取 `obj.userData`）。
3. **材质映射**：标准 `Principled BSDF` 映射为 glTF `pbrMetallicRoughness`；同一 `material_id` 共享材质定义以减少材质实例与着色器编译卡顿。
4. **验证门禁**：导出完成后由纯 Python 标准库 `verify_glb_budget.py` 直接解析 `.glb` 二进制块，硬性校验体积、真实三角面数、Draw Call、贴图分辨率与语义节点 100% 完整率。
5. **多版式交互验收页规范**：配套零构建 Three.js 验收页内置 `sand`（浅米色工程志默认）、`monograph`、`lab`、`kinematics`、`night` 4+1 版式预设，详见 [viewer-presets.md](../references/viewer-presets.md)。
