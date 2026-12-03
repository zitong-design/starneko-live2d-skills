# 星猫（StarNeko V29–V36.2）24 张 Cubism 实拍质检与 3D 降维图鉴

本图鉴收录 `24` 张源自真实星猫绑定工程的显微与多角度实拍质检图（位于 [../assets/](../assets/)），与各子技能专篇一一对应。

---

## 一、Cubism 接入、多图集与贴图精度（对应总纲）

1. **[01_cubism_6x4k_atlases.png](../assets/01_cubism_6x4k_atlases.png)** — `6×4096` 多纹理图集导出分布，对应 [00-cubism-bridge-and-3d-reduction.md](./00-cubism-bridge-and-3d-reduction.md)
2. **[02_hd_texture_12x_compare.png](../assets/02_hd_texture_12x_compare.png)** — 12× 放大下贴图升级前后对比，验证高分辨率图集无像素模糊

---

## 二、头部九轴与面部表情（对应子技能 1 & 2）

3. **[03_head_9axis_catears_3d.png](../assets/03_head_9axis_catears_3d.png)** — 头部九轴极限转角与双猫耳 3D 视差，对应 [01-head-9axis-rigging.md](./01-head-9axis-rigging.md)
4. **[04_head_3d_shading_closeup.png](../assets/04_head_3d_shading_closeup.png)** — 头部旋转体积光影特写，对应 [01-head-9axis-rigging.md](./01-head-9axis-rigging.md)
5. **[05_neck_turn_defringe_4x.png](../assets/05_neck_turn_defringe_4x.png)** — 4× 转头时颈部枢轴与零漏边验收，对应 [01-head-9axis-rigging.md](./01-head-9axis-rigging.md)
6. **[06_mouth_open_close_4x.png](../assets/06_mouth_open_close_4x.png)** — 4× 嘴巴闭嘴起跳微距（零黑缝穿帮），对应 [02-facial-expressions-rigging.md](./02-facial-expressions-rigging.md)
7. **[07_vbridger_arkit_expressions.png](../assets/07_vbridger_arkit_expressions.png)** — VBridger ARKit 鼓脸/吐舌/委屈微表情实测，对应 [02-facial-expressions-rigging.md](./02-facial-expressions-rigging.md) 与 [13-face-body-mocap-vts.md](./13-face-body-mocap-vts.md)

---

## 三、前发、侧发与后发/后脑勺防穿帮（对应子技能 3 / 4 / 5）

8. **[08_fronthair_pitch_3d.png](../assets/08_fronthair_pitch_3d.png)** — 抬头/低头前发贴额俯仰修补，对应 [03-front-hair-rigging.md](./03-front-hair-rigging.md)
9. **[09_fronthair_silky_physics.png](../assets/09_fronthair_silky_physics.png)** — 前发三段丝滑波浪与呆毛物理，对应 [03-front-hair-rigging.md](./03-front-hair-rigging.md) 与 [12-physics-system.md](./12-physics-system.md)
10. **[10_hair_ornament_live_4x.png](../assets/10_hair_ornament_live_4x.png)** — 4× 星钻发饰实时联动与零漏色，对应 [03-front-hair-rigging.md](./03-front-hair-rigging.md)
11. **[11_sidehair_neck_hinged_4x.png](../assets/11_sidehair_neck_hinged_4x.png)** — 4× 侧发耳后防穿帮与颈柱铰接，对应 [04-side-hair-antigap.md](./04-side-hair-antigap.md)
12. **[12_backhair_cranium_9axis.png](../assets/12_backhair_cranium_9axis.png)** — 后脑勺 3 层滚动球体与后发九轴视差，对应 [05-back-hair-occiput-antigap.md](./05-back-hair-occiput-antigap.md)
13. **[13_backhair_ul_l_dl_sweep.png](../assets/13_backhair_ul_l_dl_sweep.png)** — 后发 `UL/L/DL` 极限扫掠零秃斑验证，对应 [05-back-hair-occiput-antigap.md](./05-back-hair-occiput-antigap.md)

---

## 四、身体三段、腿、双臂与前倾后仰（对应子技能 6 / 7 / 8 / 9）

14. **[14_body_chained_xyz_motion.png](../assets/14_body_chained_xyz_motion.png)** — 胸/腹/胯串联 XYZ 运动与反向顶胯，对应 [06-torso-chest-belly-pelvis-xyz.md](./06-torso-chest-belly-pelvis-xyz.md)
15. **[15_body_underlight_turn.png](../assets/15_body_underlight_turn.png)** — 全身转身与底面反光打光效果，对应 [06-torso-chest-belly-pelvis-xyz.md](./06-torso-chest-belly-pelvis-xyz.md)
16. **[16_legs_3d_front_back_4x.png](../assets/16_legs_3d_front_back_4x.png)** — 4× 双腿 3D 前后透视与自动并腿，对应 [07-legs-rigging.md](./07-legs-rigging.md)
17. **[17_arms_shoulders_swing_4x.png](../assets/17_arms_shoulders_swing_4x.png)** — 4× 双臂与肩窝摆动，对应 [08-arms-shoulders-rigging.md](./08-arms-shoulders-rigging.md)
18. **[18_shoulders_armpits_6x_qc.png](../assets/18_shoulders_armpits_6x_qc.png)** — 6× 显微腋窝补皮与 `32px` 肩窝溶边，对应 [08-arms-shoulders-rigging.md](./08-arms-shoulders-rigging.md)
19. **[19_body_lean_fullbody_3d.png](../assets/19_body_lean_fullbody_3d.png)** — 3D 前倾与后仰全身透视，对应 [09-lean-forward-backward.md](./09-lean-forward-backward.md)
20. **[20_body_lean_closeup_3d.png](../assets/20_body_lean_closeup_3d.png)** — 3D 前倾/后仰梯次放大倍率特写，对应 [09-lean-forward-backward.md](./09-lean-forward-backward.md)

---

## 五、服装卷绕跟随与全身协调总成（对应子技能 10 / 11）

21. **[21_garment_3d_rolling_4x.png](../assets/21_garment_3d_rolling_4x.png)** — 4× 服装 `1.40×` 柱面卷绕与轮廓边线，对应 [10-garment-fit-and-wrap.md](./10-garment-fit-and-wrap.md)
22. **[22_garment_bodice_ribbons_qc.png](../assets/22_garment_bodice_ribbons_qc.png)** — 后腰飘带与双袖解耦验证，对应 [10-garment-fit-and-wrap.md](./10-garment-fit-and-wrap.md) 与 [12-physics-system.md](./12-physics-system.md)
23. **[23_garment_upper_bodice_4x.png](../assets/23_garment_upper_bodice_4x.png)** — 4× 上身胸衣贴合皮肤与立领特写，对应 [10-garment-fit-and-wrap.md](./10-garment-fit-and-wrap.md)
24. **[24_fullbody_master_3d_turn_qc.png](../assets/24_fullbody_master_3d_turn_qc.png)** — 全身协调系统 3D 转身总成验收，对应 [11-fullbody-coordination-system.md](./11-fullbody-coordination-system.md)
