---
name: asset-realtime-delivery
description: 离线硬表面 3D 资产面向实时引擎的语义保留交付 Skill。仅消费 build_bundle.zip（或 .blend）、parts.json 与 delivery-spec.json，经可插拔 Target Adapter 执行减面、材质映射与 Three.js GLB 导出，并通过纯标准库 GLB 预算与语义树完整率验收。
---

# asset-realtime-delivery — 实时引擎资产交付路由中枢

本 Skill 负责将离线高精度资产按 [delivery-spec.schema.json](../../contracts/schemas/delivery-spec.schema.json) 与 [parts.schema.json](../../contracts/schemas/parts.schema.json) 转化为满足实时渲染预算、且**完整保留 `parts.json` 语义节点层级**的实时交付物（如 Three.js `.glb`）。

## 1. 适用边界与输入契约（首步必检）

- **唯一输入接口**：`delivery-spec.json`、`parts.json` 与 `source_ref` 指向的资产源（`build_bundle` 代码包或 `.blend` 文件）。
- **核心不变量**：
  - **语义树完整保留**：当 `semantic_tree.preserve_section_nodes` / `preserve_part_nodes` 为 `true` 时，导出层级必须精确保留 `<section.id>` 与 `<part.id>` 节点及其父子关系，禁止静默拍平为单网格破坏前端爆炸图/拆解交互。
  - **预算硬门禁**：实际三角面数、文件体积 MB、Draw Call、贴图分辨率均不得突破 `budgets` 上限。

## 2. 对话式路由与简报回读（执行前必做）

在生成 `delivery-spec.json` 或执行导出前，按 [routing-options.md](references/routing-options.md) 与用户确认分叉并输出四栏简报回读（**已选 / 推断 / 建议 / 未决**）。

> **Target Adapter 能力诚实标注**：
> - `threejs_glb`（glTF 2.0 二进制 `.glb`，见 [threejs-glb.md](targets/threejs-glb.md)）：**`ready`**（当前可执行，已在无头 Blender 5.3.1 实测）
> - `unity_fbx` / `unreal_fbx` / `usdz`（标准扩展协议见 [target-adapter-protocol.md](targets/target-adapter-protocol.md)）：**`planned`**（当前未实现，禁止作为可执行目标承诺）

## 3. 核心交付工作流

完整减面、层级构建、烘焙与验收规范见 [optimization-pipeline.md](references/optimization-pipeline.md)：

1. **契约初始化与交叉预检**：可用 `scripts/init_delivery_spec.py` 自动算哈希并从 `parts.json` 提取 `required_node_ids`，再运行 `validate_delivery_spec.py <delivery-spec.json> --parts-spec <parts.json>` 校验预算、LOD 单调递减与 `bake_maps`。
2. **无头语义保留减面与导出**：运行 `scripts/blender_export_glb.py <delivery-spec.json>`，校验 `source_ref.sha256`，在隔离临时目录无状态重建（`try/finally` 强清理），按 `parts.json` 建立 `<section.id> → <part.id>` 显式父子层级、执行护件减面并导出 `.glb`（及可选多级 LOD）。
3. **二进制 GLB 预算与语义树验收**：运行 `scripts/verify_glb_budget.py <delivery-spec.json>` 直接解析 `.glb` 二进制块，核验面数、体积、Draw Call、内嵌贴图尺寸与节点完整率（100%）。

## 4. 铁律与禁止清单

- 禁止在未校验 `delivery-spec.json` 与 `source_ref.sha256` 前执行导出。
- 禁止为压低面数而擅自合并或丢弃 `semantic_tree` 声明保留的语义节点。
- 禁止将 `planned` 导出目标包装为当前可用，禁止将 `.glb` / `.fbx` / `.usdz` 二进制产物提交进 Git 仓库。
