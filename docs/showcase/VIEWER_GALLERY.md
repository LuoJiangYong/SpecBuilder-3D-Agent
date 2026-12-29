# WB-3 交互工程工作台 v4.1 与多资产旗舰画廊

[← 返回中文主页 (`README.md`)](../../README.md) · [English README](../../README.en.md) · **[🌐 在线体验 WB-3 交互工作台（GitHub Pages）](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=sulawesi03)** · **[🔥 直达 FEA 应力反改闭环交互](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=bracket_fea)** · [涡扇发动机 v4.4 画廊](GALLERY.md)

> **零构建、契约驱动的实时 WebGL 工程工作台 v4.1**（[`examples/threejs-viewer/index.html`](../../examples/threejs-viewer/index.html)）—— 同时支持 **GitHub Pages 无后端全交互沙箱** 与 **本地 `127.0.0.1` 实时桥接（`workbench_bridge.py`）**。集成 **默认中文无衬线 / `EN` 一键双语切换**、**4+1 套工业版式**、**7 套可切换资产（含 B-Rep + CalculiX FEA 应力反改闭环）**、**6 大工程抽屉（平面 / 蓝图全屏 / 参数调参 / 光影微纹理 / 评审与 3D 热点 Pin / 5-Loop 与版本回滚）**、**6 章节自动漫游** 与 **Blender 水密刚体物理遥测**。

---

## 0. 新增 · WB-3 实时工程工作台 v4.1（真实 CalculiX FEA 闭环 + 参数/光影面板）

在 GitHub Pages 上选择 **`07 · 悬臂支架 FEA 闭环 (B-Rep)`**（或点击下方任意截图），即可免安装直接体验 **参数化调参 → 3D 实时变形重编 → 2D 工程蓝图同步 → 真实 CalculiX 实测应力回放 → `rev_0000` 时光机回滚**，并在 **`光影`** 标签页实时调节 11 项棚拍灯光与程序化 PBR 表面微纹理（拉丝金属 / 喷砂铸铝 / 机加碳纹 / CAD 锐边折痕）：

| 1. `rev_0000`（`4 mm`）真实 CalculiX FEA 一票否决 (`HARD_VETO`) | 2. `rev_0001+`（`15 mm`）一键应用补丁重编 + 真实 FEA 转绿 (`PASS`) |
| :---: | :---: |
| [![WB-3 rev_0000 HARD_VETO](img/wb3_01_fea_veto.jpg)](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=bracket_fea) | [![WB-3 rev_0001 PASS](img/wb3_02_fea_pass.jpg)](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=bracket_fea&tab=review) |
| **[▶ 在线体验 FEA 闭环](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=bracket_fea)** · 峰值应力 `1405.89 MPa` (`FoS 0.20 < 2.00`) · 红色 3D 根部应力热点 Pin + 推荐加厚补丁 | **[▶ 查看评审与微纹理](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=bracket_fea&tab=look)** · 加厚至 `15 mm` 后降至 `120.24 MPa` (`FoS 2.30`) · `通过 PASS 9.5/10` · 金属拉丝 + CAD 折痕 |

<div align="center">

**3. 中文无衬线实时参数调节、变量锁、共享基准求值与语义树**

[![WB-3 中文实时参数面板](img/wb3_03_params_zh.jpg)](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=bracket_fea&tab=params)

*支持契约 `label` 中文参数名（`悬臂梁长度 / 宽度 / 厚度 / 安装法兰厚度 / 高度`）、参数锁定拦截（`409 PARAM_LOCKED`）、共享基准公式实时求值（`根部抗弯截面模量 1125.0`）、自动重编 3D 与 `rev_NNNN` 回滚。*

</div>

### 悬臂支架 B-Rep 2D 工程蓝图（`cantilever_bracket_blueprint.svg`）

![Cantilever Bracket CAD Blueprint SVG](cantilever_bracket_blueprint.svg)

---

## 1. 全套 4+1 工业布局预设（`1440×900` 浏览器实拍）

通过顶部栏或 URL `?preset=sand|monograph|lab|kinematics|night` 一键切换，所有预设均支持中文 / `EN` 双语及 `光影` 表面微纹理调节：

### 预设 1 · `sand` — 暖沙工程志（默认）
*暖沙纸感 `#EDE6D6` 棚拍背景、无框工程规格表、软接触地面阴影、右侧 7 折 84 喷口 2D 双向联动平面图、实时水密刚体物理条（`1,978.5 t · 77.69° 倾覆角 · 4/4 CLEAR`）与三栏剖面波形带。* · **[▶ 浏览器在线打开](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=sulawesi03)**

[![Preset 1 Sand — Warm Sand Technical Monograph](img/viewer_v3_01_sand.jpg)](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=sulawesi03)

---

### 预设 2 · `monograph` — 冷白技术图鉴
*冷白棚拍 `#ECEEF0`、醒目朱红核心 KPI（`150.0 TW`）与 **7 组实时 3D→2D 引线标注**（旋转时自动防重叠避让）。* · **[▶ 浏览器在线打开](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=monograph&asset=sulawesi03)**

[![Preset 2 Monograph — Cool Alabaster + 3D Leader-Line Callouts](img/viewer_v3_02_monograph.jpg)](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=monograph&asset=sulawesi03)

---

### 预设 3 · `lab` — 科研蓝图工作台
*制图方格纸 `#F2F4F7`、四角准星、LED 完整性进度条、环形面数预算仪表、方位罗盘与默认 **`线框壳 (Ghost)`** 透视着色（外壳线框透视内部实体核心）。* · **[▶ 浏览器在线打开](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=lab&asset=sulawesi03)**

[![Preset 3 Lab CAD — Blueprint Workbench + Ghost-Wire Mode](img/viewer_v3_03_lab_cad.jpg)](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=lab&asset=sulawesi03)

---

### 预设 4 · `kinematics` — 运动学拆解控制台
*暖米白底 `#F4F2EE`、地面投影定位环、实时操作日志、关节滑块与平滑 **40% 语义爆炸拆解**（完整展示 4 分区 26 部件）。* · **[▶ 浏览器在线打开](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=kinematics&asset=sulawesi03&explode=40)**

[![Preset 4 Kinematics — Live 40% Exploded Teardown & Command Log](img/viewer_v3_04_kinematics.jpg)](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=kinematics&asset=sulawesi03&explode=40)

---

### 预设 5 · `night` + 重离子等离子点火演出态
*高对比极夜 `#060B14`、冷蓝边缘补光、飘雪粒子与实时 WebGL 加法混合 **重离子聚变等离子光柱**。* · **[▶ 浏览器在线打开](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=night&asset=sulawesi03&ignition=1)**

[![Preset 5 Night + Heavy-Ion Plasma Ignition](img/viewer_v3_05_night_ignition.jpg)](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=night&asset=sulawesi03&ignition=1)

---

### 6 章节多角度自动漫游（Auto Tour）
*一键启动 `自动漫游`（或 `?tour=1`），平滑插值镜头、引线标注、爆炸拆解与运动关节，拖拽鼠标即无缝交还手动控制。* · **[▶ 在线启动自动漫游](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=sulawesi03&tour=1)**

[![Multi-Angle Cinematic Auto-Tour Banner](img/viewer_v3_06_auto_tour.jpg)](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=sulawesi03&tour=1)

---

## 2. 多资产一键切换预览（顶部下拉直达 7 套资产）

| CN-373 重型运矿车 v2（`12 部件 · 3/3 关节净空`） | UEG 极地冰芯指挥车（`8 部件 · 2/2 关节净空`） |
| :---: | :---: |
| [![CN-373 Live Viewer](img/viewer_v3_07_cn373.jpg)](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=cn373) | [![UEG Command Crawler Live Viewer](img/viewer_v3_08_crawler.jpg)](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=crawler) |
| **[▶ 在线交互 CN-373](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=cn373)** · 7 轴 14 轮绯红轮毂 · 6 仓翻斗（`0–36°`）、前桥转向（`±16°`）、尾门（`0–40°`）· `319.6 t` | **[▶ 在线交互极地指挥车](https://luojiangyong.github.io/SpecBuilder-3D-Agent/?preset=sand&asset=crawler)** · 四履带 · V 型破冰铲 · 激光雷达炮塔（`±150°`）· 冰芯钻塔（`0–45°`）· `225.1 t` |

---

## 3. 《苏拉威西 03 行星发动机》多资产套件高清剧照与蓝图

由纯 Python + JSON 契约源码确定性编译（`75.8 KB` 行星发动机 · `23.8 KB` CN-373 · `18.9 KB` 指挥车 · `7.7 KB` 信号塔）：

| Hero `shot_mode` — 低机位重离子点火（`172,222` 面） | Hero `shot_mode` — 高空冰原基座全景 |
| :---: | :---: |
| ![Sulawesi 03 Hero Ignition Low](img/pe_01_hero_ignition_low.jpg) | ![Sulawesi 03 Hero Ignition Aerial](img/pe_02_hero_ignition_aerial.jpg) |

| 顶冠特写 — 7×12 = 84 亚喷口与 7+7 外骨骼 | 肩部特写 — 14 液压减震器、钴蓝百叶与稳固夹臂 |
| :---: | :---: |
| ![Sulawesi 03 Crown 84 Nozzles](img/pe_03_crown_84_nozzles.jpg) | ![Sulawesi 03 Shoulder Hydraulics](img/pe_04_shoulder_hydraulics.jpg) |

| CN-373 重型运矿车（`12 部件`） | UEG 极地指挥车（`8 部件`） | 冻土中继信号塔（`4 部件`） |
| :---: | :---: | :---: |
| ![CN-373 Cycles Render](img/pe_05_cn373_hauler.jpg) | ![UEG Command Crawler Cycles Render](img/pe_06_command_crawler.jpg) | ![Permafrost Relay Pylon Cycles Render](img/pe_07_relay_pylon.jpg) |

### Stage 0B 确定性三视图 CAD 蓝图（`sulawesi03_blueprint.svg`）

![Sulawesi 03 CAD Blueprint SVG](sulawesi03_blueprint.svg)

---

## 4. 本地实机启动（完整 WB-3 实时桥接 / 静态 Pages 预览）

```bash
# 方式 1：启动本地 WB-3 实时桥接（支持真实调参、变量锁、蓝图热更、5-Loop 与版本回滚）
python skills/procedural-3d-build/scripts/workbench_bridge.py --project-dir examples/cantilever-bracket-brep --port 8765
# 浏览器打开：http://127.0.0.1:8765/?bridge=1

# 方式 2：本地一键构建零依赖 GitHub Pages 同款多资产交互站
python scripts/build_pages_site.py --out-dir output/pages-preview --fetch-releases
python -m http.server 8766 --bind 127.0.0.1 --directory output/pages-preview
# 浏览器打开：http://127.0.0.1:8766/?preset=sand&asset=bracket_fea
```
