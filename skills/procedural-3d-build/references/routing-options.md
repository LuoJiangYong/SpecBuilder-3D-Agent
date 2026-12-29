# 对话式路由选项与简报回读模板（双层工程路由）

开工前按真实可用能力向用户呈现分叉选项，绝不将 `planned` 能力表述为当前可执行。默认先呈现**第一层预设**降低决策负担，用户需要细调时再展开**第二层高级工程面板**。

---

## 第一层：4 选 1 工程预设 + 4 条输入入口（默认仅问 1–2 步）

### 1.1 四大一键工程预设（Engineering Presets）

| 预设 ID | 适用场景 | 默认 Loop 策略（`L0..L4`） | 建模内核与精度 | 默认评审组合 |
| :--- | :--- | :--- | :--- | :--- |
| **`quick_prototype`** | 快速体块/装配包络与接口验证 | `L0: skip`, `L1: manual_gate`, `L2: auto_until_pass(2)`, `L3: skip`, `L4: skip` | `blender` · `10k–30k` tris | `geometry` |
| **`visual_showcase`（默认展示）** | 高还原影视/工业概念资产与交互展示 | `L0: manual_gate`, `L1: manual_gate`, `L2: auto_until_pass(3)`, `L3: skip`, `L4: manual_gate` | `blender` · `30k–150k` tris | `concept_art` + `cross_view` + `geometry` + `contour` + `material` + `lighting` |
| **`precision_engineering`** | 机械装配体、尺寸精度与工程图纸/物理校验 | `L0: skip`, `L1: manual_gate`, `L2: auto_until_pass(3)`, `L3: auto_until_pass(3)`, `L4: skip` | `blender`（`cadquery` 为 `planned`）· 精确公差 | `blueprint_cad` + `geometry` + `physics` + `stress_fea`（就绪后启用） |
| **`hero_fidelity`** | 旗舰级高保真还原（支持 Hero 关键段双 Builder 赛马） | 全 5 环按需启停，`L0/L1/L4` 人工闸门 + Hero 双 Builder 盲评优胜 | `blender` · Hero 面数预算 + 参数化曲线基准 | 全域评审 + `score_aggregator` 仲裁 |

### 1.2 四条输入入口路由（Entry Routes）

- **`E1` 直出契约 + 确定性工程蓝图**：已有清晰尺寸/CAD 规格 → 直接起草 `parts.json`（v1.2，含命名 `parameters` / `datums`）并用 `scripts/render_blueprint_svg.py` 出三视图工程蓝图确认。
- **`E2` 原创视觉探索（`original_design`）**：想法尚模糊 → Stage 0 先做美术方向收敛，生成无字概念画廊与无字正交四视图（严禁让生图模型画假尺寸），经 `L0_VISUAL_LOCK` 锁稿后换算落盘 `parts.json` 与真工程蓝图。
- **`E3` 既有 IP / 本地参考库高保真直锁（`fidelity_reconstruction`）**：本地已有官方设定图、多角度高清正版模型照片或实拍参考 → 先只读索引建立 `reference_manifest.json`，**允许直接锁定既有高清官方多视角图为基准板，仅补生成确实缺失的视角**，避免生图漂移破坏原型比例。
- **`E4` 多资产大场景装配（`industrial_scene`）**：厂房/产线/基地群组 → 各单体资产在原生工程尺度下独立验收与打包，再通过 `scene.json` 零拷贝实例化拼装（严禁把多个独立资产硬塞进单一 `parts.json`）。

生图来源（仅 `E2` / `E3` 补视角时适用）：`host_native`（宿主内置生图工具）、`external_api`（外部 CLI/API，凭证只读环境变量）、`user_supplied` / `skip`（纯本地参考图）。

---

## 第二层：高级工程参数面板（按需展开）

### 2.1 五环可控 Loop 策略（`orchestrator_state.py set-loop-mode`）
每个 Loop 独立配置为 `manual_gate`（人审签字放行）、`auto_until_pass`（达标前自动闭环，受 `max_rounds` 硬熔断）或 `skip`：
- **`L0_VISUAL_LOCK`**：参考检索 / 概念图 / 无字正交图锁稿闭环。
- **`L1_BLUEPRINT`**：`parts.json` v1.2 参数契约 + L1 静态碰撞/公差/蓝图审图闭环。
- **`L2_MODEL_DRAWING`**：多槽位并发 Section 建造 + L2 几何/运动学 + 2D 工程图回检闭环。
- **`L3_SIM_REVISE`**：物理质心/倾覆/FEA 应力仿真 → `design_patches` 变量反改 → DAG 增量重算闭环（需仿真后端就绪，未启用时默认 `skip`）。
- **`L4_LOOKDEV_RENDER`**：材质/灯光/渲染管线独立评审与离线/实时交付前验收闭环。

### 2.2 领域模板路由（`domain_profile`）
- **`mechanical_assembly`（默认）**：机械/工业单体装配（米制，标准法兰与管路）。
- **`consumer_electronics`**：手机/平板/穿戴（毫米制、亚毫米接缝、光学玻璃与发光槽位，见 [profiles/consumer-electronics.md](profiles/consumer-electronics.md)）。
- **`computing_hardware`**：笔记本/台式机/服务器（毫米制、`array_pattern` 与 `articulations`，见 [profiles/computing-hardware.md](profiles/computing-hardware.md)）。
- **`heavy_machinery`**：重工业机械/机床/工业机器人（米制、载荷路径强连通与关节防碰撞，见 [profiles/heavy-machinery.md](profiles/heavy-machinery.md)）。
- **`industrial_scene`**：多资产实例化大场景（见 [profiles/industrial-scene.md](profiles/industrial-scene.md)）。
- **`architectural_shell`**：建筑与工业厂房外壳。

### 2.3 建模引擎与可选开关（诚实标注状态）
- **`blender`（`ready` / 推荐）**：无头 Blender 5.x `bmesh` 确定性网格引擎 + L2 BVH 碰撞/接口/运动学体检，见 [../engines/blender-headless.md](../engines/blender-headless.md)。
- **`cadquery` / `ocp_brep` (`build123d`)（`optional` — 需隔离 CAD venv）**：参数化 OpenCASCADE B-Rep 实体内核（`.STEP` + `ezdxf` 分层 `.DXF` + 真 FEA 输入），见 [../engines/ocp-brep.md](../engines/ocp-brep.md) 与 [../engines/cadquery-brep.md](../engines/cadquery-brep.md)（缺失隔离 venv 时诚实报 `BREP_KERNEL_NOT_INSTALLED`）。
- **`hybrid_brep_to_blender`（`optional` — 需隔离 CAD venv + Blender）**：精密件走 B-Rep，外观材质灯光与 WebGL GLB 交由无头 Blender，见 [../engines/hybrid-brep-to-blender.md](../engines/hybrid-brep-to-blender.md)。
- **`openscad`（`planned`）**：CSG 脚本后端（当前规划中，不可执行）。
- **Hero 关键段双 Builder 赛马开关（`hero_dual_builder_bakeoff`）**：默认关闭；仅对 1–2 个决定全局识别度的 Hero Section 启用，双独立 Builder 在同份契约下竞标建造并由盲审择优合入（受 `max_subagent_calls` 硬配额约束）。

### 2.4 单位、坐标系与熔断上限
- **单位与坐标系**：默认 `meters` + 右手系（`up_axis: "+Z"`, `forward_axis: "+X"`, `handedness: "right"`）；消费电子/精密件选 `millimeters`。
- **熔断上限（`quality_gates`）**：默认 `max_blind_rounds: 3`、`max_subagent_calls: 24`（严苛验收最高 `5` 轮，超限或得分震荡即硬熔断移交人工）。

---

## 3. 简报回读模板（开工前输出给用户确认）

```markdown
### 工程建模任务简报回读

- **已选**：
  - 工程预设与入口：`<preset>` / `<E1|E2|E3|E4>`
  - 资产类型与领域模板：`mechanical_assembly`（硬表面参数化装配体）
  - 建模引擎：`blender`（`ready`，无头确定性构建）
  - 坐标系与单位：右手系 `+Z` 向上、`+X` 朝前，单位 `meters`
  - 可控 Loop 策略：`L0=<mode>`, `L1=<mode>`, `L2=<mode>`, `L3=<mode>`, `L4=<mode>`
  - Hero 双 Builder 赛马：`关闭`（或指定 1 个 Hero Section ID）
- **推断**（将写入 `parts.json -> assumptions` 与 `parameters`）：
  - <列出基于参考图或工程常识补全的关键主控变量、壁厚、倒角、公差等假设>
- **建议**：
  - Section 拆解：`10_<模块A>` / `20_<模块B>` / ...（支持多槽位并发写围栏）
  - 评审员组合与熔断：`<reviewers>`，`total_triangle_budget = <N>`，`max_blind_rounds = 3`，`max_subagent_calls = 24`
- **未决**（需确认或记入 `conflict_resolutions`）：
  - <列出参考图矛盾、待锁定的主控参数或需确认的外部参考目录；若无则写“无”>

确认后我将初始化 `orchestrator_state.py` 账本并推进当前首环闸门。
```
