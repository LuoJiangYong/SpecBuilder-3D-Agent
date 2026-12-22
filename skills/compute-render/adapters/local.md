# Compute Adapter: Local Headless Blender (`local`) — [ready]

- **状态**：`ready`（当前已实现并经真实无头 **Blender 5.3.1** 实测）
- **执行脚本**：`scripts/local_runner.py`
- **支持契约**：`render-job.schema.json`（`adapter: "local"`）与 `build-bundle.schema.json`

---

## 1. 无状态隔离执行约定

1. **输入校验**：
   - 验证 `render-job.json` 全部必填与安全字段（`auto_teardown === true`）。
   - 验证 `bundle_ref.path` 压缩包实时 SHA256 与 `bundle_ref.sha256` 一致。
2. **隔离临时工作区**：
   - 使用系统临时目录创建独立解包目录（绝不污染源项目目录或 Git 工作区）。
   - 解包后执行 `validate_bundle.py` 验证 `manifest.json` 与所有文件 SHA256 及零本机绝对路径泄露。
3. **无头 Blender 5.x 启动参数**：
   ```bash
   blender --background --factory-startup --python-exit-code 1 \
     --python local_runner.py -- --inner ...
   ```
   - 默认按分片顺序串行执行（避免多进程争抢单机 CPU/GPU 导致帧时间暴增 20–80 倍）。
4. **自动确定性棚拍与环绕机位**：
   - 调用代码包内 `manifest.entrypoint`（如 `build.py`）的 `build_scene(parts_spec, seed=manifest.deterministic_seed)` 重建完整场景。
   - 若场景未预置相机，自动根据 `parts.json -> global_bounds` 居中构图，按帧号 `f` 确定性计算环绕轨道机位与三点中性棚拍灯光，确保任何合规 `build_bundle.zip` 均可零配置出图。
   - Blender 5.x 兼容：设置 `scene.render.image_settings.media_type = "IMAGE"`（包裹 `try/except` 兼容旧版），Cycles 下默认启用确定性 CPU 渲染（可选 `--prefer-gpu` 探测本地 GPU）。
5. **强制 `try/finally` 销毁**：
   - 无论渲染成功、超时还是报错，`finally` 均会递归删除临时解包目录，并在 JSON 报告中输出 `teardown: {"executed": true, "workspace_cleaned": true}`。
