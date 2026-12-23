# 渲染算力路由选项与简报回读模板

开工前按真实可用能力呈现算力与渲染分叉选项，严禁将 `planned` 适配器表述为当前可直接执行。

---

## 1. 算力 Adapter 状态矩阵（`render-job.json -> adapter`）

| Adapter | 状态 | 说明 |
| :--- | :--- | :--- |
| `local` | **`ready`** | 本地无头 Blender 5.x 隔离解包与分片执行（默认串行防本机 GPU/CPU 争抢，见 [../adapters/local.md](../adapters/local.md)）。 |
| `modal` | **`ready`** | Modal 无服务器弹性 GPU 容器后端（`L4`/`A10G`/`A100`，内置 `estimate()` 预算硬门禁、Windows 系统代理自动探测与 `try/finally` 自动销毁，见 [../adapters/modal.md](../adapters/modal.md)）。 |
| `runpod` | `planned` | 按秒计费单卡 GPU 实例池后端（遵循标准云端协议）。 |
| `higgsfield` | `planned` | 托管云渲染后端（遵循标准云端协议）。 |
| `flamenco` | `planned` | 自建局域网/私有集群 Blender Flamenco 渲染农场后端。 |
| `custom` | `planned` | 自定义第三方/企业内部算力扩展接口。 |

---

## 2. 渲染引擎与质量档位建议（`render_config`）

### 渲染引擎（`renderer`）
- **`cycles`（默认推荐 / 无头最稳）**：纯路径追踪，在无显示器的 Linux/Windows 无头节点上均可稳定运行（支持 CPU 兜底与本地 GPU 自动探测）。
- **`eevee` / `workbench`**：适合有有效图形上下文时的快速预览；若无头环境无 OpenGL 上下文，`local_runner.py` 建议使用 `cycles`。

### 常用质量档位
- **快速联调 / 烟雾验证**：`320×180` 或 `640×360`，`samples: 8–16`，`PNG`，`cycles`
- **盲审草稿档（Draft）**：`960×540`，`samples: 32–48`，`PNG`
- **评审清晰档（Review）**：`1280×720` 或 `1920×1080`，`samples: 64–96`，`PNG`
- **最终交付档（Final）**：`1920×1080`，`samples: 128–256`，`PNG` 或 `OPEN_EXR`（启动大批量前务必先测单帧耗时与预算上限）

---

## 3. 简报回读模板（派发渲染前确认）

```markdown
### 渲染作业简报回读

- **已选**：
  - 代码包来源：`<bundle_ref.path>`（SHA256: `<prefix...>`）
  - 算力后端：`local`（状态 `ready`，本地无头 Blender 5.x）
  - 渲染规格：`<renderer>`，`<width>×<height>`，`<samples>` samples，帧区间 `<start>.. <end>`（步长 `<step>`）
- **推断**：
  - 相机与布光：使用基于 `parts.json -> global_bounds` 自动构图的确定性环绕棚拍机位（每帧纯函数映射）
- **建议**：
  - 分片策略：`frame_range`（`max_workers = 2`），开启 `--skip-existing` 支持断点续渲
  - 安全闸门：`max_wall_time_minutes = 30`，`retry_limit = 1`，`auto_teardown = true`
- **未决**：
  - <是否需要自定义相机角度或高采样最终交付档；若无则写“无”>

确认后我将校验 `render-job.json` 并启动无状态分片渲染。
```
