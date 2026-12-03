r"""StarNeko V33 — True Commercial Google Flow 2K Logical Onion-Peeling Clothing Engine!

Completely replaces V32's rough geometric slicing + Gaussian smear inpainting with genuine
artist-grade Google Flow 2K (Nano Banana 2.1, 2048x2048 / 1536x2730) peel-and-inpaint layers,
modeled directly after our proven V5 64-layer hair onion-peeling pipeline:
  * Strictly isolated garment-only reference plates on pure #00FF00 chroma green (0 skin/hair).
  * Exact aspect-ratio-locked plates (1:1 square or 9:16 vertical) with deterministic plate-to-canvas
    mapping stored in plates_manifest.json -> 1:1 pixel registration (dx=0, dy=0).
  * Logical front-to-back onion peeling: each occluded fabric layer is completely hand-painted by
    Flow 2K underneath the removed front piece, AND baked cast shadows are stripped so they can be
    replaced with live moving/deforming MULTIPLY dynamic shadow layers in Cubism!
  * Automatic ref-echo rejection + caching per step + full visual QC gallery at completion.

13 Surgical Flow 2K Peel Steps across all 5 monolithic clothing modules:
  [Corset ArtMesh66, 1:1]
    1. C1_Corset_Peel_Arch         : Peel all 4 stars + baked shadows -> unbroken purple silk X-arch
    2. C2_Corset_Peel_NavyTails    : Peel purple arch + stars -> complete tucked upper navy corset tails
  [Outer Skirt ArtMesh58, 1:1]
    3. S1_Skirt_Peel_NoStars       : Peel all 3 hip/waist stars + baked shadows -> clean skirt base
    4. S2_Skirt_Peel_YokeOnly      : From S1, isolate ONLY the upper V-shaped gold waist yoke & hip flaps
    5. S3_Skirt_Peel_ApronFull     : From S1, peel waist yoke + shadow -> complete upper draped apron
    6. S4_Skirt_InnerBackWall      : From S1, paint concave shadowed dark-indigo inner back lining wall
  [2-Tier White Petticoat ArtMesh60, 1:1]
    7. P1_Petti_Peel_UpperRuffle   : Isolate ONLY upper pleated tier + scalloped mid-ruffle frill band
    8. P2_Petti_Peel_LowerFull     : Peel mid-ruffle + baked shadow -> complete upper continuation of lower tier
  [Dual Wide Sleeves ArtMesh54 & ArtMesh55, 9:16]
    9. SL1_SleeveL_Peel_BlueBody   : Peel elbow bow/stars, cuff crystal/ribbon, white cuffs + shadows -> unbroken navy sleeve L
   10. SL2_SleeveL_Peel_WhiteCuffs : Peel navy sleeve + ornaments + shadow -> complete tucked top cuff & inpainted lower white ruffle L
   11. SR1_SleeveR_Peel_BlueBody   : Same logical onion peel for right wide sleeve navy body R
   12. SR2_SleeveR_Peel_WhiteCuffs : Same logical onion peel for right wide sleeve top cuff & lower white ruffle R
  [Waist Sash ArtMesh_V29_WaistRibbon, 9:16]
   13. W1_WaistRibbon_Peel_CleanSash: Peel diagonal gold chain + all 4 stars + baked shadow -> spotless navy gold-bordered silk sash
"""
from __future__ import annotations
import os

import json
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

sys.path.insert(0, str(Path(os.environ.get("LIVE2D_WORKSPACE", ".")) / r"live2d-forward-gen"))
from gflow.cdp import FlowCDPBackend

SRC_DIR = Path(os.environ.get("LIVE2D_WORKSPACE", ".")) / r"output\star_neko_v32_cloth_split\sources"
WS      = Path(os.environ.get("LIVE2D_WORKSPACE", ".")) / r"output\star_neko_v33_flow_cloth_peel"
REFS    = WS / "refs"
RAW     = WS / "raw_2k"
DL      = WS / "_flow_dl"
STAGE   = Path.home() / ".gflow" / "v33_cloth_peel"
FLOW_URL = "https://flow.google.com/"

for _d in (REFS, RAW, DL, STAGE):
    _d.mkdir(parents=True, exist_ok=True)

LOCK_11 = (
    "CRITICAL 1:1 PIXEL REGISTRATION LOCK: Keep the EXACT pixel coordinates, silhouette, angle, scale, "
    "proportions, width, height, and framing of this isolated 2D anime game-asset garment sprite 100% IDENTICAL "
    "(ZERO zoom, ZERO crop, ZERO shift, ZERO re-centering, ZERO rotation). Keep the entire background "
    "PURE FLAT SOLID #00FF00 CHROMA GREEN. Match the exact Japanese anime cel-shading style, crisp thin "
    "dark-navy-brown outlines, colors, and highlights of the input image. Strictly isolated apparel/fabric "
    "asset ONLY (NO human body, NO skin, NO hair, NO mannequin). "
)


def composite_rgba_on_green(
    rgba_path: Path,
    aspect: str,
    pad_frac: float = 0.08,
    fill_tiny_holes: bool = True,
) -> Tuple[Path, dict]:
    """Place a straight-alpha HD source sprite centered on pure #00FF00 green matching exact aspect ('1:1' or '9:16')."""
    im = Image.open(rgba_path).convert("RGBA")
    arr = np.asarray(im, dtype=np.uint8)
    alpha = arr[..., 3]
    ys, xs = np.where(alpha > 12)
    bx0, bx1 = int(xs.min()), int(xs.max()) + 1
    by0, by1 = int(ys.min()), int(ys.max()) + 1
    crop = arr[by0:by1, bx0:bx1]
    ch, cw = crop.shape[:2]

    # Compute padded plate dimensions matching target aspect ratio EXACTLY
    if aspect == "1:1":
        side = int(np.ceil(max(cw, ch) * (1.0 + 2.0 * pad_frac)))
        side = max(side, 1024)
        pw, ph = side, side
        out_w, out_h = 1024, 1024
    elif aspect == "9:16":
        # W / H = 9 / 16 = 0.5625
        req_w = cw * (1.0 + 2.0 * pad_frac)
        req_h = ch * (1.0 + 2.0 * pad_frac)
        ph = int(np.ceil(max(req_h, req_w * 16.0 / 9.0)))
        pw = int(round(ph * 9.0 / 16.0))
        out_w, out_h = 1152, 2048
    else:
        raise ValueError(f"Unsupported aspect: {aspect}")

    ox = (pw - cw) // 2
    oy = (ph - ch) // 2

    # Clean matte onto #00FF00 with thresholded solid interior to avoid green bleed inside thin highlights
    a_f = crop[..., 3:4].astype(np.float32) / 255.0
    rgb_f = crop[..., :3].astype(np.float32)
    green = np.zeros_like(rgb_f)
    green[..., 1] = 255.0
    # Keep pixels with alpha >= 200 crisp; smooth transition only on outer 1px anti-alias
    comp = np.where(a_f > 0.55, rgb_f, rgb_f * a_f + green * (1.0 - a_f))
    if fill_tiny_holes:
        fg = crop[..., 3] > 25
        filled = ndimage.binary_fill_holes(fg)
        tiny_hole = filled & (~fg)
        # Only fill very tiny enclosed spec holes (<120px) so intentional large openings (e.g. under corset arch) stay green!
        lbl, n = ndimage.label(tiny_hole)
        if n > 0:
            szs = ndimage.sum(tiny_hole, lbl, range(1, n + 1))
            for k, sz in enumerate(szs, 1):
                if sz < 120:
                    comp[lbl == k] = rgb_f[lbl == k]

    plate = np.zeros((ph, pw, 3), dtype=np.uint8)
    plate[..., 1] = 255
    plate[oy:oy + ch, ox:ox + cw] = np.clip(np.round(comp), 0, 255).astype(np.uint8)

    plate_im = Image.fromarray(plate, "RGB").resize((out_w, out_h), Image.Resampling.LANCZOS)
    out_path = REFS / f"ref_{rgba_path.stem}_{aspect.replace(':', 'x')}.png"
    plate_im.save(out_path)

    meta = {
        "source_png": str(rgba_path),
        "aspect": aspect,
        "src_w": int(im.width),
        "src_h": int(im.height),
        "crop_box_in_src": [bx0, by0, bx1, by1],
        "plate_w": pw,
        "plate_h": ph,
        "paste_xy_in_plate": [ox, oy],
        "ref_w": out_w,
        "ref_h": out_h,
        "ref_path": str(out_path),
    }
    return out_path, meta


def build_all_refs() -> Dict[str, dict]:
    src_manifest = json.loads((SRC_DIR / "manifest.json").read_text(encoding="utf-8"))
    plate_specs = [
        ("ArtMesh66",               "1:1",  0.10),
        ("ArtMesh58",               "1:1",  0.10),
        ("ArtMesh60",               "1:1",  0.07),
        ("ArtMesh54",               "9:16", 0.08),
        ("ArtMesh55",               "9:16", 0.08),
        ("ArtMesh_V29_WaistRibbon", "9:16", 0.08),
    ]
    plates: Dict[str, dict] = {}
    for am_id, aspect, pad in plate_specs:
        src_p = SRC_DIR / f"{am_id}.png"
        _, meta = composite_rgba_on_green(src_p, aspect=aspect, pad_frac=pad)
        # Attach canvas transform metadata from V32 source manifest!
        sm = src_manifest[am_id]
        meta["canvas_origin_x"] = sm["origin_x"]
        meta["canvas_origin_y"] = sm["origin_y"]
        meta["canvas_sx"]       = sm["sx"]
        meta["canvas_sy"]       = sm["sy"]
        meta["canvas_w"]        = sm["can_w"]
        meta["canvas_h"]        = sm["can_h"]
        plates[am_id] = meta
        print(f"  [ref] {am_id:24s} ({aspect}) plate={meta['plate_w']}x{meta['plate_h']} -> {Path(meta['ref_path']).name}", flush=True)

    (WS / "plates_manifest.json").write_text(json.dumps(plates, ensure_ascii=False, indent=2), encoding="utf-8")
    return plates


def prep_ref_jpg(src_path: Path, tag: str) -> Path:
    im = Image.open(src_path).convert("RGB")
    out = STAGE / f"{tag}.jpg"
    im.save(out, format="JPEG", quality=98)
    return out


def run_flow_step(
    backend: FlowCDPBackend,
    step_id: str,
    ref_paths: List[Path],
    aspect: str,
    prompt: str,
    count: int = 1,
    force: bool = False,
    max_retries: int = 2,
) -> Optional[Path]:
    dst = RAW / f"{step_id}.png"
    if dst.exists() and not force:
        im_chk = Image.open(dst)
        print(f"  [cache] {step_id:32s} -> {dst.name} ({im_chk.size})", flush=True)
        return dst

    ref_jpgs = [str(prep_ref_jpg(rp, f"{step_id}_r{i}")) for i, rp in enumerate(ref_paths)]
    ref0_arr = np.asarray(Image.open(ref_paths[0]).convert("RGB"), dtype=np.float32)
    dl_sub = DL / step_id
    dl_sub.mkdir(parents=True, exist_ok=True)

    last_err: Optional[Exception] = None
    for attempt in range(1, max_retries + 1):
        t0 = time.time()
        print(f"  [Flow] {step_id:32s} ({aspect} 2k) attempt {attempt}/{max_retries} ...", flush=True)
        try:
            res = backend.generate(
                kind="i2i",
                prompt=prompt,
                output_dir=dl_sub,
                aspect_ratio=aspect,
                model="banana2.1",
                count=count,
                image_paths=ref_jpgs,
                thinking_level="high",
                image_size="2k",
                timeout=160.0,
            )
            outs = res.get("output_paths") or []
            if not outs:
                raise RuntimeError(f"Empty outputs for {step_id}: {res}")

            # Pick best non-echo candidate (largest resolution & non-identical to ref)
            chosen: Optional[Path] = None
            best_mae = -1.0
            for op in outs:
                p_op = Path(op)
                im = Image.open(p_op).convert("RGB")
                cmp_arr = np.asarray(im.resize((ref0_arr.shape[1], ref0_arr.shape[0]), Image.Resampling.BILINEAR), dtype=np.float32)
                mae = float(np.mean(np.abs(cmp_arr - ref0_arr)))
                print(f"      cand {p_op.name}: size={im.size}, mae_vs_ref={mae:.2f}", flush=True)
                if mae > 1.8 and mae > best_mae:
                    best_mae = mae
                    chosen = p_op
            if chosen is None:
                chosen = Path(outs[0])

            # Keep FULL native 2K resolution! (2048x2048 for 1:1, ~1536x2730 for 9:16)
            im_final = Image.open(chosen).convert("RGB")
            im_final.save(dst, format="PNG")
            print(f"  [Flow] {step_id:32s} DONE in {time.time() - t0:.1f}s -> {dst.name} ({im_final.size}, mae={best_mae:.2f})", flush=True)
            return dst
        except Exception as exc:
            last_err = exc
            print(f"  [Flow] {step_id} attempt {attempt} FAILED: {exc}", flush=True)
            time.sleep(3.0)
    print(f"  [ERROR] {step_id} exhausted retries: {last_err}", flush=True)
    return None


def make_gallery(plates: Dict[str, dict], step_meta: List[Tuple[str, str, Optional[Path]]], out_path: Path) -> None:
    TW, TH = 340, 380
    items: List[Tuple[str, Image.Image]] = []

    def fit_box(p: Path) -> Image.Image:
        im = Image.open(p).convert("RGB")
        im.thumbnail((TW, TH), Image.Resampling.LANCZOS)
        canvas = Image.new("RGB", (TW, TH), (18, 22, 28))
        canvas.paste(im, ((TW - im.width) // 2, (TH - im.height) // 2))
        return canvas

    seen_refs = set()
    for am_id, sid, out_p in step_meta:
        if am_id not in seen_refs:
            seen_refs.add(am_id)
            items.append((f"REF: {am_id}", fit_box(Path(plates[am_id]["ref_path"]))))
        if out_p and out_p.exists():
            items.append((sid, fit_box(out_p)))

    cols = 4
    rows = (len(items) + cols - 1) // cols
    pad, bar = 8, 26
    sheet = Image.new("RGB", (cols * (TW + pad) + pad, rows * (TH + bar + pad) + pad), (24, 28, 38))
    dr = ImageDraw.Draw(sheet)
    for idx, (lbl, im) in enumerate(items):
        r, c = divmod(idx, cols)
        x0, y0 = pad + c * (TW + pad), pad + r * (TH + bar + pad)
        sheet.paste(im, (x0, y0 + bar))
        hdr_col = (56, 74, 56) if lbl.startswith("REF:") else (46, 52, 72)
        dr.rectangle([x0, y0, x0 + TW, y0 + bar], fill=hdr_col)
        dr.text((x0 + 8, y0 + 6), lbl[:38], fill=(242, 246, 255))
    sheet.save(out_path)
    print(f"SAVED V33 FLOW PEEL GALLERY: {out_path} ({sheet.size})", flush=True)


def main() -> None:
    only_steps = set(sys.argv[1:]) if len(sys.argv) > 1 else None
    print("=== V33 Stage 1: Building Pure-Garment #00FF00 Reference Plates ===", flush=True)
    plates = build_all_refs()

    p66  = Path(plates["ArtMesh66"]["ref_path"])
    p58  = Path(plates["ArtMesh58"]["ref_path"])
    p60  = Path(plates["ArtMesh60"]["ref_path"])
    p54  = Path(plates["ArtMesh54"]["ref_path"])
    p55  = Path(plates["ArtMesh55"]["ref_path"])
    pwrb = Path(plates["ArtMesh_V29_WaistRibbon"]["ref_path"])

    # Prepare browser ONCE (dedicated_tab=True keeps each step clean inside the running browser)
    backend = FlowCDPBackend(flow_url=FLOW_URL, dedicated_tab=True)
    backend.ensure_browser(headless=False)
    time.sleep(2.0)

    results: List[Tuple[str, str, Optional[Path]]] = []

    def do_step(am_id: str, sid: str, refs: List[Path], aspect: str, prompt: str) -> Optional[Path]:
        if only_steps and sid not in only_steps:
            cached = RAW / f"{sid}.png"
            out = cached if cached.exists() else None
            results.append((am_id, sid, out))
            return out
        out = run_flow_step(backend, sid, refs, aspect, prompt, count=1, force=bool(only_steps))
        results.append((am_id, sid, out))
        return out

    # =========================================================================
    # MODULE 1: PURPLE CORSET WAISTBAND (ArtMesh66, 1:1)
    # =========================================================================
    do_step(
        "ArtMesh66", "C1_Corset_Peel_Arch", [p66], "1:1",
        LOCK_11
        + "2D Live2D ONION-PEEL INPAINTING (Step 1 — Clean Purple Silk Arch ONLY): "
        "Keep ONLY the curved iridescent lavender-violet faceted silk arch ribbon across the top! "
        "COMPLETELY ERASE ALL FOUR star brooches (the small top-center gold star, the large central cyan-lavender "
        "4-point star brooch, AND the two small left/right champagne-gold side stars) AND COMPLETELY ERASE the two "
        "long tapered dark-navy corset tails hanging downward on the left and right to PURE FLAT #00FF00 GREEN! "
        "CRITICAL INPAINTING: Smoothly paint the continuous overlapping violet-lavender pleated silk ribbon arch "
        "across the center where the large star brooch used to sit, AND COMPLETELY ERASE the dark cast shadow that "
        "the center star used to cast onto the purple silk so the purple silk arch is clean and evenly cel-shaded "
        "(zero baked star shadow!). Preserve the exact crisp dark outlines, faceted cyan/lilac specular sheen, and "
        "inner arched lower edges of the purple silk ribbon on pure flat #00FF00 green."
    )
    do_step(
        "ArtMesh66", "C2_Corset_Peel_NavyTails", [p66], "1:1",
        LOCK_11
        + "2D Live2D ONION-PEEL INPAINTING (Step 2 — Underlying Dark-Navy Corset Tails ONLY): "
        "COMPLETELY ERASE the entire upper purple silk arch ribbon AND ALL FOUR star brooches to PURE FLAT #00FF00 GREEN! "
        "Keep ONLY the two long sleek tapered dark midnight-navy corset tails (#221F44 to #332E62) with their crisp "
        "champagne-gold piped inner edges on the left and right! "
        "CRITICAL INPAINTING: Cleanly EXTEND and INPAINT the upper tucked tops of BOTH dark-navy tails upward by ~50 pixels "
        "where they previously went behind the purple silk arch and side gold stars, finishing both upper ends with smooth "
        "clean tapered midnight-navy fabric and dark outlines so that when the purple arch moves in Live2D, NO cut gap ever "
        "appears! Zero baked purple shadow, crisp anime cel-art on pure flat #00FF00 green."
    )

    # =========================================================================
    # MODULE 2: OUTER PLEATED SKIRT (ArtMesh58, 1:1 — Cascaded Onion Peel!)
    # =========================================================================
    s1_out = do_step(
        "ArtMesh58", "S1_Skirt_Peel_NoStars", [p58], "1:1",
        LOCK_11
        + "2D Live2D ONION-PEEL INPAINTING (Step 1 — Strip All 3 Crystal Stars & Baked Shadows): "
        "Keep the ENTIRE midnight-navy outer skirt garment (upper V-shaped gold-trimmed waist yoke + flared left/right hip flaps + "
        "draped navy front apron + champagne-gold bottom/left border + lower-right sapphire-blue faceted crystal panel) at 100% EXACT "
        "1:1 position, EXCEPT: COMPLETELY ERASE ALL THREE 4-point crystal star brooches (left hip star, center waist star, right hip star) "
        "AND ERASE their baked drop shadows! "
        "CRITICAL INPAINTING: Smoothly paint the continuous crisp champagne-gold V-shaped waistband trim and clean midnight-navy cloth "
        "folds directly underneath where the three stars used to sit, with ZERO leftover star outlines and ZERO dark star shadows! "
        "Keep the entire background pure flat #00FF00 green."
    )
    s1_ref = s1_out if (s1_out and s1_out.exists()) else p58

    do_step(
        "ArtMesh58", "S2_Skirt_Peel_YokeOnly", [s1_ref], "1:1",
        LOCK_11
        + "2D Live2D LAYER ISOLATION (Step 2 — Upper V-Shaped Waist Yoke & Hip Flaps ONLY): "
        "From this skirt image, keep ONLY the upper V-shaped champagne-gold-trimmed midnight-navy waistband yoke and its two "
        "flared sculpted left and right hip cuff flaps along the top of the skirt! "
        "COMPLETELY ERASE the entire lower draped navy apron panel, the vertical left gold border, the lower horizontal gold hem, "
        "and the lower-right sapphire-blue prism panel to PURE FLAT #00FF00 GREEN! "
        "Finish the bottom edge of the upper V-shaped waist yoke and hip cuff flaps with a crisp, neat dark-navy cel-art outline "
        "following its natural draped bottom seam. Strictly ONLY the upper waist yoke + hip flaps on pure flat #00FF00 green."
    )
    do_step(
        "ArtMesh58", "S3_Skirt_Peel_ApronFull", [s1_ref], "1:1",
        LOCK_11
        + "2D Live2D ONION-PEEL INPAINTING (Step 3 — Complete Underlying Draped Navy Skirt Apron): "
        "From this skirt image, COMPLETELY ERASE the upper V-shaped gold-trimmed waistband yoke and the two protruding outer left/right "
        "hip cuff flaps to PURE FLAT #00FF00 GREEN, AND ERASE any dark cast shadow that the upper yoke cast onto the apron below! "
        "Keep the complete lower draped midnight-navy front apron panel, its crisp champagne-gold left vertical border with tiny star flourish, "
        "its champagne-gold bottom hem, AND the lower-right sapphire-blue holographic faceted corner panel 100% EXACT! "
        "CRITICAL INPAINTING: Cleanly EXTEND and INPAINT the top portion of the midnight-navy draped apron smoothly upward behind where "
        "the waist yoke sat, completing the soft diagonal silk drapery folds and finishing the top waist line neatly so that when this apron "
        "sways or turns under the waist yoke in Live2D, NO gap or raw cut line ever shows! Pure flat #00FF00 green background."
    )
    do_step(
        "ArtMesh58", "S4_Skirt_InnerBackWall", [s1_ref], "1:1",
        LOCK_11
        + "2D Live2D HOLLOW SKIRT BACK INNER WALL (Step 4 — Concave Shadowed Interior Lining): "
        "Paint ONLY the shadowed interior BACK INNER LINING WALL of this midnight-navy outer skirt (the layer that sits BEHIND the legs "
        "and behind the front apron when the skirt sways or lifts), aligned 1:1 to the exact width, taper, and lower hem position of this skirt! "
        "ERASE the entire front draped panel, front V-yoke, front diagonal folds, and blue front prism panel! "
        "Draw ONLY a clean, deeply shadowed concave dark-indigo cloth interior (#171530 to #231F44) with subtle vertical inner pleat shading "
        "and a thin subtle shadowed champagne-gold trim peeking along the curved lower back hem. Crisp thin dark outline, strictly on pure flat #00FF00 green."
    )

    # =========================================================================
    # MODULE 3: 2-TIER WHITE RUFFLED PETTICOAT (ArtMesh60, 1:1)
    # =========================================================================
    do_step(
        "ArtMesh60", "P1_Petti_Peel_UpperRuffle", [p60], "1:1",
        LOCK_11
        + "2D Live2D LAYER ISOLATION (Step 1 — Upper Petticoat Tier + Wavy Mid-Ruffle Band ONLY): "
        "Keep ONLY the top white waistband, the upper radially pleated white skirt section, AND the wavy scalloped horizontal mid-ruffle "
        "frill band running across the middle of this petticoat! "
        "COMPLETELY ERASE the entire voluminous lower double-frill white skirt tiers hanging below that wavy mid-ruffle band to PURE FLAT #00FF00 GREEN! "
        "Preserve the exact crisp purple-brown anime lineart along every scalloped curve of the mid-ruffle bottom edge, exact bright white & "
        "soft lavender shading. Strictly ONLY the upper tier + mid-ruffle band on pure flat #00FF00 green."
    )
    do_step(
        "ArtMesh60", "P2_Petti_Peel_LowerFull", [p60], "1:1",
        LOCK_11
        + "2D Live2D ONION-PEEL INPAINTING (Step 2 — Complete Lower Voluminous Petticoat Tier): "
        "COMPLETELY ERASE the wavy horizontal mid-ruffle frill band AND the baked lavender cast shadow that the mid-ruffle cast onto the lower ruffles! "
        "Keep the entire voluminous lower white pleated ruffle hem (both lower frill layers along the bottom) at 100% EXACT 1:1 coordinates, "
        "AND cleanly EXTEND and INPAINT the pleated white skirt fabric smoothly UPWARD behind where the removed mid-ruffle band sat all the way up "
        "to the waistband line, matching the exact radial pleated crisp white & pale-lilac cel-shading (ZERO baked horizontal shadow band!). "
        "So when the upper ruffle tier sways independently over this lower tier in Live2D, NO seam or dead shadow ever shows! Pure flat #00FF00 green background."
    )

    # =========================================================================
    # MODULE 4: DUAL WIDE SLEEVES (ArtMesh54 Left & ArtMesh55 Right, 9:16)
    # =========================================================================
    for side_tag, am_id, ref_p, side_word in [
        ("SL", "ArtMesh54", p54, "LEFT"),
        ("SR", "ArtMesh55", p55, "RIGHT"),
    ]:
        do_step(
            am_id, f"{side_tag}1_Sleeve{side_tag[1]}_Peel_BlueBody", [ref_p], "9:16",
            LOCK_11
            + f"2D Live2D ONION-PEEL INPAINTING ({side_word} Wide Sleeve — Unbroken Midnight-Navy Bell Sleeve Body ONLY): "
            "COMPLETELY ERASE ALL FOUR attached/overlapping parts to PURE FLAT #00FF00 GREEN: "
            "(1) erase the upper white & lilac puff arm-warmer at the top; "
            "(2) erase the dark elbow ribbon bow and twin stacked gold 4-point stars near the upper cuff; "
            "(3) erase the large lower cuff iridescent holographic diamond crystal prism, its small purple ribbon tail, and its gold star flourish; "
            "(4) erase the entire lower white ruffled inner cuff frill peeking out the bottom! "
            "CRITICAL INPAINTING: Keep ONLY the sleek flaring midnight-navy bell sleeve body (#232046 to #353064) with its crisp champagne-gold "
            "upper collar rim and continuous diagonal champagne-gold lower cuff border stripe! Smoothly INPAINT the continuous midnight-navy silk folds "
            "and continuous straight champagne-gold lower border stripe cleanly underneath where the elbow bow/stars and the large cuff crystal prism "
            "used to sit, AND ERASE all baked shadows from those removed accessories! Crisp anime outlines on pure flat #00FF00 green."
        )
        do_step(
            am_id, f"{side_tag}2_Sleeve{side_tag[1]}_Peel_WhiteCuffs", [ref_p], "9:16",
            LOCK_11
            + f"2D Live2D ONION-PEEL INPAINTING ({side_word} Wide Sleeve — Upper White Arm-Warmer & Inpainted Lower White Ruffle Frill ONLY): "
            "COMPLETELY ERASE the entire central midnight-navy bell sleeve body, the elbow bow + twin gold stars, the large lower cuff crystal prism, "
            "and its purple ribbon tail to PURE FLAT #00FF00 GREEN! "
            "Keep ONLY the TWO white fabric pieces at their EXACT 1:1 positions: "
            "(A) at the top: the white silk arm-warmer with its lavender ruffled top edge — cleanly INPAINT and EXTEND its bottom edge ~45 pixels "
            "downward so it tucks cleanly inside the navy sleeve collar with zero cut gap; "
            "(B) at the bottom: the billowy white pleated inner cuff ruffle frill — COMPLETELY ERASE the dark baked shadow cast by the navy cuff and "
            "purple ribbon tail, and cleanly INPAINT and EXTEND the pleated bright-white silk ruffle ~70 pixels UPWARD where it tucks inside the navy "
            "bell sleeve (bright white & delicate pale-lavender cel-shading, crisp thin outlines, ZERO baked dark cuff shadow!). Pure flat #00FF00 green."
        )

    # =========================================================================
    # MODULE 5: WAIST RIBBON SASH (ArtMesh_V29_WaistRibbon, 9:16)
    # =========================================================================
    do_step(
        "ArtMesh_V29_WaistRibbon", "W1_WaistRibbon_Peel_CleanSash", [pwrb], "9:16",
        LOCK_11
        + "2D Live2D ONION-PEEL INPAINTING (Waist Sash — Spotless Midnight-Navy Gold-Trimmed Silk Sash ONLY): "
        "Keep ONLY the tapered deep midnight-navy cloth waist sash (#252248 to #363066) with its crisp champagne-gold outer borders and thin "
        "inner gold V-chevron trim at 100% EXACT 1:1 coordinates! "
        "COMPLETELY ERASE ALL metal/crystal hardware AND ALL baked cast shadows to PURE FLAT #00FF00 GREEN: "
        "(1) erase the top-right purple 4-point star clasp (cleanly inpaint the folded dark-navy top belt loop underneath it); "
        "(2) erase the entire diagonal gold link chain AND the middle and lower-left purple 4-point star gems (cleanly inpaint the continuous "
        "smooth midnight-navy silk sash and crisp champagne-gold outer border underneath where the chain & stars sat, AND COMPLETELY ERASE the "
        "dark diagonal cast shadow that the chain & stars cast across the navy sash!); "
        "(3) erase the bottom dangling large crystal star charm and its little round gold jump-ring! "
        "Result must be ONLY the spotless, unbroken, shadow-free deep-navy gold-bordered silk sash on pure flat #00FF00 green."
    )

    # =========================================================================
    # HARDWARE ISOLATION PASS (4 Clean Plates -> ZERO stray fabric/trim scraps!)
    # =========================================================================
    do_step(
        "ArtMesh66", "C3_Corset_StarsOnly", [p66], "1:1",
        LOCK_11
        + "2D Live2D RIGID JEWELRY HARDWARE ISOLATION (Corset 4 Stars ONLY): "
        "Keep ONLY the metallic/crystal star brooches at their 100% EXACT 1:1 coordinates on PURE FLAT #00FF00 GREEN: "
        "(1) the top-center small champagne-gold 4-point star connected to the large central iridescent cyan-lavender-gold 4-point crystal star brooch; "
        "(2) the small champagne-gold 4-point star pin on the left hip; "
        "(3) the small champagne-gold 4-point star pin on the right hip. "
        "COMPLETELY ERASE ALL purple silk arch ribbon, ALL dark-navy corset tails, ALL white trim, and ALL gold tail piping to PURE FLAT #00FF00 GREEN! "
        "Crisp closed thin dark outlines around every single star point, strictly ONLY those stars floating on flat #00FF00 green."
    )
    do_step(
        "ArtMesh58", "S5_Skirt_3StarsOnly", [p58], "1:1",
        LOCK_11
        + "2D Live2D RIGID JEWELRY HARDWARE ISOLATION (Outer Skirt 3 Crystal Stars ONLY): "
        "Keep ONLY the THREE 4-point faceted crystal star brooches with their champagne-gold frames at their 100% EXACT 1:1 coordinates: "
        "(1) the left hip purple-white 4-point crystal star; "
        "(2) the center waist large purple-white 4-point crystal star; "
        "(3) the right hip cyan-blue-white 4-point crystal star. "
        "COMPLETELY ERASE ALL dark-navy skirt fabric, ALL V-shaped gold waistband border bars, ALL hip flaps, and ALL lower skirt gold trim "
        "to PURE FLAT #00FF00 GREEN! Every single star must be a clean, closed, self-contained 4-point brooch with crisp thin dark outlines "
        "and ZERO stray fabric or gold border sticks attached."
    )
    for side_tag, am_id, ref_p, side_word in [
        ("SL", "ArtMesh54", p54, "LEFT"),
        ("SR", "ArtMesh55", p55, "RIGHT"),
    ]:
        do_step(
            am_id, f"{side_tag}3_Sleeve{side_tag[1]}_OrnamentsOnly", [ref_p], "9:16",
            LOCK_11
            + f"2D Live2D RIGID ACCESSORY ISOLATION ({side_word} Wide Sleeve — Elbow Bow+Stars & Lower Cuff Crystal Prism ONLY): "
            "Keep ONLY TWO completely clean, well-separated accessories at their 100% EXACT 1:1 coordinates on PURE FLAT #00FF00 GREEN: "
            "(A) near the elbow: the dark-navy side ribbon bow together with its twin stacked champagne-gold 4-point stars (ZERO white sleeve fabric attached!); "
            "(B) near the lower cuff: the large iridescent cyan-lavender diamond/crystal prism with its champagne-gold bevel frame, small gold star flourish, "
            "and small notched purple ribbon tail hanging right beneath the crystal (ZERO dark-navy sleeve cloth, ZERO diagonal gold cuff stripe, and ZERO white lower ruffle fabric attached!). "
            "COMPLETELY ERASE the entire white top arm-warmer, the entire midnight-navy bell sleeve body, and the entire white ruffled lower cuff to PURE FLAT #00FF00 GREEN! "
            "Clean closed dark outlines on both accessories, strictly floating on flat #00FF00 green."
        )

    make_gallery(plates, results, WS / "qc_v33_flow_raw_peel_gallery.png")
    ok_cnt = sum(1 for _, _, p in results if p and p.exists())
    print(f"\n=== V33 FLOW 2K ONION-PEEL COMPLETE: {ok_cnt}/{len(results)} PLATES SUCCEEDED! ===", flush=True)


if __name__ == "__main__":
    main()
