r"""Assemble StarNeko V5 64-Layer (12 Front + 23 Mid + 29 Back) Complete Hair PSD (Commercial 64-Layer Hierarchy).

Places all 25 Head-2K (2048x2048) layers (F01..F12 + M101..M113) + 3 Occiput-2K layers (B401..B403)
rigidly onto the exact 2160x3840 StarNeko master canvas via master_registration.json (dx=0, dy=0),
and places all 10 Lower-Mid (M201..M210) + 26 Long Back-Hair (B101..B112, B201..B210, B301..B304)
layers onto 2160x3840 directly from 9:16 2K parts_bank/.

Outputs:
  - .\output\star_neko_v5_hair64\star_neko_v5_hair64_complete.psd (Cubism 5.3 native!)
  - .\output\star_neko_v5_hair64\qc_all_64_layers_atlas.png (Full 64-slot individual gallery)
  - .\output\star_neko_v5_hair64\qc_all_64_fullbody_proof.png (Original F0 vs 64-Layer Composite + Shift Stress Test)
"""
from __future__ import annotations
import os

import json
import sys
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFont

_SPLITTER_ROOT = Path(os.environ.get("LIVE2D_WORKSPACE", ".")) / r"comfyui-live2d-splitter"
if str(_SPLITTER_ROOT) not in sys.path:
    sys.path.insert(0, str(_SPLITTER_ROOT))

from core.psd_writer import PsdGroup, PsdLayer, inspect_psd, render_composite, write_psd

WS = Path(os.environ.get("LIVE2D_WORKSPACE", ".")) / r"output\star_neko_v5_hair64"
BANK = WS / "parts_bank"
REG = json.loads((WS / "master_registration.json").read_text(encoding="utf-8"))
F0_MASTER = Path(os.environ.get("LIVE2D_WORKSPACE", ".")) / r"output\star_neko_v4_full\F0_full_master.png"
F4_BALD = Path(os.environ.get("LIVE2D_WORKSPACE", ".")) / r"output\star_neko_v4_full\F4_clean_doll_base.png"

CANVAS_W, CANVAS_H = 2160, 3840
H0_BOX = tuple(REG["h0_in_2160x3840_box"])  # [509, 71, 1709, 1271]

HEAD_2K_SLOTS = {
    *(f"F{i:02d}" for i in range(1, 13)),
    *(f"M1{i:02d}" for i in range(1, 14)),
    "B401", "B402", "B403",
}

SLOT_LABELS: Dict[str, str] = {
    # Front 12
    "F01": "F01_呆毛_顶弧",
    "F02": "F02_呆毛_额前细丝",
    "F03": "F03_前发1_左中细束",
    "F04": "F04_前发1_正中M主束",
    "F05": "F05_前发1_右中细束",
    "F06": "F06_前发1_偏右次主束",
    "F07": "F07_前发3_左眉细挑束",
    "F08": "F08_前发3_左外主拱束",
    "F09": "F09_前发4_右眉细挑束",
    "F10": "F10_前发4_右外主拱束",
    "F11": "F11_前发底鬓_右脸内勾",
    "F12": "F12_前发底鬓_左脸内勾",
    # Upper Mid 13
    "M101": "M101_侧发_右外飘飞丝",
    "M102": "M102_侧发_右太阳穴窄竖",
    "M103": "M103_侧发_左外飘飞丝",
    "M104": "M104_侧发_左太阳穴窄竖",
    "M105": "M105_侧发_右C弧包脸",
    "M106": "M106_侧发_左C弧包脸",
    "M107": "M107_侧发_右外耳廓长鬓",
    "M108": "M108_侧发_右饱满主鬓墙",
    "M109": "M109_侧发_左饱满主鬓墙",
    "M110": "M110_侧发_左外耳廓长鬓",
    "M111": "M111_侧发_耳根发顶斜弧",
    "M112": "M112_侧发_左发缝底拱",
    "M113": "M113_侧发_右发缝底拱",
    # Lower Mid 10 (INV-masked)
    "M201": "M201_下侧发L1_锁骨内细丝",
    "M202": "M202_下侧发L2_锁骨竖垂束",
    "M203": "M203_下侧发L3_胸前主弯束",
    "M204": "M204_下侧发L4_外肩前S卷",
    "M205": "M205_下侧发L5_托底宽长墙",
    "M206": "M206_下侧发R1_锁骨内细丝",
    "M207": "M207_下侧发R2_锁骨竖垂束",
    "M208": "M208_下侧发R3_胸前主弯束",
    "M209": "M209_下侧发R4_外肩前S卷",
    "M210": "M210_下侧发R5_托底宽长墙",
    # Back G9 (12)
    "B101": "B101_后发组9_R1上肩弧卷",
    "B102": "B102_后发组9_R2外飘飞丝1",
    "B103": "B103_后发组9_R3远端飞丝2",
    "B104": "B104_后发组9_R4臂内竖S丝",
    "B105": "B105_后发组9_R5肩中蓬松卷",
    "B106": "B106_后发组9_R6肩翼主大卷",
    "B107": "B107_后发组9_L1上肩弧卷",
    "B108": "B108_后发组9_L2外飘飞丝1",
    "B109": "B109_后发组9_L3远端飞丝2",
    "B110": "B110_后发组9_L4臂内竖S丝",
    "B111": "B111_后发组9_L5肩中蓬松卷",
    "B112": "B112_后发组9_L6肩翼主大卷",
    # Back G10 (10)
    "B201": "B201_后发组10_R1袖后大S波",
    "B202": "B202_后发组10_R2长尾细卷1",
    "B203": "B203_后发组10_R3最外飘尾2",
    "B204": "B204_后发组10_R4肘外大波",
    "B205": "B205_后发组10_R5下腰宽主波",
    "B206": "B206_后发组10_L1袖后大S波",
    "B207": "B207_后发组10_L2长尾细卷1",
    "B208": "B208_后发组10_L3最外飘尾2",
    "B209": "B209_后发组10_L4肘外大波",
    "B210": "B210_后发组10_L5下腰宽主波",
    # Back G11 (4)
    "B301": "B301_后发组11_L外深底帘",
    "B302": "B302_后发组11_R外深底帘",
    "B303": "B303_后发组11_L中极深底帘",
    "B304": "B304_后发组11_R中极深底帘",
    # Back Occiput (3)
    "B401": "B401_后脑勺_外轮廓描边",
    "B402": "B402_后脑勺_滚动发旋纹路",
    "B403": "B403_后脑勺_3D渐变球底",
}


def _resize_rgba_clean(im: Image.Image, target_wh: Tuple[int, int]) -> Image.Image:
    """Resize straight-alpha RGBA via premultiplied channels + transparent color-bleed to prevent Lanczos halos."""
    arr = np.array(im.convert("RGBA"), dtype=np.float32)
    a = arr[..., 3:4] / 255.0
    pm = arr[..., :3] * a
    pm_im = Image.fromarray(np.clip(np.round(pm), 0, 255).astype(np.uint8), mode="RGB").resize(target_wh, Image.Resampling.LANCZOS)
    a_im = Image.fromarray(np.clip(np.round(arr[..., 3]), 0, 255).astype(np.uint8), mode="L").resize(target_wh, Image.Resampling.LANCZOS)
    pm_r = np.array(pm_im, dtype=np.float32)
    a_r = np.array(a_im, dtype=np.float32)
    af = a_r / 255.0
    out = np.zeros((target_wh[1], target_wh[0], 4), dtype=np.uint8)
    valid = a_r > 8.0
    rgb = np.zeros_like(pm_r)
    rgb[valid] = np.clip(pm_r[valid] / np.maximum(af[valid, None], 1e-3), 0.0, 255.0)
    out[..., :3] = np.round(rgb).astype(np.uint8)
    out[..., 3] = np.where(valid, np.round(a_r), 0).astype(np.uint8)
    # 3px outward color bleed into transparent border pixels for clean Cubism/OpenGL sampling
    from scipy import ndimage
    opaque = out[..., 3] > 20
    if np.any(opaque):
        rim = ndimage.binary_dilation(opaque, iterations=3) & (~opaque)
        if np.any(rim):
            _, inds = ndimage.distance_transform_edt(~opaque, return_indices=True)
            out[rim, :3] = out[inds[0][rim], inds[1][rim], :3]
    return Image.fromarray(out, mode="RGBA")


def load_on_master_canvas(slot: str) -> np.ndarray:
    fp = BANK / f"{slot}.png"
    if not fp.exists():
        raise FileNotFoundError(f"Missing parts_bank layer: {fp}")
    im = Image.open(fp).convert("RGBA")
    if slot in HEAD_2K_SLOTS:
        x0, y0, x1, y1 = H0_BOX
        resized = _resize_rgba_clean(im, (x1 - x0, y1 - y0))
        canv = Image.new("RGBA", (CANVAS_W, CANVAS_H), (0, 0, 0, 0))
        canv.paste(resized, (x0, y0))
        return np.array(canv, dtype=np.uint8)
    else:
        if im.size != (CANVAS_W, CANVAS_H):
            im = _resize_rgba_clean(im, (CANVAS_W, CANVAS_H))
        return np.array(im, dtype=np.uint8)


def make_layer(slot: str, clip: bool = False) -> PsdLayer:
    return PsdLayer(name=SLOT_LABELS[slot], rgba=load_on_master_canvas(slot), blend="norm", opacity=255, clip=clip)


def build_psd_and_qc(qc_only: bool = False) -> None:
    assert len(SLOT_LABELS) == 64
    missing = [s for s in SLOT_LABELS if not (BANK / f"{s}.png").exists()]
    if missing:
        raise SystemExit(f"Cannot assemble 64-layer PSD yet; missing {len(missing)} slots: {missing}")

    if not qc_only:
        # Commercial top-to-bottom PsdGroup hierarchy (children order = top-to-bottom in Photoshop/Cubism!)
        front_group = PsdGroup(
            name="前发_12层",
            children=[
                PsdGroup(name="呆毛_2", children=[make_layer("F01"), make_layer("F02")]),
                PsdGroup(name="前发1_中刘海_4", children=[make_layer("F04"), make_layer("F03"), make_layer("F05"), make_layer("F06")]),
                PsdGroup(name="前发3_左外刘海_2", children=[make_layer("F07"), make_layer("F08")]),
                PsdGroup(name="前发4_右外刘海_2", children=[make_layer("F09"), make_layer("F10")]),
                PsdGroup(name="前发底鬓_2", children=[make_layer("F11"), make_layer("F12")]),
            ],
        )
        mid_upper_group = PsdGroup(
            name="侧发_上中发_13层",
            children=[
                make_layer("M101"), make_layer("M102"), make_layer("M103"), make_layer("M104"),
                make_layer("M105"), make_layer("M106"), make_layer("M107"), make_layer("M108"),
                make_layer("M109"), make_layer("M110"), make_layer("M111"),
                PsdGroup(name="发缝底拱_0物理_2", children=[make_layer("M112"), make_layer("M113")]),
            ],
        )
        mid_lower_group = PsdGroup(
            name="下侧发_INV反遮罩_10层",
            children=[
                PsdGroup(name="左下侧发_5", children=[make_layer(f"M20{i}") for i in range(1, 6)]),
                PsdGroup(name="右下侧发_5", children=[make_layer(f"M20{i}") for i in range(6, 10)] + [make_layer("M210")]),
            ],
        )
        back_group = PsdGroup(
            name="后发_29层",
            children=[
                PsdGroup(name="组9_肩侧外卷_12", children=[make_layer(f"B1{i:02d}") for i in range(1, 13)]),
                PsdGroup(name="组10_中深长波_10", children=[make_layer(f"B2{i:02d}") for i in range(1, 11)]),
                PsdGroup(name="组11_最深底帘_4", children=[make_layer(f"B30{i}") for i in range(1, 5)]),
                PsdGroup(
                    name="后脑勺_3D滚动球_3",
                    children=[
                        make_layer("B401"),
                        make_layer("B402", clip=True),  # Clipped to B403 smooth sphere base!
                        make_layer("B403"),
                    ],
                ),
            ],
        )

        psd_path = WS / "star_neko_v5_hair64_complete.psd"
        root_groups = [front_group, mid_upper_group, mid_lower_group, back_group]
        write_psd(str(psd_path), CANVAS_W, CANVAS_H, root_groups)
        info = inspect_psd(str(psd_path))
        print(f"[PSD] Wrote {psd_path} ({psd_path.stat().st_size / 1e6:.1f} MB), inspect: {info}")

    # Render 8x8 Atlas of all 64 atomic layers
    all_slots = list(SLOT_LABELS.keys())
    cols, rows = 8, 8
    tw, th = 220, 260
    atlas = Image.new("RGB", (cols * (tw + 8) + 8, rows * (th + 26 + 8) + 8), (18, 22, 32))
    dr = ImageDraw.Draw(atlas)
    try:
        font = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 12)
    except Exception:
        font = ImageFont.load_default()
    cb = Image.new("RGBA", (tw, th), (44, 50, 64, 255))
    cbd = ImageDraw.Draw(cb)
    for y in range(0, th, 16):
        for x in range(0, tw, 16):
            if ((x // 16) + (y // 16)) % 2 == 0:
                cbd.rectangle((x, y, x + 15, y + 15), fill=(58, 66, 82, 255))

    for idx, sl in enumerate(all_slots):
        im = Image.open(BANK / f"{sl}.png").convert("RGBA")
        a = np.array(im)[..., 3]
        ys, xs = np.nonzero(a > 20)
        tile = cb.copy()
        if ys.size > 0:
            pad = 16
            x0, y0 = max(0, int(xs.min()) - pad), max(0, int(ys.min()) - pad)
            x1, y1 = min(im.width, int(xs.max()) + pad), min(im.height, int(ys.max()) + pad)
            cr = im.crop((x0, y0, x1, y1))
            sc = min((tw - 10) / max(1, cr.width), (th - 10) / max(1, cr.height))
            nw, nh = max(1, int(cr.width * sc)), max(1, int(cr.height * sc))
            tile.alpha_composite(cr.resize((nw, nh), Image.Resampling.LANCZOS), ((tw - nw) // 2, (th - nh) // 2))
        r, c = divmod(idx, cols)
        px, py = 8 + c * (tw + 8), 8 + r * (th + 34)
        dr.text((px + 3, py + 5), SLOT_LABELS[sl][:18], fill=(235, 245, 255), font=font)
        atlas.paste(tile.convert("RGB"), (px, py + 26))
    atlas_v2 = WS / "qc_all_64_layers_atlas_v2.png"
    atlas.save(atlas_v2)
    try:
        atlas.save(WS / "qc_all_64_layers_atlas.png")
    except OSError:
        pass

    # Full-body Composite Proof: Original F0 | Back 29 + Bald Body + MidLo 10 + MidUp 13 + Front 12 | Hair-Only 64
    f0 = Image.open(F0_MASTER).convert("RGBA").resize((CANVAS_W, CANVAS_H), Image.Resampling.LANCZOS)
    bald = Image.open(F4_BALD).convert("RGBA").resize((CANVAS_W, CANVAS_H), Image.Resampling.LANCZOS)
    from starneko_v5_cherrypick_bank import matte_white_bg_clean
    bald_rgba = Image.fromarray(matte_white_bg_clean(bald.convert("RGB"), punch_holes=False), mode="RGBA")

    def comp_slots(slots_bottom_to_top: List[str]) -> Image.Image:
        out = Image.new("RGBA", (CANVAS_W, CANVAS_H), (0, 0, 0, 0))
        b403_alpha = None
        for sl in slots_bottom_to_top:
            arr = load_on_master_canvas(sl)
            if sl == "B403":
                b403_alpha = arr[..., 3].astype(np.float32)
            elif sl == "B402" and b403_alpha is not None:
                arr = arr.copy()
                arr[..., 3] = np.clip(arr[..., 3].astype(np.float32) * b403_alpha / 255.0, 0, 255).astype(np.uint8)
            out.alpha_composite(Image.fromarray(arr, mode="RGBA"))
        return out

    back_order = (
        ["B403", "B402", "B401"]
        + ["B304", "B303", "B302", "B301"]
        + [f"B2{i:02d}" for i in range(10, 0, -1)]
        + [f"B1{i:02d}" for i in range(12, 0, -1)]
    )
    midlo_order = ["M210"] + [f"M20{i}" for i in range(9, 0, -1)]
    midup_order = ["M113", "M112", "M111", "M110", "M107", "M109", "M108", "M106", "M105", "M104", "M102", "M103", "M101"]
    front_order = ["F12", "F11", "F10", "F08", "F09", "F07", "F06", "F05", "F03", "F04", "F02", "F01"]

    back_im = comp_slots(back_order)
    midlo_im = comp_slots(midlo_order)
    midup_im = comp_slots(midup_order)
    front_im = comp_slots(front_order)

    # Full scene over white: Back29 -> BaldDoll -> MidLo10 -> MidUp13 -> Front12
    full_scene = Image.new("RGBA", (CANVAS_W, CANVAS_H), (255, 255, 255, 255))
    full_scene.alpha_composite(back_im)
    full_scene.alpha_composite(bald_rgba)
    full_scene.alpha_composite(midlo_im)
    full_scene.alpha_composite(midup_im)
    full_scene.alpha_composite(front_im)

    hair_only = Image.new("RGBA", (CANVAS_W, CANVAS_H), (255, 255, 255, 255))
    hair_only.alpha_composite(back_im)
    hair_only.alpha_composite(midlo_im)
    hair_only.alpha_composite(midup_im)
    hair_only.alpha_composite(front_im)

    # Also simulate 3D head-turn parallax stress-shift (Front +22px, MidUp +14px, MidLo +8px, Back -26px) to verify ZERO gaps!
    def shift_im(im: Image.Image, dx: int, dy: int = 0) -> Image.Image:
        out = Image.new("RGBA", im.size, (0, 0, 0, 0))
        out.paste(im, (dx, dy))
        return out

    stress_scene = Image.new("RGBA", (CANVAS_W, CANVAS_H), (255, 255, 255, 255))
    stress_scene.alpha_composite(shift_im(back_im, -28, 4))
    stress_scene.alpha_composite(bald_rgba)
    stress_scene.alpha_composite(shift_im(midlo_im, 10, 0))
    stress_scene.alpha_composite(shift_im(midup_im, 16, 0))
    stress_scene.alpha_composite(shift_im(front_im, 24, 0))

    pw, ph = 480, 854
    proof = Image.new("RGB", (pw * 4 + 50, ph + 46), (18, 22, 32))
    pdr = ImageDraw.Draw(proof)
    for i, (ttl, pim) in enumerate([
        ("Original Uncut F0 Master", f0.convert("RGB")),
        ("All 64 Layers Over Bald Doll", full_scene.convert("RGB")),
        ("All 64 Layers Alone (#FFF)", hair_only.convert("RGB")),
        ("3D Parallax Stress Test (F+24 / B-28)", stress_scene.convert("RGB")),
    ]):
        px = 10 + i * (pw + 10)
        pdr.text((px + 6, 12), ttl, fill=(235, 245, 255), font=font)
        proof.paste(pim.resize((pw, ph), Image.Resampling.LANCZOS), (px, 38))
    proof_v2 = WS / "qc_all_64_fullbody_proof_v2.png"
    proof.save(proof_v2)
    try:
        proof.save(WS / "qc_all_64_fullbody_proof.png")
    except OSError:
        pass
    print(f"[QC] Saved {atlas_v2} and {proof_v2}")


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--qc-only", action="store_true")
    args = ap.parse_args()
    build_psd_and_qc(qc_only=args.qc_only)
