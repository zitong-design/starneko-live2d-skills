"""Re-matte all 64 StarNeko hair layers with physics local-color white defringe & run 400% zoom + pixel audit."""
import json
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

from starneko_v5_cherrypick_bank import extract_cherrypick_manifest, matte_white_bg_clean, WS, RAW_DIR, BANK_DIR

manifests = [
    WS / "manifest_front12_final.json",
    WS / "manifest_mid_upper13_v1.json",
    WS / "manifest_mid_lower10_final.json",
    WS / "manifest_back_g9_12_final.json",
    WS / "manifest_back_g10_10_final.json",
    WS / "manifest_back_g11_4_final.json",
]

for m in manifests:
    print(f"=== Re-matting {m.name} ===", flush=True)
    extract_cherrypick_manifest(m)

# Also re-matte B401 (rim line) and B403 (smooth occiput sphere) cleanly; keep spotless B402 from build_clean_b402.py!
for slot, src_name in [
    ("B401", "BOCC_3_B401_rim_line_c0.png"),
    ("B403", "BOCC_1_B403_sphere_base_c0.png"),
]:
    rgba = matte_white_bg_clean(Image.open(RAW_DIR / src_name), white_thresh=236, punch_holes=False)
    Image.fromarray(rgba, mode="RGBA").save(BANK_DIR / f"{slot}.png")
    print(f"  [re-matte] {slot} <- {src_name}, fg_px={int((rgba[...,3]>20).sum())}", flush=True)

# Audit ALL 64 layers for ANY surviving neutral-white pixels (alpha > 30, min_rgb >= 235, chroma <= 18)
print("\n=== ALL-64 WHITE-PIXEL RESIDUE AUDIT ===")
report = []
for fp in sorted(BANK_DIR.glob("*.png")):
    arr = np.array(Image.open(fp).convert("RGBA"))
    a = arr[..., 3]
    rgb = arr[..., :3].astype(np.int16)
    cmin = rgb.min(axis=-1)
    chroma = rgb.max(axis=-1) - cmin
    fg = a > 30
    fg_cnt = int(fg.sum())
    white_res = fg & (cmin >= 235) & (chroma <= 18)
    w_cnt = int(white_res.sum())
    # Also check outer 2px rim specifically for pale gray-white fringe (cmin >= 200, chroma <= 22)
    fg_er = ndimage.binary_erosion(fg, iterations=2)
    rim = fg & (~fg_er)
    rim_pale = rim & (cmin >= 205) & (chroma <= 22)
    rp_cnt = int(rim_pale.sum())
    report.append((w_cnt, rp_cnt, fp.stem, fg_cnt))

report.sort(reverse=True)
total_white = sum(r[0] for r in report)
total_rim_pale = sum(r[1] for r in report)
print(f"Total neutral-white residue pixels across ALL 64 layers: {total_white} | Total outer-rim pale pixels: {total_rim_pale}")
for w_cnt, rp_cnt, name, fg_cnt in report[:12]:
    print(f"  {name:5s}: white_res={w_cnt:5d}, rim_pale={rp_cnt:5d}, fg={fg_cnt:7d}")

# Render 400% zoom AFTER fix on the exact same 8 strands for direct before/after verification
slots = ["F04", "F08", "M109", "M110", "M204", "B106", "B112", "B208"]
out = Image.new("RGB", (4 * 420 + 20, 2 * 420 + 20), (18, 22, 30))
dr = ImageDraw.Draw(out)
for i, s in enumerate(slots):
    im = Image.open(BANK_DIR / f"{s}.png").convert("RGBA")
    arr = np.array(im)
    ys, xs = np.nonzero(arr[..., 3] > 20)
    cy, cx = int(np.median(ys)), int(np.median(xs))
    half = 95
    cr = im.crop((max(0, cx - half), max(0, cy - half), min(im.width, cx + half), min(im.height, cy + half))).resize(
        (400, 400), Image.Resampling.NEAREST
    )
    bg = Image.new("RGBA", (400, 400), (20, 24, 36, 255))
    bg.alpha_composite(cr)
    r, c = divmod(i, 4)
    out.paste(bg.convert("RGB"), (10 + c * 420, 10 + r * 420))
    dr.text((14 + c * 420, 14 + r * 420), f"{s} (AFTER)", fill=(80, 255, 160))
out.save(WS / "qc_zoom400_after_fix.png")
print("Saved qc_zoom400_after_fix.png")
