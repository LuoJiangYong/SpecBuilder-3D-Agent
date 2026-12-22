# 离线高模 → 实时引擎交付流水线规范（Optimization Pipeline）

本文档定义 `asset-realtime-delivery` 在无头 Blender 5.x 下的语义树重建、护件减面、材质映射与二进制 `.glb` 验收规范（部分 Web 3D 减面与材质避坑经验参考开源 MIT 项目 `cth9191/blender-to-web`，并已按本仓库纯契约体系重构）。

---

## 阶段 1：契约与资产源防篡改校验

```bash
python contracts/validators/validate_delivery_spec.py <delivery-spec.json> \
  --parts-spec <parts.json>
```

执行导出前必须核验：
1. `delivery-spec.json` 与 `parts.json` 均通过 L1 校验，且 `required_node_ids` 全部存在于 `parts.json`。
2. `source_ref.path` 文件实时 SHA256 与 `source_ref.sha256` 完全一致（不一致报 `SOURCE_SHA256_MISMATCH`）。
3. 若 `source_ref.type == "build_bundle"`，在全新隔离临时目录解包并经 `validate_bundle.py` 校验，且所有执行包裹在 `try/finally` 中确保临时目录彻底销毁。

---

## 阶段 2：保留 `parts.json` 语义节点层级（关键机制）

> **Blender glTF 导出器核心事实**：Blender 的 `Collection` 不会被导出为 glTF 父节点；只有 **Object 父子层级** 才会映射为 glTF / Three.js 场景树节点。

因此导出前 `scripts/blender_export_glb.py` 强制执行以下层级规整：
1. 当 `semantic_tree.preserve_section_nodes == true` 时，按 `parts.json -> sections` 声明顺序，为每个 `section.id` 在原点 `(0, 0, 0)` 创建同名 `Empty` 父节点（避免在前端爆炸图里按质心排序导致同心嵌套的 `10_core` 与 `20_frame` 顺序错乱）。
2. 当 `semantic_tree.preserve_part_nodes == true` 时，将每个 `<part.id>` Mesh Object 挂为所属 `<section.id>` Empty 的子节点，并保持世界空间变换不变（`matrix_parent_inverse` 归正），同时保留 `spec_part_id` / `spec_section_id` / `spec_material_id` 自定义属性（通过 `export_extras=True` 写入 glTF `extras`）。
3. 当 `preserve_part_nodes == false` 但 `preserve_section_nodes == true` 时，可按 Section 将所属部件合并为单个 `<section.id>` Mesh 节点以降低 Draw Call。

---

## 阶段 3：预算驱动的护件减面与 LOD 策略

- **护件底线（防止小零件与紧固件被误删）**：逐部件计算当前评估后三角面数；当总面数超过 `budgets.max_triangles` 或需生成目标 LOD（`ratio < 1.0`）时，仅对高于最小结构面数下限（默认 `24` 三角面）的网格施加 `DECIMATE (COLLAPSE)` 修改器，避免细小紧固件、薄壁法兰或挂架块塌陷为退化面片。
- **单调多级 LOD**：若 `lod_levels` 非空且包含 `level > 0`，主路径 `output_path` 交付主资产（满足 `budgets.max_triangles` 与 LOD0 约束），其余 `level >= 1` 同步输出为同目录 `<stem>_lod<level>.glb` 文件，并逐级满足递减面数上限。

---

## 阶段 4：PBR 材质与实时展示避坑清单

- **标准金属-粗糙度 PBR**：优先保留 Principled BSDF 的 `Base Color` / `Metallic` / `Roughness` 因子与标准贴图槽位，原生无损映射至 glTF 2.0 `pbrMetallicRoughness`。
- **避免双重 AO 压黑**：切勿在导出顶点色与前端加载器两处同时叠乘环境光遮蔽（AO）。
- **冷态视图默认关闭自发光**：若资产含尾焰/指示灯类自发光槽位，冷态交付默认将 `emissive` 强度置 `0`，交由前端运行时按交互状态驱动。
- **高分辨率烘焙先按组合并**：若后续启用 2K/4K `material_baking`，须按 Section 或材质组合并后再展开唯一 UV 烘焙，避免逐小零件烘焙耗时暴增。
- **Three.js 金属反光提示**：前端预览金属硬表面 GLB 时需配置柔和明亮的棚拍环境贴图（PMREM/Studio HDRI），避免暗环境导致金属呈现“黑底黑块”。

---

## 阶段 5：纯标准库二进制 GLB 预算与语义树验收

```bash
python skills/asset-realtime-delivery/scripts/verify_glb_budget.py <delivery-spec.json> \
  [--workspace-root <dir>]
```

直接解析 `.glb` 二进制头与 JSON/BIN 块，校验：
1. glTF 2.0 魔数头与容器长度完整性（`INVALID_GLB_HEADER`）。
2. 文件体积 `<= budgets.max_file_size_mb`（`FILE_SIZE_EXCEEDED`）。
3. 场景图实例化三角面总数 `<= budgets.max_triangles`（`TRIANGLE_BUDGET_EXCEEDED`）。
4. Draw Call（实例化 Primitive 总数）`<= budgets.max_draw_calls`（`DRAW_CALL_BUDGET_EXCEEDED`）。
5. 内嵌 PNG/JPEG 贴图最大边长 `<= budgets.max_texture_size`（`TEXTURE_SIZE_EXCEEDED`）。
6. 语义节点完整率 100%（`MISSING_SEMANTIC_NODES`）及 `<section.id> → <part.id>` 父子归属关系（`SEMANTIC_HIERARCHY_BROKEN`）。
