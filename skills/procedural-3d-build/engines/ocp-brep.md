# Engine Spec: OpenCASCADE B-Rep (`Build123d` / `CadQuery` / `OCP`)

本引擎规范定义参数化精确 B-Rep 实体建模路线（`K2`），面向需要真实 `.STEP`（AP214/AP242）、精确倒角/抽壳、布尔微孔阵列、真 2D CAD `.DXF` 工程图纸与有限元 FEA 输入的硬表面工程件。

---

## 1. 隔离环境探测（严禁污染系统 Python 或仓库目录）

- 确定性脚本按以下顺序自动探测隔离 CAD Python 环境（纯标准库主干无需此依赖）：
  1. 显式 CLI 参数 `--cad-python`
  2. 环境变量 `SPECBUILDER_CAD_PYTHON` / `GEMCAD_OPENSOURCE_PYTHON`
  3. 本机隔离 venv：`~/.gemini/antigravity/plugin_data/cad/venv` 或 `~/.cache/specbuilder_cad_venv`
- 推荐锁定版本组合（Apache-2.0 / MIT / LGPL-2.1-exception）：`build123d==0.12.0`、`cadquery-ocp==7.9.3.1.1`（`<7.9.4`）、`ezdxf==1.4.4`、`trimesh`、`manifold3d`、`numpy`、`scipy`。
- 当环境缺失 `build123d` / `OCP` 时，脚本必须诚实返回错误码 `BREP_KERNEL_NOT_INSTALLED`，禁止伪造 `.STEP` 或 `.DXF`。

## 2. 项目代码契约（Asset-as-Code）

- 项目入口 `build_brep.py` 暴露确定性函数：
  ```python
  def build_brep(parts_spec: dict, output_dir: Path, seed: int = 42) -> dict:
      """Read parts_spec['parameters'], build watertight Build123d/OCP solid(s), export .step & .stl."""
  ```
- 所有主控尺寸必须从 `parts.json -> parameters` 读取（严禁在几何脚本中硬编码覆盖已修改的契约变量），确保 `apply-patch` 后重建 100% 确定性生效。
- 使用 `scripts/export_2d_drawing_brep.py` 对导出的 `.step` 执行 OpenCASCADE `HLRBRep_Algo` 真实隐藏线消除，输出多图层标准 `.dxf`（`VISIBLE` / `HIDDEN` / `DIMENSIONS` / `TITLE_BLOCK`）与 `.svg`。
