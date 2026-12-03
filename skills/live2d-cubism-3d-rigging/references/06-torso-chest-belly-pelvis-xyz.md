# 子技能 6：身体三段（胸部 / 腹部 / 胯部）XYZ 轴运动

---

## 一、坐标系、解剖枢轴（Pivot）与变形器层级

| 解剖分段 | 变形器 ID | 星猫 `2160×3840` 枢轴坐标 | 归一化 `(x/W, y/H)` | 绑定参数与键数 |
|---|---|---|---|---|
| **地面重心根** | `D_Body_Root` (Rotation) | `(1164, 3540)`（双脚踝中点地面线） | `(0.539, 0.922)` | `ParamBodyRX` 圆弧补偿 |
| **盆骨 / 胯部** | `D_Pelvis_Move` (Rotation) | `(1106, 1840)`（左右髋连线中心） | `(0.512, 0.479)` | `[ParamPelvisZ, ParamPelvisY, ParamBodyLean]` (`7×3×3 = 67`) |
| **腰腹过渡带** | `D_V31_Skirt_BellySpine` / `Yaw` | `y ∈ [1420, 1840]` | `y ∈ [0.370, 0.479]` | `[ParamChestZ, ParamBodyLean]` (`7×3 = 21`) |
| **胸腔旋转** | `D_Torso_Z` (Rotation) | `(1109, 1460)`（T12/腰上脊柱节） | `(0.513, 0.380)` | `[ParamChestZ, ParamChestY]` (`7×3 = 21`) |
| **胸腔 3D 转向** | `D_V22_Torso_Yaw` + `D_V26_Bust_*` | `(1109, 1280)`（胸骨中点） | `(0.513, 0.333)` | `[ParamChestX, ParamChestY, ParamPelvisX]` (`3×3×3 = 27`) |

---

## 二、3D 空间脊柱耦合力学 → 2D 降维公式

### 1. 7 键非线性摇摆断点（`KEYS_Z7`）
来自 `StarNekoV25BareBodyDecoupledPatcher.java`，所有 Z 轴核心参数（`ParamChestZ`、`ParamPelvisZ`、`ParamLegZ`）均采用 **7 键精确断点**：
$$\text{KEYS}_{Z7} = [-10.0,\; -6.6667,\; -3.3333,\; 0.0,\; +3.3333,\; +6.6667,\; +10.0]$$
保证小幅度日常摇摆（`[-3.33, +3.33]`）时躯干呈顺滑 S 弯，大摆（`±10`）时锁骨与腰侧不过度折叠。

### 2. 胸盆反向顶胯与脚底弧摆公式（T1 级联）
- **胸腔领跑 → 盆骨反向顶胯**：`PhysicsSetting5` 输出 `ParamChestZ`（领摆）；`PhysicsSetting6` 以 **`Reflect = True`（反相）** 输入 `ParamChestZ (Weight=100)` 与 `ParamChestX (Weight=15)`，输出 `ParamPelvisZ`：
  $$\theta_{\text{pelvis}, Z} \approx -0.65\,\theta_{\text{chest}, Z},\qquad \Delta x_{\text{hip}} = +k_{\text{sway}}\cdot \sin(\theta_{\text{chest}, Z})$$
  即**上身向左歪时，盆骨自然向右顶出**，让整体质心投影始终落在双脚支撑面内！
- **脚底圆弧补偿（`ParamBodyRX`，`PS2`）**：转身时以 `D_Body_Root` 为圆心微幅弧摆，消除身体原地僵直旋转的木偶感。
- **偶函数重力弹跳（`ParamHipZ2`，`PS16`）**：无论向左还是向右顶胯，人体重心高度都会微幅下降（$\Delta y \propto -\theta_z^2$，**偶函数**），实现真实踩实重力的微弹感。

### 3. 躯干 3D 圆柱体积光影 + 底面反光（来自 `StarNekoV36_PolishAndUnderLightPatcher.java`）
设胸腔转向归一化值 $n_t = \text{ParamChestX} / 10 \in [-1, 1]$，非线性曲线 $s_{nt} = \text{sign}(n_t)|n_t|^{0.82}$：
- **左右体积阴影（`V35_Torso_3DShL/R`，`MULTIPLY`）**与 **侧缘高光（`V35_Torso_3DHiL/R`，`ADD`）**：
  $$\alpha_{\text{sh}} = 0.36\cdot \max(0, \mp n_t)^{0.80},\qquad \alpha_{\text{hi}} = 0.20\cdot \max(0, \pm n_t)^{0.78}$$
- **底面反光打光（`V36_UnderLight_Torso`，`ADD`）**：沿竖直坐标 $v \in [0, 1]$ 按 $\text{floorV} = \text{clamp}(\frac{v - 0.48}{0.52}, 0, 1)^{1.35}\cdot 0.78$ 与边缘高斯光带 $\exp(-((u-u_{\text{rim}})/0.15)^2)\cdot 0.62$ 分布，胸下缘与腹股沟呈现柔和 3D 轮廓光。

---

## 三、T1 骨架物理联动数值表（`PS1..9, 15, 16, 19, 20`）

| Physics ID | 名称 | 输入 `(Weight, Reflect)` | 输出 `(Vertex, Scale, Weight)` | 顶点 `(Mobility, Delay, Accel, Radius)` |
|---|---|---|---|---|
| `PS1` | `T1_解耦胸腔X(领跑+头带肩)` | `BodyAngleX (100)`, `AngleX (22)` | `ParamChestX (1, 10)` | `[(1,1,1,0), (0.06, 4.5, 2.0, 10)]` |
| `PS2` | `T1_身体位移RX(脚底弧摆)` | `BodyAngleX (75)`, `BodyAngleZ (25)`, `AngleX (12)` | `ParamBodyRX (1, 1)` | `[(1,1,1,0), (0.78, 0.90, 0.95, 12)]` |
| `PS3` | `T1_解耦盆骨X(滞后跟转)` | `BodyAngleX (100)`, `BodyAngleZ (20)`, `AngleX (16)` | `ParamPelvisX (1, 10)` | `[(1,1,1,0), (0.62, 1.25, 1.45, 15.8)]` |
| `PS5` | `T1_解耦胸腔Z(7键上身领摆)` | `BodyAngleZ (100)`, `BodyAngleX (12)`, `AngleZ (24)` | `ParamChestZ (1, 10)` | `[(1,1,1,0), (0.65, 1.35, 1.35, 10)]` |
| `PS6` | `T1_解耦盆骨Z(胸盆反向顶胯)` | **`ChestZ (100, True)`**, `ChestX (15, False)` | `ParamPelvisZ (1, 10)` | `[(1,1,1,0), (0.64, 1.18, 1.30, 12)]` |
| `PS8` | `T1_解耦胸腔Y(上身先压+呼吸)` | `BodyAngleY (95)`, `AngleY (18)`, `Breath (5)` | `ParamChestY (1, 10)` | `[(1,1,1,0), (0.76, 0.95, 1.10, 10)]` |
| `PS9` | `T1_解耦盆骨Y(慢半拍压腿吸震)` | `BodyAngleY (98)`, `AngleY (10)`, `Breath (2)` | `ParamPelvisY (1, 10)` | `[(1,1,1,0), (0.75, 0.75, 1.00, 11)]` |
| `PS15` | `T1_胸盆转身反相惯性X` | `ChestX (100, T)`, `AngleX (20, T)` | `BodyX2 (1, 1.15)`, `HipX2 (2, 1.45)` | `[(1,1,1,0), (0.77, 0.85, 1, 10), (0.80, 0.80, 0.9, 9)]` |
| `PS16` | `T1_盆骨Z2(偶函数重力弹跳)` | `ChestZ (90)`, `ChestX (45)`, `PelvisY (35)` | `ParamHipZ2 (1, 1.35)` | `[(1,1,1,0), (0.70, 1.10, 1.10, 9)]` |

![身体三段串联 XYZ 运动实测](../assets/14_body_chained_xyz_motion.png)
![全身转身与底面打光立体感质检](../assets/15_body_underlight_turn.png)

---

## 四、胸 / 腹 / 胯网格布线与 $C^1$ 连续变形规格（星猫 V36.2 实采）

### 1. 真实网格密度与 WarpDeformer 规格

| 部件 / 变形器 | 代表 ArtMesh | 顶点数 `v` / 三角面 `t` | WarpDeformer `col×row` | 变形与 MorphTarget 绑定 |
|---|---|---|---|---|
| **素体胸躯干** | `V29_素体人偶胸躯干` | **`305 v / 506 t`** | `D_V29_Torso_ShoulderFlex (14×10)` + `Warp12 (8×12)` | 承载 `ArmL/R, ArmZL/R, ChestZ2, ShoulderY/Z, LeanY` |
| **独立前片短裤** | `V25_独立前片短裤` | `187 v / 320 t` | `D_V25_ShortsFront_3D (10×10)` | 挂盆骨链，防腰胯撕裂 |
| **裸胸 3D 弹性** | `Chest_L/R` 相关网格 | — | `D_V26_Bust_Center/L/R_3D (6×6)` | `ParamBareBustX / ParamBareBustY` |
| **躯干 3D 体积光影** | `V35_Torso_3DShL/R`、`3DHiL/R` | `63 v / 96 t` | 随 `D_V29_Torso_ShoulderFlex` | **直绑 `ParamChestX`（`3~5` 键）** 控制透明度与贴合曲线 |
| **胸胯转向圆柱影** | `V26_胸腔左右转3D圆柱影`、`V25_骨盆阴影` | `~63 v` | `D_V26_ChestShadow_Wrap (2×2)` | 直绑 `ParamChestX` / `ParamPelvisX`（`3` 键） |

### 2. 腰腹 $C^1$ 连续布线规则（消除“纸张折痕”）
- `D_V29_Torso_ShoulderFlex` 采用 **`14×10`** 高密横向格点（锁骨、乳下、腰最细处、髂嵴各设加密横行），`D_V31_Skirt_BellySpine` 采用 **`12×16`**；
- 在 `ParamChestZ` 7 键侧摆时，腰腹中段第 `5~7` 行的控制点斜率保持连续平滑过渡（$\frac{d^2 x}{dy^2}$ 无突变），避免腰侧皮肤或腹肌高光出现硬折线。

---

<!-- WARP_DOSSIER_V36_2_START -->

## 五、本模块全量 10 个胸腹胯躯干 Warp / Rotation 变形器逐项实测档案

> 以下全部活跃变形器均由 `star_neko_v36_2_fixed.cmo3` 实测提取（已剔除历史空壳，匿名 `Warp*` ID 已全部解码）。**归一化锚框坐标**直接对应 [`15-complete-warp-catalog-and-migration.md`](15-complete-warp-catalog-and-migration.md) 的局部解剖参考框公式 $P_{\text{target}} = O^{(k)} + (n_x S_x^{(k)}, n_y S_y^{(k)})$，可直接用于任意新立绘精准套框。

### 1. 变形器全量结构与归一化包络表

| # | ID | 语义名 | 类型 / 格数 | 级别 | 父节点 → 直接可见子网格/子变形器 | 星猫包络 `[x0,y0,x1,y1]` (`W×H`) | 局部解剖锚框归一化包络 `[nx0,ny0,nx1,ny1]` | 绑定参数（断点） |
|---:|---|---|---|---|---|---|---|---|
| 1 | `D_Body_Root` | D_ROT_D_Body_Root | Rotation | **必选** | `ROOT` → 子容器:`Warp`,`Warp2`,`D_Pelvis_Move`等5个 / 网格:堆堆袜投影 | `(1100.0, 3730.0)` | `root`: `(+0.000, +0.000)` | —(仅Morph) |
| 2 | `D_Pelvis_Move` | D_ROT_D_Pelvis_Move | Rotation | **必选** | `D_Body_Root` → 子容器:`D_Leg_L_Hip`,`D_Leg_R_Hip`,`D_Tail_Base`等10个 | `(1100.0, 1840.0)` | `pelvis`: `(+0.000, +0.000)` | `ParamPelvisZ`:['-10', '-6.67', '-3.33', '0', '3.33', '6.67', '10']; `ParamPelvisY`:['-10', '0', '10']; `ParamBodyLean`:['-10', '0', '10'] |
| 3 | `D_Torso_Z` | D_ROT_D_Torso_Z | Rotation | **必选** | `D_Pelvis_Move` → 子容器:`Warp12`,`D_Arm_L_Shoulder`,`D_Arm_R_Shoulder`等5个 | `(1100.0, 1760.0)` | `torso`: `(+0.000, +0.902)` | `ParamChestZ`:['-10', '-6.67', '-3.33', '0', '3.33', '6.67', '10']; `ParamChestY`:['-10', '0', '10'] |
| 4 | `Warp12` | D_Torso_XY | Warp `8×12` | **必选** | `D_Torso_Z` → 子容器:`Warp13`,`Warp70`,`D_V22_Torso_Yaw` / 网格:V22_前倾景深暗影 | `[675.0,680.0,1525.0,1880.0]` (`850.0×1200.0`) | `torso`: `[-0.81, -0.41, +0.81, +1.05]` | `ParamChestZ`:['-10', '-6.67', '-3.33', '0', '3.33', '6.67', '10']; `ParamBodyLean`:['-10', '0', '10'] |
| 5 | `D_V22_Torso_Yaw` | D_V22_Torso_Yaw | Warp `6×8` | **必选** | `Warp12` → 子容器:`D_V26_Bust_Center_3D`,`D_V26_Bust_L_3D`,`D_V26_Bust_R_3D`等26个 | `[675.0,680.0,1525.0,1880.0]` (`850.0×1200.0`) | `torso`: `[-0.81, -0.41, +0.81, +1.05]` | `ParamChestX`:['-10', '0', '10']; `ParamChestY`:['-10', '0', '10']; `ParamPelvisX`:['-10', '0', '10'] |
| 6 | `D_V26_ChestShadow_Wrap` | D_V26_胸腔3D圆柱阴影容器 | Warp `2×2` | **必选** | `D_Torso_Z` → 网格:V26_胸腔右转3D圆柱影(MUL),V26_胸腔左转3D圆柱影(MUL) | `[620.0,880.0,1580.0,1780.0]` (`960.0×900.0`) | `torso`: `[-0.91, -0.17, +0.91, +0.93]` | —(仅Morph) |
| 7 | `D_V25_ShortsFront_3D` | D_V26_前片短裤3D曲面(10x10) | Warp `10×10` | **必选** | `D_V22_Torso_Yaw` → 网格:V25_独立前片短裤 | `[692.0,1472.0,1508.0,1880.0]` (`816.0×408.0`) | `pelvis`: `[-1.19, -0.50, +1.19, +0.05]` | `ParamPelvisX`:['-10', '0', '10'] |
| 8 | `D_V26_Buttock_L_3D` | D_V26_左后臀反相视差(6x6) | Warp `6×6` | **必选** | `D_V22_Torso_Yaw` → 网格:V26_左后臀(Flow) | `[692.0,1472.0,1508.0,1880.0]` (`816.0×408.0`) | `pelvis`: `[-1.19, -0.50, +1.19, +0.05]` | `ParamPelvisX`:['-10', '0', '10'] |
| 9 | `D_V26_Buttock_R_3D` | D_V26_右后臀反相视差(6x6) | Warp `6×6` | **必选** | `D_V22_Torso_Yaw` → 网格:V26_右后臀(Flow) | `[692.0,1472.0,1508.0,1880.0]` (`816.0×408.0`) | `pelvis`: `[-1.19, -0.50, +1.19, +0.05]` | `ParamPelvisX`:['-10', '0', '10'] |
| 10 | `D_V25_PelvisShadow_Wrap` | D_V25_骨盆3D圆柱阴影容器 | Warp `2×2` | **必选** | `D_Pelvis_Move` → 网格:V25_骨盆右转3D圆柱影(MUL),V25_骨盆左转3D圆柱影(MUL) | `[720.0,1520.0,1480.0,2720.0]` (`760.0×1200.0`) | `pelvis`: `[-1.10, -0.43, +1.10, +1.20]` | —(仅Morph) |

### 2. 逐变形器 9 宫格关键帧实测位移与 MorphTarget 明细

| ID（语义名） | 层级类型 | 参数极值 | 中心位移 `ctr (px / %W,%H)` 或 `dOrig / dAng` | 缩放 `sc` | 顶行 `top` / 中行 `mid` / 底行 `bot` 位移 (px) | 峰值位移 `max_px (max_pct%)` |
|---|---|---|---|---|---|---|
| `D_Body_Root` (D_ROT_D_Body_Root) | `MORPH` | `ParamBodyRX=-1` | `dOrig=(+0.0, +0.0), dAng=-1.8°` | `1.000` | 刚体旋转枢轴无行差分 | `1.8°` |
| `D_Body_Root` (D_ROT_D_Body_Root) | `MORPH` | `ParamBodyRX=1` | `dOrig=(+0.0, +0.0), dAng=+1.8°` | `1.000` | 刚体旋转枢轴无行差分 | `1.8°` |
| `D_Body_Root` (D_ROT_D_Body_Root) | `MORPH` | `ParamBodyX2=-1` | `dOrig=(+0.0, +0.0), dAng=-1.1°` | `1.000` | 刚体旋转枢轴无行差分 | `1.1°` |
| `D_Body_Root` (D_ROT_D_Body_Root) | `MORPH` | `ParamBodyX2=1` | `dOrig=(+0.0, +0.0), dAng=+1.1°` | `1.000` | 刚体旋转枢轴无行差分 | `1.1°` |
| `D_Pelvis_Move` (D_ROT_D_Pelvis_Move) | `GRID` | `ParamPelvisZ=-10` | `dOrig=(-56.0, +32.0), dAng=-7.2°` | `1.000` | 刚体旋转枢轴无行差分 | `7.2°` |
| `D_Pelvis_Move` (D_ROT_D_Pelvis_Move) | `GRID` | `ParamPelvisZ=10` | `dOrig=(+56.0, +32.0), dAng=+7.2°` | `1.000` | 刚体旋转枢轴无行差分 | `7.2°` |
| `D_Pelvis_Move` (D_ROT_D_Pelvis_Move) | `GRID` | `ParamPelvisY=-10` | `dOrig=(+0.0, +115.0), dAng=+0.0°` | `1.000` | 刚体旋转枢轴无行差分 | `0.0°` |
| `D_Pelvis_Move` (D_ROT_D_Pelvis_Move) | `GRID` | `ParamPelvisY=10` | `dOrig=(+0.0, -4.0), dAng=+0.0°` | `1.000` | 刚体旋转枢轴无行差分 | `0.0°` |
| `D_Pelvis_Move` (D_ROT_D_Pelvis_Move) | `GRID` | `ParamBodyLean=-10` | `dOrig=(+0.0, +10.0), dAng=+0.0°` | `1.065` | 刚体旋转枢轴无行差分 | `0.0°` |
| `D_Pelvis_Move` (D_ROT_D_Pelvis_Move) | `GRID` | `ParamBodyLean=10` | `dOrig=(+0.0, +28.0), dAng=+0.0°` | `0.940` | 刚体旋转枢轴无行差分 | `0.0°` |
| `D_Pelvis_Move` (D_ROT_D_Pelvis_Move) | `MORPH` | `ParamHipZ2=-1` | `dOrig=(+0.0, +42.0), dAng=+0.0°` | `1.000` | 刚体旋转枢轴无行差分 | `0.0°` |
| `D_Pelvis_Move` (D_ROT_D_Pelvis_Move) | `MORPH` | `ParamHipZ2=1` | `dOrig=(+0.0, +42.0), dAng=+0.0°` | `1.000` | 刚体旋转枢轴无行差分 | `0.0°` |
| `D_Pelvis_Move` (D_ROT_D_Pelvis_Move) | `MORPH` | `ParamHipX2=-1` | `dOrig=(-14.0, +0.0), dAng=+0.0°` | `1.000` | 刚体旋转枢轴无行差分 | `0.0°` |
| `D_Pelvis_Move` (D_ROT_D_Pelvis_Move) | `MORPH` | `ParamHipX2=1` | `dOrig=(+14.0, +0.0), dAng=+0.0°` | `1.000` | 刚体旋转枢轴无行差分 | `0.0°` |
| `D_Torso_Z` (D_ROT_D_Torso_Z) | `GRID` | `ParamChestZ=-10` | `dOrig=(-24.0, +28.0), dAng=-15.2°` | `1.000` | 刚体旋转枢轴无行差分 | `15.2°` |
| `D_Torso_Z` (D_ROT_D_Torso_Z) | `GRID` | `ParamChestZ=10` | `dOrig=(+24.0, +28.0), dAng=+15.2°` | `1.000` | 刚体旋转枢轴无行差分 | `15.2°` |
| `D_Torso_Z` (D_ROT_D_Torso_Z) | `GRID` | `ParamChestY=-10` | `dOrig=(+0.0, +16.0), dAng=+0.0°` | `1.000` | 刚体旋转枢轴无行差分 | `0.0°` |
| `D_Torso_Z` (D_ROT_D_Torso_Z) | `GRID` | `ParamChestY=10` | `dOrig=(+0.0, -12.0), dAng=+0.0°` | `1.000` | 刚体旋转枢轴无行差分 | `0.0°` |
| `Warp12` (D_Torso_XY) | `GRID` | `ParamChestZ=-10` | `(+13.9, +39.6)` / `(+1.6%, +3.3%)` | `(1.09, 1.07)` | T`(-26.0,+0.0)` / M`(-26.0,+0.0)` / B`(-7.5,-32.2)` | `149.2px (10.1%)` |
| `Warp12` (D_Torso_XY) | `GRID` | `ParamChestZ=10` | `(-13.9, +39.6)` / `(-1.6%, +3.3%)` | `(1.09, 1.07)` | T`(+26.0,+0.0)` / M`(+26.0,+0.0)` / B`(+7.5,-32.2)` | `149.2px (10.1%)` |
| `Warp12` (D_Torso_XY) | `GRID` | `ParamBodyLean=-10` | `(+0.0, -12.0)` / `(+0.0%, -1.0%)` | `(1.00, 1.02)` | T`(+0.0,-24.0)` / M`(+0.0,-9.4)` / B`(+0.0,+0.0)` | `62.6px (4.3%)` |
| `Warp12` (D_Torso_XY) | `GRID` | `ParamBodyLean=10` | `(+0.0, +22.0)` / `(+0.0%, +1.8%)` | `(1.19, 0.96)` | T`(+0.0,+44.0)` / M`(-0.0,+16.5)` / B`(+0.0,+0.0)` | `90.5px (6.2%)` |
| `Warp12` (D_Torso_XY) | `MORPH` | `ParamShoulderY=-1` | `(+0.0, +7.5)` / `(+0.0%, +0.6%)` | `(1.01, 0.99)` | T`(+0.0,+15.0)` / M`(+0.0,+0.0)` / B`(+0.0,+0.0)` | `16.3px (1.1%)` |
| `Warp12` (D_Torso_XY) | `MORPH` | `ParamShoulderY=1` | `(+0.0, -11.0)` / `(+0.0%, -0.9%)` | `(1.00, 1.02)` | T`(+0.0,-22.0)` / M`(+0.0,+0.0)` / B`(+0.0,+0.0)` | `24.4px (1.7%)` |
| `Warp12` (D_Torso_XY) | `MORPH` | `ParamShoulderZ=-1` | `(+2.5, -7.0)` / `(+0.3%, -0.6%)` | `(1.01, 1.01)` | T`(+5.0,+0.0)` / M`(+0.0,+0.0)` / B`(+0.0,+0.0)` | `14.9px (1.0%)` |
| `Warp12` (D_Torso_XY) | `MORPH` | `ParamShoulderZ=1` | `(-2.5, -7.0)` / `(-0.3%, -0.6%)` | `(1.01, 1.01)` | T`(-5.0,+0.0)` / M`(+0.0,+0.0)` / B`(+0.0,+0.0)` | `14.9px (1.0%)` |
| `Warp12` (D_Torso_XY) | `MORPH` | `ParamHipX2=-1` | `(-9.0, +0.0)` / `(-1.1%, +0.0%)` | `(1.02, 1.00)` | T`(+0.0,+0.0)` / M`(-1.8,+0.0)` / B`(-18.0,+0.0)` | `18.0px (1.2%)` |
| `Warp12` (D_Torso_XY) | `MORPH` | `ParamHipX2=1` | `(+9.0, +0.0)` / `(+1.1%, +0.0%)` | `(1.02, 1.00)` | T`(+0.0,+0.0)` / M`(+1.8,+0.0)` / B`(+18.0,+0.0)` | `18.0px (1.2%)` |
| `Warp12` (D_Torso_XY) | `MORPH` | `ParamLeanY=1` | `(+0.0, +7.0)` / `(+0.0%, +0.6%)` | `(1.06, 0.99)` | T`(+0.0,+14.0)` / M`(+0.0,+5.3)` / B`(+0.0,+0.0)` | `31.0px (2.1%)` |
| `D_V22_Torso_Yaw` (D_V22_Torso_Yaw) | `GRID` | `ParamChestX=-10` | `(+0.0, +0.0)` / `(+0.0%, +0.0%)` | `(1.00, 1.00)` | T`(+0.0,+0.0)` / M`(-32.3,+0.1)` / B`(+0.0,+0.0)` | `66.0px (4.5%)` |
| `D_V22_Torso_Yaw` (D_V22_Torso_Yaw) | `GRID` | `ParamChestX=10` | `(+0.0, +0.0)` / `(+0.0%, +0.0%)` | `(1.00, 1.00)` | T`(+0.0,+0.0)` / M`(+32.3,+0.1)` / B`(+0.0,+0.0)` | `66.0px (4.5%)` |
| `D_V22_Torso_Yaw` (D_V22_Torso_Yaw) | `GRID` | `ParamChestY=-10` | `(+0.0, -8.0)` / `(+0.0%, -0.7%)` | `(1.00, 0.99)` | T`(+0.0,+0.0)` / M`(+0.0,+0.0)` / B`(+0.0,-16.0)` | `16.0px (1.1%)` |
| `D_V22_Torso_Yaw` (D_V22_Torso_Yaw) | `GRID` | `ParamChestY=10` | `(+0.0, +6.0)` / `(+0.0%, +0.5%)` | `(1.00, 1.01)` | T`(+0.0,+0.0)` / M`(+0.0,+0.0)` / B`(+0.0,+12.0)` | `12.0px (0.8%)` |
| `D_V22_Torso_Yaw` (D_V22_Torso_Yaw) | `GRID` | `ParamPelvisX=-10` | `(+0.0, +2.6)` / `(+0.0%, +0.2%)` | `(1.00, 1.00)` | T`(+0.0,+0.0)` / M`(+0.0,+0.0)` / B`(-12.8,+0.9)` | `48.9px (3.3%)` |
| `D_V22_Torso_Yaw` (D_V22_Torso_Yaw) | `GRID` | `ParamPelvisX=10` | `(+0.0, +2.6)` / `(+0.0%, +0.2%)` | `(1.00, 1.00)` | T`(+0.0,+0.0)` / M`(+0.0,+0.0)` / B`(+12.8,+0.9)` | `48.9px (3.3%)` |
| `D_V26_ChestShadow_Wrap` (D_V26_胸腔3D圆柱阴影容器) | 静态/零增量 | — | `(0, 0)` | `(1.00, 1.00)` | 仅继承父容器变换或待扩展占位 | `0.0px (0.0%)` |
| `D_V25_ShortsFront_3D` (D_V26_前片短裤3D曲面(10x10)) | `GRID` | `ParamPelvisX=-10` | `(+0.0, +0.2)` / `(+0.0%, +0.0%)` | `(1.00, 1.01)` | T`(-6.9,+0.6)` / M`(-6.9,+0.6)` / B`(-6.9,+0.6)` | `18.2px (2.0%)` |
| `D_V25_ShortsFront_3D` (D_V26_前片短裤3D曲面(10x10)) | `GRID` | `ParamPelvisX=10` | `(+0.0, +0.2)` / `(+0.0%, +0.0%)` | `(1.00, 1.01)` | T`(+6.9,+0.6)` / M`(+6.9,+0.6)` / B`(+6.9,+0.6)` | `18.2px (2.0%)` |
| `D_V26_Buttock_L_3D` (D_V26_左后臀反相视差(6x6)) | `GRID` | `ParamPelvisX=-10` | `(+34.0, -10.5)` / `(+4.2%, -2.6%)` | `(1.06, 1.01)` | T`(+35.4,-12.1)` / M`(+42.1,-12.7)` / B`(+42.1,-12.7)` | `66.8px (7.3%)` |
| `D_V26_Buttock_L_3D` (D_V26_左后臀反相视差(6x6)) | `GRID` | `ParamPelvisX=10` | `(+12.0, +10.0)` / `(+1.5%, +2.4%)` | `(1.09, 1.03)` | T`(+22.6,+4.9)` / M`(+10.9,+5.3)` / B`(-7.8,+11.3)` | `49.5px (5.4%)` |
| `D_V26_Buttock_R_3D` (D_V26_右后臀反相视差(6x6)) | `GRID` | `ParamPelvisX=-10` | `(-12.0, +10.0)` / `(-1.5%, +2.4%)` | `(1.09, 1.03)` | T`(-22.6,+4.9)` / M`(-10.9,+5.3)` / B`(+7.8,+11.3)` | `49.5px (5.4%)` |
| `D_V26_Buttock_R_3D` (D_V26_右后臀反相视差(6x6)) | `GRID` | `ParamPelvisX=10` | `(-34.0, -10.5)` / `(-4.2%, -2.6%)` | `(1.06, 1.01)` | T`(-35.4,-12.1)` / M`(-42.1,-12.7)` / B`(-42.1,-12.7)` | `66.8px (7.3%)` |
| `D_V25_PelvisShadow_Wrap` (D_V25_骨盆3D圆柱阴影容器) | 静态/零增量 | — | `(0, 0)` | `(1.00, 1.00)` | 仅继承父容器变换或待扩展占位 | `0.0px (0.0%)` |

---

## 六、胸腹胯三段躯干跨模型迁移实操指南

### 1. 100% 通用刚柔并济躯干脊柱架构（所有人形角色零裁剪必建）
星猫躯干核心只有 **10 个活跃变形器**（`3` 个 Rotation + `7` 个 Warp），是全模型**迁移性价比最高**的脊梁骨架——任何人形角色（男女老少、Q 版写实）都 100% 原样沿用此树：
```text
D_Body_Root (落地枢轴: ground_floor)
 └─ D_Pelvis_Move (骨盆旋转平移枢轴: pelvis_center)
     ├─ D_V25_PelvisShadow_Wrap (骨盆圆柱体积阴影容器)
     └─ D_Torso_Z (腰椎弯折枢轴: pelvis_center 上移 20.5% 腰距)
         ├─ D_V26_ChestShadow_Wrap (胸腔圆柱体积阴影容器)
         └─ Warp12 (D_Torso_XY, 6×8 躯干宏观透视)
             └─ D_V22_Torso_Yaw (10×14 核心胸腹扭转+呼吸+前倾)
                 ├─ D_V25_ShortsFront_3D (10×10 胯前曲面)
                 ├─ D_V26_Buttock_L_3D (6×6 左后臀反相视差)
                 └─ D_V26_Buttock_R_3D (6×6 右后臀反相视差)
```
> **重要排坑**：星猫参考 `.cmo3` 中可见 `Warp13 (D_Breath)`、`Warp14/15 (D_Bust_L/R_Phys)`、`D_V26_Bust_L/R/Center_3D`、`D_V26_Body_Flesh` 等旧节点——经实测它们在 V36.2 里都是**历史隐藏壳（见 [手册 15 Part D](15-complete-warp-catalog-and-migration.md)）**！呼吸与胸腔微扭已经统一收口到 **`D_V22_Torso_Yaw (10×14)`**，胸衣/胸部立体感则由上衣/胸部的独立 3D 容器承接（详见 [手册 10](10-garment-fit-and-wrap.md)）。新模型若为**紧身/泳装/无外衣素体**，可按需重新启用左右独立 `6×6` 胸球 Warp 挂在 `D_V22_Torso_Yaw` 下。

### 2. 三大体型差异的精准缩放与参数调校
- **肩宽/腰臀比变化（如宽肩成男 vs 沙漏少女）**：`torso` 锚框横向由 `shoulder_w = shoulder_r.x - shoulder_l.x` 决定，`pelvis` 锚框横向由 `hip_w = hip_r.x - hip_l.x` 决定。运行 `rig_migration_planner.py` 后，`Warp12` 与 `D_V22_Torso_Yaw` 会自动贴合目标肩宽与躯干高度，且 `D_V22_Torso_Yaw` 顶部 6 行承接胸腔（`ParamChestX/Y`）、底部 4 行平滑过渡到骨盆（`ParamPelvisX`），避免腰部折断。
- **胸围差异（平胸/男性 vs 丰满女性）**：
  - 平胸/男性：`D_V22_Torso_Yaw` 上 `ParamBreath=1` 改为**整片锁骨与肋弓微上提 `1.5%H` + 胸廓横扩 `1.02×`**，删去下垂回弹；
  - 丰满女性：在 `D_V22_Torso_Yaw` 下新增左右独立 `Bust_L/R (6×6)`，绑定 `ParamBustX/Y` 独立 MorphTarget（`±6~9%` 胸宽位移 + 近胸放大远胸压扁）。
- **Q 版短躯干**：`D_Torso_Z` 的 `ParamChestZ=±10` 旋转角（星猫 `±15.2°`）可减至 **`±11°`**，`d_origin` 平移量由脚本按 `torso` 框自动等比缩小，避免短腰折成直角。

### 3. 躯干与下肢 0.000px 衔接铁律
`D_Pelvis_Move` 上的每一像素垂直位移（星猫 `ParamPelvisY=-10 → +115.0px`、`ParamHipZ2=±1 → +42.0px`）都是整个下半身防撕裂的「基准真值」。在任何新模型上，**必须先锁定 `D_Pelvis_Move` 的目标像素位移（脚本自动输出），再把分毫不差的同一数值抄入 [手册 07](07-legs-rigging.md) 的 `D_V25_Leg_L/R_Outer` 顶行**！
