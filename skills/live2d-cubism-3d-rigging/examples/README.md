# 星猫（StarNeko V36.2）Cubism 绑定参考工程与脚本清单

本目录收录 `live2d-cubism-3d-rigging` 技能对应的**全套真实可运行工程资产**（100% 星猫原创管线产出），可直接用于 Cubism 5.3 打开对照、VTube Studio 导入实测、拓扑审计与 Java 自动化学习。

---

## 1. 核心工程文件与导出成品包

| 资产路径 | 规格 | 核心内容与学习看点 |
|---|---|---|
| [star_neko_v36_2_fixed.cmo3](./DOWNLOAD_ASSETS.md) | Cubism 5.3 工程（`169 MB`） | `293` 个变形器（`270` Warp + `23` Rotation）、`392` 个 ArtMesh、`178` 个参数、`6×4096` 多图集；已修复 `MODEL_IMAGE` 视图与全量 `CEditableMeshExtension` |
| [star_neko_v36_2_latest.psd](./DOWNLOAD_ASSETS.md) | `2160×3840` 8-bit RGB（`71.5 MB`） | `56` 组 / `306` 个有效像素层（含 64 层头发、10 层果冻眼、10 层嘴、腋窝/颈柱补肉、1.40× 柱面卷绕与底光层） |
| [StarNeko_V36_2.model3.json](./DOWNLOAD_ASSETS.md) | Cubism SDK 4 / VTS 包 | `StarNeko_V36_2.moc3`（v5, `5.45 MB`）、`6×4096` 纹理、`StarNeko_V36_2.physics3.json`（`58` 组）、`StarNeko_V36_2.cdi3.json`、`StarNeko_V36_2.vtube.json`（`33` 通道）及 `Exp3/*.exp3.json`（`5` 表情） |

---

## 2. `./manifests/` — 真实 `.cmo3` 拓扑、全量 Warp 实测与迁移地标模板（6 份）

| 文件 | 数据来源 | 内容说明 |
|---|---|---|
| [star_neko_v36_2_warp_atlas.json](./manifests/star_neko_v36_2_warp_atlas.json) | `StarNekoV36_DumpWarpDetails` 实采 | **全部 `293` 个变形器（`223` 活跃 + `70` 历史空壳）的画布精确 BBox/枢轴、`col×row` 格数、匿名 `Warp*` 语义名解码，以及每个网格极值与独立 MorphTarget 的 9 宫格（`center/top/mid/bot/left/right/scale/max_px/max_pct`）实测位移** |
| [character_landmarks_template.json](./manifests/character_landmarks_template.json) | 跨模型迁移标准 Schema | **16 点通用解剖地标标定模板**（含星猫 `2160×3840` 精确基准值、17 项服装/发型特征开关、及 `chibi_short_hair_pants_2048` 3 头身短发长裤预设），直接喂给 [`../scripts/rig_migration_planner.py`](../scripts/rig_migration_planner.py) 生成任意新角色迁移蓝图 |
| [star_neko_v36_2_deformer_tree.json](./manifests/star_neko_v36_2_deformer_tree.json) | `StarNekoV36_DumpTopology` 实采 | 全部 `293` 个变形器与 `392` 个 ArtMesh 的父子关系、所属 Part、可见性、顶点数/三角数、绑定参数、关键帧数量与剪贴数 |
| [star_neko_v36_2_param_binding_map.json](./manifests/star_neko_v36_2_param_binding_map.json) | `StarNekoV36_DumpTopology` 实采 | 全部 `178` 个参数的上下限/默认值，以及每个参数直连的变形器/网格列表 |
| [star_neko_v36_2_physics_summary.json](./manifests/star_neko_v36_2_physics_summary.json) | `StarNeko_V36_2.physics3.json` 提取 | 按 `T1`（20 组骨架级联）/ `T2`（20 组头发五官）/ `T3`（18 组服饰猫尾）分类的物理输入/输出/顶点参数表 |
| [star_neko_v36_2_vts_mapping.json](./manifests/star_neko_v36_2_vts_mapping.json) | `StarNeko_V36_2.vtube.json` 提取 | `33` 条 VTS 面捕/身捕/VBridger ARKit 映射曲线、放大倍率与 `Smoothing` 参数表 |

---

## 3. `./java_rig_recipes/` — Cubism Java API 实战源码（10 份）

| 脚本 | 对应子技能 | 核心技术点 |
|---|---|---|
| [StarNekoV36_DumpWarpDetails.java](./java_rig_recipes/StarNekoV36_DumpWarpDetails.java) | 15（全量 Warp 与迁移） | 离线解包 `.cmo3`，逐一采样 293 个 Warp/Rotation 的中性包络、参数极值与独立 MorphTarget 的 9 宫格真实变形梯度，生成 `star_neko_v36_2_warp_atlas.json` |
| [StarNekoV36_EditorRepair.java](./java_rig_recipes/StarNekoV36_EditorRepair.java) | 总纲（Cubism 接入） | 补齐 `CEditableMeshExtension` / `CMeshGeneratorExtension`、安全重排 6×4K 图集、切回 `MODEL_IMAGE` 保存 |
| [StarNekoV36_DumpPsdLayers.java](./java_rig_recipes/StarNekoV36_DumpPsdLayers.java) | 总纲（离线导出） | 离线三角面光栅化导出全部可见 ArtMesh + 裁剪蒙版元数据 |
| [StarNekoV36_DumpTopology.java](./java_rig_recipes/StarNekoV36_DumpTopology.java) | 11（全身协调系统） | 遍历 `ACDeformerSource`、`CArtMeshSource`、`CParameterSource` 导出 JSON 拓扑图 |
| [StarNekoV33_2FrontHairPitchPatcher.java](./java_rig_recipes/StarNekoV33_2FrontHairPitchPatcher.java) | 3（前发制作） | 抬头/低头（`ParamAngleY`）前发贴额俯仰变形修补 |
| [StarNekoV33_3SilkyFrontHairPhysicsPatcher.java](./java_rig_recipes/StarNekoV33_3SilkyFrontHairPhysicsPatcher.java) | 3 & 12（前发物理） | `ParamHairFrontX1..3 / Y1..3` 三段丝滑波浪与 `5` 顶点摆链构建 |
| [StarNekoV34_3DRollingOutfitPatcher.java](./java_rig_recipes/StarNekoV34_3DRollingOutfitPatcher.java) | 10（服装卷绕） | `1.40×` 柱面卷绕、独立轮廓边线、中空后内壁与 `CylSh/CylHi` 动态立体光影 |
| [StarNekoV35_UpperShoulderRibbonsPatcher.java](./java_rig_recipes/StarNekoV35_UpperShoulderRibbonsPatcher.java) | 8 & 10（肩衣飘带） | 胸衣/立领 3D 贴合卷绕、后腰蝴蝶结飘带与双袖解耦 |
| [StarNekoV36_PolishAndUnderLightPatcher.java](./java_rig_recipes/StarNekoV36_PolishAndUnderLightPatcher.java) | 6 / 7 / 8 / 10 | 腋窝补皮 + `32px` 羽化融合、胸/腿/袖/裙底面反光打光（`UnderLight`） |
| [StarNekoV30VBridgerTrackingPatcher.java](./java_rig_recipes/StarNekoV30VBridgerTrackingPatcher.java) | 2 & 13（面捕表情） | ARKit / VBridger 13 个高级微表情参数创建与口型/眼眉波形绑定 |
