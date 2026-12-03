---
name: live2d-cubism-3d-rigging
description: >-
  Live2D Cubism 5.3 接入架构（MCP 桥接 / 官方 WS / 离线 Java API）、3D 空间视角降维绑定方法论，
  以及 13 大核心子技能实战全书（头部九轴、面部表情、前发、侧发防穿帮、后发与后脑勺防穿帮、胸腹胯三段 XYZ、
  腿部、双臂肩窝、前倾后仰、贴身/垂坠服装跟随、全身协调系统、58 组物理引擎、VTS/VBridger 面捕身捕）。
  当用户需要接入 Cubism 5.3、用 3D 立体视角做 Live2D 绑定降维、解决穿帮/接缝/扭曲、
  或配置全身物理与 VTube Studio / ARKit 捕捉时使用本技能。
---

# Live2D Cubism 5.3 接入与 3D 视角降维绑定全书

本技能沉淀自 **星猫（StarNeko V36.2）** 真实商业级全身绑定工程（`293` 个变形器、`392` 个 ArtMesh、`178` 个参数、`58` 组物理引擎、`33` 通道 VTS/VBridger 捕捉、`6×4096` 多图集导出），系统讲透：**如何接入 Cubism 5.3 → 如何先在 3D 空间建立立体几何与力学模型 → 再通过正交投影、伪厚度壁、柱面卷绕与父子解耦“降维”为 2D 网格与关键帧**。

---

## 一、Cubism 5.3 三通道接入决策矩阵

| 接入通道 | 适用场景 | 入口 / 端口 | 关键铁律 |
|---|---|---|---|
| **1. JVM Deep Bridge** | 活体编辑 Parts/ArtMesh/Deformer、触发 `CEAppCtrl` 建模命令、点选 Swing 菜单弹窗、离屏渲染 | `cubism-bridge` MCP (`127.0.0.1:22034`) | 用 `CubismEditor5_MCP.bat` 启动；不要和官方普通版抢单实例锁 |
| **2. 官方 External App WS** | 外部软件实时驱动参数、查询文档/物理信息、监听导出事件 | `127.0.0.1:22033` (`cubism_ws_call`) | 首连需点弹窗授权并缓存 `ws_token.json` |
| **3. 离线 `Live2D_Cubism.jar` Java CLI** | 批量构建变形器/关键帧/物理、修复 `.cmo3` 扩展或重排多图集、无损导出分层 PSD/拓扑清单 | `app/jre/bin/java.exe` + 显式 jar 列表 | **必须声明命名 `package`**（防 `SecurityException`）、**必须 `System.exit(0)`**（防非守护定时器挂起）、保存前切回 `MODEL_IMAGE` 模式 |

---

## 二、3D 视角 → 2D 降维五大核心心法

```mermaid
flowchart LR
    A["3D 空间几何与力学<br/>(球体/圆柱/铰链/透视)"] --> B["正交投影降维<br/>(x'=r*sinθ, z压缩)"]
    B --> C["深度排序与双面模拟<br/>(Z-Order + 独立后内壁)"]
    C --> D["表面法线转 2D 光影<br/>(MUL 阴影 + ADD 高光/底光)"]
    D --> E["防组合爆炸父子解耦<br/>(每节点<=2~3主参数)"]
```

1. **先建 3D 几何体，再切 2D 投影**：头部视为“额头球冠 + 椭球下颌 + 双圆锥猫耳”，躯干与四肢视为“三段串联圆柱体（胸/腹/胯）”。转头/转身不是整体平移，而是**近面半径大、远面透视压缩**的非线性位移梯度。
2. **用“伪厚度壁 + 独立后内壁”消灭纸片感**：刘海两侧加 `TC01/TC02` 厚度壁、脸廓两侧加 `TC03/TC04` 厚度壁、袖口/裙摆/立领拆出独立 `*_后内壁`，转角时才会露出真正的 3D 筒状体积。
3. **1.40× 柱面卷绕 + 剪贴蒙版解决贴身转动**：胸衣、立领、腰封、宽袖直接按 `1.40×` 宽度绘制连续花纹，通过静态/微动 `Mask` 剪贴，转动时**花纹在剪影内真实横向滚过**，彻底告别 2D 贴图拉伸变形。
4. **法线转明暗，动态打光**：在圆柱两侧叠加动态 `MULTIPLY` 体积阴影与 `ADD` 边缘高光/底面反光（`UnderLight`），随转向参数显隐，让 2D 立绘在运动中产生 3D 打光起伏。
5. **正交分解与 T1 级联物理防爆炸**：单个变形器或网格**严禁同时直绑超过 3 个参数**（$3^4=81$ 会导致关键帧爆表）；用父子变形器分担自由度，并用 **T1 骨架级联物理（20 组）** 自动派生胸/胯/腿/肩/臂的相位差与滞后惯性。

---

## 三、13 大子技能全景索引

| 模块 | 专篇文档 | 核心内容 | 核心配图 |
|---|---|---|---|
| **总纲** | [00-cubism-bridge-and-3d-reduction.md](./references/00-cubism-bridge-and-3d-reduction.md) | Cubism 三通道接入、Java CLI 避坑、`.cmo3` 视图/选点修复、3D 降维五大数学模型 | [01](./assets/01_cubism_6x4k_atlases.png) / [02](./assets/02_hd_texture_12x_compare.png) |
| **1. 头部九轴** | [01-head-9axis-rigging.md](./references/01-head-9axis-rigging.md) | 头颅球面九宫格、五官透视梯度、3D 猫耳视差、脸后厚度壁、颈柱枢轴与四象限合成 | [03](./assets/03_head_9axis_catears_3d.png) / [04](./assets/04_head_3d_shading_closeup.png) / [05](./assets/05_neck_turn_defringe_4x.png) |
| **2. 面部表情** | [02-facial-expressions-rigging.md](./references/02-facial-expressions-rigging.md) | 10 层果冻眼、5 维眉毛情绪、10 层 AEIOU 嘴、VBridger 13 扩展口型、`.exp3.json` | [06](./assets/06_mouth_open_close_4x.png) / [07](./assets/07_vbridger_arkit_expressions.png) |
| **3. 前发制作** | [03-front-hair-rigging.md](./references/03-front-hair-rigging.md) | 12 束前发球面层次、抬头低头俯仰贴额、`TC01/02` 厚度、组 14 发透眼眉、3 段波浪物理 | [08](./assets/08_fronthair_pitch_3d.png) / [09](./assets/09_fronthair_silky_physics.png) / [10](./assets/10_hair_ornament_live_4x.png) |
| **4. 侧发与防穿帮** | [04-side-hair-antigap.md](./references/04-side-hair-antigap.md) | 23 束中侧发分工、叠瓦补肉、`SideWall` 耳后长帘、脸廓反遮罩、下侧发与胸肩 Z 序 | [11](./assets/11_sidehair_neck_hinged_4x.png) |
| **5. 后发与后脑勺** | [05-back-hair-occiput-antigap.md](./references/05-back-hair-occiput-antigap.md) | 后发 3 波次反向深层视差、3 层 3D 滚动后脑勺球体（`B401..B403`）防秃斑、4 段丝绸长波 | [12](./assets/12_backhair_cranium_9axis.png) / [13](./assets/13_backhair_ul_l_dl_sweep.png) |
| **6. 胸腹胯 XYZ** | [06-torso-chest-belly-pelvis-xyz.md](./references/06-torso-chest-belly-pelvis-xyz.md) | 胸腔领跑→腰腹扭转→盆骨反向顶胯、`ParamBodyRX` 脚底弧摆、躯干 3D 体积影与底光 | [14](./assets/14_body_chained_xyz_motion.png) / [15](./assets/15_body_underlight_turn.png) |
| **7. 腿部运动** | [07-legs-rigging.md](./references/07-legs-rigging.md) | `ParamLegZ` 平行柔弓、`ParamLegTuck` 转身并腿、臀部/短裤接缝防断开、脚底接地锁 | [16](./assets/16_legs_3d_front_back_4x.png) |
| **8. 双臂与肩窝** | [08-arms-shoulders-rigging.md](./references/08-arms-shoulders-rigging.md) | 耸肩滞后+高低肩补偿、4 顶点三段长鞭甩动、腋窝补皮 + `32px` 羽化、上臂 3D 立体明暗 | [17](./assets/17_arms_shoulders_swing_4x.png) / [18](./assets/18_shoulders_armpits_6x_qc.png) |
| **9. 前倾与后仰** | [09-lean-forward-backward.md](./references/09-lean-forward-backward.md) | 相机 Z 轴近大远小梯度缩放、快/中/慢三通道防重叠、`V22_前倾景深暗影` 与 `.exp3.json` | [19](./assets/19_body_lean_fullbody_3d.png) / [20](./assets/20_body_lean_closeup_3d.png) |
| **10. 服装贴身与跟随** | [10-garment-fit-and-wrap.md](./references/10-garment-fit-and-wrap.md) | `1.40×` 柱面卷绕+贴肤剪贴、双宽袖/后腰飘带解耦、中空后内壁与轮廓边线 | [21](./assets/21_garment_3d_rolling_4x.png) / [22](./assets/22_garment_bodice_ribbons_qc.png) / [23](./assets/23_garment_upper_bodice_4x.png) |
| **11. 全身协调系统** | [11-fullbody-coordination-system.md](./references/11-fullbody-coordination-system.md) | 293 变形器 13 层树状拓扑、正交防爆炸原则、T1 20 组骨架级联驱动全流程 | [24](./assets/24_fullbody_master_3d_turn_qc.png) |
| **12. 物理效果系统** | [12-physics-system.md](./references/12-physics-system.md) | 58 组物理三层架构（T1 20 + T2 20 + T3 18）、链摆顶点配置、错峰相移与防抽搐阻尼 | [09](./assets/09_fronthair_silky_physics.png) / [22](./assets/22_garment_bodice_ribbons_qc.png) |
| **13. 面捕与身捕** | [13-face-body-mocap-vts.md](./references/13-face-body-mocap-vts.md) | VTS 33 通道映射表（20 基础 + 13 VBridger ARKit）、放大倍率与 Smoothing 分级、热键表情 | [07](./assets/07_vbridger_arkit_expressions.png) |
| **图鉴** | [14-reference-gallery.md](./references/14-reference-gallery.md) | 24 张星猫 V29–V36.2 实拍显微质检与 3D 降维图鉴总览 | [./assets/](./assets/) |
| **全量 Warp 与跨模型迁移** | [15-complete-warp-catalog-and-migration.md](./references/15-complete-warp-catalog-and-migration.md) | **全量 293 变形器百科（223 活跃逐项 9 宫格实测 + 70 历史空壳排除）**、16 点局部解剖框映射、10 大角色原型裁剪矩阵与六步一键迁移工作流 | [rig_migration_planner.py](./scripts/rig_migration_planner.py) |

---

## 四、配套工程资产、跨模型迁移 CLI 与质检工具

- **工程资产总览**：[examples/README.md](./examples/README.md)
  - **绑定工程与分层源**：[star_neko_v36_2_fixed.cmo3](./examples/DOWNLOAD_ASSETS.md)（`392` 网格 / `293` 变形器：`223` 活跃 + `70` 历史空壳）、[star_neko_v36_2_latest.psd](./examples/DOWNLOAD_ASSETS.md)（`2160×3840` `56` 组 / `306` 层）
  - **导出成品包**：[StarNeko_V36_2.model3.json](./examples/DOWNLOAD_ASSETS.md)（`.moc3` + `6×4K` 图集 + `58` 组物理 + `33` 通道 VTS 配置 + `5` 个 `.exp3.json`）
  - **拓扑/Warp 实测清单与地标模板**：[./examples/manifests/](./examples/manifests/)（`6` 份真实导出 JSON：含全量 293 变形器 9 宫格实测 `star_neko_v36_2_warp_atlas.json` 与 16 点解剖地标模板 `character_landmarks_template.json`）
  - **Cubism Java API 源码**：[./examples/java_rig_recipes/](./examples/java_rig_recipes/)（`10` 份可直接对照运行的脚本，含离线全量 Warp 实测提取器 `StarNekoV36_DumpWarpDetails.java`）
- **一键跨模型迁移蓝图 CLI（将本套绑定迁移到任意新角色 PSD）**：
  ```bash
  # 1. 复制 character_landmarks_template.json 填入目标 PSD 的 16 个解剖地标与服装/发型开关
  # 2. 一键生成目标角色专属 Rotation 枢轴 + Warp 包络/格数/缩放位移施工单（自动排除 70 历史空壳并裁剪无关部件）
  python scripts/rig_migration_planner.py \
    --landmarks examples/manifests/character_landmarks_template.json \
    --preset chibi_short_hair_pants_2048 \
    --out-json out/chibi_blueprint.json \
    --out-md out/chibi_build_sheet.md
  ```
- **开箱即用 CLI 质检工具**：
  ```bash
  python scripts/cubism_rig_auditor.py audit-export examples/star_neko_export
  python scripts/cubism_rig_auditor.py audit-topology examples/manifests/star_neko_v36_2_deformer_tree.json examples/manifests/star_neko_v36_2_param_binding_map.json
  ```
