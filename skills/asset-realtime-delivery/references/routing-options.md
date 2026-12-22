# 实时交付目标路由选项与简报回读模板

在执行减面与导出前，按真实可用能力向用户呈现目标与预算分叉选项，严禁将 `planned` 目标表述为当前可执行。

---

## 1. 目标引擎 Adapter 状态矩阵（`delivery-spec.json -> target`）

| Target | 状态 | 说明 |
| :--- | :--- | :--- |
| `threejs_glb` | **`ready`** | glTF 2.0 二进制 `.glb`（+Y 向上、金属-粗糙度 PBR、完整语义节点树，已在无头 Blender 5.3.1 实测，见 [../targets/threejs-glb.md](../targets/threejs-glb.md)）。 |
| `unity_fbx` | `planned` | Unity FBX 交付目标（遵循 [../targets/target-adapter-protocol.md](../targets/target-adapter-protocol.md)）。 |
| `unreal_fbx` | `planned` | Unreal Engine FBX/Nanite 交付目标（遵循标准扩展协议）。 |
| `usdz` | `planned` | Apple AR Quick Look / RealityKit USDZ 交付目标（遵循标准扩展协议）。 |

---

## 2. 实时渲染预算档位建议（`budgets`）

- **移动端 / 多实例轻量档**：`max_triangles: 15,000`，`max_file_size_mb: 5`，`max_draw_calls: 25`，`max_texture_size: 1024`
- **桌面网页标准交互档（默认推荐）**：`max_triangles: 50,000`，`max_file_size_mb: 15`，`max_draw_calls: 60`，`max_texture_size: 2048`
- **桌面单品 Hero 展台档**：`max_triangles: 250,000`，`max_file_size_mb: 40`，`max_draw_calls: 120`，`max_texture_size: 4096`

---

## 3. 简报回读模板（启动导出前确认）

```markdown
### 实时资产交付简报回读

- **已选**：
  - 资产来源：`<source_ref.type>` — `<source_ref.path>`（SHA256: `<prefix...>`）
  - 语义基准：`<parts_spec_path>`
  - 交付目标：`threejs_glb`（状态 `ready`）→ `<output_path>`
- **推断**：
  - 坐标系转换：导出器自动执行 Blender `+Z` 向上 → glTF/Three.js `+Y` 向上无损转换
- **建议**：
  - 语义树保留：`preserve_section_nodes = true`，`preserve_part_nodes = true`（支持 Three.js 拆解/爆炸视图与点击高亮）
  - 预算上限：`max_triangles = <N>`，`max_file_size_mb = <M>`，`max_draw_calls = <D>`，`max_texture_size = 1024`
- **未决**：
  - <是否需要生成多级 LOD 或启用纹理烘焙；若无则写“无”>

确认后我将校验 `delivery-spec.json`、执行无头导出并跑通二进制 GLB 预算与节点完整率验收。
```
