r"""StarNeko V6 Zero-Clone 64-Layer Physical Erase-Peel Engine (Plan B).

Eliminates ALL cross-shell and within-group hair cloning (影分身 / 重影) while preserving
a commercial 64-layer hair architecture (12 Front + 23 Mid + 29 Back):
  - Wave 1 (Front/UpperMid 7 cloned slots): F03, F06, F09, M104, M105, M106, M111
    Generated on physically masked H0 / P_H1 canvases where kept neighbors are erased to #FFFFFF!
  - Wave 2 (LowerMid 10 slots M201..M210):
    Strictly confined to front collarbone/shoulder zone x in [520..1060] on 1536x2730 canvas
    (outer back-hair wings physically erased to #FFFFFF so M2 NEVER steals back-hair curls!).
    Sequential physical erase-peel across 5 distinct anatomical pairs!
  - Wave 3 (Back G9 [6 rebuilt] + G10 [8 rebuilt] + G11 [4 rebuilt]):
    True set-difference sequential physical erase-peel on:
      * P_F1 \ P_F2 (outermost G9 curl ring ONLY -> B101/B107, B105/B111, B106/B112)
      * P_F2 \ P_F3 (mid-depth G10 wave ring ONLY -> B201/B206, B203/B208, B204/B209, B205/B210)
      * P_F3        (deepest G11 4 vertical curtains -> B301..B304)
  - Wave audit:
    Hard 64x64 pairwise IoU & cross-shell ghosting audit + 3-shell parallax stress test!
"""
from __future__ import annotations
import os

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage

sys.path.insert(0, str(Path(os.environ.get("LIVE2D_WORKSPACE", ".")) / r"live2d-forward-gen"))
from gflow.cdp import FlowCDPBackend
from starneko_v5_cherrypick_bank import matte_white_bg_clean

WS = Path(os.environ.get("LIVE2D_WORKSPACE", ".")) / r"output\star_neko_v5_hair64"
BANK = WS / "parts_bank"
BAK = WS / "parts_bank_v11_bak"
RAW_V5 = WS / "raw_sheets"
RAW_V6 = WS / "raw_v6_exclusive"
MASKED_REFS = WS / "masked_refs_v6"
FLOW_DL = WS / "_flow_dl_v6"
STAGE_DIR = Path.home() / ".gflow" / "v6_exclusive64"

H0_MASTER = Path(os.environ.get("LIVE2D_WORKSPACE", ".")) / r"output\star_neko_v4_head_poc\H0_head_master.png"
F0_MASTER = Path(os.environ.get("LIVE2D_WORKSPACE", ".")) / r"output\star_neko_v4_full\F0_full_master.png"
FLOW_URL = "https://flow.google.com/project/9d9d9b0e-9e65-4afc-aeef-8ee8bcee7de3"

for _d in (RAW_V6, MASKED_REFS, FLOW_DL, STAGE_DIR):
    _d.mkdir(parents=True, exist_ok=True)

STYLE_LOCK_V6 = (
    "Match the exact anime art style, razor-sharp thin dark-indigo outlines, luminous blue-purple-to-lavender-pink "
    "cel-shaded hair gradient, crisp glossy highlights, and pure flat solid #FFFFFF white background. "
    "LOCK EVERY SINGLE PIXEL COORDINATE, scale, and framing 100% IDENTICALLY (ZERO zoom, ZERO shift, ZERO re-centering). "
    "CRITICAL RULE: ONLY isolate and cleanly complete the hair inside the visible non-white regions of the input image! "
    "NEVER invent, regenerate, or restore hair in areas that are already pure #FFFFFF white in the input image! "
    "Every output hair strand must have 100% CLOSED clean dark outlines all around and a smooth naturally tapered root."
)


def load_rgb(path: Path, size: Optional[Tuple[int, int]] = None) -> np.ndarray:
    im = Image.open(path).convert("RGB")
    if size is not None and im.size != size:
        im = im.resize(size, Image.Resampling.LANCZOS)
    return np.array(im, dtype=np.uint8)


def load_bank_rgba(slot: str) -> np.ndarray:
    return np.array(Image.open(BANK / f"{slot}.png").convert("RGBA"), dtype=np.uint8)


def save_bank_rgba(slot: str, rgba: np.ndarray) -> None:
    Image.fromarray(rgba, mode="RGBA").save(BANK / f"{slot}.png")


def prep_ref_jpg(src_path: Path, tag: str) -> Path:
    im = Image.open(src_path).convert("RGB")
    w, h = im.size
    if max(w, h) > 1536:
        s = 1536.0 / max(w, h)
        im = im.resize((int(round(w * s)), int(round(h * s))), Image.Resampling.LANCZOS)
    out = STAGE_DIR / f"{tag}.jpg"
    im.save(out, format="JPEG", quality=96)
    return out


def erase_mask_to_white(img_rgb: np.ndarray, mask_bool: np.ndarray, dilate_px: int = 4, feather_px: float = 2.0) -> np.ndarray:
    """Physically erase masked pixels to pure #FFFFFF white so Flow literally cannot see/clone them."""
    m = mask_bool.copy()
    if dilate_px > 0 and np.any(m):
        m = ndimage.binary_dilation(m, iterations=dilate_px)
    w = m.astype(np.float32)
    if feather_px > 0 and np.any(m):
        w = np.clip(ndimage.gaussian_filter(w, sigma=feather_px), 0.0, 1.0)
        w = np.where(m, 1.0, w)
    out = img_rgb.astype(np.float32) * (1.0 - w[..., None]) + 255.0 * w[..., None]
    return np.clip(np.round(out), 0, 255).astype(np.uint8)


def keep_only_box_mask(h: int, w: int, boxes: Sequence[Tuple[int, int, int, int]]) -> np.ndarray:
    """Return boolean mask of pixels OUTSIDE all kept boxes (to erase to pure white)."""
    keep = np.zeros((h, w), dtype=bool)
    for x0, y0, x1, y1 in boxes:
        keep[max(0, y0):min(h, y1), max(0, x0):min(w, x1)] = True
    return ~keep


def make_ghost_focus_ref(
    base_rgb: np.ndarray,
    target_boxes: Sequence[Tuple[int, int, int, int]],
    erased_mask: Optional[np.ndarray] = None,
    ghost_src_rgb: Optional[np.ndarray] = None,
    ghost_strength: float = 0.14,
) -> np.ndarray:
    """Create a 1:1 scale-locked reference for Nano Banana 2.1:
      - Inside target_boxes (minus erased_mask): 100% vivid original color hair!
      - Inside erased_mask: 100% pure #FFFFFF white (already extracted / forbidden)!
      - Outside target_boxes: 14% faint desaturated ghost silhouette as 1:1 spatial scale ruler
        so Flow NEVER zooms, NEVER re-centers, and tapers roots smoothly toward the crown!
    """
    h, w, _ = base_rgb.shape
    g_src = (ghost_src_rgb if ghost_src_rgb is not None else base_rgb).astype(np.float32)
    lum = (0.299 * g_src[..., 0] + 0.587 * g_src[..., 1] + 0.114 * g_src[..., 2])[..., None]
    ghost = lum * ghost_strength + 255.0 * (1.0 - ghost_strength)

    focus = np.zeros((h, w), dtype=np.float32)
    for x0, y0, x1, y1 in target_boxes:
        focus[max(0, y0):min(h, y1), max(0, x0):min(w, x1)] = 1.0
    focus = np.clip(ndimage.gaussian_filter(focus, sigma=6.0), 0.0, 1.0)

    out = base_rgb.astype(np.float32) * focus[..., None] + ghost * (1.0 - focus[..., None])
    if erased_mask is not None and np.any(erased_mask):
        em = ndimage.binary_dilation(erased_mask, iterations=3).astype(np.float32)
        em = np.clip(ndimage.gaussian_filter(em, sigma=2.0), 0.0, 1.0)
        em = np.where(erased_mask, 1.0, em)
        out = out * (1.0 - em[..., None]) + 255.0 * em[..., None]
    return np.clip(np.round(out), 0, 255).astype(np.uint8)


def split_left_right_rgba(rgba: np.ndarray, split_x: int, pad_x: int = 0) -> Tuple[np.ndarray, np.ndarray]:
    """Split a symmetrical non-touching 2-strand sheet into Left RGBA and Right RGBA."""
    h, w, _ = rgba.shape
    mask = rgba[..., 3] > 20
    lbl, n = ndimage.label(ndimage.binary_closing(mask, iterations=2))
    left = np.zeros_like(rgba)
    right = np.zeros_like(rgba)
    for k in range(1, n + 1):
        comp = (lbl == k) & mask
        if int(comp.sum()) < 220:
            continue
        ys, xs = np.nonzero(comp)
        cx = float(xs.mean())
        if cx < split_x:
            left[comp] = rgba[comp]
        else:
            right[comp] = rgba[comp]
    # Re-apply 3px transparent RGB bleed so split edges never sample black
    for arr in (left, right):
        op = arr[..., 3] > 20
        arr[~op, :3] = 0
        if np.any(op):
            rim = ndimage.binary_dilation(op, iterations=3) & (~op)
            if np.any(rim):
                _, bi = ndimage.distance_transform_edt(~op, return_indices=True)
                arr[rim, :3] = arr[bi[0][rim], bi[1][rim], :3]
    return left, right


def extract_box_island(rgba: np.ndarray, x0: int, y0: int, x1: int, y1: int, min_area: int = 250) -> np.ndarray:
    """Keep all connected islands whose centroid lies inside [x0..x1, y0..y1]."""
    h, w, _ = rgba.shape
    mask = rgba[..., 3] > 20
    lbl, n = ndimage.label(ndimage.binary_closing(mask, iterations=2))
    out = np.zeros_like(rgba)
    for k in range(1, n + 1):
        comp = (lbl == k) & mask
        if int(comp.sum()) < min_area:
            continue
        ys, xs = np.nonzero(comp)
        cx, cy = float(xs.mean()), float(ys.mean())
        if x0 <= cx <= x1 and y0 <= cy <= y1:
            out[comp] = rgba[comp]
    # Hard clip tiny stray debris far outside padded zone
    hard = np.zeros((h, w), dtype=bool)
    hard[max(0, y0 - 80):min(h, y1 + 80), max(0, x0 - 80):min(w, x1 + 80)] = True
    out[~hard] = 0
    op = out[..., 3] > 20
    out[~op, :3] = 0
    if np.any(op):
        rim = ndimage.binary_dilation(op, iterations=3) & (~op)
        if np.any(rim):
            _, bi = ndimage.distance_transform_edt(~op, return_indices=True)
            out[rim, :3] = out[bi[0][rim], bi[1][rim], :3]
    return out


def compute_max_iou(cand_rgba: np.ndarray, forbidden_masks: Dict[str, np.ndarray]) -> Tuple[float, str]:
    cm = cand_rgba[..., 3] > 40
    ca = int(cm.sum())
    if ca < 150:
        return 1.0, "EMPTY"
    worst_iou, worst_name = 0.0, ""
    for name, fm in forbidden_masks.items():
        inter = int((cm & fm).sum())
        if inter == 0:
            continue
        union = int((cm | fm).sum())
        iou = inter / max(1, union)
        if iou > worst_iou:
            worst_iou, worst_name = iou, name
    return worst_iou, worst_name


def run_flow_step(
    backend: FlowCDPBackend,
    step_id: str,
    ref_path: Path,
    prompt: str,
    aspect_ratio: str,
    target_wh: Tuple[int, int],
    count: int = 2,
    force: bool = False,
    max_retries: int = 3,
) -> List[Path]:
    cached = [RAW_V6 / f"{step_id}_c{i}.png" for i in range(count)]
    if all(p.exists() for p in cached) and not force:
        print(f"  [cache] {step_id} ({count} cands) -> skip Flow", flush=True)
        return cached

    ref_jpg = prep_ref_jpg(ref_path, step_id)
    dl_sub = FLOW_DL / step_id
    dl_sub.mkdir(parents=True, exist_ok=True)
    last_err: Optional[Exception] = None
    for attempt in range(1, max_retries + 1):
        t0 = time.time()
        print(f"  [Flow] {step_id} ({aspect_ratio} 2k x{count}) attempt {attempt}/{max_retries} ...", flush=True)
        try:
            res = backend.generate(
                kind="i2i",
                prompt=prompt,
                output_dir=dl_sub,
                aspect_ratio=aspect_ratio,
                model="banana2.1",
                count=count,
                image_paths=[str(ref_jpg)],
                thinking_level="high",
                image_size="2k",
                timeout=260.0,
            )
            outs = res.get("output_paths") or []
            if not outs:
                raise RuntimeError(f"Empty outputs for {step_id}: {res}")
            saved: List[Path] = []
            for ci, op in enumerate(outs[:count]):
                im = Image.open(op).convert("RGB")
                if im.size != target_wh:
                    im = im.resize(target_wh, Image.Resampling.LANCZOS)
                dst = RAW_V6 / f"{step_id}_c{ci}.png"
                im.save(dst, format="PNG")
                saved.append(dst)
            print(f"  [Flow] {step_id} DONE in {time.time() - t0:.1f}s -> {[p.name for p in saved]}", flush=True)
            return saved
        except Exception as exc:
            last_err = exc
            print(f"  [Flow] {step_id} attempt {attempt} FAILED: {exc}", flush=True)
            time.sleep(5.0)
    raise RuntimeError(f"{step_id} failed after {max_retries} attempts: {last_err}")


def pick_best_pair(
    cands: List[Path],
    splitter: Callable[[np.ndarray], Dict[str, np.ndarray]],
    forbidden_by_slot: Dict[str, Dict[str, np.ndarray]],
    min_area: int = 800,
    max_area: int = 160000,
) -> Dict[str, np.ndarray]:
    """Evaluate all candidates, matte with zero-white-fringe physics defringe, pick lowest-IoU clean candidate per slot!"""
    best_per_slot: Dict[str, Tuple[float, np.ndarray, str]] = {}
    for cp in cands:
        rgba = matte_white_bg_clean(Image.open(cp).convert("RGB"))
        parts = splitter(rgba)
        for sl, arr in parts.items():
            area = int((arr[..., 3] > 40).sum())
            iou, wname = compute_max_iou(arr, forbidden_by_slot.get(sl, {}))
            # Score: prioritize IoU < 0.25 and healthy area inside [min_area, max_area]
            pen = 0.0
            if area < min_area:
                pen += 5.0 + (min_area - area) / max(min_area, 1)
            if area > max_area:
                pen += 2.0 + (area - max_area) / max(max_area, 1)
            score = iou * 10.0 + pen
            print(f"    cand {cp.name} -> {sl}: area={area:6d} max_iou={iou:.3f} (vs {wname or 'none'}) score={score:.2f}")
            if sl not in best_per_slot or score < best_per_slot[sl][0]:
                best_per_slot[sl] = (score, arr, f"{cp.name} iou={iou:.3f} a={area}")
    chosen: Dict[str, np.ndarray] = {}
    for sl, (sc, arr, info) in best_per_slot.items():
        print(f"  => PICKED {sl}: {info}")
        chosen[sl] = arr
    return chosen


def save_qc_strip(slots: Sequence[str], out_path: Path, title: str) -> None:
    tw, th = 260, 340
    cols = min(5, len(slots))
    rows = (len(slots) + cols - 1) // cols
    hdr = 30
    canvas = Image.new("RGB", (cols * (tw + 8) + 8, rows * (th + hdr + 8) + 38), (18, 22, 32))
    dr = ImageDraw.Draw(canvas)
    try:
        font = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 13)
    except Exception:
        font = ImageFont.load_default()
    dr.text((10, 8), title, fill=(240, 246, 255), font=font)
    cb = Image.new("RGBA", (tw, th), (42, 48, 62, 255))
    cbd = ImageDraw.Draw(cb)
    for y in range(0, th, 16):
        for x in range(0, tw, 16):
            if ((x // 16) + (y // 16)) % 2 == 0:
                cbd.rectangle((x, y, x + 15, y + 15), fill=(56, 64, 80, 255))
    for i, sl in enumerate(slots):
        im = Image.open(BANK / f"{sl}.png").convert("RGBA")
        a = np.array(im)[..., 3]
        ys, xs = np.nonzero(a > 24)
        tile = cb.copy()
        px_cnt = int(ys.size)
        if px_cnt > 0:
            p = 18
            x0, y0 = max(0, int(xs.min()) - p), max(0, int(ys.min()) - p)
            x1, y1 = min(im.width, int(xs.max()) + p), min(im.height, int(ys.max()) + p)
            cr = im.crop((x0, y0, x1, y1))
            sc = min((tw - 10) / max(cr.width, 1), (th - 10) / max(cr.height, 1))
            cr_r = cr.resize((max(1, int(cr.width * sc)), max(1, int(cr.height * sc))), Image.Resampling.LANCZOS)
            tile.alpha_composite(cr_r, ((tw - cr_r.width) // 2, (th - cr_r.height) // 2))
        r, c = divmod(i, cols)
        ox = 8 + c * (tw + 8)
        oy = 36 + r * (th + hdr + 8)
        dr.rectangle((ox, oy, ox + tw, oy + hdr), fill=(36, 42, 58))
        dr.text((ox + 6, oy + 6), f"{sl} ({px_cnt:,} px)", fill=(235, 245, 255), font=font)
        canvas.paste(tile.convert("RGB"), (ox, oy + hdr))
    canvas.save(out_path)
    print(f"[QC] Saved {out_path} ({canvas.size})", flush=True)


# ==============================================================================
# WAVE 1: Front & Upper Mid 7 Cloned Slots (F03, F06, F09, M104, M105, M106, M111)
# ==============================================================================
def run_wave1(backend: Optional[FlowCDPBackend], force: bool = False) -> None:
    print("\n================ WAVE 1: FRONT & UPPER-MID 7 EXCLUSIVE SLOTS ================")
    h0 = load_rgb(H0_MASTER, (2048, 2048))
    ph1 = load_rgb(RAW_V5 / "P_H1_peel_bangs_best.png", (2048, 2048))

    kept_head_slots = ["F01", "F02", "F04", "F05", "F07", "F08", "F10", "F11", "F12", "M101", "M102", "M103", "M107", "M108", "M109", "M110"]
    kept_masks = {s: (load_bank_rgba(s)[..., 3] > 40) for s in kept_head_slots}

    # Step 1A (v2 ghost-ruler): F03 (slender inner-left bang) + F06 (slender mid-right bang)
    # Use 14% faint ghost full-head silhouette as 1:1 pixel ruler, vivid ONLY in the two narrow inner-bang lanes (root->tip y=260..1100)!
    ref1a = make_ghost_focus_ref(
        h0,
        target_boxes=[(790, 260, 965, 1100), (1110, 260, 1285, 1100)],
        erased_mask=kept_masks["F04"] | kept_masks["F08"] | kept_masks["F10"],
        ghost_src_rgb=ph1,
        ghost_strength=0.15,
    )
    p1a = MASKED_REFS / "W1A_F03_F06_v2_ref.png"
    Image.fromarray(ref1a).save(p1a)
    c1a = run_flow_step(
        backend, "V6_W1A_F03_F06_v2", p1a,
        (
            "The faint pale-gray silhouette is ONLY a 1:1 pixel scale guide — erase the entire gray ghost silhouette "
            "to pure #FFFFFF white! Keep and cleanly complete ONLY 2 SLENDER, WIDELY SEPARATED, NON-TOUCHING narrow "
            "inner front-bang strands at the EXACT 1:1 locations of the two vivid purple-blue focus zones on pure #FFFFFF white: "
            "(1) LEFT inner bang [F03] inside x=[800..960, y=280..1040]: ONE slim graceful curved inner-left bang strand "
            "(width ~50-80px) with a naturally pointed tapered root at the top crown curving down to a fine lavender-pink tip over the left inner eye; "
            "(2) RIGHT inner bang [F06] inside x=[1115..1275, y=280..1040]: ONE slim graceful curved mid-right bang strand "
            "(width ~50-80px) with a naturally pointed tapered root at the top crown curving down to a fine lavender-pink tip over the right inner eye. "
            "CRITICAL: ZERO zoom, ZERO enlargement — match the exact 1:1 head scale of the faint gray guide, "
            "leave 200+ px pure #FFFFFF gap between the 2 slender strands, and taper BOTH upper roots smoothly to sharp points! "
            + STYLE_LOCK_V6
        ),
        "1:1", (2048, 2048), count=2, force=force,
    )
    picked_1a = pick_best_pair(
        c1a,
        lambda rg: {"F03": extract_box_island(rg, 700, 220, 1015, 1180), "F06": extract_box_island(rg, 1060, 220, 1380, 1180)},
        {"F03": kept_masks, "F06": kept_masks},
        min_area=5000, max_area=48000,
    )
    for s, arr in picked_1a.items():
        save_bank_rgba(s, arr)
        kept_masks[s] = arr[..., 3] > 40

    # Step 1B: F09 (slender right-brow floating highlight accent wisp) + M111 (high left ear-root sweeping diagonal wisp)
    ref1b = ph1.copy()
    erase_1b = keep_only_box_mask(2048, 2048, [(420, 380, 700, 960), (1180, 380, 1400, 1020)])
    ref1b = erase_mask_to_white(ref1b, erase_1b, dilate_px=0, feather_px=2.0)
    p1b = MASKED_REFS / "W1B_M111_F09_ref.png"
    Image.fromarray(ref1b).save(p1b)
    c1b = run_flow_step(
        backend, "V6_W1B_M111_F09", p1b,
        (
            "From this masked anime head reference, cleanly draw ONLY 2 TINY, SLENDER, WIDELY SEPARATED, NON-TOUCHING "
            "accent hair strands in their EXACT visible regions on pure #FFFFFF white (erase all skin/ears/buns/star hairpin completely!): "
            "(1) FAR LEFT [M111] inside x=[450..690, y=400..940]: ONE slim diagonal outer-temple curving wisp sweeping from "
            "the left cat-ear base cleanly down toward the left bun edge (width ~55-85px); "
            "(2) RIGHT BROW [F09] inside x=[1200..1380, y=400..980]: ONE ultra-slender crisp curved right brow accent hair strand "
            "(width ~45-75px, thinner & more arched than an outer bang!) tapering smoothly down over the right eyebrow peak. "
            "Leave 500+ px pure #FFFFFF white gap between the two strands! " + STYLE_LOCK_V6
        ),
        "1:1", (2048, 2048), count=2, force=force,
    )
    picked_1b = pick_best_pair(
        c1b,
        lambda rg: {"M111": extract_box_island(rg, 380, 300, 760, 1050), "F09": extract_box_island(rg, 1140, 320, 1440, 1080)},
        {"M111": kept_masks, "F09": kept_masks},
        min_area=4000, max_area=42000,
    )
    for s, arr in picked_1b.items():
        save_bank_rgba(s, arr)
        kept_masks[s] = arr[..., 3] > 40

    # Step 1C (v2 ghost-ruler + full tapered crown roots!): M104 (Left slim inner-cheek ribbon) + M105 (Right outer-temple C-arc outside M108)
    ref1c = make_ghost_focus_ref(
        ph1,
        target_boxes=[(625, 280, 770, 1260), (1335, 280, 1545, 1180)],
        erased_mask=kept_masks["M108"],
        ghost_src_rgb=ph1,
        ghost_strength=0.14,
    )
    p1c = MASKED_REFS / "W1C_M104_M105_v2_ref.png"
    Image.fromarray(ref1c).save(p1c)
    c1c = run_flow_step(
        backend, "V6_W1C_M104_M105_v2", p1c,
        (
            "Erase the faint pale-gray 1:1 scale-guide head completely to pure #FFFFFF white! Keep and cleanly complete "
            "ONLY 2 WIDELY SEPARATED, SLENDER, NON-TOUCHING side-hair strands at the EXACT 1:1 locations of the two vivid "
            "purple-blue focus zones on pure #FFFFFF white (with SMOOTH NATURALLY TAPERED POINTED UPPER ROOTS — NEVER flat-chopped tops!): "
            "(1) LEFT [M104] strictly inside x=[635..765, y=320..1240]: ONE slim narrow vertical inner-cheek ribbon strand "
            "(width ~45-70px) tapering cleanly from a pointed temple root down past the left cheek to a slender pink point; "
            "(2) RIGHT [M105] strictly inside x=[1340..1535, y=320..1150]: ONE curved outer-temple C-arc framing lock hugging "
            "the OUTER right temple toward the right bun (width ~65-95px), with a smoothly tapered upper root arching naturally into the right crown. "
            "Leave 550+ px pure #FFFFFF gap between them! " + STYLE_LOCK_V6
        ),
        "1:1", (2048, 2048), count=2, force=force,
    )
    picked_1c = pick_best_pair(
        c1c,
        lambda rg: {"M104": extract_box_island(rg, 580, 260, 820, 1340), "M105": extract_box_island(rg, 1290, 260, 1600, 1260)},
        {"M104": kept_masks, "M105": kept_masks},
        min_area=5000, max_area=55000,
    )
    for s, arr in picked_1c.items():
        save_bank_rgba(s, arr)
        kept_masks[s] = arr[..., 3] > 40

    # Step 1D: M106 (Left outer-temple cuff C-arc outside M109, mirror of M105, strictly x=[500..710])
    ref1d = ph1.copy()
    erase_1d = kept_masks["M109"] | kept_masks["M104"] | kept_masks["M111"] | keep_only_box_mask(2048, 2048, [(480, 440, 720, 1200)])
    ref1d = erase_mask_to_white(ref1d, erase_1d, dilate_px=2, feather_px=1.5)
    p1d = MASKED_REFS / "W1D_M106_ref.png"
    Image.fromarray(ref1d).save(p1d)
    c1d = run_flow_step(
        backend, "V6_W1D_M106", p1d,
        (
            "From this masked reference, isolate and cleanly complete ONLY 1 single curved outer-temple C-arc framing lock "
            "[M106] strictly inside x=[500..700, y=450..1180] on pure #FFFFFF white (erase everything else completely to #FFFFFF!): "
            "a single graceful blue-purple-to-lavender curved temple-edge framing strand (width ~70-110px) curving cleanly along "
            "the OUTER left temple between the left bun and left cheek, with smooth closed dark outlines and tapered root. "
            + STYLE_LOCK_V6
        ),
        "1:1", (2048, 2048), count=2, force=force,
    )
    picked_1d = pick_best_pair(
        c1d,
        lambda rg: {"M106": extract_box_island(rg, 420, 380, 760, 1280)},
        {"M106": kept_masks},
        min_area=5000, max_area=60000,
    )
    for s, arr in picked_1d.items():
        save_bank_rgba(s, arr)
        kept_masks[s] = arr[..., 3] > 40

    save_qc_strip(["F03", "F06", "F09", "M104", "M105", "M106", "M111"], WS / "qc_v6_wave1_front_mid.png", "V6 Wave 1: 7 Exclusive Front/Upper-Mid Rebuilt Slots")


# ==============================================================================
# WAVE 2: Lower Mid 10 (M201..M210) — Strictly Front Collarbone/Shoulder Zone!
# ==============================================================================
def run_wave2(backend: Optional[FlowCDPBackend], force: bool = False) -> None:
    print("\n================ WAVE 2: LOWER-MID 10 EXCLUSIVE COLLARBONE/SHOULDER SLOTS ================")
    f0 = load_rgb(F0_MASTER, (1536, 2730))
    # Build 1:1 full-body ghost ruler (faint body/head/legs = rigid scale lock, outer back hair x<450 or x>1130 erased to white!)
    f0_body_ruler = erase_mask_to_white(
        f0,
        keep_only_box_mask(2730, 1536, [(445, 0, 1135, 2730)]),
        dilate_px=0, feather_px=3.0,
    )
    m2_masks: Dict[str, np.ndarray] = {}

    # Step 2A: M202 (L2 Hero main collarbone S-lock) + M207 (R2 Mirror)
    ref2a = make_ghost_focus_ref(
        f0_body_ruler,
        target_boxes=[(555, 320, 720, 1140), (860, 320, 1025, 1140)],
        erased_mask=None,
        ghost_src_rgb=f0_body_ruler,
        ghost_strength=0.14,
    )
    p2a = MASKED_REFS / "W2A_M202_M207_ref.png"
    Image.fromarray(ref2a).save(p2a)
    c2a = run_flow_step(
        backend, "V6_W2A_M202_M207", p2a,
        (
            "The faint pale-gray anime body is ONLY a 1:1 pixel scale guide — erase the entire gray ghost body, face, "
            "collar, outfit, and skin completely to pure #FFFFFF white! Keep and cleanly complete ONLY 2 WIDELY SEPARATED, "
            "NON-TOUCHING primary front collarbone S-wave hair locks at the EXACT 1:1 locations of the two vivid purple focus zones: "
            "(1) LEFT [M202] at x=[570..715, y=340..1080]: ONLY the ONE main graceful purple-to-pink collarbone S-wave lock "
            "(width ~45-68px) with a smooth tapered upper root tucked behind the left cheek and a crisp pointed pink tip; "
            "(2) RIGHT [M207] at x=[865..1010, y=340..1080]: ONLY the ONE symmetrical main purple-to-pink collarbone S-wave lock. "
            "ZERO zoom, ZERO wide back-hair clumps! " + STYLE_LOCK_V6
        ),
        "9:16", (1536, 2730), count=2, force=force,
    )
    p_2a = pick_best_pair(
        c2a,
        lambda rg: {
            "M202": extract_box_island(rg, 520, 300, 760, 1160),
            "M207": extract_box_island(rg, 820, 300, 1060, 1160),
        },
        {"M202": m2_masks, "M207": m2_masks},
        min_area=7000, max_area=42000,
    )
    for s, arr in p_2a.items():
        save_bank_rgba(s, arr)
        m2_masks[s] = arr[..., 3] > 40

    # Step 2B: M201 (L1 Innermost short delicate neck/collar wisp) + M206 (R1 Mirror)
    ref2b = make_ghost_focus_ref(
        f0_body_ruler,
        target_boxes=[(650, 360, 755, 950), (825, 360, 930, 950)],
        erased_mask=m2_masks["M202"] | m2_masks["M207"],
        ghost_src_rgb=f0_body_ruler,
        ghost_strength=0.14,
    )
    p2b = MASKED_REFS / "W2B_M201_M206_ref.png"
    Image.fromarray(ref2b).save(p2b)
    c2b = run_flow_step(
        backend, "V6_W2B_M201_M206", p2b,
        (
            "Erase the entire faint pale-gray 1:1 scale-guide body/face/collar completely to pure #FFFFFF white! "
            "Draw ONLY 2 ULTRA-SLENDER, WIDELY SEPARATED delicate inner-collarbone wispy hair strands at the EXACT 1:1 locations "
            "of the two narrow inner-collar focus zones on pure #FFFFFF white: "
            "(1) LEFT [M201] strictly inside x=[660..748, y=380..920]: ONE fine wispy thin hair strand (width ~18-32px) "
            "curving gently inward along the left neck/collarbone down to a delicate lavender-pink point above the chest star; "
            "(2) RIGHT [M206] strictly inside x=[832..920, y=380..920]: ONE symmetrical fine wispy thin hair strand (width ~18-32px). "
            "STOP cleanly above y=940 and keep strictly slender! " + STYLE_LOCK_V6
        ),
        "9:16", (1536, 2730), count=2, force=force,
    )
    p_2b = pick_best_pair(
        c2b,
        lambda rg: {
            "M201": extract_box_island(rg, 600, 330, 775, 1000),
            "M206": extract_box_island(rg, 805, 330, 980, 1000),
        },
        {"M201": m2_masks, "M206": m2_masks},
        min_area=2500, max_area=24000,
    )
    for s, arr in p_2b.items():
        save_bank_rgba(s, arr)
        m2_masks[s] = arr[..., 3] > 40

    # Step 2C: M203 (L3 Outer-collarbone front shoulder ribbon) + M208 (R3 Mirror)
    ref2c = make_ghost_focus_ref(
        f0_body_ruler,
        target_boxes=[(520, 340, 640, 1080), (940, 340, 1060, 1080)],
        erased_mask=m2_masks["M201"] | m2_masks["M202"] | m2_masks["M206"] | m2_masks["M207"],
        ghost_src_rgb=f0_body_ruler,
        ghost_strength=0.14,
    )
    p2c = MASKED_REFS / "W2C_M203_M208_ref.png"
    Image.fromarray(ref2c).save(p2c)
    c2c = run_flow_step(
        backend, "V6_W2C_M203_M208", p2c,
        (
            "Erase the entire faint pale-gray 1:1 scale-guide body completely to pure #FFFFFF white! Cleanly complete ONLY 2 "
            "WIDELY SEPARATED slender outer-shoulder front hair ribbons at the EXACT 1:1 vivid focus locations on pure #FFFFFF white: "
            "(1) LEFT [M203] strictly inside x=[525..635, y=360..1060]: ONE slender curved blue-purple-to-pink hair ribbon "
            "(width ~35-52px) with a smooth tapered upper root draping smoothly over the front of the left shoulder strap; "
            "(2) RIGHT [M208] strictly inside x=[945..1055, y=360..1060]: ONE symmetrical slender curved ribbon over the right shoulder strap. "
            "ZERO zoom and ZERO wide back-hair curls! " + STYLE_LOCK_V6
        ),
        "9:16", (1536, 2730), count=2, force=force,
    )
    p_2c = pick_best_pair(
        c2c,
        lambda rg: {
            "M203": extract_box_island(rg, 490, 310, 675, 1140),
            "M208": extract_box_island(rg, 905, 310, 1090, 1140),
        },
        {"M203": m2_masks, "M208": m2_masks},
        min_area=4500, max_area=36000,
    )
    for s, arr in p_2c.items():
        save_bank_rgba(s, arr)
        m2_masks[s] = arr[..., 3] > 40

    # Step 2D: M204 (L4 Outer-deltoid slender floating front curl, x=[455..555]) + M209 (R4 Mirror, x=[1025..1125])
    ref2d = make_ghost_focus_ref(
        f0_body_ruler,
        target_boxes=[(450, 360, 555, 1060), (1025, 360, 1130, 1060)],
        erased_mask=m2_masks["M201"] | m2_masks["M202"] | m2_masks["M203"] | m2_masks["M206"] | m2_masks["M207"] | m2_masks["M208"],
        ghost_src_rgb=f0_body_ruler,
        ghost_strength=0.14,
    )
    p2d = MASKED_REFS / "W2D_M204_M209_ref.png"
    Image.fromarray(ref2d).save(p2d)
    c2d = run_flow_step(
        backend, "V6_W2D_M204_M209", p2d,
        (
            "Erase the entire faint pale-gray 1:1 scale-guide body completely to pure #FFFFFF white! Cleanly draw ONLY 2 "
            "WIDELY SEPARATED slender upper-arm draping front-side curls at the EXACT 1:1 vivid focus locations on pure #FFFFFF white: "
            "(1) LEFT [M204] strictly inside x=[455..550, y=380..1040]: ONE slim graceful S-curved hair lock (width ~35-52px) "
            "with a smooth tapered upper root draping gently along the outer left upper-arm contour with an inward-curling pink tip; "
            "(2) RIGHT [M209] strictly inside x=[1030..1125, y=380..1040]: ONE symmetrical slim graceful S-curved hair lock. "
            "ZERO zoom and ZERO wide back-hair clumps! " + STYLE_LOCK_V6
        ),
        "9:16", (1536, 2730), count=2, force=force,
    )
    p_2d = pick_best_pair(
        c2d,
        lambda rg: {
            "M204": extract_box_island(rg, 420, 320, 590, 1120),
            "M209": extract_box_island(rg, 990, 320, 1160, 1120),
        },
        {"M204": m2_masks, "M209": m2_masks},
        min_area=4500, max_area=38000,
    )
    for s, arr in p_2d.items():
        save_bank_rgba(s, arr)
        m2_masks[s] = arr[..., 3] > 40

    # Step 2E: M205 (L5 Deep under-jaw/neck darker shadow-tinted short underlay lock, y=330..750) + M210 (R5 Mirror)
    ref2e = make_ghost_focus_ref(
        f0_body_ruler,
        target_boxes=[(560, 320, 720, 750), (860, 320, 1020, 750)],
        erased_mask=None,
        ghost_src_rgb=f0_body_ruler,
        ghost_strength=0.14,
    )
    p2e = MASKED_REFS / "W2E_M205_M210_ref.png"
    Image.fromarray(ref2e).save(p2e)
    c2e = run_flow_step(
        backend, "V6_W2E_M205_M210", p2e,
        (
            "Erase the entire faint pale-gray 1:1 scale-guide body completely to pure #FFFFFF white! Paint ONLY 2 WIDELY "
            "SEPARATED short, deeper cool-indigo shaded under-jaw filler hair locks at the EXACT 1:1 vivid focus locations: "
            "(1) LEFT [M205] strictly inside x=[565..710, y=340..740]: ONE compact, slightly darker shaded cool-blue-violet "
            "under-layer hair wedge tucking behind the left cheek down cleanly to shoulder height (STOP cleanly above y=750!); "
            "(2) RIGHT [M210] strictly inside x=[870..1015, y=340..740]: ONE symmetrical compact darker shaded under-layer hair wedge "
            "(STOP cleanly above y=750!). Do NOT extend down across the chest! " + STYLE_LOCK_V6
        ),
        "9:16", (1536, 2730), count=2, force=force,
    )
    p_2e = pick_best_pair(
        c2e,
        lambda rg: {
            "M205": extract_box_island(rg, 520, 300, 745, 800),
            "M210": extract_box_island(rg, 835, 300, 1060, 800),
        },
        {"M205": m2_masks, "M210": m2_masks},
        min_area=4500, max_area=42000,
    )
    for s, arr in p_2e.items():
        save_bank_rgba(s, arr)
        m2_masks[s] = arr[..., 3] > 40

    save_qc_strip([f"M2{i:02d}" for i in range(1, 11)], WS / "qc_v6_wave2_midlo.png", "V6 Wave 2: 10 Exclusive Front Collarbone/Shoulder Slots (ZERO Back-Hair Clones!)")


# ==============================================================================
# WAVE 3: Back Hair G9 (6 rebuilt + B104/110 trimmed) + G10 (8 rebuilt) + G11 (4 rebuilt)
#         TRUE SET-DIFFERENCE SEQUENTIAL PHYSICAL ERASE-PEEL ON P_F1 -> P_F2 -> P_F3!
# ==============================================================================
def run_wave3(backend: Optional[FlowCDPBackend], force: bool = False, parts: Sequence[str] = ("a", "b", "c")) -> None:
    print(f"\n================ WAVE 3 ({'+'.join(parts)}): BACK HAIR TRUE SET-DIFFERENCE PEEL ================")
    pf1 = load_rgb(RAW_V5 / "P_F1_back_hair_full_best.png", (1536, 2730))
    pf2 = load_rgb(RAW_V5 / "P_F2_back_minus_g9_best.png", (1536, 2730))
    pf3 = load_rgb(RAW_V5 / "P_F3_back_minus_g10_best.png", (1536, 2730))

    m_f2 = pf2.min(axis=-1) < 238
    m_f3 = pf3.min(axis=-1) < 238
    m_f2_core = ndimage.binary_erosion(m_f2, iterations=12)
    m_f3_core = ndimage.binary_erosion(m_f3, iterations=14)

    back_masks: Dict[str, np.ndarray] = {}
    if "a" in parts:
        for s in ("B102", "B103", "B108", "B109"):
            back_masks[s] = load_bank_rgba(s)[..., 3] > 40
        for fly, tip in (("B102", "B103"), ("B108", "B109")):
            a_fly = load_bank_rgba(fly)
            m_tip = ndimage.binary_dilation(back_masks[tip], iterations=2)
            if np.any((a_fly[..., 3] > 20) & m_tip):
                a_fly[m_tip, 3] = 0
                a_fly[m_tip, :3] = 0
                save_bank_rgba(fly, a_fly)
                back_masks[fly] = a_fly[..., 3] > 40
        for sl_arm in ("B104", "B110"):
            arr = load_bank_rgba(sl_arm)
            yy = np.arange(arr.shape[0], dtype=np.float32)
            fade = np.clip((1250.0 - yy) / 140.0, 0.0, 1.0)
            arr[..., 3] = np.round(arr[..., 3].astype(np.float32) * fade[:, None]).astype(np.uint8)
            save_bank_rgba(sl_arm, arr)
            back_masks[sl_arm] = arr[..., 3] > 40
    if "b" in parts:
        for s in ("B202", "B207"):
            back_masks[s] = load_bank_rgba(s)[..., 3] > 40

    # ------------------------------------------------------------------
    # PART 3A: Back 组9 (G9) Remaining 6 Outer-Ring Curls on P_F1 \ P_F2_core
    # ------------------------------------------------------------------
    if "a" in parts:
        g9_erased = m_f2_core | back_masks["B102"] | back_masks["B103"] | back_masks["B108"] | back_masks["B109"]

        ref3a1 = make_ghost_focus_ref(pf1, [(160, 420, 620, 960), (960, 420, 1420, 960)], erased_mask=g9_erased, ghost_src_rgb=pf1, ghost_strength=0.14)
        p3a1 = MASKED_REFS / "W3A1_B107_B101_ref.png"
        Image.fromarray(ref3a1).save(p3a1)
        c3a1 = run_flow_step(
            backend, "V6_W3A1_B107_B101", p3a1,
            (
                "Erase the entire faint pale-gray 1:1 scale-guide back hair completely to pure #FFFFFF white! Cleanly complete ONLY 2 "
                "WIDELY SEPARATED, SLENDER upper-shoulder outer-edge curving hair ribbons at the EXACT 1:1 vivid focus locations: "
                "(1) LEFT [B107] strictly inside x=[180..600, y=440..950]: ONE slender curved blue-purple-to-pink upper-shoulder "
                "floating arc ribbon (width ~45-80px) with a smooth tapered upper root arching smoothly outward and ending cleanly above y=960; "
                "(2) RIGHT [B101] strictly inside x=[980..1400, y=440..950]: ONE symmetrical slender curved upper-shoulder ribbon "
                "ending cleanly above y=960. ZERO zoom and ZERO lower hair below y=980! " + STYLE_LOCK_V6
            ),
            "9:16", (1536, 2730), count=2, force=force,
        )
        p_3a1 = pick_best_pair(
            c3a1,
            lambda rg: {
                "B107": extract_box_island(rg, 120, 380, 680, 1020),
                "B101": extract_box_island(rg, 900, 380, 1460, 1020),
            },
            {"B107": back_masks, "B101": back_masks},
            min_area=5000, max_area=65000,
        )
        for s, arr in p_3a1.items():
            save_bank_rgba(s, arr)
            back_masks[s] = arr[..., 3] > 40

        g9_erased = g9_erased | back_masks["B107"] | back_masks["B101"]
        ref3a2 = make_ghost_focus_ref(pf1, [(30, 860, 440, 1360), (1120, 860, 1510, 1360)], erased_mask=g9_erased, ghost_src_rgb=pf1, ghost_strength=0.14)
        p3a2 = MASKED_REFS / "W3A2_B111_B105_ref.png"
        Image.fromarray(ref3a2).save(p3a2)
        c3a2 = run_flow_step(
            backend, "V6_W3A2_B111_B105", p3a2,
            (
                "Erase the entire faint pale-gray 1:1 scale-guide back hair completely to pure #FFFFFF white! Cleanly complete ONLY 2 "
                "WIDELY SEPARATED, SINGLE outermost mid-height pink-lavender spiral hair curls at the EXACT 1:1 vivid focus locations: "
                "(1) FAR LEFT [B111] strictly inside x=[40..440, y=860..1360]: ONLY ONE cohesive outer pink-lavender S-curl lock "
                "sweeping cleanly outward to the far left silhouette (taper its upper root smoothly inward; STOP cleanly above y=1370!); "
                "(2) FAR RIGHT [B105] strictly inside x=[1120..1500, y=860..1360]: ONLY ONE symmetrical outer pink-lavender S-curl lock "
                "(STOP cleanly above y=1370!). ZERO zoom and ZERO central hair mass! " + STYLE_LOCK_V6
            ),
            "9:16", (1536, 2730), count=2, force=force,
        )
        p_3a2 = pick_best_pair(
            c3a2,
            lambda rg: {
                "B111": extract_box_island(rg, 10, 780, 520, 1420),
                "B105": extract_box_island(rg, 1040, 780, 1525, 1420),
            },
            {"B111": back_masks, "B105": back_masks},
            min_area=8000, max_area=95000,
        )
        for s, arr in p_3a2.items():
            save_bank_rgba(s, arr)
            back_masks[s] = arr[..., 3] > 40

        g9_erased = g9_erased | back_masks["B111"] | back_masks["B105"]
        ref3a3 = make_ghost_focus_ref(pf1, [(30, 1180, 480, 1680), (1080, 1180, 1510, 1680)], erased_mask=g9_erased, ghost_src_rgb=pf1, ghost_strength=0.14)
        p3a3 = MASKED_REFS / "W3A3_B112_B106_ref.png"
        Image.fromarray(ref3a3).save(p3a3)
        c3a3 = run_flow_step(
            backend, "V6_W3A3_B112_B106", p3a3,
            (
                "Erase the entire faint pale-gray 1:1 scale-guide back hair completely to pure #FFFFFF white! Cleanly complete ONLY 2 "
                "WIDELY SEPARATED, SINGLE lower-outer sweeping pink tail curls at the EXACT 1:1 vivid focus locations: "
                "(1) FAR BOTTOM-LEFT [B112] strictly inside x=[40..480, y=1180..1660]: ONLY ONE graceful outer lower pink-violet "
                "sweeping tail curl at the bottom-left silhouette (with a clean tapered upper stem); "
                "(2) FAR BOTTOM-RIGHT [B106] strictly inside x=[1080..1500, y=1180..1660]: ONLY ONE symmetrical outer lower pink-violet "
                "sweeping tail curl. ZERO zoom, ZERO hair above y=1140, and ZERO central hair mass! " + STYLE_LOCK_V6
            ),
            "9:16", (1536, 2730), count=2, force=force,
        )
        p_3a3 = pick_best_pair(
            c3a3,
            lambda rg: {
                "B112": extract_box_island(rg, 10, 1100, 560, 1740),
                "B106": extract_box_island(rg, 1000, 1100, 1525, 1740),
            },
            {"B112": back_masks, "B106": back_masks},
            min_area=8000, max_area=95000,
        )
        for s, arr in p_3a3.items():
            save_bank_rgba(s, arr)
            back_masks[s] = arr[..., 3] > 40
        save_qc_strip(["B101", "B104", "B105", "B106", "B107", "B110", "B111", "B112"], WS / "qc_v6_wave3a_g9.png", "V6 Wave 3A: Back G9 Outer Ring (8 Updated Slots)")

    # ------------------------------------------------------------------
    # PART 3B: Back 组10 (G10) 8 Remaining Mid-Depth Waves via STRICT SEQUENTIAL ERASE-PEEL ON P_F2 \ P_F3_core!
    # ------------------------------------------------------------------
    if "b" in parts:
        g10_erased = m_f3_core | back_masks["B202"] | back_masks["B207"]
        g10_plan = [
            (
                "V6_W3B1_B206_B201", "B206", "B201",
                (250, 720, 560, 1260), (1000, 720, 1310, 1260),
                "LEFT upper-mid behind-sleeve blue-purple S-wave strictly inside x=[260..550, y=730..1250]",
                "RIGHT upper-mid behind-sleeve blue-purple S-wave strictly inside x=[1010..1300, y=730..1250]",
            ),
            (
                "V6_W3B2_B208_B203", "B208", "B203",
                (170, 1060, 440, 1560), (1120, 1060, 1390, 1560),
                "LEFT mid-outer lavender-pink scalloped wave strictly inside x=[180..430, y=1070..1550]",
                "RIGHT mid-outer lavender-pink scalloped wave strictly inside x=[1130..1380, y=1070..1550]",
            ),
            (
                "V6_W3B3_B209_B204", "B209", "B204",
                (310, 1020, 565, 1600), (995, 1020, 1250, 1600),
                "LEFT lower-mid elbow-level blue-to-pink wave strictly inside x=[320..560, y=1030..1590]",
                "RIGHT lower-mid elbow-level blue-to-pink wave strictly inside x=[1000..1240, y=1030..1590]",
            ),
            (
                "V6_W3B4_B210_B205", "B210", "B205",
                (400, 1180, 640, 1700), (920, 1180, 1160, 1700),
                "LEFT bottom-inner waist pink-tipped curl strictly inside x=[410..630, y=1190..1690]",
                "RIGHT bottom-inner waist pink-tipped curl strictly inside x=[930..1150, y=1190..1690]",
            ),
        ]
        for st_id, sl_l, sl_r, bL, bR, dL, dR in g10_plan:
            ref_cur = make_ghost_focus_ref(pf2, [bL, bR], erased_mask=g10_erased, ghost_src_rgb=pf2, ghost_strength=0.14)
            rp = MASKED_REFS / f"{st_id}_ref.png"
            Image.fromarray(ref_cur).save(rp)
            cands = run_flow_step(
                backend, st_id, rp,
                (
                    "Erase the entire faint pale-gray 1:1 scale-guide back hair completely to pure #FFFFFF white! Cleanly complete ONLY 2 "
                    "WIDELY SEPARATED, SINGLE individual mid-depth waves at the EXACT 1:1 vivid focus locations (smooth tapered upper roots!): "
                    f"(1) {dL}; "
                    f"(2) {dR}. "
                    "CRITICAL: ZERO zoom, keep ONLY those 2 small vivid waves — NEVER restore erased neighboring waves! "
                    + STYLE_LOCK_V6
                ),
                "9:16", (1536, 2730), count=2, force=force,
            )
            picked = pick_best_pair(
                cands,
                lambda rg, bL=bL, bR=bR: {
                    sl_l: extract_box_island(rg, bL[0] - 45, bL[1] - 70, bL[2] + 45, bL[3] + 60),
                    sl_r: extract_box_island(rg, bR[0] - 45, bR[1] - 70, bR[2] + 45, bR[3] + 60),
                },
                {sl_l: back_masks, sl_r: back_masks},
                min_area=7000, max_area=95000,
            )
            for s, arr in picked.items():
                save_bank_rgba(s, arr)
                back_masks[s] = arr[..., 3] > 40
            g10_erased = g10_erased | back_masks[sl_l] | back_masks[sl_r]
        save_qc_strip(["B201", "B203", "B204", "B205", "B206", "B208", "B209", "B210"], WS / "qc_v6_wave3b_g10.png", "V6 Wave 3B: Back G10 Mid Ring (8 Rebuilt Slots)")

    # ------------------------------------------------------------------
    # PART 3C: Back 组11 (G11) 4 Mutually Exclusive Vertical Deep Curtains from P_F3
    # ------------------------------------------------------------------
    if "c" in parts:
        ref3c1 = make_ghost_focus_ref(pf3, [(420, 260, 665, 1740), (895, 260, 1140, 1740)], erased_mask=None, ghost_src_rgb=pf3, ghost_strength=0.14)
        p3c1 = MASKED_REFS / "W3C1_B301_B302_ref.png"
        Image.fromarray(ref3c1).save(p3c1)
        c3c1 = run_flow_step(
            backend, "V6_W3C1_B301_B302", p3c1,
            (
                "Erase the entire faint pale-gray 1:1 scale-guide center curtain completely to pure #FFFFFF white! Cleanly complete "
                "ONLY 2 WIDELY SEPARATED vertical outer deep-curtain strips at the EXACT 1:1 vivid focus locations: "
                "(1) LEFT [B301] strictly inside x=[430..660, y=280..1710]: ONE sleek vertical dark-blue-violet-to-pink deep "
                "hair curtain column with smooth closed dark outlines and tapered upper crown edge; "
                "(2) RIGHT [B302] strictly inside x=[900..1130, y=280..1710]: ONE symmetrical sleek vertical deep hair curtain column. "
                "Leave the central gap x=[670..890] 100% pure #FFFFFF white! " + STYLE_LOCK_V6
            ),
            "9:16", (1536, 2730), count=2, force=force,
        )
        p_3c1 = pick_best_pair(
            c3c1,
            lambda rg: {
                "B301": extract_box_island(rg, 390, 220, 700, 1780),
                "B302": extract_box_island(rg, 860, 220, 1170, 1780),
            },
            {"B301": back_masks, "B302": back_masks},
            min_area=18000, max_area=140000,
        )
        for s, arr in p_3c1.items():
            save_bank_rgba(s, arr)
            back_masks[s] = arr[..., 3] > 40

        for st_id, sl_c, x0, x1, desc in (
            ("V6_W3C2_B303", "B303", 615, 800, "LEFT-CENTER deepest back-hair curtain column strictly inside x=[625..795, y=210..1720]"),
            ("V6_W3C3_B304", "B304", 765, 950, "RIGHT-CENTER deepest back-hair curtain column strictly inside x=[770..940, y=210..1720]"),
        ):
            ref_c = make_ghost_focus_ref(pf3, [(x0, 190, x1, 1740)], erased_mask=None, ghost_src_rgb=pf3, ghost_strength=0.14)
            rp = MASKED_REFS / f"{st_id}_ref.png"
            Image.fromarray(ref_c).save(rp)
            cands = run_flow_step(
                backend, st_id, rp,
                (
                    f"Erase the entire faint pale-gray 1:1 scale-guide curtain completely to pure #FFFFFF white! Cleanly complete ONLY 1 "
                    f"vertical {desc} at the EXACT 1:1 vivid strip location, with smooth closed dark-indigo outlines all around and flowing wavy pink tips at the bottom. "
                    "ZERO zoom and NEVER widen outside the vivid strip! " + STYLE_LOCK_V6
                ),
                "9:16", (1536, 2730), count=2, force=force,
            )
            picked = pick_best_pair(
                cands,
                lambda rg, sl_c=sl_c, x0=x0, x1=x1: {sl_c: extract_box_island(rg, x0 - 40, 160, x1 + 40, 1780)},
                {sl_c: back_masks},
                min_area=25000, max_area=185000,
            )
            for s, arr in picked.items():
                save_bank_rgba(s, arr)
                back_masks[s] = arr[..., 3] > 40
        save_qc_strip(["B301", "B302", "B303", "B304"], WS / "qc_v6_wave3c_g11.png", "V6 Wave 3C: Back G11 Deep Curtains (4 Exclusive Slots)")


# ==============================================================================
# WAVE AUDIT: Strict 64x64 Mutual-Exclusion Gate + 3-Shell Parallax Ghosting Test!
# ==============================================================================
def run_audit() -> None:
    print("\n================ V6 64x64 STRICT MUTUAL-EXCLUSION & GHOSTING AUDIT ================")
    from assemble_starneko_v5_hair64_psd import SLOT_LABELS, load_on_master_canvas, F0_MASTER as F0_P, F4_BALD

    imgs = {s: load_on_master_canvas(s) for s in SLOT_LABELS}
    masks = {s: (imgs[s][..., 3] > 40) for s in SLOT_LABELS}
    slots = list(SLOT_LABELS.keys())

    # Allowed structural overlaps ONLY:
    #  - B402 clipped onto B403 (occiput whorl on sphere)
    #  - M112/M113 scalp hairline base arches behind front bangs (0-physics skull seal)
    #  - B301..B304 deepest back curtain behind front collarbone M201..M210 / B403
    def is_structural_exempt(a: str, b: str) -> bool:
        pair = {a, b}
        if pair == {"B402", "B403"} or pair == {"B401", "B403"} or pair == {"B401", "B402"}:
            return True
        if ("M112" in pair or "M113" in pair) and any(x.startswith("F") or x.startswith("M1") for x in pair - {"M112", "M113"}):
            return True
        if any(x.startswith("B3") for x in pair) and any(x.startswith("M2") or x.startswith("B4") for x in pair):
            return True
        if ("B403" in pair) and any(x.startswith("F") or x.startswith("M1") for x in pair):
            return True
        return False

    conflicts = []
    for i, a in enumerate(slots):
        for b in slots[i + 1:]:
            if is_structural_exempt(a, b):
                continue
            inter = int((masks[a] & masks[b]).sum())
            if inter == 0:
                continue
            union = int((masks[a] | masks[b]).sum())
            iou = inter / max(1, union)
            contain = inter / max(1, min(int(masks[a].sum()), int(masks[b].sum())))
            mae = float(np.abs(imgs[a][masks[a] & masks[b], :3].astype(float) - imgs[b][masks[a] & masks[b], :3].astype(float)).mean())
            if iou > 0.30 or (contain > 0.65 and mae < 20.0):
                conflicts.append((a, b, round(iou, 3), round(contain, 3), round(mae, 1)))

    conflicts.sort(key=lambda x: -x[2])
    print(f"STRICT NON-EXEMPT CONFLICT PAIRS (IoU>0.30 or clone): {len(conflicts)}")
    for a, b, iou, c, m in conflicts[:40]:
        print(f"  {a:4s} <-> {b:4s} | iou={iou:.3f} contain={c:.3f} mae={m:.1f}")

    # Render 3-Shell Extreme Turn Parallax Stress Test (directly replicates YG's Left/Right turn test!)
    def comp_shifted(dx_m2: int, dx_g9: int, dx_g10: int, dx_g11: int) -> Image.Image:
        base = Image.new("RGBA", (2160, 3840), (236, 240, 248, 255))
        def paste_arr(arr: np.ndarray, dx: int):
            if dx == 0:
                im_l = Image.fromarray(arr, mode="RGBA")
                base.alpha_composite(im_l)
            else:
                ys, xs = np.nonzero(arr[..., 3] > 6)
                if ys.size == 0:
                    return
                x0, y0, x1, y1 = int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1
                cr = Image.fromarray(arr[y0:y1, x0:x1], mode="RGBA")
                base.alpha_composite(cr, (x0 + dx, y0))

        # Back layers behind F4_BALD
        for s in ("B403", "B402", "B401"):
            paste_arr(imgs[s], int(dx_g9 * 0.5))
        for s in ("B304", "B303", "B302", "B301"):
            paste_arr(imgs[s], dx_g11)
        for s in [f"B2{i:02d}" for i in range(10, 0, -1)]:
            paste_arr(imgs[s], dx_g10)
        for s in [f"B1{i:02d}" for i in range(12, 0, -1)]:
            paste_arr(imgs[s], dx_g9)
        # Doll body
        doll = Image.open(F4_BALD).convert("RGBA").resize((2160, 3840), Image.Resampling.LANCZOS)
        base.alpha_composite(doll)
        # Lower Mid in front of collar/shoulders
        for s in ("M210", "M205", "M209", "M204", "M208", "M203", "M207", "M202", "M206", "M201"):
            paste_arr(imgs[s], dx_m2)
        # Upper Mid + Front
        for s in [f"M1{i:02d}" for i in range(13, 0, -1)]:
            paste_arr(imgs[s], dx_m2)
        for s in ("F12", "F11", "F10", "F09", "F08", "F07", "F06", "F05", "F03", "F04", "F02", "F01"):
            paste_arr(imgs[s], dx_m2)
        return base.convert("RGB")

    p_neutral = comp_shifted(0, 0, 0, 0)
    p_turn_r = comp_shifted(+20, -95, -135, -170)
    p_turn_l = comp_shifted(-20, +95, +135, +170)
    f0_ref = Image.open(F0_P).convert("RGB").resize((2160, 3840), Image.Resampling.LANCZOS)

    tw, th = 520, 720
    crop_upper = (60, 80, 2100, 2900)
    sheet = Image.new("RGB", (tw * 4 + 40, th + 48), (20, 24, 34))
    dr = ImageDraw.Draw(sheet)
    for idx, (lbl, im) in enumerate([
        ("1. F0 Original", f0_ref),
        ("2. V6 Exclusive 64L Neutral", p_neutral),
        ("3. Right Turn Parallax (+20/-95/-135/-170)", p_turn_r),
        ("4. Left Turn Parallax (-20/+95/+135/+170)", p_turn_l),
    ]):
        ox = 8 + idx * (tw + 8)
        dr.text((ox + 6, 10), lbl, fill=(240, 246, 255))
        cr = im.crop(crop_upper).resize((tw, th), Image.Resampling.LANCZOS)
        sheet.paste(cr, (ox, 38))
    out_p = WS / "qc_v6_parallax_zero_ghost_proof.png"
    sheet.save(out_p)
    print(f"[AUDIT] Saved 3-shell parallax stress test: {out_p}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--wave", choices=["1", "2", "3", "3a", "3b", "3c", "3ac", "all", "audit"], required=True)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--dedicated-tab", action="store_true", help="Open an isolated Flow browser tab + new project for multi-agent parallel execution")
    args = ap.parse_args()

    backend: Optional[FlowCDPBackend] = None
    if args.wave != "audit":
        url = "https://labs.google/fx/tools/flow" if args.dedicated_tab else FLOW_URL
        backend = FlowCDPBackend(flow_url=url, dedicated_tab=args.dedicated_tab)
        backend.ensure_browser(headless=False)
        time.sleep(2.5)

    if args.wave in ("1", "all"):
        run_wave1(backend, force=args.force)
    if args.wave in ("2", "all"):
        run_wave2(backend, force=args.force)
    if args.wave in ("3", "all"):
        run_wave3(backend, force=args.force, parts=("a", "b", "c"))
    elif args.wave == "3a":
        run_wave3(backend, force=args.force, parts=("a",))
    elif args.wave == "3b":
        run_wave3(backend, force=args.force, parts=("b",))
    elif args.wave == "3c":
        run_wave3(backend, force=args.force, parts=("c",))
    elif args.wave == "3ac":
        run_wave3(backend, force=args.force, parts=("a", "c"))
    if args.wave in ("audit", "all"):
        run_audit()


if __name__ == "__main__":
    main()
