# 无状态分片渲染调度与回收协议（Dispatch Protocol）

本文档定义 `compute-render` 从契约校验、隔离解包、分片执行到帧完整性回收与强制销毁的标准协议。

---

## 阶段 1：双契约与防篡改预检

在启动任何算力节点前，必须按序通过以下确定性检查：

1. **作业契约校验**：
   ```bash
   python contracts/validators/validate_render_job.py <render-job.json>
   ```
   确认 `safety.auto_teardown === true`、`max_wall_time_minutes ∈ [1, 720]`、`retry_limit ∈ [0, 3]`，帧区间合法且分片策略与 `max_workers` 无冲突。
2. **代码包完整性校验**：
   - 计算 `bundle_ref.path` 对应压缩包的实时 SHA256，必须严格等于 `bundle_ref.sha256`（不一致时直接报错 `BUNDLE_SHA256_MISMATCH` 终止）。
   - 解包到**全新隔离临时目录**后，调用 `contracts/validators/validate_bundle.py` 校验 `manifest.json` 与所有源码文件的 SHA256、体积上限及零本机绝对路径泄露。

---

## 阶段 2：确定性分片规划与断点续渲

```bash
python skills/compute-render/scripts/shard_planner.py <render-job.json> \
  [--skip-existing <output_dir>]
```

- 按 `range(frame_start, frame_end + 1, frame_step)` 生成有序帧列表。
- `strategy == "single_node"`：归并为 1 个分片。
- `strategy == "frame_range"`：按 `min(max_workers, len(pending_frames))` 均匀切分为连续帧区间分片，保证各节点负载均衡。
- 启用 `--skip-existing` 时，自动跳过输出目录中已存在且非空的帧文件，支持断线或单帧重渲时零浪费续跑。

---

## 阶段 3：无状态分片执行与 `try/finally` 强制销毁

```bash
python skills/compute-render/scripts/local_runner.py <render-job.json> \
  [--workspace-root <dir>] [--skip-existing] [--dry-run]
```

所有 Adapter（本地与未来云端）必须严格履行以下执行与安全语义：

1. **单帧无状态确定性**：任意帧 `f` 的相机姿态、照明与几何必须仅由 `manifest.deterministic_seed` 与帧号 `f` 决定，确保不同节点渲染同一帧结果一致。
2. **单片超时与重试上限**：每个分片严格受剩余 `max_wall_time_minutes` 硬超时约束；失败最多重试 `safety.retry_limit` 次，超限即中止并上报失败分片。
3. **无头安全退出码**：调用 Blender 时强制携带 `--background --factory-startup --python-exit-code 1`，防止脚本异常被吞为 `0`。
4. **不可绕过的 `try/finally` 销毁**：
   - 本地 Adapter：在 `finally` 中强制删除隔离解包临时目录，并校验目录已从磁盘彻底清除（`teardown.workspace_cleaned == true`）。
   - 云端 Adapter：每台算力实例完成所分配分片并回收验证帧后，立即释放销毁该实例；任意异常或超时触发全局 `finally` 强制回收，杜绝闲置计费。

---

## 阶段 4：帧完整性回收与质量清单

```bash
python skills/compute-render/scripts/collect_frames.py <render-job.json> \
  [--workspace-root <dir>] [--output-manifest <tmp/frames_manifest.json>]
```

逐帧核验以下 4 项指标：
1. **存在性**：`frame_start .. frame_end`（步长 `frame_step`）无缺帧（缺失报 `MISSING_FRAMES`）。
2. **非空体积**：文件字节数大于最小阈值（避免 0 字节残帧）。
3. **文件头魔数与分辨率**：
   - `PNG`：校验 8 字节 PNG 签名并解析 `IHDR` 块，核验实际像素宽高严格等于 `render_config.width × height`（不符报 `RESOLUTION_MISMATCH`）。
   - `JPEG`：校验 `FF D8 FF` 魔数头。
   - `OPEN_EXR`：校验 `76 2F 31 01` 魔数头。
4. **可追溯哈希清单**：输出每帧相对路径、字节数与 SHA256，供后续合成或评审归档。
