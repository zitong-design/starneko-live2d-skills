# 子技能 8：双臂与肩窝运动（肩峰枢轴 × 32px 腋窝溶边 × 三段长鞭甩动）

---

## 一、坐标系、解剖枢轴与三段铰链树

```text
D_Torso_Z  [ParamChestZ (7), ParamChestY (3)] (21 kf)
 ├─ D_Arm_L_Shoulder (Rotation) [ParamChestZ (7), ParamBodyLean (3), ParamChestX (3)] (72 kf)
 │   └─ D_Arm_L_Elbow (Rotation) [ParamChestZ (3), ParamChestY (3), ParamBodyLean (3)] (31 kf)
 │       └─ D_Arm_L_Wrist (Rotation) [ParamChestZ (3), ParamChestY (3), ParamBodyLean (3)] (29 kf)
 └─ D_Arm_R_Shoulder / Elbow / Wrist (完全对称，但物理 Delay 错峰!)
```

- **肩关节枢轴定位原则**：`D_Arm_L/R_Shoulder` 的 `origin` 必须定在**肩峰三角肌球心**（而非腋窝底角）；当 `D_Torso_Z` 发生 `ParamChestZ / ParamBodyLean / ParamChestX` 变形时，必须把所有 `72` 个网格点焊死跟随 `D_Torso_Z` 肩峰坐标 `(loc1.x - loc0.x, loc1.y - loc0.y)`（见 `StarNekoV35_UpperShoulderRibbonsPatcher.java` L583），做到 **0 像素肩窝撕裂**。

---

## 二、3D 空间建模 → 2D 降维完整数学公式

### 1. 腋窝补皮与 `32 px` 羽化溶边公式（来自 `StarNekoV36_PolishAndUnderLightPatcher.java`）
直接把上臂拼在躯干旁边会在抬臂时露出三角形黑洞或硬接缝。星猫在 `V29_无白边左/右上臂` 顶部保留肩头圆弧，并对腋窝/肩窝过渡带按到边界的距离 $d \in [0, 32]\text{ px}$ 施加余弦平滑溶边：
$$\alpha_{\text{weld}}(d) = \begin{cases} 0, & d \le 0 \\ \frac{1}{2}\!\left(1 - \cos\!\left(\frac{\pi d}{32}\right)\right), & 0 < d < 32 \\ 1, & d \ge 32 \end{cases}$$
在 `ParamArmL/R` 向上抬臂 `+10` 与向下压肩 `-10` 时，肩头圆弧与锁骨/腋窝皮肤无缝融合成完整 3D 球面三角肌。

### 2. 上臂 3D 圆柱体积明暗（`V35_UpperArmL/R_3DSh/3DHi`）
随 `ParamChestX` 转向（$n_t = \text{ParamChestX}/10$）：
$$\alpha_{\text{arm,sh}}(n_t) = 0.42\cdot \max(0, \pm n_t)^{0.78},\qquad \alpha_{\text{arm,hi}}(n_t) = 0.24\cdot \max(0, \mp n_t)^{0.78}$$
配合 `StarNekoV36` 腋窝底光，消除平板手臂贴纸感。

### 3. 三段反相长鞭甩动与左右错峰（`PS13, 14, 17, 18`）
双臂由 `ParamChestX (55, 左反相/右正相)` + `ParamChestZ (35)` + `ParamPelvisY (50)` + `ParamBodyLean (22)` + `ParamBreath (6)` 复合驱动，经 **4 顶点物理链**输出到大臂、小臂、手腕（增益逐级递增 `1.60 → 1.95 → 2.25`）：
- **左臂（`PS17`）Delay**：`[0.75, 0.72, 0.68]`
- **右臂（`PS18`）Delay**：`[0.62, 0.60, 0.58]`（故意比左臂快 `~16%`，彻底打破镜像对称！）

---

## 三、物理联动数值表（`PS13, 14, 17, 18` 真实数据）

| Physics ID | 名称 | 输入 `(Weight, Reflect)` | 输出 `(Vertex, Scale, Weight)` | 顶点 `(Mobility, Delay, Accel, Radius)` |
|---|---|---|---|---|
| `PS13` | `T1_肩膀Y(耸肩惯性滞后)` | `ChestY (85)`, `BodyLean (25,T)`, `Breath (20,T)` | `ParamShoulderY (1, 1.38)` | `[(1,1,1,0), (0.72, 0.98, 1.10, 10)]` |
| `PS14` | `T1_肩膀Z(高低肩补偿)` | `ChestZ (78)`, `AngleZ (22)` | `ParamShoulderZ (1, 1.00)` | `[(1,1,1,0), (0.73, 0.75, 1.10, 12)]` |
| `PS17` | `T1_左臂错峰Z与三段长鞭` | `ChestX (55,T)`, `ChestZ (35)`, `PelvisY (50)`, `Lean (22)`, `Breath (6)` | `ArmZL (1, 1.0)`, `ArmL (1, 1.6)`, `ForearmL (2, 1.95)`, `WristL (3, 2.25)` | `(0.85, 0.75, 1.05, 9)` → `(0.84, 0.72, 1.00, 8.5)` → `(0.82, 0.68, 0.95, 8)` |
| `PS18` | `T1_右臂错峰Z与三段长鞭` | `ChestX (55,F)`, `ChestZ (35,T)`, `PelvisY (50)`, `Lean (22)`, `Breath (6,T)` | `ArmZR (1, 1.0)`, `ArmR (1, 1.6)`, `ForearmR (2, 1.95)`, `WristR (3, 2.25)` | `(0.85, 0.62, 1.05, 9)` → `(0.84, 0.60, 1.00, 8.5)` → `(0.82, 0.58, 0.95, 8)` |

---

## 四、穿帮排障矩阵

| 穿帮现象 | 根因 | 定量修复 |
|---|---|---|
| **转身或前倾时手臂和肩膀断开** | `D_Arm_L/R_Shoulder` 在 `72` 个关键帧上的 `originX/Y` 未焊接至 `D_Torso_Z` 肩峰 | 用 `StarNekoV35` 焊接循环重算 `rf.setOriginX/Y(rf.getOriginX/Y() + delta)` |
| **腋窝出现锯齿接缝或缺图** | 上臂顶部无圆弧冗余或硬边裁切 | 补皮外扩 `25px` 并执行 `32px` 余弦羽化溶边 |

![双臂与肩窝摆动 4x 质检](../assets/17_arms_shoulders_swing_4x.png)
![6x 显微腋窝补皮与肩窝溶边验收](../assets/18_shoulders_armpits_6x_qc.png)

---

## 五、肩窝、腋窝与双臂网格布线及溶边变形（星猫 V36.2 实采）

### 1. 真实网格密度与变形器规格

| 部件 / 组 | 代表 ArtMesh | 顶点数 `v` / 三角面 `t` | 父级变形器 | 变形模式与布线重点 |
|---|---|---|---|---|
| **左/右上臂** | `V29_无白边左/右上臂` | `78 v / 119 t` / `75 v / 114 t` | `D_Arm_L/R_Shoulder` (Rotation, `72 kf`) | 肩峰端保留完整三角肌圆弧，腋窝内侧加密 `2` 圈溶边点 |
| **上臂 3D 光影** | `V35_UpperArmL/R_3DSh`、`3DHi` | `63 v / 96 t` | `D_Arm_L/R_Shoulder` | **直绑 `ParamChestX`（`5` 键）** 随转身切换阴影与高光 |
| **左/右前臂** | `ArtMesh81` / `ArtMesh84` | `67 v / 103~104 t` | `D_Arm_L/R_Elbow` (Rotation, `31 kf`) | 肘窝圆弧重叠 `20 px` 插入上臂袖端 |
| **左/右手掌** | `V29_洁净左手` / `V29_洁净右手` | `56 v / 81 t` / `61 v / 89 t` | `D_Arm_L/R_Wrist` (Rotation, `29 kf`) | 手指轮廓独立保形，腕部微窄连接 |

### 2. 三角肌放射状剖分 + `32 px` 腋窝溶边网格
- **肩峰放射网**：`V29_无白边左/右上臂` 顶部以肩峰球心为极点做扇形放射剖分，保证 `D_Arm_L/R_Shoulder` 旋转 `±25°` 时外肩线始终圆润不塌陷；
- **腋窝 `32 px` 羽化带**：内侧腋窝处顶点横向间距压至 `10~12 px`，配合 `D_V29_Torso_ShoulderFlex (14×10)` 在抬臂参数 `ParamArmL/R` 驱动下同步微鼓，消除抬手时的三角折痕。

---

<!-- WARP_DOSSIER_V36_2_START -->

## 六、本模块全量 7 个双臂骨架 Warp / Rotation 变形器逐项实测档案

> 以下全部活跃变形器均由 `star_neko_v36_2_fixed.cmo3` 实测提取（已剔除历史空壳，匿名 `Warp*` ID 已全部解码）。**归一化锚框坐标**直接对应 [`15-complete-warp-catalog-and-migration.md`](15-complete-warp-catalog-and-migration.md) 的局部解剖参考框公式 $P_{\text{target}} = O^{(k)} + (n_x S_x^{(k)}, n_y S_y^{(k)})$，可直接用于任意新立绘精准套框。

### 1. 变形器全量结构与归一化包络表

| # | ID | 语义名 | 类型 / 格数 | 级别 | 父节点 → 直接可见子网格/子变形器 | 星猫包络 `[x0,y0,x1,y1]` (`W×H`) | 局部解剖锚框归一化包络 `[nx0,ny0,nx1,ny1]` | 绑定参数（断点） |
|---:|---|---|---|---|---|---|---|---|
| 1 | `D_Arm_L_Shoulder` | D_ROT_D_Arm_L_Shoulder | Rotation | **必选** | `D_Torso_Z` → 子容器:`D_Arm_L_Elbow`,`Warp18`,`Warp19`等13个 / 网格:V29_无白边左上臂,V35_UpperArmL_3DSh,V35_UpperArmL_3DHi | `(840.3, 1004.6)` | `arm_l`: `(+0.000, +0.000)` | `ParamChestZ`:['-10', '-6.67', '-3.33', '0', '3.33', '6.67', '10']; `ParamBodyLean`:['-10', '0', '10']; `ParamChestX`:['-10', '0', '10'] |
| 2 | `D_Arm_L_Elbow` | D_ROT_D_Arm_L_Elbow | Rotation | **必选** | `D_Arm_L_Shoulder` → 子容器:`D_Arm_L_Wrist` / 网格:左前臂 | `(669.2, 1488.7)` | `arm_l`: `(-0.421, +0.631)` | `ParamChestZ`:['-10', '0', '10']; `ParamChestY`:['-10', '0', '10']; `ParamBodyLean`:['-10', '0', '10'] |
| 3 | `D_Arm_L_Wrist` | D_ROT_D_Arm_L_Wrist | Rotation | **必选** | `D_Arm_L_Elbow` → 网格:V29_洁净左手 | `(422.5, 1790.0)` | `arm_l`: `(-1.028, +1.023)` | `ParamChestZ`:['-10', '0', '10']; `ParamChestY`:['-10', '0', '10']; `ParamBodyLean`:['-10', '0', '10'] |
| 4 | `D_Arm_R_Shoulder` | D_ROT_D_Arm_R_Shoulder | Rotation | **必选** | `D_Torso_Z` → 子容器:`D_Arm_R_Elbow`,`Warp21`,`Warp22`等13个 / 网格:V29_无白边右上臂,V35_UpperArmR_3DSh,V35_UpperArmR_3DHi | `(1367.3, 994.3)` | `arm_r`: `(+0.000, +0.000)` | `ParamChestZ`:['-10', '-6.67', '-3.33', '0', '3.33', '6.67', '10']; `ParamBodyLean`:['-10', '0', '10']; `ParamChestX`:['-10', '0', '10'] |
| 5 | `D_Arm_R_Elbow` | D_ROT_D_Arm_R_Elbow | Rotation | **必选** | `D_Arm_R_Shoulder` → 子容器:`D_Arm_R_Wrist` / 网格:右前臂 | `(1533.9, 1477.6)` | `arm_r`: `(+0.410, +0.630)` | `ParamChestZ`:['-10', '0', '10']; `ParamChestY`:['-10', '0', '10']; `ParamBodyLean`:['-10', '0', '10'] |
| 6 | `D_Arm_R_Wrist` | D_ROT_D_Arm_R_Wrist | Rotation | **必选** | `D_Arm_R_Elbow` → 网格:V29_洁净右手 | `(1777.3, 1783.2)` | `arm_r`: `(+1.010, +1.029)` | `ParamChestZ`:['-10', '0', '10']; `ParamChestY`:['-10', '0', '10']; `ParamBodyLean`:['-10', '0', '10'] |
| 7 | `D_V29_Torso_ShoulderFlex` | D_V29_躯干肩峰随臂变形(14x10) | Warp `14×10` | **必选** | `D_V22_Torso_Yaw` → 网格:V29_素体人偶胸躯干,前侧发投影_上身,V35_Torso_3DShL等7层 | `[747.2,824.0,1456.5,1885.9]` (`709.3×1061.9`) | `arm_r`: `[-1.53, -0.22, +0.22, +1.16]` | —(仅Morph) |

### 2. 逐变形器 9 宫格关键帧实测位移与 MorphTarget 明细

| ID（语义名） | 层级类型 | 参数极值 | 中心位移 `ctr (px / %W,%H)` 或 `dOrig / dAng` | 缩放 `sc` | 顶行 `top` / 中行 `mid` / 底行 `bot` 位移 (px) | 峰值位移 `max_px (max_pct%)` |
|---|---|---|---|---|---|---|
| `D_Arm_L_Shoulder` (D_ROT_D_Arm_L_Shoulder) | `GRID` | `ParamChestZ=-10` | `dOrig=(-33.2, -6.2), dAng=+11.5°` | `1.000` | 刚体旋转枢轴无行差分 | `11.5°` |
| `D_Arm_L_Shoulder` (D_ROT_D_Arm_L_Shoulder) | `GRID` | `ParamChestZ=10` | `dOrig=(+34.3, +4.6), dAng=-11.5°` | `1.000` | 刚体旋转枢轴无行差分 | `11.5°` |
| `D_Arm_L_Shoulder` (D_ROT_D_Arm_L_Shoulder) | `GRID` | `ParamBodyLean=-10` | `dOrig=(+28.6, -25.2), dAng=+2.0°` | `0.878` | 刚体旋转枢轴无行差分 | `2.0°` |
| `D_Arm_L_Shoulder` (D_ROT_D_Arm_L_Shoulder) | `GRID` | `ParamBodyLean=10` | `dOrig=(-35.3, +40.9), dAng=-4.5°` | `1.069` | 刚体旋转枢轴无行差分 | `4.5°` |
| `D_Arm_L_Shoulder` (D_ROT_D_Arm_L_Shoulder) | `GRID` | `ParamChestX=-10` | `dOrig=(+2.8, -3.3), dAng=-3.5°` | `0.855` | 刚体旋转枢轴无行差分 | `3.5°` |
| `D_Arm_L_Shoulder` (D_ROT_D_Arm_L_Shoulder) | `GRID` | `ParamChestX=10` | `dOrig=(+8.9, +1.2), dAng=+1.5°` | `1.068` | 刚体旋转枢轴无行差分 | `1.5°` |
| `D_Arm_L_Shoulder` (D_ROT_D_Arm_L_Shoulder) | `MORPH` | `ParamShoulderY=1` | `dOrig=(+3.3, -12.8), dAng=+0.0°` | `1.000` | 刚体旋转枢轴无行差分 | `0.0°` |
| `D_Arm_L_Shoulder` (D_ROT_D_Arm_L_Shoulder) | `MORPH` | `ParamShoulderY=-1` | `dOrig=(-2.0, +8.8), dAng=+0.0°` | `1.000` | 刚体旋转枢轴无行差分 | `0.0°` |
| `D_Arm_L_Shoulder` (D_ROT_D_Arm_L_Shoulder) | `MORPH` | `ParamShoulderZ=1` | `dOrig=(-3.1, +4.7), dAng=+0.0°` | `1.000` | 刚体旋转枢轴无行差分 | `0.0°` |
| `D_Arm_L_Shoulder` (D_ROT_D_Arm_L_Shoulder) | `MORPH` | `ParamShoulderZ=-1` | `dOrig=(+3.1, -4.7), dAng=+0.0°` | `1.000` | 刚体旋转枢轴无行差分 | `0.0°` |
| `D_Arm_L_Shoulder` (D_ROT_D_Arm_L_Shoulder) | `MORPH` | `ParamArmZL=-1` | `dOrig=(+0.0, -0.5), dAng=+6.5°` | `1.000` | 刚体旋转枢轴无行差分 | `6.5°` |
| `D_Arm_L_Shoulder` (D_ROT_D_Arm_L_Shoulder) | `MORPH` | `ParamArmZL=1` | `dOrig=(+0.1, +0.5), dAng=-6.5°` | `1.000` | 刚体旋转枢轴无行差分 | `6.5°` |
| `D_Arm_L_Shoulder` (D_ROT_D_Arm_L_Shoulder) | `MORPH` | `ParamArmL=-1` | `dOrig=(+0.2, +0.7), dAng=-10.0°` | `1.000` | 刚体旋转枢轴无行差分 | `10.0°` |
| `D_Arm_L_Shoulder` (D_ROT_D_Arm_L_Shoulder) | `MORPH` | `ParamArmL=1` | `dOrig=(+0.2, -1.1), dAng=+14.0°` | `1.000` | 刚体旋转枢轴无行差分 | `14.0°` |
| `D_Arm_L_Shoulder` (D_ROT_D_Arm_L_Shoulder) | `MORPH` | `ParamLeanY=1` | `dOrig=(-3.7, +8.6), dAng=-2.5°` | `0.945` | 刚体旋转枢轴无行差分 | `2.5°` |
| `D_Arm_L_Elbow` (D_ROT_D_Arm_L_Elbow) | `GRID` | `ParamChestZ=-10` | `dOrig=(+0.0, +0.0), dAng=-8.0°` | `1.000` | 刚体旋转枢轴无行差分 | `8.0°` |
| `D_Arm_L_Elbow` (D_ROT_D_Arm_L_Elbow) | `GRID` | `ParamChestZ=10` | `dOrig=(+0.0, +0.0), dAng=+6.0°` | `1.000` | 刚体旋转枢轴无行差分 | `6.0°` |
| `D_Arm_L_Elbow` (D_ROT_D_Arm_L_Elbow) | `GRID` | `ParamChestY=-10` | `dOrig=(+0.0, +0.0), dAng=+10.0°` | `1.000` | 刚体旋转枢轴无行差分 | `10.0°` |
| `D_Arm_L_Elbow` (D_ROT_D_Arm_L_Elbow) | `GRID` | `ParamChestY=10` | `dOrig=(+0.0, +0.0), dAng=-3.5°` | `1.000` | 刚体旋转枢轴无行差分 | `3.5°` |
| `D_Arm_L_Elbow` (D_ROT_D_Arm_L_Elbow) | `GRID` | `ParamBodyLean=-10` | `dOrig=(+0.0, +0.0), dAng=+1.5°` | `1.000` | 刚体旋转枢轴无行差分 | `1.5°` |
| `D_Arm_L_Elbow` (D_ROT_D_Arm_L_Elbow) | `GRID` | `ParamBodyLean=10` | `dOrig=(+0.0, +0.0), dAng=-2.0°` | `1.000` | 刚体旋转枢轴无行差分 | `2.0°` |
| `D_Arm_L_Elbow` (D_ROT_D_Arm_L_Elbow) | `MORPH` | `ParamForearmL=-1` | `dOrig=(+0.0, +0.0), dAng=-8.0°` | `1.000` | 刚体旋转枢轴无行差分 | `8.0°` |
| `D_Arm_L_Elbow` (D_ROT_D_Arm_L_Elbow) | `MORPH` | `ParamForearmL=1` | `dOrig=(+0.0, +0.0), dAng=+12.0°` | `1.000` | 刚体旋转枢轴无行差分 | `12.0°` |
| `D_Arm_L_Elbow` (D_ROT_D_Arm_L_Elbow) | `MORPH` | `ParamBodyX2=-1` | `dOrig=(+0.0, +0.0), dAng=-5.0°` | `1.000` | 刚体旋转枢轴无行差分 | `5.0°` |
| `D_Arm_L_Elbow` (D_ROT_D_Arm_L_Elbow) | `MORPH` | `ParamBodyX2=1` | `dOrig=(+0.0, +0.0), dAng=+5.0°` | `1.000` | 刚体旋转枢轴无行差分 | `5.0°` |
| `D_Arm_L_Wrist` (D_ROT_D_Arm_L_Wrist) | `GRID` | `ParamChestZ=-10` | `dOrig=(+0.0, +0.0), dAng=+10.0°` | `1.000` | 刚体旋转枢轴无行差分 | `10.0°` |
| `D_Arm_L_Wrist` (D_ROT_D_Arm_L_Wrist) | `GRID` | `ParamChestZ=10` | `dOrig=(+0.0, +0.0), dAng=-10.0°` | `1.000` | 刚体旋转枢轴无行差分 | `10.0°` |
| `D_Arm_L_Wrist` (D_ROT_D_Arm_L_Wrist) | `GRID` | `ParamChestY=-10` | `dOrig=(+0.0, +0.0), dAng=+8.5°` | `1.000` | 刚体旋转枢轴无行差分 | `8.5°` |
| `D_Arm_L_Wrist` (D_ROT_D_Arm_L_Wrist) | `GRID` | `ParamChestY=10` | `dOrig=(+0.0, +0.0), dAng=-4.5°` | `1.000` | 刚体旋转枢轴无行差分 | `4.5°` |
| `D_Arm_L_Wrist` (D_ROT_D_Arm_L_Wrist) | `GRID` | `ParamBodyLean=-10` | `dOrig=(+0.0, +0.0), dAng=+2.0°` | `1.000` | 刚体旋转枢轴无行差分 | `2.0°` |
| `D_Arm_L_Wrist` (D_ROT_D_Arm_L_Wrist) | `GRID` | `ParamBodyLean=10` | `dOrig=(+0.0, +0.0), dAng=-3.0°` | `1.000` | 刚体旋转枢轴无行差分 | `3.0°` |
| `D_Arm_L_Wrist` (D_ROT_D_Arm_L_Wrist) | `MORPH` | `ParamWristL=-1` | `dOrig=(+0.0, +0.0), dAng=-10.0°` | `1.000` | 刚体旋转枢轴无行差分 | `10.0°` |
| `D_Arm_L_Wrist` (D_ROT_D_Arm_L_Wrist) | `MORPH` | `ParamWristL=1` | `dOrig=(+0.0, +0.0), dAng=+13.0°` | `1.000` | 刚体旋转枢轴无行差分 | `13.0°` |
| `D_Arm_R_Shoulder` (D_ROT_D_Arm_R_Shoulder) | `GRID` | `ParamChestZ=-10` | `dOrig=(-35.6, +10.2), dAng=+11.5°` | `1.000` | 刚体旋转枢轴无行差分 | `11.5°` |
| `D_Arm_R_Shoulder` (D_ROT_D_Arm_R_Shoulder) | `GRID` | `ParamChestZ=10` | `dOrig=(+31.5, -2.4), dAng=-11.5°` | `1.000` | 刚体旋转枢轴无行差分 | `11.5°` |
| `D_Arm_R_Shoulder` (D_ROT_D_Arm_R_Shoulder) | `GRID` | `ParamBodyLean=-10` | `dOrig=(-31.6, -20.3), dAng=-2.0°` | `0.878` | 刚体旋转枢轴无行差分 | `2.0°` |
| `D_Arm_R_Shoulder` (D_ROT_D_Arm_R_Shoulder) | `GRID` | `ParamBodyLean=10` | `dOrig=(+36.1, +45.8), dAng=+4.5°` | `1.069` | 刚体旋转枢轴无行差分 | `4.5°` |
| `D_Arm_R_Shoulder` (D_ROT_D_Arm_R_Shoulder) | `GRID` | `ParamChestX=-10` | `dOrig=(-11.3, +5.7), dAng=-1.5°` | `1.068` | 刚体旋转枢轴无行差分 | `1.5°` |
| `D_Arm_R_Shoulder` (D_ROT_D_Arm_R_Shoulder) | `GRID` | `ParamChestX=10` | `dOrig=(-0.7, +2.0), dAng=+3.5°` | `0.855` | 刚体旋转枢轴无行差分 | `3.5°` |
| `D_Arm_R_Shoulder` (D_ROT_D_Arm_R_Shoulder) | `MORPH` | `ParamShoulderY=1` | `dOrig=(-5.1, -8.3), dAng=+0.0°` | `1.000` | 刚体旋转枢轴无行差分 | `0.0°` |
| `D_Arm_R_Shoulder` (D_ROT_D_Arm_R_Shoulder) | `MORPH` | `ParamShoulderY=-1` | `dOrig=(+0.8, +13.6), dAng=+0.0°` | `1.000` | 刚体旋转枢轴无行差分 | `0.0°` |
| `D_Arm_R_Shoulder` (D_ROT_D_Arm_R_Shoulder) | `MORPH` | `ParamShoulderZ=1` | `dOrig=(-4.6, -0.4), dAng=+0.0°` | `1.000` | 刚体旋转枢轴无行差分 | `0.0°` |
| `D_Arm_R_Shoulder` (D_ROT_D_Arm_R_Shoulder) | `MORPH` | `ParamShoulderZ=-1` | `dOrig=(+1.8, +9.9), dAng=+0.0°` | `1.000` | 刚体旋转枢轴无行差分 | `0.0°` |
| `D_Arm_R_Shoulder` (D_ROT_D_Arm_R_Shoulder) | `MORPH` | `ParamArmZR=-1` | `dOrig=(-1.5, +4.9), dAng=+6.5°` | `1.000` | 刚体旋转枢轴无行差分 | `6.5°` |
| `D_Arm_R_Shoulder` (D_ROT_D_Arm_R_Shoulder) | `MORPH` | `ParamArmZR=1` | `dOrig=(-1.5, +4.5), dAng=-6.5°` | `1.000` | 刚体旋转枢轴无行差分 | `6.5°` |
| `D_Arm_R_Shoulder` (D_ROT_D_Arm_R_Shoulder) | `MORPH` | `ParamArmR=-1` | `dOrig=(-1.5, +5.0), dAng=+10.0°` | `1.000` | 刚体旋转枢轴无行差分 | `10.0°` |
| `D_Arm_R_Shoulder` (D_ROT_D_Arm_R_Shoulder) | `MORPH` | `ParamArmR=1` | `dOrig=(-1.6, +4.2), dAng=-14.0°` | `1.000` | 刚体旋转枢轴无行差分 | `14.0°` |
| `D_Arm_R_Shoulder` (D_ROT_D_Arm_R_Shoulder) | `MORPH` | `ParamLeanY=1` | `dOrig=(+3.2, +13.6), dAng=+2.5°` | `0.945` | 刚体旋转枢轴无行差分 | `2.5°` |
| `D_Arm_R_Elbow` (D_ROT_D_Arm_R_Elbow) | `GRID` | `ParamChestZ=-10` | `dOrig=(+0.0, +0.0), dAng=-6.0°` | `1.000` | 刚体旋转枢轴无行差分 | `6.0°` |
| `D_Arm_R_Elbow` (D_ROT_D_Arm_R_Elbow) | `GRID` | `ParamChestZ=10` | `dOrig=(+0.0, +0.0), dAng=+8.0°` | `1.000` | 刚体旋转枢轴无行差分 | `8.0°` |
| `D_Arm_R_Elbow` (D_ROT_D_Arm_R_Elbow) | `GRID` | `ParamChestY=-10` | `dOrig=(+0.0, +0.0), dAng=-10.0°` | `1.000` | 刚体旋转枢轴无行差分 | `10.0°` |
| `D_Arm_R_Elbow` (D_ROT_D_Arm_R_Elbow) | `GRID` | `ParamChestY=10` | `dOrig=(+0.0, +0.0), dAng=+3.5°` | `1.000` | 刚体旋转枢轴无行差分 | `3.5°` |
| `D_Arm_R_Elbow` (D_ROT_D_Arm_R_Elbow) | `GRID` | `ParamBodyLean=-10` | `dOrig=(+0.0, +0.0), dAng=-1.5°` | `1.000` | 刚体旋转枢轴无行差分 | `1.5°` |
| `D_Arm_R_Elbow` (D_ROT_D_Arm_R_Elbow) | `GRID` | `ParamBodyLean=10` | `dOrig=(+0.0, +0.0), dAng=+2.0°` | `1.000` | 刚体旋转枢轴无行差分 | `2.0°` |
| `D_Arm_R_Elbow` (D_ROT_D_Arm_R_Elbow) | `MORPH` | `ParamForearmR=-1` | `dOrig=(+0.0, +0.0), dAng=+8.0°` | `1.000` | 刚体旋转枢轴无行差分 | `8.0°` |
| `D_Arm_R_Elbow` (D_ROT_D_Arm_R_Elbow) | `MORPH` | `ParamForearmR=1` | `dOrig=(+0.0, +0.0), dAng=-12.0°` | `1.000` | 刚体旋转枢轴无行差分 | `12.0°` |
| `D_Arm_R_Elbow` (D_ROT_D_Arm_R_Elbow) | `MORPH` | `ParamBodyX2=-1` | `dOrig=(+0.0, +0.0), dAng=-5.0°` | `1.000` | 刚体旋转枢轴无行差分 | `5.0°` |
| `D_Arm_R_Elbow` (D_ROT_D_Arm_R_Elbow) | `MORPH` | `ParamBodyX2=1` | `dOrig=(+0.0, +0.0), dAng=+5.0°` | `1.000` | 刚体旋转枢轴无行差分 | `5.0°` |
| `D_Arm_R_Wrist` (D_ROT_D_Arm_R_Wrist) | `GRID` | `ParamChestZ=-10` | `dOrig=(+0.0, +0.0), dAng=+10.0°` | `1.000` | 刚体旋转枢轴无行差分 | `10.0°` |
| `D_Arm_R_Wrist` (D_ROT_D_Arm_R_Wrist) | `GRID` | `ParamChestZ=10` | `dOrig=(+0.0, +0.0), dAng=-10.0°` | `1.000` | 刚体旋转枢轴无行差分 | `10.0°` |
| `D_Arm_R_Wrist` (D_ROT_D_Arm_R_Wrist) | `GRID` | `ParamChestY=-10` | `dOrig=(+0.0, +0.0), dAng=-8.5°` | `1.000` | 刚体旋转枢轴无行差分 | `8.5°` |
| `D_Arm_R_Wrist` (D_ROT_D_Arm_R_Wrist) | `GRID` | `ParamChestY=10` | `dOrig=(+0.0, +0.0), dAng=+4.5°` | `1.000` | 刚体旋转枢轴无行差分 | `4.5°` |
| `D_Arm_R_Wrist` (D_ROT_D_Arm_R_Wrist) | `GRID` | `ParamBodyLean=-10` | `dOrig=(+0.0, +0.0), dAng=-2.0°` | `1.000` | 刚体旋转枢轴无行差分 | `2.0°` |
| `D_Arm_R_Wrist` (D_ROT_D_Arm_R_Wrist) | `GRID` | `ParamBodyLean=10` | `dOrig=(+0.0, +0.0), dAng=+3.0°` | `1.000` | 刚体旋转枢轴无行差分 | `3.0°` |
| `D_Arm_R_Wrist` (D_ROT_D_Arm_R_Wrist) | `MORPH` | `ParamWristR=-1` | `dOrig=(+0.0, +0.0), dAng=+10.0°` | `1.000` | 刚体旋转枢轴无行差分 | `10.0°` |
| `D_Arm_R_Wrist` (D_ROT_D_Arm_R_Wrist) | `MORPH` | `ParamWristR=1` | `dOrig=(+0.0, +0.0), dAng=-13.0°` | `1.000` | 刚体旋转枢轴无行差分 | `13.0°` |
| `D_V29_Torso_ShoulderFlex` (D_V29_躯干肩峰随臂变形(14x10)) | `MORPH` | `ParamArmL=-1` | `(-15.0, -3.1)` / `(-2.1%, -0.3%)` | `(1.04, 1.01)` | T`(-8.1,+1.4)` / M`(+0.0,+0.0)` / B`(+0.0,+0.0)` | `35.4px (2.8%)` |
| `D_V29_Torso_ShoulderFlex` (D_V29_躯干肩峰随臂变形(14x10)) | `MORPH` | `ParamArmL=1` | `(-5.4, -8.6)` / `(-0.8%, -0.8%)` | `(1.01, 1.02)` | T`(+11.6,+0.3)` / M`(+0.0,+0.0)` / B`(+0.0,+0.0)` | `49.5px (3.9%)` |
| `D_V29_Torso_ShoulderFlex` (D_V29_躯干肩峰随臂变形(14x10)) | `MORPH` | `ParamArmZL=-1` | `(-2.6, -4.7)` / `(-0.4%, -0.4%)` | `(1.01, 1.01)` | T`(+5.4,-0.2)` / M`(+0.0,+0.0)` / B`(+0.0,+0.0)` | `23.0px (1.8%)` |
| `D_V29_Torso_ShoulderFlex` (D_V29_躯干肩峰随臂变形(14x10)) | `MORPH` | `ParamArmZL=1` | `(-9.9, -2.2)` / `(-1.4%, -0.2%)` | `(1.03, 1.00)` | T`(-5.3,+0.8)` / M`(+0.0,+0.0)` / B`(+0.0,+0.0)` | `23.0px (1.8%)` |
| `D_V29_Torso_ShoulderFlex` (D_V29_躯干肩峰随臂变形(14x10)) | `MORPH` | `ParamArmR=-1` | `(+14.1, -3.3)` / `(+2.0%, -0.3%)` | `(1.04, 1.01)` | T`(+7.5,+1.3)` / M`(+0.0,+0.0)` / B`(+0.0,+0.0)` | `33.5px (2.6%)` |
| `D_V29_Torso_ShoulderFlex` (D_V29_躯干肩峰随臂变形(14x10)) | `MORPH` | `ParamArmR=1` | `(+5.9, -8.3)` / `(+0.8%, -0.8%)` | `(1.02, 1.02)` | T`(-10.7,+0.3)` / M`(+0.0,+0.0)` / B`(+0.0,+0.0)` | `46.9px (3.7%)` |
| `D_V29_Torso_ShoulderFlex` (D_V29_躯干肩峰随臂变形(14x10)) | `MORPH` | `ParamArmZR=-1` | `(+9.4, -2.3)` / `(+1.3%, -0.2%)` | `(1.03, 1.00)` | T`(+4.9,+0.7)` / M`(+0.0,+0.0)` / B`(+0.0,+0.0)` | `21.8px (1.7%)` |
| `D_V29_Torso_ShoulderFlex` (D_V29_躯干肩峰随臂变形(14x10)) | `MORPH` | `ParamArmZR=1` | `(+2.8, -4.5)` / `(+0.4%, -0.4%)` | `(1.01, 1.01)` | T`(-5.0,-0.2)` / M`(+0.0,+0.0)` / B`(+0.0,+0.0)` | `21.8px (1.7%)` |
| `D_V29_Torso_ShoulderFlex` (D_V29_躯干肩峰随臂变形(14x10)) | `MORPH` | `ParamChestZ2=-10` | `(+11.6, -7.5)` / `(+1.6%, -0.7%)` | `(1.06, 1.01)` | T`(+18.1,+1.6)` / M`(+0.0,+0.0)` / B`(+0.0,+0.0)` | `40.7px (3.2%)` |
| `D_V29_Torso_ShoulderFlex` (D_V29_躯干肩峰随臂变形(14x10)) | `MORPH` | `ParamChestZ2=10` | `(-12.2, -7.2)` / `(-1.7%, -0.7%)` | `(1.06, 1.01)` | T`(-18.1,+1.8)` / M`(+0.0,+0.0)` / B`(+0.0,+0.0)` | `40.7px (3.2%)` |

---

## 七、双臂肩肘腕三段骨架跨模型迁移实操指南

### 1. 极简高效的「6 旋转骨 + 1 肩窝修形」双臂通用模板
本模块仅 **7 个活跃变形器**（左右各 3 级 `Shoulder → Elbow → Wrist` RotationDeformer + 肩/腋贴合 Warp），**所有人形角色（长袖/宽袖/无袖/紧身袖）100% 必建**：
- **枢轴精确对齐解剖关节中心**：
  - `D_Arm_L/R_Shoulder` 挂在 **`D_Torso_Z`** 下（注意：不是 `D_V22_Torso_Yaw` 下！这样肩膀既随脊柱歪斜 `ChestZ` 刚性联动，又不会被躯干扭转 Warp 压扁变形，再通过自身 `ParamChestX` 的 `d_origin` 精准补回 3D 前后肩移！）。
  - `D_Arm_L/R_Elbow` 挂在 `Shoulder` 下，枢轴钉在肘关节旋转圆心；
  - `D_Arm_L/R_Wrist` 挂在 `Elbow` 下，枢轴钉在尺桡腕关节圆心。
- **角度跨模型不变定律**：实测 `Shoulder` 随 `ChestZ=±10` 反向补偿 `±11.5°`（重力自然下垂）、`Elbow` 二次滞后 `∓6~8°`、`Wrist` 末端舒展 `±10°`——**无论画布大小或 Q 版/成男，这组欧拉角 (`d_angle`) 几乎无需修改**，仅需用 `rig_migration_planner.py` 按目标肩宽/臂长缩放 `Shoulder` 的 `d_origin` 平移量！

### 2. 不同初始手势与袖型的迁移适配方案
| 初始立绘手臂姿势 / 袖型 | 骨架与网格改造要点 | 物理与联动参数微调 |
|---|---|---|
| **自然微张下垂（同星猫）** | 直接按蓝图 1:1 设 6 个枢轴 | `ParamArmL/R` 与 `ParamForearmL/R` 完整复用 |
| **插兜 / 叉腰 / 抱胸（手部贴身）** | **严禁**让手腕脱离腰/胸！将 `Elbow` 改用受限微弯（`±3°`），并用 `3×3` 贴合 Warp 钉住手掌在腰侧的锚点 | 降低 `Shoulder` 摆动幅度至 `30%`，避免穿模进胸腔 |
| **举手挥手 / 托腮姿态** | 将 `Shoulder` 设为近刚体，重点放大 `Elbow` 与 `Wrist` 的独立 `ParamForearmL/R` 摆角至 `±18°` | 手掌/手指若做表情按键切换，挂在 `Wrist` 下独立建 Opacity 开关 |
| **无袖 / 露肩 / 紧身袖（`sleeve_type!="wide"`）** | 裁掉 [手册 10](10-garment-fit-and-wrap.md) 全部 16 个宽袖 Warp；在 `Shoulder` 接缝处用「圆形关节球 + 柔边遮罩」覆盖三角肌与腋窝 | `ParamChestX=±10` 时，近侧肩枢轴微向外前移 `+10~15%` 肩宽，远侧肩向躯干后内缩 `-15~20%` 肩宽并藏入躯干后方 DrawOrder |

### 3. 迁移三大高发雷区
1. **把 `D_Arm_Shoulder` 错挂进 `Warp12` 或 `D_V22_Torso_Yaw`**：会导致角色一转腰，手臂被 Warp 剪切拉成斜菱形！正确父节点永远是刚体 **`D_Torso_Z`**。
2. **大转胸 `ChestX=±10` 时远侧手臂抢在胸前穿帮**：远侧手臂根部 ArtMesh 必须处于 `躯干主皮` 之后的 DrawOrder，或准备独立肩窝覆盖贴片。
3. **漏掉 `ParamForearmL/R` 独立 MorphTarget**：若只靠 `ChestZ` 联动而无独立前臂物理微滞后，双臂会显得像僵硬木棍。
