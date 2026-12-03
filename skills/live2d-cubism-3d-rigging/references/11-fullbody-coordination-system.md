# 子技能 11：如何把身体全部运动协调起来做成一套系统

---

## 一、全局变形器树状拓扑（`293` 变形器 = `270` Warp + `23` Rotation，最大深度 `13`）

全部 `23` 个刚体 `RotationDeformer` 构成全身骨架主干（实采自 [star_neko_v36_2_deformer_tree.json](../examples/manifests/star_neko_v36_2_deformer_tree.json)）：

```text
D_Body_Root (Rotation, 地面踝线枢轴)
 ├─ D_V25_Leg_L_Outer / R_Outer (Warp 6x16, 脚底锁地) -> Inner (6x24, 3/4转身)
 └─ D_Pelvis_Move (Rotation, [PelvisZ(7), PelvisY(3), BodyLean(3)] = 67 kf)
     ├─ D_Leg_L_Hip -> Knee  /  D_Leg_R_Hip -> Knee
     ├─ D_Tail_Base (Rotation, [PelvisZ, PelvisX, PelvisY] = 29 kf)
     ├─ D_V28_Skirt_Outer / Petticoat / WaistChain / Coattail_L/R
     └─ D_Torso_Z (Rotation, [ChestZ(7), ChestY(3)] = 21 kf)
         ├─ D_V22_Torso_Yaw / D_V28_Collar / Bodice_L/R / Pendant
         ├─ D_Arm_L_Shoulder (72 kf) -> Elbow (31 kf) -> Wrist (29 kf)
         ├─ D_Arm_R_Shoulder (72 kf) -> Elbow (31 kf) -> Wrist (29 kf)
         └─ D_V23_Neck_Bone (32 kf)
             └─ D_Head_XY_Tilt (33 kf)
                 └─ D_V12_Head_LeanComp (9 kf)
                     └─ D_Head_Z (10 kf) -> 五官 / 64层头发 / D_Ear_L/R_XY (25 kf)
```

---

## 二、防关键帧组合爆炸的正交分解公式

在 Live2D 中，一个节点绑定 $m$ 个参数（键数分别为 $k_1, \dots, k_m$）会产生笛卡尔积关键帧：
$$K_{\text{total}} = \prod_{i=1}^{m} k_i$$
- **错误做法**：把 `AngleX(3) × AngleY(3) × BodyX(3) × Lean(3)` 绑在同一个变形器上 $\Rightarrow 3^4 = 81$ 帧，极难维护；
- **星猫正交拆分法**：将 4 个参数拆到父子两层变形器（如 `D_Head_XY_Tilt` 担 `X×Y` + `D_V12_Head_LeanComp` 担 `Lean×Y`），总关键帧从 $81$ 降至 $9 + 9 = 18$ 帧，**工作量缩减 78% 且互不干扰**！
- **工程硬上限**：除肩关节焊接（`72 kf`）与 7 键 `D_Pelvis_Move`（`67 kf`）外，全模型绝大多数变形器严格控制在 `<= 49` 帧（`7×7` 九宫格）或 `<= 27` 帧（`3×3×3`）。

---

## 三、T1 骨架物理信号流：4 个主控输入派生全身协调律动

外部面捕/身捕**只需驱动 4 个原始参数 + 1 个自动呼吸**，通过 **T1 20 组骨架物理** 自动派生出胸、胯、腿、肩、臂、头颈的相位差与反相平衡：

```mermaid
flowchart LR
    In["面捕输入:<br/>BodyAngleX/Y/Z + BodyLean + Breath"] --> Chest["胸腔领跑 (PS1/5/8)<br/>ParamChestX/Y/Z[7键]"]
    In --> Pelvis["盆骨滞后 (PS3/9) + 脚底弧摆 (PS2)<br/>ParamPelvisX/Y + ParamBodyRX"]
    Chest -->|"PS6 (Reflect=True)"| PelvisZ["反向顶胯 ParamPelvisZ"]
    Chest -->|"PS7 (Reflect=True)"| LegZ["双腿平行柔弓 ParamLegZ"]
    Pelvis -->|"PS4 二次级联"| LegTuck["转身自动并腿 ParamLegTuck"]
    Chest -->|"PS13/14/17/18"| Arms["耸肩滞后 + 双臂错峰三段长鞭"]
    In -->|"PS10/11/12 快中慢"| Lean["LeanY2(影快) / LeanY(主中) / LeanY3(梢慢)"]
```

---

## 四、12 姿态自动化总成验证清单（`cubism_animate_poses`）

每次大幅修改骨骼或物理后，用以下 6 组核心极限姿态做回归验收（全量 12 姿态见图 `24`）：
```json
[
  {"name": "Neutral",     "params": {"ParamAngleX": 0,   "ParamBodyAngleX": 0,   "ParamBodyLean": 0}},
  {"name": "TurnR_Full",  "params": {"ParamAngleX": 30,  "ParamBodyAngleX": 10,  "ParamChestX": 10, "ParamPelvisX": 10}},
  {"name": "TurnL_Full",  "params": {"ParamAngleX": -30, "ParamBodyAngleX": -10, "ParamChestX": -10,"ParamPelvisX": -10}},
  {"name": "CounterSway", "params": {"ParamChestZ": 10,  "ParamPelvisZ": -10, "ParamLegZ": -1}},
  {"name": "FwdLean",     "params": {"ParamBodyLean": 10,"ParamAngleY": 20}},
  {"name": "BackLean",    "params": {"ParamBodyLean": -10,"ParamAngleY": -20}}
]
```

![全身 3D 转身、肩衣胸型与飘带总成验收](../assets/24_fullbody_master_3d_turn_qc.png)

---

## 五、全模型 `392` 网格与 `270` WarpDeformer 顶点预算总账（星猫 V36.2 实采）

### 1. 全局网格规模与算力分布

| 统计维度 | 实测数值 | 工程意义 |
|---|---|---|
| **ArtMesh 总数 / 可见激活数** | `392` 个 / `307` 个 | 含 `85` 个隐藏/备用层，导出 `.moc3` 时仅参与计算的激活网格占主导 |
| **全模型总顶点数 / 总三角面** | **`41,102` 顶点 / `66,467` 三角面** | 可见激活部分为 **`33,512` 顶点 / `54,577` 三角面** |
| **直绑顶点 ArtMesh vs 变形器驱动** | `115` 个直绑 / `277` 个纯变形器驱动 | 直绑集中在五官（眼/嘴）与动态光影（`CylSh/Hi`），大面积形变全由变形器统筹 |
| **WarpDeformer 分辨率直方图** | `4×8` (`39`个), `4×6` (`23`个), `4×4` (`22`个), `2×2` (`17`个), `4×10` (`14`个), `6×10` (`12`个), `4×12` (`12`个) | 长链条头发/飘带用 `4×8 / 4×10 / 4×12`；精细局部（星钻/嘴/眼）用 `4×4 / 3×3 / 2×2`；腿部用 `6×24` |
| **MorphTarget 累加式节点** | **`137` 个变形器 + `14` 个 ArtMesh** | 全部物理与 VBridger 微表情采用累加式 BlendShape，**零乘法爆炸** |

### 2. MorphTarget 与主九宫格无冲突叠加规则
在全模型 `178` 个参数中，已有 `174` 个形成有效绑定。星猫将**所有物理波浪与微表情**（如 `ParamHairFrontX1..3`、`ParamSkirtX1..3`、`ParamCheekPuff`、`ParamTongueOut`、`ParamEyeLPhys1`）全部作为 **MorphTarget 累加项**挂在对应的子节点 WarpDeformer 或 ArtMesh 上：
- **底层公式**：$$P_{\text{final}} = W_{\text{base}}(\text{AngleX/Y}, \text{ChestX/Y}) + \sum_{k} w_k\,\Delta P_{\text{morph}, k}$$
- **防冲突原则**：同一参数绝不既在父级变形器做普通关键帧、又在子级做同向大位移，确保各层责任边界清晰、可独立热插拔调试。

---

<!-- WARP_DOSSIER_V36_2_START -->

## 六、全身协调主干：17 个刚体旋转骨架 + 14 个跨域枢纽 Warp 全景档案

> 全身协调系统（Full-Body Coordination）的本质不是让 223 个变形器各自乱动，而是通过 **17 个刚体 `RotationDeformer` 脊柱树** 与 **14 个跨域枢纽 `WarpDeformer`** 建立严格的「**单源驱动、层级衰减、零缝焊死**」坐标系。

### 1. 全身 17 刚体旋转骨架总表（严格搭建顺序 1 → 17）

| # | ID | 语义名 | 类型 / 格数 | 级别 | 父节点 → 直接可见子网格/子变形器 | 星猫包络 `[x0,y0,x1,y1]` (`W×H`) | 局部锚框归一化包络 | 绑定参数（断点） |
|---:|---|---|---|---|---|---|---|---|
| 1 | `D_Body_Root` | D_ROT_D_Body_Root | Rotation | **必选** | `ROOT` → 子容器:`Warp`,`Warp2`等5个 / 网格:堆堆袜投影 | `(1100.0, 3730.0)` | `root`: `(+0.000, +0.000)` | —(仅Morph) |
| 2 | `D_Pelvis_Move` | D_ROT_D_Pelvis_Move | Rotation | **必选** | `D_Body_Root` → 子容器:`D_Tail_Base`,`D_Torso_Z`等4个 | `(1100.0, 1840.0)` | `pelvis`: `(+0.000, +0.000)` | `ParamPelvisZ`:['-10', '-6.67', '-3.33', '0', '3.33', '6.67', '10']; `ParamPelvisY`:['-10', '0', '10']; `ParamBodyLean`:['-10', '0', '10'] |
| 3 | `D_Tail_Base` | D_ROT_D_Tail_Base | Rotation | 可选:`has_tail` | `D_Pelvis_Move` → 子容器:`Warp3` | `(1105.0, 1730.0)` | `tail`: `(+0.013, -0.115)` | `ParamPelvisZ`:['-10', '0', '10']; `ParamPelvisX`:['-10', '0', '10']; `ParamPelvisY`:['-10', '0', '10'] |
| 4 | `D_Torso_Z` | D_ROT_D_Torso_Z | Rotation | **必选** | `D_Pelvis_Move` → 子容器:`Warp12`,`D_Arm_L_Shoulder`等5个 | `(1100.0, 1760.0)` | `torso`: `(+0.000, +0.902)` | `ParamChestZ`:['-10', '-6.67', '-3.33', '0', '3.33', '6.67', '10']; `ParamChestY`:['-10', '0', '10'] |
| 5 | `D_Arm_L_Shoulder` | D_ROT_D_Arm_L_Shoulder | Rotation | **必选** | `D_Torso_Z` → 子容器:`D_Arm_L_Elbow`,`D_V28_Sleeve_L_Back`等8个 / 网格:V29_无白边左上臂,V35_UpperArmL_3DSh等3层 | `(840.3, 1004.6)` | `arm_l`: `(+0.000, +0.000)` | `ParamChestZ`:['-10', '-6.67', '-3.33', '0', '3.33', '6.67', '10']; `ParamBodyLean`:['-10', '0', '10']; `ParamChestX`:['-10', '0', '10'] |
| 6 | `D_Arm_L_Elbow` | D_ROT_D_Arm_L_Elbow | Rotation | **必选** | `D_Arm_L_Shoulder` → 子容器:`D_Arm_L_Wrist` / 网格:左前臂 | `(669.2, 1488.7)` | `arm_l`: `(-0.421, +0.631)` | `ParamChestZ`:['-10', '0', '10']; `ParamChestY`:['-10', '0', '10']; `ParamBodyLean`:['-10', '0', '10'] |
| 7 | `D_Arm_L_Wrist` | D_ROT_D_Arm_L_Wrist | Rotation | **必选** | `D_Arm_L_Elbow` → 网格:V29_洁净左手 | `(422.5, 1790.0)` | `arm_l`: `(-1.028, +1.023)` | `ParamChestZ`:['-10', '0', '10']; `ParamChestY`:['-10', '0', '10']; `ParamBodyLean`:['-10', '0', '10'] |
| 8 | `D_Arm_R_Shoulder` | D_ROT_D_Arm_R_Shoulder | Rotation | **必选** | `D_Torso_Z` → 子容器:`D_Arm_R_Elbow`,`D_V28_Sleeve_R_Back`等8个 / 网格:V29_无白边右上臂,V35_UpperArmR_3DSh等3层 | `(1367.3, 994.3)` | `arm_r`: `(+0.000, +0.000)` | `ParamChestZ`:['-10', '-6.67', '-3.33', '0', '3.33', '6.67', '10']; `ParamBodyLean`:['-10', '0', '10']; `ParamChestX`:['-10', '0', '10'] |
| 9 | `D_Arm_R_Elbow` | D_ROT_D_Arm_R_Elbow | Rotation | **必选** | `D_Arm_R_Shoulder` → 子容器:`D_Arm_R_Wrist` / 网格:右前臂 | `(1533.9, 1477.6)` | `arm_r`: `(+0.410, +0.630)` | `ParamChestZ`:['-10', '0', '10']; `ParamChestY`:['-10', '0', '10']; `ParamBodyLean`:['-10', '0', '10'] |
| 10 | `D_Arm_R_Wrist` | D_ROT_D_Arm_R_Wrist | Rotation | **必选** | `D_Arm_R_Elbow` → 网格:V29_洁净右手 | `(1777.3, 1783.2)` | `arm_r`: `(+1.010, +1.029)` | `ParamChestZ`:['-10', '0', '10']; `ParamChestY`:['-10', '0', '10']; `ParamBodyLean`:['-10', '0', '10'] |
| 11 | `D_Head_Z` | D_ROT_D_Head_Z | Rotation | **必选** | `D_V12_Head_LeanComp` → 子容器:`Warp24`,`Warp72` | `(1109.0, 825.0)` | `head_pivot`: `(+0.000, +0.000)` | `ParamAngleZ`:['-30', '0', '30']; `ParamBodyLean`:['-10', '0', '10'] |
| 12 | `D_Ear_L_XY` | D_ROT_D_Ear_L_XY | Rotation | 可选:`has_cat_ears` | `Warp24` → 子容器:`D_Ear_L_3D_XY` | `(965.0, 460.0)` | `head`: `(-0.692, -0.380)` | `ParamAngleX`:['-30', '-15', '0', '15', '30']; `ParamAngleY`:['-30', '-15', '0', '15', '30'] |
| 13 | `D_Ear_R_XY` | D_ROT_D_Ear_R_XY | Rotation | 可选:`has_cat_ears` | `Warp24` → 子容器:`D_Ear_R_3D_XY` | `(1265.0, 460.0)` | `head`: `(+0.730, -0.380)` | `ParamAngleX`:['-30', '-15', '0', '15', '30']; `ParamAngleY`:['-30', '-15', '0', '15', '30'] |
| 14 | `D_HairOrnament_Phys` | D_ROT_D_HairOrnament_Phys | Rotation | 可选:`has_hair_ornament` | `Warp42` → 子容器:`Warp66` | `(1355.0, 495.0)` | `head`: `(+1.156, -0.252)` | `ParamHairOrnament`:['-1', '0', '1'] |
| 15 | `D_Head_XY_Tilt` | D_ROT_D_Head_XY_Tilt | Rotation | **必选** | `D_V23_Neck_Bone` → 子容器:`D_V12_Head_LeanComp`,`D_V33_Head_ShL`等4个 | `(1109.0, 825.0)` | `head_pivot`: `(+0.000, +0.000)` | `ParamAngleX`:['-30', '0', '30']; `ParamAngleY`:['-30', '0', '30']; `ParamChestZ`:['-10', '0', '10'] |
| 16 | `D_V12_Head_LeanComp` | D_V12_Head_LeanComp | Rotation | **必选** | `D_Head_XY_Tilt` → 子容器:`D_Head_Z` | `(1109.0, 825.0)` | `head_pivot`: `(+0.000, +0.000)` | `ParamBodyLean`:['-10', '0', '10']; `ParamAngleY`:['-30', '0', '30'] |
| 17 | `D_V23_Neck_Bone` | D_V23_颈部骨架 | Rotation | **必选** | `D_Torso_Z` → 子容器:`D_Head_XY_Tilt`,`D_V33_Head_JawSh` | `(1100.0, 1020.0)` | `neck`: `(+0.000, +1.000)` | `ParamAngleZ`:['-30', '0', '30']; `ParamAngleX`:['-30', '0', '30']; `ParamChestZ`:['-10', '0', '10'] |

### 2. 17 刚体旋转骨架全量实测角度/平移与滞后 MorphTarget 明细

| ID（语义名） | 层级 | 参数极值 | 中心位移 `ctr (px / %)` 或 `dOrig / dAng` | 缩放 `sc` | 顶行 `T` / 中行 `M` / 底行 `B` (px) | 峰值 `max_px (max_pct%)` |
|---|---|---|---|---|---|---|
| `D_Body_Root` (D_ROT_D_Body_Root) | `MORPH` | `ParamBodyRX=-1` | `dOrig=(+0.0, +0.0), dAng=-1.8°` | `1.000` | 刚体旋转 | `1.8°` |
| `D_Body_Root` (D_ROT_D_Body_Root) | `MORPH` | `ParamBodyRX=1` | `dOrig=(+0.0, +0.0), dAng=+1.8°` | `1.000` | 刚体旋转 | `1.8°` |
| `D_Body_Root` (D_ROT_D_Body_Root) | `MORPH` | `ParamBodyX2=-1` | `dOrig=(+0.0, +0.0), dAng=-1.1°` | `1.000` | 刚体旋转 | `1.1°` |
| `D_Body_Root` (D_ROT_D_Body_Root) | `MORPH` | `ParamBodyX2=1` | `dOrig=(+0.0, +0.0), dAng=+1.1°` | `1.000` | 刚体旋转 | `1.1°` |
| `D_Pelvis_Move` (D_ROT_D_Pelvis_Move) | `GRID` | `ParamPelvisZ=-10` | `dOrig=(-56.0, +32.0), dAng=-7.2°` | `1.000` | 刚体旋转 | `7.2°` |
| `D_Pelvis_Move` (D_ROT_D_Pelvis_Move) | `GRID` | `ParamPelvisZ=10` | `dOrig=(+56.0, +32.0), dAng=+7.2°` | `1.000` | 刚体旋转 | `7.2°` |
| `D_Pelvis_Move` (D_ROT_D_Pelvis_Move) | `GRID` | `ParamPelvisY=-10` | `dOrig=(+0.0, +115.0), dAng=+0.0°` | `1.000` | 刚体旋转 | `0.0°` |
| `D_Pelvis_Move` (D_ROT_D_Pelvis_Move) | `GRID` | `ParamPelvisY=10` | `dOrig=(+0.0, -4.0), dAng=+0.0°` | `1.000` | 刚体旋转 | `0.0°` |
| `D_Pelvis_Move` (D_ROT_D_Pelvis_Move) | `GRID` | `ParamBodyLean=-10` | `dOrig=(+0.0, +10.0), dAng=+0.0°` | `1.065` | 刚体旋转 | `0.0°` |
| `D_Pelvis_Move` (D_ROT_D_Pelvis_Move) | `GRID` | `ParamBodyLean=10` | `dOrig=(+0.0, +28.0), dAng=+0.0°` | `0.940` | 刚体旋转 | `0.0°` |
| `D_Pelvis_Move` (D_ROT_D_Pelvis_Move) | `MORPH` | `ParamHipZ2=-1` | `dOrig=(+0.0, +42.0), dAng=+0.0°` | `1.000` | 刚体旋转 | `0.0°` |
| `D_Pelvis_Move` (D_ROT_D_Pelvis_Move) | `MORPH` | `ParamHipZ2=1` | `dOrig=(+0.0, +42.0), dAng=+0.0°` | `1.000` | 刚体旋转 | `0.0°` |
| `D_Pelvis_Move` (D_ROT_D_Pelvis_Move) | `MORPH` | `ParamHipX2=-1` | `dOrig=(-14.0, +0.0), dAng=+0.0°` | `1.000` | 刚体旋转 | `0.0°` |
| `D_Pelvis_Move` (D_ROT_D_Pelvis_Move) | `MORPH` | `ParamHipX2=1` | `dOrig=(+14.0, +0.0), dAng=+0.0°` | `1.000` | 刚体旋转 | `0.0°` |
| `D_Tail_Base` (D_ROT_D_Tail_Base) | `GRID` | `ParamPelvisZ=-10` | `dOrig=(+0.0, +0.0), dAng=-11.0°` | `1.000` | 刚体旋转 | `11.0°` |
| `D_Tail_Base` (D_ROT_D_Tail_Base) | `GRID` | `ParamPelvisZ=10` | `dOrig=(+0.0, +0.0), dAng=+11.0°` | `1.000` | 刚体旋转 | `11.0°` |
| `D_Tail_Base` (D_ROT_D_Tail_Base) | `GRID` | `ParamPelvisX=-10` | `dOrig=(-10.0, +0.0), dAng=-8.5°` | `1.000` | 刚体旋转 | `8.5°` |
| `D_Tail_Base` (D_ROT_D_Tail_Base) | `GRID` | `ParamPelvisX=10` | `dOrig=(+10.0, +0.0), dAng=+8.5°` | `1.000` | 刚体旋转 | `8.5°` |
| `D_Tail_Base` (D_ROT_D_Tail_Base) | `GRID` | `ParamPelvisY=-10` | `dOrig=(+0.0, +0.0), dAng=+11.0°` | `1.000` | 刚体旋转 | `11.0°` |
| `D_Tail_Base` (D_ROT_D_Tail_Base) | `GRID` | `ParamPelvisY=10` | `dOrig=(+0.0, +0.0), dAng=-4.0°` | `1.000` | 刚体旋转 | `4.0°` |
| `D_Tail_Base` (D_ROT_D_Tail_Base) | `MORPH` | `ParamTailBaseBS=-1` | `dOrig=(+0.0, +0.0), dAng=-18.0°` | `1.000` | 刚体旋转 | `18.0°` |
| `D_Tail_Base` (D_ROT_D_Tail_Base) | `MORPH` | `ParamTailBaseBS=1` | `dOrig=(+0.0, +0.0), dAng=+18.0°` | `1.000` | 刚体旋转 | `18.0°` |
| `D_Torso_Z` (D_ROT_D_Torso_Z) | `GRID` | `ParamChestZ=-10` | `dOrig=(-24.0, +28.0), dAng=-15.2°` | `1.000` | 刚体旋转 | `15.2°` |
| `D_Torso_Z` (D_ROT_D_Torso_Z) | `GRID` | `ParamChestZ=10` | `dOrig=(+24.0, +28.0), dAng=+15.2°` | `1.000` | 刚体旋转 | `15.2°` |
| `D_Torso_Z` (D_ROT_D_Torso_Z) | `GRID` | `ParamChestY=-10` | `dOrig=(+0.0, +16.0), dAng=+0.0°` | `1.000` | 刚体旋转 | `0.0°` |
| `D_Torso_Z` (D_ROT_D_Torso_Z) | `GRID` | `ParamChestY=10` | `dOrig=(+0.0, -12.0), dAng=+0.0°` | `1.000` | 刚体旋转 | `0.0°` |
| `D_Arm_L_Shoulder` (D_ROT_D_Arm_L_Shoulder) | `GRID` | `ParamChestZ=-10` | `dOrig=(-33.2, -6.2), dAng=+11.5°` | `1.000` | 刚体旋转 | `11.5°` |
| `D_Arm_L_Shoulder` (D_ROT_D_Arm_L_Shoulder) | `GRID` | `ParamChestZ=10` | `dOrig=(+34.3, +4.6), dAng=-11.5°` | `1.000` | 刚体旋转 | `11.5°` |
| `D_Arm_L_Shoulder` (D_ROT_D_Arm_L_Shoulder) | `GRID` | `ParamBodyLean=-10` | `dOrig=(+28.6, -25.2), dAng=+2.0°` | `0.878` | 刚体旋转 | `2.0°` |
| `D_Arm_L_Shoulder` (D_ROT_D_Arm_L_Shoulder) | `GRID` | `ParamBodyLean=10` | `dOrig=(-35.3, +40.9), dAng=-4.5°` | `1.069` | 刚体旋转 | `4.5°` |
| `D_Arm_L_Shoulder` (D_ROT_D_Arm_L_Shoulder) | `GRID` | `ParamChestX=-10` | `dOrig=(+2.8, -3.3), dAng=-3.5°` | `0.855` | 刚体旋转 | `3.5°` |
| `D_Arm_L_Shoulder` (D_ROT_D_Arm_L_Shoulder) | `GRID` | `ParamChestX=10` | `dOrig=(+8.9, +1.2), dAng=+1.5°` | `1.068` | 刚体旋转 | `1.5°` |
| `D_Arm_L_Shoulder` (D_ROT_D_Arm_L_Shoulder) | `MORPH` | `ParamShoulderY=1` | `dOrig=(+3.3, -12.8), dAng=+0.0°` | `1.000` | 刚体旋转 | `0.0°` |
| `D_Arm_L_Shoulder` (D_ROT_D_Arm_L_Shoulder) | `MORPH` | `ParamShoulderY=-1` | `dOrig=(-2.0, +8.8), dAng=+0.0°` | `1.000` | 刚体旋转 | `0.0°` |
| `D_Arm_L_Shoulder` (D_ROT_D_Arm_L_Shoulder) | `MORPH` | `ParamShoulderZ=1` | `dOrig=(-3.1, +4.7), dAng=+0.0°` | `1.000` | 刚体旋转 | `0.0°` |
| `D_Arm_L_Shoulder` (D_ROT_D_Arm_L_Shoulder) | `MORPH` | `ParamShoulderZ=-1` | `dOrig=(+3.1, -4.7), dAng=+0.0°` | `1.000` | 刚体旋转 | `0.0°` |
| `D_Arm_L_Shoulder` (D_ROT_D_Arm_L_Shoulder) | `MORPH` | `ParamArmZL=-1` | `dOrig=(+0.0, -0.5), dAng=+6.5°` | `1.000` | 刚体旋转 | `6.5°` |
| `D_Arm_L_Shoulder` (D_ROT_D_Arm_L_Shoulder) | `MORPH` | `ParamArmZL=1` | `dOrig=(+0.1, +0.5), dAng=-6.5°` | `1.000` | 刚体旋转 | `6.5°` |
| `D_Arm_L_Shoulder` (D_ROT_D_Arm_L_Shoulder) | `MORPH` | `ParamArmL=-1` | `dOrig=(+0.2, +0.7), dAng=-10.0°` | `1.000` | 刚体旋转 | `10.0°` |
| `D_Arm_L_Shoulder` (D_ROT_D_Arm_L_Shoulder) | `MORPH` | `ParamArmL=1` | `dOrig=(+0.2, -1.1), dAng=+14.0°` | `1.000` | 刚体旋转 | `14.0°` |
| `D_Arm_L_Shoulder` (D_ROT_D_Arm_L_Shoulder) | `MORPH` | `ParamLeanY=1` | `dOrig=(-3.7, +8.6), dAng=-2.5°` | `0.945` | 刚体旋转 | `2.5°` |
| `D_Arm_L_Elbow` (D_ROT_D_Arm_L_Elbow) | `GRID` | `ParamChestZ=-10` | `dOrig=(+0.0, +0.0), dAng=-8.0°` | `1.000` | 刚体旋转 | `8.0°` |
| `D_Arm_L_Elbow` (D_ROT_D_Arm_L_Elbow) | `GRID` | `ParamChestZ=10` | `dOrig=(+0.0, +0.0), dAng=+6.0°` | `1.000` | 刚体旋转 | `6.0°` |
| `D_Arm_L_Elbow` (D_ROT_D_Arm_L_Elbow) | `GRID` | `ParamChestY=-10` | `dOrig=(+0.0, +0.0), dAng=+10.0°` | `1.000` | 刚体旋转 | `10.0°` |
| `D_Arm_L_Elbow` (D_ROT_D_Arm_L_Elbow) | `GRID` | `ParamChestY=10` | `dOrig=(+0.0, +0.0), dAng=-3.5°` | `1.000` | 刚体旋转 | `3.5°` |
| `D_Arm_L_Elbow` (D_ROT_D_Arm_L_Elbow) | `GRID` | `ParamBodyLean=-10` | `dOrig=(+0.0, +0.0), dAng=+1.5°` | `1.000` | 刚体旋转 | `1.5°` |
| `D_Arm_L_Elbow` (D_ROT_D_Arm_L_Elbow) | `GRID` | `ParamBodyLean=10` | `dOrig=(+0.0, +0.0), dAng=-2.0°` | `1.000` | 刚体旋转 | `2.0°` |
| `D_Arm_L_Elbow` (D_ROT_D_Arm_L_Elbow) | `MORPH` | `ParamForearmL=-1` | `dOrig=(+0.0, +0.0), dAng=-8.0°` | `1.000` | 刚体旋转 | `8.0°` |
| `D_Arm_L_Elbow` (D_ROT_D_Arm_L_Elbow) | `MORPH` | `ParamForearmL=1` | `dOrig=(+0.0, +0.0), dAng=+12.0°` | `1.000` | 刚体旋转 | `12.0°` |
| `D_Arm_L_Elbow` (D_ROT_D_Arm_L_Elbow) | `MORPH` | `ParamBodyX2=-1` | `dOrig=(+0.0, +0.0), dAng=-5.0°` | `1.000` | 刚体旋转 | `5.0°` |
| `D_Arm_L_Elbow` (D_ROT_D_Arm_L_Elbow) | `MORPH` | `ParamBodyX2=1` | `dOrig=(+0.0, +0.0), dAng=+5.0°` | `1.000` | 刚体旋转 | `5.0°` |
| `D_Arm_L_Wrist` (D_ROT_D_Arm_L_Wrist) | `GRID` | `ParamChestZ=-10` | `dOrig=(+0.0, +0.0), dAng=+10.0°` | `1.000` | 刚体旋转 | `10.0°` |
| `D_Arm_L_Wrist` (D_ROT_D_Arm_L_Wrist) | `GRID` | `ParamChestZ=10` | `dOrig=(+0.0, +0.0), dAng=-10.0°` | `1.000` | 刚体旋转 | `10.0°` |
| `D_Arm_L_Wrist` (D_ROT_D_Arm_L_Wrist) | `GRID` | `ParamChestY=-10` | `dOrig=(+0.0, +0.0), dAng=+8.5°` | `1.000` | 刚体旋转 | `8.5°` |
| `D_Arm_L_Wrist` (D_ROT_D_Arm_L_Wrist) | `GRID` | `ParamChestY=10` | `dOrig=(+0.0, +0.0), dAng=-4.5°` | `1.000` | 刚体旋转 | `4.5°` |
| `D_Arm_L_Wrist` (D_ROT_D_Arm_L_Wrist) | `GRID` | `ParamBodyLean=-10` | `dOrig=(+0.0, +0.0), dAng=+2.0°` | `1.000` | 刚体旋转 | `2.0°` |
| `D_Arm_L_Wrist` (D_ROT_D_Arm_L_Wrist) | `GRID` | `ParamBodyLean=10` | `dOrig=(+0.0, +0.0), dAng=-3.0°` | `1.000` | 刚体旋转 | `3.0°` |
| `D_Arm_L_Wrist` (D_ROT_D_Arm_L_Wrist) | `MORPH` | `ParamWristL=-1` | `dOrig=(+0.0, +0.0), dAng=-10.0°` | `1.000` | 刚体旋转 | `10.0°` |
| `D_Arm_L_Wrist` (D_ROT_D_Arm_L_Wrist) | `MORPH` | `ParamWristL=1` | `dOrig=(+0.0, +0.0), dAng=+13.0°` | `1.000` | 刚体旋转 | `13.0°` |
| `D_Arm_R_Shoulder` (D_ROT_D_Arm_R_Shoulder) | `GRID` | `ParamChestZ=-10` | `dOrig=(-35.6, +10.2), dAng=+11.5°` | `1.000` | 刚体旋转 | `11.5°` |
| `D_Arm_R_Shoulder` (D_ROT_D_Arm_R_Shoulder) | `GRID` | `ParamChestZ=10` | `dOrig=(+31.5, -2.4), dAng=-11.5°` | `1.000` | 刚体旋转 | `11.5°` |
| `D_Arm_R_Shoulder` (D_ROT_D_Arm_R_Shoulder) | `GRID` | `ParamBodyLean=-10` | `dOrig=(-31.6, -20.3), dAng=-2.0°` | `0.878` | 刚体旋转 | `2.0°` |
| `D_Arm_R_Shoulder` (D_ROT_D_Arm_R_Shoulder) | `GRID` | `ParamBodyLean=10` | `dOrig=(+36.1, +45.8), dAng=+4.5°` | `1.069` | 刚体旋转 | `4.5°` |
| `D_Arm_R_Shoulder` (D_ROT_D_Arm_R_Shoulder) | `GRID` | `ParamChestX=-10` | `dOrig=(-11.3, +5.7), dAng=-1.5°` | `1.068` | 刚体旋转 | `1.5°` |
| `D_Arm_R_Shoulder` (D_ROT_D_Arm_R_Shoulder) | `GRID` | `ParamChestX=10` | `dOrig=(-0.7, +2.0), dAng=+3.5°` | `0.855` | 刚体旋转 | `3.5°` |
| `D_Arm_R_Shoulder` (D_ROT_D_Arm_R_Shoulder) | `MORPH` | `ParamShoulderY=1` | `dOrig=(-5.1, -8.3), dAng=+0.0°` | `1.000` | 刚体旋转 | `0.0°` |
| `D_Arm_R_Shoulder` (D_ROT_D_Arm_R_Shoulder) | `MORPH` | `ParamShoulderY=-1` | `dOrig=(+0.8, +13.6), dAng=+0.0°` | `1.000` | 刚体旋转 | `0.0°` |
| `D_Arm_R_Shoulder` (D_ROT_D_Arm_R_Shoulder) | `MORPH` | `ParamShoulderZ=1` | `dOrig=(-4.6, -0.4), dAng=+0.0°` | `1.000` | 刚体旋转 | `0.0°` |
| `D_Arm_R_Shoulder` (D_ROT_D_Arm_R_Shoulder) | `MORPH` | `ParamShoulderZ=-1` | `dOrig=(+1.8, +9.9), dAng=+0.0°` | `1.000` | 刚体旋转 | `0.0°` |
| `D_Arm_R_Shoulder` (D_ROT_D_Arm_R_Shoulder) | `MORPH` | `ParamArmZR=-1` | `dOrig=(-1.5, +4.9), dAng=+6.5°` | `1.000` | 刚体旋转 | `6.5°` |
| `D_Arm_R_Shoulder` (D_ROT_D_Arm_R_Shoulder) | `MORPH` | `ParamArmZR=1` | `dOrig=(-1.5, +4.5), dAng=-6.5°` | `1.000` | 刚体旋转 | `6.5°` |
| `D_Arm_R_Shoulder` (D_ROT_D_Arm_R_Shoulder) | `MORPH` | `ParamArmR=-1` | `dOrig=(-1.5, +5.0), dAng=+10.0°` | `1.000` | 刚体旋转 | `10.0°` |
| `D_Arm_R_Shoulder` (D_ROT_D_Arm_R_Shoulder) | `MORPH` | `ParamArmR=1` | `dOrig=(-1.6, +4.2), dAng=-14.0°` | `1.000` | 刚体旋转 | `14.0°` |
| `D_Arm_R_Shoulder` (D_ROT_D_Arm_R_Shoulder) | `MORPH` | `ParamLeanY=1` | `dOrig=(+3.2, +13.6), dAng=+2.5°` | `0.945` | 刚体旋转 | `2.5°` |
| `D_Arm_R_Elbow` (D_ROT_D_Arm_R_Elbow) | `GRID` | `ParamChestZ=-10` | `dOrig=(+0.0, +0.0), dAng=-6.0°` | `1.000` | 刚体旋转 | `6.0°` |
| `D_Arm_R_Elbow` (D_ROT_D_Arm_R_Elbow) | `GRID` | `ParamChestZ=10` | `dOrig=(+0.0, +0.0), dAng=+8.0°` | `1.000` | 刚体旋转 | `8.0°` |
| `D_Arm_R_Elbow` (D_ROT_D_Arm_R_Elbow) | `GRID` | `ParamChestY=-10` | `dOrig=(+0.0, +0.0), dAng=-10.0°` | `1.000` | 刚体旋转 | `10.0°` |
| `D_Arm_R_Elbow` (D_ROT_D_Arm_R_Elbow) | `GRID` | `ParamChestY=10` | `dOrig=(+0.0, +0.0), dAng=+3.5°` | `1.000` | 刚体旋转 | `3.5°` |
| `D_Arm_R_Elbow` (D_ROT_D_Arm_R_Elbow) | `GRID` | `ParamBodyLean=-10` | `dOrig=(+0.0, +0.0), dAng=-1.5°` | `1.000` | 刚体旋转 | `1.5°` |
| `D_Arm_R_Elbow` (D_ROT_D_Arm_R_Elbow) | `GRID` | `ParamBodyLean=10` | `dOrig=(+0.0, +0.0), dAng=+2.0°` | `1.000` | 刚体旋转 | `2.0°` |
| `D_Arm_R_Elbow` (D_ROT_D_Arm_R_Elbow) | `MORPH` | `ParamForearmR=-1` | `dOrig=(+0.0, +0.0), dAng=+8.0°` | `1.000` | 刚体旋转 | `8.0°` |
| `D_Arm_R_Elbow` (D_ROT_D_Arm_R_Elbow) | `MORPH` | `ParamForearmR=1` | `dOrig=(+0.0, +0.0), dAng=-12.0°` | `1.000` | 刚体旋转 | `12.0°` |
| `D_Arm_R_Elbow` (D_ROT_D_Arm_R_Elbow) | `MORPH` | `ParamBodyX2=-1` | `dOrig=(+0.0, +0.0), dAng=-5.0°` | `1.000` | 刚体旋转 | `5.0°` |
| `D_Arm_R_Elbow` (D_ROT_D_Arm_R_Elbow) | `MORPH` | `ParamBodyX2=1` | `dOrig=(+0.0, +0.0), dAng=+5.0°` | `1.000` | 刚体旋转 | `5.0°` |
| `D_Arm_R_Wrist` (D_ROT_D_Arm_R_Wrist) | `GRID` | `ParamChestZ=-10` | `dOrig=(+0.0, +0.0), dAng=+10.0°` | `1.000` | 刚体旋转 | `10.0°` |
| `D_Arm_R_Wrist` (D_ROT_D_Arm_R_Wrist) | `GRID` | `ParamChestZ=10` | `dOrig=(+0.0, +0.0), dAng=-10.0°` | `1.000` | 刚体旋转 | `10.0°` |
| `D_Arm_R_Wrist` (D_ROT_D_Arm_R_Wrist) | `GRID` | `ParamChestY=-10` | `dOrig=(+0.0, +0.0), dAng=-8.5°` | `1.000` | 刚体旋转 | `8.5°` |
| `D_Arm_R_Wrist` (D_ROT_D_Arm_R_Wrist) | `GRID` | `ParamChestY=10` | `dOrig=(+0.0, +0.0), dAng=+4.5°` | `1.000` | 刚体旋转 | `4.5°` |
| `D_Arm_R_Wrist` (D_ROT_D_Arm_R_Wrist) | `GRID` | `ParamBodyLean=-10` | `dOrig=(+0.0, +0.0), dAng=-2.0°` | `1.000` | 刚体旋转 | `2.0°` |
| `D_Arm_R_Wrist` (D_ROT_D_Arm_R_Wrist) | `GRID` | `ParamBodyLean=10` | `dOrig=(+0.0, +0.0), dAng=+3.0°` | `1.000` | 刚体旋转 | `3.0°` |
| `D_Arm_R_Wrist` (D_ROT_D_Arm_R_Wrist) | `MORPH` | `ParamWristR=-1` | `dOrig=(+0.0, +0.0), dAng=+10.0°` | `1.000` | 刚体旋转 | `10.0°` |
| `D_Arm_R_Wrist` (D_ROT_D_Arm_R_Wrist) | `MORPH` | `ParamWristR=1` | `dOrig=(+0.0, +0.0), dAng=-13.0°` | `1.000` | 刚体旋转 | `13.0°` |
| `D_Head_Z` (D_ROT_D_Head_Z) | `GRID` | `ParamAngleZ=-30` | `dOrig=(-10.0, +3.0), dAng=-13.5°` | `1.000` | 刚体旋转 | `13.5°` |
| `D_Head_Z` (D_ROT_D_Head_Z) | `GRID` | `ParamAngleZ=30` | `dOrig=(+10.0, +3.0), dAng=+13.5°` | `1.000` | 刚体旋转 | `13.5°` |
| `D_Head_Z` (D_ROT_D_Head_Z) | `GRID` | `ParamBodyLean=-10` | `dOrig=(+0.0, -26.0), dAng=+0.0°` | `0.850` | 刚体旋转 | `0.0°` |
| `D_Head_Z` (D_ROT_D_Head_Z) | `GRID` | `ParamBodyLean=10` | `dOrig=(+0.0, +56.0), dAng=+0.0°` | `1.213` | 刚体旋转 | `0.0°` |
| `D_Head_Z` (D_ROT_D_Head_Z) | `MORPH` | `ParamLeanY=1` | `dOrig=(+0.0, +12.0), dAng=+0.0°` | `1.050` | 刚体旋转 | `0.0°` |
| `D_Ear_L_XY` (D_ROT_D_Ear_L_XY) | 静态/零增量 | — | `(0, 0)` | `(1.00, 1.00)` | 透传父容器或占位 | `0.0px (0.0%)` |
| `D_Ear_R_XY` (D_ROT_D_Ear_R_XY) | 静态/零增量 | — | `(0, 0)` | `(1.00, 1.00)` | 透传父容器或占位 | `0.0px (0.0%)` |
| `D_HairOrnament_Phys` (D_ROT_D_HairOrnament_Phys) | `GRID` | `ParamHairOrnament=-1` | `dOrig=(+0.0, +0.0), dAng=-1.8°` | `1.000` | 刚体旋转 | `1.8°` |
| `D_HairOrnament_Phys` (D_ROT_D_HairOrnament_Phys) | `GRID` | `ParamHairOrnament=1` | `dOrig=(+0.0, +0.0), dAng=+1.8°` | `1.000` | 刚体旋转 | `1.8°` |
| `D_Head_XY_Tilt` (D_ROT_D_Head_XY_Tilt) | `GRID` | `ParamAngleX=-30` | `dOrig=(-11.0, +3.0), dAng=+2.2°` | `1.000` | 刚体旋转 | `2.2°` |
| `D_Head_XY_Tilt` (D_ROT_D_Head_XY_Tilt) | `GRID` | `ParamAngleX=30` | `dOrig=(+11.0, +3.0), dAng=-2.2°` | `1.000` | 刚体旋转 | `2.2°` |
| `D_Head_XY_Tilt` (D_ROT_D_Head_XY_Tilt) | `GRID` | `ParamAngleY=-30` | `dOrig=(+0.0, +15.0), dAng=+0.0°` | `0.990` | 刚体旋转 | `0.0°` |
| `D_Head_XY_Tilt` (D_ROT_D_Head_XY_Tilt) | `GRID` | `ParamAngleY=30` | `dOrig=(+0.0, -13.0), dAng=+0.0°` | `1.014` | 刚体旋转 | `0.0°` |
| `D_Head_XY_Tilt` (D_ROT_D_Head_XY_Tilt) | `GRID` | `ParamChestZ=-10` | `dOrig=(-4.0, +0.0), dAng=+4.0°` | `1.000` | 刚体旋转 | `4.0°` |
| `D_Head_XY_Tilt` (D_ROT_D_Head_XY_Tilt) | `GRID` | `ParamChestZ=10` | `dOrig=(+4.0, +0.0), dAng=-4.0°` | `1.000` | 刚体旋转 | `4.0°` |
| `D_Head_XY_Tilt` (D_ROT_D_Head_XY_Tilt) | `MORPH` | `ParamHeadLagZ=-1` | `dOrig=(-8.0, +3.0), dAng=-5.0°` | `1.000` | 刚体旋转 | `5.0°` |
| `D_Head_XY_Tilt` (D_ROT_D_Head_XY_Tilt) | `MORPH` | `ParamHeadLagZ=1` | `dOrig=(+8.0, +3.0), dAng=+5.0°` | `1.000` | 刚体旋转 | `5.0°` |
| `D_Head_XY_Tilt` (D_ROT_D_Head_XY_Tilt) | `MORPH` | `ParamHeadBobY=-1` | `dOrig=(+0.0, +18.0), dAng=+0.0°` | `0.990` | 刚体旋转 | `0.0°` |
| `D_Head_XY_Tilt` (D_ROT_D_Head_XY_Tilt) | `MORPH` | `ParamHeadBobY=1` | `dOrig=(+0.0, -14.0), dAng=+0.0°` | `1.010` | 刚体旋转 | `0.0°` |
| `D_Head_XY_Tilt` (D_ROT_D_Head_XY_Tilt) | `MORPH` | `ParamBodyX2=-1` | `dOrig=(-10.0, +0.0), dAng=-2.2°` | `1.000` | 刚体旋转 | `2.2°` |
| `D_Head_XY_Tilt` (D_ROT_D_Head_XY_Tilt) | `MORPH` | `ParamBodyX2=1` | `dOrig=(+10.0, +0.0), dAng=+2.2°` | `1.000` | 刚体旋转 | `2.2°` |
| `D_V12_Head_LeanComp` (D_V12_Head_LeanComp) | 静态/零增量 | — | `(0, 0)` | `(1.00, 1.00)` | 透传父容器或占位 | `0.0px (0.0%)` |
| `D_V23_Neck_Bone` (D_V23_颈部骨架) | `GRID` | `ParamAngleZ=-30` | `dOrig=(-5.0, +3.0), dAng=-6.8°` | `1.000` | 刚体旋转 | `6.8°` |
| `D_V23_Neck_Bone` (D_V23_颈部骨架) | `GRID` | `ParamAngleZ=30` | `dOrig=(+5.0, +3.0), dAng=+6.8°` | `1.000` | 刚体旋转 | `6.8°` |
| `D_V23_Neck_Bone` (D_V23_颈部骨架) | `GRID` | `ParamAngleX=-30` | `dOrig=(-7.0, +0.0), dAng=+1.5°` | `1.000` | 刚体旋转 | `1.5°` |
| `D_V23_Neck_Bone` (D_V23_颈部骨架) | `GRID` | `ParamAngleX=30` | `dOrig=(+7.0, +0.0), dAng=-1.5°` | `1.000` | 刚体旋转 | `1.5°` |
| `D_V23_Neck_Bone` (D_V23_颈部骨架) | `GRID` | `ParamChestZ=-10` | `dOrig=(-16.0, +4.0), dAng=+4.5°` | `1.000` | 刚体旋转 | `4.5°` |
| `D_V23_Neck_Bone` (D_V23_颈部骨架) | `GRID` | `ParamChestZ=10` | `dOrig=(+16.0, +4.0), dAng=-4.5°` | `1.000` | 刚体旋转 | `4.5°` |
| `D_V23_Neck_Bone` (D_V23_颈部骨架) | `MORPH` | `ParamHeadLagZ=-1` | `dOrig=(-6.0, +2.0), dAng=-5.5°` | `1.000` | 刚体旋转 | `5.5°` |
| `D_V23_Neck_Bone` (D_V23_颈部骨架) | `MORPH` | `ParamHeadLagZ=1` | `dOrig=(+6.0, +2.0), dAng=+5.5°` | `1.000` | 刚体旋转 | `5.5°` |
| `D_V23_Neck_Bone` (D_V23_颈部骨架) | `MORPH` | `ParamHeadBobY=-1` | `dOrig=(+0.0, +14.0), dAng=+0.0°` | `1.000` | 刚体旋转 | `0.0°` |
| `D_V23_Neck_Bone` (D_V23_颈部骨架) | `MORPH` | `ParamHeadBobY=1` | `dOrig=(+0.0, -10.0), dAng=+0.0°` | `1.000` | 刚体旋转 | `0.0°` |
| `D_V23_Neck_Bone` (D_V23_颈部骨架) | `MORPH` | `ParamLeanY=1` | `dOrig=(+0.0, +10.0), dAng=+0.0°` | `1.020` | 刚体旋转 | `0.0°` |

### 3. 14 个跨域衔接枢纽 Warp（承接骨架 → 驱动局部肉体/服饰/发丝）

| # | ID | 语义名 | 类型 / 格数 | 级别 | 父节点 → 直接可见子网格/子变形器 | 星猫包络 `[x0,y0,x1,y1]` (`W×H`) | 局部锚框归一化包络 | 绑定参数（断点） |
|---:|---|---|---|---|---|---|---|---|
| 1 | `Warp12` | D_Torso_XY | Warp `8×12` | **必选** | `D_Torso_Z` → 子容器:`Warp70`,`D_V22_Torso_Yaw` / 网格:V22_前倾景深暗影 | `[675.0,680.0,1525.0,1880.0]` (`850.0×1200.0`) | `torso`: `[-0.81, -0.41, +0.81, +1.05]` | `ParamChestZ`:['-10', '-6.67', '-3.33', '0', '3.33', '6.67', '10']; `ParamBodyLean`:['-10', '0', '10'] |
| 2 | `D_V22_Torso_Yaw` | D_V22_Torso_Yaw | Warp `6×8` | **必选** | `Warp12` → 子容器:`D_V25_ShortsFront_3D`,`D_V26_Buttock_L_3D`等21个 | `[675.0,680.0,1525.0,1880.0]` (`850.0×1200.0`) | `torso`: `[-0.81, -0.41, +0.81, +1.05]` | `ParamChestX`:['-10', '0', '10']; `ParamChestY`:['-10', '0', '10']; `ParamPelvisX`:['-10', '0', '10'] |
| 3 | `D_V25_Leg_L_Outer` | D_V25_左腿外曲面(6x16_锁胯) | Warp `6×16` | **必选** | `D_Body_Root` → 子容器:`D_V25_Leg_L_Inner` | `[704.5,1642.4,1164.5,3726.7]` (`460.0×2084.3`) | `leg_l`: `[-1.11, -0.10, +1.12, +1.00]` | `ParamPelvisZ`:['-10', '-6.67', '-3.33', '0', '3.33', '6.67', '10']; `ParamPelvisY`:['-10', '0', '10'] |
| 4 | `D_V25_Leg_R_Outer` | D_V25_右腿外曲面(6x16_锁胯) | Warp `6×16` | **必选** | `D_Body_Root` → 子容器:`D_V25_Leg_R_Inner` | `[1058.3,1650.0,1600.0,3726.7]` (`541.7×2076.7`) | `leg_r`: `[-1.06, -0.10, +1.56, +1.00]` | `ParamPelvisZ`:['-10', '-6.67', '-3.33', '0', '3.33', '6.67', '10']; `ParamPelvisY`:['-10', '0', '10'] |
| 5 | `D_V31_Skirt_BellySpine` | D_V31_裙腰贴合小腹脊柱弯曲(12x16) | Warp `12×16` | 可选:`bottom_type in (skirt,dress)` | `D_Pelvis_Move` → 子容器:`D_V31_Skirt_BellyYaw` | `[320.0,1360.0,1880.0,2660.0]` (`1560.0×1300.0`) | `skirt`: `[-2.27, -0.08, +2.27, +1.07]` | `ParamChestZ`:['-10', '-6', '-3', '0', '3', '6', '10']; `ParamBodyLean`:['-10', '0', '10'] |
| 6 | `D_V31_Skirt_BellyYaw` | D_V31_裙腰贴合小腹扭转(12x16) | Warp `12×16` | 可选:`bottom_type in (skirt,dress)` | `D_V31_Skirt_BellySpine` → 子容器:`D_V28_Petticoat_Back`,`D_V28_Coattail_L`等25个 | `[320.0,1360.0,1880.0,2660.0]` (`1560.0×1300.0`) | `skirt`: `[-2.27, -0.08, +2.27, +1.07]` | `ParamChestX`:['-10', '0', '10']; `ParamChestY`:['-10', '0', '10']; `ParamPelvisX`:['-10', '0', '10'] |
| 7 | `Warp70` | D_Neck_Z | Warp `2×3` | **必选** | `Warp12` → 子容器:`Warp17` | `[980.0,680.0,1240.0,1060.0]` (`260.0×380.0`) | `neck`: `[-0.87, -0.74, +1.02, +1.21]` | `ParamAngleZ`:['-30', '0', '30']; `ParamChestZ`:['-10', '0', '10']; `ParamChestY`:['-10', '0', '10'] |
| 8 | `Warp17` | D_Neck_XY | Warp `2×3` | **必选** | `Warp70` → 子容器:`Warp71` / 网格:V29_脖子底纯净颈柱 | `[985.0,686.0,1235.0,1054.0]` (`250.0×368.0`) | `neck`: `[-0.84, -0.71, +0.98, +1.17]` | `ParamAngleX`:['-30', '0', '30']; `ParamAngleY`:['-30', '0', '30']; `ParamBodyLean`:['-10', '0', '10'] |
| 9 | `Warp24` | D_Head_XY | Warp `3×3` | **必选** | `D_Head_Z` → 子容器:`Warp25`,`Warp26`等17个 | `[720.0,130.0,1525.0,855.0]` (`805.0×725.0`) | `head`: `[-1.85, -1.58, +1.96, +1.06]` | `ParamAngleX`:['-30', '-15', '0', '15', '30']; `ParamAngleY`:['-30', '-15', '0', '15', '30'] |
| 10 | `Warp25` | D_Face_XY | Warp `4×4` | **必选** | `Warp24` → 子容器:`Warp59`,`D_Blush_XY` | `[900.0,290.0,1322.0,838.0]` (`422.0×548.0`) | `head`: `[-1.00, -1.00, +1.00, +1.00]` | `ParamAngleX`:['-30', '-15', '0', '15', '30']; `ParamAngleY`:['-30', '-15', '0', '15', '30'] |
| 11 | `Warp59` | D_Face_Sculpt | Warp `16×16` | **必选** | `Warp25` → 子容器:`D_FaceCut_SideHair` / 网格:脸底色,脸线等3层 | `[900.0,290.0,1322.0,838.0]` (`422.0×548.0`) | `head`: `[-1.00, -1.00, +1.00, +1.00]` | `ParamAngleX`:['-30', '-15', '0', '15', '30']; `ParamAngleY`:['-30', '-15', '0', '15', '30'] |
| 12 | `Warp42` | D_HairFront_XY | Warp `12×14` | **必选** | `Warp24` → 子容器:`D_HairOrnament_Phys`,`D_V11_CenterArch_XY`等19个 | `[520.0,130.0,1580.0,1090.0]` (`1060.0×960.0`) | `head`: `[-2.80, -1.58, +2.22, +1.92]` | `ParamAngleX`:['-30', '-20', '-10', '0', '10', '20', '30']; `ParamAngleY`:['-30', '-20', '-10', '0', '10', '20', '30'] |
| 13 | `Warp72` | D_HairBack_Gravity_V2 | Warp `3×4` | **必选** | `D_Head_Z` → 子容器:`D_V11_BG9_R_XY`,`D_V11_BG9_L_XY`等7个 | `[-260.0,-40.0,2420.0,2520.0]` (`2680.0×2560.0`) | `hair_back`: `[-4.64, -0.47, +4.43, +1.53]` | `ParamAngleZ`:['-30', '0', '30']; `ParamBodyAngleZ`:['-10', '0', '10'] |
| 14 | `D_V11_Occiput_Ball_XY` | D_V11_Occiput_Ball_XY | Warp `8×8` | **必选** | `Warp72` → 网格:B403_后脑勺_3D渐变球底 | `[817.0,241.0,1401.0,871.0]` (`584.0×630.0`) | `hair_back`: `[-1.00, -0.25, +0.98, +0.24]` | `ParamAngleX`:['-30', '-20', '-10', '0', '10', '20', '30']; `ParamAngleY`:['-30', '-20', '-10', '0', '10', '20', '30'] |

---

## 七、全身协调系统跨模型迁移实操指南

### 1. 跨模型「四道 0.000px 跨域焊缝」强制校核表
无论把这套体系迁移到什么身材比例的新角色，全身只有 **4 条跨域物理交界缝**——只要这 4 条缝按 `scripts/rig_migration_planner.py` 输出的目标像素精确焊死，全身联动就绝对不会脱节：

| 交界缝位置 | 上游驱动节点 | 下游承接节点 | 星猫实测焊死公式 | 跨模型缩放规则 |
|---|---|---|---|---|
| **缝 1：骨盆 ↔ 大腿根** | `D_Pelvis_Move` | `D_V25_Leg_L/R_Outer` 顶行（挂在 `D_Body_Root` 下） | `PelvisY=-10 → +115.0px`; `HipZ2=±1 → +42.0px`; 底行恒 `(0,0)` | 两者同乘 `pelvis` 框的 `sy`，**误差必须 `= 0.00px`** |
| **缝 2：小腹 ↔ 裙腰** | `D_Torso_Z` + `D_V22_Torso_Yaw` | `D_V31_Skirt_BellySpine` 顶行（挂在 `D_Pelvis_Move` 下） | `ChestZ=±10` 时 `BellySpine` 顶行补偿 `(±154, +48.8)px`，中底行 `0.0px` | 顶行按 `torso` 框 `(sx, sy)` 缩放，裙摆中底行不动 |
| **缝 3：锁骨 ↔ 脖颈 ↔ 下巴** | `D_Torso_Z` → `D_V23_Neck_Bone` | `Warp70/Warp17`（颈皮） + `D_Head_XY_Tilt`（头根） | `D_V23_Neck_Bone` 随 `ChestZ=±10` 反向抵消 `∓4.5°` 保持头部水平稳定 | 抵消角 `∓4.5°` 跨模型恒定，`dOrig` 按 `neck` 框缩放 |
| **缝 4：躯干 ↔ 双肩窝** | `D_Torso_Z`（非 `Torso_Yaw`！） | `D_Arm_L/R_Shoulder` | `Shoulder` 随 `ChestZ=±10` 反垂 `±11.5°`，并靠 `ChestX` 补齐前后肩移 | 旋转角恒定，`dOrig` 按 `arm_l/r` 框缩放 |

### 2. 新模型 4 阶段联调顺序（先骨后肉，切忌反向）
1. **阶段 1（刚体骨架验收）**：仅建完上述 13~17 个 Rotation，拉动 `ParamBodyAngleX/Y/Z`、`ParamPelvisX/Y/Z`、`ParamBodyLean` 确认重心轨迹自然、头部保持地平线稳态。
2. **阶段 2（锚地双腿 + 躯干扭转验收）**：建 `Warp12`、`D_V22_Torso_Yaw`、`D_V25_Leg_L/R_Outer`，验收 **缝 1**（蹲起 0 滑脚、0 裂胯）。
3. **阶段 3（头部九轴 + 五官 + 头发三防线）**：按 [手册 01~05](01-head-9axis-rigging.md) 落地，验收大角度 `AngleX/Y = ±30°` 无露白。
4. **阶段 4（服饰子包 + 物理链叠加）**：最后再叠衣服、挂饰与物理 MorphTarget——因为物理全部走独立 MorphTarget 加法叠加，最后接入零破坏前期关键帧！
