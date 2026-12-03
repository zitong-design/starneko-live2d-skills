# 面部、3D 猫耳、10 层果冻眼与 10 层 AEIOU 嘴巴拆解实战手册

面部是 Live2D 观众注视时间最长的区域，不能直接用全身图的低局部像素硬拆。本手册完整记录 **2K 局部精拆 + 刚性嵌回全身**、**10 层果冻眼**、**10 层圆润 AEIOU 嘴（含肤色羽化嘴皮）** 与 **统一前发投影** 的商业级拆法。

---

## 1. 总策略：2K 头部独立精拆 + 刚性嵌回全身

1. 从全身原图 `F0` 裁出含整头、双耳、呆毛及颈顶的正方形区域（如 `800×800`），放大为 **`2048×2048` `H0_head_master`**，将裁切框精确记录到 `head_poc_meta.json`（`crop_box_in_2160x3840`）。
2. 所有面部、五官拆分全部在这个 `2048×2048`（或单眼/单嘴二次放大的 `1024×1024`）高密画布上完成。
3. 全部完成后通过 `embed_head_stack_onto_canvas` 按统一的缩放与子像素对齐偏移刚性贴回 `2160×3840` 全身画布，保证 **0px 接缝**。

---

## 2. 面部双轨剥离链（`H0 → H1 → H2 → H3 → H4`）

| 步骤 | 目标与操作 | 关键产出用途 |
|---|---|---|
| `H0_head_master` | 2K 清晰原头参考底图 | 全局坐标锚点 + 呆毛/发饰孤立底图 |
| `H1_no_front_hair` | 剥除呆毛、全部前发及额头投影 | 干净额头与眉毛；后续与 `H2` 做像素差精确定位虹膜 |
| `H2_no_irises` | 抹除双瞳孔与虹膜（保留睫毛、眼眶、眼白） | 得到纯净渐变眼白 `Sclera`，且 `‖H1 - H2‖ > 22` 精确定位虹膜区 |
| `H3_blank_face` | 抹除眉、眼、腮红、鼻、嘴得纯蛋壳素脸 | 100% 无五官脸底 + 用 `H2 / H3` 通道比值自动提取原生柔和腮红 `blush_rgba`！ |
| `H4_open_mouth` | 基于 `H3` 或 `H1` 在同坐标生成标准大张嘴 `A` 口型 | 与 `H3` 做差分 `‖H4 - H3‖ > 22` 提取口腔 Mask、舌头、上下牙与开嘴唇线 |

同步配合白底孤立图：`H2_iso_eye_lineart`（独立眉眼线稿）、`H3_iso_face_base`（纯脸廓）、`H0_iso_hairpin_ahoge`（呆毛+发饰，按 `y < 420` 与 `x >= 1150` 一键分离）。

---

## 3. 商业级 10 层果冻眼超微拆法（单眼局部 `4.5×` 精拆）

每只眼睛单独裁出 `224×224` 局部框并放大到 `1024×1024`（异色双眸左右各跑一套），每眼执行 **4 步 Flow（`count=2` 抽卡）+ 程序细分**，共得 **10 层**：

### 3.1 眼部 4 步 Flow 与底色分工

| Flow 步骤 | 底色 | 拆出子层 | 关键 Prompt 约束与后处理技巧 |
|---|---|---|---|
| **E1/E5 `LashAndLid`** | `#FFFFFF` 白底 | `UpperLash_Main`<br>`UpperLash_Wing`<br>`LowerLash`<br>`DoubleEyelid_Shadow` | 1. 要求眼球内部 **100% 挖空为纯 `#FFFFFF` 白**<br>2. 用连通域把离主弧下方 `>85px` 且面积 `<25%` 的细弧自动分离为 `LowerLash`（防眼角粘连）<br>3. 按亮度 `lum < 108` 分离深色睫毛核与暖桃红双眼皮阴影 `DoubleEyelid_Shadow`<br>4. **防半透接缝铁律**：把眼尾翘毛 `UpperLash_Wing` 拆出来时，**底层 `UpperLash_Main` 在重叠的 `22px` 区域内必须保持 100% 不透明，仅顶层 `Wing` 从 `0→1` 羽化**！这样 `α_over + α_under·(1-α_over) = 1.000`，绝不会出现一条半透明透底缝！ |
| **E2/E6 `IrisBase`** | `#FFFFFF` 白底 | `Iris_Base` | 1. 强制抹除睫毛、眼白、**中央瞳孔与全部白色高光**，并**向上补全被上睫毛遮挡的完整椭圆虹膜盘**（转眼球 `EyeBall X/Y` 永不露白）<br>2. **防高亮抠穿**：白底去底后对最大外环做 `binary_fill_holes` 并内缩 `4px` 用原图 RGB 强制填满 `alpha=255` |
| **E3/E7 `PupilStar`** | `#FFFFFF` 白底 | `Iris_Pupil_Star` | 仅孤立中心深色瞳孔核与星环（绑果冻物理 Phase-1） |
| **E4/E8 `HighlightsGlow_Black`** | **`#000000` 纯黑底** | `Highlight_Main`<br>`Highlight_Sub`<br>`Iris_BottomGlow` | 1. 必须用纯黑底生成，再用 `matte_black`（`noise_floor=16`）提 Alpha + 去预乘<br>2. 按连通域质心 Y 划分：上半部最大块 → `Highlight_Main`；下半部扁宽大块（`w > 0.25·ih` 或 `area > 1800`）→ `Iris_BottomGlow`（下虹膜水润月牙反光，Phase-2）；其余小亮斑 → `Highlight_Sub` |
| **程序原生层** | — | `Sclera` (+上睑影)<br>`AegyoSal_Smile` | `Sclera` 由 `H2` 提取并程序叠加柔和淡紫上眼睑 `MULTIPLY` 投影；`AegyoSal_Smile` 在下睫毛下方 `26px` 生成肤色匹配的微笑卧蚕高光/阴影 |

### 3.2 共享仿射锚定锁（`warp_group_to_target_box`）
Flow 局部放大生成的单眼部件偶有几像素尺度微差。将 `UpperLash` 深色睫毛核的 `bbox` 与原画 `F0` 眼眶精准坐标对比算出唯一共享仿射 `(sc_x, sc_y, tx, ty)`，同步应用到该眼全部子层，再按 `2×` 导出纹理，确保 **0.0px 相对漂移**。

---

## 4. 商业级 10 层 AEIOU / VBridger 嘴巴拆法

同样裁取 `H4_open_mouth` 嘴部 `1:1` 局部放大到 `1024×1024`，跑 **4 步 Flow + 程序嘴皮**：

1. **`M1_Mouth_CleanLines`（`#FFFFFF` 白底）**：
   - 仅保留上下开嘴唇线（要求把下唇中心尖锐 V 凹角修成圆润 U 弧），按左右嘴角 Y 连线切分为 **`Mouth_UpperLipLine`** 与 **`Mouth_LowerLipLine`**（连同 `H0` 提取的 `Mouth_ClosedLine` 闭嘴微笑线）。
2. **`M2_Mouth_Cavity`（`#FFFFFF` 白底）**：
   - 圆润卵形深梅红到珊瑚红渐变 **`Mouth_Cavity`**（向外扩充 `28px` 供 `Mouth_Mask` 裁切，张嘴变形永不露白边）+ 精确卵形 **`Mouth_Mask`**。
3. **`M3_Mouth_Tongue`（`#FFFFFF` 白底）**：
   - 圆润饱满的粉桃色 **`Mouth_Tongue`**（底部光滑圆润无 V 缺口）。
4. **`M4_Mouth_TeethFangs_Green`（`#00FF00` 纯绿底！）**：
   - 白色牙齿/猫牙严禁用白底，必须铺 **`#00FF00` 纯绿底** 生成！
   - `matte_green` 去底后按中线上下分离 **`Mouth_LowerTeeth`**，再把上牙左右犬齿位向下凸出的两颗尖牙用水平掩膜平滑切分为 **`Mouth_UpperTeeth`** 与独立的 **`Mouth_CatFangs`**（微笑/张嘴可单独控制猫牙露尖）。
5. **肤色羽化嘴皮遮盖层（`Mouth_UpperLipSkin` & `Mouth_LowerLipSkin`）**：
   - 从无五官素脸 `H3` 直接采样上下唇外围真实肤色，生成高斯羽化遮盖垫片置于唇线与口腔上方，彻底防止闭嘴或发 `U/O` 音时漏出红色口腔边缘。

---

## 5. 3D 三层猫耳与统一前发投影

### 5.1 3D 三层猫耳拆解（`外廓毛壳 + 内耳粉腔 + 独立耳毛`）
- 在头顶双耳正方形区域跑 `E1_ears_no_fluff`（抹去内耳绒毛）与 `E2_ears_fluff_only`（仅留白色/淡紫内耳绒毛）。
- 对 `E1` 用淡粉红颜色判别（`R - B >= 12 & R - G >= 12 & R >= 155`）拆出 **`内耳`**；把原耳抠掉内耳的区域用最近外层紫毛色 EDT 填实（调暗 `0.82×`）形成实心 **`外廓`**。转头 `±45°` 时外廓毛壳与内耳产生视差，呈现真实的立体耳廓厚度。

### 5.2 统一前发投影（Union Shadow Mask Carrier）+ 鼻侧投影
- **痛点**：如果给 12 束前发每束各自配一张半透明 `MULTIPLY` 投影，交叠处会叠加成深两倍的死黑斑。
- **解法**：仅生成 1 张全覆盖平涂淡粉投影 `ArtMesh_Sh_Unified`，把各束前发对应的投影形状（头顶 `y < 430` 淡出防发际线黑斑）做成 `opacity = 0` 的遮罩载体共同裁剪这同一张阴影层，重叠区域自动饱和在 `1.0×` 深度（**零双倍叠黑**）；同步为鼻子程序生成柔和 `nose_shadow` 随 `AngleX` 滑动增强 3D 鼻梁感。

---

## 配套参考图与工程文件

- **参考图**：[单眼与嘴 2K 三底色 Flow 原图](../assets/14_face_2k_tri_backdrop_raw.png) | [30 个面部独立透明部件](../assets/15_face_30parts_extracted.png) | [共享仿射刚性回贴对比](../assets/16_face_2k_recomposite_locked.png) | [头部双轨 2K 精抠对比](../assets/17_head_dualtrack_before_after.png)
- **工程文件**：[V36.2 最新全身完整 PSD](../examples/DOWNLOAD_ASSETS.md) | [面部局部裁切元数据 JSON](../examples/manifests/face_v21_crop_meta.json) | [面部 2K 三底色拆解脚本](../examples/pipelines/starneko_face_2k_split.py)
- **测试图**：[黑底眼部高光样本](../examples/sample_inputs/sample_black_eye_highlight.png) | [绿底牙齿猫牙样本](../examples/sample_inputs/sample_green_teeth_fangs.png)
