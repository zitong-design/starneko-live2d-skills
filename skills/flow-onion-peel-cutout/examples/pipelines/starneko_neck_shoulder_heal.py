r"""Fix BOTH neck/shoulder visual defects identified in YG's head-turn review:
  1. neck_clean_v29.png (800x800 @ (700,740)):
     - Completely removes the baked fake white chin + fake dark-brown chin V-outline at the top (y < 825),
       extending the clean narrow warm-peach anatomical neck cylinder smoothly UP behind the real jaw (y=750..825)!
     - Completely removes the wide ghost shoulders (x < 1046 or x > 1174, y > 875) that poked out from behind
       the standing navy collar during ParamAngleX = +-30 turns!
     - Physically strips 100% of the jagged white outer halo along BOTH vertical neck outlines -> razor-clean
       dark-brown (#4A2226) anti-aliased edge on dark purple hair!
  2. torso_clean_v29.png (643x992 @ (783,862)):
     - Physically strips 100% of the 2-3px bright white fringe outside the upper-left & upper-right dark-brown
       shoulder outlines -> 0% white halo against dark purple hair!
"""
from __future__ import annotations
import os

from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

V29_DIR = Path(os.environ.get("LIVE2D_WORKSPACE", ".")) / r"output\star_neko_v4_rig\parts_v29_neck"
BAK_DIR = V29_DIR / "_bak_before_neck_defringe"
BAK_DIR.mkdir(parents=True, exist_ok=True)


def bleed_rgb(rgba: np.ndarray, iters: int = 5) -> np.ndarray:
    out = rgba.copy()
    op = out[..., 3] > 24
    out[~op, :3] = 0
    if np.any(op):
        rim = ndimage.binary_dilation(op, iterations=iters) & (~op)
        if np.any(rim):
            _, bi = ndimage.distance_transform_edt(~op, return_indices=True)
            out[rim, :3] = out[bi[0][rim], bi[1][rim], :3]
    return out


def build_pure_neck_cylinder(orig_neck_rgba: np.ndarray) -> np.ndarray:
    """Construct a 100% clean, zero-white-halo, zero-fake-chin, zero-ghost-shoulder neck cylinder
    in the exact 800x800 @ (700,740) coordinate frame of neck_clean_v29.png!"""
    H, W = orig_neck_rgba.shape[:2]  # 800x800, canvas = local + (700, 740)
    assert (H, W) == (800, 800)

    # 1. Measure the EXACT true inner dark-brown vertical neck outline x_left & x_right in the clean mid-neck band
    #    canvas y = 832..862 -> local y = 92..122!
    r = orig_neck_rgba[..., 0].astype(np.float32)
    g = orig_neck_rgba[..., 1].astype(np.float32)
    b = orig_neck_rgba[..., 2].astype(np.float32)
    a = orig_neck_rgba[..., 3].astype(np.float32)
    lum = 0.299 * r + 0.587 * g + 0.114 * b

    left_xs, right_xs = [], []
    for ly in range(92, 124):
        dark = np.where((a[ly] > 180) & (lum[ly] < 130) & (np.arange(W) > 330) & (np.arange(W) < 490))[0]
        if len(dark) >= 4:
            # Left outline dark pixels (< 400), right outline dark pixels (> 420)
            dl = dark[dark < 405]
            dr = dark[dark > 415]
            if len(dl):
                left_xs.append(int(dl.min()))
            if len(dr):
                right_xs.append(int(dr.max()))
    xl_mid = int(np.median(left_xs))   # ~354 -> canvas 1054
    xr_mid = int(np.median(right_xs))  # ~466 -> canvas 1166
    print(f"Measured exact clean mid-neck dark outline: local x=[{xl_mid}..{xr_mid}] (canvas [{xl_mid+700}..{xr_mid+700}])")

    # Extract pure skin column cross-section from the uniform clean lower-mid neck band local y = 114..136 (canvas 854..876,
    # strictly BELOW the baked V-shadow edge -> ZERO static double-V shadow when ArtMesh77 dynamic chin shadow moves!)
    clean_band = orig_neck_rgba[114:136, :, :3].astype(np.float32)
    prof_rgb = np.median(clean_band, axis=0)  # (800, 3)

    # Also sample darker warm shadow skin right under the chin (local y=86..94, inside [xl_mid+10..xr_mid-10])
    under_chin_rgb = np.median(orig_neck_rgba[86:95, xl_mid + 12 : xr_mid - 12, :3].astype(np.float32), axis=(0, 1))
    mid_skin_rgb = np.median(orig_neck_rgba[114:136, xl_mid + 12 : xr_mid - 12, :3].astype(np.float32), axis=(0, 1))
    print(f"Under-chin neck shadow RGB={np.round(under_chin_rgb, 1)}, mid-neck skin RGB={np.round(mid_skin_rgb, 1)}")

    # Build clean output canvas
    out = np.zeros((H, W, 4), dtype=np.float32)
    yy, xx = np.mgrid[0:H, 0:W]

    # Exact smooth anatomical neck silhouette per row y (local y=12..218 -> canvas y=752..958):
    # - Strictly narrow cylinder from behind jaw (y=752) down through visible neck (y=810..875)
    #   and tapering gently inside the standing navy collar (y=875..955, strictly INSIDE collar [1042..1178]!)
    #   so ZERO shoulder flare can ever poke out behind the collar on AngleX = +-30!
    xl_row = np.full(H, float(xl_mid), dtype=np.float32)
    xr_row = np.full(H, float(xr_mid), dtype=np.float32)
    for ly in range(H):
        cy = ly + 740.0
        # Slight natural slimming up under jaw (cy < 825), slight gentle anatomical taper inside collar (870..955, max +-5px!)
        if cy < 825.0:
            t = np.clip((825.0 - cy) / 75.0, 0.0, 1.0)
            xl_row[ly] = xl_mid + 4.0 * t
            xr_row[ly] = xr_mid - 4.0 * t
        elif cy > 868.0:
            t = np.clip((cy - 868.0) / 85.0, 0.0, 1.0)
            # Stay strictly inside standing collar interior [1048..1172] -> NEVER pokes out of collar!
            xl_row[ly] = xl_mid - 3.5 * (t * t)
            xr_row[ly] = xr_mid + 3.5 * (t * t)

    # Signed distance inside the neck cylinder horizontally (positive = inside, 0 = outer boundary of dark outline)
    dist_l = xx.astype(np.float32) - xl_row[:, None]
    dist_r = xr_row[:, None] - xx.astype(np.float32)
    dist_edge = np.minimum(dist_l, dist_r)  # >= 0 inside neck, < 0 outside!

    # Smooth soft vertical gradient from warm chin shadow (top behind jaw) -> rich mid-neck peach (visible neck & collar interior),
    # ZERO baked static V-edge (ArtMesh77 provides the crisp dynamic turning chin shadow!) & ZERO collarbone tips!
    base_rgb = np.zeros((H, W, 3), dtype=np.float32)
    for ch in range(3):
        base_rgb[:, :, ch] = prof_rgb[None, :, ch]

    # Soft natural top shadow behind jaw (local y < 108 -> canvas y < 848)
    t_top_sh = np.clip((108.0 - yy) / 55.0, 0.0, 1.0)
    t_top_sh = t_top_sh * t_top_sh * (3.0 - 2.0 * t_top_sh)
    for ch in range(3):
        base_rgb[:, :, ch] = base_rgb[:, :, ch] * (1.0 - 0.50 * t_top_sh) + under_chin_rgb[ch] * (0.50 * t_top_sh)

    # Crisp dark-brown anime outline along the exact left & right edges (width 4.5px, 0% white halo!)
    # Sample exact dark-brown neck outline color from clean mid-neck outline pixels
    ol_mask = (yy >= 95) & (yy <= 125) & (a > 230) & (lum < 95) & (np.abs(dist_edge - 2.0) < 3.5)
    outline_col = np.median(orig_neck_rgba[ol_mask, :3].astype(np.float32), axis=0) if np.any(ol_mask) else np.array([78.0, 32.0, 34.0], dtype=np.float32)
    print(f"Exact dark-brown neck outline RGB={np.round(outline_col, 1)}")

    # Outline stroke covers dist_edge in [0.0 .. 4.2], smoothly blending into inner peach skin over [3.8 .. 6.0]!
    # Fade outline softly near very bottom (inside collar, canvas y > 915) so it merges invisibly into torso!
    w_ol_y = np.clip((190.0 - yy) / 25.0, 0.0, 1.0)
    w_ol = np.clip((5.5 - dist_edge) / 2.2, 0.0, 1.0) * w_ol_y
    for ch in range(3):
        base_rgb[:, :, ch] = base_rgb[:, :, ch] * (1.0 - w_ol) + outline_col[ch] * w_ol

    # Vertical alpha envelope:
    # - Top: smooth feather canvas y = 746..766 (local y = 6..26, completely tucked behind face!)
    # - Bottom: 100% opaque down through standing collar to canvas y = 920 (local y = 180),
    #   then smooth C1 feather to 0 by canvas y = 958 (local y = 218, completely hidden inside collar!)
    a_top = np.clip((yy - 6.0) / 18.0, 0.0, 1.0)
    a_bot = np.clip((218.0 - yy) / 36.0, 0.0, 1.0)
    a_bot = a_bot * a_bot * (3.0 - 2.0 * a_bot)
    # Horizontal anti-aliased alpha: razor-crisp 1.5px ramp right at outer edge of dark-brown outline (dist_edge = -0.3 .. +1.2)!
    a_horiz = np.clip((dist_edge + 0.3) / 1.5, 0.0, 1.0)

    final_a = a_top * a_bot * a_horiz
    out[..., :3] = np.clip(np.round(base_rgb), 0, 255)
    out[..., 3] = np.clip(np.round(final_a * 255.0), 0, 255)
    out_u8 = out.astype(np.uint8)
    out_u8[out_u8[..., 3] < 8, :] = 0
    return bleed_rgb(out_u8, iters=5)


def defringe_white_outline_halo(rgba: np.ndarray, top_y_limit: int = 380) -> np.ndarray:
    """Restore full opacity on the accidentally top-faded inner trapezius/shoulders (x=155..495, y=26..75)
    and physically eliminate 100% of bright white anti-alias fringe outside the entire left & right
    dark-brown shoulder outlines -> 0% ghost haze & 0% white halo against dark purple hair!"""
    out = rgba.copy()
    rgb = out[..., :3].astype(np.float32)
    a = out[..., 3].astype(np.float32)
    H, W = a.shape
    yy, xx = np.mgrid[0:H, 0:W]

    # Step 1: Undo the accidental wide vertical top-fade (y=24..74 across x=155..495) that made the inner
    # sloping shoulders and their dark-brown outlines semi-transparent (alpha 20%..85%) over the dark hair!
    # Inside the real anatomical silhouette (a > 12, y >= 27), restore full opacity (255) everywhere EXCEPT
    # the narrow horizontal top cut inside the neck/collar base (x in [238..410], y in [26..42]) which gets
    # a clean 14px smooth feather strictly behind the standing navy collar!
    orig_lum = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
    # Reconstruct full silhouette mask: pixels that were dimmed by the wide top-fade (y in [26..78], x in [155..495])
    in_fade_zone = (yy >= 26) & (yy <= 78) & (xx >= 155) & (xx <= 495)
    # Every row inside the fade zone had its alpha multiplied by ~clip((y - 24)/50, 0, 1).
    # Undo that ramp safely for pixels belonging to the real torso/shoulder silhouette (a > 10)!
    ramp_est = np.clip((yy.astype(np.float32) - 24.0) / 50.0, 0.08, 1.0)
    a_unfade = np.where(in_fade_zone & (a > 8.0), np.clip(a / ramp_est, 0.0, 255.0), a)
    # Keep a crisp 1px AA edge along the sloping shoulder outline, and apply a clean vertical feather ONLY
    # across the flat neck-cut top inside the collar (x in [234..414], y in [26..40])!
    in_collar_neck_top = (xx >= 234) & (xx <= 414) & (yy < 44)
    # Smooth horizontal mask for the collar neck top fade (1 inside [242..406], 0 outside [226..422])
    wx_l = np.clip((xx.astype(np.float32) - 226.0) / 16.0, 0.0, 1.0)
    wx_r = np.clip((422.0 - xx.astype(np.float32)) / 16.0, 0.0, 1.0)
    w_neck_x = wx_l * wx_r
    wy_top = np.clip((yy.astype(np.float32) - 26.0) / 14.0, 0.0, 1.0)
    wy_top = wy_top * wy_top * (3.0 - 2.0 * wy_top)
    top_fade_mult = 1.0 - w_neck_x * (1.0 - wy_top)
    a = np.where(yy < 44, a_unfade * top_fade_mult, a_unfade)
    # Zero any stray faint dust above y=26
    a = np.where(yy < 26, 0.0, a)

    # Step 2: Physical white-background halo unmixing along ALL dark-brown shoulder/trapezius outlines!
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    lum = orig_lum

    # Exclude ONLY the flat neck-top feather inside the collar (no dark outline there)
    in_neck_fade = (xx >= 236) & (xx <= 412) & (yy < 44)
    dark_ol = (a > 140) & (lum < 125) & (~in_neck_fade)

    bg = a < 15
    dist_bg = ndimage.distance_transform_edt(~bg)
    near_dark_ol = ndimage.binary_dilation(dark_ol, iterations=5)
    outer_rim = (~bg) & (dist_bg <= 4.8) & near_dark_ol & (~in_neck_fade)

    if np.any(dark_ol):
        _, nearest_idx = ndimage.distance_transform_edt(~dark_ol, return_indices=True)
        ol_rgb = rgb[nearest_idx[0], nearest_idx[1]]
    else:
        ol_rgb = np.full_like(rgb, [78.0, 32.0, 34.0])

    inner_skin = (a > 240) & (lum > 180) & ((r - b) > 16) & (dist_bg > 6.0)
    dist_skin = ndimage.distance_transform_edt(~inner_skin)
    is_exterior = dist_bg < dist_skin

    fringe = outer_rim & is_exterior & (lum > 110)
    ol_lum = 0.299 * ol_rgb[..., 0] + 0.587 * ol_rgb[..., 1] + 0.114 * ol_rgb[..., 2]
    t_white = np.clip((255.0 - lum) / np.maximum(255.0 - ol_lum, 40.0), 0.0, 1.0)
    new_a = np.where(fringe, np.where((lum > 200) & (dist_bg <= 2.4), 0.0, np.minimum(a, t_white * 255.0)), a)
    aa_ext = outer_rim & is_exterior & (new_a > 0)
    new_rgb = rgb.copy()
    for ch in range(3):
        new_rgb[..., ch] = np.where(aa_ext, ol_rgb[..., ch], rgb[..., ch])

    print(f"Torso shoulder restore+defringe: fringe_px={int(fringe.sum())}, zeroed_crust={int((fringe & (new_a < 10)).sum())}")
    out[..., :3] = np.clip(np.round(new_rgb), 0, 255).astype(np.uint8)
    out[..., 3] = np.clip(np.round(new_a), 0, 255).astype(np.uint8)

    out[out[..., 3] < 10, :] = 0
    return bleed_rgb(out, iters=5)


def main() -> None:
    p_neck = V29_DIR / "neck_clean_v29.png"
    p_torso = V29_DIR / "torso_clean_v29.png"

    # Keep lossless backups once before overwriting
    if not (BAK_DIR / "neck_clean_v29.png").exists():
        Image.open(p_neck).save(BAK_DIR / "neck_clean_v29.png")
    if not (BAK_DIR / "torso_clean_v29.png").exists():
        Image.open(p_torso).save(BAK_DIR / "torso_clean_v29.png")

    orig_neck = np.array(Image.open(BAK_DIR / "neck_clean_v29.png").convert("RGBA"))
    orig_torso = np.array(Image.open(BAK_DIR / "torso_clean_v29.png").convert("RGBA"))

    clean_neck = build_pure_neck_cylinder(orig_neck)
    clean_torso = defringe_white_outline_halo(orig_torso)

    Image.fromarray(clean_neck, "RGBA").save(p_neck)
    Image.fromarray(clean_torso, "RGBA").save(p_torso)
    print(f"SAVED:\n  {p_neck}\n  {p_torso}")

    # Render 4-panel dark-purple-bg before/after QC sheet!
    dark_bg = (52, 46, 98, 255)
    def show_dark(arr, box):
        im = Image.fromarray(arr, "RGBA").crop(box)
        bg = Image.new("RGBA", im.size, dark_bg)
        return Image.alpha_composite(bg, im).convert("RGB")

    panels = [
        ("1. Neck BEFORE (Chin+Shoulders+WhiteHalo)", show_dark(orig_neck, (260, 0, 560, 320))),
        ("2. Neck AFTER (Pure Cylinder, 0 Halo!)",    show_dark(clean_neck, (260, 0, 560, 320))),
        ("3. Torso BEFORE (White Shoulder Halo)",     show_dark(orig_torso, (0, 0, 643, 280))),
        ("4. Torso AFTER (0 White Shoulder Halo!)",   show_dark(clean_torso, (0, 0, 643, 280))),
    ]
    pw, ph = 420, 360
    sheet = Image.new("RGB", (pw * 4, ph + 36), (24, 26, 34))
    dr = ImageDraw.Draw(sheet)
    for idx, (lbl, pic) in enumerate(panels):
        r = pic.resize((pw, int(round(pw * pic.height / pic.width))), Image.Resampling.LANCZOS)
        sheet.paste(r.crop((0, 0, pw, min(ph, r.height))), (idx * pw, 36))
        dr.rectangle([idx * pw, 0, (idx + 1) * pw, 36], fill=(44, 48, 64))
        dr.text((idx * pw + 8, 10), lbl, fill=(245, 248, 255))
    qc_p = V29_DIR / "qc_v29_neck_shoulders_defringed.png"
    sheet.save(qc_p)
    print("SAVED QC:", qc_p)


if __name__ == "__main__":
    main()
