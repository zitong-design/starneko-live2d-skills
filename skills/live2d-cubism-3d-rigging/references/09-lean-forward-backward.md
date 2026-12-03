# 子技能 9：前倾与后仰运动（3D Z-Lean 针孔相机透视降维）

---

## 一、3D 空间针孔透视数学模型

设相机焦距为 $f$，人物在 `ParamBodyLean = L ∈ [-10, +10]` 时沿世界 Z 轴前倾/后仰（以踝关节地面线为静止参考面），各解剖层相对镜头的深度变化量为 $\Delta z_i(L)$，则 2D 屏幕透视缩放倍率遵循**针孔相机透视公式**：
$$s_i(L) = \frac{f}{f - \Delta z_i(L)}$$
越靠近上方、离镜头越近的部位 $\Delta z_i > 0$，缩放梯度呈非线性梯次放大；而胯部作为重心平衡枢轴做**反向微移**（前倾时胯略后撤、后仰时胯略前顶），脚踝锁死不动。

### 星猫 V36.2 实测梯次放大倍率表（见图 `19 / 20`）

| 部位 | 前倾极限 `Lean = +10` 缩放 $s_i$ | 前倾 Y 轴位移 | 后仰极限 `Lean = -10` 缩放 $s_i$ | 后仰 Y 轴位移 |
|---|---|---|---|---|
| **头部 & 前发** | **`1.140×`** | 下沉 `+48 px`（脖子缩短） | **`0.905×`** | 微抬 `-18 px`（露颈柱与下颌） |
| **胸腔 & 胸衣** | **`1.090×`** | 下沉 `+30 px` | **`0.945×`** | 微抬 `-10 px` |
| **腰腹 & 褶裙** | **`1.050×`** | 下沉 `+16 px` | **`0.985×`** | 微抬 `-4 px` |
| **胯部 & 盆骨** | **`0.940×`**（相对后撤） | 微压 `+8 px` | **`1.065×`**（相对前顶） | 微抬 `0 px` |
| **小腿 & 脚踝** | **`0.985× ~ 1.000×`** | `0 px`（接地锁） | **`1.000×`** | `0 px`（接地锁） |

---

## 二、头部俯仰补偿 & 快/中/慢三通道物理防重叠

### 1. `D_V12_Head_LeanComp` 俯仰补偿（`3×3 = 9` 键）
当角色前倾（`+10`）时，如果头同时还在抬头看镜头（`ParamAngleY = +30`），不加补偿会导致头部缩放中心偏离颈部。`D_V12_Head_LeanComp` 绑定 `[ParamBodyLean, ParamAngleY]`：
- 前倾 + 抬头：额外将头中心向下补偿 `~10 px`、保持双眼始终正对画面视觉中心。

### 2. 快 / 中 / 慢三通道时序解耦（`PS10, 11, 12` 真实数据）
把前倾所有层次绑死在同一个参数上，快速凑近镜头时头发、吊坠与胸衣会在半途重叠穿插。星猫用 3 组物理将 `ParamBodyLean` 拆成**快 / 中 / 慢三通道**：

| Physics ID | 输出参数 | 时序角色 | `Scale` | `(Mobility, Delay, Accel, Radius)` | 驱动对象 |
|---|---|---|---|---|---|
| `PS10` | `ParamLeanY2` | **快通道** | `0.85` | `(0.25, 2.20, 3.20, 7.3)` | `V22_前倾景深暗影`（`MULTIPLY`）：刚前倾立刻加深下肢景深暗影 |
| `PS11` | `ParamLeanY` | **中通道** | `0.22` | `(0.58, 1.00, 2.00, 12.0)` | 主躯干与服装前倾弹性追随 |
| `PS12` | `ParamLeanY3` | **慢通道** | `0.65` | `(0.72, 0.35, 0.65, 15.0)` | 长发梢、宽袖尾与裙摆根部缓冲，留出滞后差防碰撞 |

---

## 三、VTS 深度追踪与热键配置

- **实时捕捉**（`StarNeko_V36_2.vtube.json`）：`FacePositionZ [-3.5..3.5]` → `ParamBodyLean [-10..10]`（`Smoothing = 18`）；
- **快捷键触发**：[前倾.exp3.json](../examples/DOWNLOAD_ASSETS.md) (`+10`) / [后仰.exp3.json](../examples/DOWNLOAD_ASSETS.md) (`-10`)。

![3D 前倾与后仰全身透视质检](../assets/19_body_lean_fullbody_3d.png)
![3D 前倾与后仰特写倍率对比](../assets/20_body_lean_closeup_3d.png)

---

## 四、前倾 / 后仰透视压缩网格防折叠规格（星猫 V36.2 实采）

### 1. 真实网格与透视变形器规格

| 部件 / 变形器 | 规格 | 绑定参数与键数 | 透视网格变形要点 |
|---|---|---|---|
| `ArtMesh_V12_LeanDepthShadow` (`V22_前倾景深暗影`) | `25 v / 32 t`，`14` 个裁剪蒙版 | 直绑 `ParamBodyLean` (`3` 键, `4 kf`) + Morph `ParamLeanY2` | 稀疏大面片裁剪在腿/裙之上，极低顶点开销实现全下肢景深暗影 |
| `D_V12_Head_LeanComp` (Rotation) | `9 kf` | `[ParamBodyLean, ParamAngleY]` | 补偿前倾+抬头时的头部缩放中心偏移 |
| `Warp12` (`8×12`) & `D_Pelvis_Move` (`67 kf`) | `117` 控制点 | `ParamLeanY` MorphTarget 驱动 | 上半身纵向压缩与局部透视梯形变形 |

### 2. 透视压缩网格“行距保底”防反转公式
前倾（`Lean = +10`）时，颈部与上胸垂直透视大幅缩短。为防止 WarpDeformer 相邻两行控制点发生**上下交叉反转（Row Inversion，导致贴图黑斑撕裂）**，任意相邻行 $r, r+1$ 必须满足保底约束：
$$y_{r+1}(\text{Lean}=+10) - y_r(\text{Lean}=+10) \ge 0.35 \cdot \left(y_{r+1}^{(0)} - y_r^{(0)}\right) > 0$$
同时横向上采用**梯形透视微调**：靠近镜头的一侧（如前倾时头与上胸）横向外扩 `+7% ~ +14%`，远端脚踝保持 `0%`，确保三角面始终为正面积（$\det > 0$）。

---

<!-- WARP_DOSSIER_V36_2_START -->

## 五、全身前倾 / 后仰联动变形器全量实测档案（共 49 个活跃节点）

> 前倾后仰（`ParamBodyLean` + 物理二次俯仰 `ParamLeanY` / `ParamBodyLean2`）不是单个变形器的事，而是跨越**骨盆 → 胸腹 → 颈部 → 头部 → 双臂 → 腿部 → 全部上衣/裙装/卷绕贴图**的 **49 个变形器精密透视联动网**。以下全部数据直采自 `star_neko_v36_2_fixed.cmo3`：

### 1. 前倾后仰全链路变形器清单与归一化锚框

| # | ID | 语义名 | 类型 / 格数 | 级别 | 父节点 → 直接可见子网格/子变形器 | 星猫包络 `[x0,y0,x1,y1]` (`W×H`) | 局部锚框归一化包络 | 绑定参数（断点） |
|---:|---|---|---|---|---|---|---|---|
| 1 | `D_Pelvis_Move` | D_ROT_D_Pelvis_Move | Rotation | **必选** | `D_Body_Root` → 子容器:`D_Tail_Base`,`D_Torso_Z`等4个 | `(1100.0, 1840.0)` | `pelvis`: `(+0.000, +0.000)` | `ParamPelvisZ`:['-10', '-6.67', '-3.33', '0', '3.33', '6.67', '10']; `ParamPelvisY`:['-10', '0', '10']; `ParamBodyLean`:['-10', '0', '10'] |
| 2 | `Warp12` | D_Torso_XY | Warp `8×12` | **必选** | `D_Torso_Z` → 子容器:`Warp70`,`D_V22_Torso_Yaw` / 网格:V22_前倾景深暗影 | `[675.0,680.0,1525.0,1880.0]` (`850.0×1200.0`) | `torso`: `[-0.81, -0.41, +0.81, +1.05]` | `ParamChestZ`:['-10', '-6.67', '-3.33', '0', '3.33', '6.67', '10']; `ParamBodyLean`:['-10', '0', '10'] |
| 3 | `Warp17` | D_Neck_XY | Warp `2×3` | **必选** | `Warp70` → 子容器:`Warp71` / 网格:V29_脖子底纯净颈柱 | `[985.0,686.0,1235.0,1054.0]` (`250.0×368.0`) | `neck`: `[-0.84, -0.71, +0.98, +1.17]` | `ParamAngleX`:['-30', '0', '30']; `ParamAngleY`:['-30', '0', '30']; `ParamBodyLean`:['-10', '0', '10'] |
| 4 | `D_Arm_L_Shoulder` | D_ROT_D_Arm_L_Shoulder | Rotation | **必选** | `D_Torso_Z` → 子容器:`D_Arm_L_Elbow`,`D_V28_Sleeve_L_Back`等8个 / 网格:V29_无白边左上臂,V35_UpperArmL_3DSh等3层 | `(840.3, 1004.6)` | `arm_l`: `(+0.000, +0.000)` | `ParamChestZ`:['-10', '-6.67', '-3.33', '0', '3.33', '6.67', '10']; `ParamBodyLean`:['-10', '0', '10']; `ParamChestX`:['-10', '0', '10'] |
| 5 | `D_Arm_L_Elbow` | D_ROT_D_Arm_L_Elbow | Rotation | **必选** | `D_Arm_L_Shoulder` → 子容器:`D_Arm_L_Wrist` / 网格:左前臂 | `(669.2, 1488.7)` | `arm_l`: `(-0.421, +0.631)` | `ParamChestZ`:['-10', '0', '10']; `ParamChestY`:['-10', '0', '10']; `ParamBodyLean`:['-10', '0', '10'] |
| 6 | `D_Arm_L_Wrist` | D_ROT_D_Arm_L_Wrist | Rotation | **必选** | `D_Arm_L_Elbow` → 网格:V29_洁净左手 | `(422.5, 1790.0)` | `arm_l`: `(-1.028, +1.023)` | `ParamChestZ`:['-10', '0', '10']; `ParamChestY`:['-10', '0', '10']; `ParamBodyLean`:['-10', '0', '10'] |
| 7 | `D_Arm_R_Shoulder` | D_ROT_D_Arm_R_Shoulder | Rotation | **必选** | `D_Torso_Z` → 子容器:`D_Arm_R_Elbow`,`D_V28_Sleeve_R_Back`等8个 / 网格:V29_无白边右上臂,V35_UpperArmR_3DSh等3层 | `(1367.3, 994.3)` | `arm_r`: `(+0.000, +0.000)` | `ParamChestZ`:['-10', '-6.67', '-3.33', '0', '3.33', '6.67', '10']; `ParamBodyLean`:['-10', '0', '10']; `ParamChestX`:['-10', '0', '10'] |
| 8 | `D_Arm_R_Elbow` | D_ROT_D_Arm_R_Elbow | Rotation | **必选** | `D_Arm_R_Shoulder` → 子容器:`D_Arm_R_Wrist` / 网格:右前臂 | `(1533.9, 1477.6)` | `arm_r`: `(+0.410, +0.630)` | `ParamChestZ`:['-10', '0', '10']; `ParamChestY`:['-10', '0', '10']; `ParamBodyLean`:['-10', '0', '10'] |
| 9 | `D_Arm_R_Wrist` | D_ROT_D_Arm_R_Wrist | Rotation | **必选** | `D_Arm_R_Elbow` → 网格:V29_洁净右手 | `(1777.3, 1783.2)` | `arm_r`: `(+1.010, +1.029)` | `ParamChestZ`:['-10', '0', '10']; `ParamChestY`:['-10', '0', '10']; `ParamBodyLean`:['-10', '0', '10'] |
| 10 | `D_Head_Z` | D_ROT_D_Head_Z | Rotation | **必选** | `D_V12_Head_LeanComp` → 子容器:`Warp24`,`Warp72` | `(1109.0, 825.0)` | `head_pivot`: `(+0.000, +0.000)` | `ParamAngleZ`:['-30', '0', '30']; `ParamBodyLean`:['-10', '0', '10'] |
| 11 | `D_V12_Head_LeanComp` | D_V12_Head_LeanComp | Rotation | **必选** | `D_Head_XY_Tilt` → 子容器:`D_Head_Z` | `(1109.0, 825.0)` | `head_pivot`: `(+0.000, +0.000)` | `ParamBodyLean`:['-10', '0', '10']; `ParamAngleY`:['-30', '0', '30'] |
| 12 | `D_V23_Neck_Bone` | D_V23_颈部骨架 | Rotation | **必选** | `D_Torso_Z` → 子容器:`D_Head_XY_Tilt`,`D_V33_Head_JawSh` | `(1100.0, 1020.0)` | `neck`: `(+0.000, +1.000)` | `ParamAngleZ`:['-30', '0', '30']; `ParamAngleX`:['-30', '0', '30']; `ParamChestZ`:['-10', '0', '10'] |
| 13 | `D_V25_Leg_L_Inner` | D_V25_左腿内曲面(6x24_转向) | Warp `6×24` | **必选** | `D_V25_Leg_L_Outer` → 网格:左大腿环,大腿环投影等6层 | `[704.5,1642.4,1164.5,3726.7]` (`460.0×2084.3`) | `leg_l`: `[-1.11, -0.10, +1.12, +1.00]` | `ParamPelvisX`:['-10', '0', '10']; `ParamBodyLean`:['-10', '0', '10'] |
| 14 | `D_V25_Leg_R_Inner` | D_V25_右腿内曲面(6x24_转向) | Warp `6×24` | **必选** | `D_V25_Leg_R_Outer` → 网格:右堆堆袜,右大腿等4层 | `[1058.3,1650.0,1600.0,3726.7]` (`541.7×2076.7`) | `leg_r`: `[-1.06, -0.10, +1.56, +1.00]` | `ParamPelvisX`:['-10', '0', '10']; `ParamBodyLean`:['-10', '0', '10'] |
| 15 | `D_V28_Collar_Front` | D_V29_连贯立领前片3D(6x4) | Warp `6×4` | 可选:`has_collar` | `D_V22_Torso_Yaw` → 子容器:`D_V35_Roll_CollarF` / 网格:V29_立领投影脖子,V35_Mask_CollarF等7层 | `[982.0,809.0,1240.0,986.0]` (`258.0×177.0`) | `neck`: `[-0.86, -0.08, +1.02, +0.83]` | `ParamChestX`:['-10', '0', '10']; `ParamChestY`:['-10', '0', '10']; `ParamBodyLean`:['-10', '0', '10'] |
| 16 | `D_V28_Collar_Back` | D_V29_立领后内壁3D(6x4) | Warp `6×4` | 可选:`has_collar` | `D_V22_Torso_Yaw` → 网格:V29_立领后内壁 | `[1022.0,797.0,1201.0,922.0]` (`179.0×125.0`) | `neck`: `[-0.57, -0.14, +0.74, +0.50]` | `ParamChestX`:['-10', '0', '10']; `ParamChestY`:['-10', '0', '10']; `ParamBodyLean`:['-10', '0', '10'] |
| 17 | `D_V28_Bodice_L` | D_V29_独立左挂脖胸衣3D(6x8) | Warp `6×8` | **必选** | `D_V22_Torso_Yaw` → 子容器:`D_V35_Roll_BodiceL` / 网格:V35_Mask_BodiceL,V35_CylSh_BodiceL_L等7层 | `[864.0,894.0,1351.0,1350.0]` (`487.0×456.0`) | `bust`: `[-0.62, -0.53, +0.62, +0.53]` | `ParamChestX`:['-10', '0', '10']; `ParamChestY`:['-10', '0', '10']; `ParamBodyLean`:['-10', '0', '10'] |
| 18 | `D_V28_Bodice_R` | D_V29_独立右挂脖胸衣3D(6x8) | Warp `6×8` | **必选** | `D_V22_Torso_Yaw` → 子容器:`D_V35_Roll_BodiceR` / 网格:V35_Mask_BodiceR,V35_CylSh_BodiceR_L等7层 | `[864.0,894.0,1351.0,1350.0]` (`487.0×456.0`) | `bust`: `[-0.62, -0.53, +0.62, +0.53]` | `ParamChestX`:['-10', '0', '10']; `ParamChestY`:['-10', '0', '10']; `ParamBodyLean`:['-10', '0', '10'] |
| 19 | `D_V28_Pendant` | D_V29_连体三段星钻项链3D(4x8) | Warp `4×8` | 可选:`has_necklace` | `D_V22_Torso_Yaw` → 网格:V29_星钻项链投影 | `[1026.0,840.0,1191.0,1160.0]` (`165.0×320.0`) | `neck`: `[-0.54, +0.08, +0.66, +1.72]` | `ParamChestX`:['-10', '0', '10']; `ParamChestY`:['-10', '0', '10']; `ParamBodyLean`:['-10', '0', '10'] |
| 20 | `D_V28_Waistband` | D_V28_紫色束腰带3D扭转(8x6) | Warp `8×6` | **必选** | `D_V22_Torso_Yaw` → 网格:上衣投影_腰腹 | `[660.5,837.2,1537.5,1829.4]` (`877.0×992.2`) | `torso`: `[-0.83, -0.22, +0.83, +0.99]` | `ParamChestX`:['-10', '0', '10']; `ParamPelvisX`:['-10', '0', '10']; `ParamBodyLean`:['-10', '0', '10'] |
| 21 | `D_V28_Sleeve_L_Back` | D_V28_左宽袖后内壁3D(6x10) | Warp `6×10` | 可选:`sleeve_type==wide` | `D_Arm_L_Shoulder` → 网格:左宽袖_后内壁,V34_SleeveL_HollowSh | `[220.4,1000.3,966.2,2287.7]` (`745.8×1287.4`) | `arm_l`: `[-1.53, -0.01, +0.31, +1.67]` | `ParamChestX`:['-10', '0', '10']; `ParamChestZ`:['-10', '0', '10']; `ParamChestY`:['-10', '0', '10'] |
| 22 | `D_V28_Sleeve_R_Back` | D_V28_右宽袖后内壁3D(6x10) | Warp `6×10` | 可选:`sleeve_type==wide` | `D_Arm_R_Shoulder` → 网格:右宽袖_后内壁,V34_SleeveR_HollowSh | `[1246.3,999.4,1976.6,2283.7]` (`730.3×1284.3`) | `arm_r`: `[-0.30, +0.01, +1.50, +1.68]` | `ParamChestX`:['-10', '0', '10']; `ParamChestZ`:['-10', '0', '10']; `ParamChestY`:['-10', '0', '10'] |
| 23 | `D_V28_Petticoat_Back` | D_V28_白衬裙后内壁3D反相(10x8) | Warp `10×8` | 可选:`has_petticoat` | `D_V31_Skirt_BellyYaw` → 网格:白色荷叶衬裙_后内壁,V34_裙底中空内壁 | `[503.4,1462.8,1702.7,2200.3]` (`1199.3×737.5`) | `skirt`: `[-1.73, +0.01, +1.75, +0.67]` | `ParamPelvisX`:['-10', '0', '10']; `ParamPelvisZ`:['-10', '0', '10']; `ParamPelvisY`:['-10', '0', '10'] |
| 24 | `D_V28_Coattail_L` | D_V28_左裙燕尾反相S浪(6x12) | Warp `6×12` | 可选:`has_back_ribbons` | `D_V31_Skirt_BellyYaw` → 网格:V29_2K纯净左裙燕尾后衬 | `[365.0,1502.0,1094.6,2602.3]` (`729.6×1100.3`) | `skirt`: `[-2.14, +0.05, -0.02, +1.02]` | `ParamPelvisX`:['-10', '0', '10']; `ParamPelvisZ`:['-10', '0', '10']; `ParamPelvisY`:['-10', '0', '10'] |
| 25 | `D_V28_Coattail_R` | D_V28_右裙燕尾反相S浪(6x12) | Warp `6×12` | 可选:`has_back_ribbons` | `D_V31_Skirt_BellyYaw` → 网格:右裙燕尾 | `[1153.4,1559.4,1825.9,2604.8]` (`672.5×1045.4`) | `skirt`: `[+0.16, +0.10, +2.11, +1.03]` | `ParamPelvisX`:['-10', '0', '10']; `ParamPelvisZ`:['-10', '0', '10']; `ParamPelvisY`:['-10', '0', '10'] |
| 26 | `D_V31_Skirt_BellySpine` | D_V31_裙腰贴合小腹脊柱弯曲(12x16) | Warp `12×16` | 可选:`bottom_type in (skirt,dress)` | `D_Pelvis_Move` → 子容器:`D_V31_Skirt_BellyYaw` | `[320.0,1360.0,1880.0,2660.0]` (`1560.0×1300.0`) | `skirt`: `[-2.27, -0.08, +2.27, +1.07]` | `ParamChestZ`:['-10', '-6', '-3', '0', '3', '6', '10']; `ParamBodyLean`:['-10', '0', '10'] |
| 27 | `D_V33_Necklace_TopClasp` | V33_Necklace_TopClasp_变形 | Warp `4×4` | 可选:`has_necklace` | `D_V22_Torso_Yaw` → 网格:V33_Necklace_TopClasp | `[1068.0,838.0,1155.0,944.0]` (`87.0×106.0`) | `neck`: `[-0.23, +0.07, +0.40, +0.61]` | `ParamChestX`:['-10', '0', '10']; `ParamChestY`:['-10', '0', '10']; `ParamBodyLean`:['-10', '0', '10'] |
| 28 | `D_V33_Necklace_MidStar` | V33_Necklace_MidStar_变形 | Warp `4×4` | 可选:`has_necklace` | `D_V22_Torso_Yaw` → 网格:V33_Necklace_MidStar | `[1027.0,876.0,1194.0,1043.0]` (`167.0×167.0`) | `neck`: `[-0.53, +0.26, +0.69, +1.12]` | `ParamChestX`:['-10', '0', '10']; `ParamChestY`:['-10', '0', '10']; `ParamBodyLean`:['-10', '0', '10'] |
| 29 | `D_V33_Necklace_BotStar` | V33_Necklace_BotStar_变形 | Warp `4×4` | 可选:`has_necklace` | `D_V22_Torso_Yaw` → 网格:V33_Necklace_BotStar | `[1024.0,975.0,1192.0,1149.0]` (`168.0×174.0`) | `neck`: `[-0.55, +0.77, +0.67, +1.66]` | `ParamChestX`:['-10', '0', '10']; `ParamChestY`:['-10', '0', '10']; `ParamBodyLean`:['-10', '0', '10'] |
| 30 | `D_V33_Corset_CenterStar` | V33_Corset_CenterStar_变形 | Warp `4×6` | 可选:`has_corset_ornaments` | `D_V22_Torso_Yaw` → 网格:V33_Corset_CenterStar | `[1014.0,1154.0,1198.0,1419.5]` (`184.0×265.5`) | `torso`: `[-0.16, +0.16, +0.19, +0.49]` | `ParamChestX`:['-10', '0', '10']; `ParamPelvisX`:['-10', '0', '10']; `ParamBodyLean`:['-10', '0', '10'] |
| 31 | `D_V33_Sh_CorsetStarOnArch` | V33_Sh_CorsetStarOnArch_变形 | Warp `8×6` | **必选** | `D_V22_Torso_Yaw` → 网格:V33_Sh_CorsetStarOnArch | `[1010.5,1171.0,1201.0,1369.5]` (`190.5×198.5`) | `torso`: `[-0.17, +0.18, +0.19, +0.43]` | `ParamChestX`:['-10', '0', '10']; `ParamPelvisX`:['-10', '0', '10']; `ParamBodyLean`:['-10', '0', '10'] |
| 32 | `D_V33_Corset_SideStarL` | V33_Corset_SideStarL_变形 | Warp `4×6` | 可选:`has_corset_ornaments` | `D_V22_Torso_Yaw` → 网格:V33_Corset_SideStarL | `[881.0,1338.0,986.5,1467.0]` (`105.5×129.0`) | `torso`: `[-0.42, +0.39, -0.22, +0.55]` | `ParamChestX`:['-10', '0', '10']; `ParamPelvisX`:['-10', '0', '10']; `ParamBodyLean`:['-10', '0', '10'] |
| 33 | `D_V33_Corset_SideStarR` | V33_Corset_SideStarR_变形 | Warp `4×6` | 可选:`has_corset_ornaments` | `D_V22_Torso_Yaw` → 网格:V33_Corset_SideStarR | `[1224.5,1338.5,1331.0,1468.0]` (`106.5×129.5`) | `torso`: `[+0.24, +0.39, +0.44, +0.55]` | `ParamChestX`:['-10', '0', '10']; `ParamPelvisX`:['-10', '0', '10']; `ParamBodyLean`:['-10', '0', '10'] |
| 34 | `D_V33_Corset_Arch` | V33_Corset_Arch_变形 | Warp `8×6` | **必选** | `D_V22_Torso_Yaw` → 子容器:`D_V34_Roll_CorsetArch` / 网格:V34_Mask_CorsetArch,V34_CylSh_CorsetArch_L等6层 | `[891.0,1183.0,1325.5,1441.5]` (`434.5×258.5`) | `torso`: `[-0.40, +0.20, +0.43, +0.51]` | `ParamChestX`:['-10', '0', '10']; `ParamPelvisX`:['-10', '0', '10']; `ParamBodyLean`:['-10', '0', '10'] |
| 35 | `D_V33_Sh_CorsetArchOnTails` | V33_Sh_CorsetArchOnTails_变形 | Warp `8×10` | **必选** | `D_V22_Torso_Yaw` → 网格:V33_Sh_CorsetArchOnTails | `[889.5,1215.0,1323.5,1452.5]` (`434.0×237.5`) | `torso`: `[-0.40, +0.24, +0.42, +0.53]` | `ParamChestX`:['-10', '0', '10']; `ParamPelvisX`:['-10', '0', '10']; `ParamBodyLean`:['-10', '0', '10'] |
| 36 | `D_V33_Corset_TailL` | V33_Corset_TailL_变形 | Warp `8×10` | 可选:`has_corset_ornaments` | `D_V22_Torso_Yaw` → 网格:V33_Corset_TailL | `[679.0,1228.5,1091.5,1823.0]` (`412.5×594.5`) | `torso`: `[-0.80, +0.25, -0.02, +0.98]` | `ParamChestX`:['-10', '0', '10']; `ParamPelvisX`:['-10', '0', '10']; `ParamBodyLean`:['-10', '0', '10'] |
| 37 | `D_V33_Corset_TailR` | V33_Corset_TailR_变形 | Warp `8×10` | 可选:`has_corset_ornaments` | `D_V22_Torso_Yaw` → 网格:V33_Corset_TailR | `[1118.5,1226.5,1519.0,1810.0]` (`400.5×583.5`) | `torso`: `[+0.04, +0.25, +0.80, +0.96]` | `ParamChestX`:['-10', '0', '10']; `ParamPelvisX`:['-10', '0', '10']; `ParamBodyLean`:['-10', '0', '10'] |
| 38 | `D_V34_Roll_CorsetArch` | V34_3D滚动_CorsetArch | Warp `10×6` | 可选:`has_v34_roll_textures` | `D_V33_Corset_Arch` → 网格:V34_3D卷绕_CorsetArch | `[785.0,1185.5,1420.5,1435.0]` (`635.5×249.5`) | `torso`: `[-0.60, +0.20, +0.61, +0.51]` | `ParamChestX`:['-10', '-5', '0', '5', '10']; `ParamBodyLean`:['-10', '0', '10'] |
| 39 | `D_V34_Roll_SkirtYoke` | V34_3D滚动_SkirtYoke | Warp `10×6` | 可选:`has_v34_roll_textures` | `D_V33_Skirt_WaistYoke` → 网格:V34_3D卷绕_SkirtYoke | `[795.0,1456.0,1417.5,1717.0]` (`622.5×261.0`) | `skirt`: `[-0.89, +0.01, +0.92, +0.24]` | `ParamPelvisX`:['-10', '-5', '0', '5', '10']; `ParamBodyLean`:['-10', '0', '10'] |
| 40 | `D_V34_Roll_SkirtApron` | V34_3D滚动_SkirtApron | Warp `10×6` | 可选:`has_v34_roll_textures` | `D_V33_Skirt_FrontApron` → 网格:V34_3D卷绕_SkirtApron | `[741.5,1433.5,1399.0,2076.0]` (`657.5×642.5`) | `skirt`: `[-1.04, -0.01, +0.87, +0.56]` | `ParamPelvisX`:['-10', '-5', '0', '5', '10']; `ParamBodyLean`:['-10', '0', '10'] |
| 41 | `D_V34_Roll_PettiUpper` | V34_3D滚动_PettiUpper | Warp `10×6` | 可选:`has_v34_roll_textures` | `D_V33_Petti_UpperTier` → 网格:V34_3D卷绕_PettiUpper | `[660.0,1457.5,1548.5,1871.0]` (`888.5×413.5`) | `skirt`: `[-1.28, +0.01, +1.30, +0.37]` | `ParamPelvisX`:['-10', '-5', '0', '5', '10']; `ParamBodyLean`:['-10', '0', '10'] |
| 42 | `D_V34_Roll_PettiLower` | V34_3D滚动_PettiLower | Warp `10×6` | 可选:`has_v34_roll_textures` | `D_V33_Petti_LowerTier` → 网格:V34_3D卷绕_PettiLower | `[465.0,1449.0,1710.5,2070.0]` (`1245.5×621.0`) | `skirt`: `[-1.85, -0.00, +1.78, +0.55]` | `ParamPelvisX`:['-10', '-5', '0', '5', '10']; `ParamBodyLean`:['-10', '0', '10'] |
| 43 | `D_V34_Roll_SleeveL` | V34_3D滚动_SleeveL | Warp `10×6` | 可选:`has_v34_roll_textures` | `D_V33_SleeveL_BlueBody` → 网格:V34_3D卷绕_SleeveL | `[250.0,1250.0,991.0,2110.0]` (`741.0×860.0`) | `arm_l`: `[-1.45, +0.32, +0.37, +1.44]` | `ParamChestX`:['-10', '-5', '0', '5', '10']; `ParamBodyLean`:['-10', '0', '10'] |
| 44 | `D_V34_Roll_SleeveR` | V34_3D滚动_SleeveR | Warp `10×6` | 可选:`has_v34_roll_textures` | `D_V33_SleeveR_BlueBody` → 网格:V34_3D卷绕_SleeveR | `[1224.5,1251.0,1951.0,2099.0]` (`726.5×848.0`) | `arm_r`: `[-0.35, +0.33, +1.44, +1.44]` | `ParamChestX`:['-10', '-5', '0', '5', '10']; `ParamBodyLean`:['-10', '0', '10'] |
| 45 | `D_V35_Roll_BodiceL` | V35_3D球面滚转_BodiceL | Warp `10×8` | 可选:`has_v34_roll_textures` | `D_V28_Bodice_L` → 网格:V35_3D卷绕_BodiceL | `[754.0,872.0,1238.0,1388.0]` (`484.0×516.0`) | `bust`: `[-0.89, -0.58, +0.33, +0.62]` | `ParamChestX`:['-10', '-5', '0', '5', '10']; `ParamBodyLean`:['-10', '0', '10'] |
| 46 | `D_V35_Roll_BodiceR` | V35_3D球面滚转_BodiceR | Warp `10×8` | 可选:`has_v34_roll_textures` | `D_V28_Bodice_R` → 网格:V35_3D卷绕_BodiceR | `[960.0,871.0,1467.0,1387.0]` (`507.0×516.0`) | `bust`: `[-0.37, -0.58, +0.91, +0.62]` | `ParamChestX`:['-10', '-5', '0', '5', '10']; `ParamBodyLean`:['-10', '0', '10'] |
| 47 | `D_V35_Roll_CollarF` | V35_3D球面滚转_CollarF | Warp `10×8` | 可选:`has_v34_roll_textures` | `D_V28_Collar_Front` → 网格:V35_3D卷绕_CollarF | `[888.0,801.0,1335.0,990.0]` (`447.0×189.0`) | `neck`: `[-1.55, -0.12, +1.71, +0.85]` | `ParamChestX`:['-10', '-5', '0', '5', '10']; `ParamBodyLean`:['-10', '0', '10'] |
| 48 | `D_V35_BackWaistRibbon_L` | V35_后腰飘带_L | Warp `4×10` | 可选:`has_back_ribbons` | `D_V31_Skirt_BellyYaw` → 网格:V35_后腰蝴蝶结飘带_L | `[193.4,1550.4,792.8,3034.2]` (`599.4×1483.8`) | `skirt`: `[-2.64, +0.09, -0.89, +1.41]` | `ParamPelvisX`:['-10', '0', '10']; `ParamPelvisZ`:['-10', '0', '10']; `ParamPelvisY`:['-10', '0', '10'] |
| 49 | `D_V35_BackWaistRibbon_R` | V35_后腰飘带_R | Warp `4×10` | 可选:`has_back_ribbons` | `D_V31_Skirt_BellyYaw` → 网格:V35_后腰蝴蝶结飘带_R | `[1366.5,1532.4,1965.0,3016.2]` (`598.5×1483.8`) | `skirt`: `[+0.77, +0.07, +2.52, +1.39]` | `ParamPelvisX`:['-10', '0', '10']; `ParamPelvisZ`:['-10', '0', '10']; `ParamPelvisY`:['-10', '0', '10'] |

### 2. 前倾后仰专项实测位移与缩放明细（`ParamBodyLean = ±10` / `ParamLeanY` / `ParamBodyLean2`）

| ID（语义名） | 层级 | 参数极值 | 中心位移 `ctr (px / %)` 或 `dOrig / dAng` | 缩放 `sc` | 顶行 `T` / 中行 `M` / 底行 `B` (px) | 峰值 `max_px (max_pct%)` |
|---|---|---|---|---|---|---|
| `D_Pelvis_Move` (D_ROT_D_Pelvis_Move) | `GRID` | `ParamBodyLean=-10` | `dOrig=(+0.0, +10.0), dAng=+0.0°` | `1.065` | 刚体旋转 | `0.0°` |
| `D_Pelvis_Move` (D_ROT_D_Pelvis_Move) | `GRID` | `ParamBodyLean=10` | `dOrig=(+0.0, +28.0), dAng=+0.0°` | `0.940` | 刚体旋转 | `0.0°` |
| `Warp12` (D_Torso_XY) | `GRID` | `ParamBodyLean=-10` | `(+0.0, -12.0)` / `(+0.0%, -1.0%)` | `(1.00, 1.02)` | T`(+0.0,-24.0)` / M`(+0.0,-9.4)` / B`(+0.0,+0.0)` | `62.6px (4.3%)` |
| `Warp12` (D_Torso_XY) | `GRID` | `ParamBodyLean=10` | `(+0.0, +22.0)` / `(+0.0%, +1.8%)` | `(1.19, 0.96)` | T`(+0.0,+44.0)` / M`(-0.0,+16.5)` / B`(+0.0,+0.0)` | `90.5px (6.2%)` |
| `Warp12` (D_Torso_XY) | `MORPH` | `ParamLeanY=1` | `(+0.0, +7.0)` / `(+0.0%, +0.6%)` | `(1.06, 0.99)` | T`(+0.0,+14.0)` / M`(+0.0,+5.3)` / B`(+0.0,+0.0)` | `31.0px (2.1%)` |
| `Warp17` (D_Neck_XY) | `GRID` | `ParamBodyLean=-10` | `(-0.0, -23.0)` / `(-0.0%, -6.2%)` | `(0.92, 1.03)` | T`(+0.0,-28.0)` / M`(+0.0,-24.7)` / B`(+0.0,-18.0)` | `31.8px (7.1%)` |
| `Warp17` (D_Neck_XY) | `GRID` | `ParamBodyLean=10` | `(-0.0, +39.0)` / `(-0.0%, +10.6%)` | `(1.15, 0.95)` | T`(+0.0,+48.0)` / M`(+0.0,+42.0)` / B`(+0.0,+30.0)` | `51.5px (11.6%)` |
| `D_Arm_L_Shoulder` (D_ROT_D_Arm_L_Shoulder) | `GRID` | `ParamBodyLean=-10` | `dOrig=(+28.6, -25.2), dAng=+2.0°` | `0.878` | 刚体旋转 | `2.0°` |
| `D_Arm_L_Shoulder` (D_ROT_D_Arm_L_Shoulder) | `GRID` | `ParamBodyLean=10` | `dOrig=(-35.3, +40.9), dAng=-4.5°` | `1.069` | 刚体旋转 | `4.5°` |
| `D_Arm_L_Shoulder` (D_ROT_D_Arm_L_Shoulder) | `MORPH` | `ParamLeanY=1` | `dOrig=(-3.7, +8.6), dAng=-2.5°` | `0.945` | 刚体旋转 | `2.5°` |
| `D_Arm_L_Elbow` (D_ROT_D_Arm_L_Elbow) | `GRID` | `ParamBodyLean=-10` | `dOrig=(+0.0, +0.0), dAng=+1.5°` | `1.000` | 刚体旋转 | `1.5°` |
| `D_Arm_L_Elbow` (D_ROT_D_Arm_L_Elbow) | `GRID` | `ParamBodyLean=10` | `dOrig=(+0.0, +0.0), dAng=-2.0°` | `1.000` | 刚体旋转 | `2.0°` |
| `D_Arm_L_Wrist` (D_ROT_D_Arm_L_Wrist) | `GRID` | `ParamBodyLean=-10` | `dOrig=(+0.0, +0.0), dAng=+2.0°` | `1.000` | 刚体旋转 | `2.0°` |
| `D_Arm_L_Wrist` (D_ROT_D_Arm_L_Wrist) | `GRID` | `ParamBodyLean=10` | `dOrig=(+0.0, +0.0), dAng=-3.0°` | `1.000` | 刚体旋转 | `3.0°` |
| `D_Arm_R_Shoulder` (D_ROT_D_Arm_R_Shoulder) | `GRID` | `ParamBodyLean=-10` | `dOrig=(-31.6, -20.3), dAng=-2.0°` | `0.878` | 刚体旋转 | `2.0°` |
| `D_Arm_R_Shoulder` (D_ROT_D_Arm_R_Shoulder) | `GRID` | `ParamBodyLean=10` | `dOrig=(+36.1, +45.8), dAng=+4.5°` | `1.069` | 刚体旋转 | `4.5°` |
| `D_Arm_R_Shoulder` (D_ROT_D_Arm_R_Shoulder) | `MORPH` | `ParamLeanY=1` | `dOrig=(+3.2, +13.6), dAng=+2.5°` | `0.945` | 刚体旋转 | `2.5°` |
| `D_Arm_R_Elbow` (D_ROT_D_Arm_R_Elbow) | `GRID` | `ParamBodyLean=-10` | `dOrig=(+0.0, +0.0), dAng=-1.5°` | `1.000` | 刚体旋转 | `1.5°` |
| `D_Arm_R_Elbow` (D_ROT_D_Arm_R_Elbow) | `GRID` | `ParamBodyLean=10` | `dOrig=(+0.0, +0.0), dAng=+2.0°` | `1.000` | 刚体旋转 | `2.0°` |
| `D_Arm_R_Wrist` (D_ROT_D_Arm_R_Wrist) | `GRID` | `ParamBodyLean=-10` | `dOrig=(+0.0, +0.0), dAng=-2.0°` | `1.000` | 刚体旋转 | `2.0°` |
| `D_Arm_R_Wrist` (D_ROT_D_Arm_R_Wrist) | `GRID` | `ParamBodyLean=10` | `dOrig=(+0.0, +0.0), dAng=+3.0°` | `1.000` | 刚体旋转 | `3.0°` |
| `D_Head_Z` (D_ROT_D_Head_Z) | `GRID` | `ParamBodyLean=-10` | `dOrig=(+0.0, -26.0), dAng=+0.0°` | `0.850` | 刚体旋转 | `0.0°` |
| `D_Head_Z` (D_ROT_D_Head_Z) | `GRID` | `ParamBodyLean=10` | `dOrig=(+0.0, +56.0), dAng=+0.0°` | `1.213` | 刚体旋转 | `0.0°` |
| `D_Head_Z` (D_ROT_D_Head_Z) | `MORPH` | `ParamLeanY=1` | `dOrig=(+0.0, +12.0), dAng=+0.0°` | `1.050` | 刚体旋转 | `0.0°` |
| `D_V12_Head_LeanComp` (D_V12_Head_LeanComp) | 静态/零增量 | — | `(0, 0)` | `(1.00, 1.00)` | 透传父容器或占位 | `0.0px (0.0%)` |
| `D_V23_Neck_Bone` (D_V23_颈部骨架) | `MORPH` | `ParamLeanY=1` | `dOrig=(+0.0, +10.0), dAng=+0.0°` | `1.020` | 刚体旋转 | `0.0°` |
| `D_V25_Leg_L_Inner` (D_V25_左腿内曲面(6x24_转向)) | `GRID` | `ParamBodyLean=-10` | `(-10.8, -1.4)` / `(-2.3%, -0.1%)` | `(1.06, 1.00)` | T`(-10.8,-2.8)` / M`(-4.4,+20.8)` / B`(+0.0,+0.0)` | `34.3px (1.6%)` |
| `D_V25_Leg_L_Inner` (D_V25_左腿内曲面(6x24_转向)) | `GRID` | `ParamBodyLean=10` | `(+0.0, +19.9)` / `(+0.0%, +1.0%)` | `(1.00, 0.98)` | T`(+9.9,+39.9)` / M`(+4.1,+4.5)` / B`(+0.0,+0.0)` | `46.4px (2.2%)` |
| `D_V25_Leg_R_Inner` (D_V25_右腿内曲面(6x24_转向)) | `GRID` | `ParamBodyLean=-10` | `(+14.9, -1.2)` / `(+2.7%, -0.1%)` | `(1.06, 1.00)` | T`(+14.9,-2.4)` / M`(+6.1,+20.7)` / B`(+0.0,+0.0)` | `38.4px (1.8%)` |
| `D_V25_Leg_R_Inner` (D_V25_右腿内曲面(6x24_转向)) | `GRID` | `ParamBodyLean=10` | `(+0.0, +19.7)` / `(+0.0%, +0.9%)` | `(1.00, 0.98)` | T`(-13.8,+39.4)` / M`(-5.6,+4.5)` / B`(+0.0,+0.0)` | `49.5px (2.3%)` |
| `D_V28_Collar_Front` (D_V29_连贯立领前片3D(6x4)) | `GRID` | `ParamBodyLean=-10` | `(+0.0, -2.5)` / `(+0.0%, -1.4%)` | `(0.99, 0.99)` | T`(-0.0,-2.0)` / M`(+0.0,-2.5)` / B`(-0.0,-3.0)` | `3.1px (1.0%)` |
| `D_V28_Collar_Front` (D_V29_连贯立领前片3D(6x4)) | `GRID` | `ParamBodyLean=10` | `(+0.0, +4.5)` / `(+0.0%, +2.5%)` | `(1.01, 1.01)` | T`(-0.0,+3.4)` / M`(+0.0,+4.5)` / B`(-0.0,+5.6)` | `5.8px (1.8%)` |
| `D_V28_Collar_Front` (D_V29_连贯立领前片3D(6x4)) | `MORPH` | `ParamLeanY=1` | `(+0.0, +5.0)` / `(+0.0%, +2.8%)` | `(1.06, 1.01)` | T`(-0.0,+4.0)` / M`(+0.0,+5.0)` / B`(-0.0,+6.0)` | `9.8px (3.1%)` |
| `D_V28_Collar_Back` (D_V29_立领后内壁3D(6x4)) | `GRID` | `ParamBodyLean=-10` | `(-0.0, +3.4)` / `(-0.0%, +2.7%)` | `(1.00, 1.01)` | T`(-0.0,+3.6)` / M`(-0.0,+3.4)` / B`(+0.0,+3.3)` | `4.7px (2.1%)` |
| `D_V28_Collar_Back` (D_V29_立领后内壁3D(6x4)) | `GRID` | `ParamBodyLean=10` | `(-0.0, -4.1)` / `(-0.0%, -3.3%)` | `(1.01, 1.03)` | T`(-0.0,-4.6)` / M`(-0.0,-4.2)` / B`(+0.0,-3.8)` | `5.9px (2.7%)` |
| `D_V28_Collar_Back` (D_V29_立领后内壁3D(6x4)) | `MORPH` | `ParamLeanY=1` | `(-0.0, +3.5)` / `(-0.0%, +2.8%)` | `(1.04, 1.01)` | T`(+0.0,+3.0)` / M`(-0.0,+3.5)` / B`(+0.0,+4.0)` | `5.4px (2.5%)` |
| `D_V28_Bodice_L` (D_V29_独立左挂脖胸衣3D(6x8)) | `GRID` | `ParamBodyLean=-10` | `(-0.0, -3.5)` / `(-0.0%, -0.8%)` | `(0.99, 0.99)` | T`(-0.0,-1.2)` / M`(-0.0,-3.5)` / B`(-0.0,-5.8)` | `6.3px (0.9%)` |
| `D_V28_Bodice_L` (D_V29_独立左挂脖胸衣3D(6x8)) | `GRID` | `ParamBodyLean=10` | `(-0.0, +7.5)` / `(-0.0%, +1.6%)` | `(1.02, 1.02)` | T`(+0.0,+1.8)` / M`(-0.0,+7.5)` / B`(-0.0,+13.2)` | `14.5px (2.2%)` |
| `D_V28_Bodice_R` (D_V29_独立右挂脖胸衣3D(6x8)) | `GRID` | `ParamBodyLean=-10` | `(-0.0, -3.5)` / `(-0.0%, -0.8%)` | `(0.99, 0.99)` | T`(-0.0,-1.2)` / M`(-0.0,-3.5)` / B`(-0.0,-5.8)` | `6.3px (0.9%)` |
| `D_V28_Bodice_R` (D_V29_独立右挂脖胸衣3D(6x8)) | `GRID` | `ParamBodyLean=10` | `(-0.0, +7.5)` / `(-0.0%, +1.6%)` | `(1.02, 1.02)` | T`(+0.0,+1.8)` / M`(-0.0,+7.5)` / B`(-0.0,+13.2)` | `14.5px (2.2%)` |
| `D_V28_Pendant` (D_V29_连体三段星钻项链3D(4x8)) | `GRID` | `ParamBodyLean=-10` | `(+0.0, -2.5)` / `(+0.0%, -0.8%)` | `(1.00, 1.00)` | T`(+0.0,-2.5)` / M`(+0.0,-2.5)` / B`(+0.0,-2.5)` | `2.5px (0.7%)` |
| `D_V28_Pendant` (D_V29_连体三段星钻项链3D(4x8)) | `GRID` | `ParamBodyLean=10` | `(+0.0, +5.0)` / `(+0.0%, +1.6%)` | `(1.00, 1.00)` | T`(-0.0,+5.0)` / M`(+0.0,+5.0)` / B`(-0.0,+5.0)` | `5.0px (1.4%)` |
| `D_V28_Waistband` (D_V28_紫色束腰带3D扭转(8x6)) | `GRID` | `ParamBodyLean=-10` | `(+0.0, -2.5)` / `(+0.0%, -0.3%)` | `(0.99, 0.99)` | T`(+0.0,+1.5)` / M`(-0.0,-2.5)` / B`(+0.0,-6.5)` | `7.4px (0.6%)` |
| `D_V28_Waistband` (D_V28_紫色束腰带3D扭转(8x6)) | `GRID` | `ParamBodyLean=10` | `(+0.0, +0.3)` / `(+0.0%, +0.0%)` | `(1.02, 1.01)` | T`(-0.0,-3.4)` / M`(-0.0,+3.2)` / B`(+0.0,+4.0)` | `7.8px (0.6%)` |
| `D_V28_Sleeve_L_Back` (D_V28_左宽袖后内壁3D(6x10)) | `MORPH` | `ParamLeanY=1` | `(+0.0, +16.0)` / `(+0.0%, +1.2%)` | `(1.00, 1.01)` | T`(+0.0,+8.0)` / M`(+0.0,+16.0)` / B`(+0.0,+24.0)` | `32.8px (2.2%)` |
| `D_V28_Sleeve_R_Back` (D_V28_右宽袖后内壁3D(6x10)) | `MORPH` | `ParamLeanY=1` | `(+0.0, +16.0)` / `(+0.0%, +1.2%)` | `(1.00, 1.01)` | T`(+0.0,+8.0)` / M`(+0.0,+16.0)` / B`(+0.0,+24.0)` | `32.5px (2.2%)` |
| `D_V28_Petticoat_Back` (D_V28_白衬裙后内壁3D反相(10x8)) | `MORPH` | `ParamLeanY=1` | `(+0.0, -3.0)` / `(+0.0%, -0.4%)` | `(1.00, 0.99)` | T`(+0.0,+0.0)` / M`(-0.0,-1.5)` / B`(-0.0,-6.0)` | `10.9px (0.8%)` |
| `D_V28_Coattail_L` (D_V28_左裙燕尾反相S浪(6x12)) | `MORPH` | `ParamLeanY=1` | `(+0.0, -4.0)` / `(+0.0%, -0.4%)` | `(1.00, 0.99)` | T`(+0.0,+0.0)` / M`(-0.0,-3.1)` / B`(+0.0,-8.0)` | `12.1px (0.9%)` |
| `D_V28_Coattail_R` (D_V28_右裙燕尾反相S浪(6x12)) | `MORPH` | `ParamLeanY=1` | `(-0.0, -4.0)` / `(-0.0%, -0.4%)` | `(1.00, 0.99)` | T`(+0.0,+0.0)` / M`(+0.0,-3.4)` / B`(+0.0,-8.0)` | `11.6px (0.9%)` |
| `D_V31_Skirt_BellySpine` (D_V31_裙腰贴合小腹脊柱弯曲(12x16)) | `GRID` | `ParamBodyLean=-10` | `(+0.0, -3.3)` / `(+0.0%, -0.3%)` | `(1.00, 1.00)` | T`(+0.0,-6.6)` / M`(+0.0,+0.0)` / B`(+0.0,+0.0)` | `33.5px (1.6%)` |
| `D_V31_Skirt_BellySpine` (D_V31_裙腰贴合小腹脊柱弯曲(12x16)) | `GRID` | `ParamBodyLean=10` | `(-0.0, +5.7)` / `(-0.0%, +0.4%)` | `(1.06, 0.99)` | T`(-0.0,+11.4)` / M`(+0.0,+0.0)` / B`(+0.0,+0.0)` | `46.3px (2.3%)` |
| `D_V31_Skirt_BellySpine` (D_V31_裙腰贴合小腹脊柱弯曲(12x16)) | `MORPH` | `ParamLeanY=1` | `(+0.0, +2.2)` / `(+0.0%, +0.2%)` | `(1.00, 1.00)` | T`(+0.0,+4.3)` / M`(+0.0,+0.0)` / B`(+0.0,+0.0)` | `4.5px (0.2%)` |
| `D_V33_Necklace_TopClasp` (V33_Necklace_TopClasp_变形) | `GRID` | `ParamBodyLean=-10` | `(-0.0, -2.4)` / `(-0.0%, -2.2%)` | `(0.99, 0.99)` | T`(-0.0,-1.9)` / M`(-0.0,-2.4)` / B`(-0.0,-2.8)` | `2.8px (2.0%)` |
| `D_V33_Necklace_TopClasp` (V33_Necklace_TopClasp_变形) | `GRID` | `ParamBodyLean=10` | `(+0.0, +4.7)` / `(+0.0%, +4.5%)` | `(1.01, 1.01)` | T`(+0.0,+3.9)` / M`(+0.0,+4.7)` / B`(+0.0,+5.5)` | `5.6px (4.1%)` |
| `D_V33_Necklace_MidStar` (V33_Necklace_MidStar_变形) | `GRID` | `ParamBodyLean=-10` | `(+0.0, -2.9)` / `(+0.0%, -1.7%)` | `(0.99, 0.99)` | T`(+0.0,-2.2)` / M`(+0.0,-2.9)` / B`(+0.0,-3.6)` | `3.6px (1.5%)` |
| `D_V33_Necklace_MidStar` (V33_Necklace_MidStar_变形) | `GRID` | `ParamBodyLean=10` | `(-0.0, +5.8)` / `(-0.0%, +3.4%)` | `(1.01, 1.01)` | T`(-0.0,+4.5)` / M`(-0.0,+5.8)` / B`(-0.0,+7.0)` | `7.1px (3.0%)` |
| `D_V33_Necklace_BotStar` (V33_Necklace_BotStar_变形) | `GRID` | `ParamBodyLean=-10` | `(+0.0, -3.7)` / `(+0.0%, -2.1%)` | `(0.99, 0.99)` | T`(+0.0,-3.0)` / M`(+0.0,-3.7)` / B`(+0.0,-4.4)` | `4.5px (1.8%)` |
| `D_V33_Necklace_BotStar` (V33_Necklace_BotStar_变形) | `GRID` | `ParamBodyLean=10` | `(-0.0, +7.3)` / `(-0.0%, +4.2%)` | `(1.01, 1.01)` | T`(-0.0,+6.0)` / M`(-0.0,+7.3)` / B`(-0.0,+8.6)` | `8.7px (3.6%)` |
| `D_V33_Corset_CenterStar` (V33_Corset_CenterStar_变形) | `GRID` | `ParamBodyLean=-10` | `(-0.0, -2.5)` / `(-0.0%, -0.9%)` | `(0.99, 0.99)` | T`(-0.0,-1.4)` / M`(-0.0,-2.5)` / B`(-0.0,-3.5)` | `3.6px (1.1%)` |
| `D_V33_Corset_CenterStar` (V33_Corset_CenterStar_变形) | `GRID` | `ParamBodyLean=10` | `(+0.0, +4.4)` / `(+0.0%, +1.7%)` | `(1.02, 1.02)` | T`(+0.0,+2.1)` / M`(+0.0,+4.4)` / B`(+0.0,+6.8)` | `7.0px (2.2%)` |
| `D_V33_Sh_CorsetStarOnArch` (V33_Sh_CorsetStarOnArch_变形) | `GRID` | `ParamBodyLean=-10` | `(-0.0, -2.4)` / `(-0.0%, -1.2%)` | `(0.99, 0.99)` | T`(-0.0,-1.6)` / M`(-0.0,-2.4)` / B`(-0.0,-3.2)` | `3.3px (1.2%)` |
| `D_V33_Sh_CorsetStarOnArch` (V33_Sh_CorsetStarOnArch_变形) | `GRID` | `ParamBodyLean=10` | `(+0.0, +4.3)` / `(+0.0%, +2.2%)` | `(1.02, 1.02)` | T`(+0.0,+2.5)` / M`(+0.0,+4.3)` / B`(+0.0,+6.1)` | `6.3px (2.3%)` |
| `D_V33_Corset_SideStarL` (V33_Corset_SideStarL_变形) | `GRID` | `ParamBodyLean=-10` | `(-0.0, -2.5)` / `(-0.0%, -1.9%)` | `(0.99, 0.99)` | T`(-0.0,-2.0)` / M`(-0.0,-2.5)` / B`(-0.0,-3.0)` | `3.0px (1.8%)` |
| `D_V33_Corset_SideStarL` (V33_Corset_SideStarL_变形) | `GRID` | `ParamBodyLean=10` | `(+0.0, +4.5)` / `(+0.0%, +3.5%)` | `(1.02, 1.02)` | T`(+0.0,+3.3)` / M`(+0.0,+4.5)` / B`(+0.0,+5.6)` | `5.7px (3.4%)` |
| `D_V33_Corset_SideStarR` (V33_Corset_SideStarR_变形) | `GRID` | `ParamBodyLean=-10` | `(+0.0, -2.5)` / `(+0.0%, -1.9%)` | `(0.99, 0.99)` | T`(+0.0,-2.0)` / M`(+0.0,-2.5)` / B`(+0.0,-3.0)` | `3.0px (1.8%)` |
| `D_V33_Corset_SideStarR` (V33_Corset_SideStarR_变形) | `GRID` | `ParamBodyLean=10` | `(-0.0, +4.5)` / `(-0.0%, +3.4%)` | `(1.02, 1.02)` | T`(-0.0,+3.3)` / M`(-0.0,+4.5)` / B`(-0.0,+5.6)` | `5.7px (3.4%)` |
| `D_V33_Corset_Arch` (V33_Corset_Arch_变形) | `GRID` | `ParamBodyLean=-10` | `(-0.1, -2.5)` / `(-0.0%, -1.0%)` | `(0.99, 1.00)` | T`(-0.1,-2.5)` / M`(-0.1,-2.5)` / B`(-0.1,-2.5)` | `3.1px (0.6%)` |
| `D_V33_Corset_Arch` (V33_Corset_Arch_变形) | `GRID` | `ParamBodyLean=10` | `(+0.1, +4.5)` / `(+0.0%, +1.7%)` | `(1.02, 1.00)` | T`(+0.1,+4.5)` / M`(+0.1,+4.5)` / B`(+0.1,+4.5)` | `6.1px (1.2%)` |
| `D_V33_Sh_CorsetArchOnTails` (V33_Sh_CorsetArchOnTails_变形) | `GRID` | `ParamBodyLean=-10` | `(-0.1, -2.5)` / `(-0.0%, -1.1%)` | `(0.99, 1.00)` | T`(-0.1,-2.5)` / M`(-0.1,-2.5)` / B`(-0.1,-2.5)` | `3.1px (0.6%)` |
| `D_V33_Sh_CorsetArchOnTails` (V33_Sh_CorsetArchOnTails_变形) | `GRID` | `ParamBodyLean=10` | `(+0.1, +4.5)` / `(+0.0%, +1.9%)` | `(1.02, 1.00)` | T`(+0.1,+4.5)` / M`(+0.1,+4.5)` / B`(+0.1,+4.5)` | `6.0px (1.2%)` |
| `D_V33_Corset_TailL` (V33_Corset_TailL_变形) | `GRID` | `ParamBodyLean=-10` | `(+0.2, -2.5)` / `(+0.1%, -0.4%)` | `(0.99, 1.00)` | T`(+0.2,-2.5)` / M`(+0.2,-2.5)` / B`(+0.2,-2.5)` | `3.1px (0.4%)` |
| `D_V33_Corset_TailL` (V33_Corset_TailL_变形) | `GRID` | `ParamBodyLean=10` | `(-0.5, +4.5)` / `(-0.1%, +0.8%)` | `(1.02, 1.00)` | T`(-0.5,+4.5)` / M`(-0.5,+4.5)` / B`(-0.5,+4.5)` | `6.2px (0.9%)` |
| `D_V33_Corset_TailR` (V33_Corset_TailR_变形) | `GRID` | `ParamBodyLean=-10` | `(-0.2, -2.5)` / `(-0.0%, -0.4%)` | `(0.99, 1.00)` | T`(-0.2,-2.5)` / M`(-0.2,-2.5)` / B`(-0.2,-2.5)` | `3.1px (0.4%)` |
| `D_V33_Corset_TailR` (V33_Corset_TailR_变形) | `GRID` | `ParamBodyLean=10` | `(+0.4, +4.5)` / `(+0.1%, +0.8%)` | `(1.02, 1.00)` | T`(+0.4,+4.5)` / M`(+0.4,+4.5)` / B`(+0.4,+4.5)` | `6.1px (0.9%)` |
| `D_V34_Roll_CorsetArch` (V34_3D滚动_CorsetArch) | `GRID` | `ParamBodyLean=-10` | `(+0.0, -5.5)` / `(+0.0%, -2.2%)` | `(1.00, 1.04)` | T`(+0.0,-3.9)` / M`(+0.0,-3.9)` / B`(+0.0,-3.9)` | `11.0px (1.6%)` |
| `D_V34_Roll_CorsetArch` (V34_3D滚动_CorsetArch) | `GRID` | `ParamBodyLean=10` | `(+0.0, +5.5)` / `(+0.0%, +2.2%)` | `(1.00, 1.04)` | T`(+0.0,+3.9)` / M`(+0.0,+3.9)` / B`(+0.0,+3.9)` | `11.0px (1.6%)` |
| `D_V34_Roll_SkirtYoke` (V34_3D滚动_SkirtYoke) | `GRID` | `ParamBodyLean=-10` | `(+0.0, -0.1)` / `(+0.0%, -0.1%)` | `(1.00, 1.00)` | T`(-0.0,-0.1)` / M`(-0.0,-1.5)` / B`(+0.0,-2.5)` | `5.0px (0.7%)` |
| `D_V34_Roll_SkirtYoke` (V34_3D滚动_SkirtYoke) | `GRID` | `ParamBodyLean=10` | `(+0.0, +2.5)` / `(+0.0%, +1.0%)` | `(1.00, 1.02)` | T`(-0.0,+0.1)` / M`(-0.0,+1.5)` / B`(+0.0,+2.5)` | `5.0px (0.7%)` |
| `D_V34_Roll_SkirtApron` (V34_3D滚动_SkirtApron) | `GRID` | `ParamBodyLean=-10` | `(+0.0, -5.5)` / `(+0.0%, -0.9%)` | `(1.00, 1.02)` | T`(+0.0,-3.9)` / M`(+0.0,-3.9)` / B`(+0.0,-3.9)` | `11.0px (1.2%)` |
| `D_V34_Roll_SkirtApron` (V34_3D滚动_SkirtApron) | `GRID` | `ParamBodyLean=10` | `(+0.0, +5.5)` / `(+0.0%, +0.9%)` | `(1.00, 1.02)` | T`(+0.0,+3.9)` / M`(+0.0,+3.9)` / B`(+0.0,+3.9)` | `11.0px (1.2%)` |
| `D_V34_Roll_PettiUpper` (V34_3D滚动_PettiUpper) | `GRID` | `ParamBodyLean=-10` | `(+0.0, -5.5)` / `(+0.0%, -1.3%)` | `(1.00, 1.03)` | T`(+0.0,-5.8)` / M`(-0.0,-5.8)` / B`(+0.0,-5.8)` | `11.0px (1.1%)` |
| `D_V34_Roll_PettiUpper` (V34_3D滚动_PettiUpper) | `GRID` | `ParamBodyLean=10` | `(+0.0, +5.5)` / `(+0.0%, +1.3%)` | `(1.00, 1.03)` | T`(+0.0,+5.8)` / M`(-0.0,+5.8)` / B`(+0.0,+5.8)` | `11.0px (1.1%)` |
| `D_V34_Roll_PettiLower` (V34_3D滚动_PettiLower) | `GRID` | `ParamBodyLean=-10` | `(+0.0, -5.5)` / `(+0.0%, -0.9%)` | `(1.00, 1.02)` | T`(+0.0,-5.2)` / M`(-0.0,-5.2)` / B`(+0.0,-5.2)` | `11.0px (0.8%)` |
| `D_V34_Roll_PettiLower` (V34_3D滚动_PettiLower) | `GRID` | `ParamBodyLean=10` | `(+0.0, +5.5)` / `(+0.0%, +0.9%)` | `(1.00, 1.02)` | T`(+0.0,+5.2)` / M`(+0.0,+5.2)` / B`(+0.0,+5.2)` | `11.0px (0.8%)` |
| `D_V34_Roll_SleeveL` (V34_3D滚动_SleeveL) | `GRID` | `ParamBodyLean=-10` | `(+0.0, -5.5)` / `(+0.0%, -0.6%)` | `(1.00, 1.01)` | T`(+0.0,-4.0)` / M`(-0.0,-4.0)` / B`(+0.0,-4.0)` | `11.0px (1.0%)` |
| `D_V34_Roll_SleeveL` (V34_3D滚动_SleeveL) | `GRID` | `ParamBodyLean=10` | `(+0.0, +5.5)` / `(+0.0%, +0.6%)` | `(1.00, 1.01)` | T`(+0.0,+4.0)` / M`(-0.0,+4.0)` / B`(+0.0,+4.0)` | `11.0px (1.0%)` |
| `D_V34_Roll_SleeveR` (V34_3D滚动_SleeveR) | `GRID` | `ParamBodyLean=-10` | `(+0.0, -5.5)` / `(+0.0%, -0.6%)` | `(1.00, 1.01)` | T`(+0.0,-4.0)` / M`(+0.0,-4.0)` / B`(-0.0,-4.0)` | `11.0px (1.0%)` |
| `D_V34_Roll_SleeveR` (V34_3D滚动_SleeveR) | `GRID` | `ParamBodyLean=10` | `(+0.0, +5.5)` / `(+0.0%, +0.6%)` | `(1.00, 1.01)` | T`(+0.0,+4.0)` / M`(+0.0,+4.0)` / B`(+0.0,+4.0)` | `11.0px (1.0%)` |
| `D_V35_Roll_BodiceL` (V35_3D球面滚转_BodiceL) | `GRID` | `ParamBodyLean=-10` | `(+0.0, -0.9)` / `(+0.0%, -0.2%)` | `(1.00, 1.00)` | T`(+0.0,-0.6)` / M`(-0.0,-2.1)` / B`(+0.0,-2.8)` | `7.9px (1.1%)` |
| `D_V35_Roll_BodiceL` (V35_3D球面滚转_BodiceL) | `GRID` | `ParamBodyLean=10` | `(+0.0, +3.9)` / `(+0.0%, +0.8%)` | `(1.00, 1.01)` | T`(+0.0,+0.6)` / M`(-0.0,+2.1)` / B`(+0.0,+2.8)` | `7.9px (1.1%)` |
| `D_V35_Roll_BodiceR` (V35_3D球面滚转_BodiceR) | `GRID` | `ParamBodyLean=-10` | `(+0.0, -0.9)` / `(+0.0%, -0.2%)` | `(1.00, 1.00)` | T`(+0.0,-0.6)` / M`(+0.0,-2.1)` / B`(+0.0,-2.8)` | `7.9px (1.1%)` |
| `D_V35_Roll_BodiceR` (V35_3D球面滚转_BodiceR) | `GRID` | `ParamBodyLean=10` | `(+0.0, +3.9)` / `(+0.0%, +0.8%)` | `(1.00, 1.01)` | T`(+0.0,+0.6)` / M`(+0.0,+2.1)` / B`(+0.0,+2.8)` | `7.9px (1.1%)` |
| `D_V35_Roll_CollarF` (V35_3D球面滚转_CollarF) | `GRID` | `ParamBodyLean=-10` | `(+0.0, -4.0)` / `(+0.0%, -2.1%)` | `(1.00, 1.04)` | T`(+0.0,-2.6)` / M`(+0.0,-2.6)` / B`(+0.0,-2.6)` | `8.0px (1.6%)` |
| `D_V35_Roll_CollarF` (V35_3D球面滚转_CollarF) | `GRID` | `ParamBodyLean=10` | `(+0.0, +4.0)` / `(+0.0%, +2.1%)` | `(1.00, 1.04)` | T`(+0.0,+2.6)` / M`(+0.0,+2.6)` / B`(+0.0,+2.6)` | `8.0px (1.6%)` |
| `D_V35_BackWaistRibbon_L` (V35_后腰飘带_L) | `MORPH` | `ParamBodyLean2=-10` | `(+9.0, +8.0)` / `(+1.5%, +0.5%)` | `(1.03, 1.01)` | T`(+0.0,+0.0)` / M`(+7.8,+7.0)` / B`(+18.0,+16.0)` | `24.1px (1.5%)` |
| `D_V35_BackWaistRibbon_L` (V35_后腰飘带_L) | `MORPH` | `ParamBodyLean2=10` | `(-9.0, -8.0)` / `(-1.5%, -0.5%)` | `(1.03, 0.99)` | T`(+0.0,+0.0)` / M`(-7.8,-7.0)` / B`(-18.0,-16.0)` | `24.1px (1.5%)` |
| `D_V35_BackWaistRibbon_R` (V35_后腰飘带_R) | `MORPH` | `ParamBodyLean2=-10` | `(-9.0, +8.0)` / `(-1.5%, +0.5%)` | `(1.03, 1.01)` | T`(+0.0,+0.0)` / M`(-7.8,+7.0)` / B`(-18.0,+16.0)` | `24.1px (1.5%)` |
| `D_V35_BackWaistRibbon_R` (V35_后腰飘带_R) | `MORPH` | `ParamBodyLean2=10` | `(+9.0, -8.0)` / `(+1.5%, -0.5%)` | `(1.03, 0.99)` | T`(+0.0,+0.0)` / M`(+7.8,-7.0)` / B`(+18.0,-16.0)` | `24.1px (1.5%)` |

---

## 六、前倾后仰跨模型迁移实操指南

### 1. 透视缩放比 `sc` 跨模型守恒，仅像素平移量 `dY` 随局部锚框缩放
- **核心定律**：前倾（`ParamBodyLean = +10`）逼近镜头、后仰（`ParamBodyLean = -10`）远离镜头产生的**近大远小缩放比**是纯粹的光学透视比，**与画布像素尺寸、角色头身比完全无关**：
  - `D_Pelvis_Move`（靠近旋转支点，距镜头变化小）：后仰 `sc = 1.065`（微显高挺）、前倾 `sc = 0.940`（胯略后收退远）；
  - `D_Head_Z`（位于杠杆最远端，距镜头变化最大）：后仰 `sc = 0.850`（头远缩小 15%）、前倾 **`sc = 1.213`**（头近放大 21.3%）！
  - `D_Arm_L/R_Shoulder`：前倾时肩膀略向前下沉并微微放大，后仰时向后收窄。
- **平移量缩放**：仅将 `D_Head_Z` 的 `dOrig = (0, -26 / +56)` 按目标角色的 `head` 锚框 `sy` 等比缩放，将 `D_V25_Leg_L/R_Inner` 顶行 `ParamBodyLean=+10 → dY=+39.9px` 按目标 `leg` 锚框 `sy` 缩放（脚底恒为 `0.0px`）。

### 2. 不同画幅与体型的专项适配
- **半身立绘（腰/胸以上）**：无需把前倾缩放全压在 `D_Pelvis_Move` 上，直接保留 `D_Torso_Z` + `D_V22_Torso_Yaw` + `D_V23_Neck_Bone` + `D_Head_Z` 4 级链，且前倾最大缩放可温和收束至 **`1.14×`** 防止头部贴出画布顶边。
- **Q 版 3 头身角色**：由于 Q 版头身杠杆短，`D_Head_Z` 前倾 `sc` 建议从 `1.213` 回调到 **`1.12~1.15`**，避免头大过屏幕；同时 `D_V25_Leg_L/R_Inner` 的前倾上端位移按短腿比例缩至 `~13px`。
- **长发 / 披风 / 后腰飘带防穿模**：注意表中的 `D_V35_BackWaistRibbon_L/R` 绑定了 `ParamBodyLean2 = ±10`（物理滞后微外甩 `±18px`）；若新角色有披风或及地长发，务必为其追加 `ParamBodyLean` 顶行随肩/底行反方向略拉开的重力微调，避免前倾时后摆穿过小腿。
