# 15 — 全量 293 变形器百科全书与跨模型一键迁移实战手册

> **本篇解决最大痛点**：星猫 V36.2 参考工程里共有 **293 个变形器**（23 个 RotationDeformer + 270 个 WarpDeformer），其中还包含 `Warp` ~ `Warp72` 的历史匿名 ID 与 70 个版本迭代留下的空壳/隐藏壳。若直接照搬工程去绑新立绘，画布尺寸、头身比、发型、衣型全不同，必然无从下手。本手册把 **293 个变形器逐一解码**，给出 **16 点解剖地标局部仿射映射体系**、**10 大常见角色体型/衣型裁剪矩阵** 以及 **零遗漏 223 活跃变形器 + 70 历史排除清单**，配合 `scripts/rig_migration_planner.py` 实现任意新角色 PSD 的一键迁移蓝图生成。

---

## Part A. 从 0 到 1 跨模型迁移六步工作流

### 核心思想：为什么绝不能按画布等比缩放，而必须用「16 点局部解剖坐标框」？

假设你把星猫（6 头身、`2160×3840`、长发宽袖褶裙）迁移到一个 **Q 版 3 头身短发长裤角色**（`2048×2048`）：
- 如果按画布全局比例缩放：`head_radius_x` 会缩小到 `0.95×`，但 Q 版角色实际头宽占画布 `1.47×`——面部 Warp 全部偏小 55%，眼睛框错位到太阳穴！
- 如果按腿长全局比例缩放：Q 版腿高只有星猫的 `0.32×`，骨盆下蹲位移 `ParamPelvisY=-10` 若照搬 `+115px` 会直接把大腿压穿地板！

因此本体系引入 **20 个局部解剖参考框（Local Anatomical Frames）**，由 16 个肉眼 2 分钟即可在 PS / Cubism 标出的解剖地标决定：

$$P_{\text{target}} = O_{\text{target}}^{(k)} + \begin{pmatrix} s_x^{(k)} & 0 \\ 0 & s_y^{(k)} \end{pmatrix} \left(P_{\text{ref}} - O_{\text{ref}}^{(k)}\right), \quad \Delta_{\text{target}} = \begin{pmatrix} s_x^{(k)} \Delta x_{\text{ref}} \\ s_y^{(k)} \Delta y_{\text{ref}} \end{pmatrix}$$

其中每个解剖框 $k$ 的原点 $O^{(k)}$ 与尺度 $(S_x^{(k)}, S_y^{(k)})$ 定义如下：

| 解剖框名 | 管辖变形器范围 | 原点 $O^{(k)}$ | 水平尺度 $S_x^{(k)}$ | 垂直尺度 $S_y^{(k)}$ | 星猫参考值 `(Ox, Oy, Sx, Sy)` |
|---|---|---|---|---|---|
| `head` | 头/脸/前发/中层侧发/猫耳/发髻 | `head_center` | `head_radius_x` | `head_radius_y` | `(1111, 564, 211, 274)` |
| `head_pivot` | `D_Head_Z`, `D_Head_XY_Tilt`, `D_V12_Head_LeanComp` | `chin_bottom` | `head_radius_x` | `head_radius_y` | `(1109, 825, 211, 274)` |
| `eye_l` / `eye_r` | 左右眼眶/虹膜/睫毛/眉弓/眉毛 | `eye_l` / `eye_r` | `0.48 × (eye_r.x - eye_l.x)` | `0.32 × head_radius_y` | `L(1015,608) / R(1207.5,608)` |
| `nose` | `Warp26 (D_Nose_XY)`, 鼻影 | `nose_tip` | `0.25 × head_radius_x` | `0.20 × head_radius_y` | `(1112, 697, 52.8, 54.8)` |
| `mouth` | `Warp34/35 (D_Mouth_XY/Form)` | `mouth_center` | `0.40 × head_radius_x` | `0.30 × head_radius_y` | `(1109, 753, 84.4, 82.2)` |
| `neck` | 颈部骨架、颈 XY/Z、立领、项链 | `(neck_base.x, neck_top.y)` | `0.65 × head_radius_x` | `neck_base.y - neck_top.y` | `(1100, 825, 137.2, 195)` |
| `torso` | 胸腔、胸衣、束腰、躯干 Yaw/XY | `(pelvis.x, neck_base.y)` | `shoulder_r.x - shoulder_l.x` | `pelvis.y - neck_base.y` | `(1100, 1020, 527, 820)` |
| `bust` | 胸衣左右独立 3D / 胸腔软肉 | `bust_center` | `0.75 × shoulder_w` | `waist.y - neck_base.y` | `(1107.5, 1122, 395.3, 430)` |
| `pelvis` | 骨盆平移、短裤/臀部 3D、骨盆阴影 | `pelvis_center` | `hip_r.x - hip_l.x` | `avg(knee.y) - pelvis.y` | `(1100, 1840, 343.9, 736)` |
| `skirt` | 外裙、衬裙、腰链、燕尾、后腰飘带 | `(pelvis.x, waist.y)` | `hip_r.x - hip_l.x` | `avg(knee.y) - waist.y` | `(1100, 1450, 343.9, 1126)` |
| `leg_l` / `leg_r` | `D_V25_Leg_L/R_Outer` 锚地腿部容器 | `hip_l` / `hip_r` | `0.60 × hip_w` | `ground_floor.y - hip.y` | `L(934,1840) / R(1278,1840)` |
| `foot_l` / `foot_r` | `Warp/Warp2 (D_Foot_L/R_Pin)` 脚踝锁地 | `(ankle.x, floor.y)` | `0.55 × hip_w` | `floor.y - knee.y` | `L(905,3730) / R(1425,3730)` |
| `arm_l` / `arm_r` | 肩肘腕骨架 + 双宽袖前后内壁/装饰 | `shoulder_l` / `shoulder_r` | `0.45 × L_arm` | `0.85 × L_arm` | `L(840.3,1004.6) / R(1367.3,994.3)` |
| `hair_back` | 后发重力容器 `Warp72` + `BG9/10/11` + 后脑勺 | `head_center` | `1.4 × head_radius_x × mx` | `(pelvis.y - head.y) × my` | `short(0.55,0.36) / long(1,1)` |
| `tail` | `D_Tail_Base` + `Warp3 (D_Tail_Curve)` | `pelvis_center` | `1.1 × hip_w` | `1.3 × thigh_h` | `(1100, 1840, 378.3, 956.8)` |

### 六步极速迁移流程（建议耗时：半身 1 天 / 全身 2~3 天）

1. **第 1 步：2 分钟量取目标 PSD 的 16 个解剖地标**  
   复制 [`examples/manifests/character_landmarks_template.json`](../examples/manifests/character_landmarks_template.json) 为 `my_char_landmarks.json`，在 PS / Cubism 信息面板中读取目标 PSD 的画布宽高、`head_center`、`head_radius_x/y`、双眼中点、鼻尖、嘴中点、下巴、锁骨窝、左右肩/肘/腕、胸中点、腰中点、骨盆中心、左右髋/膝/踝、脚底落地线，并按角色特征填写 `features` 开关（如 `has_cat_ears=false`、`sleeve_type="fitted"`、`bottom_type="pants"`、`hair_length="short"`）。
2. **第 2 步：一键运行 `rig_migration_planner.py` 生成专属施工单与蓝图 JSON**  
   ```powershell
   python scripts/rig_migration_planner.py \
     --landmarks my_char_landmarks.json \
     --out-json out/my_char_blueprint.json \
     --out-md out/my_char_build_sheet.md
   ```
   脚本会自动：① 排除星猫工程中全部 **70 个历史空壳/隐藏壳**；② 根据 `features` 裁掉无关部件（例如 Q 版短发长裤直接从 293 个压减到 **125 个**，且 `OOB=0`）；③ 为剩余每个 Rotation/Warp 计算出**目标画布精确像素坐标、网格行列数、缩放后 9 宫格位移值**以及**骨盆-腿部 0.000px 焊死契约**。
3. **第 3 步：按「发束折叠规则」进一步精简头发与衣服子 Warp**  
   星猫拥有 60+ 精细拆分发束（前发 12 束 `F01~F12` + 侧发 9 束 `M101~M111` + 后发 3 组 `BG9/10/11`）。若新角色 PSD 拆分层数更少，直接按「**一对多合并折叠**」：
   - 前发仅拆 3~5 片（中/左内/右内/左外/右外）→ 每片各建 1 对 `XY(4×6) → Phys(4×6)` 即可，位移百分比严格沿用同位置星猫样本（见 [手册 03](03-front-hair-rigging.md)）。
   - 侧发仅拆左右各 1~2 片 → 必保留 `D_FaceCut_SideHair`（脸型剪裁防穿帮）+ 左右 `XY → Phys` + 脸后厚度 `TC03/TC04`（见 [手册 04](04-side-hair-antigap.md)）。
   - 后发为短发/波波头 → 仅保留 `Warp72 (D_HairBack_Gravity_V2)` + `D_V11_Occiput_Ball_XY` + `D_V11_BG11_L/R`（共 6 个 Warp，裁掉全部 `BG9/BG10` 14 个长发翼 Warp）。
4. **第 4 步：先搭 13~17 个 RotationDeformer 刚体骨架树（严格父子链）**  
   直接照抄施工单第 3 节的精确 `(pivotX, pivotY)` 坐标搭建：`D_Body_Root → D_Pelvis_Move → D_Torso_Z → {D_V23_Neck_Bone → D_Head_XY_Tilt → D_V12_Head_LeanComp → D_Head_Z, D_Arm_L/R_Shoulder → Elbow → Wrist}`。**铁律：角度 `dAng` 和缩放 `sc` 跨模型通用不缩放，仅 `dOrig` 平移量按局部框 `(sx, sy)` 缩放**。
5. **第 5 步：自顶向下搭建 WarpDeformer 并套用「0.000px 焊死契约」**  
   先建 3D 宏观容器（`Warp12`、`D_V22_Torso_Yaw`、`D_V25_Leg_L/R_Outer`、`Warp24`、`Warp25`、`Warp59`），再建五官/头发/衣服叶子 Warp；**强制校验** `D_Pelvis_Move` 下蹲位移与 `D_V25_Leg_L/R_Outer` 顶行（胯部）下移量误差 `< 0.5px`，而脚踝底行恒为 `(0, 0)`。
6. **第 6 步：移植物理链（58 组按模块裁剪）与 VTS 映射，跑 `cubism_rig_auditor.py` 验收**  
   物理 `.physics3.json` 的输入权重与阻尼比率**完全无量纲、与画布分辨率无关**，仅需删去已裁剪部件对应的物理组（例如无猫耳/无尾/无衬裙时，58 组精简为约 28~34 组），再用 [手册 12](12-physics-system.md) 与 [手册 13](13-face-body-mocap-vts.md) 完成面捕校准。

---

## Part B. 10 大常见角色体型 / 发型 / 服装跨模型适配矩阵

| 角色原型 | 关键地标/尺度变化 | 必保留核心 Warp | 应裁剪的可选 Warp | 参数/变形专项微调法则 |
|---|---|---|---|---|
| **1. 标准 6 头身长发少女**（同星猫） | `sx≈1.0, sy≈1.0` | 全部通用核心 (`122`) + 按饰品勾选 | 按 PSD 增删猫耳/丸子/尾巴 | 直接按蓝图 1:1 复刻，误差 `< 1px` |
| **2. Q 版 2.5~3.5 头身萌系** | `head` 框 `1.4~1.8×`，`leg` 框 `0.25~0.4×` | 头九轴 + 表情 + 简化胸腹胯 + 短腿锚地 | 裁掉高密度 V34 卷绕、多段裙分层 | `ParamPelvisY` 下蹲按腿长缩放至 `30~45px`；头部 `AngleZ` 增至 `±16°` 增强 Q 弹感；发丝物理 Pendulum 长度缩至 `0.7×` |
| **3. 7.5 头身成男 / 高挑成女** | `head` 框 `0.75~0.85×`，`shoulder_w` `1.25~1.4×`，`leg` `1.2×` | 完整胸腹胯 + 宽肩双臂 + 下颌硬朗脸型 | 裁掉衬裙/蓬裙/猫耳/腰链 | `Warp59 (Face_Sculpt)` 减小颊部圆润外扩（`0.65×`），增强下颌角刚性；`D_V22_Torso_Yaw` 肩宽旋转半径放大 `1.3×`；呼吸改为胸腔上下微张而非大幅晃动 |
| **4. 短发 / 寸头 / 少年头** | `hair_length="short"` → `hair_back` 框 `(0.55, 0.36)` | `Warp42` + 3~5 束前发 + `D_V11_Occiput_Ball_XY` + `BG11_L/R` | **裁掉全部 `BG9/BG10` (14) + `MidLo/M2xx` (4) + `SideWall` (4)** | 后发物理幅度砍至 `30%`，重力摆动几乎锁定仅保留 `Occiput_Ball` 反相视差防转头露后颈 |
| **5. 双马尾 / 高马尾 / 单侧麻花辫** | 挂点转移到双侧耳后或后脑勺高点 | `Warp72` + `Occiput_Ball` + 新增 2 套「基部 Rotation → 3 段 S 浪 Warp (`4×10`)」 | 裁掉 `BG9/BG10` 散披后发 | 马尾根部 `Rotation` 挂在 `Warp24 (Head_XY)` 下做 X/Y 反相视差，尾巴 `4×10` Warp 复用 `BG9/Coattail` 的 3 阶正交 S 浪位移模式（1阶全长弯 / 2阶中段S / 3阶梢部鞭甩） |
| **6. 无兽耳（纯人耳）/ 精灵长尖耳** | `has_cat_ears=false`（人耳）或替换为侧耳 | 人耳直接并入 `Warp24` 侧缘或建 2 个 `2×2` 小耳 Warp | 裁掉 `D_Ear_L/R_XY + 3D_XY + Blink + Phys + Inner` (10 个) | 精灵耳可**直接复用**猫耳 5 级链（`Ear_XY → 3D_XY → Blink → Phys → Inner`），仅将枢轴下移到颞骨耳根、把向上抖改为向外水平微弹 |
| **7. 紧身长裤 / 短裤 / 西装裤** | `bottom_type="pants"` | `D_V25_Leg_L/R_Outer (6×16)` + `D_V25_ShortsFront_3D` + `Buttock_L/R` | **裁掉全部裙装/衬裙/腰链 (`D_V31_Skirt_*`, `D_V33_Skirt_*`, `Petti_*` 共 20+)** | 裤腿直接作为 ArtMesh 放入 `D_V25_Leg_L/R_Outer` 内随锚地腿部同步变形，膝盖区域网格加密至 `16` 行防弯曲折痕 |
| **8. 连衣长裙 / 拖地礼服** | `bottom_type="dress"`，`skirt` 框底边延至脚踝 | `D_V31_Skirt_BellySpine (12×16)` → `BellyYaw` → 外裙 + 后内壁 | 裁掉独立裤装腿显露部分（保留踝脚） | 裙摆底行需绑定 `ParamSkirtX1/X2/X3` 3 阶 S 浪，且顶行严格跟腰、中段顺滑过渡、底行位移加大至 `±90~130px` 避免硬板感 |
| **9. 紧身袖 / 西装袖 / 无袖** | `sleeve_type="fitted"` 或 `"none"` | 仅用 `D_Arm_L/R_Shoulder → Elbow → Wrist` + 贴身袖口微调 Warp | **裁掉全部 16 个宽袖 Warp (`D_V28_Sleeve_*`, `D_V33_Sleeve*`, `D_V34_Roll_Sleeve*`)** | 紧身袖 ArtMesh 直接挂载到对应上臂/前臂 Rotation 下；肘窝画 2 层交叠椭圆并配 `3×3` 折痕补丁防止弯肘露白 |
| **10. 机甲 / 硬质披风 / 斗篷** | 高刚度低拉伸 | 护甲片用 **Rotation + 刚性 2×2 Warp**（仅平移+透视压扁，不弯曲） | 裁掉胸软肉晃动与柔性织物波浪 | 护甲片严格遵循 `scaleX = cos(yaw)` 圆柱透视压扁，绝对禁用内部 S 弯曲；披风则直接复用 `D_V28_Coattail_L/R (6×12)` 反相 S 浪 |

---

## Part C. 全量 223 个活跃变形器百科全书（零遗漏实测档案）

> 以下 **223 个变形器**（`17` 个 Rotation + `206` 个 Warp）均直接从 `star_neko_v36_2_fixed.cmo3` 经 `StarNekoV36_DumpWarpDetails.java` 实测导出，**全部历史匿名 ID（`Warp` ~ `Warp72`）均已解码为语义名**，并标注了 `[必选]` / `[可选:特征键]` 与所属解剖锚框。

### C.0 活跃刚体旋转骨架全表（17 个 RotationDeformer）

| # | ID | 语义名 | 模块 | 级别 | 锚框 | 父节点 | 星猫枢轴 `(X, Y)` | 绑定参数（键数） | MorphTarget | 实测最大旋转/平移样本 |
|---:|---|---|---|---|---|---|---|---|---|---|
| 1 | `D_Body_Root` | D_ROT_D_Body_Root | `06_torso` | **必选** | `root` | `ROOT` | `(1100.0, 3730.0)` | — | `ParamBodyRX`, `ParamBodyX2` | `ParamBodyRX=-1`: dOrig=[0.0, 0.0], dAng=-1.8°, sc=1.0 |
| 2 | `D_Pelvis_Move` | D_ROT_D_Pelvis_Move | `06_torso` | **必选** | `pelvis` | `D_Body_Root` | `(1100.0, 1840.0)` | `ParamPelvisZ`(7), `ParamPelvisY`(3), `ParamBodyLean`(3) | `ParamHipX2`, `ParamHipZ2` | `ParamPelvisZ=-10`: dOrig=[-56.0, 32.0], dAng=-7.2°, sc=1.0 |
| 3 | `D_Tail_Base` | D_ROT_D_Tail_Base | `10_tail` | 可选:`has_tail` | `tail` | `D_Pelvis_Move` | `(1105.0, 1730.0)` | `ParamPelvisZ`(3), `ParamPelvisX`(3), `ParamPelvisY`(3) | `ParamTailBaseBS` | `ParamTailBaseBS=-1`: dOrig=[0.0, 0.0], dAng=-18.0°, sc=1.0 |
| 4 | `D_Torso_Z` | D_ROT_D_Torso_Z | `06_torso` | **必选** | `torso` | `D_Pelvis_Move` | `(1100.0, 1760.0)` | `ParamChestZ`(7), `ParamChestY`(3) | — | `ParamChestZ=-10`: dOrig=[-24.0, 28.0], dAng=-15.2°, sc=1.0 |
| 5 | `D_Arm_L_Shoulder` | D_ROT_D_Arm_L_Shoulder | `08_arms` | **必选** | `arm_l` | `D_Torso_Z` | `(840.3, 1004.6)` | `ParamChestZ`(7), `ParamBodyLean`(3), `ParamChestX`(3) | `ParamArmL`, `ParamArmZL`, `ParamLeanY`, `ParamShoulderY`, `ParamShoulderZ` | `ParamBodyLean=10`: dOrig=[-35.3, 40.9], dAng=-4.5°, sc=1.0691 |
| 6 | `D_Arm_L_Elbow` | D_ROT_D_Arm_L_Elbow | `08_arms` | **必选** | `arm_l` | `D_Arm_L_Shoulder` | `(669.2, 1488.7)` | `ParamChestZ`(3), `ParamChestY`(3), `ParamBodyLean`(3) | `ParamBodyX2`, `ParamForearmL` | `ParamForearmL=1`: dOrig=[0.0, 0.0], dAng=12.0°, sc=1.0 |
| 7 | `D_Arm_L_Wrist` | D_ROT_D_Arm_L_Wrist | `08_arms` | **必选** | `arm_l` | `D_Arm_L_Elbow` | `(422.5, 1790.0)` | `ParamChestZ`(3), `ParamChestY`(3), `ParamBodyLean`(3) | `ParamWristL` | `ParamWristL=1`: dOrig=[0.0, 0.0], dAng=13.0°, sc=1.0 |
| 8 | `D_Arm_R_Shoulder` | D_ROT_D_Arm_R_Shoulder | `08_arms` | **必选** | `arm_r` | `D_Torso_Z` | `(1367.3, 994.3)` | `ParamChestZ`(7), `ParamBodyLean`(3), `ParamChestX`(3) | `ParamArmR`, `ParamArmZR`, `ParamLeanY`, `ParamShoulderY`, `ParamShoulderZ` | `ParamBodyLean=10`: dOrig=[36.1, 45.8], dAng=4.5°, sc=1.0691 |
| 9 | `D_Arm_R_Elbow` | D_ROT_D_Arm_R_Elbow | `08_arms` | **必选** | `arm_r` | `D_Arm_R_Shoulder` | `(1533.9, 1477.6)` | `ParamChestZ`(3), `ParamChestY`(3), `ParamBodyLean`(3) | `ParamBodyX2`, `ParamForearmR` | `ParamForearmR=1`: dOrig=[0.0, 0.0], dAng=-12.0°, sc=1.0 |
| 10 | `D_Arm_R_Wrist` | D_ROT_D_Arm_R_Wrist | `08_arms` | **必选** | `arm_r` | `D_Arm_R_Elbow` | `(1777.3, 1783.2)` | `ParamChestZ`(3), `ParamChestY`(3), `ParamBodyLean`(3) | `ParamWristR` | `ParamWristR=1`: dOrig=[0.0, 0.0], dAng=-13.0°, sc=1.0 |
| 11 | `D_Head_Z` | D_ROT_D_Head_Z | `01_head9` | **必选** | `head_pivot` | `D_V12_Head_LeanComp` | `(1109.0, 825.0)` | `ParamAngleZ`(3), `ParamBodyLean`(3) | `ParamLeanY` | `ParamBodyLean=10`: dOrig=[0.0, 56.0], dAng=0.0°, sc=1.2128 |
| 12 | `D_Ear_L_XY` | D_ROT_D_Ear_L_XY | `01_head9` | 可选:`has_cat_ears` | `head` | `Warp24` | `(965.0, 460.0)` | `ParamAngleX`(5), `ParamAngleY`(5) | — | 静态/纯容器 |
| 13 | `D_Ear_R_XY` | D_ROT_D_Ear_R_XY | `01_head9` | 可选:`has_cat_ears` | `head` | `Warp24` | `(1265.0, 460.0)` | `ParamAngleX`(5), `ParamAngleY`(5) | — | 静态/纯容器 |
| 14 | `D_HairOrnament_Phys` | D_ROT_D_HairOrnament_Phys | `03_fronthair` | 可选:`has_hair_ornament` | `head` | `Warp42` | `(1355.0, 495.0)` | `ParamHairOrnament`(3) | — | `ParamHairOrnament=-1`: dOrig=[0.0, 0.0], dAng=-1.8°, sc=1.0 |
| 15 | `D_Head_XY_Tilt` | D_ROT_D_Head_XY_Tilt | `01_head9` | **必选** | `head_pivot` | `D_V23_Neck_Bone` | `(1109.0, 825.0)` | `ParamAngleX`(3), `ParamAngleY`(3), `ParamChestZ`(3) | `ParamBodyX2`, `ParamHeadBobY`, `ParamHeadLagZ` | `ParamHeadLagZ=-1`: dOrig=[-8.0, 3.0], dAng=-5.0°, sc=1.0 |
| 16 | `D_V12_Head_LeanComp` | D_V12_Head_LeanComp | `01_head9` | **必选** | `head_pivot` | `D_Head_XY_Tilt` | `(1109.0, 825.0)` | `ParamBodyLean`(3), `ParamAngleY`(3) | — | 静态/纯容器 |
| 17 | `D_V23_Neck_Bone` | D_V23_颈部骨架 | `01_head9` | **必选** | `neck` | `D_Torso_Z` | `(1100.0, 1020.0)` | `ParamAngleZ`(3), `ParamAngleX`(3), `ParamChestZ`(3) | `ParamHeadBobY`, `ParamHeadLagZ`, `ParamLeanY` | `ParamAngleZ=-30`: dOrig=[-5.0, 3.0], dAng=-6.8°, sc=1.0 |

### C.1 01 头部九轴与颈部骨架（`01_head9`，25 个 Warp）

| # | ID | 语义名 | 级别 | 锚框 | 父节点 | `col×row` | 星猫包络 `[x0, y0, x1, y1]` (`W×H`) | 绑定网格参数 | 独立 MorphTarget | 实测峰值形变样本 |
|---:|---|---|---|---|---|---|---|---|---|---|
| 1 | `Warp17` | D_Neck_XY | **必选** | `neck` | `Warp70` | `2x3` | `[985.0, 686.0, 1235.0, 1054.0]` (`250.0×368.0`) | `ParamAngleX`(3), `ParamAngleY`(3), `ParamBodyLean`(3) | — | `ParamBodyLean=10`: max=51.5px (11.6%), ctr=[-0.0, 39.0], bot=[0.0, 30.0] |
| 2 | `Warp24` | D_Head_XY | **必选** | `head` | `D_Head_Z` | `3x3` | `[720.0, 130.0, 1525.0, 855.0]` (`805.0×725.0`) | `ParamAngleX`(5), `ParamAngleY`(5) | — | 静态/纯容器 |
| 3 | `Warp25` | D_Face_XY | **必选** | `head` | `Warp24` | `4x4` | `[900.0, 290.0, 1322.0, 838.0]` (`422.0×548.0`) | `ParamAngleX`(5), `ParamAngleY`(5) | — | 静态/纯容器 |
| 4 | `Warp26` | D_Nose_XY | **必选** | `nose` | `Warp24` | `2x2` | `[1090.0, 674.0, 1134.0, 720.0]` (`44.0×46.0`) | `ParamAngleX`(5), `ParamAngleY`(5) | `ParamNoseSneer` | `ParamAngleX=-30`: max=154.4px (242.6%), ctr=[-139.4, 0.0], bot=[-142.6, 0.0] |
| 5 | `Warp36` | D_Ear_L_Phys | 可选:`has_cat_ears` | `head` | `D_Ear_L_Blink` | `4x6` | `[774.0, 220.0, 1042.0, 528.0]` (`268.0×308.0`) | `ParamEarL`(3) | `ParamEarL1`, `ParamEarL2`, `ParamEarL3` | `ParamEarL=-1`: max=22.4px (5.5%), ctr=[11.0, 2.2], bot=[0.0, 0.0] |
| 6 | `Warp37` | D_Ear_L_Inner | 可选:`has_cat_ears` | `head` | `Warp36` | `2x2` | `[798.0, 246.0, 978.0, 484.0]` (`180.0×238.0`) | `ParamAngleX`(7), `ParamAngleY`(7) | — | `ParamAngleX=-30`: max=19.1px (6.4%), ctr=[-6.5, -0.0], bot=[-6.5, 0.0] |
| 7 | `Warp38` | D_Ear_R_Phys | 可选:`has_cat_ears` | `head` | `D_Ear_R_Blink` | `4x6` | `[1190.0, 220.0, 1458.0, 528.0]` (`268.0×308.0`) | `ParamEarR`(3) | `ParamEarR1`, `ParamEarR2`, `ParamEarR3` | `ParamEarR=-1`: max=22.4px (5.5%), ctr=[-11.0, 2.2], bot=[0.0, 0.0] |
| 8 | `Warp39` | D_Ear_R_Inner | 可选:`has_cat_ears` | `head` | `Warp38` | `2x2` | `[1252.0, 246.0, 1432.0, 484.0]` (`180.0×238.0`) | `ParamAngleX`(7), `ParamAngleY`(7) | — | `ParamAngleX=30`: max=19.1px (6.4%), ctr=[6.5, 0.0], bot=[6.5, -0.0] |
| 9 | `Warp40` | D_Bun_L_XY | 可选:`has_hair_buns` | `head` | `Warp24` | `4x4` | `[710.8, 400.0, 906.8, 640.0]` (`196.0×240.0`) | `ParamAngleX`(7), `ParamAngleY`(7) | — | `ParamAngleX=30`: max=116.5px (37.6%), ctr=[98.7, -2.1], bot=[105.4, 4.0] |
| 10 | `Warp41` | D_Bun_R_XY | 可选:`has_hair_buns` | `head` | `Warp24` | `4x4` | `[1312.0, 400.0, 1508.0, 640.0]` (`196.0×240.0`) | `ParamAngleX`(7), `ParamAngleY`(7) | — | `ParamAngleX=-30`: max=116.5px (37.6%), ctr=[-98.7, -2.1], bot=[-105.4, 4.0] |
| 11 | `Warp59` | D_Face_Sculpt | **必选** | `head` | `Warp25` | `16x16` | `[900.0, 290.0, 1322.0, 838.0]` (`422.0×548.0`) | `ParamAngleX`(5), `ParamAngleY`(5) | `ParamCheekPhysY`, `ParamCheekPuff`, `ParamJawOpen` | `ParamAngleX=-30`: max=115.2px (16.7%), ctr=[-44.8, 0.1], bot=[-75.6, -0.2] |
| 12 | `Warp70` | D_Neck_Z | **必选** | `neck` | `Warp12` | `2x3` | `[980.0, 680.0, 1240.0, 1060.0]` (`260.0×380.0`) | `ParamAngleZ`(3), `ParamChestZ`(3), `ParamChestY`(3) | `ParamHeadBobY`, `ParamHeadLagZ` | `ParamChestY=-10`: max=62.2px (13.5%), ctr=[0.0, 34.1], bot=[-0.0, 5.9] |
| 13 | `Warp71` | D_ChinShadow_XY | **必选** | `neck` | `Warp17` | `2x2` | `[1042.0, 695.0, 1178.0, 869.0]` (`136.0×174.0`) | `ParamAngleX`(3), `ParamAngleY`(3) | — | `ParamAngleX=-30`: max=18.0px (8.2%), ctr=[-18.0, 0.0], bot=[-18.0, 0.0] |
| 14 | `D_JawCut_L` | D_JawCut_L | **必选** | `head` | `Warp24` | `4x4` | `[1028.0, 842.8, 1115.6, 864.7]` (`87.6×21.9`) | `ParamAngleX`(3), `ParamAngleY`(3) | — | `ParamAngleX=30`: max=179.4px (198.7%), ctr=[-8.6, -110.0], bot=[-8.6, -46.1] |
| 15 | `D_JawCut_R` | D_JawCut_R | **必选** | `head` | `Warp24` | `4x4` | `[1103.2, 842.8, 1190.8, 864.7]` (`87.6×21.9`) | `ParamAngleX`(3), `ParamAngleY`(3) | — | `ParamAngleX=-30`: max=179.4px (198.7%), ctr=[8.6, -110.0], bot=[8.6, -46.1] |
| 16 | `D_V11_TC03_Thick` | D_V11_TC03_Thick | **必选** | `head` | `D_V11_M108_Phys` | `4x6` | `[1129.0, 267.0, 1382.0, 792.0]` (`253.0×525.0`) | `ParamAngleX`(3), `ParamAngleY`(3) | — | `ParamAngleX=-30`: max=5.7px (1.0%), ctr=[3.5, -0.0], bot=[1.4, -0.0] |
| 17 | `D_V11_TC04_Thick` | D_V11_TC04_Thick | **必选** | `head` | `D_V11_M109_Phys` | `4x6` | `[793.0, 266.0, 1095.0, 793.0]` (`302.0×527.0`) | `ParamAngleX`(3), `ParamAngleY`(3) | — | `ParamAngleX=-30`: max=5.7px (0.9%), ctr=[3.5, -0.0], bot=[1.4, -0.0] |
| 18 | `D_Ear_L_3D_XY` | D_Ear_L_3D_XY | 可选:`has_cat_ears` | `head` | `D_Ear_L_XY` | `4x6` | `[774.0, 220.0, 1042.0, 528.0]` (`268.0×308.0`) | `ParamAngleX`(7), `ParamAngleY`(7) | — | `ParamAngleX=30`: max=123.1px (30.1%), ctr=[105.0, 1.6], bot=[115.2, 2.8] |
| 19 | `D_Ear_R_3D_XY` | D_Ear_R_3D_XY | 可选:`has_cat_ears` | `head` | `D_Ear_R_XY` | `4x6` | `[1190.0, 220.0, 1458.0, 528.0]` (`268.0×308.0`) | `ParamAngleX`(7), `ParamAngleY`(7) | — | `ParamAngleX=-30`: max=123.1px (30.1%), ctr=[-105.0, 1.6], bot=[-115.2, 2.8] |
| 20 | `D_Ear_L_Blink` | D_Ear_L_Blink | 可选:`has_cat_ears` | `head` | `D_Ear_L_3D_XY` | `4x6` | `[774.0, 220.0, 1042.0, 528.0]` (`268.0×308.0`) | `ParamEyeROpen`(4) | — | `ParamEyeROpen=0`: max=19.3px (4.7%), ctr=[-1.5, 2.9], bot=[0.0, 0.0] |
| 21 | `D_Ear_R_Blink` | D_Ear_R_Blink | 可选:`has_cat_ears` | `head` | `D_Ear_R_3D_XY` | `4x6` | `[1190.0, 220.0, 1458.0, 528.0]` (`268.0×308.0`) | `ParamEyeLOpen`(4) | — | `ParamEyeLOpen=0`: max=19.3px (4.7%), ctr=[1.5, 2.9], bot=[0.0, 0.0] |
| 22 | `D_V33_Head_ShL` | ArtMesh_V32_Head_SideShadowL_变形 | **必选** | `head` | `D_Head_XY_Tilt` | `4x4` | `[900.0, 295.0, 1320.0, 835.0]` (`420.0×540.0`) | `ParamAngleX`(3) | — | `ParamAngleX=-30`: max=42.0px (6.1%), ctr=[-42.0, 0.0], bot=[-42.0, 0.0] |
| 23 | `D_V33_Head_ShR` | ArtMesh_V32_Head_SideShadowR_变形 | **必选** | `head` | `D_Head_XY_Tilt` | `4x4` | `[900.0, 295.0, 1320.0, 835.0]` (`420.0×540.0`) | `ParamAngleX`(3) | — | `ParamAngleX=-30`: max=42.0px (6.1%), ctr=[-42.0, 0.0], bot=[-42.0, 0.0] |
| 24 | `D_V33_Head_NoseSh` | ArtMesh_V32_Head_NoseShadow_变形 | **必选** | `nose` | `D_Head_XY_Tilt` | `4x4` | `[1044.0, 620.0, 1172.0, 748.0]` (`128.0×128.0`) | `ParamAngleX`(3), `ParamAngleY`(3) | — | `ParamAngleX=-30`: max=87.0px (48.1%), ctr=[-87.0, 0.0], bot=[-87.0, 0.0] |
| 25 | `D_V33_Head_JawSh` | ArtMesh_V32_Head_JawNeckShadow_变形 | **必选** | `neck` | `D_V23_Neck_Bone` | `4x4` | `[980.0, 745.0, 1240.0, 1005.0]` (`260.0×260.0`) | `ParamAngleX`(3), `ParamAngleY`(3) | — | `ParamAngleX=-30`: max=28.0px (7.6%), ctr=[-28.0, 0.0], bot=[-28.0, 0.0] |

### C.2 02 面部五官与表情系统（`02_face_expr`，17 个 Warp）

| # | ID | 语义名 | 级别 | 锚框 | 父节点 | `col×row` | 星猫包络 `[x0, y0, x1, y1]` (`W×H`) | 绑定网格参数 | 独立 MorphTarget | 实测峰值形变样本 |
|---:|---|---|---|---|---|---|---|---|---|---|
| 26 | `Warp27` | D_Eye_VR_XY | **必选** | `eye_r` | `Warp24` | `3x3` | `[1115.0, 522.0, 1300.0, 694.0]` (`185.0×172.0`) | `ParamAngleX`(5), `ParamAngleY`(5) | `ParamEyeLSquint` | `ParamAngleX=-30`: max=136.7px (54.1%), ctr=[-110.5, 0.0], bot=[-117.7, 0.0] |
| 27 | `Warp28` | D_Brow_VR | **必选** | `eye_r` | `D_Brow_VR_Ridge` | `3x2` | `[1140.0, 525.0, 1272.0, 573.0]` (`132.0×48.0`) | `ParamBrowLY`(3), `ParamBrowLX`(3) | `ParamBrowInnerUp` | `ParamBrowLY=-1`: max=18.0px (12.8%), ctr=[0.0, 18.0], bot=[0.0, 18.0] |
| 28 | `Warp29` | D_Iris_VR | **必选** | `eye_r` | `D_Iris_VR_Depth` | `2x2` | `[1145.0, 576.0, 1255.0, 688.0]` (`110.0×112.0`) | `ParamEyeBallX`(3), `ParamEyeBallY`(3) | — | `ParamEyeBallX=-1`: max=18.0px (11.5%), ctr=[-18.0, -0.0], bot=[-18.0, -0.0] |
| 29 | `Warp30` | D_Eye_VL_XY | **必选** | `eye_l` | `Warp24` | `3x3` | `[925.0, 522.0, 1105.0, 694.0]` (`180.0×172.0`) | `ParamAngleX`(5), `ParamAngleY`(5) | `ParamEyeRSquint` | `ParamAngleX=30`: max=137.7px (55.3%), ctr=[111.2, 0.0], bot=[118.2, 0.0] |
| 30 | `Warp31` | D_Brow_VL | **必选** | `eye_l` | `D_Brow_VL_Ridge` | `3x2` | `[944.0, 524.0, 1079.0, 572.0]` (`135.0×48.0`) | `ParamBrowRY`(3), `ParamBrowRX`(3) | `ParamBrowInnerUp` | `ParamBrowRY=-1`: max=18.0px (12.6%), ctr=[-0.0, 18.0], bot=[-0.0, 18.0] |
| 31 | `Warp32` | D_Iris_VL | **必选** | `eye_l` | `D_Iris_VL_Depth` | `2x2` | `[965.0, 578.0, 1073.0, 690.0]` (`108.0×112.0`) | `ParamEyeBallX`(3), `ParamEyeBallY`(3) | — | `ParamEyeBallX=-1`: max=18.0px (11.6%), ctr=[-18.0, 0.0], bot=[-18.0, 0.0] |
| 32 | `Warp34` | D_Mouth_XY | **必选** | `mouth` | `Warp24` | `3x3` | `[1032.0, 676.0, 1186.0, 830.0]` (`154.0×154.0`) | `ParamAngleX`(5), `ParamAngleY`(5) | — | `ParamAngleX=-30`: max=145.2px (66.7%), ctr=[-93.9, -0.1], bot=[-88.0, -0.0] |
| 33 | `Warp35` | D_Mouth_Form | **必选** | `mouth` | `Warp34` | `3x3` | `[1036.0, 680.0, 1182.0, 826.0]` (`146.0×146.0`) | — | `ParamJawOpen`, `ParamMouthFunnel`, `ParamMouthLipPhys`, `ParamMouthPress`, `ParamMouthPucker`, `ParamMouthSmileL`, `ParamMouthSmileR`, `ParamMouthX`, `ParamTongueOut` | `ParamMouthFunnel=1`: max=25.9px (12.5%), ctr=[0.0, 3.0], bot=[-0.0, 19.1] |
| 34 | `D_Blush_XY` | D_Blush_XY | **必选** | `head` | `Warp25` | `8x6` | `[900.0, 290.0, 1322.0, 838.0]` (`422.0×548.0`) | `ParamAngleX`(5), `ParamAngleY`(5) | `ParamCheekPuff` | `ParamAngleX=-30`: max=121.8px (17.6%), ctr=[-62.9, -0.0], bot=[-62.2, 0.0] |
| 35 | `D_Lash_VL_EyeX` | D_Lash_VL_EyeX | **必选** | `eye_l` | `Warp30` | `6x4` | `[925.0, 522.0, 1105.0, 694.0]` (`180.0×172.0`) | `ParamEyeROpen`(4), `ParamAngleX`(3) | — | `ParamAngleX=-30`: max=14.0px (5.6%), ctr=[6.3, 1.2], bot=[5.3, 1.0] |
| 36 | `D_Lash_VR_EyeX` | D_Lash_VR_EyeX | **必选** | `eye_r` | `Warp27` | `6x4` | `[1115.0, 522.0, 1300.0, 694.0]` (`185.0×172.0`) | `ParamEyeLOpen`(4), `ParamAngleX`(3) | — | `ParamAngleX=30`: max=14.3px (5.7%), ctr=[-6.5, 1.2], bot=[-5.5, 1.0] |
| 37 | `D_Iris_VL_Depth` | D_Iris_VL_Depth | **必选** | `eye_l` | `Warp30` | `2x2` | `[925.0, 522.0, 1105.0, 694.0]` (`180.0×172.0`) | `ParamAngleX`(3), `ParamAngleY`(3) | — | `ParamAngleX=-30`: max=4.6px (1.8%), ctr=[1.0, -0.2], bot=[1.0, -0.2] |
| 38 | `D_Iris_VR_Depth` | D_Iris_VR_Depth | **必选** | `eye_r` | `Warp27` | `2x2` | `[1115.0, 522.0, 1300.0, 694.0]` (`185.0×172.0`) | `ParamAngleX`(3), `ParamAngleY`(3) | — | `ParamAngleX=30`: max=4.7px (1.9%), ctr=[-1.0, -0.2], bot=[-1.0, -0.2] |
| 39 | `D_Brow_VL_Ridge` | D_Brow_VL_Ridge | **必选** | `eye_l` | `Warp30` | `3x2` | `[925.0, 522.0, 1105.0, 694.0]` (`180.0×172.0`) | `ParamAngleX`(3), `ParamAngleY`(3) | — | `ParamAngleX=30`: max=8.8px (3.5%), ctr=[7.1, -0.0], bot=[0.3, -0.0] |
| 40 | `D_Brow_VR_Ridge` | D_Brow_VR_Ridge | **必选** | `eye_r` | `Warp27` | `3x2` | `[1115.0, 522.0, 1300.0, 694.0]` (`185.0×172.0`) | `ParamAngleX`(3), `ParamAngleY`(3) | — | `ParamAngleX=-30`: max=9.2px (3.7%), ctr=[-7.8, -0.0], bot=[-0.7, -0.0] |
| 41 | `D_Brow_VR_Blink` | D_Brow_VR_Blink | **必选** | `eye_r` | `Warp28` | `3x2` | `[1140.0, 525.0, 1272.0, 573.0]` (`132.0×48.0`) | `ParamEyeLOpen`(4), `ParamEyeLSmile`(2) | — | `ParamEyeLOpen=1.3`: max=7.3px (5.2%), ctr=[0.0, -6.5], bot=[0.0, -6.5] |
| 42 | `D_Brow_VL_Blink` | D_Brow_VL_Blink | **必选** | `eye_l` | `Warp31` | `3x2` | `[944.0, 524.0, 1079.0, 572.0]` (`135.0×48.0`) | `ParamEyeROpen`(4), `ParamEyeRSmile`(2) | — | `ParamEyeROpen=1.3`: max=7.3px (5.1%), ctr=[0.0, -6.5], bot=[0.0, -6.5] |

### C.3 03 前发分层与物理（`03_fronthair`，33 个 Warp）

| # | ID | 语义名 | 级别 | 锚框 | 父节点 | `col×row` | 星猫包络 `[x0, y0, x1, y1]` (`W×H`) | 绑定网格参数 | 独立 MorphTarget | 实测峰值形变样本 |
|---:|---|---|---|---|---|---|---|---|---|---|
| 43 | `Warp33` | D_HairThrough_XY | **必选** | `head` | `Warp24` | `3x2` | `[928.0, 524.0, 1300.0, 686.0]` (`372.0×162.0`) | `ParamAngleX`(5), `ParamAngleY`(5) | — | 静态/纯容器 |
| 44 | `Warp42` | D_HairFront_XY | **必选** | `head` | `Warp24` | `12x14` | `[520.0, 130.0, 1580.0, 1090.0]` (`1060.0×960.0`) | `ParamAngleX`(7), `ParamAngleY`(7) | — | `ParamAngleX=-30`: max=196.6px (13.7%), ctr=[26.7, -3.0], bot=[-8.8, 0.0] |
| 45 | `Warp60` | D_HairThrough_Sync | **必选** | `head` | `Warp33` | `6x3` | `[928.0, 524.0, 1300.0, 686.0]` (`372.0×162.0`) | `ParamAngleX`(5), `ParamAngleY`(5) | — | `ParamAngleX=30`: max=138.9px (34.2%), ctr=[66.5, 0.3], bot=[86.3, 0.1] |
| 46 | `Warp66` | D_HairOrnament_XY | 可选:`has_ahoge` | `head` | `D_HairOrnament_Phys` | `4x6` | `[1248.0, 358.0, 1468.0, 814.0]` (`220.0×456.0`) | `ParamAngleX`(7), `ParamAngleY`(7) | — | `ParamAngleX=30`: max=74.4px (14.7%), ctr=[-23.0, -5.3], bot=[-18.4, -15.8] |
| 47 | `D_HairThrough_Brow` | D_HairThrough_Brow | **必选** | `head` | `Warp60` | `6x2` | `[928.0, 524.0, 1300.0, 686.0]` (`372.0×162.0`) | `ParamAngleX`(3), `ParamAngleY`(3) | `ParamBrowInnerUp` | `ParamBrowInnerUp=1`: max=13.0px (3.2%), ctr=[0.0, -6.5], bot=[0.0, -3.6] |
| 48 | `D_V11_CenterArch_XY` | D_V11_CenterArch_XY | **必选** | `head` | `Warp42` | `8x10` | `[997.0, 292.0, 1239.0, 669.0]` (`242.0×377.0`) | `ParamAngleX`(7), `ParamAngleY`(7) | — | `ParamAngleX=30`: max=30.6px (6.8%), ctr=[20.9, -0.0], bot=[8.3, 0.1] |
| 49 | `D_V11_F01_XY` | D_V11_F01_XY | **必选** | `head` | `Warp42` | `4x6` | `[1031.0, 127.0, 1230.0, 329.0]` (`199.0×202.0`) | `ParamAngleX`(7), `ParamAngleY`(7) | — | `ParamAngleX=30`: max=88.2px (31.1%), ctr=[40.1, -1.5], bot=[19.9, -0.7] |
| 50 | `D_V11_F01_Phys` | D_V11_F01_Phys | **必选** | `head` | `D_V11_F01_XY` | `4x6` | `[1031.0, 127.0, 1230.0, 329.0]` (`199.0×202.0`) | `ParamHairAhoge`(3) | `ParamHairFrontX1`, `ParamHairFrontX2`, `ParamHairFrontX3`, `ParamHairFrontY1`, `ParamHairFrontY2`, `ParamHairFrontY3` | `ParamHairAhoge=-1`: max=46.2px (16.3%), ctr=[-22.0, 7.0], bot=[0.0, 0.0] |
| 51 | `D_V11_F02_XY` | D_V11_F02_XY | **必选** | `head` | `D_V11_CenterArch_XY` | `4x8` | `[1050.0, 304.0, 1171.0, 595.0]` (`121.0×291.0`) | `ParamAngleX`(3), `ParamAngleY`(3) | — | `ParamAngleX=-30`: max=6.0px (1.9%), ctr=[-3.0, 0.0], bot=[-1.8, 0.0] |
| 52 | `D_V11_F02_Phys` | D_V11_F02_Phys | **必选** | `head` | `D_V11_F02_XY` | `4x8` | `[1050.0, 304.0, 1171.0, 595.0]` (`121.0×291.0`) | `ParamHairFront`(3) | `ParamHairFrontX1`, `ParamHairFrontX2`, `ParamHairFrontX3`, `ParamHairFrontY1`, `ParamHairFrontY2`, `ParamHairFrontY3` | `ParamHairFrontX1=-1`: max=34.6px (11.0%), ctr=[-17.2, -1.8], bot=[-32.4, -5.2] |
| 53 | `D_V11_F04_XY` | D_V11_F04_XY | **必选** | `head` | `D_V11_CenterArch_XY` | `4x8` | `[1001.0, 296.0, 1213.0, 667.0]` (`212.0×371.0`) | `ParamAngleX`(3), `ParamAngleY`(3) | — | `ParamAngleX=-30`: max=3.7px (0.9%), ctr=[-1.9, 0.0], bot=[-1.1, 0.0] |
| 54 | `D_V11_F04_Phys` | D_V11_F04_Phys | **必选** | `head` | `D_V11_F04_XY` | `4x8` | `[1001.0, 296.0, 1213.0, 667.0]` (`212.0×371.0`) | `ParamHairFront`(3) | `ParamHairFrontX1`, `ParamHairFrontX2`, `ParamHairFrontX3`, `ParamHairFrontY1`, `ParamHairFrontY2`, `ParamHairFrontY3` | `ParamHairFrontX1=-1`: max=38.2px (8.9%), ctr=[-19.0, -2.1], bot=[-35.9, -5.8] |
| 55 | `D_V11_F03_XY` | D_V11_F03_XY | **必选** | `head` | `D_V11_CenterArch_XY` | `4x8` | `[1001.0, 317.0, 1104.0, 653.0]` (`103.0×336.0`) | `ParamAngleX`(3), `ParamAngleY`(3) | — | `ParamAngleX=-30`: max=0.7px (0.2%), ctr=[-0.3, 0.0], bot=[-0.2, 0.0] |
| 56 | `D_V11_F03_Phys` | D_V11_F03_Phys | **必选** | `head` | `D_V11_F03_XY` | `4x8` | `[1001.0, 317.0, 1104.0, 653.0]` (`103.0×336.0`) | `ParamHairFront`(3) | `ParamHairFrontX1`, `ParamHairFrontX2`, `ParamHairFrontX3`, `ParamHairFrontY1`, `ParamHairFrontY2`, `ParamHairFrontY3` | `ParamHairFrontX1=-1`: max=37.4px (10.6%), ctr=[-18.6, -2.1], bot=[-35.2, -5.6] |
| 57 | `D_V11_F05_XY` | D_V11_F05_XY | **必选** | `head` | `D_V11_CenterArch_XY` | `4x8` | `[1090.0, 299.0, 1212.0, 651.0]` (`122.0×352.0`) | `ParamAngleX`(3), `ParamAngleY`(3) | — | `ParamAngleX=-30`: max=1.6px (0.4%), ctr=[-0.8, 0.0], bot=[-0.5, 0.0] |
| 58 | `D_V11_F05_Phys` | D_V11_F05_Phys | **必选** | `head` | `D_V11_F05_XY` | `4x8` | `[1090.0, 299.0, 1212.0, 651.0]` (`122.0×352.0`) | `ParamHairFront`(3) | `ParamHairFrontX1`, `ParamHairFrontX2`, `ParamHairFrontX3`, `ParamHairFrontY1`, `ParamHairFrontY2`, `ParamHairFrontY3` | `ParamHairFrontX1=-1`: max=39.1px (10.5%), ctr=[-19.4, -2.2], bot=[-36.8, -5.9] |
| 59 | `D_V11_F06_XY` | D_V11_F06_XY | **必选** | `head` | `D_V11_CenterArch_XY` | `4x8` | `[1138.0, 316.0, 1235.0, 646.0]` (`97.0×330.0`) | `ParamAngleX`(3), `ParamAngleY`(3) | — | `ParamAngleX=-30`: max=2.4px (0.7%), ctr=[-1.2, 0.0], bot=[-0.7, 0.0] |
| 60 | `D_V11_F06_Phys` | D_V11_F06_Phys | **必选** | `head` | `D_V11_F06_XY` | `4x8` | `[1138.0, 316.0, 1235.0, 646.0]` (`97.0×330.0`) | `ParamHairFront`(3) | `ParamHairFrontX1`, `ParamHairFrontX2`, `ParamHairFrontX3`, `ParamHairFrontY1`, `ParamHairFrontY2`, `ParamHairFrontY3` | `ParamHairFrontX1=-1`: max=34.8px (10.1%), ctr=[-17.3, -1.9], bot=[-32.6, -5.2] |
| 61 | `D_V11_F07_XY` | D_V11_F07_XY | **必选** | `head` | `Warp42` | `4x8` | `[927.0, 277.0, 1132.0, 656.0]` (`205.0×379.0`) | `ParamAngleX`(7), `ParamAngleY`(7) | — | `ParamAngleX=-30`: max=25.1px (5.8%), ctr=[-15.3, -0.0], bot=[-5.2, 0.0] |
| 62 | `D_V11_F07_Phys` | D_V11_F07_Phys | **必选** | `head` | `D_V11_F07_XY` | `4x8` | `[927.0, 277.0, 1132.0, 656.0]` (`205.0×379.0`) | `ParamHairFront`(3) | `ParamHairFrontX1`, `ParamHairFrontX2`, `ParamHairFrontX3`, `ParamHairFrontY1`, `ParamHairFrontY2`, `ParamHairFrontY3` | `ParamHairFrontX1=-1`: max=40.4px (9.4%), ctr=[-20.1, -2.3], bot=[-38.2, -6.1] |
| 63 | `D_V11_F08_XY` | D_V11_F08_XY | **必选** | `head` | `Warp42` | `4x8` | `[884.0, 277.0, 1130.0, 749.0]` (`246.0×472.0`) | `ParamAngleX`(7), `ParamAngleY`(7) | — | `ParamAngleX=-30`: max=17.6px (3.3%), ctr=[-9.1, 0.0], bot=[-1.0, 0.0] |
| 64 | `D_V11_F08_Phys` | D_V11_F08_Phys | **必选** | `head` | `D_V11_F08_XY` | `4x8` | `[884.0, 277.0, 1130.0, 749.0]` (`246.0×472.0`) | `ParamHairFront`(3) | `ParamHairFrontX1`, `ParamHairFrontX2`, `ParamHairFrontX3`, `ParamHairFrontY1`, `ParamHairFrontY2`, `ParamHairFrontY3` | `ParamHairFrontX1=-1`: max=43.9px (8.2%), ctr=[-21.8, -2.6], bot=[-41.6, -6.7] |
| 65 | `D_V11_TC01_Depth` | D_V11_TC01_Depth | **必选** | `head` | `D_V11_F08_Phys` | `4x6` | `[884.0, 277.0, 1130.0, 749.0]` (`246.0×472.0`) | `ParamAngleX`(3), `ParamAngleY`(3) | — | `ParamAngleX=-30`: max=4.3px (0.8%), ctr=[2.7, -0.0], bot=[1.1, -0.0] |
| 66 | `D_V11_F09_XY` | D_V11_F09_XY | **必选** | `head` | `Warp42` | `4x8` | `[1169.0, 396.0, 1314.0, 760.0]` (`145.0×364.0`) | `ParamAngleX`(7), `ParamAngleY`(7) | — | `ParamAngleX=30`: max=29.2px (7.4%), ctr=[16.3, -0.1], bot=[6.3, 0.1] |
| 67 | `D_V11_F09_Phys` | D_V11_F09_Phys | **必选** | `head` | `D_V11_F09_XY` | `4x8` | `[1169.0, 396.0, 1314.0, 760.0]` (`145.0×364.0`) | `ParamHairFront`(3) | `ParamHairFrontX1`, `ParamHairFrontX2`, `ParamHairFrontX3`, `ParamHairFrontY1`, `ParamHairFrontY2`, `ParamHairFrontY3` | `ParamHairFrontX1=-1`: max=39.3px (10.0%), ctr=[-19.5, -2.2], bot=[-37.0, -5.9] |
| 68 | `D_V11_F10_XY` | D_V11_F10_XY | **必选** | `head` | `Warp42` | `4x8` | `[1093.0, 278.0, 1325.0, 739.0]` (`232.0×461.0`) | `ParamAngleX`(7), `ParamAngleY`(7) | — | `ParamAngleX=30`: max=18.1px (3.5%), ctr=[9.8, -0.0], bot=[0.9, 0.0] |
| 69 | `D_V11_F10_Phys` | D_V11_F10_Phys | **必选** | `head` | `D_V11_F10_XY` | `4x8` | `[1093.0, 278.0, 1325.0, 739.0]` (`232.0×461.0`) | `ParamHairFront`(3) | `ParamHairFrontX1`, `ParamHairFrontX2`, `ParamHairFrontX3`, `ParamHairFrontY1`, `ParamHairFrontY2`, `ParamHairFrontY3` | `ParamHairFrontX1=-1`: max=43.9px (8.5%), ctr=[-21.8, -2.6], bot=[-41.6, -6.7] |
| 70 | `D_V11_TC02_Depth` | D_V11_TC02_Depth | **必选** | `head` | `D_V11_F10_Phys` | `4x6` | `[1093.0, 278.0, 1325.0, 739.0]` (`232.0×461.0`) | `ParamAngleX`(3), `ParamAngleY`(3) | — | `ParamAngleX=-30`: max=4.3px (0.8%), ctr=[2.7, 0.0], bot=[1.1, -0.0] |
| 71 | `D_V11_F11_XY` | D_V11_F11_XY | **必选** | `head` | `Warp42` | `4x6` | `[1172.0, 605.0, 1317.0, 769.0]` (`145.0×164.0`) | `ParamAngleX`(7), `ParamAngleY`(7) | — | `ParamAngleY=-30`: max=12.7px (5.8%), ctr=[0.2, 11.9], bot=[0.2, 11.5] |
| 72 | `D_V11_F11_Phys` | D_V11_F11_Phys | **必选** | `head` | `D_V11_F11_XY` | `4x6` | `[1172.0, 605.0, 1317.0, 769.0]` (`145.0×164.0`) | `ParamHairSide`(3) | `ParamHairSideX1`, `ParamHairSideX2`, `ParamHairSideX3`, `ParamHairSideY1`, `ParamHairSideY2`, `ParamHairSideY3`, `ParamHairSideZ` | `ParamHairSideX1=-1`: max=26.8px (12.2%), ctr=[-13.3, -1.2], bot=[-24.7, -3.9] |
| 73 | `D_V11_F12_XY` | D_V11_F12_XY | **必选** | `head` | `Warp42` | `4x6` | `[906.0, 588.0, 1039.0, 749.0]` (`133.0×161.0`) | `ParamAngleX`(7), `ParamAngleY`(7) | — | `ParamAngleY=-30`: max=12.8px (6.1%), ctr=[-0.2, 11.9], bot=[-0.2, 11.2] |
| 74 | `D_V11_F12_Phys` | D_V11_F12_Phys | **必选** | `head` | `D_V11_F12_XY` | `4x6` | `[906.0, 588.0, 1039.0, 749.0]` (`133.0×161.0`) | `ParamHairSide`(3) | `ParamHairSideX1`, `ParamHairSideX2`, `ParamHairSideX3`, `ParamHairSideY1`, `ParamHairSideY2`, `ParamHairSideY3`, `ParamHairSideZ` | `ParamHairSideX1=-1`: max=26.8px (12.8%), ctr=[-13.3, -1.2], bot=[-24.7, -3.9] |
| 75 | `D_V11_ScalpArch_XY` | D_V11_ScalpArch_XY | **必选** | `head` | `Warp42` | `8x6` | `[858.0, 266.0, 1359.0, 576.0]` (`501.0×310.0`) | `ParamAngleX`(7), `ParamAngleY`(7) | — | `ParamAngleY=-30`: max=14.1px (2.4%), ctr=[0.0, -4.5], bot=[0.0, 0.0] |

### C.4 04 侧发防穿帮与包脸厚度（`04_sidehair`，27 个 Warp）

| # | ID | 语义名 | 级别 | 锚框 | 父节点 | `col×row` | 星猫包络 `[x0, y0, x1, y1]` (`W×H`) | 绑定网格参数 | 独立 MorphTarget | 实测峰值形变样本 |
|---:|---|---|---|---|---|---|---|---|---|---|
| 76 | `D_FaceCut_SideHair` | D_FaceCut_SideHair | **必选** | `head` | `Warp59` | `4x4` | `[929.5, 333.8, 1292.5, 821.6]` (`363.0×487.8`) | `ParamAngleX`(3), `ParamAngleY`(3) | — | `ParamAngleX=-30`: max=34.2px (5.6%), ctr=[-27.4, 2.7], bot=[-27.4, 5.5] |
| 77 | `D_V11_M101_XY` | D_V11_M101_XY | **必选** | `head` | `Warp42` | `4x8` | `[1185.0, 415.0, 1318.0, 738.0]` (`133.0×323.0`) | `ParamAngleX`(7), `ParamAngleY`(7) | — | `ParamAngleX=30`: max=23.2px (6.6%), ctr=[14.5, 0.1], bot=[12.5, 0.2] |
| 78 | `D_V11_M101_Phys` | D_V11_M101_Phys | **必选** | `head` | `D_V11_M101_XY` | `4x8` | `[1185.0, 415.0, 1318.0, 738.0]` (`133.0×323.0`) | `ParamHairSide`(3) | `ParamHairSideX1`, `ParamHairSideX2`, `ParamHairSideX3`, `ParamHairSideY1`, `ParamHairSideY2`, `ParamHairSideY3`, `ParamHairSideZ` | `ParamHairSide=-1`: max=26.5px (7.6%), ctr=[-13.0, -2.6], bot=[-26.0, -5.2] |
| 79 | `D_V11_M102_XY` | D_V11_M102_XY | **必选** | `head` | `Warp42` | `4x8` | `[1172.0, 369.0, 1349.0, 792.0]` (`177.0×423.0`) | `ParamAngleX`(7), `ParamAngleY`(7) | — | `ParamAngleX=30`: max=11.5px (2.5%), ctr=[5.9, 0.0], bot=[4.6, 0.1] |
| 80 | `D_V11_M102_Phys` | D_V11_M102_Phys | **必选** | `head` | `D_V11_M102_XY` | `4x8` | `[1172.0, 369.0, 1349.0, 792.0]` (`177.0×423.0`) | `ParamHairSide`(3) | `ParamHairSideX1`, `ParamHairSideX2`, `ParamHairSideX3`, `ParamHairSideY1`, `ParamHairSideY2`, `ParamHairSideY3`, `ParamHairSideZ` | `ParamHairSide=-1`: max=24.5px (5.3%), ctr=[-12.0, -2.4], bot=[-24.0, -4.8] |
| 81 | `D_V11_M103_XY` | D_V11_M103_XY | **必选** | `head` | `Warp42` | `4x8` | `[899.0, 389.0, 1023.0, 721.0]` (`124.0×332.0`) | `ParamAngleX`(7), `ParamAngleY`(7) | — | `ParamAngleX=-30`: max=24.9px (7.0%), ctr=[-14.2, 0.1], bot=[-13.4, 0.2] |
| 82 | `D_V11_M103_Phys` | D_V11_M103_Phys | **必选** | `head` | `D_V11_M103_XY` | `4x8` | `[899.0, 389.0, 1023.0, 721.0]` (`124.0×332.0`) | `ParamHairSide`(3) | `ParamHairSideX1`, `ParamHairSideX2`, `ParamHairSideX3`, `ParamHairSideY1`, `ParamHairSideY2`, `ParamHairSideY3`, `ParamHairSideZ` | `ParamHairSide=-1`: max=26.5px (7.5%), ctr=[-13.0, -2.6], bot=[-26.0, -5.2] |
| 83 | `D_V11_M104_XY` | D_V11_M104_XY | **必选** | `head` | `Warp42` | `4x8` | `[849.0, 327.0, 977.0, 776.0]` (`128.0×449.0`) | `ParamAngleX`(7), `ParamAngleY`(7) | — | `ParamAngleX=-30`: max=12.1px (2.6%), ctr=[-6.5, 0.1], bot=[-6.8, 0.2] |
| 84 | `D_V11_M104_Phys` | D_V11_M104_Phys | **必选** | `head` | `D_V11_M104_XY` | `4x8` | `[849.0, 327.0, 977.0, 776.0]` (`128.0×449.0`) | `ParamHairSide`(3) | `ParamHairSideX1`, `ParamHairSideX2`, `ParamHairSideX3`, `ParamHairSideY1`, `ParamHairSideY2`, `ParamHairSideY3`, `ParamHairSideZ` | `ParamHairSide=-1`: max=24.5px (5.2%), ctr=[-12.0, -2.4], bot=[-24.0, -4.8] |
| 85 | `D_V11_M105_XY` | D_V11_M105_XY | **必选** | `head` | `Warp42` | `4x8` | `[1215.0, 311.0, 1424.0, 772.0]` (`209.0×461.0`) | `ParamAngleX`(7), `ParamAngleY`(7) | — | `ParamAngleX=30`: max=13.8px (2.7%), ctr=[5.6, 0.1], bot=[5.9, 0.2] |
| 86 | `D_V11_M105_Phys` | D_V11_M105_Phys | **必选** | `head` | `D_V11_M105_XY` | `4x8` | `[1215.0, 311.0, 1424.0, 772.0]` (`209.0×461.0`) | `ParamHairSide`(3) | `ParamHairSideX1`, `ParamHairSideX2`, `ParamHairSideX3`, `ParamHairSideY1`, `ParamHairSideY2`, `ParamHairSideY3`, `ParamHairSideZ` | `ParamHairSide=-1`: max=22.4px (4.4%), ctr=[-11.0, -2.2], bot=[-22.0, -4.4] |
| 87 | `D_V11_M106_XY` | D_V11_M106_XY | **必选** | `head` | `Warp42` | `4x8` | `[760.0, 577.0, 882.0, 773.0]` (`122.0×196.0`) | `ParamAngleX`(7), `ParamAngleY`(7) | — | `ParamAngleX=-30`: max=14.7px (6.4%), ctr=[-10.3, 0.1], bot=[-11.6, 0.3] |
| 88 | `D_V11_M106_Phys` | D_V11_M106_Phys | **必选** | `head` | `D_V11_M106_XY` | `4x8` | `[760.0, 577.0, 882.0, 773.0]` (`122.0×196.0`) | `ParamHairSide`(3) | `ParamHairSideX1`, `ParamHairSideX2`, `ParamHairSideX3`, `ParamHairSideY1`, `ParamHairSideY2`, `ParamHairSideY3`, `ParamHairSideZ` | `ParamHairSide=-1`: max=22.4px (9.7%), ctr=[-11.0, -2.2], bot=[-22.0, -4.4] |
| 89 | `D_V11_M108_XY` | D_V11_M108_XY | **必选** | `head` | `Warp42` | `4x8` | `[1129.0, 267.0, 1382.0, 792.0]` (`253.0×525.0`) | `ParamAngleX`(7), `ParamAngleY`(7) | — | `ParamAngleX=30`: max=11.7px (2.0%), ctr=[1.5, 0.1], bot=[-1.0, 0.1] |
| 90 | `D_V11_M108_Phys` | D_V11_M108_Phys | **必选** | `head` | `D_V11_M108_XY` | `4x8` | `[1129.0, 267.0, 1382.0, 792.0]` (`253.0×525.0`) | `ParamHairSide`(3) | `ParamHairSideX1`, `ParamHairSideX2`, `ParamHairSideX3`, `ParamHairSideY1`, `ParamHairSideY2`, `ParamHairSideY3`, `ParamHairSideZ` | `ParamHairSide=-1`: max=22.4px (3.8%), ctr=[-11.0, -2.2], bot=[-22.0, -4.4] |
| 91 | `D_V11_M109_XY` | D_V11_M109_XY | **必选** | `head` | `Warp42` | `4x8` | `[793.0, 266.0, 1095.0, 793.0]` (`302.0×527.0`) | `ParamAngleX`(7), `ParamAngleY`(7) | — | `ParamAngleX=-30`: max=16.1px (2.6%), ctr=[-4.0, 0.2], bot=[-1.2, 0.1] |
| 92 | `D_V11_M109_Phys` | D_V11_M109_Phys | **必选** | `head` | `D_V11_M109_XY` | `4x8` | `[793.0, 266.0, 1095.0, 793.0]` (`302.0×527.0`) | `ParamHairSide`(3) | `ParamHairSideX1`, `ParamHairSideX2`, `ParamHairSideX3`, `ParamHairSideY1`, `ParamHairSideY2`, `ParamHairSideY3`, `ParamHairSideZ` | `ParamHairSide=-1`: max=22.4px (3.7%), ctr=[-11.0, -2.2], bot=[-22.0, -4.4] |
| 93 | `D_V11_M111_XY` | D_V11_M111_XY | **必选** | `head` | `Warp42` | `4x8` | `[794.0, 346.0, 983.0, 720.0]` (`189.0×374.0`) | `ParamAngleX`(7), `ParamAngleY`(7) | — | `ParamAngleX=-30`: max=17.4px (4.2%), ctr=[9.5, -0.0], bot=[11.4, -0.1] |
| 94 | `D_V11_M111_Phys` | D_V11_M111_Phys | **必选** | `head` | `D_V11_M111_XY` | `4x8` | `[794.0, 346.0, 983.0, 720.0]` (`189.0×374.0`) | `ParamHairSide`(3) | `ParamHairSideX1`, `ParamHairSideX2`, `ParamHairSideX3`, `ParamHairSideY1`, `ParamHairSideY2`, `ParamHairSideY3`, `ParamHairSideZ` | `ParamHairSide=-1`: max=16.3px (3.9%), ctr=[-8.0, -1.6], bot=[-16.0, -3.2] |
| 95 | `D_V11_MidLo_L_XY` | D_V11_MidLo_L_XY | 可选:`hair_length!=short_lower` | `head` | `Warp24` | `6x10` | `[646.0, 535.0, 1083.0, 1502.0]` (`437.0×967.0`) | `ParamAngleX`(7), `ParamAngleY`(7) | — | `ParamAngleX=30`: max=138.4px (13.0%), ctr=[94.9, -0.4], bot=[62.3, 1.7] |
| 96 | `D_V11_MidLo_R_XY` | D_V11_MidLo_R_XY | 可选:`hair_length!=short_lower` | `head` | `Warp24` | `6x10` | `[1139.0, 535.0, 1577.0, 1506.0]` (`438.0×971.0`) | `ParamAngleX`(7), `ParamAngleY`(7) | — | `ParamAngleX=-30`: max=139.0px (13.0%), ctr=[-95.3, -0.4], bot=[-62.4, 1.8] |
| 97 | `D_V11_M202_Wave` | D_V11_M202_Wave | 可选:`hair_length!=short_lower` | `head` | `D_V11_MidLo_L_XY` | `4x10` | `[796.0, 621.0, 1014.0, 1490.0]` (`218.0×869.0`) | `ParamHairSide`(3) | `ParamHairSideX1`, `ParamHairSideX2`, `ParamHairSideX3`, `ParamHairSideY1`, `ParamHairSideY2`, `ParamHairSideY3`, `ParamHairSideZ` | `ParamHairSideZ=-1`: max=30.3px (3.4%), ctr=[-15.0, -2.1], bot=[-30.0, -4.2] |
| 98 | `D_V11_M207_Wave` | D_V11_M207_Wave | 可选:`hair_length!=short_lower` | `head` | `D_V11_MidLo_R_XY` | `4x10` | `[1208.0, 620.0, 1426.0, 1494.0]` (`218.0×874.0`) | `ParamHairSide`(3) | `ParamHairSideX1`, `ParamHairSideX2`, `ParamHairSideX3`, `ParamHairSideY1`, `ParamHairSideY2`, `ParamHairSideY3`, `ParamHairSideZ` | `ParamHairSideZ=-1`: max=30.3px (3.4%), ctr=[-15.0, -2.1], bot=[-30.0, -4.2] |
| 99 | `D_V11_SideWall_L_XY` | D_V11_SideWall_L_XY | 可选:`has_side_hair_walls` | `head` | `Warp24` | `6x14` | `[786.8, 332.0, 1038.8, 1500.0]` (`252.0×1168.0`) | `ParamAngleX`(7), `ParamAngleY`(7) | — | `ParamAngleX=-30`: max=230.4px (19.3%), ctr=[86.9, 0.5], bot=[116.4, -1.7] |
| 100 | `D_V11_SideWall_L_Phys` | D_V11_SideWall_L_Phys | 可选:`has_side_hair_walls` | `head` | `D_V11_SideWall_L_XY` | `4x8` | `[786.8, 332.0, 1038.8, 1500.0]` (`252.0×1168.0`) | `ParamHairSide`(3) | `ParamHairSideX1`, `ParamHairSideX2`, `ParamHairSideX3`, `ParamHairSideY1`, `ParamHairSideY2`, `ParamHairSideY3`, `ParamHairSideZ` | `ParamHairSideX3=-1`: max=9.4px (0.8%), ctr=[-4.4, -0.9], bot=[-9.2, -1.8] |
| 101 | `D_V11_SideWall_R_XY` | D_V11_SideWall_R_XY | 可选:`has_side_hair_walls` | `head` | `Warp24` | `6x14` | `[1180.0, 332.0, 1432.0, 1500.0]` (`252.0×1168.0`) | `ParamAngleX`(7), `ParamAngleY`(7) | — | `ParamAngleX=30`: max=230.4px (19.3%), ctr=[-86.9, 0.5], bot=[-116.4, -1.7] |
| 102 | `D_V11_SideWall_R_Phys` | D_V11_SideWall_R_Phys | 可选:`has_side_hair_walls` | `head` | `D_V11_SideWall_R_XY` | `4x8` | `[1180.0, 332.0, 1432.0, 1500.0]` (`252.0×1168.0`) | `ParamHairSide`(3) | `ParamHairSideX1`, `ParamHairSideX2`, `ParamHairSideX3`, `ParamHairSideY1`, `ParamHairSideY2`, `ParamHairSideY3`, `ParamHairSideZ` | `ParamHairSideX3=-1`: max=9.4px (0.8%), ctr=[-4.4, -0.9], bot=[-9.2, -1.8] |

### C.5 05 后发与后脑勺防穿帮（`05_backhair`，20 个 Warp）

| # | ID | 语义名 | 级别 | 锚框 | 父节点 | `col×row` | 星猫包络 `[x0, y0, x1, y1]` (`W×H`) | 绑定网格参数 | 独立 MorphTarget | 实测峰值形变样本 |
|---:|---|---|---|---|---|---|---|---|---|---|
| 103 | `Warp72` | D_HairBack_Gravity_V2 | **必选** | `hair_back` | `D_Head_Z` | `3x4` | `[-260.0, -40.0, 2420.0, 2520.0]` (`2680.0×2560.0`) | `ParamAngleZ`(3), `ParamBodyAngleZ`(3) | — | `ParamAngleZ=-30`: max=726.1px (19.6%), ctr=[-269.6, 146.0], bot=[-597.0, -97.2] |
| 104 | `D_V11_BG9_R_XY` | D_V11_BG9_R_XY | 可选:`hair_length!=short_lower` | `hair_back` | `Warp72` | `8x12` | `[1321.0, 524.0, 2074.0, 2243.0]` (`753.0×1719.0`) | `ParamAngleX`(7), `ParamAngleY`(7) | — | `ParamAngleX=30`: max=181.3px (9.7%), ctr=[-101.9, 0.0], bot=[-80.9, 0.0] |
| 105 | `D_V11_BG9_L_XY` | D_V11_BG9_L_XY | 可选:`hair_length!=short_lower` | `hair_back` | `Warp72` | `8x12` | `[54.0, 524.0, 915.0, 2254.0]` (`861.0×1730.0`) | `ParamAngleX`(7), `ParamAngleY`(7) | — | `ParamAngleX=-30`: max=181.3px (9.4%), ctr=[101.9, 0.0], bot=[82.2, 0.0] |
| 106 | `D_V11_BG9_R_Top_Wave` | D_V11_BG9_R_Top_Wave | 可选:`hair_length!=short_lower` | `hair_back` | `D_V11_BG9_R_XY` | `4x12` | `[1329.0, 532.0, 2035.0, 2149.0]` (`706.0×1617.0`) | `ParamHairBack`(3) | `ParamHairBackX1`, `ParamHairBackX2`, `ParamHairBackX3`, `ParamHairBackX4`, `ParamHairBackY1`, `ParamHairBackY2`, `ParamHairBackY3`, `ParamHairBackY4`, `ParamHairSideZ` | `ParamHairBack=-1`: max=53.0px (3.0%), ctr=[-26.0, -5.2], bot=[-52.0, -10.4] |
| 107 | `D_V11_BG9_R_Fly_Wave` | D_V11_BG9_R_Fly_Wave | 可选:`hair_length!=short_lower` | `hair_back` | `D_V11_BG9_R_XY` | `4x12` | `[1353.0, 586.0, 2066.0, 1893.0]` (`713.0×1307.0`) | `ParamHairBack`(3) | `ParamHairBackX1`, `ParamHairBackX2`, `ParamHairBackX3`, `ParamHairBackX4`, `ParamHairBackY1`, `ParamHairBackY2`, `ParamHairBackY3`, `ParamHairBackY4`, `ParamHairSideZ` | `ParamHairBack=-1`: max=69.3px (4.7%), ctr=[-34.0, -6.8], bot=[-68.0, -13.6] |
| 108 | `D_V11_BG9_R_Wing_Wave` | D_V11_BG9_R_Wing_Wave | 可选:`hair_length!=short_lower` | `hair_back` | `D_V11_BG9_R_XY` | `4x12` | `[1415.0, 1158.0, 1977.0, 2235.0]` (`562.0×1077.0`) | `ParamHairBack`(3) | `ParamHairBackX1`, `ParamHairBackX2`, `ParamHairBackX3`, `ParamHairBackX4`, `ParamHairBackY1`, `ParamHairBackY2`, `ParamHairBackY3`, `ParamHairBackY4`, `ParamHairSideZ` | `ParamHairBack=-1`: max=59.1px (4.9%), ctr=[-29.0, -5.8], bot=[-58.0, -11.6] |
| 109 | `D_V11_BG9_L_Top_Wave` | D_V11_BG9_L_Top_Wave | 可选:`hair_length!=short_lower` | `hair_back` | `D_V11_BG9_L_XY` | `4x12` | `[153.0, 549.0, 907.0, 2161.0]` (`754.0×1612.0`) | `ParamHairBack`(3) | `ParamHairBackX1`, `ParamHairBackX2`, `ParamHairBackX3`, `ParamHairBackX4`, `ParamHairBackY1`, `ParamHairBackY2`, `ParamHairBackY3`, `ParamHairBackY4`, `ParamHairSideZ` | `ParamHairBack=-1`: max=53.0px (3.0%), ctr=[-26.0, -5.2], bot=[-52.0, -10.4] |
| 110 | `D_V11_BG9_L_Fly_Wave` | D_V11_BG9_L_Fly_Wave | 可选:`hair_length!=short_lower` | `hair_back` | `D_V11_BG9_L_XY` | `4x12` | `[62.0, 532.0, 887.0, 1957.0]` (`825.0×1425.0`) | `ParamHairBack`(3) | `ParamHairBackX1`, `ParamHairBackX2`, `ParamHairBackX3`, `ParamHairBackX4`, `ParamHairBackY1`, `ParamHairBackY2`, `ParamHairBackY3`, `ParamHairBackY4`, `ParamHairSideZ` | `ParamHairBack=-1`: max=69.3px (4.2%), ctr=[-34.0, -6.8], bot=[-68.0, -13.6] |
| 111 | `D_V11_BG9_L_Wing_Wave` | D_V11_BG9_L_Wing_Wave | 可选:`hair_length!=short_lower` | `hair_back` | `D_V11_BG9_L_XY` | `4x12` | `[170.0, 1122.0, 752.0, 2246.0]` (`582.0×1124.0`) | `ParamHairBack`(3) | `ParamHairBackX1`, `ParamHairBackX2`, `ParamHairBackX3`, `ParamHairBackX4`, `ParamHairBackY1`, `ParamHairBackY2`, `ParamHairBackY3`, `ParamHairBackY4`, `ParamHairSideZ` | `ParamHairBack=-1`: max=59.1px (4.7%), ctr=[-29.0, -5.8], bot=[-58.0, -11.6] |
| 112 | `D_V11_BG10_R_XY` | D_V11_BG10_R_XY | 可选:`hair_length!=short_lower` | `hair_back` | `Warp72` | `8x12` | `[1165.0, 405.0, 1930.0, 2330.0]` (`765.0×1925.0`) | `ParamAngleX`(7), `ParamAngleY`(7) | — | `ParamAngleX=30`: max=178.8px (8.6%), ctr=[-90.1, 0.0], bot=[-72.7, 0.0] |
| 113 | `D_V11_BG10_L_XY` | D_V11_BG10_L_XY | 可选:`hair_length!=short_lower` | `hair_back` | `Warp72` | `8x12` | `[221.0, 394.0, 988.0, 2313.0]` (`767.0×1919.0`) | `ParamAngleX`(7), `ParamAngleY`(7) | — | `ParamAngleX=-30`: max=178.8px (8.7%), ctr=[94.1, 0.0], bot=[75.9, 0.0] |
| 114 | `D_V11_BG10_R_Rib_Wave` | D_V11_BG10_R_Rib_Wave | 可选:`hair_length!=short_lower` | `hair_back` | `D_V11_BG10_R_XY` | `4x12` | `[1267.0, 413.0, 1922.0, 2235.0]` (`655.0×1822.0`) | `ParamHairBack`(3) | `ParamHairBackX1`, `ParamHairBackX2`, `ParamHairBackX3`, `ParamHairBackX4`, `ParamHairBackY1`, `ParamHairBackY2`, `ParamHairBackY3`, `ParamHairBackY4`, `ParamHairSideZ` | `ParamHairBack=-1`: max=75.5px (3.9%), ctr=[-37.0, -7.4], bot=[-74.0, -14.8] |
| 115 | `D_V11_BG10_R_Main_Wave` | D_V11_BG10_R_Main_Wave | 可选:`hair_length!=short_lower` | `hair_back` | `D_V11_BG10_R_XY` | `4x12` | `[1173.0, 747.0, 1686.0, 2322.0]` (`513.0×1575.0`) | `ParamHairBack`(3) | `ParamHairBackX1`, `ParamHairBackX2`, `ParamHairBackX3`, `ParamHairBackX4`, `ParamHairBackY1`, `ParamHairBackY2`, `ParamHairBackY3`, `ParamHairBackY4`, `ParamHairSideZ` | `ParamHairBack=-1`: max=65.3px (3.9%), ctr=[-32.0, -6.4], bot=[-64.0, -12.8] |
| 116 | `D_V11_BG10_L_Rib_Wave` | D_V11_BG10_L_Rib_Wave | 可选:`hair_length!=short_lower` | `hair_back` | `D_V11_BG10_L_XY` | `4x12` | `[229.0, 402.0, 961.0, 2246.0]` (`732.0×1844.0`) | `ParamHairBack`(3) | `ParamHairBackX1`, `ParamHairBackX2`, `ParamHairBackX3`, `ParamHairBackX4`, `ParamHairBackY1`, `ParamHairBackY2`, `ParamHairBackY3`, `ParamHairBackY4`, `ParamHairSideZ` | `ParamHairBack=-1`: max=75.5px (3.8%), ctr=[-37.0, -7.4], bot=[-74.0, -14.8] |
| 117 | `D_V11_BG10_L_Main_Wave` | D_V11_BG10_L_Main_Wave | 可选:`hair_length!=short_lower` | `hair_back` | `D_V11_BG10_L_XY` | `4x12` | `[501.0, 751.0, 980.0, 2305.0]` (`479.0×1554.0`) | `ParamHairBack`(3) | `ParamHairBackX1`, `ParamHairBackX2`, `ParamHairBackX3`, `ParamHairBackX4`, `ParamHairBackY1`, `ParamHairBackY2`, `ParamHairBackY3`, `ParamHairBackY4`, `ParamHairSideZ` | `ParamHairBack=-1`: max=65.3px (4.0%), ctr=[-32.0, -6.4], bot=[-64.0, -12.8] |
| 118 | `D_V11_BG11_L_XY` | D_V11_BG11_L_XY | **必选** | `hair_back` | `Warp72` | `8x12` | `[584.0, 244.0, 1189.0, 2415.0]` (`605.0×2171.0`) | `ParamAngleX`(7), `ParamAngleY`(7) | — | `ParamAngleX=-30`: max=142.2px (6.3%), ctr=[74.0, 0.0], bot=[53.7, 0.0] |
| 119 | `D_V11_BG11_R_XY` | D_V11_BG11_R_XY | **必选** | `hair_back` | `Warp72` | `8x12` | `[951.0, 241.0, 1521.0, 2392.0]` (`570.0×2151.0`) | `ParamAngleX`(7), `ParamAngleY`(7) | — | `ParamAngleX=30`: max=142.4px (6.4%), ctr=[-69.4, 0.0], bot=[-49.4, 0.0] |
| 120 | `D_V11_BG11_L_Wave` | D_V11_BG11_L_Wave | **必选** | `hair_back` | `D_V11_BG11_L_XY` | `4x12` | `[584.0, 244.0, 1189.0, 2415.0]` (`605.0×2171.0`) | `ParamHairBack`(3) | `ParamHairBackX1`, `ParamHairBackX2`, `ParamHairBackX3`, `ParamHairBackX4`, `ParamHairBackY1`, `ParamHairBackY2`, `ParamHairBackY3`, `ParamHairBackY4` | `ParamHairBack=-1`: max=59.1px (2.6%), ctr=[-29.0, -5.8], bot=[-58.0, -11.6] |
| 121 | `D_V11_BG11_R_Wave` | D_V11_BG11_R_Wave | **必选** | `hair_back` | `D_V11_BG11_R_XY` | `4x12` | `[951.0, 241.0, 1521.0, 2392.0]` (`570.0×2151.0`) | `ParamHairBack`(3) | `ParamHairBackX1`, `ParamHairBackX2`, `ParamHairBackX3`, `ParamHairBackX4`, `ParamHairBackY1`, `ParamHairBackY2`, `ParamHairBackY3`, `ParamHairBackY4` | `ParamHairBack=-1`: max=59.1px (2.7%), ctr=[-29.0, -5.8], bot=[-58.0, -11.6] |
| 122 | `D_V11_Occiput_Ball_XY` | D_V11_Occiput_Ball_XY | **必选** | `hair_back` | `Warp72` | `8x8` | `[817.0, 241.0, 1401.0, 871.0]` (`584.0×630.0`) | `ParamAngleX`(7), `ParamAngleY`(7) | — | `ParamAngleX=-30`: max=97.0px (11.3%), ctr=[23.7, 3.6], bot=[13.2, 0.0] |

### C.6 06 胸腹胯三段躯干 XYZ（`06_torso`，7 个 Warp）

| # | ID | 语义名 | 级别 | 锚框 | 父节点 | `col×row` | 星猫包络 `[x0, y0, x1, y1]` (`W×H`) | 绑定网格参数 | 独立 MorphTarget | 实测峰值形变样本 |
|---:|---|---|---|---|---|---|---|---|---|---|
| 123 | `Warp12` | D_Torso_XY | **必选** | `torso` | `D_Torso_Z` | `8x12` | `[675.0, 680.0, 1525.0, 1880.0]` (`850.0×1200.0`) | `ParamChestZ`(7), `ParamBodyLean`(3) | `ParamHipX2`, `ParamLeanY`, `ParamShoulderY`, `ParamShoulderZ` | `ParamChestZ=-10`: max=149.2px (10.1%), ctr=[13.9, 39.6], bot=[-7.5, -32.2] |
| 124 | `D_V22_Torso_Yaw` | D_V22_Torso_Yaw | **必选** | `torso` | `Warp12` | `6x8` | `[675.0, 680.0, 1525.0, 1880.0]` (`850.0×1200.0`) | `ParamChestX`(3), `ParamChestY`(3), `ParamPelvisX`(3) | — | `ParamChestX=-10`: max=66.0px (4.5%), ctr=[0.0, 0.0], bot=[0.0, 0.0] |
| 125 | `D_V26_ChestShadow_Wrap` | D_V26_胸腔3D圆柱阴影容器 | **必选** | `torso` | `D_Torso_Z` | `2x2` | `[620.0, 880.0, 1580.0, 1780.0]` (`960.0×900.0`) | — | — | 静态/纯容器 |
| 126 | `D_V25_ShortsFront_3D` | D_V26_前片短裤3D曲面(10x10) | **必选** | `pelvis` | `D_V22_Torso_Yaw` | `10x10` | `[692.0, 1472.0, 1508.0, 1880.0]` (`816.0×408.0`) | `ParamPelvisX`(3) | — | `ParamPelvisX=-10`: max=18.2px (2.0%), ctr=[0.0, 0.2], bot=[-6.9, 0.6] |
| 127 | `D_V26_Buttock_L_3D` | D_V26_左后臀反相视差(6x6) | **必选** | `pelvis` | `D_V22_Torso_Yaw` | `6x6` | `[692.0, 1472.0, 1508.0, 1880.0]` (`816.0×408.0`) | `ParamPelvisX`(3) | — | `ParamPelvisX=-10`: max=66.8px (7.3%), ctr=[34.0, -10.5], bot=[42.1, -12.7] |
| 128 | `D_V26_Buttock_R_3D` | D_V26_右后臀反相视差(6x6) | **必选** | `pelvis` | `D_V22_Torso_Yaw` | `6x6` | `[692.0, 1472.0, 1508.0, 1880.0]` (`816.0×408.0`) | `ParamPelvisX`(3) | — | `ParamPelvisX=10`: max=66.8px (7.3%), ctr=[-34.0, -10.5], bot=[-42.1, -12.7] |
| 129 | `D_V25_PelvisShadow_Wrap` | D_V25_骨盆3D圆柱阴影容器 | **必选** | `pelvis` | `D_Pelvis_Move` | `2x2` | `[720.0, 1520.0, 1480.0, 2720.0]` (`760.0×1200.0`) | — | — | 静态/纯容器 |

### C.7 07 腿部防穿帮与锚地锁死（`07_legs`，6 个 Warp）

| # | ID | 语义名 | 级别 | 锚框 | 父节点 | `col×row` | 星猫包络 `[x0, y0, x1, y1]` (`W×H`) | 绑定网格参数 | 独立 MorphTarget | 实测峰值形变样本 |
|---:|---|---|---|---|---|---|---|---|---|---|
| 130 | `Warp` | D_Foot_L_Pin | **必选** | `foot_l` | `D_Body_Root` | `2x2` | `[720.0, 3255.0, 1090.0, 3750.0]` (`370.0×495.0`) | — | `ParamLegTuck` | `ParamLegTuck=1`: max=10.0px (1.6%), ctr=[10.0, 0.0], bot=[10.0, 0.0] |
| 131 | `Warp2` | D_Foot_R_Pin | **必选** | `foot_r` | `D_Body_Root` | `2x2` | `[1230.0, 3245.0, 1620.0, 3750.0]` (`390.0×505.0`) | — | `ParamLegTuck` | `ParamLegTuck=-1`: max=10.0px (1.6%), ctr=[-10.0, 0.0], bot=[-10.0, 0.0] |
| 132 | `D_V25_Leg_L_Outer` | D_V25_左腿外曲面(6x16_锁胯) | **必选** | `leg_l` | `D_Body_Root` | `6x16` | `[704.5, 1642.4, 1164.5, 3726.7]` (`460.0×2084.3`) | `ParamPelvisZ`(7), `ParamPelvisY`(3) | `ParamHipZ2`, `ParamLegTuck`, `ParamLegZ` | `ParamPelvisY=-10`: max=115.0px (5.4%), ctr=[6.4, 57.5], bot=[0.0, 0.0] |
| 133 | `D_V25_Leg_L_Inner` | D_V25_左腿内曲面(6x24_转向) | **必选** | `leg_l` | `D_V25_Leg_L_Outer` | `6x24` | `[704.5, 1642.4, 1164.5, 3726.7]` (`460.0×2084.3`) | `ParamPelvisX`(3), `ParamBodyLean`(3) | — | `ParamPelvisX=10`: max=47.2px (2.2%), ctr=[21.8, 3.3], bot=[0.0, 0.0] |
| 134 | `D_V25_Leg_R_Outer` | D_V25_右腿外曲面(6x16_锁胯) | **必选** | `leg_r` | `D_Body_Root` | `6x16` | `[1058.3, 1650.0, 1600.0, 3726.7]` (`541.7×2076.7`) | `ParamPelvisZ`(7), `ParamPelvisY`(3) | `ParamHipZ2`, `ParamLegTuck`, `ParamLegZ` | `ParamPelvisZ=10`: max=122.5px (5.7%), ctr=[37.9, 14.1], bot=[0.0, 0.0] |
| 135 | `D_V25_Leg_R_Inner` | D_V25_右腿内曲面(6x24_转向) | **必选** | `leg_r` | `D_V25_Leg_R_Outer` | `6x24` | `[1058.3, 1650.0, 1600.0, 3726.7]` (`541.7×2076.7`) | `ParamPelvisX`(3), `ParamBodyLean`(3) | — | `ParamBodyLean=10`: max=49.5px (2.3%), ctr=[0.0, 19.7], bot=[0.0, 0.0] |

### C.8 08 双臂肩肘腕三段骨架（`08_arms`，1 个 Warp）

| # | ID | 语义名 | 级别 | 锚框 | 父节点 | `col×row` | 星猫包络 `[x0, y0, x1, y1]` (`W×H`) | 绑定网格参数 | 独立 MorphTarget | 实测峰值形变样本 |
|---:|---|---|---|---|---|---|---|---|---|---|
| 136 | `D_V29_Torso_ShoulderFlex` | D_V29_躯干肩峰随臂变形(14x10) | **必选** | `arm_r` | `D_V22_Torso_Yaw` | `14x10` | `[747.2, 824.0, 1456.5, 1885.9]` (`709.3×1061.9`) | — | `ParamArmL`, `ParamArmR`, `ParamArmZL`, `ParamArmZR`, `ParamChestZ2` | `ParamArmL=1`: max=49.5px (3.9%), ctr=[-5.4, -8.6], bot=[0.0, 0.0] |

### C.9 10D 燕尾 / 腰链 / 后腰飘带挂饰（`10_garments_accessories`，12 个 Warp）

| # | ID | 语义名 | 级别 | 锚框 | 父节点 | `col×row` | 星猫包络 `[x0, y0, x1, y1]` (`W×H`) | 绑定网格参数 | 独立 MorphTarget | 实测峰值形变样本 |
|---:|---|---|---|---|---|---|---|---|---|---|
| 137 | `D_HairOrnament_Chain` | D_HairOrnament_Chain | 可选:`has_hair_ornament` | `skirt` | `Warp66` | `4x6` | `[1248.0, 358.0, 1468.0, 814.0]` (`220.0×456.0`) | — | `ParamOrnamentChain1`, `ParamOrnamentChain2` | `ParamOrnamentChain1=-1`: max=24.3px (4.8%), ctr=[-12.0, -1.9], bot=[-24.0, -3.8] |
| 138 | `D_V28_Coattail_L` | D_V28_左裙燕尾反相S浪(6x12) | 可选:`has_back_ribbons` | `skirt` | `D_V31_Skirt_BellyYaw` | `6x12` | `[365.0, 1502.0, 1094.6, 2602.3]` (`729.6×1100.3`) | `ParamPelvisX`(3), `ParamPelvisZ`(3), `ParamPelvisY`(3) | `ParamCoattailL1`, `ParamCoattailL2`, `ParamCoattailL3`, `ParamLeanY`, `ParamSkirtY2` | `ParamPelvisX=10`: max=150.3px (11.4%), ctr=[-75.1, 2.6], bot=[-121.9, 3.4] |
| 139 | `D_V28_Coattail_R` | D_V28_右裙燕尾反相S浪(6x12) | 可选:`has_back_ribbons` | `skirt` | `D_V31_Skirt_BellyYaw` | `6x12` | `[1153.4, 1559.4, 1825.9, 2604.8]` (`672.5×1045.4`) | `ParamPelvisX`(3), `ParamPelvisZ`(3), `ParamPelvisY`(3) | `ParamCoattailR1`, `ParamCoattailR2`, `ParamCoattailR3`, `ParamLeanY`, `ParamSkirtY2` | `ParamPelvisX=-10`: max=149.6px (12.0%), ctr=[74.8, 2.1], bot=[124.5, 3.2] |
| 140 | `D_V33_Sh_ChainOnSkirt` | V33_Sh_ChainOnSkirt_变形 | 可选:`has_waist_chain` | `skirt` | `D_V31_Skirt_BellyYaw` | `8x10` | `[900.0, 1512.0, 1451.0, 1866.0]` (`551.0×354.0`) | `ParamPelvisX`(3), `ParamPelvisZ`(3), `ParamPelvisY`(3) | `ParamChainX1`, `ParamChainX2`, `ParamChainY` | `ParamPelvisX=-10`: max=71.1px (10.9%), ctr=[-7.1, 2.1], bot=[-33.5, 2.1] |
| 141 | `D_V33_Chain_BigStarR` | V33_Chain_BigStarR_变形 | 可选:`has_waist_chain` | `skirt` | `D_V31_Skirt_BellyYaw` | `4x4` | `[1223.5, 1588.5, 1451.0, 1866.0]` (`227.5×277.5`) | `ParamPelvisX`(3), `ParamPelvisZ`(3), `ParamPelvisY`(3) | `ParamChainX1`, `ParamChainX2`, `ParamChainY` | `ParamChainX2=-1`: max=78.9px (22.0%), ctr=[-35.9, 6.9], bot=[-69.5, 2.8] |
| 142 | `D_V33_Chain_Arc` | V33_Chain_Arc_变形 | 可选:`has_waist_chain` | `skirt` | `D_V31_Skirt_BellyYaw` | `8x6` | `[900.0, 1512.0, 1366.5, 1783.5]` (`466.5×271.5`) | `ParamPelvisX`(3), `ParamPelvisZ`(3), `ParamPelvisY`(3) | `ParamChainX1`, `ParamChainX2`, `ParamChainY` | `ParamPelvisX=-10`: max=79.1px (14.7%), ctr=[-2.9, 2.1], bot=[-38.7, 2.0] |
| 143 | `D_V33_WRibbon_BotStar` | V33_WRibbon_BotStar_变形 | 可选:`has_waist_chain` | `skirt` | `D_V31_Skirt_BellyYaw` | `4x4` | `[597.4, 2231.0, 806.5, 2516.2]` (`209.1×285.2`) | `ParamPelvisX`(3), `ParamPelvisZ`(3), `ParamPelvisY`(3) | `ParamChainX1`, `ParamChainX2`, `ParamChainX3`, `ParamChainY` | `ParamChainX3=1`: max=89.7px (25.4%), ctr=[46.7, -1.1], bot=[83.6, -5.9] |
| 144 | `D_V33_WRibbon_ChainStars` | V33_WRibbon_ChainStars_变形 | 可选:`has_waist_chain` | `skirt` | `D_V31_Skirt_BellyYaw` | `8x12` | `[544.1, 1483.5, 1014.7, 2182.5]` (`470.6×699.0`) | `ParamPelvisX`(3), `ParamPelvisZ`(3), `ParamPelvisY`(3) | `ParamChainX1`, `ParamChainX2`, `ParamChainX3`, `ParamChainY` | `ParamChainX1=-1`: max=85.2px (10.1%), ctr=[-41.8, -7.9], bot=[-78.4, -15.8] |
| 145 | `D_V33_Sh_WRibbonChainOnSash` | V33_Sh_WRibbonChainOnSash_变形 | 可选:`has_waist_chain` | `skirt` | `D_V31_Skirt_BellyYaw` | `8x12` | `[554.2, 1514.3, 980.9, 2193.8]` (`426.7×679.5`) | `ParamPelvisX`(3), `ParamPelvisZ`(3), `ParamPelvisY`(3) | `ParamChainX1`, `ParamChainX2`, `ParamChainX3`, `ParamChainY` | `ParamChainX1=-1`: max=84.8px (10.6%), ctr=[-41.7, -7.9], bot=[-78.5, -15.8] |
| 146 | `D_V33_WRibbon_SashCloth` | V33_WRibbon_SashCloth_变形 | 可选:`has_waist_chain` | `skirt` | `D_V31_Skirt_BellyYaw` | `8x12` | `[523.1, 1515.8, 971.1, 2418.7]` (`448.0×902.9`) | `ParamPelvisX`(3), `ParamPelvisZ`(3), `ParamPelvisY`(3) | `ParamChainX1`, `ParamChainX2`, `ParamChainY`, `ParamSkirtX2` | `ParamChainX1=-1`: max=74.9px (7.4%), ctr=[-36.9, -6.8], bot=[-66.7, -13.5] |
| 147 | `D_V35_BackWaistRibbon_L` | V35_后腰飘带_L | 可选:`has_back_ribbons` | `skirt` | `D_V31_Skirt_BellyYaw` | `4x10` | `[193.4, 1550.4, 792.8, 3034.2]` (`599.4×1483.8`) | `ParamPelvisX`(3), `ParamPelvisZ`(3), `ParamPelvisY`(3) | `ParamBodyLean2`, `ParamSRibbonL1`, `ParamSRibbonL2`, `ParamSRibbonL3` | `ParamSRibbonL2=-1`: max=74.5px (4.7%), ctr=[-37.0, -4.4], bot=[-74.0, -8.9] |
| 148 | `D_V35_BackWaistRibbon_R` | V35_后腰飘带_R | 可选:`has_back_ribbons` | `skirt` | `D_V31_Skirt_BellyYaw` | `4x10` | `[1366.5, 1532.4, 1965.0, 3016.2]` (`598.5×1483.8`) | `ParamPelvisX`(3), `ParamPelvisZ`(3), `ParamPelvisY`(3) | `ParamBodyLean2`, `ParamSRibbonR1`, `ParamSRibbonR2`, `ParamSRibbonR3` | `ParamSRibbonR2=-1`: max=74.5px (4.7%), ctr=[-37.0, -4.4], bot=[-74.0, -8.9] |

### C.10 10B 下装 / 外裙 / 衬裙（`10_garments_lower`，20 个 Warp）

| # | ID | 语义名 | 级别 | 锚框 | 父节点 | `col×row` | 星猫包络 `[x0, y0, x1, y1]` (`W×H`) | 绑定网格参数 | 独立 MorphTarget | 实测峰值形变样本 |
|---:|---|---|---|---|---|---|---|---|---|---|
| 149 | `D_V28_Petticoat_Back` | D_V28_白衬裙后内壁3D反相(10x8) | 可选:`has_petticoat` | `skirt` | `D_V31_Skirt_BellyYaw` | `10x8` | `[503.4, 1462.8, 1702.7, 2200.3]` (`1199.3×737.5`) | `ParamPelvisX`(3), `ParamPelvisZ`(3), `ParamPelvisY`(3) | `ParamLeanY`, `ParamPetticoatX1`, `ParamPetticoatX2`, `ParamPetticoatX3`, `ParamSkirtY1`, `ParamSkirtY2` | `ParamPelvisX=-10`: max=113.1px (8.0%), ctr=[0.0, 3.8], bot=[45.4, -1.9] |
| 150 | `D_V31_Skirt_BellySpine` | D_V31_裙腰贴合小腹脊柱弯曲(12x16) | 可选:`bottom_type in (skirt,dress)` | `skirt` | `D_Pelvis_Move` | `12x16` | `[320.0, 1360.0, 1880.0, 2660.0]` (`1560.0×1300.0`) | `ParamChestZ`(7), `ParamBodyLean`(3) | `ParamHipX2`, `ParamLeanY` | `ParamChestZ=-10`: max=283.2px (13.9%), ctr=[-63.3, -77.8], bot=[0.0, 0.0] |
| 151 | `D_V31_Skirt_BellyYaw` | D_V31_裙腰贴合小腹扭转(12x16) | 可选:`bottom_type in (skirt,dress)` | `skirt` | `D_V31_Skirt_BellySpine` | `12x16` | `[320.0, 1360.0, 1880.0, 2660.0]` (`1560.0×1300.0`) | `ParamChestX`(3), `ParamChestY`(3), `ParamPelvisX`(3) | — | `ParamChestX=-10`: max=63.9px (3.1%), ctr=[0.0, -1.1], bot=[0.0, 0.0] |
| 152 | `D_V33_Skirt_StarC` | V33_Skirt_StarC_变形 | 可选:`bottom_type in (skirt,dress)` | `skirt` | `D_V31_Skirt_BellyYaw` | `4x4` | `[1012.0, 1525.0, 1196.5, 1714.5]` (`184.5×189.5`) | `ParamPelvisX`(3), `ParamPelvisZ`(3), `ParamPelvisY`(3) | — | `ParamPelvisX=-10`: max=73.2px (27.7%), ctr=[-51.0, 2.1], bot=[-51.0, 2.1] |
| 153 | `D_V33_Skirt_StarL` | V33_Skirt_StarL_变形 | 可选:`bottom_type in (skirt,dress)` | `skirt` | `D_V31_Skirt_BellyYaw` | `4x4` | `[859.0, 1479.5, 1018.0, 1657.0]` (`159.0×177.5`) | `ParamPelvisX`(3), `ParamPelvisZ`(3), `ParamPelvisY`(3) | — | `ParamPelvisX=-10`: max=16.1px (6.8%), ctr=[-5.0, 0.0], bot=[-5.0, 0.0] |
| 154 | `D_V33_Skirt_StarR` | V33_Skirt_StarR_变形 | 可选:`bottom_type in (skirt,dress)` | `skirt` | `D_V31_Skirt_BellyYaw` | `4x4` | `[1189.5, 1472.5, 1344.0, 1634.0]` (`154.5×161.5`) | `ParamPelvisX`(3), `ParamPelvisZ`(3), `ParamPelvisY`(3) | — | `ParamPelvisX=10`: max=15.5px (7.0%), ctr=[4.7, 0.0], bot=[4.7, 0.0] |
| 155 | `D_V33_Skirt_WaistYoke` | V33_Skirt_WaistYoke_变形 | 可选:`bottom_type in (skirt,dress)` | `skirt` | `D_V31_Skirt_BellyYaw` | `8x6` | `[816.0, 1437.0, 1384.0, 1705.0]` (`568.0×268.0`) | `ParamPelvisX`(3), `ParamPelvisZ`(3), `ParamPelvisY`(3) | — | `ParamPelvisY=-10`: max=4.0px (0.6%), ctr=[0.0, -2.0], bot=[0.0, -4.0] |
| 156 | `D_V33_Sh_YokeStarsOnApron` | V33_Sh_YokeStarsOnApron_变形 | 可选:`bottom_type in (skirt,dress)` | `skirt` | `D_V31_Skirt_BellyYaw` | `8x6` | `[832.5, 1437.0, 1301.5, 1724.5]` (`469.0×287.5`) | `ParamPelvisX`(3), `ParamPelvisZ`(3), `ParamPelvisY`(3) | — | `ParamPelvisX=-10`: max=45.6px (8.3%), ctr=[-4.0, 1.0], bot=[-17.4, 0.6] |
| 157 | `D_V33_Skirt_FrontApron` | V33_Skirt_FrontApron_变形 | 可选:`bottom_type in (skirt,dress)` | `skirt` | `D_V31_Skirt_BellyYaw` | `8x10` | `[842.0, 1438.0, 1299.0, 2072.0]` (`457.0×634.0`) | `ParamPelvisX`(3), `ParamPelvisZ`(3), `ParamPelvisY`(3) | `ParamSkirtX1`, `ParamSkirtX2`, `ParamSkirtX3`, `ParamSkirtY1`, `ParamSkirtY2`, `ParamSkirtY3` | `ParamSkirtX1=-1`: max=94.3px (12.1%), ctr=[-45.9, -8.3], bot=[-81.9, -16.6] |
| 158 | `D_V33_Skirt_InnerBack` | V33_Skirt_InnerBack_变形 | 可选:`bottom_type in (skirt,dress)` | `skirt` | `D_V31_Skirt_BellyYaw` | `8x10` | `[816.0, 1437.0, 1384.0, 2072.0]` (`568.0×635.0`) | `ParamPelvisX`(3), `ParamPelvisZ`(3), `ParamPelvisY`(3) | `ParamSkirtX1`, `ParamSkirtX2`, `ParamSkirtX3`, `ParamSkirtY1`, `ParamSkirtY2`, `ParamSkirtY3` | `ParamSkirtX1=-1`: max=42.2px (4.9%), ctr=[-20.9, -2.9], bot=[-41.8, -5.8] |
| 159 | `D_V33_Sh_OuterSkirtOnPetti` | V33_Sh_OuterSkirtOnPetti_变形 | 可选:`has_petticoat` | `skirt` | `D_V31_Skirt_BellyYaw` | `10x8` | `[829.5, 1440.5, 1311.0, 2076.0]` (`481.5×635.5`) | `ParamPelvisX`(3), `ParamPelvisZ`(3), `ParamPelvisY`(3) | `ParamSkirtX1`, `ParamSkirtX2`, `ParamSkirtX3`, `ParamSkirtY1`, `ParamSkirtY2`, `ParamSkirtY3` | `ParamSkirtX1=-1`: max=93.7px (11.8%), ctr=[-45.9, -8.3], bot=[-82.1, -16.6] |
| 160 | `D_V33_Petti_UpperTier` | V33_Petti_UpperTier_变形 | 可选:`has_petticoat` | `skirt` | `D_V31_Skirt_BellyYaw` | `10x8` | `[665.0, 1460.0, 1544.5, 1881.5]` (`879.5×421.5`) | `ParamPelvisX`(3), `ParamPelvisZ`(3), `ParamPelvisY`(3) | `ParamPetticoatX1`, `ParamPetticoatX2`, `ParamPetticoatX3`, `ParamSkirtY1`, `ParamSkirtY2` | `ParamPetticoatX1=-1`: max=96.0px (9.8%), ctr=[-41.4, -7.6], bot=[-72.6, -15.1] |
| 161 | `D_V33_Sh_UpperPettiOnLower` | V33_Sh_UpperPettiOnLower_变形 | 可选:`has_petticoat` | `skirt` | `D_V31_Skirt_BellyYaw` | `10x8` | `[663.0, 1465.5, 1546.5, 1898.5]` (`883.5×433.0`) | `ParamPelvisX`(3), `ParamPelvisZ`(3), `ParamPelvisY`(3) | `ParamPetticoatX1`, `ParamPetticoatX2`, `ParamPetticoatX3`, `ParamSkirtY1`, `ParamSkirtY2` | `ParamPetticoatX1=-1`: max=94.1px (9.6%), ctr=[-42.1, -7.6], bot=[-73.1, -15.1] |
| 162 | `D_V33_Petti_LowerTier` | V33_Petti_LowerTier_变形 | 可选:`has_petticoat` | `skirt` | `D_V31_Skirt_BellyYaw` | `10x8` | `[557.0, 1460.5, 1651.0, 2079.0]` (`1094.0×618.5`) | `ParamPelvisX`(3), `ParamPelvisZ`(3), `ParamPelvisY`(3) | `ParamPetticoatX2`, `ParamPetticoatX3`, `ParamSkirtX3`, `ParamSkirtY2`, `ParamSkirtY3` | `ParamPetticoatX2=-1`: max=104.8px (8.3%), ctr=[-43.2, -7.7], bot=[-73.0, -15.4] |
| 163 | `D_V33_Sh_SkirtOnThighL` | V33_Sh_SkirtOnThighL_变形 | 可选:`bottom_type in (skirt,dress)` | `skirt` | `D_V31_Skirt_BellyYaw` | `6x6` | `[840.0, 1740.0, 1110.0, 1969.0]` (`270.0×229.0`) | `ParamPelvisX`(3), `ParamPelvisZ`(3), `ParamPelvisY`(3) | `ParamSkirtX1`, `ParamSkirtX2`, `ParamSkirtY1` | `ParamSkirtX1=-1`: max=50.3px (14.2%), ctr=[-31.2, -5.0], bot=[-47.1, -9.5] |
| 164 | `D_V33_Sh_SkirtOnThighR` | V33_Sh_SkirtOnThighR_变形 | 可选:`bottom_type in (skirt,dress)` | `skirt` | `D_V31_Skirt_BellyYaw` | `6x6` | `[1090.0, 1740.0, 1360.0, 1969.0]` (`270.0×229.0`) | `ParamPelvisX`(3), `ParamPelvisZ`(3), `ParamPelvisY`(3) | `ParamSkirtX1`, `ParamSkirtX2`, `ParamSkirtY1` | `ParamSkirtX1=-1`: max=50.3px (14.2%), ctr=[-31.2, -5.0], bot=[-47.1, -9.5] |
| 165 | `D_V34_Roll_SkirtYoke` | V34_3D滚动_SkirtYoke | 可选:`has_v34_roll_textures` | `skirt` | `D_V33_Skirt_WaistYoke` | `10x6` | `[795.0, 1456.0, 1417.5, 1717.0]` (`622.5×261.0`) | `ParamPelvisX`(5), `ParamBodyLean`(3) | — | `ParamPelvisX=-10`: max=63.9px (9.5%), ctr=[-25.2, 0.0], bot=[-34.4, 1.1] |
| 166 | `D_V34_Roll_SkirtApron` | V34_3D滚动_SkirtApron | 可选:`has_v34_roll_textures` | `skirt` | `D_V33_Skirt_FrontApron` | `10x6` | `[741.5, 1433.5, 1399.0, 2076.0]` (`657.5×642.5`) | `ParamPelvisX`(5), `ParamBodyLean`(3) | — | `ParamPelvisX=-10`: max=84.3px (9.2%), ctr=[-41.5, 0.0], bot=[-54.1, 1.3] |
| 167 | `D_V34_Roll_PettiUpper` | V34_3D滚动_PettiUpper | 可选:`has_v34_roll_textures` | `skirt` | `D_V33_Petti_UpperTier` | `10x6` | `[660.0, 1457.5, 1548.5, 1871.0]` (`888.5×413.5`) | `ParamPelvisX`(5), `ParamBodyLean`(3) | — | `ParamPelvisX=-10`: max=96.7px (9.9%), ctr=[-37.2, 0.0], bot=[-52.9, 1.6] |
| 168 | `D_V34_Roll_PettiLower` | V34_3D滚动_PettiLower | 可选:`has_v34_roll_textures` | `skirt` | `D_V33_Petti_LowerTier` | `10x6` | `[465.0, 1449.0, 1710.5, 2070.0]` (`1245.5×621.0`) | `ParamPelvisX`(5), `ParamBodyLean`(3) | — | `ParamPelvisX=-10`: max=123.9px (8.9%), ctr=[-36.3, 0.0], bot=[-53.8, 1.6] |

### C.11 10C 宽袖 / 袖口装饰与后内壁（`10_garments_sleeves`，16 个 Warp）

| # | ID | 语义名 | 级别 | 锚框 | 父节点 | `col×row` | 星猫包络 `[x0, y0, x1, y1]` (`W×H`) | 绑定网格参数 | 独立 MorphTarget | 实测峰值形变样本 |
|---:|---|---|---|---|---|---|---|---|---|---|
| 169 | `D_V28_Sleeve_L_Back` | D_V28_左宽袖后内壁3D(6x10) | 可选:`sleeve_type==wide` | `arm_l` | `D_Arm_L_Shoulder` | `6x10` | `[220.4, 1000.3, 966.2, 2287.7]` (`745.8×1287.4`) | `ParamChestX`(3), `ParamChestZ`(3), `ParamChestY`(3) | `ParamBodyX2`, `ParamForearmL`, `ParamLSleeveX1`, `ParamLSleeveX2`, `ParamLSleeveX3`, `ParamLSleeveY1`, `ParamLSleeveY2`, `ParamLeanY` | `ParamForearmL=1`: max=191.6px (12.9%), ctr=[-76.1, 22.1], bot=[-164.5, -33.2] |
| 170 | `D_V28_Sleeve_R_Back` | D_V28_右宽袖后内壁3D(6x10) | 可选:`sleeve_type==wide` | `arm_r` | `D_Arm_R_Shoulder` | `6x10` | `[1246.3, 999.4, 1976.6, 2283.7]` (`730.3×1284.3`) | `ParamChestX`(3), `ParamChestZ`(3), `ParamChestY`(3) | `ParamBodyX2`, `ParamForearmR`, `ParamLeanY`, `ParamRSleeveX1`, `ParamRSleeveX2`, `ParamRSleeveX3`, `ParamRSleeveY1`, `ParamRSleeveY2` | `ParamForearmR=1`: max=192.3px (13.0%), ctr=[76.6, 21.1], bot=[165.9, -33.7] |
| 171 | `D_V33_SleeveL_CuffStar` | V33_SleeveL_CuffStar_变形 | 可选:`sleeve_type==wide` | `arm_l` | `D_Arm_L_Shoulder` | `4x4` | `[323.5, 1527.5, 612.5, 1820.0]` (`289.0×292.5`) | `ParamChestX`(3), `ParamChestZ`(3), `ParamChestY`(3) | `ParamBodyX2`, `ParamForearmL`, `ParamLSleeveX1`, `ParamLSleeveX2`, `ParamLSleeveY1` | `ParamForearmL=1`: max=100.1px (24.3%), ctr=[-34.1, -45.9], bot=[-64.5, -49.1] |
| 172 | `D_V33_SleeveL_ElbowBow` | V33_SleeveL_ElbowBow_变形 | 可选:`sleeve_type==wide` | `arm_l` | `D_Arm_L_Shoulder` | `4x4` | `[576.5, 1206.0, 782.5, 1447.5]` (`206.0×241.5`) | `ParamChestX`(3), `ParamChestZ`(3), `ParamChestY`(3) | `ParamBodyX2`, `ParamForearmL` | `ParamForearmL=1`: max=35.1px (11.0%), ctr=[18.5, 2.3], bot=[4.7, 1.5] |
| 173 | `D_V33_SleeveL_BlueBody` | V33_SleeveL_BlueBody_变形 | 可选:`sleeve_type==wide` | `arm_l` | `D_Arm_L_Shoulder` | `6x10` | `[348.5, 1227.5, 892.5, 2131.5]` (`544.0×904.0`) | `ParamChestX`(3), `ParamChestZ`(3), `ParamChestY`(3) | `ParamBodyX2`, `ParamForearmL`, `ParamLSleeveX1`, `ParamLSleeveX2`, `ParamLSleeveX3`, `ParamLSleeveY1`, `ParamLSleeveY2` | `ParamForearmL=1`: max=150.2px (14.2%), ctr=[-61.3, 16.2], bot=[-132.6, -24.2] |
| 174 | `D_V33_SleeveL_TopWhiteCuff` | V33_SleeveL_TopWhiteCuff_变形 | 可选:`sleeve_type==wide` | `arm_l` | `D_Arm_L_Shoulder` | `6x6` | `[680.5, 1040.0, 934.0, 1373.5]` (`253.5×333.5`) | `ParamChestX`(3), `ParamChestZ`(3), `ParamChestY`(3) | — | `ParamChestX=-10`: max=30.0px (7.2%), ctr=[-9.7, 0.0], bot=[-9.7, 0.0] |
| 175 | `D_V33_Sh_SleeveBlueOnRuffleL` | V33_Sh_SleeveBlueOnRuffleL_变形 | 可选:`sleeve_type==wide` | `arm_r` | `D_Arm_L_Shoulder` | `6x10` | `[336.0, 1576.5, 734.5, 2147.5]` (`398.5×571.0`) | `ParamChestX`(3), `ParamChestZ`(3), `ParamChestY`(3) | `ParamBodyX2`, `ParamForearmL`, `ParamLSleeveX1`, `ParamLSleeveX2`, `ParamLSleeveX3`, `ParamLSleeveY1`, `ParamLSleeveY2` | `ParamForearmL=1`: max=154.3px (22.2%), ctr=[-74.7, -36.0], bot=[-134.0, -42.2] |
| 176 | `D_V33_SleeveL_LowerRuffle` | V33_SleeveL_LowerRuffle_变形 | 可选:`sleeve_type==wide` | `arm_l` | `D_Arm_L_Shoulder` | `6x10` | `[260.0, 1589.0, 722.0, 2155.0]` (`462.0×566.0`) | `ParamChestX`(3), `ParamChestZ`(3), `ParamChestY`(3) | `ParamBodyX2`, `ParamForearmL`, `ParamLSleeveX1`, `ParamLSleeveX2`, `ParamLSleeveX3`, `ParamLSleeveY1`, `ParamLSleeveY2` | `ParamForearmL=1`: max=163.5px (22.4%), ctr=[-75.8, -45.4], bot=[-134.6, -51.6] |
| 177 | `D_V33_SleeveR_CuffStar` | V33_SleeveR_CuffStar_变形 | 可选:`sleeve_type==wide` | `arm_r` | `D_Arm_R_Shoulder` | `4x4` | `[1603.5, 1531.0, 1887.0, 1821.5]` (`283.5×290.5`) | `ParamChestX`(3), `ParamChestZ`(3), `ParamChestY`(3) | `ParamBodyX2`, `ParamForearmR`, `ParamRSleeveX1`, `ParamRSleeveX2`, `ParamRSleeveY1` | `ParamForearmR=1`: max=103.0px (25.4%), ctr=[36.7, -48.3], bot=[66.9, -51.5] |
| 178 | `D_V33_SleeveR_ElbowBow` | V33_SleeveR_ElbowBow_变形 | 可选:`sleeve_type==wide` | `arm_r` | `D_Arm_R_Shoulder` | `4x4` | `[1430.5, 1202.5, 1642.5, 1468.5]` (`212.0×266.0`) | `ParamChestX`(3), `ParamChestZ`(3), `ParamChestY`(3) | `ParamBodyX2`, `ParamForearmR` | `ParamForearmR=1`: max=34.1px (10.0%), ctr=[-16.3, 0.6], bot=[-1.1, -0.2] |
| 179 | `D_V33_SleeveR_BlueBody` | V33_SleeveR_BlueBody_变形 | 可选:`sleeve_type==wide` | `arm_r` | `D_Arm_R_Shoulder` | `6x10` | `[1320.0, 1224.0, 1855.0, 2114.0]` (`535.0×890.0`) | `ParamChestX`(3), `ParamChestZ`(3), `ParamChestY`(3) | `ParamBodyX2`, `ParamForearmR`, `ParamRSleeveX1`, `ParamRSleeveX2`, `ParamRSleeveX3`, `ParamRSleeveY1`, `ParamRSleeveY2` | `ParamForearmR=1`: max=149.0px (14.4%), ctr=[60.5, 15.3], bot=[131.1, -25.1] |
| 180 | `D_V33_SleeveR_TopWhiteCuff` | V33_SleeveR_TopWhiteCuff_变形 | 可选:`sleeve_type==wide` | `arm_r` | `D_Arm_R_Shoulder` | `6x6` | `[1282.0, 1039.0, 1532.0, 1371.0]` (`250.0×332.0`) | `ParamChestX`(3), `ParamChestZ`(3), `ParamChestY`(3) | — | `ParamChestX=10`: max=29.6px (7.1%), ctr=[9.6, 0.0], bot=[9.6, 0.0] |
| 181 | `D_V33_Sh_SleeveBlueOnRuffleR` | V33_Sh_SleeveBlueOnRuffleR_变形 | 可选:`sleeve_type==wide` | `arm_r` | `D_Arm_R_Shoulder` | `6x10` | `[1503.5, 1529.0, 1860.5, 1971.0]` (`357.0×442.0`) | `ParamChestX`(3), `ParamChestZ`(3), `ParamChestY`(3) | `ParamBodyX2`, `ParamForearmR`, `ParamRSleeveX1`, `ParamRSleeveX2`, `ParamRSleeveX3`, `ParamRSleeveY1`, `ParamRSleeveY2` | `ParamForearmR=1`: max=123.7px (21.8%), ctr=[53.4, -36.7], bot=[99.3, -41.6] |
| 182 | `D_V33_SleeveR_LowerRuffle` | V33_SleeveR_LowerRuffle_变形 | 可选:`sleeve_type==wide` | `arm_l` | `D_Arm_R_Shoulder` | `6x10` | `[1516.0, 1541.5, 1941.0, 2064.0]` (`425.0×522.5`) | `ParamChestX`(3), `ParamChestZ`(3), `ParamChestY`(3) | `ParamBodyX2`, `ParamForearmR`, `ParamRSleeveX1`, `ParamRSleeveX2`, `ParamRSleeveX3`, `ParamRSleeveY1`, `ParamRSleeveY2` | `ParamForearmR=1`: max=149.2px (22.2%), ctr=[63.3, -47.6], bot=[117.7, -53.3] |
| 183 | `D_V34_Roll_SleeveL` | V34_3D滚动_SleeveL | 可选:`has_v34_roll_textures` | `arm_l` | `D_V33_SleeveL_BlueBody` | `10x6` | `[250.0, 1250.0, 991.0, 2110.0]` (`741.0×860.0`) | `ParamChestX`(5), `ParamBodyLean`(3) | — | `ParamChestX=-10`: max=83.5px (7.4%), ctr=[-34.5, 0.0], bot=[-45.4, 1.0] |
| 184 | `D_V34_Roll_SleeveR` | V34_3D滚动_SleeveR | 可选:`has_v34_roll_textures` | `arm_r` | `D_V33_SleeveR_BlueBody` | `10x6` | `[1224.5, 1251.0, 1951.0, 2099.0]` (`726.5×848.0`) | `ParamChestX`(5), `ParamBodyLean`(3) | — | `ParamChestX=-10`: max=82.6px (7.4%), ctr=[-34.6, 0.0], bot=[-45.4, 1.0] |

### C.12 10A 上衣 / 立领 / 胸衣 / 束腰（`10_garments_upper`，21 个 Warp）

| # | ID | 语义名 | 级别 | 锚框 | 父节点 | `col×row` | 星猫包络 `[x0, y0, x1, y1]` (`W×H`) | 绑定网格参数 | 独立 MorphTarget | 实测峰值形变样本 |
|---:|---|---|---|---|---|---|---|---|---|---|
| 185 | `D_V28_Collar_Front` | D_V29_连贯立领前片3D(6x4) | 可选:`has_collar` | `neck` | `D_V22_Torso_Yaw` | `6x4` | `[982.0, 809.0, 1240.0, 986.0]` (`258.0×177.0`) | `ParamChestX`(3), `ParamChestY`(3), `ParamBodyLean`(3) | `ParamAngleX2`, `ParamAngleY2`, `ParamLeanY` | `ParamChestX=-10`: max=30.1px (9.6%), ctr=[-16.9, -1.8], bot=[-21.8, 0.0] |
| 186 | `D_V28_Collar_Back` | D_V29_立领后内壁3D(6x4) | 可选:`has_collar` | `neck` | `D_V22_Torso_Yaw` | `6x4` | `[1022.0, 797.0, 1201.0, 922.0]` (`179.0×125.0`) | `ParamChestX`(3), `ParamChestY`(3), `ParamBodyLean`(3) | `ParamAngleX2`, `ParamAngleY2`, `ParamLeanY` | `ParamChestX=-10`: max=24.1px (11.0%), ctr=[14.3, 0.0], bot=[18.4, 0.0] |
| 187 | `D_V28_Bodice_L` | D_V29_独立左挂脖胸衣3D(6x8) | **必选** | `bust` | `D_V22_Torso_Yaw` | `6x8` | `[864.0, 894.0, 1351.0, 1350.0]` (`487.0×456.0`) | `ParamChestX`(3), `ParamChestY`(3), `ParamBodyLean`(3) | `ParamBreath2`, `ParamChestClothX1`, `ParamChestClothX2`, `ParamChestClothX3`, `ParamChestClothY1`, `ParamChestClothY2`, `ParamChestClothY3` | `ParamChestX=-10`: max=93.9px (14.1%), ctr=[-26.0, -3.8], bot=[-32.9, -7.5] |
| 188 | `D_V28_Bodice_R` | D_V29_独立右挂脖胸衣3D(6x8) | **必选** | `bust` | `D_V22_Torso_Yaw` | `6x8` | `[864.0, 894.0, 1351.0, 1350.0]` (`487.0×456.0`) | `ParamChestX`(3), `ParamChestY`(3), `ParamBodyLean`(3) | `ParamBreath2`, `ParamChestClothX1`, `ParamChestClothX2`, `ParamChestClothX3`, `ParamChestClothY1`, `ParamChestClothY2`, `ParamChestClothY3` | `ParamChestX=10`: max=83.9px (12.6%), ctr=[26.0, -3.8], bot=[33.6, -7.5] |
| 189 | `D_V28_Pendant` | D_V29_连体三段星钻项链3D(4x8) | 可选:`has_necklace` | `neck` | `D_V22_Torso_Yaw` | `4x8` | `[1026.0, 840.0, 1191.0, 1160.0]` (`165.0×320.0`) | `ParamChestX`(3), `ParamChestY`(3), `ParamBodyLean`(3) | `ParamPendantX1`, `ParamPendantX2`, `ParamPendantY` | `ParamChestX=-10`: max=22.0px (6.1%), ctr=[-22.0, 0.0], bot=[-22.0, 0.0] |
| 190 | `D_V28_Waistband` | D_V28_紫色束腰带3D扭转(8x6) | **必选** | `torso` | `D_V22_Torso_Yaw` | `8x6` | `[660.5, 837.2, 1537.5, 1829.4]` (`877.0×992.2`) | `ParamChestX`(3), `ParamPelvisX`(3), `ParamBodyLean`(3) | `ParamChestClothX1`, `ParamChestClothY1` | `ParamChestX=-10`: max=24.0px (1.8%), ctr=[0.0, -2.0], bot=[-5.8, -0.0] |
| 191 | `D_V33_Necklace_TopClasp` | V33_Necklace_TopClasp_变形 | 可选:`has_necklace` | `neck` | `D_V22_Torso_Yaw` | `4x4` | `[1068.0, 838.0, 1155.0, 944.0]` (`87.0×106.0`) | `ParamChestX`(3), `ParamChestY`(3), `ParamBodyLean`(3) | — | `ParamChestX=-10`: max=55.7px (40.6%), ctr=[-50.1, 1.3], bot=[-50.1, 1.3] |
| 192 | `D_V33_Necklace_MidStar` | V33_Necklace_MidStar_变形 | 可选:`has_necklace` | `neck` | `D_V22_Torso_Yaw` | `4x4` | `[1027.0, 876.0, 1194.0, 1043.0]` (`167.0×167.0`) | `ParamChestX`(3), `ParamChestY`(3), `ParamBodyLean`(3) | `ParamPendantX1`, `ParamPendantY` | `ParamChestX=10`: max=56.9px (24.1%), ctr=[46.1, 1.3], bot=[46.1, 1.3] |
| 193 | `D_V33_Necklace_BotStar` | V33_Necklace_BotStar_变形 | 可选:`has_necklace` | `neck` | `D_V22_Torso_Yaw` | `4x4` | `[1024.0, 975.0, 1192.0, 1149.0]` (`168.0×174.0`) | `ParamChestX`(3), `ParamChestY`(3), `ParamBodyLean`(3) | `ParamPendantX1`, `ParamPendantX2`, `ParamPendantY` | `ParamChestX=10`: max=55.3px (22.9%), ctr=[44.4, 1.3], bot=[44.4, 1.3] |
| 194 | `D_V33_Corset_CenterStar` | V33_Corset_CenterStar_变形 | 可选:`has_corset_ornaments` | `torso` | `D_V22_Torso_Yaw` | `4x6` | `[1014.0, 1154.0, 1198.0, 1419.5]` (`184.0×265.5`) | `ParamChestX`(3), `ParamPelvisX`(3), `ParamBodyLean`(3) | `ParamChestClothX1`, `ParamChestClothY1` | `ParamChestX=-10`: max=96.2px (29.8%), ctr=[-74.1, 2.4], bot=[-74.1, 2.4] |
| 195 | `D_V33_Sh_CorsetStarOnArch` | V33_Sh_CorsetStarOnArch_变形 | **必选** | `torso` | `D_V22_Torso_Yaw` | `8x6` | `[1010.5, 1171.0, 1201.0, 1369.5]` (`190.5×198.5`) | `ParamChestX`(3), `ParamPelvisX`(3), `ParamBodyLean`(3) | `ParamChestClothX1`, `ParamChestClothY1` | `ParamChestX=-10`: max=91.0px (33.1%), ctr=[-68.1, 2.4], bot=[-68.1, 2.4] |
| 196 | `D_V33_Corset_SideStarL` | V33_Corset_SideStarL_变形 | 可选:`has_corset_ornaments` | `torso` | `D_V22_Torso_Yaw` | `4x6` | `[881.0, 1338.0, 986.5, 1467.0]` (`105.5×129.0`) | `ParamChestX`(3), `ParamPelvisX`(3), `ParamBodyLean`(3) | `ParamChestClothX1` | `ParamChestX=10`: max=31.4px (18.8%), ctr=[23.7, 4.0], bot=[23.7, 4.0] |
| 197 | `D_V33_Corset_SideStarR` | V33_Corset_SideStarR_变形 | 可选:`has_corset_ornaments` | `torso` | `D_V22_Torso_Yaw` | `4x6` | `[1224.5, 1338.5, 1331.0, 1468.0]` (`106.5×129.5`) | `ParamChestX`(3), `ParamPelvisX`(3), `ParamBodyLean`(3) | `ParamChestClothX1` | `ParamChestX=-10`: max=31.4px (18.7%), ctr=[-23.7, 4.0], bot=[-23.7, 4.0] |
| 198 | `D_V33_Corset_Arch` | V33_Corset_Arch_变形 | **必选** | `torso` | `D_V22_Torso_Yaw` | `8x6` | `[891.0, 1183.0, 1325.5, 1441.5]` (`434.5×258.5`) | `ParamChestX`(3), `ParamPelvisX`(3), `ParamBodyLean`(3) | `ParamChestClothX1` | `ParamChestX=10`: max=33.1px (6.5%), ctr=[-3.8, -0.6], bot=[6.2, -0.4] |
| 199 | `D_V33_Sh_CorsetArchOnTails` | V33_Sh_CorsetArchOnTails_变形 | **必选** | `torso` | `D_V22_Torso_Yaw` | `8x10` | `[889.5, 1215.0, 1323.5, 1452.5]` (`434.0×237.5`) | `ParamChestX`(3), `ParamPelvisX`(3), `ParamBodyLean`(3) | `ParamChestClothY1`, `ParamSkirtX1`, `ParamSkirtX2` | `ParamSkirtX1=-1`: max=51.2px (10.3%), ctr=[-23.1, -5.3], bot=[-47.0, -10.6] |
| 200 | `D_V33_Corset_TailL` | V33_Corset_TailL_变形 | 可选:`has_corset_ornaments` | `torso` | `D_V22_Torso_Yaw` | `8x10` | `[679.0, 1228.5, 1091.5, 1823.0]` (`412.5×594.5`) | `ParamChestX`(3), `ParamPelvisX`(3), `ParamBodyLean`(3) | `ParamChestClothY1`, `ParamSkirtX1`, `ParamSkirtX2` | `ParamChestX=-10`: max=73.7px (10.2%), ctr=[20.8, -3.5], bot=[28.0, -7.0] |
| 201 | `D_V33_Corset_TailR` | V33_Corset_TailR_变形 | 可选:`has_corset_ornaments` | `torso` | `D_V22_Torso_Yaw` | `8x10` | `[1118.5, 1226.5, 1519.0, 1810.0]` (`400.5×583.5`) | `ParamChestX`(3), `ParamPelvisX`(3), `ParamBodyLean`(3) | `ParamChestClothY1`, `ParamSkirtX1`, `ParamSkirtX2` | `ParamChestX=10`: max=71.8px (10.1%), ctr=[-20.3, -3.5], bot=[-27.4, -7.0] |
| 202 | `D_V34_Roll_CorsetArch` | V34_3D滚动_CorsetArch | 可选:`has_v34_roll_textures` | `torso` | `D_V33_Corset_Arch` | `10x6` | `[785.0, 1185.5, 1420.5, 1435.0]` (`635.5×249.5`) | `ParamChestX`(5), `ParamBodyLean`(3) | — | `ParamChestX=-10`: max=61.1px (8.9%), ctr=[-24.3, 0.0], bot=[-30.5, 0.8] |
| 203 | `D_V35_Roll_BodiceL` | V35_3D球面滚转_BodiceL | 可选:`has_v34_roll_textures` | `bust` | `D_V28_Bodice_L` | `10x8` | `[754.0, 872.0, 1238.0, 1388.0]` (`484.0×516.0`) | `ParamChestX`(5), `ParamBodyLean`(3) | — | `ParamChestX=-10`: max=44.9px (6.4%), ctr=[-9.0, 2.5], bot=[-31.2, 0.6] |
| 204 | `D_V35_Roll_BodiceR` | V35_3D球面滚转_BodiceR | 可选:`has_v34_roll_textures` | `bust` | `D_V28_Bodice_R` | `10x8` | `[960.0, 871.0, 1467.0, 1387.0]` (`507.0×516.0`) | `ParamChestX`(5), `ParamBodyLean`(3) | — | `ParamChestX=-10`: max=45.9px (6.4%), ctr=[-8.5, 2.5], bot=[-33.7, 1.4] |
| 205 | `D_V35_Roll_CollarF` | V35_3D球面滚转_CollarF | 可选:`has_v34_roll_textures` | `neck` | `D_V28_Collar_Front` | `10x8` | `[888.0, 801.0, 1335.0, 990.0]` (`447.0×189.0`) | `ParamChestX`(5), `ParamBodyLean`(3) | — | `ParamChestX=-10`: max=33.9px (7.0%), ctr=[-16.4, 0.0], bot=[-20.1, 0.5] |

### C.13 10E 兽尾双段系统（`10_tail`，1 个 Warp）

| # | ID | 语义名 | 级别 | 锚框 | 父节点 | `col×row` | 星猫包络 `[x0, y0, x1, y1]` (`W×H`) | 绑定网格参数 | 独立 MorphTarget | 实测峰值形变样本 |
|---:|---|---|---|---|---|---|---|---|---|---|
| 206 | `Warp3` | D_Tail_Curve | 可选:`has_tail` | `tail` | `D_Tail_Base` | `3x5` | `[390.0, 1620.0, 1270.0, 3320.0]` (`880.0×1700.0`) | `ParamPelvisZ`(3), `ParamPelvisX`(3) | `ParamTailBaseBS`, `ParamTailTipBS` | `ParamPelvisZ=-10`: max=101.4px (5.3%), ctr=[-49.0, -13.0], bot=[-98.0, -26.0] |

---

## Part D. 迁移必跳过：70 个历史空壳 / 隐藏网格变形器完整排除清单

星猫工程历经 V4 → V11 → V22 → V26 → V28 → V33 → V36 多次精拆迭代，以下 **70 个变形器**（`43` 个仅含已隐藏旧 ArtMesh + `27` 个完全零 ArtMesh 空壳）在运行时**零可见像素贡献**。迁移到任何新模型时**务必全部跳过，切勿照抄浪费工时**：

| # | ID | 语义名 | 类型 | 父节点 | 历史遗留原因 |
|---:|---|---|---|---|---|
| 1 | `D_Leg_L_Hip` | D_ROT_D_Leg_L_Hip | `Rotation` | `D_Pelvis_Move` | 零子网格历史空壳（如 V4 旧腿骨/旧裙根） |
| 2 | `D_Leg_L_Knee` | D_ROT_D_Leg_L_Knee | `Rotation` | `D_Leg_L_Hip` | 零子网格历史空壳（如 V4 旧腿骨/旧裙根） |
| 3 | `D_Leg_R_Hip` | D_ROT_D_Leg_R_Hip | `Rotation` | `D_Pelvis_Move` | 零子网格历史空壳（如 V4 旧腿骨/旧裙根） |
| 4 | `D_Leg_R_Knee` | D_ROT_D_Leg_R_Knee | `Rotation` | `D_Leg_R_Hip` | 零子网格历史空壳（如 V4 旧腿骨/旧裙根） |
| 5 | `Warp4` | D_Skirt_Main | `Warp` | `D_Pelvis_Move` | 零子网格历史空壳（如 V4 旧腿骨/旧裙根） |
| 6 | `Warp5` | D_Skirt_Front_Phys | `Warp` | `Warp4` | 零子网格历史空壳（如 V4 旧腿骨/旧裙根） |
| 7 | `Warp6` | D_Skirt_Chain_Phys | `Warp` | `Warp4` | 零子网格历史空壳（如 V4 旧腿骨/旧裙根） |
| 8 | `Warp7` | D_Petticoat_Front_Phys | `Warp` | `Warp4` | 零子网格历史空壳（如 V4 旧腿骨/旧裙根） |
| 9 | `Warp8` | D_Petticoat_Back_Phys | `Warp` | `Warp4` | 零子网格历史空壳（如 V4 旧腿骨/旧裙根） |
| 10 | `Warp9` | D_WaistChain_Phys | `Warp` | `D_Pelvis_Move` | 旧版本隐藏 ArtMesh 遗留（已被 V29/V33 细拆层替代） |
| 11 | `Warp10` | D_Coattail_L_Phys | `Warp` | `D_Pelvis_Move` | 旧版本隐藏 ArtMesh 遗留（已被 V29/V33 细拆层替代） |
| 12 | `Warp11` | D_Coattail_R_Phys | `Warp` | `D_Pelvis_Move` | 零子网格历史空壳（如 V4 旧腿骨/旧裙根） |
| 13 | `Warp13` | D_Breath | `Warp` | `Warp12` | 零子网格历史空壳（如 V4 旧腿骨/旧裙根） |
| 14 | `Warp14` | D_Bust_L_Phys | `Warp` | `Warp13` | 旧版本隐藏 ArtMesh 遗留（已被 V29/V33 细拆层替代） |
| 15 | `Warp15` | D_Bust_R_Phys | `Warp` | `Warp13` | 旧版本隐藏 ArtMesh 遗留（已被 V29/V33 细拆层替代） |
| 16 | `D_Pendant_Phys` | D_ROT_D_Pendant_Phys | `Rotation` | `Warp13` | 旧版本隐藏 ArtMesh 遗留（已被 V29/V33 细拆层替代） |
| 17 | `Warp16` | D_Collar_3D | `Warp` | `Warp13` | 旧版本隐藏 ArtMesh 遗留（已被 V29/V33 细拆层替代） |
| 18 | `Warp18` | D_Sleeve_L_Front_Phys | `Warp` | `D_Arm_L_Shoulder` | 零子网格历史空壳（如 V4 旧腿骨/旧裙根） |
| 19 | `Warp19` | D_Sleeve_L_Back_Phys | `Warp` | `D_Arm_L_Shoulder` | 零子网格历史空壳（如 V4 旧腿骨/旧裙根） |
| 20 | `Warp20` | D_SleeveRibbon_L_Phys | `Warp` | `D_Arm_L_Shoulder` | 零子网格历史空壳（如 V4 旧腿骨/旧裙根） |
| 21 | `Warp21` | D_Sleeve_R_Front_Phys | `Warp` | `D_Arm_R_Shoulder` | 零子网格历史空壳（如 V4 旧腿骨/旧裙根） |
| 22 | `Warp22` | D_Sleeve_R_Back_Phys | `Warp` | `D_Arm_R_Shoulder` | 零子网格历史空壳（如 V4 旧腿骨/旧裙根） |
| 23 | `Warp23` | D_SleeveRibbon_R_Phys | `Warp` | `D_Arm_R_Shoulder` | 零子网格历史空壳（如 V4 旧腿骨/旧裙根） |
| 24 | `D_Ahoge_Phys` | D_ROT_D_Ahoge_Phys | `Rotation` | `Warp24` | 零子网格历史空壳（如 V4 旧腿骨/旧裙根） |
| 25 | `Warp43` | D_Bang_C_Phys | `Warp` | `Warp61` | 旧版本隐藏 ArtMesh 遗留（已被 V29/V33 细拆层替代） |
| 26 | `Warp44` | D_Bang_LI_Phys | `Warp` | `Warp62` | 旧版本隐藏 ArtMesh 遗留（已被 V29/V33 细拆层替代） |
| 27 | `Warp45` | D_Bang_RI_Phys | `Warp` | `Warp63` | 旧版本隐藏 ArtMesh 遗留（已被 V29/V33 细拆层替代） |
| 28 | `Warp46` | D_Bang_LO_Phys | `Warp` | `Warp64` | 旧版本隐藏 ArtMesh 遗留（已被 V29/V33 细拆层替代） |
| 29 | `Warp47` | D_Bang_RO_Phys | `Warp` | `Warp65` | 旧版本隐藏 ArtMesh 遗留（已被 V29/V33 细拆层替代） |
| 30 | `Warp48` | D_HairSideIn_L_Phys | `Warp` | `D_Head_Z` | 零子网格历史空壳（如 V4 旧腿骨/旧裙根） |
| 31 | `Warp49` | D_HairSideIn_R_Phys | `Warp` | `D_Head_Z` | 零子网格历史空壳（如 V4 旧腿骨/旧裙根） |
| 32 | `Warp50` | D_HairSideOut_L_XY | `Warp` | `Warp72` | 旧版本隐藏 ArtMesh 遗留（已被 V29/V33 细拆层替代） |
| 33 | `Warp51` | D_HairSideOut_R_XY | `Warp` | `Warp72` | 旧版本隐藏 ArtMesh 遗留（已被 V29/V33 细拆层替代） |
| 34 | `Warp52` | D_HairBack_XY | `Warp` | `Warp72` | 零子网格历史空壳（如 V4 旧腿骨/旧裙根） |
| 35 | `Warp53` | D_HairBack_Center_Phys | `Warp` | `Warp69` | 旧版本隐藏 ArtMesh 遗留（已被 V29/V33 细拆层替代） |
| 36 | `Warp54` | D_HairBack_LMid_Phys | `Warp` | `Warp68` | 旧版本隐藏 ArtMesh 遗留（已被 V29/V33 细拆层替代） |
| 37 | `Warp55` | D_HairBack_RMid_Phys | `Warp` | `Warp68` | 旧版本隐藏 ArtMesh 遗留（已被 V29/V33 细拆层替代） |
| 38 | `Warp56` | D_HairBack_LOut_Phys | `Warp` | `Warp52` | 旧版本隐藏 ArtMesh 遗留（已被 V29/V33 细拆层替代） |
| 39 | `Warp57` | D_HairBack_ROut_Phys | `Warp` | `Warp52` | 旧版本隐藏 ArtMesh 遗留（已被 V29/V33 细拆层替代） |
| 40 | `Warp58` | D_HairBack_Gravity | `Warp` | `D_Head_Z` | 零子网格历史空壳（如 V4 旧腿骨/旧裙根） |
| 41 | `Warp61` | D_Bang_C_XY | `Warp` | `Warp42` | 零子网格历史空壳（如 V4 旧腿骨/旧裙根） |
| 42 | `Warp62` | D_Bang_LI_XY | `Warp` | `Warp42` | 零子网格历史空壳（如 V4 旧腿骨/旧裙根） |
| 43 | `Warp63` | D_Bang_RI_XY | `Warp` | `Warp42` | 零子网格历史空壳（如 V4 旧腿骨/旧裙根） |
| 44 | `Warp64` | D_Bang_LO_XY | `Warp` | `Warp42` | 零子网格历史空壳（如 V4 旧腿骨/旧裙根） |
| 45 | `Warp65` | D_Bang_RO_XY | `Warp` | `Warp42` | 零子网格历史空壳（如 V4 旧腿骨/旧裙根） |
| 46 | `Warp67` | D_Ahoge_XY | `Warp` | `D_Ahoge_Phys` | 旧版本隐藏 ArtMesh 遗留（已被 V29/V33 细拆层替代） |
| 47 | `Warp68` | D_HairBack_Mid_XY | `Warp` | `Warp72` | 零子网格历史空壳（如 V4 旧腿骨/旧裙根） |
| 48 | `Warp69` | D_HairBack_Deep_XY | `Warp` | `Warp72` | 零子网格历史空壳（如 V4 旧腿骨/旧裙根） |
| 49 | `D_V11_M201_Wave` | D_V11_M201_Wave | `Warp` | `D_V11_MidLo_L_XY` | 零子网格历史空壳（如 V4 旧腿骨/旧裙根） |
| 50 | `D_V11_M203_Wave` | D_V11_M203_Wave | `Warp` | `D_V11_MidLo_L_XY` | 零子网格历史空壳（如 V4 旧腿骨/旧裙根） |
| 51 | `D_V11_M204_Wave` | D_V11_M204_Wave | `Warp` | `D_V11_MidLo_L_XY` | 零子网格历史空壳（如 V4 旧腿骨/旧裙根） |
| 52 | `D_V11_M205_Wave` | D_V11_M205_Wave | `Warp` | `D_V11_MidLo_L_XY` | 零子网格历史空壳（如 V4 旧腿骨/旧裙根） |
| 53 | `D_V11_M206_Wave` | D_V11_M206_Wave | `Warp` | `D_V11_MidLo_R_XY` | 零子网格历史空壳（如 V4 旧腿骨/旧裙根） |
| 54 | `D_V11_M208_Wave` | D_V11_M208_Wave | `Warp` | `D_V11_MidLo_R_XY` | 零子网格历史空壳（如 V4 旧腿骨/旧裙根） |
| 55 | `D_V11_M209_Wave` | D_V11_M209_Wave | `Warp` | `D_V11_MidLo_R_XY` | 零子网格历史空壳（如 V4 旧腿骨/旧裙根） |
| 56 | `D_V11_M210_Wave` | D_V11_M210_Wave | `Warp` | `D_V11_MidLo_R_XY` | 零子网格历史空壳（如 V4 旧腿骨/旧裙根） |
| 57 | `D_V11_Occiput_Whorl_XY` | D_V11_Occiput_Whorl_XY | `Warp` | `Warp72` | 旧版本隐藏 ArtMesh 遗留（已被 V29/V33 细拆层替代） |
| 58 | `D_V26_Bust_Center_3D` | D_V26_胸谷中桥3D(6x6) | `Warp` | `D_V22_Torso_Yaw` | 旧版本隐藏 ArtMesh 遗留（已被 V29/V33 细拆层替代） |
| 59 | `D_V26_Bust_L_3D` | D_V26_独立左胸3D(6x6) | `Warp` | `D_V22_Torso_Yaw` | 旧版本隐藏 ArtMesh 遗留（已被 V29/V33 细拆层替代） |
| 60 | `D_V26_Bust_R_3D` | D_V26_独立右胸3D(6x6) | `Warp` | `D_V22_Torso_Yaw` | 旧版本隐藏 ArtMesh 遗留（已被 V29/V33 细拆层替代） |
| 61 | `D_V28_Sleeve_L_Front` | D_V28_左宽袖前片3D(6x10) | `Warp` | `D_Arm_L_Shoulder` | 旧版本隐藏 ArtMesh 遗留（已被 V29/V33 细拆层替代） |
| 62 | `D_V28_SleeveRibbon_L` | D_V28_左袖飘带S浪(4x10) | `Warp` | `D_Arm_L_Shoulder` | 旧版本隐藏 ArtMesh 遗留（已被 V29/V33 细拆层替代） |
| 63 | `D_V28_Sleeve_R_Front` | D_V28_右宽袖前片3D(6x10) | `Warp` | `D_Arm_R_Shoulder` | 旧版本隐藏 ArtMesh 遗留（已被 V29/V33 细拆层替代） |
| 64 | `D_V28_SleeveRibbon_R` | D_V28_右袖飘带S浪(4x10) | `Warp` | `D_Arm_R_Shoulder` | 旧版本隐藏 ArtMesh 遗留（已被 V29/V33 细拆层替代） |
| 65 | `D_V28_Skirt_Outer` | D_V28_深蓝外褶裙3D(10x10) | `Warp` | `D_V31_Skirt_BellyYaw` | 旧版本隐藏 ArtMesh 遗留（已被 V29/V33 细拆层替代） |
| 66 | `D_V28_Petticoat_Front` | D_V28_白衬裙前片3D(10x8) | `Warp` | `D_V31_Skirt_BellyYaw` | 旧版本隐藏 ArtMesh 遗留（已被 V29/V33 细拆层替代） |
| 67 | `D_V28_WaistChain` | D_V28_裙前腰链星钻3D(8x8) | `Warp` | `D_V31_Skirt_BellyYaw` | 旧版本隐藏 ArtMesh 遗留（已被 V29/V33 细拆层替代） |
| 68 | `D_V28_WaistRibbon` | D_V28_腰链长飘带S浪(6x12) | `Warp` | `D_V31_Skirt_BellyYaw` | 旧版本隐藏 ArtMesh 遗留（已被 V29/V33 细拆层替代） |
| 69 | `D_V33_VolSh_OutfitSideL` | V33_VolSh_OutfitSideL_变形 | `Warp` | `D_V22_Torso_Yaw` | 旧版本隐藏 ArtMesh 遗留（已被 V29/V33 细拆层替代） |
| 70 | `D_V33_VolSh_OutfitSideR` | V33_VolSh_OutfitSideR_变形 | `Warp` | `D_V22_Torso_Yaw` | 旧版本隐藏 ArtMesh 遗留（已被 V29/V33 细拆层替代） |

---

## 配套文件与工具索引

- **16 地标标定模板**：[`../examples/manifests/character_landmarks_template.json`](../examples/manifests/character_landmarks_template.json)
- **293 变形器全量实测 JSON**：[`../examples/manifests/star_neko_v36_2_warp_atlas.json`](../examples/manifests/star_neko_v36_2_warp_atlas.json)
- **跨模型迁移蓝图生成器 CLI**：[`../scripts/rig_migration_planner.py`](../scripts/rig_migration_planner.py)
- **离线 .cmo3 Warp 提取源码**：[`../examples/java_rig_recipes/StarNekoV36_DumpWarpDetails.java`](../examples/java_rig_recipes/StarNekoV36_DumpWarpDetails.java)
