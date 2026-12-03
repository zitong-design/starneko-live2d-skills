r"""无损纯色底转透明 PNG 工具（支持绿幕/白底/黑底/洋红/黑白双底差分 + 预乘缩回 + 4px RGB Bleed + 400% 暗底显微质检）。

用法示例:
  # 1) 绿幕去底 + 400% 显微质检
  python alpha_matte_tool.py --input raw.png --output out_rgba.png --bg green --audit-png qc_400.png

  # 2) 白底头发物理局部解混去白边 + 封闭孔清理
  python alpha_matte_tool.py --input hair.png --output hair_rgba.png --bg white --punch-holes --audit-png qc_hair_400.png

  # 3) 黑底高光提取
  python alpha_matte_tool.py --input glow_black.png --output glow_rgba.png --bg black --noise-floor 16

  # 4) 黑+白双底精确差分抠半透明薄纱
  python alpha_matte_tool.py --input veil_white.png --input-black veil_black.png --output veil_rgba.png --bg dual
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage


def bleed_rgb(rgba: np.ndarray, iters: int = 4) -> np.ndarray:
    """将实色边缘 RGB 向外扩渗 iters 像素填充透明区，彻底杜绝 OpenGL/Live2D 双线性采样渗绿边/白边。"""
    out = rgba.copy()
    opaque = out[..., 3] > 20
    out[~opaque, :3] = 0
    if iters > 0 and np.any(opaque) and np.any(~opaque):
        trans_rim = ndimage.binary_dilation(opaque, iterations=iters) & (~opaque)
        if np.any(trans_rim):
            _, inds = ndimage.distance_transform_edt(~opaque, return_indices=True)
            out[trans_rim, :3] = out[inds[0][trans_rim], inds[1][trans_rim], :3]
    return out


def _drop_dust(alpha: np.ndarray, min_area: int) -> np.ndarray:
    if min_area <= 1:
        return alpha
    fg_bin = alpha > 0.25
    lbl, n = ndimage.label(fg_bin)
    if n <= 0:
        return alpha
    szs = ndimage.sum(fg_bin, lbl, range(1, n + 1))
    keep = np.zeros_like(fg_bin)
    for k, sz in enumerate(szs, 1):
        if sz >= min_area:
            keep |= (lbl == k)
    return np.where(keep | (~fg_bin), alpha, 0.0)


def matte_green(im_rgb: Image.Image, min_area: int = 35, bleed: int = 4) -> np.ndarray:
    """#00FF00 绿幕局部解混 + 青蓝水晶保护 + 溢色清除。"""
    arr = np.asarray(im_rgb.convert("RGB"), dtype=np.float32)
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
    rb_max = np.maximum(r, b)
    g_exc = g - rb_max

    is_bg_seed = (g > 180.0) & (g_exc > 95.0)
    alpha = np.clip(1.0 - (g_exc - 20.0) / 72.0, 0.0, 1.0)
    alpha[is_bg_seed] = 0.0
    alpha[g_exc <= 16.0] = 1.0
    alpha = _drop_dust(alpha, min_area)

    edge_zone = (alpha > 0.01) & (alpha < 0.995)
    rgb = arr.copy()
    safe_a = np.maximum(alpha, 0.08)
    rgb[..., 0] = np.where(edge_zone, np.clip(r / safe_a, 0.0, 255.0), r)
    rgb[..., 2] = np.where(edge_zone, np.clip(b / safe_a, 0.0, 255.0), b)
    g_unmix = (g - (1.0 - alpha) * 255.0) / safe_a
    # 保护青蓝反光/水晶（B > 140）不被粗暴压灰
    g_cap = np.where(b > 140.0, rb_max + 22.0, rb_max + 4.0)
    rgb[..., 1] = np.where(edge_zone, np.clip(np.minimum(g_unmix, g_cap), 0.0, 255.0), g)

    out = np.zeros((arr.shape[0], arr.shape[1], 4), dtype=np.uint8)
    out[..., :3] = np.clip(np.round(rgb), 0, 255).astype(np.uint8)
    out[..., 3] = np.clip(np.round(alpha * 255.0), 0, 255).astype(np.uint8)
    out[out[..., 3] < 12, 3] = 0
    return bleed_rgb(out, iters=bleed)


def matte_magenta(im_rgb: Image.Image, min_area: int = 35, bleed: int = 4) -> np.ndarray:
    """#FF00FF 洋红底对称局部解混（适用于含大面积绿色的角色/部件）。"""
    arr = np.asarray(im_rgb.convert("RGB"), dtype=np.float32)
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
    rb_min = np.minimum(r, b)
    m_exc = rb_min - g

    is_bg_seed = (rb_min > 170.0) & (m_exc > 95.0)
    alpha = np.clip(1.0 - (m_exc - 20.0) / 72.0, 0.0, 1.0)
    alpha[is_bg_seed] = 0.0
    alpha[m_exc <= 16.0] = 1.0
    alpha = _drop_dust(alpha, min_area)

    edge_zone = (alpha > 0.01) & (alpha < 0.995)
    rgb = arr.copy()
    safe_a = np.maximum(alpha, 0.08)
    r_unmix = (r - (1.0 - alpha) * 255.0) / safe_a
    b_unmix = (b - (1.0 - alpha) * 255.0) / safe_a
    rgb[..., 1] = np.where(edge_zone, np.clip(g / safe_a, 0.0, 255.0), g)
    rb_cap = np.maximum(g, np.minimum(r, b)) + 6.0
    rgb[..., 0] = np.where(edge_zone, np.clip(np.minimum(r_unmix, rb_cap), 0.0, 255.0), r)
    rgb[..., 2] = np.where(edge_zone, np.clip(np.minimum(b_unmix, rb_cap), 0.0, 255.0), b)

    out = np.zeros((arr.shape[0], arr.shape[1], 4), dtype=np.uint8)
    out[..., :3] = np.clip(np.round(rgb), 0, 255).astype(np.uint8)
    out[..., 3] = np.clip(np.round(alpha * 255.0), 0, 255).astype(np.uint8)
    out[out[..., 3] < 12, 3] = 0
    return bleed_rgb(out, iters=bleed)


def matte_black(im_rgb: Image.Image, noise_floor: float = 16.0, bleed: int = 2) -> np.ndarray:
    """#000000 纯黑底提亮抠图（眼部高光、发光特效 ADD 层）。"""
    rgb = np.asarray(im_rgb.convert("RGB"), dtype=np.float32)
    mx = np.max(rgb, axis=-1)
    a = np.clip((mx - noise_floor) / max(1.0, 255.0 - noise_floor), 0.0, 1.0)
    safe_a = np.maximum(a, 1e-3)
    unp = np.clip(rgb / safe_a[..., None], 0.0, 255.0)
    unp[a < 0.015] = 0.0
    out = np.zeros((rgb.shape[0], rgb.shape[1], 4), dtype=np.uint8)
    out[..., :3] = np.clip(np.round(unp), 0, 255).astype(np.uint8)
    out[..., 3] = np.clip(np.round(a * 255.0), 0, 255).astype(np.uint8)
    out[out[..., 3] < 6, :] = 0
    return bleed_rgb(out, iters=bleed)


def _physics_defringe_white(arr: np.ndarray, bg_core: np.ndarray, band_px: int = 4) -> Tuple[np.ndarray, np.ndarray]:
    fg_core = ~bg_core
    alpha_f = np.where(bg_core, 0.0, 1.0).astype(np.float32)
    out_rgb = arr.copy()

    solid_ref = ndimage.binary_erosion(fg_core, iterations=2)
    if not np.any(solid_ref):
        solid_ref = ndimage.binary_erosion(fg_core, iterations=1)
    if not np.any(solid_ref):
        solid_ref = fg_core
    if not np.any(solid_ref):
        return out_rgb, alpha_f

    edge_band = ndimage.binary_dilation(bg_core, iterations=band_px) & fg_core
    if not np.any(edge_band):
        return out_rgb, alpha_f

    _, inds = ndimage.distance_transform_edt(~solid_ref, return_indices=True)
    c_fg = arr[inds[0][edge_band], inds[1][edge_band]]
    c_obs = arr[edge_band]

    v_fg = 255.0 - c_fg
    v_obs = 255.0 - c_obs
    dist_fg = np.linalg.norm(v_fg, axis=-1)
    dist_obs = np.linalg.norm(v_obs, axis=-1)

    v_fg_norm = np.maximum(dist_fg, 1e-3)
    proj = np.sum(v_obs * v_fg, axis=-1) / (v_fg_norm ** 2)
    mag_ratio = dist_obs / np.maximum(dist_fg, 36.0)

    a_est = np.clip(np.minimum(mag_ratio, np.maximum(proj, 0.0)) * 1.02, 0.0, 1.0)
    is_outer_ring = ndimage.binary_dilation(bg_core, iterations=2) & fg_core
    outer_sub = is_outer_ring[edge_band]
    a_est = np.where(outer_sub & (dist_obs < 30.0) & (dist_fg > 85.0), 0.0, a_est)

    obs_lum = 0.299 * c_obs[:, 0] + 0.587 * c_obs[:, 1] + 0.114 * c_obs[:, 2]
    fg_lum = 0.299 * c_fg[:, 0] + 0.587 * c_fg[:, 1] + 0.114 * c_fg[:, 2]
    lighter_than_fg = obs_lum > (fg_lum + 6.0)
    a_final = np.where(lighter_than_fg, np.minimum(1.0, a_est), 1.0)

    cmin_obs = c_obs.min(axis=-1)
    chroma_obs = c_obs.max(axis=-1) - cmin_obs
    pale_fringe = outer_sub & (cmin_obs >= 205.0) & (chroma_obs <= 24.0)
    a_final = np.where(pale_fringe, np.minimum(a_final, np.clip((242.0 - cmin_obs) / 48.0, 0.0, 1.0)), a_final)

    semi = (a_final > 0.02) & (a_final < 0.995)
    c_out = c_obs.copy()
    if np.any(semi):
        a_s = a_final[semi, None]
        unmixed = np.clip((c_obs[semi] - (1.0 - a_s) * 255.0) / np.maximum(a_s, 0.28), 0.0, 255.0)
        w_fg = np.clip((0.88 - a_s) / 0.62, 0.0, 0.96)
        c_out[semi] = unmixed * (1.0 - w_fg) + c_fg[semi] * w_fg

    alpha_f[edge_band] = a_final
    out_rgb[edge_band] = c_out
    return out_rgb, alpha_f


def matte_white(
    im_rgb: Image.Image,
    white_thresh: int = 236,
    chroma_thresh: int = 20,
    punch_holes: bool = True,
    bleed: int = 4,
) -> np.ndarray:
    """#FFFFFF 纯白底物理级局部色反解抠图（四边泛洪 + 周界暗线判孔保护高光 + 0 白边残余）。"""
    arr = np.asarray(im_rgb.convert("RGB"), dtype=np.float32)
    h, w, _ = arr.shape
    cmax = arr.max(axis=-1)
    cmin = arr.min(axis=-1)
    chroma = cmax - cmin
    is_bg_cand = (cmin >= white_thresh) & (chroma <= chroma_thresh)

    lbl, _ = ndimage.label(is_bg_cand)
    border_labels = set()
    border_labels.update(np.unique(lbl[0, :]).tolist())
    border_labels.update(np.unique(lbl[-1, :]).tolist())
    border_labels.update(np.unique(lbl[:, 0]).tolist())
    border_labels.update(np.unique(lbl[:, -1]).tolist())
    border_labels.discard(0)
    bg_mask = np.isin(lbl, list(border_labels))

    if punch_holes:
        lum_pre = 0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2]
        dark_line_pre = (lum_pre < 145.0) | bg_mask
        neutral_white_seed = (cmin >= 232.0) & (chroma <= 18.0) & (~bg_mask)
        hlbl, hn = ndimage.label(neutral_white_seed)
        if hn > 0:
            counts = np.bincount(hlbl.ravel())
            hobjs = ndimage.find_objects(hlbl)
            valid_ids = []
            for cid in np.nonzero(counts[1:] >= 4)[0] + 1:
                sl = hobjs[cid - 1]
                if sl is None or float(cmin[sl][hlbl[sl] == cid].max()) < 238.0:
                    continue
                ys0, ys1 = max(0, sl[0].start - 4), min(h, sl[0].stop + 4)
                xs0, xs1 = max(0, sl[1].start - 4), min(w, sl[1].stop + 4)
                comp = (hlbl[ys0:ys1, xs0:xs1] == cid)
                perim = ndimage.binary_dilation(comp, iterations=4) & (~ndimage.binary_dilation(comp, iterations=1))
                if not np.any(perim):
                    continue
                dark_frac = float(dark_line_pre[ys0:ys1, xs0:xs1][perim].mean())
                perim_lum = float(lum_pre[ys0:ys1, xs0:xs1][perim].mean())
                if dark_frac >= 0.35 or perim_lum < 155.0:
                    valid_ids.append(int(cid))
            if valid_ids:
                hole_core = np.isin(hlbl, valid_ids)
                pale_pocket_rim = (cmin >= 216.0) & (chroma <= 26.0)
                hole_mask = ndimage.binary_propagation(hole_core, mask=(hole_core | pale_pocket_rim))
                bg_mask = bg_mask | hole_mask

        very_white = (cmin >= 242.0) & (chroma <= 12.0) & (~bg_mask)
        if np.any(very_white):
            near_dark = ndimage.binary_dilation(arr.mean(axis=-1) < 135.0, iterations=3)
            bg_mask = bg_mask | (very_white & near_dark)

        lum = 0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2]
        dark_or_bg = (lum < 128.0) | bg_mask
        pinch_cand = (cmin >= 208.0) & (chroma <= 34.0) & (~bg_mask)
        plbl, pn = ndimage.label(pinch_cand)
        if pn > 0:
            pcounts = np.bincount(plbl.ravel())
            objs = ndimage.find_objects(plbl)
            for pid in np.nonzero((pcounts[1:] >= 1) & (pcounts[1:] <= 140))[0] + 1:
                sl = objs[pid - 1]
                if sl is None:
                    continue
                ys0, ys1 = max(0, sl[0].start - 1), min(h, sl[0].stop + 1)
                xs0, xs1 = max(0, sl[1].start - 1), min(w, sl[1].stop + 1)
                comp = plbl[ys0:ys1, xs0:xs1] == pid
                perim = ndimage.binary_dilation(comp, iterations=1) & (~comp)
                if np.any(perim) and float(dark_or_bg[ys0:ys1, xs0:xs1][perim].mean()) >= 0.65:
                    bg_mask[ys0:ys1, xs0:xs1] |= comp

        near_bg = ndimage.binary_dilation(bg_mask, iterations=2) & (~bg_mask)
        near_dark2 = ndimage.binary_dilation(lum < 120.0, iterations=2)
        bg_mask = bg_mask | (near_bg & near_dark2 & (cmin >= 210.0) & (chroma <= 32.0))

    out_rgb, alpha_f = _physics_defringe_white(arr, bg_mask, band_px=4)
    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    rgba[..., :3] = np.clip(np.round(out_rgb), 0, 255).astype(np.uint8)
    rgba[..., 3] = np.clip(np.round(alpha_f * 255.0), 0, 255).astype(np.uint8)
    rgba[rgba[..., 3] < 14, 3] = 0
    return bleed_rgb(rgba, iters=bleed)


def matte_dual(im_white: Image.Image, im_black: Image.Image, bleed: int = 4) -> np.ndarray:
    """黑白双底精确差分抠图：无损还原半透明薄纱/烟雾/蕾丝。"""
    cw = np.asarray(im_white.convert("RGB"), dtype=np.float32)
    im_b_rs = im_black.convert("RGB").resize(im_white.size, Image.Resampling.LANCZOS)
    cb = np.asarray(im_b_rs, dtype=np.float32)

    diff = np.linalg.norm(cw - cb, axis=-1)
    alpha = np.clip(1.0 - diff / (255.0 * np.sqrt(3.0)), 0.0, 1.0)
    alpha[alpha < 0.02] = 0.0

    safe_a = np.maximum(alpha, 0.04)
    fg = np.clip(cb / safe_a[..., None], 0.0, 255.0)
    out = np.zeros((cw.shape[0], cw.shape[1], 4), dtype=np.uint8)
    out[..., :3] = np.clip(np.round(fg), 0, 255).astype(np.uint8)
    out[..., 3] = np.clip(np.round(alpha * 255.0), 0, 255).astype(np.uint8)
    return bleed_rgb(out, iters=bleed)


def premul_resize_rgba(rgba: np.ndarray, target_w: int, target_h: int, bleed: int = 4) -> np.ndarray:
    """预乘 LANCZOS 缩放，杜绝边缘黑环/绿环。"""
    a_f = rgba[..., 3:4].astype(np.float32) / 255.0
    pm = np.concatenate([rgba[..., :3].astype(np.float32) * a_f, a_f * 255.0], axis=-1)
    chans = []
    for c in range(4):
        ci = Image.fromarray(np.clip(np.round(pm[..., c]), 0, 255).astype(np.uint8), "L")
        chans.append(np.asarray(ci.resize((target_w, target_h), Image.Resampling.LANCZOS), dtype=np.float32))
    a_res = np.clip(chans[3] / 255.0, 0.0, 1.0)
    rgb_res = np.zeros((target_h, target_w, 3), dtype=np.float32)
    nz = a_res > 0.02
    for c in range(3):
        rgb_res[..., c] = np.where(nz, np.clip(chans[c] / np.maximum(a_res, 0.02), 0.0, 255.0), 0.0)
    out = np.zeros((target_h, target_w, 4), dtype=np.uint8)
    out[..., :3] = np.clip(np.round(rgb_res), 0, 255).astype(np.uint8)
    out[..., 3] = np.clip(np.round(a_res * 255.0), 0, 255).astype(np.uint8)
    return bleed_rgb(out, iters=bleed)


def map_back_via_manifest(rgba: np.ndarray, meta: dict, bleed: int = 4) -> np.ndarray:
    """按 plates_manifest.json 逆映射回原画布像素网格。"""
    pw, ph = int(meta["plate_w"]), int(meta["plate_h"])
    ox, oy = int(meta["paste_xy_in_plate"][0]), int(meta["paste_xy_in_plate"][1])
    bx0, by0, _, _ = meta["crop_box_in_src"]
    sw, sh = int(meta["src_w"]), int(meta["src_h"])

    plate_rgba = premul_resize_rgba(rgba, pw, ph, bleed=bleed)
    full = np.zeros((sh, sw, 4), dtype=np.uint8)
    dx_map, dy_map = bx0 - ox, by0 - oy
    fx0, fx1 = max(0, dx_map), min(sw, dx_map + pw)
    fy0, fy1 = max(0, dy_map), min(sh, dy_map + ph)
    px0, px1 = fx0 - dx_map, (fx0 - dx_map) + (fx1 - fx0)
    py0, py1 = fy0 - dy_map, (fy0 - dy_map) + (fy1 - fy0)
    if fx1 > fx0 and fy1 > fy0:
        full[fy0:fy1, fx0:fx1] = plate_rgba[py0:py1, px0:px1]
    return bleed_rgb(full, iters=bleed)


def align_rgba_to_ref(cur_rgba: np.ndarray, ref_rgba: np.ndarray, bleed: int = 4) -> Tuple[np.ndarray, Tuple[int, int]]:
    """对同尺寸 RGBA 图执行 [-48..+48]px 粗到精边缘/灰度配准。"""
    if cur_rgba.shape[:2] != ref_rgba.shape[:2]:
        cur_rgba = premul_resize_rgba(cur_rgba, ref_rgba.shape[1], ref_rgba.shape[0], bleed=bleed)
    h, w = ref_rgba.shape[:2]
    ref_a = (ref_rgba[..., 3] > 80).astype(np.float32)
    cur_a = (cur_rgba[..., 3] > 80).astype(np.float32)
    ry, rx = np.where(ref_a > 0.5)
    if len(rx) < 50:
        return cur_rgba, (0, 0)
    y0, y1, x0, x1 = int(ry.min()), int(ry.max()), int(rx.min()), int(rx.max())

    ref_lum = (0.299 * ref_rgba[..., 0] + 0.587 * ref_rgba[..., 1] + 0.114 * ref_rgba[..., 2]) * ref_a
    cur_lum = (0.299 * cur_rgba[..., 0] + 0.587 * cur_rgba[..., 1] + 0.114 * cur_rgba[..., 2]) * cur_a

    ty0, ty1 = max(50, y0), min(h - 50, y1)
    tx0, tx1 = max(50, x0 + int(0.12 * (x1 - x0))), min(w - 50, x1 - int(0.12 * (x1 - x0)))
    if ty1 <= ty0 + 12 or tx1 <= tx0 + 12:
        return cur_rgba, (0, 0)

    tpl = ref_lum[ty0:ty1:3, tx0:tx1:3]
    tmask = ref_a[ty0:ty1:3, tx0:tx1:3] > 0.5
    best_dx, best_dy, best_score = 0, 0, 1e18
    for dy in range(-48, 49, 3):
        for dx in range(-48, 49, 3):
            patch = cur_lum[ty0 + dy:ty1 + dy:3, tx0 + dx:tx1 + dx:3]
            if patch.shape != tpl.shape:
                continue
            err = float(np.mean(np.abs(patch[tmask] - tpl[tmask])))
            if err < best_score:
                best_score, best_dx, best_dy = err, dx, dy

    bx, by = best_dx, best_dy
    tpl1 = ref_lum[ty0:ty1, tx0:tx1]
    tm1 = ref_a[ty0:ty1, tx0:tx1] > 0.5
    best_score = 1e18
    for dy in range(by - 3, by + 4):
        for dx in range(bx - 3, bx + 4):
            patch = cur_lum[ty0 + dy:ty1 + dy, tx0 + dx:tx1 + dx]
            if patch.shape != tpl1.shape:
                continue
            err = float(np.mean(np.abs(patch[tm1] - tpl1[tm1])))
            if err < best_score:
                best_score, best_dx, best_dy = err, dx, dy

    if best_dx == 0 and best_dy == 0:
        return cur_rgba, (0, 0)
    shifted = np.zeros_like(cur_rgba)
    sy0, sy1 = max(0, best_dy), min(h, h + best_dy)
    sx0, sx1 = max(0, best_dx), min(w, w + best_dx)
    dy0, dx0 = max(0, -best_dy), max(0, -best_dx)
    shifted[dy0:dy0 + (sy1 - sy0), dx0:dx0 + (sx1 - sx0)] = cur_rgba[sy0:sy1, sx0:sx1]
    return bleed_rgb(shifted, iters=bleed), (best_dx, best_dy)


def audit_rgba_metrics(rgba: np.ndarray) -> dict:
    a = rgba[..., 3]
    rgb = rgba[..., :3].astype(np.int16)
    cmin = rgb.min(axis=-1)
    chroma = rgb.max(axis=-1) - cmin
    fg = a > 30
    fg_er = ndimage.binary_erosion(fg, iterations=2)
    rim = fg & (~fg_er)
    white_res = int((fg & (cmin >= 235) & (chroma <= 18)).sum())
    rim_pale = int((rim & (cmin >= 205) & (chroma <= 22)).sum())
    g_exc = rgb[..., 1] - np.maximum(rgb[..., 0], rgb[..., 2])
    green_spill = int((rim & (g_exc > 25)).sum())
    return {
        "fg_px": int(fg.sum()),
        "white_res": white_res,
        "rim_pale": rim_pale,
        "green_spill": green_spill,
    }


def save_400_audit_sheet(items: List[Tuple[str, np.ndarray, dict]], out_png: Path) -> None:
    if not items:
        return
    cols = min(4, len(items))
    rows = (len(items) + cols - 1) // cols
    tw, hdr = 400, 32
    sheet = Image.new("RGB", (cols * (tw + 12) + 12, rows * (tw + hdr + 12) + 12), (18, 22, 30))
    dr = ImageDraw.Draw(sheet)
    for i, (name, rgba, st) in enumerate(items):
        r, c = divmod(i, cols)
        x0, y0 = 12 + c * (tw + 12), 12 + r * (tw + hdr + 12)
        fg_m = rgba[..., 3] > 20
        rim_m = fg_m & (~ndimage.binary_erosion(fg_m, iterations=2))
        ys, xs = np.nonzero(rim_m if np.any(rim_m) else fg_m)
        if len(xs) > 0:
            # 选取真实边缘像素上的中位点做 400% 最近邻放大检查（避免多岛屿时落进中间空白区）
            pick = len(xs) // 2
            cy, cx = int(ys[pick]), int(xs[pick])
            half = 50
            cr = Image.fromarray(rgba, "RGBA").crop((
                max(0, cx - half), max(0, cy - half),
                min(rgba.shape[1], cx + half), min(rgba.shape[0], cy + half),
            )).resize((tw, tw), Image.Resampling.NEAREST)
        else:
            cr = Image.new("RGBA", (tw, tw), (0, 0, 0, 0))
        bg = Image.new("RGBA", (tw, tw), (20, 24, 36, 255))
        bg.alpha_composite(cr)
        sheet.paste(bg.convert("RGB"), (x0, y0 + hdr))
        dr.rectangle([x0, y0, x0 + tw, y0 + hdr], fill=(38, 44, 60))
        dr.text((x0 + 6, y0 + 8), f"{name[:16]} w={st['white_res']} rim={st['rim_pale']} g={st['green_spill']}", fill=(120, 255, 180))
    out_png.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_png)
    print(f"已保存 400% 暗底显微质检图: {out_png} ({sheet.size})")


def main() -> int:
    ap = argparse.ArgumentParser(description="纯色底无损转透明 PNG 工具 + 400% 暗底质检")
    ap.add_argument("--input", required=True, help="输入图片或目录")
    ap.add_argument("--input-black", default=None, help="双底差分模式 (--bg dual) 的纯黑底配对图片")
    ap.add_argument("--output", required=True, help="输出透明 PNG 文件或目录")
    ap.add_argument("--bg", choices=["green", "white", "black", "magenta", "dual"], required=True)
    ap.add_argument("--punch-holes", dest="punch_holes", action="store_true", default=True, help="白底模式启用封闭背景孔自动清理 (默认开启)")
    ap.add_argument("--no-punch-holes", dest="punch_holes", action="store_false", help="白底模式关闭内孔清理（抠白衣/眼白时必选）")
    ap.add_argument("--white-thresh", type=int, default=236)
    ap.add_argument("--chroma-thresh", type=int, default=20)
    ap.add_argument("--noise-floor", type=float, default=16.0)
    ap.add_argument("--min-area", type=int, default=35)
    ap.add_argument("--bleed", type=int, default=4, help="透明区边缘 RGB Bleed 像素数 (默认 4)")
    ap.add_argument("--plate-manifest", default=None, help="可选: plates_manifest.json 路径，按清单映回原画布")
    ap.add_argument("--plate-key", default=None, help="plates_manifest.json 中的条目 key")
    ap.add_argument("--align-ref", default=None, help="可选: 对齐到指定的 RGBA 参考图")
    ap.add_argument("--audit-png", default=None, help="可选: 输出 400%% 暗底显微质检图")
    args = ap.parse_args()

    in_p = Path(args.input)
    out_p = Path(args.output)
    manifest: Optional[dict] = None
    if args.plate_manifest:
        manifest = json.loads(Path(args.plate_manifest).read_text(encoding="utf-8"))

    ref_rgba: Optional[np.ndarray] = None
    if args.align_ref:
        ref_rgba = np.asarray(Image.open(args.align_ref).convert("RGBA"), dtype=np.uint8)

    files = sorted(in_p.glob("*.png")) if in_p.is_dir() else [in_p]
    if not files:
        print(f"未找到输入图片: {in_p}", file=sys.stderr)
        return 1
    if len(files) > 1 or out_p.suffix.lower() != ".png":
        out_p.mkdir(parents=True, exist_ok=True)
    else:
        out_p.parent.mkdir(parents=True, exist_ok=True)

    audit_items: List[Tuple[str, np.ndarray, dict]] = []
    for fp in files:
        im = Image.open(fp)
        if args.bg == "green":
            rgba = matte_green(im, min_area=args.min_area, bleed=args.bleed)
        elif args.bg == "white":
            rgba = matte_white(im, white_thresh=args.white_thresh, chroma_thresh=args.chroma_thresh, punch_holes=args.punch_holes, bleed=args.bleed)
        elif args.bg == "black":
            rgba = matte_black(im, noise_floor=args.noise_floor, bleed=min(args.bleed, 2))
        elif args.bg == "magenta":
            rgba = matte_magenta(im, min_area=args.min_area, bleed=args.bleed)
        elif args.bg == "dual":
            if not args.input_black:
                raise ValueError("--bg dual 必须提供 --input-black")
            rgba = matte_dual(im, Image.open(args.input_black), bleed=args.bleed)
        else:
            raise ValueError(args.bg)

        if manifest is not None:
            mk = args.plate_key or fp.stem
            if mk in manifest:
                rgba = map_back_via_manifest(rgba, manifest[mk], bleed=args.bleed)
            else:
                print(f"  [warn] manifest 中未找到 key='{mk}'，跳过回缩映射", file=sys.stderr)

        if ref_rgba is not None:
            rgba, (dx, dy) = align_rgba_to_ref(rgba, ref_rgba, bleed=args.bleed)
            print(f"  [align] {fp.name}: shift=({dx:+d}, {dy:+d})px")

        dst = (out_p / fp.name) if out_p.is_dir() else out_p
        Image.fromarray(rgba, "RGBA").save(dst)
        st = audit_rgba_metrics(rgba)
        print(f"  [matte:{args.bg:7s}] {fp.name:28s} -> {dst.name} ({rgba.shape[1]}x{rgba.shape[0]}) fg={st['fg_px']} white_res={st['white_res']} rim_pale={st['rim_pale']} green_spill={st['green_spill']}")
        audit_items.append((fp.stem, rgba, st))

    if args.audit_png:
        save_400_audit_sheet(audit_items[:8], Path(args.audit_png))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
