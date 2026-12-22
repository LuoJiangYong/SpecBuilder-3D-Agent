# Stage 0（可选）：视觉探索与真·尺寸工程 CAD 蓝图规范

本规范定义在需求尚未收敛为精确数字时，如何安全启用**上游可选视觉/蓝图预生产路由**，同时严格守住公理 1（契约先于几何）与参考素材防泄露边界。

---

## 1. 核心原则：视觉探索与尺寸蓝图双轨解耦

> **严禁让生图模型直接绘制带尺寸数字的 CAD 蓝图。**  
> 图像模型擅长造型探索、轮廓比例与材质质感，但在尺寸文字与跨视图几何闭合上必然产生幻觉。因此 Stage 0 拆分为严格解耦的两步：

| 子阶段 | 载体与执行方 | 目的 | 严禁事项 |
| :--- | :--- | :--- | :--- |
| **Stage 0A（可选）**：概念图与无字正交图 | 宿主原生生图能力 / 外部生图 API / 用户供图 | 确定整体工业造型、质感档次与无透视正交比例参考 | 禁止图内生成尺寸文字或 Logo；禁止把参考图打入 `build_bundle.zip` 或提交进 Git |
| **Stage 0B（推荐）**：真·尺寸工程 CAD 蓝图 | 确定性脚本 `scripts/render_blueprint_svg.py` | 从通过 L1 校验的 `parts.json` 数学精确渲染三视图（侧/正/顶）+ 精确尺寸与接口标注 `.svg` | 禁止手绘或修改蓝图上的数字去脱离 `parts.json` |

---

## 2. 生图能力三模式路由（开工前诚实声明）

当用户选择启用 Stage 0A 时，按当前运行环境呈现以下 3 种来源模式：

1. **`host_native`（推荐，若当前宿主具备生图工具）**：直接调用当前 Agent 宿主内置生图能力（如 Antigravity 的 `image-generator` 子代理或宿主已接入的生图 MCP 工具）。
2. **`external_api`**：由用户配置好的外部生图 CLI/API（如 `gemini-api` CLI 等；凭证只读环境变量，严禁入仓）。
3. **`user_supplied` / `skip`**：用户已有参考图或明确尺寸，直接跳过生图进入 `parts.json` 与 Stage 0B 确定性工程蓝图。

---

## 3. 提示词协议（仅用于 Stage 0A 视觉探索）

### A. 概念探索画廊（4–8 方案，每次只改一个大结构特征）
```text
Generate [4 or 8] photorealistic industrial concept renders of an original, fictional hard-surface [OBJECT],
studio lighting on a neutral light-grey seamless background, same three-quarter camera angle and detail level.
Change ONE major structural idea per image (e.g., shroud geometry, mount pylon, conduit routing, nozzle style).
Strictly NO text, NO numbers, NO dimension lines, NO watermarks or logos.
Design with clean measurable hard-surface parts (cylinders, flanges, ribs, tubes, brackets).
```
产出后向用户展示全部方案，并推荐**最便于参数化度量拆件**的一版说明理由，等待用户选定。

### B. 干净无字正交参考图（从选定概念图派生）
```text
Using the selected concept image as reference, generate clean flat orthographic [front / side / top / rear] views
with zero perspective distortion, whole object centered in frame, neutral plain background, consistent scale across views.
Strictly NO text, NO dimension arrows, NO labels or logos.
```

---

## 4. 从正交图提取 `parts.json` 与生成 Stage 0B 真工程蓝图

1. **锁定 1 个真实物理基准尺度**（如整机长度 `2.0 m`），所有其余轴向站位与半径按正交图比例换算，并圆整为工程常用数（如 `0.335 m` 而非 `0.33471 m`）。
2. **明确视图裁决优先级**：长度以侧视图为准、周向角度以正视图为准、紧固件以特写为准；任何视图矛盾必须写入 `parts.json -> conflict_resolutions`。
3. **运行 L1 校验并渲染确定性工程蓝图**：
   ```bash
   python contracts/validators/validate_parts.py <project_dir>/parts.json
   python skills/procedural-3d-build/scripts/render_blueprint_svg.py \
     <project_dir>/parts.json \
     --output <tmp_or_blueprints_dir>/blueprint.svg
   ```
4. 将生成的 `.svg` 工程蓝图回读给用户确认尺寸、包络与接口后，再启动并行 Builder 建模。

---

## 5. 目录隔离与防泄露红线

- 概念图、正交图、蓝图与外部完成度参考素材统一放在项目下被打包排除的本地目录：`concepts/`、`views/`、`refs/`、`blueprints/`、`review/`。
- `scripts/pack_bundle.py` 自动跳过上述全部目录，确保最终 `build_bundle.zip` 仅包含纯净确定性代码与契约，零外部参考素材泄露。
