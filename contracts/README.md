# Contracts — 跨 Skill 纯数据契约层

本目录是 `SpecBuilder-3D-Agent` 中 **唯一合法的跨 Skill 通信接口层**。所有 Skill 只依赖本目录定义的 JSON Schema 与对应校验器，不得直接读取其他 Skill 的内部源码或文档。

---

## 契约清单与读写矩阵

| 契约 Schema | 版本 | 主要写入方 | 主要读取方 | 对应 L1 校验器 |
| :--- | :--- | :--- | :--- | :--- |
| `schemas/parts.schema.json` | `1.0.0` / `1.1.0` / `1.2.0` | `procedural-3d-build`（架构阶段） | `procedural-3d-build`（建造/参数求解/校验）、`asset-realtime-delivery`（语义树与轴心保留） | `validators/validate_parts.py` |
| `schemas/engineering-review.schema.json` | `1.0.0` | 各独立领域评审员 / 聚合脚本 | `procedural-3d-build`（仲裁/参数反改补丁/状态机）、实时工作台（3D 空间标注） | `validators/validate_engineering_review.py` |
| `schemas/build-bundle.schema.json` | `1.0.0` | `procedural-3d-build`（打包阶段） | `compute-render`、`asset-realtime-delivery` | `validators/validate_bundle.py` |
| `schemas/render-job.schema.json` | `1.0.0` | `compute-render`（作业编排） | `compute-render`（分片与 Adapter 执行） | `validators/validate_render_job.py` |
| `schemas/delivery-spec.schema.json` | `1.0.0` | `asset-realtime-delivery`（交付编排） | `asset-realtime-delivery`（导出与预算验收） | `validators/validate_delivery_spec.py` |
| `schemas/scene.schema.json` | `1.0.0` / `1.1.0` | `procedural-3d-build`（场景装配，支持 `true_physical` / `showcase_diorama` 双尺度模式） | `procedural-3d-build`（实例化装配）、`compute-render`、`asset-realtime-delivery` | `validators/validate_scene.py` |
| `schemas/simulation-job.schema.json` | `1.0.0` | `engineering-simulation`（仿真作业编排） | `engineering-simulation`（刚体运动学 / Gmsh+CalculiX FEA / MuJoCo 求解器） | `validators/validate_simulation_job.py` |
| `schemas/simulation-result.schema.json` | `1.0.0` | `engineering-simulation`（真求解器输出） | `procedural-3d-build`（参数反改补丁）、实时工作台（3D 应力热点标注） | `validators/validate_simulation_result.py` |

---

## 契约变更同步规则

涉及任意 Schema 的必填字段、枚举值或结构变更时，必须在同一批次同步检查并更新：

1. `contracts/schemas/<name>.schema.json`
2. `contracts/validators/validate_<name>.py`
3. `tests/` 中对应的正负向测试用例
4. 消费该契约的 Skill 文档（`skills/*/SKILL.md` 及 `references/`）与 `examples/`
5. 本文件的版本与读写矩阵

---

## 校验器命令行用法

所有校验器仅依赖 Python 3.11+ 标准库，成功返回退出码 `0` 并输出 JSON 报告，失败返回非 `0` 并输出结构化错误码与定位路径：

```bash
python contracts/validators/validate_parts.py path/to/parts.json
python contracts/validators/validate_engineering_review.py path/to/review.json --parts path/to/parts.json
python contracts/validators/validate_bundle.py path/to/manifest.json --bundle-root path/to/bundle_dir
python contracts/validators/validate_render_job.py path/to/render-job.json
python contracts/validators/validate_delivery_spec.py path/to/delivery-spec.json
python contracts/validators/validate_simulation_job.py path/to/simulation-job.json
python contracts/validators/validate_simulation_result.py path/to/simulation-result.json
```
