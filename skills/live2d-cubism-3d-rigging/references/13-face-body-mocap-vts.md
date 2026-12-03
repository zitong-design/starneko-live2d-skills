# 子技能 13：面部捕捉与身体捕捉（VTube Studio × ARKit × VBridger 全量配置）

---

## 一、VTube Studio 信号映射与指数平滑数学模型

VTube Studio（`.vtube.json`）对每一条追踪通道执行**两级管线变换**：
1. **带钳位的线性增益映射**（若 `OutputRangeLower > OutputRangeUpper` 则自动反转方向，如 `EyeRightX` 与 `MouthPress`）：
   $$y_{\text{raw}}(x) = y_{\min} + \text{clamp}\!\left(\frac{x - x_{\min}}{x_{\max} - x_{\min}},\; 0,\; 1\right)\cdot (y_{\max} - y_{\min})$$
   - **增益倍率（Gain）**：$$G = \frac{|y_{\max} - y_{\min}|}{|x_{\max} - x_{\min}|}$$
   - 例如星猫头部转角 `FaceAngleX [-22, 22] → ParamAngleX [-30, 30]`，增益 $G = 30/22 = 1.36\times$，使主播自然转头 $22^\circ$ 即可拉满模型 $30^\circ$ 九轴；眨眼 `EyeOpen [0, 0.8] → [0, 1.3]`，增益 $G = 1.625\times$。
2. **一阶低通指数平滑滤波**（由 `Smoothing ∈ [0, 100]` 控制时域滞后系数 $\beta(\text{Smoothing})$）：
   $$y_t = (1 - \beta)\,y_{t-1} + \beta\,y_{\text{raw}}(x_t)$$
   - **口型通道（`Smoothing = 4~6`）**：极高响应 $\beta$，确保高速说话音画同步；
   - **眼珠与眨眼（`Smoothing = 8~10`）**：干脆不拖泥带水；
   - **头部与身体派生（`Smoothing = 12~22`）**：过滤微抖，让身体与歪头比头部稍慢半拍；
   - **眉毛与鼓脸（`Smoothing = 32~42`）**：重度滤波消除摄像头面部识别抖动与误触。

---

## 二、星猫 V36.2 全量 `33` 通道映射总表（真实导出自 `StarNeko_V36_2.vtube.json`）

### A. 基础 `20` 追踪通道（兼容普通摄像头 & iPhone）

| 通道名称 | VTS 输入 `Input` | 输入区间 | Live2D 输出参数 | 输出区间 | 增益 $G$ | `Smoothing` |
|---|---|---|---|---|---|---|
| `Face Left/Right Rotation` | `FaceAngleX` | `[-22.0, 22.0]` | `ParamAngleX` | `[-30.0, 30.0]` | `1.36×` | `12` |
| `Face Up/Down Rotation` | `FaceAngleY` | `[-22.0, 22.0]` | `ParamAngleY` | `[-30.0, 30.0]` | `1.36×` | `6` |
| `Face Lean Rotation` | `FaceAngleZ` | `[-30.0, 30.0]` | `ParamAngleZ` | `[-30.0, 30.0]` | `1.00×` | `22` |
| `Auto Breath` | *(内置正弦)* | `[0.0, 1.0]` | `ParamBreath` | `[0.0, 1.0]` | `1.00×` | `0` |
| `Eye Open Left` | `EyeOpenLeft` | `[0.0, 0.8]` | `ParamEyeLOpen` | `[0.0, 1.3]` | `1.63×` | `10` |
| `Eye Open Right` | `EyeOpenRight` | `[0.0, 0.8]` | `ParamEyeROpen` | `[0.0, 1.3]` | `1.63×` | `10` |
| `Eye Smile Left` | `MouthSmile` | `[0.2, 0.75]` | `ParamEyeLSmile` | `[0.0, 1.0]` | `1.82×` | `18` |
| `Eye Smile Right` | `MouthSmile` | `[0.2, 0.75]` | `ParamEyeRSmile` | `[0.0, 1.0]` | `1.82×` | `18` |
| `Eye X` | `EyeRightX` | `[-0.6, 0.6]` | `ParamEyeBallX` | `[1.0, -1.0]` | `1.67×` (反向) | `8` |
| `Eye Y` | `EyeRightY` | `[-0.7, 0.7]` | `ParamEyeBallY` | `[-1.0, 1.0]` | `1.43×` | `8` |
| `Brow Height Left` | `Brows` | `[0.25, 0.7]` | `ParamBrowLY` | `[-1.0, 1.0]` | `4.44×` | `35` |
| `Brow Height Right` | `Brows` | `[0.25, 0.7]` | `ParamBrowRY` | `[-1.0, 1.0]` | `4.44×` | `35` |
| `Brow Angle Left` | `Brows` | `[0.0, 1.0]` | `ParamBrowLAngle` | `[-1.0, 1.0]` | `2.00×` | `18` |
| `Brow Angle Right` | `Brows` | `[0.0, 1.0]` | `ParamBrowRAngle` | `[-1.0, 1.0]` | `2.00×` | `18` |
| `Mouth Open` | `MouthOpen` | `[0.0, 1.0]` | `ParamMouthOpenY` | `[0.0, 1.0]` | `1.00×` | `4` |
| `Mouth Smile/Form` | `MouthSmile` | `[0.0, 1.0]` | `ParamMouthForm` | `[-1.0, 1.0]` | `2.00×` | `6` |
| `Body Rotation X` | `FaceAngleX` | `[-20.0, 20.0]` | `ParamBodyAngleX` | `[-10.0, 10.0]` | `0.50×` | `14` |
| `Body Rotation Y (Squat)` | `FacePositionY` | `[-3.5, 3.5]` | `ParamBodyAngleY` | `[-10.0, 10.0]` | `2.86×` | `16` |
| `Body Rotation Z (Sway)` | `FaceAngleZ` | `[-22.0, 22.0]` | `ParamBodyAngleZ` | `[-10.0, 10.0]` | `0.45×` | `16` |
| `Body 3D Forward/Back Lean` | `FacePositionZ` | `[-3.5, 3.5]` | `ParamBodyLean` | `[-10.0, 10.0]` | `2.86×` | `18` |

### B. VBridger / ARKit `13` 条高级微表情通道

| 通道名称 | ARKit 输入 `Input` | 输入区间 | Live2D 输出参数 | 输出区间 | 增益 $G$ | `Smoothing` |
|---|---|---|---|---|---|---|
| `VB Jaw Open` | `JawOpen` | `[0.0, 1.0]` | `ParamJawOpen` | `[0.0, 1.0]` | `1.00×` | `4` |
| `VB Mouth X` | `MouthX` | `[-0.8, 0.8]` | `ParamMouthX` | `[-1.0, 1.0]` | `1.25×` | `18` |
| `VB Mouth Pucker` | `MouthShrug` | `[0.0, 0.55]` | `ParamMouthPucker` | `[0.0, 1.0]` | `1.82×` | `16` |
| `VB Mouth Funnel` | `MouthFunnel` | `[0.0, 0.45]` | `ParamMouthFunnel` | `[0.0, 1.0]` | `2.22×` | `8` |
| `VB Mouth Press` | `MouthPressLipOpen` | `[-1.0, 0.0]` | `ParamMouthPress` | `[1.0, 0.0]` | `1.00×` (反向) | `6` |
| `VB Mouth Smile L` | `mouthSmileL` | `[0.0, 1.0]` | `ParamMouthSmileL` | `[0.0, 1.0]` | `1.00×` | `18` |
| `VB Mouth Smile R` | `mouthSmileR` | `[0.0, 1.0]` | `ParamMouthSmileR` | `[0.0, 1.0]` | `1.00×` | `18` |
| `VB Cheek Puff` | `CheekPuff` | `[0.0, 1.0]` | `ParamCheekPuff` | `[0.0, 1.0]` | `1.00×` | `32` |
| `VB Tongue Out` | `TongueOut` | `[0.0, 1.0]` | `ParamTongueOut` | `[0.0, 1.0]` | `1.00×` | `5` |
| `VB Brow Inner Up` | `BrowInnerUp` | `[0.0, 0.55]` | `ParamBrowInnerUp` | `[0.0, 1.0]` | `1.82×` | `42` |
| `VB Eye Squint L` | `LEyeSquint` | `[0.0, 1.0]` | `ParamEyeLSquint` | `[0.0, 1.0]` | `1.00×` | `10` |
| `VB Eye Squint R` | `REyeSquint` | `[0.0, 1.0]` | `ParamEyeRSquint` | `[0.0, 1.0]` | `1.00×` | `10` |
| `VB Nose Sneer` | `nosesNEER` | `[0.0, 1.0]` | `ParamNoseSneer` | `[0.0, 1.0]` | `1.00×` | `18` |

---

## 三、`.model3.json` 组别与热键表情联动

- `EyeBlink` 组：`["ParamEyeLOpen", "ParamEyeROpen"]`
- `LipSync` 组：`["ParamMouthOpenY"]`
- VTS 物理运行设置：`Live2DPhysicsFPS = 3`（60Hz/3x 步进）、`PhysicsStrength = 50`、`WindStrength = 0`。

![VBridger ARKit 微表情与口型同步实测](../assets/07_vbridger_arkit_expressions.png)

---

## 配套工程与自检

- **配置文件**：[StarNeko_V36_2.vtube.json](../examples/DOWNLOAD_ASSETS.md) | [StarNeko_V36_2.model3.json](../examples/DOWNLOAD_ASSETS.md) | [star_neko_v36_2_vts_mapping.json](../examples/manifests/star_neko_v36_2_vts_mapping.json)
- **自检命令**：`python scripts/cubism_rig_auditor.py audit-export examples/star_neko_export`

---

## 四、60fps 实时面捕的网格计算开销与 MorphTarget 无冲突叠加

1. **实时运行时开销画像（`StarNeko_V36_2.moc3` v5）**：
   - 全模型 `33,512` 个可见顶点 / `54,577` 个三角面分布在 `6×4096` 纹理图集上；
   - `137` 个变形器 + `14` 个 ArtMesh（双眼虹膜/高光/睫毛共 `12` 个 + `V21_Mouth_Tongue` `77v` + `V22_前倾景深暗影` `25v`）全部使用 **Additive MorphTarget**，Live2D Core C++ SIMD 在 60fps 下只需做一次线性加权求和，完全不触发笛卡尔积插值。
2. **VBridger 13 通道零冲突网格布局**：
   - 脸廓 `Warp59 (16×16)` 承载 `ParamCheekPuff`、`ParamJawOpen`、`ParamCheekPhysY`；
   - 口型 `Warp35 (3×3)` 承载 `MouthX/Pucker/Funnel/Press/SmileL/SmileR/JawOpen/TongueOut/MouthLipPhys`；
   - 眉毛 `Warp28/31 (3×2)` 承载 `ParamBrowInnerUp`；眯眼 `Warp27/30 (3×3)` 承载 `ParamEyeL/RSquint`；皱鼻 `Warp26 (2×2)` 承载 `ParamNoseSneer`；
   - **好处**：基础 `EyeOpen × EyeSmile` 与 `MouthOpenY × MouthForm` 网格依然保持纯净简洁，后期可随时开关或替换任意 VBridger 通道而不影响基础面捕。
3. **裁剪蒙版（Clipping Mask）性能预算**：全模型绝大多数组件仅挂 `1` 个 Clip Base（如眼白、衣服 `Mask`），仅 `V22_前倾景深暗影` 合并使用 `14` 个下肢裁剪区并压低至 `25 v / 32 t` 极简网格，确保在普通笔记本或 VTube Studio 中稳定跑满 60fps。

---

<!-- WARP_DOSSIER_V36_2_START -->

## 五、VTS / ARKit 输入通道 → 活跃变形器实测路由全表

> 跨模型迁移面捕配置（`.vtube.json`）时，最怕「参数名对了，但不知道这个 VTS 滑条究竟扯动了模型里哪些 Warp，以及新角色眼型/头身比变了该调哪一项」。下表直接从 `star_neko_v36_2_warp_atlas.json` 汇总每个核心面捕/身捕参数所直接绑定的全部活跃变形器：

| VTS / Live2D 核心输入参数 | 驱动的活跃变形器总数 | 核心主控 Rotation / Warp 节点（前 8 项） | 跨模型迁移灵敏度缩放建议 |
|---|---:|---|---|
| `ParamAngleX` | 76 | `Warp17`, `Warp24`, `Warp25`, `Warp26`, `Warp27`, `Warp30`, `Warp33`, `Warp34` 等共 76 个 | 范围保持 `[-30, 30]`；窄脸/长鼻角色在 VTS 中把输入范围收紧到 `[-25, 25]` 防止侧面过扁 |
| `ParamAngleY` | 72 | `Warp17`, `Warp24`, `Warp25`, `Warp26`, `Warp27`, `Warp30`, `Warp33`, `Warp34` 等共 72 个 | 范围保持 `[-30, 30]`；低头幅值若易遮眼，VTS 输入下限调为 `-22` |
| `ParamAngleZ` | 4 | `D_Head_Z`, `Warp70`, `Warp72`, `D_V23_Neck_Bone` | 范围保持 `[-30, 30]`；Q 版角色可把 VTS 输出上限微放至 `1.15×` 增强歪头萌感 |
| `ParamBodyAngleZ` | 1 | `Warp72` | 保持标准归一化区间，按新角色表情幅度在 VTS 调节 In/Out 端点 |
| `ParamBodyLean` | 41 | `D_Pelvis_Move`, `Warp12`, `Warp17`, `D_Arm_L_Shoulder`, `D_Arm_L_Elbow`, `D_Arm_L_Wrist`, `D_Arm_R_Shoulder`, `D_Arm_R_Elbow` 等共 41 个 | 驱动全身前倾放大/后仰缩小透视网（53+ 节点）；摄像头距离较近的主播把 VTS 触发阈值调高防误触 |
| `ParamBrowLY` | 1 | `Warp28` | 保持标准归一化区间，按新角色表情幅度在 VTS 调节 In/Out 端点 |
| `ParamBrowRY` | 1 | `Warp31` | 保持标准归一化区间，按新角色表情幅度在 VTS 调节 In/Out 端点 |
| `ParamChestX` | 41 | `D_Arm_L_Shoulder`, `D_Arm_R_Shoulder`, `D_V22_Torso_Yaw`, `D_V28_Collar_Front`, `D_V28_Collar_Back`, `D_V28_Bodice_L`, `D_V28_Bodice_R`, `D_V28_Pendant` 等共 41 个 | 驱动躯干/上衣/双肩/宽袖扭转；宽肩男性在 VTS 降低输入增益至 `0.85×` 更显沉稳 |
| `ParamChestY` | 30 | `D_Torso_Z`, `D_Arm_L_Elbow`, `D_Arm_L_Wrist`, `D_Arm_R_Elbow`, `D_Arm_R_Wrist`, `Warp70`, `D_V22_Torso_Yaw`, `D_V28_Collar_Front` 等共 30 个 | 驱动俯仰与双臂抬落；半身立绘可适度放大 `1.15×` 增强上半身活力 |
| `ParamChestZ` | 26 | `D_Torso_Z`, `Warp12`, `D_Arm_L_Shoulder`, `D_Arm_L_Elbow`, `D_Arm_L_Wrist`, `D_Arm_R_Shoulder`, `D_Arm_R_Elbow`, `D_Arm_R_Wrist` 等共 26 个 | 驱动 `D_Torso_Z` 侧弯、`D_V23_Neck_Bone` 反稳头与双臂反垂；Q 版降增益至 `0.8×` |
| `ParamEyeBallX` | 2 | `Warp29`, `Warp32` | 仅驱动 `Warp32/29 (D_Iris)` 与 `D_Lash_EyeX`；横长眼型把 VTS 输出灵敏度增至 `1.2×` |
| `ParamEyeBallY` | 2 | `Warp29`, `Warp32` | 竖高大眼保持 `1.0×`；狭长眼把输出压至 `0.7×` 防瞳孔钻进上眼皮 |
| `ParamEyeLOpen` | 3 | `D_Lash_VR_EyeX`, `D_Brow_VR_Blink`, `D_Ear_R_Blink` | **注意左右镜像**：驱动屏幕右侧 `VR` 眼 + `D_Ear_R_Blink`；眯眯眼/丹凤眼在 VTS 调高睁眼阈值 `0.25→0.95` |
| `ParamEyeROpen` | 3 | `D_Lash_VL_EyeX`, `D_Brow_VL_Blink`, `D_Ear_L_Blink` | **注意左右镜像**：驱动屏幕左侧 `VL` 眼 + `D_Ear_L_Blink`；大眼角色可保留 `1.3` 惊喜瞪眼区间 |
| `ParamPelvisX` | 47 | `D_Tail_Base`, `Warp3`, `D_V22_Torso_Yaw`, `D_V25_ShortsFront_3D`, `D_V26_Buttock_L_3D`, `D_V26_Buttock_R_3D`, `D_V25_Leg_L_Inner`, `D_V25_Leg_R_Inner` 等共 47 个 | 驱动全套下装/裙摆/短裤/双腿内层转向；裤装模型同样完整生效 |
| `ParamPelvisY` | 29 | `D_Pelvis_Move`, `D_Tail_Base`, `D_V25_Leg_L_Outer`, `D_V25_Leg_R_Outer`, `D_V28_Petticoat_Back`, `D_V28_Coattail_L`, `D_V28_Coattail_R`, `D_V33_Skirt_StarC` 等共 29 个 | 驱动 `D_Pelvis_Move` 下蹲与 `D_V25_Leg_Outer` 0.000px 锚地屈膝；半身模型可关闭或降至 `0.3×` |
| `ParamPelvisZ` | 30 | `D_Pelvis_Move`, `D_Tail_Base`, `Warp3`, `D_V25_Leg_L_Outer`, `D_V25_Leg_R_Outer`, `D_V28_Petticoat_Back`, `D_V28_Coattail_L`, `D_V28_Coattail_R` 等共 30 个 | 驱动骨盆横移倾斜与双腿重心配平；与 `ParamChestZ` 在 VTS 中呈反向/同向混合权重 |

---

## 六、VTS / VBridger 跨模型迁移校准四步法

### 1. 复刻 `.vtube.json` 的最小改动原则
直接拷贝 [`examples/manifests/star_neko_v36_2_vts_mapping.json`](../examples/manifests/star_neko_v36_2_vts_mapping.json) 中的 33 通道映射表到新模型目录，仅修改以下 4 处即可 5 分钟完成高质量开播调校：
1. **核对左右眼镜像（头号坑点）**：确认新模型里 `ParamEyeLOpen` 闭的是**屏幕右侧眼（角色左眼 `VR`）**，`ParamEyeROpen` 闭的是**屏幕左侧眼（角色右眼 `VL`）**；若画师/绑定师按相反习惯命名，直接在 VTS 里对调两条映射的 `OutputLive2D` 即可，切勿返工重绑 `.cmo3`！
2. **三档眼型张合校准（`FaceEyeOpenLeft/Right`）**：
   - 大眼二次元：`Input [0.15, 0.90] → Output [0.0, 1.3]`（支持瞪大眼惊喜）；
   - 正常/狭长眼：`Input [0.22, 0.85] → Output [0.0, 1.0]`（防睁大眼穿出眉弓）；
   - 眯眯眼角色：`Input [0.10, 0.95] → Output [0.0, 0.75]`。
3. **跨身高/头身比的身体通道阻尼适配**：
   - 站姿全身模型（6~7.5 头身）：`FacePositionX/Y/Z` 映射至 `ParamPelvisZ/Y` 与 `ParamBodyLean` 的平滑值 `Smoothing` 保持 `0.15 ~ 0.25`，避免摄像头抖动带动全身抽搐；
   - 半身/大头直播视图：将 `ParamPelvisY` 输出上限收窄至 `[-3, +3]`、`ParamBodyLean` 收窄至 `[-6, +6]`，把表现力集中在头九轴 + 胸腔 `ParamChestX/Y/Z`。
4. **物理联动自检**：在 VTS 内连续做「快速左右摇头 → 点头 → 侧身」3 组动作，观察 `ParamHair*`、`ParamSkirt*`、`Param*Sleeve*` 的二次滞后是否在 `0.8~1.5s` 内平稳收敛；若出现高频发抖，优先调大 VTS 参数平滑（`Smoothing +0.05`）而非砍模型物理幅度。
