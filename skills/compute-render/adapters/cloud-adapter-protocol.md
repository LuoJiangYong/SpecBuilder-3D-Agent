# Standard Cloud GPU Compute Adapter Protocol — [planned]

- **状态**：`planned`（标准扩展协议已冻结，具体云厂商实现按需新增 `adapters/<provider>.md` 与对应执行脚本，不修改主干调度逻辑）
- **适用 `adapter` 枚举**：`modal`、`runpod`、`higgsfield`、`flamenco`、`custom`

---

## 1. 强制安全前提（缺失即拒绝派发）

任何云端 Adapter 在申请远端算力前，必须通过 `validate_render_job.py` 并满足：

1. `safety.auto_teardown === true`（硬约束，不可关闭）
2. `safety.budget_currency ∈ {"USD", "CREDITS"}` 且 `safety.budget_cap > 0`
3. `safety.max_wall_time_minutes ∈ [1, 720]`
4. 凭证只能来自环境变量或运行时安全密钥管理，严禁写入 `render-job.json`、代码包或 Git 仓库。

---

## 2. 统一 5 步生命周期接口（扩展新厂商只需实现此 5 步）

| 生命周期阶段 | 输入 | 确定性输出 / 约束 |
| :--- | :--- | :--- |
| **`1. estimate()`** | `render_job` + 单帧实测基准秒数 | 预估总耗时、建议节点数与预估费用；若预估费用 `> safety.budget_cap` 则直接拒派发，且实际扣费前必须获用户明确确认。 |
| **`2. provision()`** | `shard_plan` + 硬件规格 | 按分片申请无状态单卡节点（记录 `instance_ids`）；仅传输 KB/MB 级 `build_bundle.zip` 与 `render-job.json`，禁止传输 GB 级 `.blend`。 |
| **`3. dispatch_shard()`** | `instance_id` + `shard` | 远端校验 `bundle_ref.sha256` 后以 `blender --background --factory-startup --python-exit-code 1` 重建并渲染分配帧区间；受 `max_wall_time_minutes` 硬超时与 `retry_limit` 控制。 |
| **`4. fetch_and_verify()`** | `instance_id` + `output_dir` | 拉回本节点渲染帧后立即执行 `scripts/collect_frames.py` 核验缺帧、魔数与分辨率；验收通过后立即进入该节点的 `teardown()`（不必等待慢节点）。 |
| **`5. teardown()`** | `instance_ids` | **强制绑定到外层 `try/finally`**；无论正常完成、校验失败、网络中断还是超时，必须调用云商销毁 API 释放全部实例并输出可读回销毁确认记录。 |

---

## 3. 节点级最小账单原则（借鉴真实农场经验）

- **单卡独立节点优先**：多台单卡按分片并行，每台完成所领帧并校验通过后立刻关机销毁，避免整批等待最后一台慢节点空烧费用。
- **不把本地参考素材打入上传包**：远端节点只接收通过 `validate_bundle.py` 的确定性源码包。
- **慢帧成本单独预估**：若渲染序列存在局部高耗时帧（如体积光/高反射帧），`estimate()` 需按高耗时帧上界而非冷帧均价估算预算。
