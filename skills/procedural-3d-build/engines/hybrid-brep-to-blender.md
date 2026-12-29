# Engine Spec: Hybrid B-Rep → Blender PBR 管线（`K3`）

本管线结合 `Build123d / OCP` 精确实体几何与无头 `Blender 5.x` 材质/灯光/实时 GLB 交付优势，适合同时要求**工业制造精度（`.STEP`/`.DXF`/真 FEA）**与**电影级/WebGL PBR 质感**的旗舰硬表面装配体。

---

## 1. 清晰职责边界

1. **精密结构件（B-Rep 域）**：外壳、支架、散热格栅、精密法兰、光学镜筒等由 `build_brep.py`（`Build123d/OCP`）参数化生成，原生输出：
   - 制造与仿真交付：水密 `.STEP`（AP214/AP242）
   - 2D 工程图交付：`scripts/export_2d_drawing_brep.py` 生成标准分层 `.DXF` + `.SVG`
   - 渲染交接网格：按受控弦高公差（`linear_deflection` / `angular_deflection`）按 `part_id` 导出高保真临时 `.STL`
2. **外观装配与视觉交付（Blender 域）**：在临时工作区导入各 `part_id` 的 `.STL` 并按 `parts.json` 赋 PBR 材质、UV、灯光与语义父子层级，照常通过 L2 碰撞体检、`render_preview.py` 双通渲染与下游渲染/实时交付契约。
3. **仓库纯净原则**：所有中间 `.STEP` / `.STL` / `.DXF` 均为构建产物，严禁提交进 Git；仅纯代码模块与 `parts.json` 契约入仓并打入 `build_bundle.zip`。
