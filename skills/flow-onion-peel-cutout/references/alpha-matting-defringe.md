# 拆图后纯色底转透明 PNG 无损算法与 400% 显微质检手册

拆图得到纯色底图后，直接用魔棒或简单阈值抠图必然出现**白边（White Halo）、绿边（Green Spill）、半透明高光被误抠、或者 GPU 渲染时出现黑/绿描边渗漏**。本手册给出 5 套经过 400% 放大验证的物理级去底算法。

---

## 1. 底色选型与算法对照

| 底色 | `alpha_matte_tool.py --bg` | 适用素材 | 核心原理 |
|---|---|---|---|
| `#00FF00` 绿幕 | `green` | 服装、白色蕾丝、牙齿、浅肤色 | `g_exc = g - max(r, b)` 渐变 Alpha + 绿幕反解去溢色 + 青蓝高光保护 |
| `#FFFFFF` 白底 | `white` | 头发、睫毛、瞳孔、深色线稿 | 四边泛洪 + 暗线周界判别器清发缝孔 + 局部色反解 `C_obs = α·C_fg + (1-α)·255` |
| `#000000` 黑底 | `black` | 眼部高光、月牙反光、魔法发光层 | 最大通道亮度提 Alpha + 除 Alpha 恢复纯高亮前景色 |
| `#FF00FF` 洋红 | `magenta` | 含绿色/青绿色服装或饰品 | `m_exc = min(r, b) - g` 对称去洋红溢色 |
| 黑底 + 白底双图 | `dual` | 半透明薄纱、烟雾、半透蕾丝 | 双底颜色差闭式精确求解：`α = 1 - \|\|C_W - C_B\|\| / (255·√3)` |

---

## 2. 核心算法数学细节与工程陷阱

### 2.1 绿幕 `#00FF00` 解混（`green`）
1. **绿色超额量**：`rb_max = max(R, B)`，`g_exc = G - rb_max`。纯绿幕为 `+255`，深蓝/紫/金/白织物 `<= 0`。
2. **双阈值平滑 Alpha**：
   - `g_exc <= 16` → `α = 1.0`（实色内部无损）
   - `16 < g_exc < 95` → 线性/Smoothstep 过渡 `α = clip(1 - (g_exc - 20) / 72, 0, 1)`
   - `G > 180 & g_exc > 95` → `α = 0.0`（确定背景）
3. **孤立噪点剔除**：连通域面积 `< 35px` 直接清零。
4. **反解与青蓝保护（关键！）**：
   - 在半透明边缘区（`0.01 < α < 0.995`），设 `safe_a = max(α, 0.08)`，按 `C_obs = α·C_fg + (1-α)·(0,255,0)` 反解：
     - `R_fg = clip(R / safe_a, 0, 255)`
     - `B_fg = clip(B / safe_a, 0, 255)`
     - `G_unmix = (G - (1 - α) * 255) / safe_a`
   - **青蓝水晶保护**：很多二次元角色有青蓝水晶或高光（`B > 140`），不可粗暴把 `G` 压成 `max(R,B)`。应设置上限 `g_cap = rb_max + 22`（当 `B > 140`）否则 `rb_max + 4`，最终 `G_fg = clip(min(G_unmix, g_cap), 0, 255)`。

### 2.2 白底 `#FFFFFF` 物理局部解混（`white`）
白底是头发/线稿拆图最容易翻车的地方，必须分 4 步走：

1. **四边泛洪主背景**：以 `cmin >= 236 & (cmax - cmin) <= 20` 标记候选白像素，仅保留与图像四条边框连通的组件作为初始 `bg_mask`。
2. **封闭发缝白孔 vs 头发高光判别器（`--punch-holes`）**：
   - 被卷发叉包围的封闭白三角与头发内部白色高光像素数值相同，必须靠**周界上下文**区分：
   - 对每个面积 `>= 4px` 的封闭中性白连通域（`cmin >= 232 & chroma <= 18`），取其外扩 `2~4px` 的环带 `perim`：
     - 统计环带中暗线像素比例 `dark_frac`（`lum < 145` 或已是背景）与平均亮度 `perim_lum`。
     - **背景孔特征**：被深色线稿紧紧夹住 → `dark_frac >= 0.35` 或 `perim_lum < 155` → **纳入 `bg_mask` 并沿浅灰抗锯齿边缘传播 `2px`**。
     - **真实高光特征**：被亮蓝/粉紫色发丝包裹 → `dark_frac ≈ 0`，`perim_lum > 175` → **100% 保护不抠**。
   - **V 角夹缝清理**：再扫一遍面积 `1~140px` 的夹缝灰白像素（`cmin >= 208 & chroma <= 34`），若 `1px` 邻域内 `dark_or_bg` 占比 `>= 0.65`，一并吸纳进背景。
   - *注意*：抠白色衣服、眼白等自身就是纯白的部件时，务必传入 `--no-punch-holes`。
3. **物理局部色反解（`_physics_defringe_white`）**：
   - 将 `bg_mask` 外扩 `band_px = 4` 得到边缘带 `edge_band`；将前景内缩 `2px` 得到可信实色参考 `solid_ref`。
   - 用 `distance_transform_edt` 为每个边缘像素找到最近的真实线稿/发色 `C_fg`。
   - 求解 `C_obs = α·C_fg + (1-α)·255` 在方向 `v_fg = 255 - C_fg` 上的投影与模长比，取保守小值得到真实覆盖率 `α_final`；**并且仅对 `obs_lum > fg_lum + 6` 的像素降 Alpha，100% 保护深色线稿不掉色**。
   - 恢复直色：`unmixed = (C_obs - (1 - α) * 255) / max(α, 0.28)`，并与局部实色 `C_fg` 加权混合，彻底消灭深色背景下的 `1~2px` 灰白镶边。

### 2.3 黑底 `#000000` 提亮抠图（`black`）
- 适用于眼部星光高光、发光特效：
  - `mx = max(R, G, B)`，`α = clip((mx - noise_floor) / (255 - noise_floor), 0, 1)`（`noise_floor` 默认 `16`，滤除 JPEG 暗部噪点）。
  - 去预乘恢复纯色：`C_fg = clip(RGB / max(α, 1e-3), 0, 255)`，`α < 0.015` 清零。

### 2.4 洋红底 `#FF00FF`（`magenta`）
- `m_exc = min(R, B) - G`；背景 `#FF00FF` 为 `+255`。
- 对边缘半透明像素反解 `R_fg = (R - (1-α)*255)/safe_a`、`B_fg = (B - (1-α)*255)/safe_a`、`G_fg = G / safe_a`，并把过溢的 `R/B` 适度回压向 `G`。

### 2.5 黑白双底精确差分（`dual`）
当素材存在大面积半透明薄纱时，让 Flow 基于同一参考分别在纯白底（`C_W`）和纯黑底（`C_B`）出图并对齐后：
- 理论关系：`C_W = α·C_fg + (1 - α)·255`，`C_B = α·C_fg`。
- 两式相减得：`α = clip(1.0 - ||C_W - C_B||_2 / (255.0 * √3), 0, 1)`。
- 再由 `C_fg = clip(C_B / max(α, 1e-3), 0, 255)` 精确求得真实前景色（当 `α` 很小时向近邻实色平滑兜底）。

---

## 3. 生死线后处理：预乘缩放 + 4px RGB Bleed

### 3.1 为什么普通 `Image.resize(..., LANCZOS)` 会炸出黑边/绿边？
如果直接对 Straight-Alpha PNG 做 LANCZOS 缩放，透明像素里的 `(0,0,0)` 或 `(0,255,0)` 会参与卷积，在半透明边缘榨出一圈黑环或绿环！
**正确做法（`unpad_flow_to_src_space`）**：
1. 先把 RGB 乘以 `α` 转为 **Premultiplied RGB**；
2. 4 个通道分别用 `LANCZOS` 缩放至目标尺寸；
3. 再除以缩放后的 `α_res`（`α_res > 0.02`）恢复 Straight RGB；
4. 立即做 **RGB Bleed** 填充透明区。

### 3.2 4px 外扩 RGB Bleed（防 OpenGL / Live2D / Unity Mipmap 渗边）
渲染引擎在做双线性插值和多级 Mipmap 采样时，会把 `alpha = 0` 像素的 RGB 混进可见边缘。
```python
opaque = rgba[..., 3] > 20
rgba[~opaque, :3] = 0
_, idx = ndimage.distance_transform_edt(~opaque, return_indices=True)
rim = ndimage.binary_dilation(opaque, iterations=4) & (~opaque)
rgba[rim, :3] = rgba[idx[0][rim], idx[1][rim], :3]
```
这样无论纹理在图集里被怎么缩放旋转，边缘永远采样到正确的前景颜色。

---

## 4. 400% 暗底显微质检与定量门禁

每次批处理完，用 `alpha_matte_tool.py --audit-png qc_400pct.png` 做两项硬验收：
1. **定量像素审计**：
   - `white_res`：`alpha > 30` 且 `min(R,G,B) >= 235` 且 `chroma <= 18` 的残留中性白像素数 → 发丝/暗衣目标 **`0`**（若非高光，需收紧 `white_thresh` 或启用 `--punch-holes`）。
   - `rim_pale`：外圈 `2px` 内 `min(R,G,B) >= 205` 且 `chroma <= 22` 的灰白边像素数 → 目标尽量接近 `0`。
   - `green_spill`：外圈 `2px` 内 `G - max(R,B) > 25` 的残留绿边像素数 → 目标 **`0`**。
2. **400% 显微目检**：将裁出的关键边缘区以 `NEAREST` 最近邻插值放大 `400%` 贴在深灰蓝背景 `(20, 24, 36)` 上肉眼确认：无白毛刺、无绿光晕、无发缝白三角、发尖平滑闭合。

---

## 配套参考图与工程文件

- **参考图**：[白底发丝 400% 暗底显微前后对比](../assets/18_matting_400pct_before_after.png)
- **工程脚本**：[64 层发丝重抠与 400% 审计脚本](../examples/pipelines/starneko_rematte_all64_audit.py)
- **开箱即用样本**：[绿幕裙片](../examples/sample_inputs/sample_green_peel_2k.png) | [白底发丝](../examples/sample_inputs/sample_white_hair_sheet.png) | [黑底眼高光](../examples/sample_inputs/sample_black_eye_highlight.png) | [绿底牙齿猫牙](../examples/sample_inputs/sample_green_teeth_fangs.png)（运行命令见 [examples/README.md](../examples/README.md)）
