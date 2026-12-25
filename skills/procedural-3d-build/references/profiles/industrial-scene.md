# Domain Profile: Industrial Scene（工业厂房 / 产线 / 机库 / 多设备大场景）

本规范定义 `domain_profile: "industrial_scene"` 的分层装配与实例化架构。

---

## 1. 核心原则：场景 ≠ 超大单零件

严禁将包含数十台设备与建筑壳体的工业大场景塞进单个扁平 `parts.json`。必须采用两级正交契约：
1. **资产层（Asset-Level，`parts.json` + `build_bundle.zip`）**：每类独立设备（如工业机械臂、CNC 机床、涡扇发动机、钢结构立柱）各自独立完成 L1/L2/L3 收敛并打包。
2. **场景层（Scene-Level，[scene.schema.json](../../../../contracts/schemas/scene.schema.json)）**：通过 `asset_catalog` 引用独立资产包，在 `placements` 中以变换矩阵进行零拷贝实例化摆放，并声明 `zones` 与禁止侵入的安全通道 `corridors`。

## 2. 场景级确定性校验与装配工作流

1. **L1 场景算术闸门**：运行 `python contracts/validators/validate_scene.py <scene.json>`，拦截实例越界、未接地（`INSTANCE_NOT_GROUNDED`）、设备间碰撞（`INSTANCE_COLLISION`）与安全通道侵占（`CORRIDOR_INTRUSION`）。
2. **无头实例化装配**：运行 `python skills/procedural-3d-build/scripts/assemble_scene.py <scene.json> [--export-glb <out.glb>]`。每种 `asset_id` 仅构建一次原型 Mesh 数据块，所有重复设备共享 Mesh Data，显著降低显存、GLB 体积与 Draw Calls。
3. **增量迭代优势**：修改某类设备时仅重跑该设备自身 DAG 与打包；调整车间布局时仅重跑场景级 L1 与实例化装配，零全量返工。

## 3. 下游渲染与实时交付联动

- **Skill 2（`compute-render`）**：大场景漫游优先结合已就绪的 `modal` 云端 GPU Adapter 分片渲染。
- **Skill 3（`asset-realtime-delivery`）**：借助共享 Mesh Data（glTF 多节点复用同一 `mesh` 索引 / GPU Instancing），可在网页端流畅渲染多台设备装配单元。
