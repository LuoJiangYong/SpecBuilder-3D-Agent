# Modal Cloud GPU Compute Adapter — [ready]

- **状态**：**`ready`**（当前可执行；遵循 [cloud-adapter-protocol.md](cloud-adapter-protocol.md) 全部 5 步生命周期与硬安全闸门）
- **适用 `adapter` 枚举**：`modal`
- **执行入口**：[`scripts/modal_runner.py`](../scripts/modal_runner.py)

---

## 1. 运行前提与零凭证泄露约束

1. 本地已安装 `modal` Python SDK（常规网络 `pip install modal`；若走本地系统代理请安装 `pip install "modal[api-proxy-support]"` 或额外安装 `aiohttp-socks`）并完成一次性认证 `modal setup`（凭据保存在本机用户目录 `~/.modal.toml`，严禁提交进 Git 仓库或打包进 `build_bundle.zip`）。
2. **Windows 系统代理自动适配**：在 Windows 环境下，若未显式设置 `HTTP_PROXY`/`HTTPS_PROXY`，`modal_runner.py` 会通过标准库 `winreg` 自动读取系统当前启用的代理并透传给 Modal gRPC 客户端，无需将代理地址写死进仓库或全局环境变量。
3. **强制安全闸门**：`render-job.json` 必须通过 `validate_render_job.py` 校验，满足 `safety.auto_teardown === true`、`safety.budget_currency ∈ {"USD", "CREDITS"}`、`safety.budget_cap > 0` 与 `max_wall_time_minutes ∈ [1, 720]`。

---

## 2. 支持 GPU 档位与成本预估（`estimate()` 硬门禁）

| GPU 档位 | 参考费率（USD / 秒） | 适用场景 |
| :--- | :--- | :--- |
| `T4` | `$0.000164` | 低采样预览与冒烟验证 |
| **`L4`（默认推荐）** | `$0.000222` | 1080p 64–128spp 高性价比 Cycles OPTIX 渲染 |
| `A10G` | `$0.000306` | 高复杂度体积光/高采样 1080p–4K 批量分片 |
| `L40S` / `A100` / `H100` | `$0.000542 – $0.001097` | 4K 电影级高采样重型帧 |

> 派发云端容器前，`estimate_modal_cost()` 自动结合目标分辨率、采样数、待渲帧数与容器冷启动缓冲估算总费用；若 `est_cost_usd > safety.budget_cap`，直接以 `BUDGET_CAP_EXCEEDED` 拦截，**零云端扣费**。

---

## 3. 无状态执行与强制销毁（`auto_teardown: true`）

1. **KB 级源码包透传**：仅将通过 SHA256 与 `validate_bundle.py` 校验的 KB 级 `build_bundle.zip` 字节流传入无状态 Modal 容器，远端复核 SHA256 后由无头 Linux Blender（Cycles `OPTIX`/`CUDA`）重建并渲染分配帧。
2. **并行分片与即时销毁**：按 `sharding.max_workers` 并发派发分片，所有远端容器运行在 Modal 临时会话 `with app.run():` 内；无论正常完成、超时或异常，均在 `try/finally` 中强制停止全部临时容器并清空本地/远端临时目录，输出完整销毁与成本证据。

## 4. 常用命令

```bash
# 1. 本地零扣费全流程预演（契约 + SHA256 + 预算估算 + 强销毁演练）
python skills/compute-render/scripts/modal_runner.py render-job.json --gpu L4 --dry-run

# 2. 真实云端 GPU 分片渲染 + 帧完整性核验 + H.264 MP4 成片封装（如 L4 排队可随时切换 --gpu A10G）
python skills/compute-render/scripts/modal_runner.py render-job.json --gpu A10G --detail-tier hero --shot-mode --show-progress --report-json modal_report.json
python skills/compute-render/scripts/collect_frames.py render-job.json
python skills/compute-render/scripts/assemble_video.py render-job.json --fps 24 --output-mp4 output.mp4
```
