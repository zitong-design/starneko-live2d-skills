# StarNeko Live2D AI Pipeline Skills — 从 4K 剥洋葱拆图到 3D 降维全身绑定的完整 Agent Skills 开源套件

<p align="center">
  <img src="skills/live2d-cubism-3d-rigging/assets/24_fullbody_master_3d_turn_qc.png" alt="StarNeko V36.2 Fullbody 3D Turn QC" width="48%" />
  <img src="skills/live2d-cubism-3d-rigging/assets/03_head_9axis_catears_3d.png" alt="StarNeko Head 9-Axis & Cat Ears 3D" width="48%" />
</p>

> **沉淀自真实商业级全流程 Live2D 原创工程（星猫 StarNeko V36.2）**：涵盖 **`306` 层 4K 无损透明拆图**、**`293` 个变形器（`223` 活跃 + `70` 历史排雷）全量 9 宫格实测档案**、**`392` 个 ArtMesh 网格布线规格**、**`58` 组三级物理引擎**、**`33` 通道 VTS/VBridger ARKit 面捕**，以及**一键将整套绑定迁移到任意新角色 PSD 的局部解剖仿射规划器 CLI**。  
> **Compatible with Antigravity / Claude Code / OpenAI Codex / Cursor** (Standard `SKILL.md` Agent Skills format).

---

## 核心亮点 (Highlights)

```mermaid
flowchart LR
    A["1. 原始立绘 / 三视图"] --> B["Skill 1: flow-onion-peel-cutout<br/>4K 剥洋葱拆图 + 纯色无损去底 + 64层发/3D卷绕贴图"]
    B --> C["2160×3840 306层原生 PSD"]
    C --> D["Skill 2: live2d-cubism-3d-rigging<br/>3D视角降维绑定 + 13大子技能 + 293变形器全量百科"]
    D --> E["scripts/rig_migration_planner.py<br/>16点解剖地标 → 一键生成任意新角色施工蓝图"]
    E --> F["Cubism 5.3 工程 (.cmo3) &<br/>VTube Studio 成品 (.moc3 + 58组物理 + 33通道面捕)"]
```

| Skill 目录 | 核心解决的问题 | 内置文档、脚本与实测数据 |
|---|---|---|
| [`skills/flow-onion-peel-cutout/`](skills/flow-onion-peel-cutout/SKILL.md) | AI 高精度 Live2D 拆图总有绿边/白边、层级粘连、背面缺肉？ | 剥洋葱逻辑拆图全书、绿/白/黑/黑白双底差分无损去底工具 `alpha_matte_tool.py`、`400%` 暗底显微质检、64 层头发 & 1.40× 服装 3D 卷绕管线源码、20 张星猫实拍拆图对照图 |
| [`skills/live2d-cubism-3d-rigging/`](skills/live2d-cubism-3d-rigging/SKILL.md) | 2D 绑定扁平穿帮、不知道 293 个 Warp 怎么设、换新立绘难以上手？ | **16 篇深度手册（4,973 行）**：Cubism 三通道接入、3D 降维五大心法、13 大子技能（头九轴/表情/前中后发/胸腹胯/腿/臂/前倾后仰/服饰/全身协调/58 组物理/VTS 面捕）、**全量 293 变形器百科（[手册 15](skills/live2d-cubism-3d-rigging/references/15-complete-warp-catalog-and-migration.md)）**、10 份 Cubism Java API 源码、6 份实测 JSON 清单、24 张显微质检图 |

---

## 快速开始 (Quick Start)

### 1. 一键安装 Skills 到你的 AI 编程工具

```bash
git clone https://github.com/zitong-design/starneko-live2d-skills.git
cd starneko-live2d-skills

# 安装到 Antigravity (~/.gemini/config/skills/)
python scripts/install_skills.py --target antigravity

# 也支持 Claude Code / Codex / Cursor / 全部安装
python scripts/install_skills.py --target claude
python scripts/install_skills.py --target codex
python scripts/install_skills.py --target cursor
python scripts/install_skills.py --target all
```

### 2. 把整套 3D 降维绑定迁移到你自己的角色 PSD（30 秒生成施工单）

无需自己猜测 200+ 个 Warp 的像素坐标与位移量！只需在 [`character_landmarks_template.json`](skills/live2d-cubism-3d-rigging/examples/manifests/character_landmarks_template.json) 中量出你角色 PSD 的 **16 个解剖地标**（头心、双眼、鼻、嘴、下巴、肩/肘/腕、腰、胯、膝、踝、落地线）并勾选服装/发型开关：

```bash
# 直接试跑内置的「Q 版 3 头身短发长裤 2048×2048」跨体型迁移示例
python skills/live2d-cubism-3d-rigging/scripts/rig_migration_planner.py \
  --landmarks skills/live2d-cubism-3d-rigging/examples/manifests/character_landmarks_template.json \
  --preset chibi_short_hair_pants_2048 \
  --out-json out/chibi_blueprint.json \
  --out-md out/chibi_build_sheet.md
```

规划器会自动：
1. 排除星猫参考工程中 **70 个历史空壳/隐藏壳**；
2. 按角色特征自动裁剪无关部件（例如 Q 版短发长裤自动从 `293` 个压减至 **`125` 个活跃变形器**）；
3. 通过 **20 个局部解剖坐标框**精准算出目标画布上的每一个 Rotation 枢轴、Warp `[x0, y0, x1, y1]`、`col×row`、缩放后 9 宫格位移与**骨盆-腿部 0.000px 焊死契约**。

### 3. 下载大体积星猫 V36.2 参考工程与 VTS 成品（GitHub Releases）

为了保持 Git 仓库超轻量（`~56 MB`，不触发 GitHub 100 MB 限制、不消耗 Git LFS 流量），以下 3 份星猫原创参考二进制文件托管在 **GitHub Releases (`v1.0.0`)**：
- `star_neko_v36_2_fixed.cmo3`（`161.3 MB` — Cubism 5.3 完整绑定工程）
- `star_neko_v36_2_latest.psd`（`68.2 MB` — `2160×3840` `56` 组 / `306` 层分层立绘）
- `StarNeko_V36_2_VTS_Export.zip`（`~54 MB` — VTube Studio 直接导入实测包）

```bash
python scripts/download_release_assets.py --repo zitong-design/starneko-live2d-skills --tag v1.0.0
```

下载完成后可运行内置质检 CLI 校验完整导出包与拓扑树：

```bash
python skills/live2d-cubism-3d-rigging/scripts/cubism_rig_auditor.py audit-export skills/live2d-cubism-3d-rigging/examples/star_neko_export
python skills/live2d-cubism-3d-rigging/scripts/cubism_rig_auditor.py audit-topology \
  skills/live2d-cubism-3d-rigging/examples/manifests/star_neko_v36_2_deformer_tree.json \
  skills/live2d-cubism-3d-rigging/examples/manifests/star_neko_v36_2_param_binding_map.json
```

---

## 视觉实测图鉴预览 (Visual QC Gallery)

| 头部九轴 & 立体光影 | 贴身 3D 圆柱卷绕 & 飘带物理 | 前倾后仰 & 胸腹胯三段联动 |
|---|---|---|
| ![Head Shading](skills/live2d-cubism-3d-rigging/assets/04_head_3d_shading_closeup.png) | ![Garment Roll](skills/live2d-cubism-3d-rigging/assets/21_garment_3d_rolling_4x.png) | ![Body Lean](skills/live2d-cubism-3d-rigging/assets/19_body_lean_fullbody_3d.png) |

更多 44 张全流程显微质检图见：
- 拆图图鉴：[`skills/flow-onion-peel-cutout/assets/`](skills/flow-onion-peel-cutout/assets/)
- 绑定图鉴：[`skills/live2d-cubism-3d-rigging/references/14-reference-gallery.md`](skills/live2d-cubism-3d-rigging/references/14-reference-gallery.md)

---

## 仓库目录结构 (Repository Layout)

```text
starneko-live2d-skills/
├── README.md
├── LICENSE                                      # 代码、脚本、JSON Schema 与文档：MIT 协议
├── ASSETS_LICENSE.md                            # 星猫原创立绘/工程资产：CC BY-NC-SA 4.0
├── scripts/
│   ├── install_skills.py                        # 一键安装到 Antigravity / Claude / Codex / Cursor
│   ├── download_release_assets.py               # 一键拉取 GitHub Releases 大文件并校验 SHA-256
│   └── publish_to_github.ps1                    # 发布辅助脚本
└── skills/
    ├── flow-onion-peel-cutout/                  # Skill 1：4K 剥洋葱拆图 + 无损去底
    │   ├── SKILL.md
    │   ├── references/
    │   ├── scripts/
    │   ├── assets/                              # 20 张拆图/去底/显微质检参考图
    │   └── examples/pipelines/                  # 64层头发/面部分离/服装3D卷绕管线源码
    └── live2d-cubism-3d-rigging/                # Skill 2：Cubism 5.3 3D 降维全身绑定
        ├── SKILL.md
        ├── references/00..15*.md                # 总纲 + 13大子技能 + 图鉴 + 293变形器全量百科
        ├── scripts/                             # rig_migration_planner.py / cubism_rig_auditor.py / cmo3_topology_exporter.py
        ├── assets/                              # 24 张绑定/物理/面捕实拍显微质检图
        └── examples/
            ├── manifests/                       # 6 份全量实测 JSON（293 Warp Atlas + 16地标模板等）
            └── java_rig_recipes/                # 10 份 Cubism Java API 实战源码
```

---

## 开源许可说明 (Dual License)

本项目采用**代码/文档与原创角色美术资产分离许可**：

1. **所有代码、Python CLI 工具、Java 绑定脚本、JSON Schema 与全部 Markdown 教程文档**：采用 [**MIT License**](LICENSE) 开源——欢迎自由学习、修改、商用及二次分发。
2. **星猫（StarNeko）原创角色立绘、质检预览图、`.psd`、`.cmo3`、`.moc3` 与纹理图集**：采用 [**CC BY-NC-SA 4.0**](ASSETS_LICENSE.md)（署名-非商业性使用-相同方式共享）——欢迎用于 Live2D 绑定学习、技术研究与教学演示；请勿将星猫角色形象本身直接用于商业直播、付费转售或冒充原创。
3. 本仓库**不包含**任何 Live2D Cubism Editor 官方二进制程序或专有 SDK `.jar` 文件；运行 Java 离线脚本需用户自行安装官方 Live2D Cubism Editor 5.3 并配置 `CUBISM_APP_DIR`。
