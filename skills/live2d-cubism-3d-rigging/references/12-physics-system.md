# 子技能 12：身体、头发与挂饰的物理效果（`58` 组三层物理引擎全量数值手册）

---

## 一、Cubism 物理摆链数学模型与参数含义

Cubism 物理引擎将每组物理建模为多段耦合受迫阻尼摆链（$k = 1 \dots N-1$ 个可动质点，质点 $0$ 为固定锚点 `(1, 1, 1, 0)`）：
$$\ddot{\theta}_k + c(D_k)\,\dot{\theta}_k + \omega_0^2(A_k)\,(\theta_k - \theta_{\text{eq}}) = M_k \cdot \sum_{j} \frac{w_j}{\sum w_j}\cdot s_{\text{reflect}, j}\cdot u_j(t)$$
- **`Mobility`（$M_k \in [0, 1]$，摇摆度）**：输入激励传给摆锤的灵敏度；
- **`Delay`（$D_k \in [0.3, 4.5]$，移动时间/阻尼）**：越大则惯性拖尾越长、越柔顺；
- **`Acceleration`（$A_k \in [0.65, 3.2]$，反应速度）**：越大则回弹越脆越快（果冻眼/高光 `1.45~1.65`，长飘带/猫尾 `0.84~0.90`）；
- **`Radius`（$R_k \in [5, 16]$，摆长）**：决定摆动圆弧半径与固有周期 $T \propto \sqrt{R_k}$；
- **输出缩放 `Scale`**：把摆角 $\theta_k$ 线性放大映射到目标 Live2D 参数范围（如长裙 `2.45~2.65`、长鞭手腕 `2.25`）。

---

## 二、星猫 V36.2 全量 `58` 组物理引擎数值总表（真实导出自 `StarNeko_V36_2.physics3.json`）

### Tier 1：骨架物理级联（`PS1..20`，20 组）

| ID | 名称 | 主输入 `(Weight, Reflect)` | 输出 `(V, Scale)` | 活动顶点 `(Mob, Delay, Acc, Rad)` |
|---|---|---|---|---|
| `PS1` | `T1_解耦胸腔X(领跑)` | `BodyX(100)`, `AngleX(22)` | `ChestX(1, 10)` | `(0.06, 4.50, 2.00, 10)` |
| `PS2` | `T1_身体位移RX(脚弧)` | `BodyX(75)`, `BodyZ(25)`, `AngleX(12)` | `BodyRX(1, 1)` | `(0.78, 0.90, 0.95, 12)` |
| `PS3` | `T1_解耦盆骨X(滞后)` | `BodyX(100)`, `BodyZ(20)`, `AngleX(16)` | `PelvisX(1, 10)` | `(0.62, 1.25, 1.45, 15.8)` |
| `PS4` | `T1_转身自动并腿` | `PelvisX(100)` | `LegTuck(1, 1)` | `(0.70, 0.75, 1.15, 10)` |
| `PS5` | `T1_解耦胸腔Z(7键)` | `BodyZ(100)`, `BodyX(12)`, `AngleZ(24)` | `ChestZ(1, 10)` | `(0.65, 1.35, 1.35, 10)` |
| `PS6` | `T1_解耦盆骨Z(顶胯)` | `ChestZ(100, T)`, `ChestX(15)` | `PelvisZ(1, 10)` | `(0.64, 1.18, 1.30, 12)` |
| `PS7` | `T1_双腿Z(平行柔弓)` | `ChestZ(100, T)`, `PelvisX(18)` | `LegZ(1, 1)` | `(0.70, 0.86, 1.10, 12)` |
| `PS8` | `T1_解耦胸腔Y` | `BodyY(95)`, `AngleY(18)`, `Breath(5)` | `ChestY(1, 10)` | `(0.76, 0.95, 1.10, 10)` |
| `PS9` | `T1_解耦盆骨Y` | `BodyY(98)`, `AngleY(10)`, `Breath(2)` | `PelvisY(1, 10)` | `(0.75, 0.75, 1.00, 11)` |
| `PS10` | `T1_前倾景深影(快)` | `BodyLean(100)` | `LeanY2(1, 0.85)` | `(0.25, 2.20, 3.20, 7.3)` |
| `PS11` | `T1_前倾弹性(中)` | `BodyLean(100)` | `LeanY(1, 0.22)` | `(0.58, 1.00, 2.00, 12)` |
| `PS12` | `T1_前倾缓冲(慢)` | `BodyLean(100)` | `LeanY3(1, 0.65)` | `(0.72, 0.35, 0.65, 15)` |
| `PS13` | `T1_肩膀Y(耸肩)` | `ChestY(85)`, `Lean(25,T)`, `Breath(20,T)` | `ShoulderY(1, 1.38)` | `(0.72, 0.98, 1.10, 10)` |
| `PS14` | `T1_肩膀Z(高低肩)` | `ChestZ(78)`, `AngleZ(22)` | `ShoulderZ(1, 1)` | `(0.73, 0.75, 1.10, 12)` |
| `PS15` | `T1_胸盆反相惯性X` | `ChestX(100,T)`, `AngleX(20,T)` | `BodyX2(1,1.15)`, `HipX2(2,1.45)` | `(0.77,0.85,1,10)`, `(0.8,0.8,0.9,9)` |
| `PS16` | `T1_盆骨Z2(重力弹)` | `ChestZ(90)`, `ChestX(45)`, `PelvisY(35)` | `HipZ2(1, 1.35)` | `(0.70, 1.10, 1.10, 9)` |
| `PS17` | `T1_左臂错峰三段鞭` | `ChestX(55,T)`, `ChestZ(35)`, `PelvisY(50)` | `ArmZL(1,1)`, `ArmL(1,1.6)`, `Fore(2,1.95)`, `Wrist(3,2.25)` | `Delay=[0.75, 0.72, 0.68]` |
| `PS18` | `T1_右臂错峰三段鞭` | `ChestX(55,F)`, `ChestZ(35,T)`, `PelvisY(50)` | `ArmZR(1,1)`, `ArmR(1,1.6)`, `Fore(2,1.95)`, `Wrist(3,2.25)` | `Delay=[0.62, 0.60, 0.58]` |
| `PS19` | `T1_头滞后Z与胸弹X` | `ChestZ(75)`, `AngleZ(45)`, `ChestX(45)` | `HeadLagZ(1.35)`, `BareBustX(1.4)`, `BustX(1.25)` | `(0.82, 0.92, 1.15, 10)` |
| `PS20` | `T1_头俯仰Y与胸弹Y` | `PelvisY(75)`, `ChestY(35)`, `Lean(30,T)`, `Breath(16)` | `HeadBobY(1.25)`, `BareBustY(1.45)`, `BustY(1.25)` | `(0.84, 0.95, 1.25, 10)` |

### Tier 2：头发、猫耳、头饰与五官（`PS21..40`，20 组）

| ID | 名称 | 顶点数 | 输出增益 `Scale` | 典型 `(Mob, Delay, Acc, Rad)` 区间 |
|---|---|---|---|---|
| `PS21 / 22` | `前发X / Y 三段丝滑波浪` | `5` | `1.38 → 1.48 → 1.58` | `Mob 0.95→0.88`, `Delay 0.96→0.70`, `Acc 1.26→1.04` |
| `PS23` | `呆毛弹性晃动` | `2` | `ParamHairAhoge (1.55)` | `(0.94, 0.78, 1.35, 7)` |
| `PS24 / 25 / 26` | `侧发X/Y 三段 & Z 重力垂坠` | `5 / 5 / 2` | `0.85→1.18` / `0.92→1.25` / `1.10` | `PS26: (0.38, 1.45, 1.00, 7.5)` |
| `PS27 / 28` | `长后发X / Y 四段丝绸长波` | `6` | `0.98 → 1.10 → 1.22 → 1.35` | `Mob 0.94→0.86`, `Delay 1.00→0.78`, `Acc 1.15→1.05` |
| `PS29 / 30` | `左/右猫耳三段眨眼挑眉联动` | `4` | `Ear1..3 (1.00 → 1.15 → 1.30)` | 左 `Delay=[0.82,0.78,0.74]`, 右 `[0.78,0.74,0.70]` |
| `PS31` | `头饰星钻与垂链二段` | `3` | `Ornament(0.8)`, `Chain1(1.45)`, `Chain2(1.7)` | `(0.94,0.82,1.15,8.5)` → `(0.92,0.76,1.10,7.5)` |
| `PS32..37` | `果冻眼(虹膜/高光/睫毛)×2` | `2~3` | `1.25 ~ 1.55` | `Mob 0.93~0.96`, `Acc 1.45~1.65`, `Rad 5~6` |
| `PS38 / 39 / 40` | `嘴唇 / 脸颊 / 舌头软弹` | `2` | `1.25 / 1.15 / 1.25` | `Mob 0.88~0.90`, `Acc 1.35~1.45`, `Rad 6~6.5` |

### Tier 3：服饰、飘带与猫尾（`PS41..58`，18 组）

| ID | 名称 | 顶点数 | 输出增益 `Scale` | 调优关键（防抽搐/错峰） |
|---|---|---|---|---|
| `PS41 / 42` | `胸衣三段波浪X / Y` | `4` | `2.15/2.25/2.0` & `1.95/2.05/1.85` | `Mob 0.94→0.80` 贴身微弹，底缘不掀边 |
| `PS43 / 44` | `胸前星钻吊坠X / Y` | `3 / 2` | `1.55/1.75/1.0` & `1.45` | 中高频金属垂坠感 `Acc=1.10~1.28` |
| `PS45..48` | `左/右宽袖三段X & 扬起Y` | `4 / 3` | `X: 2.1→2.55`, `Y: 2.05→2.25` | 右袖 `Delay` 整体快 `0.04~0.06` 错峰 |
| `PS49 / 50` | `左/右袖飘带三段S浪` | `4` | `0.95 → 1.12 → 1.22` | 低加速度 `Acc=0.85~0.90` 防长丝带抽搐 |
| `PS51 / 52 / 53` | `外裙X / Y & 白衬裙错峰浪X` | `4` | `2.45/2.65/2.45` | `PS53` 输入级联 `SkirtX1(36)` + 更大半径 `13→11` |
| `PS54 / 55` | `腰链星钻摆X / 弹Y` | `4 / 2` | `2.45→2.85` & `2.15` | 高摆幅金属链条感 |
| `PS56 / 57` | `左/右裙燕尾三段S浪` | `4` | `1.25 → 1.42 → 1.55` | 右燕尾 `Delay=[0.80,0.78,0.76]` 错峰 |
| `PS58` | `全长猫尾柔顺二段大摆` | `3` | `TailBaseBS(1.38)`, `TailTipBS(1.72)` | 低 `Acc=0.88→0.84` + 大半径 `12→11` 模拟蓬松长尾 |

---

## 配套工程与自检

- **物理文件**：[StarNeko_V36_2.physics3.json](../examples/DOWNLOAD_ASSETS.md) | [star_neko_v36_2_physics_summary.json](../examples/manifests/star_neko_v36_2_physics_summary.json)
- **自检命令**：`python scripts/cubism_rig_auditor.py audit-export examples/star_neko_export`

---

## 三、物理摆链与网格纵向分段（Row Density）匹配准则

物理摆链要想在屏幕上呈现丝绸行波而不是硬折线，**物理摆顶点数 $N_v$ 必须与目标 ArtMesh / WarpDeformer 的纵向控制行数 $R$ 严格匹配**：

| 物理摆类型 | 摆链顶点数 $N_v$ | 最小网格纵向行数 $R_{\min}$ | 星猫 V36.2 真实配置示例 |
|---|---|---|---|
| **单摆（果冻/呆毛/吊坠）** | `2 ~ 3` | `R >= 4 ~ 6` | `D_V11_F01_Phys (4×6)`、`D_HairOrnament_Chain (4×6)` |
| **三段波浪（前发/侧发/袖/裙）** | `4 ~ 5` | `R >= 8 ~ 10` | `D_V11_F*_Phys (4×8)`、`D_V11_M*_Wave (4×10)`、`D_V28_Sleeve (6×10)` |
| **四段丝绸长波（长后发）** | `6` | `R >= 12` | `D_V11_BG9..11_*_Wave (4×12)` 驱动 `275 v / 480 t` 长发网格 |
| **二段全长猫尾** | `3` | `R >= 5`（网格 `169 v`） | `Warp3 (3×5)` 驱动 `猫尾巴 (169 v / 244 t)` |

### 摆幅防网格自交（Anti-Self-Intersection）安全上限
当单段垂直行高为 $\Delta y_{\text{seg}}$ 时，MorphTarget 在极值 `±1` 处赋予相邻两行的最大横向剪切差必须满足：
$$|\Delta x_{r+1} - \Delta x_r| \le 0.35\,\Delta y_{\text{seg}}$$
否则大摆角下三角面会发生翻转黑斑或描边锯齿。

---

<!-- WARP_DOSSIER_V36_2_START -->

## 四、物理引擎驱动的全量 107 个活跃 Warp / Rotation 终端档案

> 在 Cubism 物理系统中，`.physics3.json` 只是解算器，真正让画面动起来的是承接物理输出参数的 **107 个活跃变形器**。星猫架构最大的工程红利是：**超过 90% 的物理多阶 S 浪（`X1 / X2 / X3 / Y1`）全部挂载为独立 `MorphTarget`**，与 3D 转向主网格 (`AngleX/Y`, `ChestX/Y/Z`) 零笛卡尔积爆炸！

| # | ID（语义名） | 模块 | 级别 | 格数 | 承载的物理参数（Grid + MorphTarget） | 实测最大物理摆幅（px / % 或 °） |
|---:|---|---|---|---|---|---|
| 1 | `D_Body_Root` (D_ROT_D_Body_Root) | `06_torso` | **必选** | Rotation | `ParamBodyRX`(M), `ParamBodyX2`(M) | `ParamBodyRX=-1`: dOrig=[0.0, 0.0], dAng=-1.8° |
| 2 | `Warp` (D_Foot_L_Pin) | `07_legs` | **必选** | `2×2` | `ParamLegTuck`(M) | `ParamLegTuck=1`: max=10.0px (1.6%), bot=[10.0, 0.0] |
| 3 | `Warp2` (D_Foot_R_Pin) | `07_legs` | **必选** | `2×2` | `ParamLegTuck`(M) | `ParamLegTuck=-1`: max=10.0px (1.6%), bot=[-10.0, 0.0] |
| 4 | `D_Pelvis_Move` (D_ROT_D_Pelvis_Move) | `06_torso` | **必选** | Rotation | `ParamHipZ2`(M), `ParamHipX2`(M) | `ParamHipZ2=-1`: dOrig=[0.0, 42.0], dAng=0.0° |
| 5 | `D_Tail_Base` (D_ROT_D_Tail_Base) | `10_tail` | 可选:`has_tail` | Rotation | `ParamTailBaseBS`(M) | `ParamTailBaseBS=-1`: dOrig=[0.0, 0.0], dAng=-18.0° |
| 6 | `Warp3` (D_Tail_Curve) | `10_tail` | 可选:`has_tail` | `3×5` | `ParamTailBaseBS`(M), `ParamTailTipBS`(M) | `ParamTailBaseBS=-1`: max=97.5px (5.1%), bot=[-95.0, -22.0] |
| 7 | `Warp12` (D_Torso_XY) | `06_torso` | **必选** | `8×12` | `ParamHipX2`(M), `ParamLeanY`(M) | `ParamLeanY=1`: max=31.0px (2.1%), bot=[0.0, 0.0] |
| 8 | `D_Arm_L_Shoulder` (D_ROT_D_Arm_L_Shoulder) | `08_arms` | **必选** | Rotation | `ParamArmZL`(M), `ParamArmL`(M), `ParamLeanY`(M) | `ParamArmL=1`: dOrig=[0.2, -1.1], dAng=14.0° |
| 9 | `D_Arm_L_Elbow` (D_ROT_D_Arm_L_Elbow) | `08_arms` | **必选** | Rotation | `ParamForearmL`(M), `ParamBodyX2`(M) | `ParamForearmL=1`: dOrig=[0.0, 0.0], dAng=12.0° |
| 10 | `D_Arm_R_Shoulder` (D_ROT_D_Arm_R_Shoulder) | `08_arms` | **必选** | Rotation | `ParamArmZR`(M), `ParamArmR`(M), `ParamLeanY`(M) | `ParamArmR=1`: dOrig=[-1.6, 4.2], dAng=-14.0° |
| 11 | `D_Arm_R_Elbow` (D_ROT_D_Arm_R_Elbow) | `08_arms` | **必选** | Rotation | `ParamForearmR`(M), `ParamBodyX2`(M) | `ParamForearmR=1`: dOrig=[0.0, 0.0], dAng=-12.0° |
| 12 | `D_Head_Z` (D_ROT_D_Head_Z) | `01_head9` | **必选** | Rotation | `ParamLeanY`(M) | `ParamLeanY=1`: dOrig=[0.0, 12.0], dAng=0.0° |
| 13 | `Warp36` (D_Ear_L_Phys) | `01_head9` | 可选:`has_cat_ears` | `4×6` | `ParamEarL`(G), `ParamEarL1`(M), `ParamEarL2`(M), `ParamEarL3`(M) | `ParamEarL=-1`: max=22.4px (5.5%), bot=[0.0, 0.0] |
| 14 | `Warp38` (D_Ear_R_Phys) | `01_head9` | 可选:`has_cat_ears` | `4×6` | `ParamEarR`(G), `ParamEarR1`(M), `ParamEarR2`(M), `ParamEarR3`(M) | `ParamEarR=-1`: max=22.4px (5.5%), bot=[0.0, 0.0] |
| 15 | `D_HairOrnament_Phys` (D_ROT_D_HairOrnament_Phys) | `03_fronthair` | 可选:`has_hair_ornament` | Rotation | `ParamHairOrnament`(G) | `ParamHairOrnament=-1`: dOrig=[0.0, 0.0], dAng=-1.8° |
| 16 | `D_Head_XY_Tilt` (D_ROT_D_Head_XY_Tilt) | `01_head9` | **必选** | Rotation | `ParamHeadLagZ`(M), `ParamHeadBobY`(M), `ParamBodyX2`(M) | `ParamHeadLagZ=-1`: dOrig=[-8.0, 3.0], dAng=-5.0° |
| 17 | `Warp70` (D_Neck_Z) | `01_head9` | **必选** | `2×3` | `ParamHeadLagZ`(M), `ParamHeadBobY`(M) | `ParamHeadLagZ=-1`: max=17.0px (3.7%), bot=[0.0, 0.0] |
| 18 | `D_V11_F01_Phys` (D_V11_F01_Phys) | `03_fronthair` | **必选** | `4×6` | `ParamHairAhoge`(G), `ParamHairFrontX1`(M), `ParamHairFrontX2`(M), `ParamHairFrontX3`(M), `ParamHairFrontY1`(M), `ParamHairFrontY2`(M), `ParamHairFrontY3`(M) | `ParamHairAhoge=-1`: max=46.2px (16.3%), bot=[0.0, 0.0] |
| 19 | `D_V11_F02_Phys` (D_V11_F02_Phys) | `03_fronthair` | **必选** | `4×8` | `ParamHairFront`(G), `ParamHairFrontX1`(M), `ParamHairFrontX2`(M), `ParamHairFrontX3`(M), `ParamHairFrontY1`(M), `ParamHairFrontY2`(M), `ParamHairFrontY3`(M) | `ParamHairFrontX1=-1`: max=34.6px (11.0%), bot=[-32.4, -5.2] |
| 20 | `D_V11_F04_Phys` (D_V11_F04_Phys) | `03_fronthair` | **必选** | `4×8` | `ParamHairFront`(G), `ParamHairFrontX1`(M), `ParamHairFrontX2`(M), `ParamHairFrontX3`(M), `ParamHairFrontY1`(M), `ParamHairFrontY2`(M), `ParamHairFrontY3`(M) | `ParamHairFrontX1=-1`: max=38.2px (8.9%), bot=[-35.9, -5.8] |
| 21 | `D_V11_F03_Phys` (D_V11_F03_Phys) | `03_fronthair` | **必选** | `4×8` | `ParamHairFront`(G), `ParamHairFrontX1`(M), `ParamHairFrontX2`(M), `ParamHairFrontX3`(M), `ParamHairFrontY1`(M), `ParamHairFrontY2`(M), `ParamHairFrontY3`(M) | `ParamHairFrontX1=-1`: max=37.4px (10.6%), bot=[-35.2, -5.6] |
| 22 | `D_V11_F05_Phys` (D_V11_F05_Phys) | `03_fronthair` | **必选** | `4×8` | `ParamHairFront`(G), `ParamHairFrontX1`(M), `ParamHairFrontX2`(M), `ParamHairFrontX3`(M), `ParamHairFrontY1`(M), `ParamHairFrontY2`(M), `ParamHairFrontY3`(M) | `ParamHairFrontX1=-1`: max=39.1px (10.5%), bot=[-36.8, -5.9] |
| 23 | `D_V11_F06_Phys` (D_V11_F06_Phys) | `03_fronthair` | **必选** | `4×8` | `ParamHairFront`(G), `ParamHairFrontX1`(M), `ParamHairFrontX2`(M), `ParamHairFrontX3`(M), `ParamHairFrontY1`(M), `ParamHairFrontY2`(M), `ParamHairFrontY3`(M) | `ParamHairFrontX1=-1`: max=34.8px (10.1%), bot=[-32.6, -5.2] |
| 24 | `D_V11_F07_Phys` (D_V11_F07_Phys) | `03_fronthair` | **必选** | `4×8` | `ParamHairFront`(G), `ParamHairFrontX1`(M), `ParamHairFrontX2`(M), `ParamHairFrontX3`(M), `ParamHairFrontY1`(M), `ParamHairFrontY2`(M), `ParamHairFrontY3`(M) | `ParamHairFrontX1=-1`: max=40.4px (9.4%), bot=[-38.2, -6.1] |
| 25 | `D_V11_F08_Phys` (D_V11_F08_Phys) | `03_fronthair` | **必选** | `4×8` | `ParamHairFront`(G), `ParamHairFrontX1`(M), `ParamHairFrontX2`(M), `ParamHairFrontX3`(M), `ParamHairFrontY1`(M), `ParamHairFrontY2`(M), `ParamHairFrontY3`(M) | `ParamHairFrontX1=-1`: max=43.9px (8.2%), bot=[-41.6, -6.7] |
| 26 | `D_V11_F09_Phys` (D_V11_F09_Phys) | `03_fronthair` | **必选** | `4×8` | `ParamHairFront`(G), `ParamHairFrontX1`(M), `ParamHairFrontX2`(M), `ParamHairFrontX3`(M), `ParamHairFrontY1`(M), `ParamHairFrontY2`(M), `ParamHairFrontY3`(M) | `ParamHairFrontX1=-1`: max=39.3px (10.0%), bot=[-37.0, -5.9] |
| 27 | `D_V11_F10_Phys` (D_V11_F10_Phys) | `03_fronthair` | **必选** | `4×8` | `ParamHairFront`(G), `ParamHairFrontX1`(M), `ParamHairFrontX2`(M), `ParamHairFrontX3`(M), `ParamHairFrontY1`(M), `ParamHairFrontY2`(M), `ParamHairFrontY3`(M) | `ParamHairFrontX1=-1`: max=43.9px (8.5%), bot=[-41.6, -6.7] |
| 28 | `D_V11_F11_Phys` (D_V11_F11_Phys) | `03_fronthair` | **必选** | `4×6` | `ParamHairSide`(G), `ParamHairSideX1`(M), `ParamHairSideX2`(M), `ParamHairSideX3`(M), `ParamHairSideY1`(M), `ParamHairSideY2`(M), `ParamHairSideY3`(M), `ParamHairSideZ`(M) | `ParamHairSideX1=-1`: max=26.8px (12.2%), bot=[-24.7, -3.9] |
| 29 | `D_V11_F12_Phys` (D_V11_F12_Phys) | `03_fronthair` | **必选** | `4×6` | `ParamHairSide`(G), `ParamHairSideX1`(M), `ParamHairSideX2`(M), `ParamHairSideX3`(M), `ParamHairSideY1`(M), `ParamHairSideY2`(M), `ParamHairSideY3`(M), `ParamHairSideZ`(M) | `ParamHairSideX1=-1`: max=26.8px (12.8%), bot=[-24.7, -3.9] |
| 30 | `D_V11_M101_Phys` (D_V11_M101_Phys) | `04_sidehair` | **必选** | `4×8` | `ParamHairSide`(G), `ParamHairSideX1`(M), `ParamHairSideX2`(M), `ParamHairSideX3`(M), `ParamHairSideY1`(M), `ParamHairSideY2`(M), `ParamHairSideY3`(M), `ParamHairSideZ`(M) | `ParamHairSide=-1`: max=26.5px (7.6%), bot=[-26.0, -5.2] |
| 31 | `D_V11_M102_Phys` (D_V11_M102_Phys) | `04_sidehair` | **必选** | `4×8` | `ParamHairSide`(G), `ParamHairSideX1`(M), `ParamHairSideX2`(M), `ParamHairSideX3`(M), `ParamHairSideY1`(M), `ParamHairSideY2`(M), `ParamHairSideY3`(M), `ParamHairSideZ`(M) | `ParamHairSide=-1`: max=24.5px (5.3%), bot=[-24.0, -4.8] |
| 32 | `D_V11_M103_Phys` (D_V11_M103_Phys) | `04_sidehair` | **必选** | `4×8` | `ParamHairSide`(G), `ParamHairSideX1`(M), `ParamHairSideX2`(M), `ParamHairSideX3`(M), `ParamHairSideY1`(M), `ParamHairSideY2`(M), `ParamHairSideY3`(M), `ParamHairSideZ`(M) | `ParamHairSide=-1`: max=26.5px (7.5%), bot=[-26.0, -5.2] |
| 33 | `D_V11_M104_Phys` (D_V11_M104_Phys) | `04_sidehair` | **必选** | `4×8` | `ParamHairSide`(G), `ParamHairSideX1`(M), `ParamHairSideX2`(M), `ParamHairSideX3`(M), `ParamHairSideY1`(M), `ParamHairSideY2`(M), `ParamHairSideY3`(M), `ParamHairSideZ`(M) | `ParamHairSide=-1`: max=24.5px (5.2%), bot=[-24.0, -4.8] |
| 34 | `D_V11_M105_Phys` (D_V11_M105_Phys) | `04_sidehair` | **必选** | `4×8` | `ParamHairSide`(G), `ParamHairSideX1`(M), `ParamHairSideX2`(M), `ParamHairSideX3`(M), `ParamHairSideY1`(M), `ParamHairSideY2`(M), `ParamHairSideY3`(M), `ParamHairSideZ`(M) | `ParamHairSide=-1`: max=22.4px (4.4%), bot=[-22.0, -4.4] |
| 35 | `D_V11_M106_Phys` (D_V11_M106_Phys) | `04_sidehair` | **必选** | `4×8` | `ParamHairSide`(G), `ParamHairSideX1`(M), `ParamHairSideX2`(M), `ParamHairSideX3`(M), `ParamHairSideY1`(M), `ParamHairSideY2`(M), `ParamHairSideY3`(M), `ParamHairSideZ`(M) | `ParamHairSide=-1`: max=22.4px (9.7%), bot=[-22.0, -4.4] |
| 36 | `D_V11_M108_Phys` (D_V11_M108_Phys) | `04_sidehair` | **必选** | `4×8` | `ParamHairSide`(G), `ParamHairSideX1`(M), `ParamHairSideX2`(M), `ParamHairSideX3`(M), `ParamHairSideY1`(M), `ParamHairSideY2`(M), `ParamHairSideY3`(M), `ParamHairSideZ`(M) | `ParamHairSide=-1`: max=22.4px (3.8%), bot=[-22.0, -4.4] |
| 37 | `D_V11_M109_Phys` (D_V11_M109_Phys) | `04_sidehair` | **必选** | `4×8` | `ParamHairSide`(G), `ParamHairSideX1`(M), `ParamHairSideX2`(M), `ParamHairSideX3`(M), `ParamHairSideY1`(M), `ParamHairSideY2`(M), `ParamHairSideY3`(M), `ParamHairSideZ`(M) | `ParamHairSide=-1`: max=22.4px (3.7%), bot=[-22.0, -4.4] |
| 38 | `D_V11_M111_Phys` (D_V11_M111_Phys) | `04_sidehair` | **必选** | `4×8` | `ParamHairSide`(G), `ParamHairSideX1`(M), `ParamHairSideX2`(M), `ParamHairSideX3`(M), `ParamHairSideY1`(M), `ParamHairSideY2`(M), `ParamHairSideY3`(M), `ParamHairSideZ`(M) | `ParamHairSide=-1`: max=16.3px (3.9%), bot=[-16.0, -3.2] |
| 39 | `D_V11_M202_Wave` (D_V11_M202_Wave) | `04_sidehair` | 可选:`hair_length!=short_lower` | `4×10` | `ParamHairSide`(G), `ParamHairSideX1`(M), `ParamHairSideX2`(M), `ParamHairSideX3`(M), `ParamHairSideY1`(M), `ParamHairSideY2`(M), `ParamHairSideY3`(M), `ParamHairSideZ`(M) | `ParamHairSideZ=-1`: max=30.3px (3.4%), bot=[-30.0, -4.2] |
| 40 | `D_V11_M207_Wave` (D_V11_M207_Wave) | `04_sidehair` | 可选:`hair_length!=short_lower` | `4×10` | `ParamHairSide`(G), `ParamHairSideX1`(M), `ParamHairSideX2`(M), `ParamHairSideX3`(M), `ParamHairSideY1`(M), `ParamHairSideY2`(M), `ParamHairSideY3`(M), `ParamHairSideZ`(M) | `ParamHairSideZ=-1`: max=30.3px (3.4%), bot=[-30.0, -4.2] |
| 41 | `D_V11_BG9_R_Top_Wave` (D_V11_BG9_R_Top_Wave) | `05_backhair` | 可选:`hair_length!=short_lower` | `4×12` | `ParamHairBack`(G), `ParamHairBackX1`(M), `ParamHairBackX2`(M), `ParamHairBackX3`(M), `ParamHairBackX4`(M), `ParamHairBackY1`(M), `ParamHairBackY2`(M), `ParamHairBackY3`(M), `ParamHairBackY4`(M), `ParamHairSideZ`(M) | `ParamHairBack=-1`: max=53.0px (3.0%), bot=[-52.0, -10.4] |
| 42 | `D_V11_BG9_R_Fly_Wave` (D_V11_BG9_R_Fly_Wave) | `05_backhair` | 可选:`hair_length!=short_lower` | `4×12` | `ParamHairBack`(G), `ParamHairBackX1`(M), `ParamHairBackX2`(M), `ParamHairBackX3`(M), `ParamHairBackX4`(M), `ParamHairBackY1`(M), `ParamHairBackY2`(M), `ParamHairBackY3`(M), `ParamHairBackY4`(M), `ParamHairSideZ`(M) | `ParamHairBack=-1`: max=69.3px (4.7%), bot=[-68.0, -13.6] |
| 43 | `D_V11_BG9_R_Wing_Wave` (D_V11_BG9_R_Wing_Wave) | `05_backhair` | 可选:`hair_length!=short_lower` | `4×12` | `ParamHairBack`(G), `ParamHairBackX1`(M), `ParamHairBackX2`(M), `ParamHairBackX3`(M), `ParamHairBackX4`(M), `ParamHairBackY1`(M), `ParamHairBackY2`(M), `ParamHairBackY3`(M), `ParamHairBackY4`(M), `ParamHairSideZ`(M) | `ParamHairBack=-1`: max=59.1px (4.9%), bot=[-58.0, -11.6] |
| 44 | `D_V11_BG9_L_Top_Wave` (D_V11_BG9_L_Top_Wave) | `05_backhair` | 可选:`hair_length!=short_lower` | `4×12` | `ParamHairBack`(G), `ParamHairBackX1`(M), `ParamHairBackX2`(M), `ParamHairBackX3`(M), `ParamHairBackX4`(M), `ParamHairBackY1`(M), `ParamHairBackY2`(M), `ParamHairBackY3`(M), `ParamHairBackY4`(M), `ParamHairSideZ`(M) | `ParamHairBack=-1`: max=53.0px (3.0%), bot=[-52.0, -10.4] |
| 45 | `D_V11_BG9_L_Fly_Wave` (D_V11_BG9_L_Fly_Wave) | `05_backhair` | 可选:`hair_length!=short_lower` | `4×12` | `ParamHairBack`(G), `ParamHairBackX1`(M), `ParamHairBackX2`(M), `ParamHairBackX3`(M), `ParamHairBackX4`(M), `ParamHairBackY1`(M), `ParamHairBackY2`(M), `ParamHairBackY3`(M), `ParamHairBackY4`(M), `ParamHairSideZ`(M) | `ParamHairBack=-1`: max=69.3px (4.2%), bot=[-68.0, -13.6] |
| 46 | `D_V11_BG9_L_Wing_Wave` (D_V11_BG9_L_Wing_Wave) | `05_backhair` | 可选:`hair_length!=short_lower` | `4×12` | `ParamHairBack`(G), `ParamHairBackX1`(M), `ParamHairBackX2`(M), `ParamHairBackX3`(M), `ParamHairBackX4`(M), `ParamHairBackY1`(M), `ParamHairBackY2`(M), `ParamHairBackY3`(M), `ParamHairBackY4`(M), `ParamHairSideZ`(M) | `ParamHairBack=-1`: max=59.1px (4.7%), bot=[-58.0, -11.6] |
| 47 | `D_V11_BG10_R_Rib_Wave` (D_V11_BG10_R_Rib_Wave) | `05_backhair` | 可选:`hair_length!=short_lower` | `4×12` | `ParamHairBack`(G), `ParamHairBackX1`(M), `ParamHairBackX2`(M), `ParamHairBackX3`(M), `ParamHairBackX4`(M), `ParamHairBackY1`(M), `ParamHairBackY2`(M), `ParamHairBackY3`(M), `ParamHairBackY4`(M), `ParamHairSideZ`(M) | `ParamHairBack=-1`: max=75.5px (3.9%), bot=[-74.0, -14.8] |
| 48 | `D_V11_BG10_R_Main_Wave` (D_V11_BG10_R_Main_Wave) | `05_backhair` | 可选:`hair_length!=short_lower` | `4×12` | `ParamHairBack`(G), `ParamHairBackX1`(M), `ParamHairBackX2`(M), `ParamHairBackX3`(M), `ParamHairBackX4`(M), `ParamHairBackY1`(M), `ParamHairBackY2`(M), `ParamHairBackY3`(M), `ParamHairBackY4`(M), `ParamHairSideZ`(M) | `ParamHairBack=-1`: max=65.3px (3.9%), bot=[-64.0, -12.8] |
| 49 | `D_V11_BG10_L_Rib_Wave` (D_V11_BG10_L_Rib_Wave) | `05_backhair` | 可选:`hair_length!=short_lower` | `4×12` | `ParamHairBack`(G), `ParamHairBackX1`(M), `ParamHairBackX2`(M), `ParamHairBackX3`(M), `ParamHairBackX4`(M), `ParamHairBackY1`(M), `ParamHairBackY2`(M), `ParamHairBackY3`(M), `ParamHairBackY4`(M), `ParamHairSideZ`(M) | `ParamHairBack=-1`: max=75.5px (3.8%), bot=[-74.0, -14.8] |
| 50 | `D_V11_BG10_L_Main_Wave` (D_V11_BG10_L_Main_Wave) | `05_backhair` | 可选:`hair_length!=short_lower` | `4×12` | `ParamHairBack`(G), `ParamHairBackX1`(M), `ParamHairBackX2`(M), `ParamHairBackX3`(M), `ParamHairBackX4`(M), `ParamHairBackY1`(M), `ParamHairBackY2`(M), `ParamHairBackY3`(M), `ParamHairBackY4`(M), `ParamHairSideZ`(M) | `ParamHairBack=-1`: max=65.3px (4.0%), bot=[-64.0, -12.8] |
| 51 | `D_V11_BG11_L_Wave` (D_V11_BG11_L_Wave) | `05_backhair` | **必选** | `4×12` | `ParamHairBack`(G), `ParamHairBackX1`(M), `ParamHairBackX2`(M), `ParamHairBackX3`(M), `ParamHairBackX4`(M), `ParamHairBackY1`(M), `ParamHairBackY2`(M), `ParamHairBackY3`(M), `ParamHairBackY4`(M) | `ParamHairBack=-1`: max=59.1px (2.6%), bot=[-58.0, -11.6] |
| 52 | `D_V11_BG11_R_Wave` (D_V11_BG11_R_Wave) | `05_backhair` | **必选** | `4×12` | `ParamHairBack`(G), `ParamHairBackX1`(M), `ParamHairBackX2`(M), `ParamHairBackX3`(M), `ParamHairBackX4`(M), `ParamHairBackY1`(M), `ParamHairBackY2`(M), `ParamHairBackY3`(M), `ParamHairBackY4`(M) | `ParamHairBack=-1`: max=59.1px (2.7%), bot=[-58.0, -11.6] |
| 53 | `D_V11_SideWall_L_Phys` (D_V11_SideWall_L_Phys) | `04_sidehair` | 可选:`has_side_hair_walls` | `4×8` | `ParamHairSide`(G), `ParamHairSideX1`(M), `ParamHairSideX2`(M), `ParamHairSideX3`(M), `ParamHairSideY1`(M), `ParamHairSideY2`(M), `ParamHairSideY3`(M), `ParamHairSideZ`(M) | `ParamHairSideX3=-1`: max=9.4px (0.8%), bot=[-9.2, -1.8] |
| 54 | `D_V11_SideWall_R_Phys` (D_V11_SideWall_R_Phys) | `04_sidehair` | 可选:`has_side_hair_walls` | `4×8` | `ParamHairSide`(G), `ParamHairSideX1`(M), `ParamHairSideX2`(M), `ParamHairSideX3`(M), `ParamHairSideY1`(M), `ParamHairSideY2`(M), `ParamHairSideY3`(M), `ParamHairSideZ`(M) | `ParamHairSideX3=-1`: max=9.4px (0.8%), bot=[-9.2, -1.8] |
| 55 | `D_V23_Neck_Bone` (D_V23_颈部骨架) | `01_head9` | **必选** | Rotation | `ParamHeadLagZ`(M), `ParamHeadBobY`(M), `ParamLeanY`(M) | `ParamHeadLagZ=-1`: dOrig=[-6.0, 2.0], dAng=-5.5° |
| 56 | `D_V25_Leg_L_Outer` (D_V25_左腿外曲面(6x16_锁胯)) | `07_legs` | **必选** | `6×16` | `ParamLegZ`(M), `ParamLegTuck`(M), `ParamHipZ2`(M) | `ParamLegZ=-1`: max=51.6px (2.4%), bot=[0.0, 0.0] |
| 57 | `D_V25_Leg_R_Outer` (D_V25_右腿外曲面(6x16_锁胯)) | `07_legs` | **必选** | `6×16` | `ParamLegZ`(M), `ParamLegTuck`(M), `ParamHipZ2`(M) | `ParamLegZ=1`: max=51.6px (2.4%), bot=[0.0, 0.0] |
| 58 | `D_V29_Torso_ShoulderFlex` (D_V29_躯干肩峰随臂变形(14x10)) | `08_arms` | **必选** | `14×10` | `ParamArmL`(M), `ParamArmZL`(M), `ParamArmR`(M), `ParamArmZR`(M) | `ParamArmL=1`: max=49.5px (3.9%), bot=[0.0, 0.0] |
| 59 | `D_V28_Collar_Front` (D_V29_连贯立领前片3D(6x4)) | `10_garments_upper` | 可选:`has_collar` | `6×4` | `ParamLeanY`(M), `ParamAngleX2`(M), `ParamAngleY2`(M) | `ParamLeanY=1`: max=9.8px (3.1%), bot=[-0.0, 6.0] |
| 60 | `D_V28_Collar_Back` (D_V29_立领后内壁3D(6x4)) | `10_garments_upper` | 可选:`has_collar` | `6×4` | `ParamLeanY`(M), `ParamAngleX2`(M), `ParamAngleY2`(M) | `ParamAngleY2=-25`: max=6.5px (3.0%), bot=[0.0, -2.2] |
| 61 | `D_V28_Bodice_L` (D_V29_独立左挂脖胸衣3D(6x8)) | `10_garments_upper` | **必选** | `6×8` | `ParamChestClothX1`(M), `ParamChestClothX2`(M), `ParamChestClothX3`(M), `ParamChestClothY1`(M), `ParamChestClothY2`(M), `ParamChestClothY3`(M) | `ParamChestClothX1=-1`: max=0.0px (0.0%), bot=[0.0, 0.0] |
| 62 | `D_V28_Bodice_R` (D_V29_独立右挂脖胸衣3D(6x8)) | `10_garments_upper` | **必选** | `6×8` | `ParamChestClothX1`(M), `ParamChestClothX2`(M), `ParamChestClothX3`(M), `ParamChestClothY1`(M), `ParamChestClothY2`(M), `ParamChestClothY3`(M) | `ParamChestClothX1=-1`: max=0.0px (0.0%), bot=[0.0, 0.0] |
| 63 | `D_V28_Pendant` (D_V29_连体三段星钻项链3D(4x8)) | `10_garments_upper` | 可选:`has_necklace` | `4×8` | `ParamPendantX1`(M), `ParamPendantX2`(M), `ParamPendantY`(M) | `ParamPendantX1=-1`: max=18.0px (5.0%), bot=[-18.0, -0.6] |
| 64 | `D_V28_Waistband` (D_V28_紫色束腰带3D扭转(8x6)) | `10_garments_upper` | **必选** | `8×6` | `ParamChestClothX1`(M), `ParamChestClothY1`(M) | `ParamChestClothX1=-1`: max=7.0px (0.5%), bot=[-7.0, -0.0] |
| 65 | `D_V28_Sleeve_L_Back` (D_V28_左宽袖后内壁3D(6x10)) | `10_garments_sleeves` | 可选:`sleeve_type==wide` | `6×10` | `ParamLSleeveX1`(M), `ParamLSleeveX2`(M), `ParamLSleeveX3`(M), `ParamLSleeveY1`(M), `ParamLSleeveY2`(M), `ParamForearmL`(M), `ParamBodyX2`(M), `ParamLeanY`(M) | `ParamForearmL=1`: max=191.6px (12.9%), bot=[-164.5, -33.2] |
| 66 | `D_V28_Sleeve_R_Back` (D_V28_右宽袖后内壁3D(6x10)) | `10_garments_sleeves` | 可选:`sleeve_type==wide` | `6×10` | `ParamRSleeveX1`(M), `ParamRSleeveX2`(M), `ParamRSleeveX3`(M), `ParamRSleeveY1`(M), `ParamRSleeveY2`(M), `ParamForearmR`(M), `ParamBodyX2`(M), `ParamLeanY`(M) | `ParamForearmR=1`: max=192.3px (13.0%), bot=[165.9, -33.7] |
| 67 | `D_V28_Petticoat_Back` (D_V28_白衬裙后内壁3D反相(10x8)) | `10_garments_lower` | 可选:`has_petticoat` | `10×8` | `ParamPetticoatX1`(M), `ParamPetticoatX2`(M), `ParamPetticoatX3`(M), `ParamSkirtY1`(M), `ParamSkirtY2`(M), `ParamLeanY`(M) | `ParamPetticoatX1=-1`: max=52.0px (3.7%), bot=[-52.0, -1.6] |
| 68 | `D_V28_Coattail_L` (D_V28_左裙燕尾反相S浪(6x12)) | `10_garments_accessories` | 可选:`has_back_ribbons` | `6×12` | `ParamCoattailL1`(M), `ParamCoattailL2`(M), `ParamCoattailL3`(M), `ParamSkirtY2`(M), `ParamLeanY`(M) | `ParamCoattailL1=-1`: max=72.1px (5.5%), bot=[-72.0, -3.0] |
| 69 | `D_V28_Coattail_R` (D_V28_右裙燕尾反相S浪(6x12)) | `10_garments_accessories` | 可选:`has_back_ribbons` | `6×12` | `ParamCoattailR1`(M), `ParamCoattailR2`(M), `ParamCoattailR3`(M), `ParamSkirtY2`(M), `ParamLeanY`(M) | `ParamCoattailR1=-1`: max=72.1px (5.8%), bot=[-72.0, -3.0] |
| 70 | `D_V31_Skirt_BellySpine` (D_V31_裙腰贴合小腹脊柱弯曲(12x16)) | `10_garments_lower` | 可选:`bottom_type in (skirt,dress)` | `12×16` | `ParamHipX2`(M), `ParamLeanY`(M) | `ParamHipX2=-1`: max=11.3px (0.6%), bot=[0.0, 0.0] |
| 71 | `D_V33_Necklace_MidStar` (V33_Necklace_MidStar_变形) | `10_garments_upper` | 可选:`has_necklace` | `4×4` | `ParamPendantX1`(M), `ParamPendantY`(M) | `ParamPendantX1=-1`: max=24.8px (10.5%), bot=[-21.0, -1.7] |
| 72 | `D_V33_Necklace_BotStar` (V33_Necklace_BotStar_变形) | `10_garments_upper` | 可选:`has_necklace` | `4×4` | `ParamPendantX1`(M), `ParamPendantX2`(M), `ParamPendantY`(M) | `ParamPendantX1=-1`: max=40.1px (16.6%), bot=[-37.5, -3.4] |
| 73 | `D_V33_Corset_CenterStar` (V33_Corset_CenterStar_变形) | `10_garments_upper` | 可选:`has_corset_ornaments` | `4×6` | `ParamChestClothX1`(M), `ParamChestClothY1`(M) | `ParamChestClothX1=-1`: max=11.0px (3.4%), bot=[-10.5, -0.0] |
| 74 | `D_V33_Sh_CorsetStarOnArch` (V33_Sh_CorsetStarOnArch_变形) | `10_garments_upper` | **必选** | `8×6` | `ParamChestClothX1`(M), `ParamChestClothY1`(M) | `ParamChestClothX1=-1`: max=9.7px (3.5%), bot=[-9.1, -0.0] |
| 75 | `D_V33_Corset_SideStarL` (V33_Corset_SideStarL_变形) | `10_garments_upper` | 可选:`has_corset_ornaments` | `4×6` | `ParamChestClothX1`(M) | `ParamChestClothX1=-1`: max=7.1px (4.2%), bot=[-7.0, -1.0] |
| 76 | `D_V33_Corset_SideStarR` (V33_Corset_SideStarR_变形) | `10_garments_upper` | 可选:`has_corset_ornaments` | `4×6` | `ParamChestClothX1`(M) | `ParamChestClothX1=-1`: max=7.1px (4.2%), bot=[-7.0, -1.0] |
| 77 | `D_V33_Corset_Arch` (V33_Corset_Arch_变形) | `10_garments_upper` | **必选** | `8×6` | `ParamChestClothX1`(M) | `ParamChestClothX1=-1`: max=0.0px (0.0%), bot=[0.0, 0.0] |
| 78 | `D_V33_Sh_CorsetArchOnTails` (V33_Sh_CorsetArchOnTails_变形) | `10_garments_upper` | **必选** | `8×10` | `ParamSkirtX1`(M), `ParamSkirtX2`(M), `ParamChestClothY1`(M) | `ParamSkirtX1=-1`: max=51.2px (10.3%), bot=[-47.0, -10.6] |
| 79 | `D_V33_Corset_TailL` (V33_Corset_TailL_变形) | `10_garments_upper` | 可选:`has_corset_ornaments` | `8×10` | `ParamSkirtX1`(M), `ParamSkirtX2`(M), `ParamChestClothY1`(M) | `ParamSkirtX1=-1`: max=50.0px (6.9%), bot=[-42.0, -10.0] |
| 80 | `D_V33_Corset_TailR` (V33_Corset_TailR_变形) | `10_garments_upper` | 可选:`has_corset_ornaments` | `8×10` | `ParamSkirtX1`(M), `ParamSkirtX2`(M), `ParamChestClothY1`(M) | `ParamSkirtX1=-1`: max=49.8px (7.0%), bot=[-42.0, -10.0] |
| 81 | `D_V33_Sh_ChainOnSkirt` (V33_Sh_ChainOnSkirt_变形) | `10_garments_accessories` | 可选:`has_waist_chain` | `8×10` | `ParamChainX1`(M), `ParamChainX2`(M), `ParamChainY`(M) | `ParamChainX1=-1`: max=45.7px (7.0%), bot=[-17.0, -3.0] |
| 82 | `D_V33_Skirt_FrontApron` (V33_Skirt_FrontApron_变形) | `10_garments_lower` | 可选:`bottom_type in (skirt,dress)` | `8×10` | `ParamSkirtX1`(M), `ParamSkirtX2`(M), `ParamSkirtX3`(M), `ParamSkirtY1`(M), `ParamSkirtY2`(M), `ParamSkirtY3`(M) | `ParamSkirtX1=-1`: max=94.3px (12.1%), bot=[-81.9, -16.6] |
| 83 | `D_V33_Skirt_InnerBack` (V33_Skirt_InnerBack_变形) | `10_garments_lower` | 可选:`bottom_type in (skirt,dress)` | `8×10` | `ParamSkirtX1`(M), `ParamSkirtX2`(M), `ParamSkirtX3`(M), `ParamSkirtY1`(M), `ParamSkirtY2`(M), `ParamSkirtY3`(M) | `ParamSkirtX1=-1`: max=42.2px (4.9%), bot=[-41.8, -5.8] |
| 84 | `D_V33_Sh_OuterSkirtOnPetti` (V33_Sh_OuterSkirtOnPetti_变形) | `10_garments_lower` | 可选:`has_petticoat` | `10×8` | `ParamSkirtX1`(M), `ParamSkirtX2`(M), `ParamSkirtX3`(M), `ParamSkirtY1`(M), `ParamSkirtY2`(M), `ParamSkirtY3`(M) | `ParamSkirtX1=-1`: max=93.7px (11.8%), bot=[-82.1, -16.6] |
| 85 | `D_V33_Petti_UpperTier` (V33_Petti_UpperTier_变形) | `10_garments_lower` | 可选:`has_petticoat` | `10×8` | `ParamPetticoatX1`(M), `ParamPetticoatX2`(M), `ParamPetticoatX3`(M), `ParamSkirtY1`(M), `ParamSkirtY2`(M) | `ParamPetticoatX1=-1`: max=96.0px (9.8%), bot=[-72.6, -15.1] |
| 86 | `D_V33_Sh_UpperPettiOnLower` (V33_Sh_UpperPettiOnLower_变形) | `10_garments_lower` | 可选:`has_petticoat` | `10×8` | `ParamPetticoatX1`(M), `ParamPetticoatX2`(M), `ParamPetticoatX3`(M), `ParamSkirtY1`(M), `ParamSkirtY2`(M) | `ParamPetticoatX1=-1`: max=94.1px (9.6%), bot=[-73.1, -15.1] |
| 87 | `D_V33_Petti_LowerTier` (V33_Petti_LowerTier_变形) | `10_garments_lower` | 可选:`has_petticoat` | `10×8` | `ParamPetticoatX2`(M), `ParamPetticoatX3`(M), `ParamSkirtX3`(M), `ParamSkirtY2`(M), `ParamSkirtY3`(M) | `ParamPetticoatX2=-1`: max=104.8px (8.3%), bot=[-73.0, -15.4] |
| 88 | `D_V33_Chain_BigStarR` (V33_Chain_BigStarR_变形) | `10_garments_accessories` | 可选:`has_waist_chain` | `4×4` | `ParamChainX1`(M), `ParamChainX2`(M), `ParamChainY`(M) | `ParamChainX2=-1`: max=78.9px (22.0%), bot=[-69.5, 2.8] |
| 89 | `D_V33_Chain_Arc` (V33_Chain_Arc_变形) | `10_garments_accessories` | 可选:`has_waist_chain` | `8×6` | `ParamChainX1`(M), `ParamChainX2`(M), `ParamChainY`(M) | `ParamChainX1=-1`: max=48.9px (9.1%), bot=[-22.2, -3.8] |
| 90 | `D_V33_WRibbon_BotStar` (V33_WRibbon_BotStar_变形) | `10_garments_accessories` | 可选:`has_waist_chain` | `4×4` | `ParamChainX1`(M), `ParamChainX2`(M), `ParamChainX3`(M), `ParamChainY`(M) | `ParamChainX3=1`: max=89.7px (25.4%), bot=[83.6, -5.9] |
| 91 | `D_V33_WRibbon_ChainStars` (V33_WRibbon_ChainStars_变形) | `10_garments_accessories` | 可选:`has_waist_chain` | `8×12` | `ParamChainX1`(M), `ParamChainX2`(M), `ParamChainX3`(M), `ParamChainY`(M) | `ParamChainX1=-1`: max=85.2px (10.1%), bot=[-78.4, -15.8] |
| 92 | `D_V33_Sh_WRibbonChainOnSash` (V33_Sh_WRibbonChainOnSash_变形) | `10_garments_accessories` | 可选:`has_waist_chain` | `8×12` | `ParamChainX1`(M), `ParamChainX2`(M), `ParamChainX3`(M), `ParamChainY`(M) | `ParamChainX1=-1`: max=84.8px (10.6%), bot=[-78.5, -15.8] |
| 93 | `D_V33_WRibbon_SashCloth` (V33_WRibbon_SashCloth_变形) | `10_garments_accessories` | 可选:`has_waist_chain` | `8×12` | `ParamChainX1`(M), `ParamChainX2`(M), `ParamSkirtX2`(M), `ParamChainY`(M) | `ParamChainX1=-1`: max=74.9px (7.4%), bot=[-66.7, -13.5] |
| 94 | `D_V33_SleeveL_CuffStar` (V33_SleeveL_CuffStar_变形) | `10_garments_sleeves` | 可选:`sleeve_type==wide` | `4×4` | `ParamLSleeveX1`(M), `ParamLSleeveX2`(M), `ParamLSleeveY1`(M), `ParamForearmL`(M), `ParamBodyX2`(M) | `ParamForearmL=1`: max=100.1px (24.3%), bot=[-64.5, -49.1] |
| 95 | `D_V33_SleeveL_ElbowBow` (V33_SleeveL_ElbowBow_变形) | `10_garments_sleeves` | 可选:`sleeve_type==wide` | `4×4` | `ParamForearmL`(M), `ParamBodyX2`(M) | `ParamForearmL=1`: max=35.1px (11.0%), bot=[4.7, 1.5] |
| 96 | `D_V33_SleeveL_BlueBody` (V33_SleeveL_BlueBody_变形) | `10_garments_sleeves` | 可选:`sleeve_type==wide` | `6×10` | `ParamLSleeveX1`(M), `ParamLSleeveX2`(M), `ParamLSleeveX3`(M), `ParamLSleeveY1`(M), `ParamLSleeveY2`(M), `ParamForearmL`(M), `ParamBodyX2`(M) | `ParamForearmL=1`: max=150.2px (14.2%), bot=[-132.6, -24.2] |
| 97 | `D_V33_Sh_SleeveBlueOnRuffleL` (V33_Sh_SleeveBlueOnRuffleL_变形) | `10_garments_sleeves` | 可选:`sleeve_type==wide` | `6×10` | `ParamLSleeveX1`(M), `ParamLSleeveX2`(M), `ParamLSleeveX3`(M), `ParamLSleeveY1`(M), `ParamLSleeveY2`(M), `ParamForearmL`(M), `ParamBodyX2`(M) | `ParamForearmL=1`: max=154.3px (22.2%), bot=[-134.0, -42.2] |
| 98 | `D_V33_SleeveL_LowerRuffle` (V33_SleeveL_LowerRuffle_变形) | `10_garments_sleeves` | 可选:`sleeve_type==wide` | `6×10` | `ParamLSleeveX1`(M), `ParamLSleeveX2`(M), `ParamLSleeveX3`(M), `ParamLSleeveY1`(M), `ParamLSleeveY2`(M), `ParamForearmL`(M), `ParamBodyX2`(M) | `ParamForearmL=1`: max=163.5px (22.4%), bot=[-134.6, -51.6] |
| 99 | `D_V33_SleeveR_CuffStar` (V33_SleeveR_CuffStar_变形) | `10_garments_sleeves` | 可选:`sleeve_type==wide` | `4×4` | `ParamRSleeveX1`(M), `ParamRSleeveX2`(M), `ParamRSleeveY1`(M), `ParamForearmR`(M), `ParamBodyX2`(M) | `ParamForearmR=1`: max=103.0px (25.4%), bot=[66.9, -51.5] |
| 100 | `D_V33_SleeveR_ElbowBow` (V33_SleeveR_ElbowBow_变形) | `10_garments_sleeves` | 可选:`sleeve_type==wide` | `4×4` | `ParamForearmR`(M), `ParamBodyX2`(M) | `ParamForearmR=1`: max=34.1px (10.0%), bot=[-1.1, -0.2] |
| 101 | `D_V33_SleeveR_BlueBody` (V33_SleeveR_BlueBody_变形) | `10_garments_sleeves` | 可选:`sleeve_type==wide` | `6×10` | `ParamRSleeveX1`(M), `ParamRSleeveX2`(M), `ParamRSleeveX3`(M), `ParamRSleeveY1`(M), `ParamRSleeveY2`(M), `ParamForearmR`(M), `ParamBodyX2`(M) | `ParamForearmR=1`: max=149.0px (14.4%), bot=[131.1, -25.1] |
| 102 | `D_V33_Sh_SleeveBlueOnRuffleR` (V33_Sh_SleeveBlueOnRuffleR_变形) | `10_garments_sleeves` | 可选:`sleeve_type==wide` | `6×10` | `ParamRSleeveX1`(M), `ParamRSleeveX2`(M), `ParamRSleeveX3`(M), `ParamRSleeveY1`(M), `ParamRSleeveY2`(M), `ParamForearmR`(M), `ParamBodyX2`(M) | `ParamForearmR=1`: max=123.7px (21.8%), bot=[99.3, -41.6] |
| 103 | `D_V33_SleeveR_LowerRuffle` (V33_SleeveR_LowerRuffle_变形) | `10_garments_sleeves` | 可选:`sleeve_type==wide` | `6×10` | `ParamRSleeveX1`(M), `ParamRSleeveX2`(M), `ParamRSleeveX3`(M), `ParamRSleeveY1`(M), `ParamRSleeveY2`(M), `ParamForearmR`(M), `ParamBodyX2`(M) | `ParamForearmR=1`: max=149.2px (22.2%), bot=[117.7, -53.3] |
| 104 | `D_V33_Sh_SkirtOnThighL` (V33_Sh_SkirtOnThighL_变形) | `10_garments_lower` | 可选:`bottom_type in (skirt,dress)` | `6×6` | `ParamSkirtX1`(M), `ParamSkirtX2`(M), `ParamSkirtY1`(M) | `ParamSkirtX1=-1`: max=50.3px (14.2%), bot=[-47.1, -9.5] |
| 105 | `D_V33_Sh_SkirtOnThighR` (V33_Sh_SkirtOnThighR_变形) | `10_garments_lower` | 可选:`bottom_type in (skirt,dress)` | `6×6` | `ParamSkirtX1`(M), `ParamSkirtX2`(M), `ParamSkirtY1`(M) | `ParamSkirtX1=-1`: max=50.3px (14.2%), bot=[-47.1, -9.5] |
| 106 | `D_V35_BackWaistRibbon_L` (V35_后腰飘带_L) | `10_garments_accessories` | 可选:`has_back_ribbons` | `4×10` | `ParamSRibbonL1`(M), `ParamSRibbonL2`(M), `ParamSRibbonL3`(M), `ParamBodyLean2`(M) | `ParamSRibbonL2=-1`: max=74.5px (4.7%), bot=[-74.0, -8.9] |
| 107 | `D_V35_BackWaistRibbon_R` (V35_后腰飘带_R) | `10_garments_accessories` | 可选:`has_back_ribbons` | `4×10` | `ParamSRibbonR1`(M), `ParamSRibbonR2`(M), `ParamSRibbonR3`(M), `ParamBodyLean2`(M) | `ParamSRibbonR2=-1`: max=74.5px (4.7%), bot=[-74.0, -8.9] |

---

## 五、58 组物理系统跨模型迁移与裁剪调参指南

### 1. 为什么 `.physics3.json` 是全项目最容易跨模型复用的资产？
Cubism 物理引擎的所有输入（`AngleX/Y/Z`、`BodyAngleX/Y/Z`）和输出（`[-1, +1]` 归一化物理参数）均为**无量纲标准化值**，与画布分辨率（`2048` / `4096` / `8192`）彻底无关！迁移到新模型只需做两步：
1. **按特征裁剪多余物理组**：直接基于 [`star_neko_v36_2_physics_summary.json`](../examples/manifests/star_neko_v36_2_physics_summary.json) 删除目标角色不存在部件的组：
   - 无猫耳/发饰 → 删猫耳、发饰组（`-4` 组）；
   - 短发（`hair_length="short"`）→ 删后发 3 阶长波浪组、保留前发/侧发 1~2 阶（`-6` 组）；
   - 长裤 + 紧身袖（`bottom_type="pants"`, `sleeve_type="fitted"`）→ 删裙摆、衬裙、腰链、燕尾、宽袖、袖飘带组（`-18` 组）；
   - 无尾巴 → 删猫尾 2 段组（`-2` 组）；
   - **精简结果**：标准短发裤装角色仅需保留约 **`26~30` 组物理**（CPU 占用直降 50%）。
2. **用 `rig_migration_planner.py` 缩放物理 MorphTarget 的像素摆幅**：物理输出参数依然跑到 `±1.0`，而终端 Warp 在 `±1.0` 处的位移量由脚本按局部解剖框 `(sx, sy)` 自动缩放，视觉摆动百分比（`%W / %H`）在不同画布上 100% 一致！

### 2. 不同材质与体型的 Pendulum 摆长/阻尼换算系数
| 目标材质 / 角色体型 | Pendulum `Length` 乘数 | `Damping`（阻尼）调整 | `ReactionTime` / `Shaking` 调整 | 典型视觉效果 |
|---|---|---|---|---|
| **Q 版短发 / 轻盈丝带** | `× 0.65 ~ 0.75` | `× 0.90`（更 Q 弹） | 加快响应（低惯性） | 高频小幅欢快弹跳 |
| **及腰/及地重长发 / 厚重礼服** | `× 1.25 ~ 1.45` | `× 1.15`（更稳重） | 拉长滞后，3 阶摆长递增 | 丝绸般延迟追随、绝不抽搐 |
| **金属链条 / 坚硬挂坠（项链/腰链）** | `× 0.85` | `× 0.75`（低阻尼余震久） | 保持刚性 4×4 Warp 不弯曲 | 清脆摆动、余韵长 |
| **胸部软肉（若启用）** | `× 0.55 ~ 0.70` | `× 0.80` | Y 向重力加速权重 `+25%` | 呼吸与跳跃时自然回弹，避免果冻过冲 |
