# SpecBuilder-3D-Agent

基于第一性原理的**契约驱动、代码即资产、算力与交付解耦**的硬表面 3D 工程化多智能体 Skill 套件。

核心理念详见根目录最高治理文件 [`AGENTS.md`](AGENTS.md)。

---

## 架构总览（Monorepo：3 正交 Skill + 1 纯数据契约）

```text
[参考图 / 正交图 / 尺寸需求]
              │
              ▼  contracts/schemas/parts.schema.json
┌───────────────────────────────────────────────────┐
│ Skill 1: skills/procedural-3d-build/   [planned]  │
│ 契约预检 → 模块化并行代码建模 → L2/L3 校验与打包    │
└───────────────────────────────────────────────────┘
              │
              ▼  contracts/schemas/build-bundle.schema.json (KB级代码包)
       ┌──────┴──────┐
       ▼             ▼
┌──────────────────────────┐   ┌──────────────────────────────────┐
│ Skill 2:                 │   │ Skill 3:                         │
│ skills/compute-render/   │   │ skills/asset-realtime-delivery/  │
│ [planned]                │   │ [planned]                        │
│ 无状态分片渲染与安全销毁  │   │ 语义树保留减面与实时引擎交付     │
└──────────────────────────┘   └──────────────────────────────────┘
```

- **高内聚**：三个 Skill 分别负责“建模收敛”“算力渲染”“实时交付”，互不越界。
- **低耦合**：三个 Skill 严禁互相引用内部文件，仅通过 `contracts/` 下的纯数据契约协作，可整套使用，亦可单独安装任意一个。
- **可扩展**：建模后端（`engines/`）、云算力供应商（`adapters/`）与交付目标（`targets/`）均通过插件化规范扩展。

---

## 当前实施进度

| Phase | 范围 | 状态 |
| :--- | :--- | :--- |
| **Phase 0** | 根治理 `AGENTS.md`、4 份核心契约 Schema、L1 确定性校验器、仓库边界 CI 门禁 | `complete` |
| **Phase 1** | Skill 1 `procedural-3d-build` + 最小硬表面样机闭环 | `planned` |
| **Phase 2** | Skill 2 `compute-render`（`local` Adapter + 标准云端扩展协议） | `planned` |
| **Phase 3** | Skill 3 `asset-realtime-delivery`（`threejs-glb` Target Adapter） | `planned` |
| **Phase 4** | 端到端契约串联验证、对话式路由案例审阅与安装收口 | `planned` |

---

## 本地质量门运行

要求：Python 3.11+（仅使用标准库，零第三方重依赖）。

```bash
# 仓库边界、零跨 Skill 引用、死链与凭证扫描
python scripts/verify_repo.py

# 全量契约与边界测试
python scripts/run_tests.py
```
