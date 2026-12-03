r"""StarNeko V21 Commercial-Grade Facial Layer Flow Resplit Engine (Eyes x2 Heterochromia + Plush AEIOU Mouth).

Commercial Live2D facial split logic:
  - Per Eye (Viewer-Left Ruby-Pink & Viewer-Right Golden-Amber, 1:1 locked to 224x224 -> 1024x1024):
      1. UpperLash_Main      (smooth upper lash arch, bends cleanly for plush blink & crescent smile)
      2. UpperLash_Wing      (outer upturned lash wings/flicks, flutters independently on LashPhys!)
      3. LowerLash           (delicate lower lash line)
      4. DoubleEyelid_Shadow (double-eyelid crease + warm soft upper-eyelid shading)
      5. AegyoSal_Smile      (native skin-matched warm under-eye aegyo-sal highlight/blush for smile!)
      6. Iris_Base           (100% complete unobstructed circular iris disk — zero cut-off on EyeBall XY!)
      7. Iris_Pupil_Star     (central glossy pupil core + starry inner iris ring — Phase-1 jelly!)
      8. Iris_BottomGlow     (luminous watery crescent moon glow along lower iris — Phase-2 jelly!)
      9. Highlight_Main      (crisp upper-left main white specular — Phase-1 bounce!)
     10. Highlight_Sub       (crisp lower-right secondary sparkle + micro stars — Phase-2 delayed bounce!)
  - Mouth (1:1 locked to 224x224 -> 1024x1024):
      1. Mouth_ClosedLine    (cleaned crisp closed smile line)
      2. Mouth_UpperLipLine  (smooth arched open upper lip contour)
      3. Mouth_LowerLipLine  (smooth ROUNDED U-shaped lower lip contour — zero pointy V-notch + lip gloss shadow!)
      4. Mouth_Cavity        (smooth rounded oval deep-plum-to-coral inner mouth interior)
      5. Mouth_Mask          (exact smooth oval oral mask)
      6. Mouth_UpperTeeth    (pearly-white curved upper teeth bar)
      7. Mouth_CatFangs      (independent cute twin tiny cat fangs!)
      8. Mouth_LowerTeeth    (subtle curved lower teeth rim)
      9. Mouth_Tongue        (plush smooth rounded pink tongue with tip highlight)
     10. Mouth_UpperLipSkin & Mouth_LowerLipSkin (100% skin-matched feathered lip-skin covers!)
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
from starneko_v5_cherrypick_bank import matte_white_bg_clean

WS = Path(os.environ.get("LIVE2D_WORKSPACE", ".")) / r"output\star_neko_v21_face_split"
RAW = WS / "raw_flow"
PARTS = WS / "parts_rgba"
DL = WS / "_flow_dl"
STAGE = Path.home() / ".gflow" / "v21_face_split"
FLOW_URL = "https://flow.google.com/project/9d9d9b0e-9e65-4afc-aeef-8ee8bcee7de3"

for _d in (RAW, PARTS, DL, STAGE):
    _d.mkdir(parents=True, exist_ok=True)

LOCK_HEADER = (
    "CRITICAL 1:1 PIXEL REGISTRATION LOCK: Keep the EXACT pixel coordinates, size, proportions, "
    "curvature, and framing of the input anime image 100% IDENTICAL (ZERO zoom, ZERO crop, ZERO shift, "
    "ZERO re-centering, ZERO rotation). Match the exact anime cel-shading art style, crisp thin dark-plum-brown "
    "outlines, and luminous glossy anime quality of the reference image. "
)


def prep_ref_jpg(src_path: Path, tag: str) -> Path:
    im = Image.open(src_path).convert("RGB")
    out = STAGE / f"{tag}.jpg"
    im.save(out, format="JPEG", quality=97)
    return out


def run_step(
    backend: FlowCDPBackend,
    step_id: str,
    ref_path: Path,
    prompt: str,
    count: int = 2,
    force: bool = False,
    max_retries: int = 3,
) -> List[Path]:
    cached = [RAW / f"{step_id}_c{i}.png" for i in range(count)]
    if all(p.exists() for p in cached) and not force:
        print(f"  [cache] {step_id} -> skip Flow", flush=True)
        return cached

    ref_jpg = prep_ref_jpg(ref_path, step_id)
    dl_sub = DL / step_id
    dl_sub.mkdir(parents=True, exist_ok=True)
    last_err: Optional[Exception] = None
    for attempt in range(1, max_retries + 1):
        t0 = time.time()
        print(f"  [Flow] {step_id} (1:1 2k x{count}) attempt {attempt}/{max_retries} ...", flush=True)
        try:
            res = backend.generate(
                kind="i2i",
                prompt=prompt,
                output_dir=dl_sub,
                aspect_ratio="1:1",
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
                im = Image.open(op).convert("RGB").resize((1024, 1024), Image.Resampling.LANCZOS)
                dst = RAW / f"{step_id}_c{ci}.png"
                im.save(dst, format="PNG")
                saved.append(dst)
            print(f"  [Flow] {step_id} DONE in {time.time() - t0:.1f}s -> {[p.name for p in saved]}", flush=True)
            return saved
        except Exception as exc:
            last_err = exc
            print(f"  [Flow] {step_id} attempt {attempt} FAILED: {exc}", flush=True)
            time.sleep(5.0)
    raise RuntimeError(f"{step_id} failed: {last_err}")


def matte_black_bg_luminous(im_rgb: Image.Image, noise_floor: float = 16.0) -> np.ndarray:
    """Extract luminous highlights / watery glows painted on pure #000000 black background cleanly."""
    rgb = np.array(im_rgb.convert("RGB"), dtype=np.float32)
    mx = np.max(rgb, axis=-1)
    # Remove low dark compression floor cleanly
    a = np.clip((mx - noise_floor) / (255.0 - noise_floor), 0.0, 1.0)
    # Un-premultiply color against black so semi-transparent glow keeps vibrant bright tint
    safe_a = np.maximum(a, 1e-3)
    unp = np.clip(rgb / safe_a[..., None], 0.0, 255.0)
    unp[a < 0.015] = 0.0
    out = np.zeros((rgb.shape[0], rgb.shape[1], 4), dtype=np.uint8)
    out[..., :3] = np.clip(np.round(unp), 0, 255).astype(np.uint8)
    out[..., 3] = np.clip(np.round(a * 255.0), 0, 255).astype(np.uint8)
    return out


def matte_green_bg_teeth(im_rgb: Image.Image) -> np.ndarray:
    """Clean chroma-green keying with green spill suppression for white teeth + cat fangs."""
    rgb = np.array(im_rgb.convert("RGB"), dtype=np.float32)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    rb_max = np.maximum(r, b)
    greenness = g - rb_max
    # Background green has high greenness (>60) and bright g (>140)
    # Foreground white teeth/fangs have low greenness (~0)
    a = np.clip(1.0 - (greenness - 18.0) / 55.0, 0.0, 1.0)
    # Suppress green fringe spill on edges
    g_clean = np.minimum(g, rb_max + 4.0)
    out = np.zeros((rgb.shape[0], rgb.shape[1], 4), dtype=np.uint8)
    out[..., 0] = np.clip(np.round(r), 0, 255).astype(np.uint8)
    out[..., 1] = np.clip(np.round(g_clean), 0, 255).astype(np.uint8)
    out[..., 2] = np.clip(np.round(b), 0, 255).astype(np.uint8)
    out[..., 3] = np.clip(np.round(a * 255.0), 0, 255).astype(np.uint8)
    out[out[..., 3] < 12, :] = 0
    return out


def bleed_rgb(rgba: np.ndarray, iters: int = 3) -> np.ndarray:
    out = rgba.copy()
    op = out[..., 3] > 18
    out[~op, :3] = 0
    if np.any(op):
        rim = ndimage.binary_dilation(op, iterations=iters) & (~op)
        if np.any(rim):
            _, bi = ndimage.distance_transform_edt(~op, return_indices=True)
            out[rim, :3] = out[bi[0][rim], bi[1][rim], :3]
    return out


def keep_clean_area(rgba: np.ndarray, min_comp: int = 80) -> np.ndarray:
    out = rgba.copy()
    m = out[..., 3] > 20
    lbl, n = ndimage.label(m)
    keep = np.zeros_like(m)
    for k in range(1, n + 1):
        c = lbl == k
        if int(c.sum()) >= min_comp:
            keep |= c
    out[~keep] = 0
    return bleed_rgb(out)


def save_raw_gallery(step_files: Dict[str, List[Path]], out_path: Path):
    items = []
    for sid, paths in step_files.items():
        for i, p in enumerate(paths):
            im = Image.open(p).convert("RGB").resize((300, 300), Image.Resampling.LANCZOS)
            items.append((f"{sid}_c{i}", im))
    cols = 4
    rows = (len(items) + cols - 1) // cols
    pad, bar = 8, 26
    sheet = Image.new("RGB", (cols * (300 + pad) + pad, rows * (300 + bar + pad) + pad), (22, 24, 32))
    dr = ImageDraw.Draw(sheet)
    for idx, (lbl, im) in enumerate(items):
        r, c = divmod(idx, cols)
        x0, y0 = pad + c * (300 + pad), pad + r * (300 + bar + pad)
        sheet.paste(im, (x0, y0 + bar))
        dr.rectangle([x0, y0, x0 + 300, y0 + bar], fill=(44, 48, 64))
        dr.text((x0 + 6, y0 + 6), lbl, fill=(242, 246, 255))
    sheet.save(out_path)
    print(f"SAVED RAW GALLERY: {out_path} {sheet.size}", flush=True)


def main():
    ref_vl = WS / "ref_eye_VL_pink.png"
    ref_vr = WS / "ref_eye_VR_gold.png"
    ref_mopen = WS / "ref_mouth_open.png"

    backend = FlowCDPBackend(flow_url=FLOW_URL, dedicated_tab=False)
    backend.ensure_browser(headless=False)
    time.sleep(2.0)

    specs = [
        # ---- VIEWER-LEFT RUBY-PINK EYE (Char Right Eye) ----
        (
            "E1_VL_LashAndLid",
            ref_vl,
            LOCK_HEADER
            + "Isolate ONLY the anime eye's eyelashes and eyelid crease on a PURE FLAT SOLID #FFFFFF WHITE background, "
            "following professional Live2D (VTuber) eye-part splitting: "
            "COMPLETELY ERASE the eyeball, pink iris, white sclera, highlights, eyebrow, face skin, and purple hair to pure #FFFFFF white! "
            "Keep ONLY at the EXACT 1:1 position: "
            "(1) The plush, crisp dark-plum-black upper eyelash arch with its upturned outer left eyelash wing tips cleanly painted and sharp; "
            "(2) The delicate thin curved lower eyelash line along the bottom edge of the eye; "
            "(3) The thin double-eyelid crease line above the upper lash with a very soft, subtle warm peach-pink eyeshadow blush along the upper lid. "
            "The inside of the eye opening MUST be completely EMPTY pure #FFFFFF white! Razor-clean anime cel-shading.",
        ),
        (
            "E2_VL_IrisBase",
            ref_vl,
            LOCK_HEADER
            + "Paint ONLY the COMPLETE, UNOBSTRUCTED, FULL CIRCULAR/OVAL RUBY-MAGENTA IRIS DISK on a PURE FLAT SOLID #FFFFFF WHITE background, "
            "following Live2D layered jelly-eye splitting! "
            "COMPLETELY ERASE the face skin, eyelashes, eyelids, eyebrow, white sclera, and purple hair to pure #FFFFFF white! "
            "ALSO REMOVE the dark central pupil and ALL white specular highlights! "
            "Paint ONLY the clean, seamless, complete oval ruby-magenta iris disk at the EXACT 1:1 iris position and diameter: "
            "rich deep wine-berry-magenta upper shadow gradient smoothly transitioning into luminous hot-rose-magenta mid-iris and soft pale sakura-pink lower iris, "
            "framed by a clean thin dark-plum outer limbal ring. Extend the top of the iris circle cleanly so it forms a complete uninterrupted oval behind where the upper lash used to be!",
        ),
        (
            "E3_VL_PupilStar",
            ref_vl,
            LOCK_HEADER
            + "Isolate ONLY the CENTRAL DARK GLOSSY PUPIL CORE and subtle starry inner iris ring of the pink eye on a PURE FLAT SOLID #FFFFFF WHITE background, "
            "following Live2D layered jelly-eye splitting! "
            "COMPLETELY ERASE the outer pink iris ring, white sclera, white specular highlights, eyelashes, eyebrow, face skin, and purple hair to pure #FFFFFF white! "
            "Keep ONLY at the EXACT 1:1 pupil center: the deep dark-magenta-plum oval pupil core with a delicate subtle dark-rose starry inner ring around it, clean soft edge on pure #FFFFFF white.",
        ),
        (
            "E4_VL_HighlightsGlow_Black",
            ref_vl,
            LOCK_HEADER
            + "Paint ONLY the luminous sparkling eye highlights and watery lower-iris crescent reflection of this pink anime eye on a PURE FLAT SOLID #000000 BLACK background "
            "(for Live2D additive jelly-eye physics)! "
            "COMPLETELY ERASE all face skin, eyelashes, eyebrow, hair, white sclera, dark pupil, and mid-iris to PURE SOLID #000000 BLACK! "
            "Paint ONLY at their EXACT 1:1 positions on pure #000000 black: "
            "(1) The crisp bright pure-white main oval specular highlight at the upper-right/upper-left of the iris; "
            "(2) Two crisp smaller pure-white secondary sparkle dot/diamond highlights on the lower opposite side of the iris; "
            "(3) A luminous glowing pale sakura-pink-white translucent crescent moon reflection curving smoothly along the lower bottom arc of the iris. "
            "EVERYTHING ELSE must be 100% pure solid #000000 black!",
        ),
        # ---- VIEWER-RIGHT GOLDEN-AMBER EYE (Char Left Eye) ----
        (
            "E5_VR_LashAndLid",
            ref_vr,
            LOCK_HEADER
            + "Isolate ONLY the anime eye's eyelashes and eyelid crease on a PURE FLAT SOLID #FFFFFF WHITE background, "
            "following professional Live2D (VTuber) eye-part splitting: "
            "COMPLETELY ERASE the eyeball, golden iris, white sclera, highlights, eyebrow, face skin, and purple hair to pure #FFFFFF white! "
            "Keep ONLY at the EXACT 1:1 position: "
            "(1) The plush, crisp dark-plum-black upper eyelash arch with its upturned outer right eyelash wing tips cleanly painted and sharp; "
            "(2) The delicate thin curved lower eyelash line along the bottom edge of the eye; "
            "(3) The thin double-eyelid crease line above the upper lash with a very soft, subtle warm peach-pink eyeshadow blush along the upper lid. "
            "The inside of the eye opening MUST be completely EMPTY pure #FFFFFF white! Razor-clean anime cel-shading.",
        ),
        (
            "E6_VR_IrisBase",
            ref_vr,
            LOCK_HEADER
            + "Paint ONLY the COMPLETE, UNOBSTRUCTED, FULL CIRCULAR/OVAL GOLDEN-AMBER IRIS DISK on a PURE FLAT SOLID #FFFFFF WHITE background, "
            "following Live2D layered jelly-eye splitting! "
            "COMPLETELY ERASE the face skin, eyelashes, eyelids, eyebrow, white sclera, and purple hair to pure #FFFFFF white! "
            "ALSO REMOVE the dark central pupil and ALL white specular highlights! "
            "Paint ONLY the clean, seamless, complete oval golden-amber iris disk at the EXACT 1:1 iris position and diameter: "
            "rich deep burnt-honey-amber upper shadow gradient smoothly transitioning into luminous warm gold-ochre mid-iris and bright sunlit lemon-gold lower iris, "
            "framed by a clean thin dark-espresso outer limbal ring. Extend the top of the iris circle cleanly so it forms a complete uninterrupted oval behind where the upper lash used to be!",
        ),
        (
            "E7_VR_PupilStar",
            ref_vr,
            LOCK_HEADER
            + "Isolate ONLY the CENTRAL DARK GLOSSY PUPIL CORE and subtle starry inner iris ring of the golden eye on a PURE FLAT SOLID #FFFFFF WHITE background, "
            "following Live2D layered jelly-eye splitting! "
            "COMPLETELY ERASE the outer golden iris ring, white sclera, white specular highlights, eyelashes, eyebrow, face skin, and purple hair to pure #FFFFFF white! "
            "Keep ONLY at the EXACT 1:1 pupil center: the deep dark-espresso-amber oval pupil core with a delicate subtle warm-brown starry inner ring around it, clean soft edge on pure #FFFFFF white.",
        ),
        (
            "E8_VR_HighlightsGlow_Black",
            ref_vr,
            LOCK_HEADER
            + "Paint ONLY the luminous sparkling eye highlights and watery lower-iris crescent reflection of this golden anime eye on a PURE FLAT SOLID #000000 BLACK background "
            "(for Live2D additive jelly-eye physics)! "
            "COMPLETELY ERASE all face skin, eyelashes, eyebrow, hair, white sclera, dark pupil, and mid-iris to PURE SOLID #000000 BLACK! "
            "Paint ONLY at their EXACT 1:1 positions on pure #000000 black: "
            "(1) The crisp bright pure-white main oval specular highlight at the upper-left of the iris; "
            "(2) Two crisp smaller pure-white secondary sparkle dot/diamond highlights on the lower opposite side of the iris; "
            "(3) A luminous glowing pale warm lemon-gold-white translucent crescent moon reflection curving smoothly along the lower bottom arc of the iris. "
            "EVERYTHING ELSE must be 100% pure solid #000000 black!",
        ),
        # ---- COMMERCIAL PLUSH MOUTH SPLIT ----
        (
            "M1_Mouth_CleanLines",
            ref_mopen,
            LOCK_HEADER
            + "Isolate and refine ONLY the OPEN MOUTH OUTLINES on a PURE FLAT SOLID #FFFFFF WHITE background, "
            "following professional Live2D mouth splitting! "
            "COMPLETELY ERASE the eyes, face skin, jaw outline, chin, purple hair, teeth, fangs, tongue, and dark oral interior to pure #FFFFFF white! "
            "Paint ONLY at the EXACT 1:1 mouth position: "
            "(1) The crisp smooth thin dark-brown-plum upper lip line curving gently across the top with cute slightly upturned corners; "
            "(2) A 100% SMOOTH, ROUNDED, CONTINUOUS U-SHAPED lower lip line (FIX and REMOVE the small pointy V-dip at the bottom center of the reference — make the bottom curve silky smooth and round like a plush anime mouth!), "
            "with a very delicate soft peach-pink lower-lip gloss tint just below the lower line. "
            "The interior inside the mouth outline MUST be completely EMPTY pure #FFFFFF white!",
        ),
        (
            "M2_Mouth_Cavity",
            ref_mopen,
            LOCK_HEADER
            + "Paint ONLY the SMOOTH ROUNDED OVAL INNER MOUTH CAVITY FILL on a PURE FLAT SOLID #FFFFFF WHITE background, "
            "following professional Live2D mouth splitting! "
            "COMPLETELY ERASE the face skin, eyes, chin, hair, white teeth, cat fangs, pink tongue, and black outer lip lines to pure #FFFFFF white! "
            "Paint ONLY at the EXACT 1:1 mouth opening position: a completely filled, silky smooth rounded D-shaped/oval dark oral interior shading "
            "(deep warm plum-maroon upper palate shadow fading smoothly into warm coral-burgundy lower interior), with a 100% smooth rounded bottom edge (NO pointy dip at the bottom!).",
        ),
        (
            "M3_Mouth_Tongue",
            ref_mopen,
            LOCK_HEADER
            + "Paint ONLY the PLUSH ROUNDED ANIME PINK TONGUE on a PURE FLAT SOLID #FFFFFF WHITE background, "
            "following professional Live2D mouth splitting! "
            "COMPLETELY ERASE the face skin, eyes, hair, dark mouth cavity, white teeth, fangs, and mouth outline to pure #FFFFFF white! "
            "Paint ONLY at the EXACT 1:1 tongue position: a cute, plump, 100% smoothly rounded oval soft peach-pink anime tongue "
            "with a gentle warm coral-pink top curve, soft lighter pink glossy highlight near the center-bottom, and a completely smooth rounded bottom (NO pointy V-notch!).",
        ),
        (
            "M4_Mouth_TeethFangs_Green",
            ref_mopen,
            LOCK_HEADER
            + "Paint ONLY the ANIME UPPER TEETH WITH CUTE TWIN TINY CAT FANGS AND SUBTLE LOWER TEETH on a PURE FLAT SOLID #00FF00 BRIGHT CHROMA-GREEN background, "
            "following professional Live2D mouth splitting! "
            "COMPLETELY ERASE the face skin, eyes, hair, dark mouth cavity, pink tongue, and lip lines to PURE FLAT SOLID #00FF00 GREEN! "
            "Paint ONLY at the EXACT 1:1 mouth position on solid #00FF00 green: "
            "(1) A clean, smooth curved pearly-white upper teeth bar along the top of the mouth opening with StarNeko's two cute tiny pointed white cat-fangs cleanly protruding at the left and right canine positions (delicate warm pale-lavender top shading, ultra-thin soft rose-brown bottom edge); "
            "(2) A small, delicate thin curved pearly-white lower teeth rim positioned neatly along the lower mouth curve (separated by clear #00FF00 green gap from the upper teeth!). "
            "EVERYTHING ELSE must be 100% solid uniform #00FF00 chroma green!",
        ),
    ]

    results: Dict[str, List[Path]] = {}
    for sid, ref_p, prompt in specs:
        results[sid] = run_step(backend, sid, ref_p, prompt, count=2, force=False)

    save_raw_gallery(results, WS / "qc_v21_flow_raw_all12.png")
    print("ALL 12 FLOW FACE SPLIT STEPS COMPLETE!", flush=True)


if __name__ == "__main__":
    main()
