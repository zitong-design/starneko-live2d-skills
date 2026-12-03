r"""StarNeko V34 — Google Flow 2K 3D Cylindrical Side-Wall Wrap-Around Texture Generator!

References StarNeko's official 3-view turnaround sheets (star_neko_side_ref.png + star_neko_back_ref.png)
together with our spotless V33 onion-peeled front garment layers to paint TRUE 1.38x panoramic
cylindrical wrap-around garment textures (commercial 3D rolling kit architecture!).

7 Surgical 1:1 2K Wrap-Extension Plates on pure #00FF00 chroma green:
  1. W34_1_CorsetArch_Wrap  : Purple silk X-arch extended left/right into continuous side-ribcage wrap band
  2. W34_2_SkirtApron_Wrap  : Indigo-navy gold-trimmed A-line skirt extended left/right into hip side flanks
  3. W34_3_SkirtYoke_Wrap   : Gold-trimmed navy waist yoke extended left/right around the 3D waist/hips
  4. W34_4_PettiUpper_Wrap  : Upper white knife-pleated petticoat tier extended left/right continuously
  5. W34_5_PettiLower_Wrap  : Lower white knife-pleated petticoat tier extended left/right continuously
  6. W34_6_SleeveL_Wrap     : Left wide bell sleeve extended left/right with continuous cylindrical gold stripes
  7. W34_7_SleeveR_Wrap     : Right wide bell sleeve extended left/right with continuous cylindrical gold stripes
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

sys.path.insert(0, str(Path(os.environ.get("LIVE2D_WORKSPACE", ".")) / r"live2d-forward-gen"))
from gflow.cdp import FlowCDPBackend

V33_DIR  = Path(os.environ.get("LIVE2D_WORKSPACE", ".")) / r"output\star_neko_v33_flow_cloth_peel"
V33_LAY  = V33_DIR / "layers"
V33_MAN  = V33_DIR / "v33_layers_manifest.json"
SIDE_REF = Path(os.environ.get("LIVE2D_WORKSPACE", ".")) / r"output\star_neko_split_input\star_neko_side_ref.png"
BACK_REF = Path(os.environ.get("LIVE2D_WORKSPACE", ".")) / r"output\star_neko_split_input\star_neko_back_ref.png"

WS    = Path(os.environ.get("LIVE2D_WORKSPACE", ".")) / r"output\star_neko_v34_3d_wrap_cloth"
REFS  = WS / "refs"
RAW   = WS / "raw_2k"
DL    = WS / "_flow_dl"
STAGE = Path.home() / ".gflow" / "v34_3d_wrap"
FLOW_URL = "https://flow.google.com/"

for _d in (REFS, RAW, DL, STAGE):
    _d.mkdir(parents=True, exist_ok=True)


def make_wide_wrap_ref(layer_spec: dict, tag: str, h_pad_frac: float = 0.42, v_pad_frac: float = 0.14) -> Tuple[Path, dict]:
    """Place a clean V33 front layer dead-center on a 1:1 #00FF00 square with generous left/right green margin
    so Flow 2K has clean room to outpaint +25% cylindrical side-wall fabric extensions on BOTH left & right."""
    src_p = V33_LAY / layer_spec["png"]
    im = Image.open(src_p).convert("RGBA")
    arr = np.asarray(im, dtype=np.uint8)
    a = arr[..., 3]
    ys, xs = np.where(a > 12)
    bx0, bx1 = int(xs.min()), int(xs.max()) + 1
    by0, by1 = int(ys.min()), int(ys.max()) + 1
    crop = arr[by0:by1, bx0:bx1]
    ch, cw = crop.shape[:2]

    # Square 1:1 plate with generous horizontal wings (total width >= cw * (1 + 2*h_pad_frac))
    req_w = int(np.ceil(cw * (1.0 + 2.0 * h_pad_frac)))
    req_h = int(np.ceil(ch * (1.0 + 2.0 * v_pad_frac)))
    side = max(req_w, req_h, 1024)
    ox = (side - cw) // 2
    oy = (side - ch) // 2

    a_f = crop[..., 3:4].astype(np.float32) / 255.0
    rgb_f = crop[..., :3].astype(np.float32)
    green = np.zeros_like(rgb_f)
    green[..., 1] = 255.0
    comp = np.where(a_f > 0.55, rgb_f, rgb_f * a_f + green * (1.0 - a_f))

    plate = np.zeros((side, side, 3), dtype=np.uint8)
    plate[..., 1] = 255
    plate[oy:oy + ch, ox:ox + cw] = np.clip(np.round(comp), 0, 255).astype(np.uint8)

    out_w, out_h = 1024, 1024
    plate_im = Image.fromarray(plate, "RGB").resize((out_w, out_h), Image.Resampling.LANCZOS)
    out_p = REFS / f"ref_{tag}.png"
    plate_im.save(out_p)

    meta = {
        "tag": tag,
        "v33_id": layer_spec["id"],
        "v33_png": str(src_p),
        "src_w": int(im.width),
        "src_h": int(im.height),
        "crop_box_in_src": [bx0, by0, bx1, by1],
        "plate_side": side,
        "paste_xy_in_plate": [ox, oy],
        "ref_size": [out_w, out_h],
        "ref_path": str(out_p),
        "v33_origin_x": layer_spec["origin_x"],
        "v33_origin_y": layer_spec["origin_y"],
        "v33_sx": layer_spec["sx"],
        "v33_sy": layer_spec["sy"],
        "v33_can_w": layer_spec["can_w"],
        "v33_can_h": layer_spec["can_h"],
    }
    return out_p, meta


def prep_jpg(src: Path, name: str) -> Path:
    im = Image.open(src).convert("RGB")
    dst = STAGE / f"{name}.jpg"
    im.save(dst, format="JPEG", quality=98)
    return dst


def run_flow_step(
    backend: FlowCDPBackend,
    step_id: str,
    ref_paths: List[Path],
    prompt: str,
    force: bool = False,
    max_retries: int = 2,
) -> Optional[Path]:
    dst = RAW / f"{step_id}.png"
    if dst.exists() and not force:
        im_chk = Image.open(dst)
        print(f"  [cache] {step_id:26s} -> {dst.name} ({im_chk.size})", flush=True)
        return dst

    ref_jpgs = [str(prep_jpg(rp, f"{step_id}_r{i}")) for i, rp in enumerate(ref_paths)]
    ref0_arr = np.asarray(Image.open(ref_paths[0]).convert("RGB"), dtype=np.float32)
    dl_sub = DL / step_id
    dl_sub.mkdir(parents=True, exist_ok=True)

    last_err: Optional[Exception] = None
    for attempt in range(1, max_retries + 1):
        t0 = time.time()
        print(f"  [Flow] {step_id:26s} (1:1 2k, {len(ref_jpgs)} refs) attempt {attempt}/{max_retries} ...", flush=True)
        try:
            res = backend.generate(
                kind="i2i",
                prompt=prompt,
                output_dir=dl_sub,
                aspect_ratio="1:1",
                model="banana2.1",
                count=1,
                image_paths=ref_jpgs,
                thinking_level="high",
                image_size="2k",
                timeout=160.0,
            )
            outs = res.get("output_paths") or []
            if not outs:
                raise RuntimeError(f"Empty outputs for {step_id}: {res}")
            chosen = Path(outs[0])
            best_mae = -1.0
            for op in outs:
                p_op = Path(op)
                im = Image.open(p_op).convert("RGB")
                cmp_arr = np.asarray(im.resize((ref0_arr.shape[1], ref0_arr.shape[0]), Image.Resampling.BILINEAR), dtype=np.float32)
                mae = float(np.mean(np.abs(cmp_arr - ref0_arr)))
                print(f"      cand {p_op.name}: size={im.size}, mae_vs_ref={mae:.2f}", flush=True)
                if mae > 1.5 and mae > best_mae:
                    best_mae = mae
                    chosen = p_op
            im_final = Image.open(chosen).convert("RGB")
            im_final.save(dst, format="PNG")
            print(f"  [Flow] {step_id:26s} DONE in {time.time() - t0:.1f}s -> {dst.name} ({im_final.size}, mae={best_mae:.2f})", flush=True)
            return dst
        except Exception as exc:
            last_err = exc
            print(f"  [Flow] {step_id} attempt {attempt} FAILED: {exc}", flush=True)
            time.sleep(3.0)
    print(f"  [ERROR] {step_id} exhausted retries: {last_err}", flush=True)
    return None


def make_gallery(metas: Dict[str, dict], out_paths: Dict[str, Optional[Path]], dst: Path) -> None:
    TW, TH = 380, 380
    items: List[Tuple[str, Image.Image]] = []
    def fit(p: Path) -> Image.Image:
        im = Image.open(p).convert("RGB")
        im.thumbnail((TW, TH), Image.Resampling.LANCZOS)
        c = Image.new("RGB", (TW, TH), (18, 22, 28))
        c.paste(im, ((TW - im.width) // 2, (TH - im.height) // 2))
        return c
    for tag, m in metas.items():
        items.append((f"REF: {tag}", fit(Path(m["ref_path"]))))
        op = out_paths.get(tag)
        if op and op.exists():
            items.append((f"WRAP 2K: {tag}", fit(op)))
    cols = 4
    rows = (len(items) + cols - 1) // cols
    pad, bar = 8, 26
    sheet = Image.new("RGB", (cols * (TW + pad) + pad, rows * (TH + bar + pad) + pad), (24, 28, 38))
    dr = ImageDraw.Draw(sheet)
    for idx, (lbl, im) in enumerate(items):
        r, c = divmod(idx, cols)
        x0, y0 = pad + c * (TW + pad), pad + r * (TH + bar + pad)
        sheet.paste(im, (x0, y0 + bar))
        dr.rectangle([x0, y0, x0 + TW, y0 + bar], fill=(54, 72, 54) if lbl.startswith("REF:") else (46, 54, 82))
        dr.text((x0 + 8, y0 + 6), lbl[:42], fill=(242, 246, 255))
    sheet.save(dst)
    print(f"SAVED V34 WRAP GALLERY: {dst} ({sheet.size})", flush=True)


def main() -> None:
    only = set(sys.argv[1:]) if len(sys.argv) > 1 else None
    v33_man = {r["id"]: r for r in json.loads(V33_MAN.read_text(encoding="utf-8"))["layers"]}

    # Strict 1:1 center-lock + pure single-garment cylindrical side-wrap outpaint (ZERO full-body ref bleed!)
    WRAP_BASE = (
        "LIVE2D 3D CYLINDRICAL HORIZONTAL TEXTURE EXTENSION (STRICT 1:1 CENTER LOCK — SINGLE ISOLATED GARMENT PART ONLY): "
        "The input image shows ONE single isolated anime garment fabric strip centered on pure flat #00FF00 chroma green. "
        "CRITICAL RULES: "
        "1) Keep the ENTIRE existing garment from the input image at its EXACT pixel position, scale, height, angle, colors, "
        "and silhouette in the center (ZERO zoom, ZERO vertical shift, ZERO adding other clothing pieces, ZERO adding bows, "
        "ZERO adding sleeves/collars/stars/chains/body parts!). "
        "2) ONLY horizontally extend the LEFT edge and RIGHT edge of THIS EXACT SAME fabric strip outward by ~24% on BOTH sides "
        "into the surrounding #00FF00 green margin, continuing the exact same fabric material, border piping, stripes, and shading "
        "smoothly around the sides as an unwrapped 3D cylinder texture! "
        "3) Erase any vertical dark outline at the old left/right cut seam so the center flows seamlessly with ZERO seam into the "
        "newly extended left and right side wings (keep top & bottom contour outlines crisp!). "
        "4) Keep ALL other background PURE FLAT SOLID #00FF00 CHROMA GREEN. NO extra garments, NO bow, NO stars, NO skin, NO shadows."
    )

    jobs = [
        ("W34_1_CorsetArch_Wrap", "V33_Corset_Arch", 0.45, 0.25, [],
         WRAP_BASE + " Specifically: Extend ONLY this lavender-purple satin curved waist ribbon band (with its thin pale-lavender/white "
         "top and bottom border piping) horizontally outward to the LEFT and RIGHT by ~25% on each side, continuing as a smooth flat "
         "lavender-purple satin side waistband wrapping horizontally outward. DO NOT add any back bow, halter straps, sleeves, skirt, or stars!"),

        ("W34_2_SkirtApron_Wrap", "V33_Skirt_FrontApron", 0.42, 0.16, [],
         WRAP_BASE + " Specifically: Extend ONLY this dark-indigo & cobalt-blue pleated A-line skirt front panel horizontally outward "
         "to the LEFT and RIGHT by ~24% on each side, continuing the exact same dark-indigo pleated fabric folds and thin pale-gold "
         "and lavender lower border trim smoothly outward into the green margins. DO NOT add any bow, corset, bodice, collar, stars, or white petticoat!"),

        ("W34_3_SkirtYoke_Wrap", "V33_Skirt_WaistYoke", 0.45, 0.28, [],
         WRAP_BASE + " Specifically: Extend ONLY this dark-navy V-shaped hip waist yoke band with its thin gold top/bottom piping borders "
         "smoothly outward to the LEFT and RIGHT by ~25% on each side. DO NOT add any stars, chains, or other garments."),

        ("W34_4_PettiUpper_Wrap", "V33_Petti_UpperTier", 0.38, 0.18, [],
         WRAP_BASE + " Specifically: Extend ONLY this upper tier of white/lavender-tinted anime knife-pleated petticoat ruffles "
         "horizontally outward to the LEFT and RIGHT by ~22% on each side with matching vertical pleats and ruffled bottom edge."),

        ("W34_5_PettiLower_Wrap", "V33_Petti_LowerTier", 0.38, 0.18, [],
         WRAP_BASE + " Specifically: Extend ONLY this lower tier of white/lavender-tinted anime knife-pleated petticoat skirt "
         "horizontally outward to the LEFT and RIGHT by ~22% on each side with matching vertical pleats and ruffled bottom hem."),

        ("W34_6_SleeveL_Wrap", "V33_SleeveL_BlueBody", 0.45, 0.12, [],
         WRAP_BASE + " Specifically: Extend ONLY this single left flared dark-navy kimono bell sleeve panel horizontally outward on BOTH "
         "its left edge and right edge by ~24% width to form a wider unwrapped cylindrical bell sleeve fabric sheet! Seamlessly continue "
         "the dark-navy silk fabric and the parallel double gold & pale-purple trim stripes near the flared bottom cuff hem outward to "
         "left and right, keeping the exact tilt angle and bottom cuff arc of the input image. DO NOT add any white cuffs, bows, stars, arms, or torso!"),

        ("W34_7_SleeveR_Wrap", "V33_SleeveR_BlueBody", 0.45, 0.12, [],
         WRAP_BASE + " Specifically: Extend ONLY this single right flared dark-navy kimono bell sleeve panel horizontally outward on BOTH "
         "its left edge and right edge by ~24% width to form a wider unwrapped cylindrical bell sleeve fabric sheet! Seamlessly continue "
         "the dark-navy silk fabric and the parallel double gold & pale-purple trim stripes near the flared bottom cuff hem outward to "
         "left and right, keeping the exact tilt angle and bottom cuff arc of the input image. DO NOT add any white cuffs, bows, stars, arms, or torso!"),
    ]

    metas: Dict[str, dict] = {}
    print("=== V34 Stage 1: Preparing 7 Wide #00FF00 Wrap-Extension Reference Plates ===", flush=True)
    for tag, v33_id, hp, vp, _, _ in jobs:
        _, m = make_wide_wrap_ref(v33_man[v33_id], tag, h_pad_frac=hp, v_pad_frac=vp)
        metas[tag] = m
        print(f"  [ref] {tag:24s} plate={m['plate_side']}x{m['plate_side']} <- {v33_id}", flush=True)
    (WS / "v34_plates_manifest.json").write_text(json.dumps(metas, ensure_ascii=False, indent=2), encoding="utf-8")

    backend = FlowCDPBackend(flow_url=FLOW_URL, dedicated_tab=True)
    backend.ensure_browser(headless=False)
    time.sleep(2.0)

    out_paths: Dict[str, Optional[Path]] = {}
    for tag, _, _, _, extra_refs, prompt in jobs:
        if only and tag not in only:
            cached = RAW / f"{tag}.png"
            out_paths[tag] = cached if cached.exists() else None
            continue
        refs = [Path(metas[tag]["ref_path"])] + extra_refs
        out_paths[tag] = run_flow_step(backend, tag, refs, prompt, force=bool(only))

    make_gallery(metas, out_paths, WS / "qc_v34_flow_3d_wrap_gallery.png")
    ok = sum(1 for v in out_paths.values() if v and v.exists())
    print(f"\n=== V34 FLOW 2K 3D WRAP GENERATION COMPLETE: {ok}/{len(jobs)} PLATES READY! ===", flush=True)


if __name__ == "__main__":
    main()
