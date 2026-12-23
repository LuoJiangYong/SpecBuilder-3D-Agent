# Examples — 端到端喷气发动机样机（v4.4）与 Three.js 拆解验收

本目录提供一套**零重二进制污染、可一键复现**的工业级加力涡扇发动机参数化标杆工程，完整演示 `SpecBuilder-3D-Agent` 的三段正交流水线。完整成品图与视频直链见 **[`docs/showcase/GALLERY.md`](../docs/showcase/GALLERY.md)**。

---

## 目录结构

| 路径 | 职责 | 是否提交进 Git |
| :--- | :--- | :--- |
| [`examples/jet-engine/`](jet-engine/parts.json) | 纯净 Code-as-Asset 加力涡扇 **Jet Engine v4.4** 源码（`parts.json`、`shot.json`、`kit.py`、`build.py`、`sections/s10..s40.py`）：`standard` 档 21,368 面 / `hero` 档 454,204 面（含重型轨式试车台与机库超 53 万面），含 36 片尾喷真联动、烧红火焰稳定器、6 颗尖锐马赫钻石与 15s 30fps 四镜运镜 | ✅ 源码入仓（打包仅 `44.4 KB`） |
| [`examples/threejs-viewer/index.html`](threejs-viewer/index.html) | 零构建 Three.js 交互式语义拆解验收页（柔和棚拍 PMREM + 显式矢量爆炸滑块 + 语义树高亮 + 线框切换） | ✅ 源码入仓 |
| [`examples/reproduce_jet_engine_demo.py`](reproduce_jet_engine_demo.py) | 一键全链路复现脚本：把蓝图、L1/L2 报告、多视角预览、盲审拼板、代码包、分片渲染帧、Cycles 烘焙 `.glb` 与交互页输出至 `output/jet-engine-demo/` | ✅ 脚本入仓 |
| `output/jet-engine-demo/` | 运行脚本或云端渲染后生成的完整本地归档（含 `.zip`/`.glb`/`.mp4`/渲染帧，已被 `.gitignore` 屏蔽不污染 Git） | ❌ 本地生成 / Release 托管 |

---

## 一分钟本地体验完整闭环

要求：Python 3.11+（零第三方依赖）与本机 Blender 4.5 / 5.x（已在 **Blender 5.3.1** 全链路实测）。

```bash
# 1. 一键复现全链路预览、报告、本地分片渲染帧与 Cycles 烘焙版 Three.js GLB
python examples/reproduce_jet_engine_demo.py --out-dir output/jet-engine-demo

# （可选）额外在本地 CPU 渲染 1080p 高密基准帧（纯 CPU 约 ~120s）
python examples/reproduce_jet_engine_demo.py --out-dir output/jet-engine-demo --include-hero-frame

# 2. 启动本地静态服务，在浏览器体验 Three.js 语义树爆炸拆解
python -m http.server 8765 --bind 127.0.0.1 --directory output/jet-engine-demo/05_web_glb
# 浏览器打开：http://127.0.0.1:8765/index.html?model=jet_engine_v4_baked.glb
```

如需云端 GPU 并行渲染 15 秒 30fps 电影大片并封装严格 CFR MP4，详见 [`skills/compute-render/adapters/modal.md`](../skills/compute-render/adapters/modal.md)。
