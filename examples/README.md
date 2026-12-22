# Examples — 端到端喷气发动机样机与 Three.js 拆解验收

本目录提供一套**零二进制污染、可一键复现**的喷气发动机参数化标杆工程，用于向 GitHub 访问者展示 `SpecBuilder-3D-Agent` 的完整三段流水线。

---

## 目录结构

| 路径 | 职责 | 是否提交进 Git |
| :--- | :--- | :--- |
| [`examples/jet-engine/`](jet-engine/parts.json) | 纯净 Code-as-Asset 喷气发动机 **v3** 源码（`parts.json`、`shot.json`、`kit.py`、`build.py`、`sections/s10..s40.py`），含扭转翼型叶片、3D 弯曲管+波纹管、24 片收敛尾喷瓣片、轮式试车台架与马赫环体积尾焰 | ✅ 源码入仓（~19.1 KB 压缩包） |
| [`examples/threejs-viewer/index.html`](threejs-viewer/index.html) | 零构建 Three.js 交互式语义拆解验收页（柔和棚拍 PMREM + 爆炸视图滑块 + 部件高亮） | ✅ 源码入仓 |
| [`examples/reproduce_jet_engine_demo.py`](reproduce_jet_engine_demo.py) | 一键全链路复现脚本：把蓝图、多视角预览、盲审拼板、代码包、分片渲染帧、烘焙 `.glb` 与交互页统一输出至 `output/jet-engine-demo/` | ✅ 脚本入仓 |
| `output/jet-engine-demo/` | 运行脚本后在本地生成的完整展示与媒体素材归档目录（含 `.zip`/`.glb`/渲染帧，已被 `.gitignore` 屏蔽不污染 Git） | ❌ 本地生成（可随时一键复现） |

---

## 一分钟本地体验完整闭环

要求：Python 3.11+（零第三方依赖）与本机 Blender 5.x（已在 **Blender 5.3.1** 实测）。

```bash
# 1. 一键复现全链路所有预览、报告、分片渲染帧与 Cycles 烘焙版 Three.js GLB
python examples/reproduce_jet_engine_demo.py --out-dir output/jet-engine-demo

# （可选）额外渲染 125K 三角面 1080p 马赫环尾焰 + 轮式试车台架基准帧（纯 CPU 约需 ~90-120s）
python examples/reproduce_jet_engine_demo.py --out-dir output/jet-engine-demo --include-hero-frame

# 2. 启动本地静态服务，在浏览器体验 Three.js 语义树爆炸拆解
python -m http.server 8765 --bind 127.0.0.1 --directory output/jet-engine-demo/05_web_glb
# 浏览器打开：http://127.0.0.1:8765/index.html?model=jet_engine_v3_baked.glb
```
