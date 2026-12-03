# 高分辨率“剥洋葱法（Onion-Peeling）”拆图总纲

本文件是剥洋葱拆图法的 **总控指南**（双轨架构、三视图原则、等比底板打包与逆映射、通用 Prompt 锁死头与亚像素配准）。四大领域的具体逐层拆解步骤、槽位表与避坑细则见各专题手册：

- **头发 60+ 层拆解（结合三视图）**：[hair-64layer-peeling.md](./hair-64layer-peeling.md)
- **服装精细拆解 + 3D 卷绕套件**：[garment-3d-peeling.md](./garment-3d-peeling.md)
- **素体躯干、颈柱、腋窝肩窝与四肢**：[body-anatomy-peeling.md](./body-anatomy-peeling.md)
- **面部、3D 猫耳、10 层果冻眼与 10 层嘴**：[face-head-peeling.md](./face-head-peeling.md)

---

## 1. 为什么严禁直接几何硬切？

直接用套索/矩形切图（几何硬切）在 Live2D 中存在三大致命缺陷：
1. **运动必穿帮**：前发掀起时后面是空的或平切色块；裙腰一扭，腰封下方的裙褶是断的；抬手时腋窝直接漏出后发。
2. **投影焊死在底图上**：项链、腰封、刘海投在皮肤或底布上的阴影如果留在底图，人物一动就会出现“阴影原地不动”的穿帮。
3. **锯齿与描边残缺**：被遮挡的发丝或衣边没有闭合描边，无法独立变形。

**剥洋葱法的本质**：从外到内逐层剥离，每一次剥掉外层遮挡物的同时，**让 Flow 完整手绘补全下层被遮挡部分的轮廓、发根收尖、纹理走向和闭合描边，同时擦除烘焙投影**。

---

## 2. 双轨协同架构（Dual-Track Pipeline）

| 轨道 | 画幅与底色 | 核心作用 | 适用阶段 |
|---|---|---|---|
| **Track 1（原位逐层剥离链）** | `9:16` / `1:1`（`#FFFFFF`） | 保持全图 1:1 坐标绝对不动，从外到内脱衣/去发，暴露纯净底层（素体、衬裙、后发、素脸） | `F0→F4` 素体、`H0→H4` 面部、`P_F1→P_F3` 后发 |
| **Track 2（局部孤立 / 绿幕单件剥离）** | `1:1` / `9:16`（按材质选白/绿/黑） | 把互不粘连的零件、单束发丝、单件衣服居中放大到 `2K`，实现最高像素密度与 0 策略误杀 | 64 层发丝微表、13 步绿幕拆衣、3D 卷绕延展、10 层眼嘴 |

---

## 3. 三视图（正 / 侧 / 背）的两种正确用法

1. **大面积重建背面/被遮挡根部时 → 双图输入（Dual-Ref）**：
   - Image 1 放正面 `9:16`/`1:1` 参考图（锁死像素坐标），Image 2 放侧面或背面三视图（提供解剖长度、根部归属、侧视厚度参考）。
2. **拆单束微表或局部部件时 → 单图输入 + 方位词转译**：
   - 切忌把三视图整图一起喂给微表生成（容易造成构图漂移或把背影画进正面）。应先由工程师根据三视图确定 Z 轴层次与起点位置，再用英文方位词精确写入单图 Prompt。

---

## 4. 等比纯色底板打包与 `plates_manifest.json` 坐标闭环

不要把任意长宽比的截图直接喂给 Flow，否则 Flow 会自动裁切或缩放导致坐标漂移。使用 [flow_bridge_runner.py](../scripts/flow_bridge_runner.py) 的 `prep-plate` 子命令：

1. **紧致裁切与留白**：找 `alpha > 12` 的包围盒 `[bx0, by0, bx1, by1]`（宽 `cw × ch`），按留白率 `pad_frac`（常规 `0.07~0.10`，3D 卷绕 `0.38~0.52`）计算标准底板：
   - **`1:1`**：`side = max(ceil(cw*(1+2*hp)), ceil(ch*(1+2*vp)), 1024)`，缩放至 `1024×1024` 送入 Flow（2K 输出 `2048×2048`）。
   - **`9:16`**：`ph = ceil(max(ch*(1+2*vp), cw*(1+2*hp)*16/9))`，`pw = round(ph*9/16)`，缩放至 `1152×2048` 送入 Flow（2K 输出 `~1536×2730`）。
2. **抗绿边合成**：`alpha > 0.55*255` 实心保留原 RGB，外圈 1px 抗锯齿混合纯底色；`<120px` 微小针孔用 `binary_fill_holes` 提前补实。
3. **逆映射公式**：生成后用 [alpha_matte_tool.py](../scripts/alpha_matte_tool.py)（`--plate-manifest ... --plate-key ...`）做 **预乘 LANCZOS 缩放** 回到 `pw × ph`，再按 `dx_map = bx0 - ox, dy_map = by0 - oy` 精确嵌回原图网格。

---

## 5. 通用 Prompt 锁死头与亚像素配准

### 5.1 英文 `LOCK_11` 标准锁死头（Flow 对英文遵循度最高）

```text
CRITICAL 1:1 PIXEL REGISTRATION LOCK: Keep the EXACT pixel coordinates, silhouette, angle, scale,
proportions, width, height, and framing of this isolated 2D anime game-asset sprite 100% IDENTICAL
(ZERO zoom, ZERO crop, ZERO shift, ZERO re-centering, ZERO rotation).
Keep the entire background PURE FLAT SOLID #00FF00 CHROMA GREEN (或 #FFFFFF WHITE / #000000 BLACK).
Match the exact Japanese anime cel-shading style, crisp thin dark outlines, colors, and highlights of the input image.
```

### 5.2 亚像素配准与缩放出偏自愈
Flow 2K 偶发 `3%~10%` 缩放漂移或 `2~15px` 平移：
- **中心核高度锁**：仅取水平中心 `45%` 区域测量参考高度比 `sc = ref_h / flw_h`（防止两侧翘起的弧形翼边干扰），偏离 `>3%` 时按质心缩放重居中。
- **粗到精搜索**：在 `[-48..+48]px` 内以步长 `3px` 粗搜灰度/Sobel 边缘相关性，再在 `±3px` 逐像素精搜对齐（内置在 `alpha_matte_tool.py --align-ref` 中）。

---

## 配套参考图与工程文件

- **参考图**：[三视图协同基准](../assets/01_three_view_turnaround.png) | [Track 1 脱衣链](../assets/02_track1_onion_peel_chain.png) | [Track 2 不粘连编组](../assets/03_track2_nonadjacent_groups.png)（详见 [reference-gallery.md](./reference-gallery.md)）
- **工程文件**：[V36.2 最新全身完整 PSD](../examples/DOWNLOAD_ASSETS.md) | [V36.2 绑定工程 .cmo3](../examples/DOWNLOAD_ASSETS.md) | [V36.2 导出成品包](../examples/DOWNLOAD_ASSETS.md) | [双轨生成日志 JSON](../examples/manifests/fullbody_dualtrack_gen_log.json) | [服装绿幕底板清单](../examples/manifests/garment_v33_plates_manifest.json)
