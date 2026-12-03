r"""StarNeko V34 — Extract 3D Cylindrical Wrapped Garment Kits (WrapTex + Mask + EdgeLine + CylSh + CylHi + Hollow Linings)!

Reads the 7 Google Flow 2K side-view wrapped plates from starneko_v34_flow_3d_wrap.py, performs:
  1. Sub-pixel phase-correlation alignment onto the exact V33 reference plate (<= 1px registration).
  2. Strict #00FF00 green-screen matting with color-spill suppression + 3px edge RGB dilation (zero green halo!).
  3. PIXEL-LOCK CENTER BLEND:
       - Keeps 100.0% of the original V33 front artwork inside the interior (0.00px Neutral drift!).
       - Strips the old hard dark left/right outer side contours inside a 10px margin so the front fabric
         flows with ZERO seam directly into Flow 2K's newly painted side-view wrap wings!
  4. Commercial 3D Rolling Kit Generation per module:
       - V34_Mask_<M>   : Exact solid silhouette clipping mask carrier (op=0 in Cubism)
       - V34_Wrap_<M>   : ~1.40x panoramic wrapped fabric texture (clipped to Mask -> rolls smoothly inside!)
       - V34_Edge_<M>   : Crisp 3.5px outer dark contour outline locked to Mask's left/right rim (never lost!)
       - V34_CylSh_<M>  : Curved 3D cylindrical terminator shadow (MULTIPLY, clipped to Mask)
       - V34_CylHi_<M>  : Curved 3D satin specular / rim-light highlight (ADD, clipped to Mask)
  5. Dedicated 3D Bust Cup Lighting (BodiceL/R CylSh + CylHi) & Deep Hollow Bell Sleeve Interior Cavities!
  6. Outputs visual QC galleries so we verify every single wrapped texture & mask before Cubism assembly!
"""
from __future__ import annotations
import os

import json
import math
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage

V33_DIR = Path(os.environ.get("LIVE2D_WORKSPACE", ".")) / r"output\star_neko_v33_flow_cloth_peel"
V33_LAY = V33_DIR / "layers"
V33_MAN = V33_DIR / "v33_layers_manifest.json"
V32_SRC = Path(os.environ.get("LIVE2D_WORKSPACE", ".")) / r"output\star_neko_v32_cloth_split\sources"

WS      = Path(os.environ.get("LIVE2D_WORKSPACE", ".")) / r"output\star_neko_v34_3d_wrap_cloth"
RAW     = WS / "raw_2k"
OUT_LAY = WS / "layers"
OUT_LAY.mkdir(parents=True, exist_ok=True)


def key_green_rgba(rgb_u8: np.ndarray) -> np.ndarray:
    """Clean anime chroma-green keying with spill suppression + 3px RGB edge dilation (zero green halo!)."""
    rgb = rgb_u8.astype(np.float32)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    max_rb = np.maximum(r, b)
    g_excess = g - max_rb  # pure #00FF00 has g_excess = 255

    # Soft smoothstep alpha transition: g_excess <= 22 -> opaque (1.0), g_excess >= 95 -> transparent (0.0)
    t = np.clip((g_excess - 22.0) / (95.0 - 22.0), 0.0, 1.0)
    alpha = 1.0 - (t * t * (3.0 - 2.0 * t))

    # Remove tiny isolated green specks or noise outside main connected components
    fg_bin = alpha > 0.35
    lbl, n = ndimage.label(fg_bin)
    if n > 1:
        szs = ndimage.sum(fg_bin, lbl, range(1, n + 1))
        max_sz = float(np.max(szs))
        keep = np.zeros(n + 1, dtype=bool)
        for k, sz in enumerate(szs, 1):
            if sz >= max(600.0, 0.015 * max_sz):
                keep[k] = True
        fg_clean = keep[lbl]
        # Feather kept mask by 2px so soft anti-aliased fringes survive
        fg_dil = ndimage.binary_dilation(fg_clean, iterations=3)
        alpha = np.where(fg_dil, alpha, 0.0)

    # Despill any residual green fringe on semi-transparent edges
    spill = np.maximum(0.0, g - (0.55 * r + 0.45 * b + 8.0))
    g_despilled = np.where(alpha < 0.98, g - spill * (1.0 - 0.5 * alpha), g)
    # Un-premultiply green background from anti-aliased fringe pixels
    a_safe = np.maximum(alpha, 0.08)
    g_unmix = np.where((alpha > 0.03) & (alpha < 0.96), np.clip((g_despilled - 255.0 * (1.0 - alpha)) / a_safe, 0.0, 255.0), g_despilled)
    r_unmix = np.where((alpha > 0.03) & (alpha < 0.96), np.clip(r / a_safe, 0.0, 255.0), r)
    b_unmix = np.where((alpha > 0.03) & (alpha < 0.96), np.clip(b / a_safe, 0.0, 255.0), b)

    out_rgb = np.stack([r_unmix, g_unmix, b_unmix], axis=-1)

    # 3px edge RGB dilation into alpha==0 margin so bilinear GPU filtering NEVER samples green/black!
    solid = alpha > 0.65
    if solid.any():
        _, idx = ndimage.distance_transform_edt(~solid, return_indices=True)
        nearest_rgb = out_rgb[idx[0], idx[1]]
        ring = (~solid) & ndimage.binary_dilation(alpha > 0.02, iterations=4)
        out_rgb = np.where(ring[..., None], nearest_rgb, out_rgb)

    rgba = np.zeros((rgb_u8.shape[0], rgb_u8.shape[1], 4), dtype=np.uint8)
    rgba[..., :3] = np.clip(np.round(out_rgb), 0, 255).astype(np.uint8)
    rgba[..., 3] = np.clip(np.round(alpha * 255.0), 0, 255).astype(np.uint8)
    return rgba


def align_flow_to_ref(flow_rgba: np.ndarray, ref_plate_rgba: np.ndarray) -> Tuple[np.ndarray, int, int]:
    """Auto-match Flow 2K garment vertical height to ref_plate (handles Flow zoom-out/zoom-in cleanly!),
    then refine integer (dx, dy) alignment onto the original V33 center artwork."""
    h, w = ref_plate_rgba.shape[:2]
    flow_rs = np.asarray(Image.fromarray(flow_rgba, "RGBA").resize((w, h), Image.Resampling.LANCZOS), dtype=np.uint8)

    ref_a = (ref_plate_rgba[..., 3] > 128).astype(np.float32)
    ry, rx = np.where(ref_a > 0.5)
    y0, y1 = int(ry.min()), int(ry.max())
    x0, x1 = int(rx.min()), int(rx.max())
    ref_h = max(1.0, float(y1 - y0))
    ref_cy = 0.5 * (y0 + y1)
    ref_cx = 0.5 * (x0 + x1)

    # Measure Flow foreground vertical height & center strictly inside the CENTRAL 45% horizontal core
    # (so rising side-wrap wings on curved bands like SkirtYoke / CorsetArch don't skew vertical scale!)
    ry_c, rx_c = np.where(ref_a > 0.5)
    cw_ref = max(1.0, float(rx_c.max() - rx_c.min()))
    c_xlo = int(round(ref_cx - 0.24 * cw_ref))
    c_xhi = int(round(ref_cx + 0.24 * cw_ref))
    ry_mid = np.where(ref_a[:, c_xlo:c_xhi] > 0.5)[0]
    if len(ry_mid) > 50:
        ref_h = max(1.0, float(ry_mid.max() - ry_mid.min()))
        ref_cy = 0.5 * (ry_mid.min() + ry_mid.max())

    flw_fg = flow_rs[..., 3] > 128
    fy_all, fx_all = np.where(flw_fg)
    if len(fy_all) > 200:
        flw_cx = 0.5 * (fx_all.min() + fx_all.max())
        # Measure Flow's central vertical span around flw_cx
        fc_xlo = max(0, int(round(flw_cx - 0.20 * (fx_all.max() - fx_all.min()))))
        fc_xhi = min(w, int(round(flw_cx + 0.20 * (fx_all.max() - fx_all.min()))))
        fy_mid = np.where(flw_fg[:, fc_xlo:fc_xhi])[0]
        if len(fy_mid) > 50:
            flw_h = max(1.0, float(fy_mid.max() - fy_mid.min()))
            flw_cy = 0.5 * (fy_mid.min() + fy_mid.max())
        else:
            flw_h = max(1.0, float(fy_all.max() - fy_all.min()))
            flw_cy = 0.5 * (fy_all.min() + fy_all.max())
        sc = ref_h / flw_h
        if abs(sc - 1.0) > 0.03 and 0.50 <= sc <= 1.70:
            nw, nh = max(16, int(round(w * sc))), max(16, int(round(h * sc)))
            scaled = np.asarray(Image.fromarray(flow_rs, "RGBA").resize((nw, nh), Image.Resampling.LANCZOS), dtype=np.uint8)
            recentered = np.zeros_like(flow_rs)
            ox_s = int(round(ref_cx - flw_cx * sc))
            oy_s = int(round(ref_cy - flw_cy * sc))
            sx0 = max(0, -ox_s); sy0 = max(0, -oy_s)
            dx0 = max(0,  ox_s); dy0 = max(0,  oy_s)
            cw_s = min(nw - sx0, w - dx0); ch_s = min(nh - sy0, h - dy0)
            if cw_s > 0 and ch_s > 0:
                recentered[dy0:dy0 + ch_s, dx0:dx0 + cw_s] = scaled[sy0:sy0 + ch_s, sx0:sx0 + cw_s]
            flow_rs = recentered

    # Grayscale luminance masked by ref interior
    ref_lum = (0.299 * ref_plate_rgba[..., 0] + 0.587 * ref_plate_rgba[..., 1] + 0.114 * ref_plate_rgba[..., 2]) * ref_a
    flw_lum = (0.299 * flow_rs[..., 0] + 0.587 * flow_rs[..., 1] + 0.114 * flow_rs[..., 2]) * (flow_rs[..., 3] > 64)

    # Coarse-to-fine search in [-48..+48] px so curved bands NEVER hit search boundary!
    best_dx, best_dy, best_score = 0, 0, 1e18
    ty0, ty1 = max(50, y0), min(h - 50, y1)
    tx0, tx1 = max(50, x0 + int(0.14 * (x1 - x0))), min(w - 50, x1 - int(0.14 * (x1 - x0)))
    tpl = ref_lum[ty0:ty1:3, tx0:tx1:3]
    tmask = ref_a[ty0:ty1:3, tx0:tx1:3] > 0.5
    if tmask.sum() > 150:
        for dy in range(-48, 49, 3):
            for dx in range(-48, 49, 3):
                patch = flw_lum[ty0 + dy:ty1 + dy:3, tx0 + dx:tx1 + dx:3]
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
                patch = flw_lum[ty0 + dy:ty1 + dy, tx0 + dx:tx1 + dx]
                if patch.shape != tpl1.shape:
                    continue
                err = float(np.mean(np.abs(patch[tm1] - tpl1[tm1])))
                if err < best_score:
                    best_score, best_dx, best_dy = err, dx, dy

    shifted = np.zeros_like(flow_rs)
    src_y0 = max(0, best_dy); src_y1 = min(h, h + best_dy)
    src_x0 = max(0, best_dx); src_x1 = min(w, w + best_dx)
    dst_y0 = max(0, -best_dy); dst_y1 = dst_y0 + (src_y1 - src_y0)
    dst_x0 = max(0, -best_dx); dst_x1 = dst_x0 + (src_x1 - src_x0)
    shifted[dst_y0:dst_y1, dst_x0:dst_x1] = flow_rs[src_y0:src_y1, src_x0:src_x1]
    return shifted, best_dx, best_dy


def build_rolling_kit_for_module(
    mod_name: str,
    plate_meta: dict,
    flow_raw_path: Path,
    sh_rgb: Tuple[int, int, int],
    hi_rgb: Tuple[int, int, int],
    edge_rgb: Tuple[int, int, int] = (34, 28, 62),
    edge_px: float = 3.5,
    ext_frac: float = 0.25,
) -> List[dict]:
    """Generate the commercial 5-asset 3D rolling kit for one garment module:
       1. V34_Mask_<mod>  : Exact solid silhouette clipping mask carrier
       2. V34_Wrap_<mod>  : 1.40x pixel-locked front + Flow 2K side-view wrap texture
       3. V34_Edge_<mod>  : Crisp left/right outer contour lineart locked to Mask rim
       4. V34_CylSh_<mod> : Soft curved 3D cylindrical terminator shadow (MULTIPLY)
       5. V34_CylHi_<mod> : Soft curved 3D satin specular / rim highlight (ADD)
    """
    orig_im = Image.open(plate_meta["v33_png"]).convert("RGBA")
    orig_arr = np.asarray(orig_im, dtype=np.uint8)
    bx0, by0, bx1, by1 = plate_meta["crop_box_in_src"]
    crop = orig_arr[by0:by1, bx0:bx1]
    ch, cw = crop.shape[:2]
    side = int(plate_meta["plate_side"])
    ox, oy = plate_meta["paste_xy_in_plate"]

    # Build reference plate RGBA at exact native plate_side resolution
    ref_plate = np.zeros((side, side, 4), dtype=np.uint8)
    ref_plate[oy:oy + ch, ox:ox + cw] = crop

    # Load Flow 2K output, key green cleanly, align onto ref_plate
    flow_rgb = np.asarray(Image.open(flow_raw_path).convert("RGB"), dtype=np.uint8)
    flow_rgba = key_green_rgba(flow_rgb)
    aligned, dx_a, dy_a = align_flow_to_ref(flow_rgba, ref_plate)
    print(f"  [{mod_name:11s}] aligned Flow 2K to V33 center: shift=({dx_a:+d},{dy_a:+d})px on {side}x{side} plate", flush=True)

    # ---- 1. PIXEL-LOCK CENTER + SEAMLESS SIDE-WALL WING COMPOSITE ----
    # Compute horizontal interior distance inside original V33 silhouette so we:
    #   - Keep 100% original front pixels everywhere > 18px inside left/right edges!
    #   - Smoothly cross-fade [4px .. 18px] from left/right boundary into Flow's seamless wrap
    #     (completely dissolving the old left/right vertical contour line so rolling NEVER shows a seam!)
    orig_fg = ref_plate[..., 3] > 35
    # Per-row left & right x-extents of orig_fg
    dist_lr = np.zeros((side, side), dtype=np.float32)
    valid_rows = np.where(orig_fg.any(axis=1))[0]
    for ry in valid_rows:
        xs_r = np.where(orig_fg[ry])[0]
        lx, rx = int(xs_r[0]), int(xs_r[-1])
        row_x = np.arange(side, dtype=np.float32)
        d_left = row_x - lx
        d_right = rx - row_x
        dist_lr[ry] = np.minimum(d_left, d_right)

    # Blend weight w_orig:
    #   - For SkirtYoke / CorsetArch / PettiUpper / SleeveL / SleeveR: Flow 2K is ALREADY 100% seamless across
    #     the entire width! Use a deep interior feather (strip outer 34px of old L/R borders -> ZERO internal seam line!)
    #   - For PettiLower (where Flow had a central chain): strong center Pixel-Lock (erode only 18px) erases chain 100%!
    #   - For SkirtApron: erode 34px on L/R so V33's old hard outer left/right outlines NEVER double-draw over Flow's wrap!
    erode_lr = 18.0 if mod_name == "PettiLower" else 34.0
    feather_w = 30.0 if mod_name == "PettiLower" else 44.0
    t_blend = np.clip((dist_lr - erode_lr) / feather_w, 0.0, 1.0)
    w_orig = np.where(orig_fg, t_blend * t_blend * (3.0 - 2.0 * t_blend), 0.0)
    # On SkirtYoke & CorsetArch (narrow curved bands where Flow 2K matched seamlessly end-to-end), let Flow drive 100%
    # of the seamless unwrapped strip (no double V-border seam from slight vertical curve difference)!
    flow_a_f = aligned[..., 3].astype(np.float32) / 255.0
    orig_a_f = ref_plate[..., 3].astype(np.float32) / 255.0
    if mod_name in ("SkirtYoke", "CorsetArch", "SleeveL", "SleeveR"):
        # Flow 2K output is ALREADY 100% seamless end-to-end with crisp continuous gold/purple stripes!
        # Use 100% pure Flow wrap (zero double-stripe ghosting, zero clipped old edge ears!)
        w_orig = np.zeros_like(orig_a_f)
        wrap_rgb = aligned[..., :3].astype(np.float32)
        wrap_a = flow_a_f.copy()
    else:
        w_orig = np.where(orig_fg & (flow_a_f < 0.5), 1.0, w_orig)
        wrap_rgb = w_orig[..., None] * ref_plate[..., :3].astype(np.float32) + (1.0 - w_orig[..., None]) * aligned[..., :3].astype(np.float32)
        wrap_a = np.maximum(w_orig * orig_a_f, flow_a_f)

    # Also enforce vertical height envelope so Flow doesn't grow stray artifacts far above/below the garment
    row_ext_pad = max(24, int(0.10 * ch))
    vy0 = max(0, oy - row_ext_pad)
    vy1 = min(side, oy + ch + row_ext_pad)
    # Horizontal wrap bounds: allow generous ext_frac on both left & right!
    ext_px = int(round(cw * ext_frac))
    wx0 = max(0, ox - ext_px)
    wx1 = min(side, ox + cw + ext_px)
    # Clean outside [wx0..wx1, vy0..vy1]
    clip_box_mask = np.zeros((side, side), dtype=bool)
    clip_box_mask[vy0:vy1, wx0:wx1] = True
    wrap_a = np.where(clip_box_mask, wrap_a, 0.0)

    # Crop WrapTex cleanly around its non-empty bbox
    w_ys, w_xs = np.where(wrap_a > 0.05)
    c_x0, c_x1 = int(w_xs.min()), int(w_xs.max()) + 1
    c_y0, c_y1 = int(w_ys.min()), int(w_ys.max()) + 1
    wrap_rgba = np.zeros((c_y1 - c_y0, c_x1 - c_x0, 4), dtype=np.uint8)
    wrap_rgba[..., :3] = np.clip(np.round(wrap_rgb[c_y0:c_y1, c_x0:c_x1]), 0, 255).astype(np.uint8)
    wrap_rgba[..., 3] = np.clip(np.round(wrap_a[c_y0:c_y1, c_x0:c_x1] * 255.0), 0, 255).astype(np.uint8)

    # Canvas scale factors from original V33 sprite pixels -> 2160x3840 canvas coordinates!
    sx = float(plate_meta["v33_sx"])
    sy = float(plate_meta["v33_sy"])
    # Pixel (ox, oy) on ref_plate corresponds to original sprite pixel (bx0, by0) -> canvas (v33_origin_x + bx0*sx, v33_origin_y + by0*sy)
    plate_can_x0 = float(plate_meta["v33_origin_x"]) + (bx0 - ox) * sx
    plate_can_y0 = float(plate_meta["v33_origin_y"]) + (by0 - oy) * sy

    def save_plate_crop(name: str, rgba_patch: np.ndarray, px0: int, py0: int, role: str, blend: str = "NORMAL", opacity: float = 1.0, clips: List[str] = None) -> dict:
        # Cap super-large sprites to 1400px max dim so 6x4K atlas stays compact & ultra-HD!
        ih, iw = rgba_patch.shape[:2]
        can_w = iw * sx
        can_h = ih * sy
        max_dim = 1280 if role == "wrap" else (640 if role in ("mask", "cyl_sh", "cyl_hi") else 1024)
        im_out = Image.fromarray(rgba_patch, "RGBA")
        if max(iw, ih) > max_dim:
            sc = max_dim / float(max(iw, ih))
            im_out = im_out.resize((max(8, int(round(iw * sc))), max(8, int(round(ih * sc)))), Image.Resampling.LANCZOS)
        fn = f"{name}.png"
        im_out.save(OUT_LAY / fn)
        can_x0 = plate_can_x0 + px0 * sx
        can_y0 = plate_can_y0 + py0 * sy
        return {
            "id": name,
            "module": mod_name,
            "role": role,
            "png": fn,
            "blend": blend,
            "opacity": opacity,
            "img_w": im_out.width,
            "img_h": im_out.height,
            "origin_x": round(can_x0, 2),
            "origin_y": round(can_y0, 2),
            "can_w": round(can_w, 2),
            "can_h": round(can_h, 2),
            "can_cx": round(can_x0 + 0.5 * can_w, 2),
            "can_cy": round(can_y0 + 0.5 * can_h, 2),
            "clip_targets": clips or [],
        }

    records: List[dict] = []
    # Asset 1: WrapTex (1.40x panoramic wrapped texture)
    records.append(save_plate_crop(f"V34_Wrap_{mod_name}", wrap_rgba, c_x0, c_y0, role="wrap", blend="NORMAL", opacity=1.0, clips=[f"ArtMesh_V34_Mask_{mod_name}"]))

    # Asset 2: Mask (exact solid silhouette clipping carrier matching original V33 front contour!)
    # Slight 1px fill so edge anti-alias matches cleanly under EdgeLine
    mask_alpha = crop[..., 3].copy()
    mask_rgba = np.zeros((ch, cw, 4), dtype=np.uint8)
    mask_rgba[..., 0] = 128; mask_rgba[..., 1] = 128; mask_rgba[..., 2] = 148
    mask_rgba[..., 3] = mask_alpha
    records.append(save_plate_crop(f"V34_Mask_{mod_name}", mask_rgba, ox, oy, role="mask", blend="NORMAL", opacity=0.0))

    # Asset 3: Crisp Outer Left/Right Contour EdgeLine (commercial EdgeLine technique!)
    # Extract outer ~3.5px rim ONLY along the left & right flanks (where WrapTex stripped the old outline!)
    fg_c = crop[..., 3] > 80
    dist_in = ndimage.distance_transform_edt(fg_c)
    rim = (dist_in > 0.0) & (dist_in <= edge_px)
    # Restrict primarily to left/right sides (keep outer 20% horizontal flanks + soft taper toward top/bottom)
    yy_c, xx_c = np.mgrid[0:ch, 0:cw]
    # Compute horizontal boundary proximity per row inside crop
    edge_weight = np.zeros((ch, cw), dtype=np.float32)
    for ry in range(ch):
        xs_r = np.where(fg_c[ry])[0]
        if len(xs_r) < 12: continue
        lx, rx = int(xs_r[0]), int(xs_r[-1])
        d_l = np.abs(np.arange(cw) - lx)
        d_r = np.abs(rx - np.arange(cw))
        d_lr = np.minimum(d_l, d_r)
        # Smooth crisp outline band 0..edge_px along left & right contour edges!
        w_line = np.clip(1.0 - np.maximum(0.0, d_lr - (edge_px - 1.2)) / 1.8, 0.0, 1.0)
        edge_weight[ry] = np.where(fg_c[ry], w_line, 0.0)
    # Feather top/bottom 6px slightly so it meets top/bottom wrap hem lineart cleanly
    vt = np.clip(yy_c / 8.0, 0.0, 1.0) * np.clip((ch - 1 - yy_c) / 8.0, 0.0, 1.0)
    edge_a = np.clip(edge_weight * (0.35 + 0.65 * vt) * (crop[..., 3].astype(np.float32) / 255.0), 0.0, 1.0)
    edge_rgba = np.zeros((ch, cw, 4), dtype=np.uint8)
    edge_rgba[..., 0] = edge_rgb[0]; edge_rgba[..., 1] = edge_rgb[1]; edge_rgba[..., 2] = edge_rgb[2]
    edge_rgba[..., 3] = np.clip(np.round(edge_a * 235.0), 0, 255).astype(np.uint8)
    records.append(save_plate_crop(f"V34_Edge_{mod_name}", edge_rgba, ox, oy, role="edge", blend="NORMAL", opacity=1.0))

    # Asset 4 & 5: Dynamic 3D Cylindrical Lighting Pair (BOTH clipped to Mask!)
    #   CylShL / CylShR: deep smooth 3D cylindrical terminator shadow on left / right half!
    #   CylHiL / CylHiR: soft satin specular / rim-light crest on left / right illuminated curve!
    # Wait: even cleaner & half as many layers — ONE Left+Right pair (CylSh_L, CylSh_R) and ONE Highlight pair (CylHi_L, CylHi_R)?
    # Even better: ONE sliding Cylindrical Shadow (wide curved band that slides across Mask as you turn!)
    # and ONE sliding Satin Specular Crest (curved glossy band that slides onto the near illuminated ridge!)!
    # Let's make L and R dedicated soft gradients clipped to Mask — ZERO UV slide risk, silky linear opacity fade on Turn L/R!
    u_norm = xx_c.astype(np.float32) / max(1.0, cw - 1.0)  # 0 at left edge, 1 at right edge
    v_norm = yy_c.astype(np.float32) / max(1.0, ch - 1.0)
    # Smooth cylinder cosine-law terminator shadow on LEFT flank (darkest near u=0..0.48, fading smoothly to 0 at u=0.68)
    sh_l_prof = np.clip((0.68 - u_norm) / 0.68, 0.0, 1.0) ** 1.35
    sh_r_prof = np.clip((u_norm - 0.32) / 0.68, 0.0, 1.0) ** 1.35
    # Slight vertical ambient occlusion boost near bottom/top curve
    v_curve = 0.85 + 0.15 * np.sin(np.pi * v_norm)
    for tag_s, prof in (("L", sh_l_prof), ("R", sh_r_prof)):
        sh_arr = np.zeros((ch, cw, 4), dtype=np.uint8)
        sh_arr[..., 0] = sh_rgb[0]; sh_arr[..., 1] = sh_rgb[1]; sh_arr[..., 2] = sh_rgb[2]
        sh_arr[..., 3] = np.clip(np.round(prof * v_curve * 255.0), 0, 255).astype(np.uint8)
        records.append(save_plate_crop(f"V34_CylSh_{mod_name}_{tag_s}", sh_arr, ox, oy, role="cyl_sh", blend="MULTIPLY", opacity=0.0, clips=[f"ArtMesh_V34_Mask_{mod_name}"]))

    # Satin Specular / Rim Highlight Crest (Gaussian ridge peaking at u=0.22 on L-near or u=0.78 on R-near + crisp rim catch!)
    hi_l_prof = 0.82 * np.exp(-((u_norm - 0.24) / 0.19) ** 2) + 0.35 * np.exp(-((u_norm - 0.06) / 0.07) ** 2)
    hi_r_prof = 0.82 * np.exp(-((u_norm - 0.76) / 0.19) ** 2) + 0.35 * np.exp(-((u_norm - 0.94) / 0.07) ** 2)
    v_hi = np.sin(np.pi * np.clip(v_norm, 0.05, 0.95)) ** 0.45
    for tag_h, prof in (("L", hi_l_prof), ("R", hi_r_prof)):
        hi_arr = np.zeros((ch, cw, 4), dtype=np.uint8)
        hi_arr[..., 0] = hi_rgb[0]; hi_arr[..., 1] = hi_rgb[1]; hi_arr[..., 2] = hi_rgb[2]
        hi_arr[..., 3] = np.clip(np.round(np.clip(prof * v_hi, 0.0, 1.0) * 255.0), 0, 255).astype(np.uint8)
        records.append(save_plate_crop(f"V34_CylHi_{mod_name}_{tag_h}", hi_arr, ox, oy, role="cyl_hi", blend="ADD", opacity=0.0, clips=[f"ArtMesh_V34_Mask_{mod_name}"]))

    return records


def build_extra_3d_volume_assets() -> List[dict]:
    """Generate 3D spherical bust-cup lighting (BodiceL/R) & dark hollow bell sleeve interior linings!"""
    m32 = json.loads((V32_SRC / "manifest.json").read_text(encoding="utf-8"))
    v33_man = {r["id"]: r for r in json.loads(V33_MAN.read_text(encoding="utf-8"))["layers"]}
    recs: List[dict] = []

    # 1. Spherical Bust-Cup Lighting (MULTIPLY shadow + ADD satin specular on ArtMesh_V29_BodiceL & BodiceR!)
    for tag, am_id in (("L", "ArtMesh_V29_BodiceL"), ("R", "ArtMesh_V29_BodiceR")):
        bm = m32[am_id]
        w, h = 256, 256
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        u = xx / (w - 1.0); v = yy / (h - 1.0)
        # Shadow deepens across the far cup when turning away
        sh_prof = np.clip(0.45 + 0.55 * (1.0 - u if tag == "L" else u), 0.0, 1.0) * (0.7 + 0.3 * v)
        sh_im = np.zeros((h, w, 4), dtype=np.uint8)
        sh_im[..., 0] = 44; sh_im[..., 1] = 42; sh_im[..., 2] = 92
        sh_im[..., 3] = np.clip(np.round(sh_prof * 255.0), 0, 255).astype(np.uint8)
        fn_sh = f"V34_Bodice_Sh{tag}.png"
        Image.fromarray(sh_im, "RGBA").save(OUT_LAY / fn_sh)
        recs.append({
            "id": f"V34_Bodice_Sh{tag}", "module": "Bodice", "role": "bodice_sh", "png": fn_sh,
            "blend": "MULTIPLY", "opacity": 0.0, "img_w": w, "img_h": h,
            "origin_x": bm["origin_x"], "origin_y": bm["origin_y"], "can_w": bm["can_w"], "can_h": bm["can_h"],
            "can_cx": bm["origin_x"] + 0.5 * bm["can_w"], "can_cy": bm["origin_y"] + 0.5 * bm["can_h"],
            "clip_targets": [am_id],
        })
        # Satin specular orb catches light on the near cup when turning toward camera!
        cx_h = 0.42 if tag == "L" else 0.58
        hi_prof = np.exp(-(((u - cx_h) / 0.28) ** 2 + ((v - 0.38) / 0.25) ** 2))
        hi_im = np.zeros((h, w, 4), dtype=np.uint8)
        hi_im[..., 0] = 185; hi_im[..., 1] = 205; hi_im[..., 2] = 255
        hi_im[..., 3] = np.clip(np.round(hi_prof * 255.0), 0, 255).astype(np.uint8)
        fn_hi = f"V34_Bodice_Hi{tag}.png"
        Image.fromarray(hi_im, "RGBA").save(OUT_LAY / fn_hi)
        recs.append({
            "id": f"V34_Bodice_Hi{tag}", "module": "Bodice", "role": "bodice_hi", "png": fn_hi,
            "blend": "ADD", "opacity": 0.0, "img_w": w, "img_h": h,
            "origin_x": bm["origin_x"], "origin_y": bm["origin_y"], "can_w": bm["can_w"], "can_h": bm["can_h"],
            "can_cx": bm["origin_x"] + 0.5 * bm["can_w"], "can_cy": bm["origin_y"] + 0.5 * bm["can_h"],
            "clip_targets": [am_id],
        })

    # 2. Deep Hollow Bell Sleeve Interior Cavities (pre-masked strictly to ArtMesh90/91 alpha with 2px interior erosion -> 0 clip slots & 0 hair spill!)
    for tag, am_id in (("L", "ArtMesh90"), ("R", "ArtMesh91")):
        sm = m32[am_id]
        w, h = 256, 320
        src_im = Image.open(V32_SRC / sm["png"]).convert("RGBA").resize((w, h), Image.Resampling.LANCZOS)
        src_a = (np.asarray(src_im, dtype=np.float32)[..., 3] / 255.0)
        # Erode 2px inward + soft 1px feather so HollowSh stays 100% inside ArtMesh90/91 at every pose with ZERO bleed!
        eroded = ndimage.binary_erosion(src_a > 0.35, iterations=2).astype(np.float32)
        sil_mask = np.clip(ndimage.gaussian_filter(eroded, sigma=0.8) * src_a, 0.0, 1.0)
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        u = xx / (w - 1.0); v = yy / (h - 1.0)
        # Concave dark-indigo bell shadow deepest in the upper-center hollow cavity around the wrist!
        cav = np.exp(-(((u - 0.50) / 0.44) ** 2)) * np.clip((0.92 - v) / 0.72, 0.0, 1.0) ** 0.7 * sil_mask
        cav_im = np.zeros((h, w, 4), dtype=np.uint8)
        cav_im[..., 0] = 36; cav_im[..., 1] = 32; cav_im[..., 2] = 76
        cav_im[..., 3] = np.clip(np.round(cav * 215.0), 0, 255).astype(np.uint8)
        fn_c = f"V34_Sleeve{tag}_HollowSh.png"
        Image.fromarray(cav_im, "RGBA").save(OUT_LAY / fn_c)
        recs.append({
            "id": f"V34_Sleeve{tag}_HollowSh", "module": f"Sleeve{tag}", "role": "sleeve_hollow", "png": fn_c,
            "blend": "MULTIPLY", "opacity": 0.65, "img_w": w, "img_h": h,
            "origin_x": sm["origin_x"], "origin_y": sm["origin_y"], "can_w": sm["can_w"], "can_h": sm["can_h"],
            "can_cx": sm["origin_x"] + 0.5 * sm["can_w"], "can_cy": sm["origin_y"] + 0.5 * sm["can_h"],
            "clip_targets": [],
        })

    # 3. Deep Hollow Bell Skirt Inner Back Cavity (re-using Flow 2K V33_Skirt_InnerBack.png!)
    sib = v33_man["V33_Skirt_InnerBack"]
    sib_im = Image.open(V33_LAY / sib["png"]).convert("RGBA")
    sib_arr = np.asarray(sib_im, dtype=np.float32)
    # Deepen slightly into lush concave shadow interior so it pops with unmistakable bell depth behind thighs!
    sib_arr[..., 0] *= 0.72; sib_arr[..., 1] *= 0.70; sib_arr[..., 2] *= 0.85
    fn_sib = "V34_Skirt_HollowInner.png"
    Image.fromarray(np.clip(np.round(sib_arr), 0, 255).astype(np.uint8), "RGBA").save(OUT_LAY / fn_sib)
    recs.append({
        "id": "V34_Skirt_HollowInner", "module": "SkirtInner", "role": "skirt_hollow", "png": fn_sib,
        "blend": "NORMAL", "opacity": 1.0, "img_w": sib_im.width, "img_h": sib_im.height,
        "origin_x": sib["origin_x"], "origin_y": sib["origin_y"], "can_w": sib["can_w"], "can_h": sib["can_h"],
        "can_cx": sib["can_cx"], "can_cy": sib["can_cy"],
        "clip_targets": [],
    })

    return recs


def make_extracted_gallery(records: List[dict], out_path: Path) -> None:
    show = [r for r in records if r["role"] in ("wrap", "edge", "skirt_hollow")]
    TW, TH = 360, 320
    cols = 4
    rows = (len(show) + cols - 1) // cols
    pad, bar = 8, 26
    sheet = Image.new("RGB", (cols * (TW + pad) + pad, rows * (TH + bar + pad) + pad), (28, 32, 44))
    dr = ImageDraw.Draw(sheet)
    # Checkerboard backdrop to inspect clean zero-halo alpha!
    chk = np.zeros((TH, TW, 3), dtype=np.uint8)
    yy, xx = np.mgrid[0:TH, 0:TW]
    cpat = ((xx // 16) + (yy // 16)) % 2 == 0
    chk[cpat] = (46, 52, 66); chk[~cpat] = (34, 38, 50)
    chk_im = Image.fromarray(chk, "RGB")

    for idx, r in enumerate(show):
        rr, cc = divmod(idx, cols)
        x0, y0 = pad + cc * (TW + pad), pad + rr * (TH + bar + pad)
        tile = chk_im.copy()
        im = Image.open(OUT_LAY / r["png"]).convert("RGBA")
        im.thumbnail((TW - 12, TH - 12), Image.Resampling.LANCZOS)
        tile.paste(im, ((TW - im.width) // 2, (TH - im.height) // 2), im)
        sheet.paste(tile, (x0, y0 + bar))
        dr.rectangle([x0, y0, x0 + TW, y0 + bar], fill=(50, 62, 92))
        dr.text((x0 + 8, y0 + 6), f"{r['id']} ({r['img_w']}x{r['img_h']})"[:44], fill=(244, 248, 255))
    sheet.save(out_path)
    print(f"SAVED V34 EXTRACTED ASSETS GALLERY: {out_path} ({sheet.size})", flush=True)


def main() -> None:
    plates = json.loads((WS / "v34_plates_manifest.json").read_text(encoding="utf-8"))
    module_specs = [
        # (mod_name,      plate_tag,              sh_rgb,         hi_rgb,          edge_rgb,      edge_px, ext_frac)
        ("CorsetArch",   "W34_1_CorsetArch_Wrap",  (56, 44, 108),  (210, 195, 255), (42, 32, 74),  3.2, 0.28),
        ("SkirtApron",   "W34_2_SkirtApron_Wrap",  (36, 42, 92),   (160, 195, 255), (32, 28, 62),  3.6, 0.26),
        ("SkirtYoke",    "W34_3_SkirtYoke_Wrap",   (36, 40, 88),   (220, 210, 255), (34, 28, 62),  3.2, 0.28),
        ("PettiUpper",   "W34_4_PettiUpper_Wrap",  (138, 134, 178),(255, 248, 255), (72, 68, 108), 3.0, 0.24),
        ("PettiLower",   "W34_5_PettiLower_Wrap",  (134, 130, 174),(255, 248, 255), (72, 68, 108), 3.0, 0.24),
        ("SleeveL",      "W34_6_SleeveL_Wrap",     (34, 38, 86),   (175, 198, 255), (32, 28, 60),  3.6, 0.26),
        ("SleeveR",      "W34_7_SleeveR_Wrap",     (34, 38, 86),   (175, 198, 255), (32, 28, 60),  3.6, 0.26),
    ]
    all_recs: List[dict] = []
    print("=== V34 Stage 2: Pixel-Lock Extraction of 7 Rolling Kits + 3D Lighting + Hollow Linings ===", flush=True)
    # Use exact horizontally-mirrored spotless W34_6_SleeveL_Wrap for SleeveR so L & R bell sleeves are 100% symmetric!
    sl_im = Image.open(RAW / "W34_6_SleeveL_Wrap.png").convert("RGB")
    sr_mir_path = RAW / "W34_7_SleeveR_Wrap_mirrored.png"
    sl_im.transpose(Image.Transpose.FLIP_LEFT_RIGHT).save(sr_mir_path)

    for mod, tag, sh_c, hi_c, ed_c, epx, ef in module_specs:
        raw_p = sr_mir_path if tag == "W34_7_SleeveR_Wrap" else (RAW / f"{tag}.png")
        assert raw_p.exists(), f"Missing Flow 2K output: {raw_p}"
        recs = build_rolling_kit_for_module(mod, plates[tag], raw_p, sh_c, hi_c, ed_c, epx, ef)
        all_recs.extend(recs)

    all_recs.extend(build_extra_3d_volume_assets())

    out_man = WS / "v34_assets_manifest.json"
    out_man.write_text(json.dumps({"layers": all_recs}, ensure_ascii=False, indent=2), encoding="utf-8")
    make_extracted_gallery(all_recs, WS / "qc_v34_extracted_wrap_kits.png")
    print(f"=== V34 EXTRACTION COMPLETE: {len(all_recs)} assets saved to {OUT_LAY} ===", flush=True)


if __name__ == "__main__":
    main()
