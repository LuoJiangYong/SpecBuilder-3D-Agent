---
name: compute-render
description: 无状态代码包分布式渲染调度 Skill。仅消费 build_bundle.zip 与 render-job.json 契约，经可插拔 Compute Adapter 执行校验、分片渲染、缺帧完整性回收与强制安全销毁（auto_teardown: true）。
---

# compute-render — 无状态代码包渲染调度路由中枢

本 Skill 负责将任意符合 [build-bundle.schema.json](../../contracts/schemas/build-bundle.schema.json) 的 KB/MB 级确定性代码包，按 [render-job.schema.json](../../contracts/schemas/render-job.schema.json) 调度至本地或云端算力节点完成无状态重建、分片渲染、回收校验与强制销毁。

## 1. 适用边界与输入契约（首步必检）

- **唯一输入接口**：`build_bundle.zip`（含 `manifest.json`）与 `render-job.json`。本 Skill 不关心上游建模流程，不依赖外部建模目录或预烘 `.blend` 大文件。
- **强制安全底线**：任何作业必须显式声明 `safety.auto_teardown: true`、`max_wall_time_minutes` 与 `retry_limit`；云端 Adapter 额外要求非 `NONE` 的 `budget_currency` 且 `budget_cap > 0`，缺失即由校验器直接拒执行。

## 2. 对话式路由与简报回读（执行前必做）

在生成 `render-job.json` 或发起渲染前，按 [routing-options.md](references/routing-options.md) 向用户确认分叉并输出四栏简报回读（**已选 / 推断 / 建议 / 未决**）。

> **Adapter 能力诚实标注**：
> - `local`（本地无头 Blender 5.x 分片执行，见 [local.md](adapters/local.md)）：**`ready`**（当前可执行）
> - `modal`（Modal 云端无服务器 GPU 分片执行，见 [modal.md](adapters/modal.md)）：**`ready`**（需本地 `modal setup` 认证，内置预算硬门禁与 `try/finally` 自动销毁）
> - `higgsfield` / `runpod` / `flamenco` / `custom`（标准协议见 [cloud-adapter-protocol.md](adapters/cloud-adapter-protocol.md)）：**`planned`**（当前未接通远端执行，禁止承诺可直接上云扣费）

## 3. 核心调度工作流

完整分片、容错与回收协议见 [dispatch-protocol.md](references/dispatch-protocol.md)，严禁跳过校验或销毁步骤：

1. **契约初始化与哈希门禁**：可用 `scripts/init_render_job.py` 从 `build_bundle.zip` 自动算哈希生成作业草案，再运行 `validate_render_job.py` 校验安全闸门，核验 `build_bundle.zip` 的实际 SHA256 与 `render-job.json -> bundle_ref.sha256` 一致。
2. **确定性分片规划**：运行 `scripts/shard_planner.py` 生成帧区间分片计划（支持 `--skip-existing` 断点续渲）。
3. **无状态重建与渲染（`try/finally` 强销毁）**：本地作业运行 `scripts/local_runner.py`，Modal 云端 GPU 作业先以 `scripts/modal_runner.py --dry-run` 预演预算上限再派发至云端 `L4/A10G` 并行渲染；无论成功或异常，均在 `finally` 中强制清理临时工作区与云端容器并记录销毁证据。
4. **帧完整性回收校验**：运行 `scripts/collect_frames.py` 检查缺帧、空文件、图像魔数与目标分辨率一致率，并输出帧级 SHA256 清单。
5. **可选视频封装**：全帧核验通过后，运行 `scripts/assemble_video.py` 自动调用 `ffmpeg` 将有序帧封装为通用 H.264（`yuv420p` / `+faststart`）`.mp4` 成片并输出文件 SHA256 与时长报告。

## 4. 铁律与禁止清单

- 禁止跳过 `validate_render_job.py` 或绕过 `auto_teardown: true` 安全闸门。
- 禁止消费 SHA256 不匹配或含本机绝对路径泄露的代码包。
- 禁止将未实现的 `planned` 云端 Adapter 包装为当前可执行能力，禁止将 API Key / Token / 渲染大图提交进 Git 仓库。
