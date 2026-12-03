# 星猫（StarNeko）全流程参考图与质检图鉴

本图鉴收录 20 张 100% 原创星猫（StarNeko）实操参考图与显微质检图，覆盖从**三视图基准**、**双轨剥洋葱**、**64 层头发**、**绿幕服装与 1.40× 3D 卷绕**、**素体腋窝/肩窝熔接**、**面部 2K 三底色拆解**到 **400% 暗底去白边前后对比**的完整视觉锚点。

---

## 一、三视图基准与双轨初剥（阶段 1 ~ 阶段 2A）

### 1. 三视图协同参考基准
![三视图协同参考基准](../assets/01_three_view_turnaround.png)
- **文件**：[01_three_view_turnaround.png](../assets/01_three_view_turnaround.png)
- **验收看点**：
  - **Front View**：锁定唯一 `1:1` 像素坐标母版；
  - **Side View**：判定前后发 Z 轴纵深、侧发发根起止高度与侧面轮廓；
  - **Back View**：确认后发三层大波浪分组（组9/组10/组11）及**后腰飘带其实长在后腰蝴蝶结上，与袖子无关**。
- **对应手册**：[onion-peeling-playbook.md](./onion-peeling-playbook.md)

### 2. Track 1 全身剥洋葱脱衣链（`F0 → F4`）
![Track 1 全身剥洋葱脱衣链](../assets/02_track1_onion_peel_chain.png)
- **文件**：[02_track1_onion_peel_chain.png](../assets/02_track1_onion_peel_chain.png)
- **验收看点**：从 `F0` 逐层剥除前发/饰品（`F1`）、外衣（`F2`）、衬裙长袜（`F3`）直至 `F4_clean_doll_base`（保留平涂白抹胸+平涂白底裤，100% 零审核拦截、零坐标漂移）。
- **对应手册**：[onion-peeling-playbook.md](./onion-peeling-playbook.md)、[body-anatomy-peeling.md](./body-anatomy-peeling.md)

### 3. Track 2 不粘连编组孤立（`T2_1 ~ T2_7`）
![Track 2 不粘连编组孤立](../assets/03_track2_nonadjacent_groups.png)
- **文件**：[03_track2_nonadjacent_groups.png](../assets/03_track2_nonadjacent_groups.png)
- **验收看点**：同张画布只放物理互不接触的部件（如猫耳+项圈+腿环+鞋、胸衣+袜、袖+裙、衬裙、燕尾+飘带、后发+猫尾），彻底避免相邻部件粘连成同一连通域。
- **对应手册**：[onion-peeling-playbook.md](./onion-peeling-playbook.md)

---

## 二、头发 64 层拆解实景（阶段 2B）

### 4. 后发 3 级剥离分区图（`F0 → P_F1 → P_F2 → P_F3`）
![后发 3 级剥离分区图](../assets/04_hair64_peel_zones.png)
- **文件**：[04_hair64_peel_zones.png](../assets/04_hair64_peel_zones.png)
- **验收看点**：清晰展示最外侧自由卷（组9）、中段腰际波浪（组10）与最深层脊柱帘（组11，`B301..B304`）是如何通过逐级剥离露出下层完整发束的。
- **对应手册**：[hair-64layer-peeling.md](./hair-64layer-peeling.md)

### 5. 头发 64 层透明通道总览图鉴（`F01..F12` / `M101..M210` / `B101..B403`）
![头发 64 层透明通道总览图鉴](../assets/05_hair64_all_layers_atlas.png)
- **文件**：[05_hair64_all_layers_atlas.png](../assets/05_hair64_all_layers_atlas.png)
- **验收看点**：12 束前发 + 23 束中侧发 + 26 束后发 + 3 层 3D 后脑勺（含 `B402` 滚动发旋纹路与 `B403` 3D 渐变球底）全部为完整手绘收尖发束，无一处平刀切断。
- **对应工程文件**：[star_neko_v36_2_latest.psd](../examples/DOWNLOAD_ASSETS.md)、[star_neko_v36_2_fixed.cmo3](../examples/DOWNLOAD_ASSETS.md)、[starneko_hair64_peel_engine.py](../examples/pipelines/starneko_hair64_peel_engine.py)

### 6. 64 层头发原图对齐与 ±24°/28° 3D 视差压力测试
![64 层头发原图对齐与 3D 视差压力测试](../assets/06_hair64_fullbody_proof.png)
- **文件**：[06_hair64_fullbody_proof.png](../assets/06_hair64_fullbody_proof.png)
- **验收看点**：从左到右依次对比：未切原图 `F0`、64 层叠回光头素体、纯透明合成效果、以及前发 `+24` / 后发 `-28` 极端视差拉扯下**零断根、零空洞**。
- **对应手册**：[hair-64layer-peeling.md](./hair-64layer-peeling.md)

---

## 三、服装绿幕剥离与 1.40× 3D 卷绕（阶段 2C）

### 7. 单件服装 `#00FF00` 绿幕逐层剥离原图
![单件服装绿幕逐层剥离原图](../assets/07_garment_green_peel_raw.png)
- **文件**：[07_garment_green_peel_raw.png](../assets/07_garment_green_peel_raw.png)
- **验收看点**：把胸衣/外裙/衬裙/双袖/飘带单独铺上纯绿幕后，剥除星钻/腰链/蝴蝶结并完整补绘被遮挡的布料与凹面内壁。
- **对应工程文件**：[garment_v33_plates_manifest.json](../examples/manifests/garment_v33_plates_manifest.json)、[starneko_garment_green_peel.py](../examples/pipelines/starneko_garment_green_peel.py)

### 8. 服装核心模块提取总览（胸衣 / 外裙 / 衬裙 / 星钻 / 动态 `MUL` 投影）
![服装核心模块提取总览](../assets/08_garment_layers_core.png)
- **文件**：[08_garment_layers_core.png](../assets/08_garment_layers_core.png)
- **验收看点**：硬件星钻与布料本体彻底解耦，并从原图差分重建独立 `MULTIPLY` 投影（`Sh_CorsetStarOnArch`、`Sh_YokeStarsOnApron` 等）。

### 9. 双袖、飘带、链条与立体体积阴影提取总览
![双袖飘带链条与立体体积阴影提取总览](../assets/09_garment_layers_sleeves_hardware.png)
- **文件**：[09_garment_layers_sleeves_hardware.png](../assets/09_garment_layers_sleeves_hardware.png)
- **验收看点**：双袖拆为白袖口/荷叶边/蓝袖体/肘蝴蝶结/袖口大星钻 5 层；含 `VolSh` 柱面立体阴影与面部阴影。

### 10. `1.40×` 3D 卷绕绿幕生成（腰封 / 外裙 / 衬裙 / 双袖）
![1.40x 3D 卷绕绿幕生成](../assets/10_garment_3d_wrap_lower_raw.png)
- **文件**：[10_garment_3d_wrap_lower_raw.png](../assets/10_garment_3d_wrap_lower_raw.png)
- **验收看点**：左右留 `42~52%` 纯绿幕让 Flow 外绘出真实 3D 侧壁，转头/转身时有真正绕到体侧背面的立体包裹感。
- **对应工程文件**：[starneko_garment_3d_wrap.py](../examples/pipelines/starneko_garment_3d_wrap.py)、[starneko_garment_3d_wrap_extract.py](../examples/pipelines/starneko_garment_3d_wrap_extract.py)

### 11. 上身左右胸衣、立领 3D 卷绕与后腰独立长飘带
![上身胸衣立领 3D 卷绕与后腰长飘带](../assets/11_garment_3d_wrap_upper_ribbons.png)
- **文件**：[11_garment_3d_wrap_upper_ribbons.png](../assets/11_garment_3d_wrap_upper_ribbons.png)
- **验收看点**：单侧胸衣外扩卷绕 + 左右镜像对称；对照背面三视图把后腰飘带彻底脱离袖子并向上补根延展。
- **对应手册**：[garment-3d-peeling.md](./garment-3d-peeling.md)

---

## 四、素体、腋窝补皮、肩部溶边与 V36 成品验收

### 12. V36 腋窝补皮躯干、32px 羽化上臂与不透明防穿帮卷绕贴图
![V36 腋窝补皮与不透明防穿帮卷绕贴图](../assets/12_body_armpit_shoulder_wraps_v36.png)
- **文件**：[12_body_armpit_shoulder_wraps_v36.png](../assets/12_body_armpit_shoulder_wraps_v36.png)
- **验收看点**：`CleanTorso` 在肩峰斜坡之下向腋窝外延 `+52px`（无方形肩耳），`UpperArmL/R` 内上缘 `32px` 平滑溶边，胸衣/腰封外围补满 `alpha=255` 纯色回包。
- **对应手册**：[body-anatomy-peeling.md](./body-anatomy-peeling.md)、[starneko_neck_shoulder_heal.py](../examples/pipelines/starneko_neck_shoulder_heal.py)

### 13. 素体大尺度转身 / 蹲姿 / 反 S 摇摆测试
![素体大尺度转身与反 S 摇摆测试](../assets/13_body_bare_turn_qc.png)
- **文件**：[13_body_bare_turn_qc.png](../assets/13_body_bare_turn_qc.png)
- **验收看点**：无胸骨缝隙、双乳近大远小贴合自然、肘腕球窝关节帽在大角度弯曲下无缝隙。

### 19. 成品 6× 显微验收（举手腋窝 / 下垂肩窝 / 左右转身事业线与肋侧贴合）
![成品 6x 显微验收](../assets/19_final_6x_shoulders_armpits_qc.png)
- **文件**：[19_final_6x_shoulders_armpits_qc.png](../assets/19_final_6x_shoulders_armpits_qc.png)
- **验收看点**：举手时腋窝不露紫发、下垂时肩窝无接缝台阶、左右转身时胸衣紧贴肋骨零浮空且事业线无破洞。

### 20. 成品全身 3D 转身、底部反光打光与后腰飘带解耦验收
![成品全身 3D 转身与后腰飘带解耦验收](../assets/20_final_fullbody_3d_turn_qc.png)
- **文件**：[20_final_fullbody_3d_turn_qc.png](../assets/20_final_fullbody_3d_turn_qc.png)
- **验收看点**：举手 `1.0` 时后腰飘带保持 `0px` 误拉扯，全身 3D 转向呈现立体体积感与宇宙底部反光打光。

---

## 五、面部 2K 三底色拆解、10 层果冻眼与 10 层 AEIOU 嘴

### 14. 单眼与嘴巴 2K 三底色（白/黑/绿）Flow 原图网格
![单眼与嘴巴 2K 三底色 Flow 原图](../assets/14_face_2k_tri_backdrop_raw.png)
- **文件**：[14_face_2k_tri_backdrop_raw.png](../assets/14_face_2k_tri_backdrop_raw.png)
- **验收看点**：睫毛/虹膜/瞳孔/唇线/口腔/舌头用 `#FFFFFF` 白底；眼部高光与月牙底光用 **`#000000` 纯黑底**；白牙与猫牙用 **`#00FF00` 纯绿底**。
- **对应工程文件**：[starneko_face_2k_split.py](../examples/pipelines/starneko_face_2k_split.py)、[face_v21_crop_meta.json](../examples/manifests/face_v21_crop_meta.json)

### 15. 提取后的 30 个面部独立透明部件（含羽化嘴皮与独立猫牙）
![提取后的 30 个面部独立透明部件](../assets/15_face_30parts_extracted.png)
- **文件**：[15_face_30parts_extracted.png](../assets/15_face_30parts_extracted.png)
- **验收看点**：左右异色双眸各 10 层 + 嘴巴 10 层（含 `Mouth_CatFangs` 独立猫牙与 `Mouth_UpperLipSkin / LowerLipSkin` 肤色羽化嘴皮）。

### 16. 共享仿射刚性回贴原眶对比（零错位、零半透缝）
![共享仿射刚性回贴原眶对比](../assets/16_face_2k_recomposite_locked.png)
- **文件**：[16_face_2k_recomposite_locked.png](../assets/16_face_2k_recomposite_locked.png)
- **验收看点**：所有独立子层经共享仿射锁钉回原画框后，与原画叠合误差几乎为零，眼尾与唇角无半透接缝。

### 17. 头部双轨法 2K 精抠 vs 早期差分抠图前后对比
![头部双轨法 2K 精抠前后对比](../assets/17_head_dualtrack_before_after.png)
- **文件**：[17_head_dualtrack_before_after.png](../assets/17_head_dualtrack_before_after.png)
- **验收看点**：右侧 2K 原位白底隔离 + 平滑精抠彻底消灭了左侧早期差分法的同色盲区、毛边与紫发粘连。
- **对应工程文件**：[star_neko_v36_2_latest.psd](../examples/DOWNLOAD_ASSETS.md)、[StarNeko_V36_2.model3.json](../examples/DOWNLOAD_ASSETS.md)

---

## 六、物理去底 400% 暗底显微质检铁证（阶段 3 ~ 阶段 4）

### 18. 白底发丝 400% 深色背景显微质检（修复前 vs 物理局部解混+抠孔+4px RGB Bleed 后）
![白底发丝 400% 暗底显微对比](../assets/18_matting_400pct_before_after.png)
- **文件**：[18_matting_400pct_before_after.png](../assets/18_matting_400pct_before_after.png)
- **验收看点**：
  - **上方修复前**：暗底 `(20, 24, 36)` 下清晰可见整圈白灰毛刺与发丝夹缝中残留的白色封闭三角孔；
  - **下方修复后**：经 `--punch-holes` 封闭孔周界判别 + `2px` 内缩局部色反解 + `4px` RGB Bleed，400% 最近邻放大下实现 **0 像素白边与纯正紫粉渐变边缘**。
- **对应手册**：[alpha-matting-defringe.md](./alpha-matting-defringe.md)、[starneko_rematte_all64_audit.py](../examples/pipelines/starneko_rematte_all64_audit.py)
