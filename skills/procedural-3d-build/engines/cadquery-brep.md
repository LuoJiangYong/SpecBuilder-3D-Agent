# Engine Spec: CadQuery / OpenCASCADE B-Rep (`cadquery` — `planned / optional`)

> **能力诚实声明**：本引擎后端当前状态为 **`planned`**（当宿主环境未安装 `cadquery` / `OCP` 时严禁宣称可执行；默认回退或路由至已就绪的 [`blender-headless.md`](blender-headless.md)）。

---

## 1. 适用边界与定位

当业务需要以下特征时，优先使用 CadQuery（OpenCASCADE B-Rep 实体内核）作为上游几何生成器：
- 手机/穿戴设备的连续 G2/变半径精密倒角与薄壁抽壳（`shell`）；
- 电脑/服务器外壳的高密度微孔/散热格栅阵列布尔开孔；
- 3D 打印 / CNC 加工所需的原生 `.STEP` (`AP214`/`AP242`) 实体交付。

## 2. 确定性交接协议（B-Rep → Mesh/STEP → 下游）

1. 项目入口 `build.py` 暴露标准签名 `build_brep(parts_spec: dict, seed: int = 42) -> dict[str, Workplane]`。
2. 每个 `part.id` 独立导出封闭实体：
   - 制造交付：导出单装配 `.step`；
   - 渲染与实时交付：按受控弦高公差（`linear_deflection` / `angular_deflection`）离散化为无非流形边的三角网格（`.stl` / `.obj` 中间产物，在临时沙盒中传入无头 Blender 赋 PBR 材质或导出 GLB，严禁入仓）。
3. 校验器探测到环境缺失 `cadquery` 模块时，必须返回结构化错误码 `CADQUERY_NOT_INSTALLED`，禁止静默伪造几何。
