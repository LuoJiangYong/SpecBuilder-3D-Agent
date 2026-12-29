# Stage 0（可选）：参考调研、双模式视觉锁稿与真·工程 CAD 蓝图规范

本规范定义在需求尚未收敛为精确数字时，如何安全启用**上游可选视觉/蓝图预生产路由（`L0_VISUAL_LOCK` + `L1_BLUEPRINT`）**，严格守住公理 1（契约先于几何）与参考素材防泄露边界。

---

## 1. 核心原则：视觉探索与尺寸蓝图双轨解耦

> **严禁让生图模型直接绘制带尺寸数字的 CAD 蓝图。**  
> 图像模型擅长造型探索、轮廓比例与材质质感，但在尺寸文字与跨视图几何闭合上必然产生幻觉。因此上游预生产拆分为严格解耦的三段：

| 子阶段 | 载体与执行方 | 目的 | 严禁事项 |
| :--- | :--- | :--- | :--- |
| **Stage 0.0（参考检索与美术方向锁定）** | 只读索引本地参考库 / 用户供图 / 公开设定调研 | 产出结构化 `reference_manifest.json`（材质/比例/时代特征/构图锚点） | 禁止直接修改外部参考目录；禁止将参考图打入 `build_bundle.zip` 或 Git |
| **Stage 0A（`L0_VISUAL_LOCK` 视觉锁稿）** | 按模式走 `original_design`（原创探索）或 `fidelity_reconstruction`（官方图直锁 + 补缺失视角） | 锁定一致的多角度无字视觉基准板，并写入状态机闸门签字 | 禁止图内出现文字、假尺寸数字、Logo 或水印；未获用户闸门批准不得进入大规模建模 |
| **Stage 0B（`L1_BLUEPRINT` 真·工程蓝图）** | `parts.json` v1.2 + `validate_parts.py` + `resolve_params.py` + `render_blueprint_svg.py` | 输出数学闭合的命名参数表、共享曲线基准与精确三视图 `.svg` | 禁止手改蓝图数字脱离 `parts.json` |

---

## 2. 双模式视觉锁稿协议（`original_design` vs `fidelity_reconstruction`）

### 模式 A：`original_design`（原创工业设计，`E2` 入口）
1. **概念探索画廊（4–8 方案）**：每次只改变一个大结构变量（罩壳形态、支腿布局、管路走向、喷口轮廓），统一 3/4 视角与中性浅灰棚拍背景，严禁文字与标注。
2. **多维度独立评审筛选（可选）**：由独立评审员从构图剪影、结构可制造性、材质层次打分并推荐最易参数化拆件的 1 版，交用户确认。
3. **无字正交四视图派生**：基于选定概念图生成前/侧/顶/后无透视正交图，再由独立 `cross_view` 评审核查各视图长宽比、对称性与关键特征站位一致后，由用户在 `L0_VISUAL_LOCK` 签字放行。

### 模式 B：`fidelity_reconstruction`（IP / 官方参考库高保真直锁，`E3` 入口）
适用于用户已有官方设定图、高清实拍、或已授权商业模型多角度参考图库的场景：
1. **只读挂载并生成 `reference_manifest.json`**：记录每张本地参考图的相对/逻辑标识、视角标签（`front` / `side` / `top` / `rear` / `hero_34` / `detail`）、分辨率与结构裁决优先级。
2. **官方参考图直接锁板（Direct Lock）**：若参考库中已具备清晰、高分辨率、无严重透视畸变的多角度官方图或实拍图，**允许直接将其锁定为对应视角的黄金基准板**，无需也不应让生图模型重绘（避免风格漂移与比例失真）。
3. **仅补生成真正缺失的视角**：例如库中仅有 3/4 与侧视、缺少正顶视（`top`）或背面（`rear`）时，仅针对缺失视角以既有官方图为强锚点补生成无字正交参考图，并经 `cross_view` 一致性核查后于 `L0_VISUAL_LOCK` 签字锁定。

---

## 3. 生图来源三模式路由（开工前诚实声明）

1. **`host_native`（推荐，若当前宿主具备生图工具）**：调用当前 Agent 宿主内置生图能力或已接入的生图 MCP 工具。
2. **`external_api`**：调用用户已配置的外部生图 CLI/API（凭证只读环境变量，严禁入仓）。
3. **`user_supplied` / `skip`**：纯本地参考图直锁或直接基于精确尺寸起草 `parts.json`。

---

## 4. 提示词协议（仅用于 Stage 0A 无字视觉探索或缺失视角补全）

### A. 原创概念探索画廊
```text
Generate [4 or 8] photorealistic industrial concept renders of an original, fictional hard-surface [OBJECT],
studio lighting on a neutral light-grey seamless background, same three-quarter camera angle and detail level.
Change ONE major structural idea per image (e.g., shroud geometry, mount pylon, conduit routing, nozzle style).
Strictly NO text, NO numbers, NO dimension lines, NO watermarks or logos.
Design with clean measurable hard-surface parts (cylinders, flanges, ribs, tubes, brackets).
```

### B. 干净无字正交视图（派生或缺失视角补全）
```text
Using the locked reference images as exact proportional anchors, generate a clean flat orthographic [front / side / top / rear] view
with zero perspective distortion, whole object centered in frame, neutral plain background, exact silhouette & feature alignment.
Strictly NO text, NO dimension arrows, NO labels or logos.
```

---

## 5. 从锁稿基准板提取 `parts.json` v1.2 与 Stage 0B 真工程蓝图

1. **锁定主控参数（`parameters`）与共享曲线基准（`datums`）**：先锁定 1 个物理主尺度（如总高或总长）并设为 `locked: true`，把轮廓曲线（如 `Z_spine(r)`）、径向阵列周期、壁厚等提升为 `parts.json` 顶层 `parameters` 与 `datums`，杜绝自然语言 `assumptions` 与多份 `.py` 脚本重复手抄魔法数字。
2. **显式视图裁决优先级**：长度以侧视图为准、周向角度以顶/正视图为准、紧固件以特写为准；任何参考矛盾必须写入 `parts.json -> conflict_resolutions`。
3. **运行 L1 + 参数求解 + 确定性工程蓝图**：
   ```bash
   python contracts/validators/validate_parts.py <project_dir>/parts.json
   python skills/procedural-3d-build/scripts/resolve_params.py <project_dir>/parts.json
   python skills/procedural-3d-build/scripts/render_blueprint_svg.py \
     <project_dir>/parts.json \
     --output <project_dir>/blueprints/blueprint.svg
   ```
4. 运行 `orchestrator_state.py approve-gate --ledger <ledger> --loop L1_BLUEPRINT` 经用户确认后，再启动多槽位并发 Builder 建模。

---

## 6. 目录隔离与防泄露红线

- 概念图、正交图、参考清单、蓝图与评审素材统一放在打包排除目录：`concepts/`、`views/`、`refs/`、`blueprints/`、`review/`。
- `scripts/pack_bundle.py` 自动跳过上述全部目录，确保最终 `build_bundle.zip` 仅含纯净确定性代码与契约，零参考素材与本机路径泄露。
