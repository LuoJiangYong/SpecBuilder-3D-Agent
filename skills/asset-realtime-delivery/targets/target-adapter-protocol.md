# Standard Target Adapter Extension Protocol — [planned]

- **状态**：`planned`（标准扩展协议已冻结；未来新增 `unity_fbx`、`unreal_fbx`、`usdz` 只需新增 `targets/<target>.md` 与对应导出/校验实现，不修改主干契约与 `threejs_glb` 流程）
- **适用 `target` 枚举**：`unity_fbx`、`unreal_fbx`、`usdz`

---

## 统一 4 步扩展契约

任何新交付目标 Adapter 必须实现以下 4 个确定性步骤并遵循零跨 Skill 引用铁律：

| 步骤 | 输入 | 强约束 |
| :--- | :--- | :--- |
| **`1. validate_contract()`** | `delivery-spec.json` + `parts.json` | 必须通过 `contracts/validators/validate_delivery_spec.py` 与 `source_ref.sha256` 校验。 |
| **`2. prepare_semantic_scene()`** | 无状态解包源资产 + `parts.json` | 依据 `semantic_tree` 构建目标引擎可识别的 `<section.id> → <part.id>` 父子层级；若源为 `build_bundle`，必须在 `try/finally` 中强制清理隔离临时目录。 |
| **`3. optimize_and_export()`** | `budgets` + `lod_levels` + `material_baking` | 执行护件减面、坐标系/轴向适配（如 Unity 左手系 / Unreal cm 单位 / USDZ 规范）并写出主交付物及多级 LOD。 |
| **`4. verify_deliverable()`** | 导出产物 + `delivery-spec.json` + `parts.json` | 脚本化核验文件体积、真实三角面数、Draw Call、贴图分辨率与 100% 语义节点完整率，输出结构化 JSON 报告。 |
