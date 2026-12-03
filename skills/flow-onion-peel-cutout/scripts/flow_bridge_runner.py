r"""Google Flow CDP Bridge Runner — 状态检测、等比纯色底板打包与 2K/4K 剥洋葱批处理工具。

用法示例:
  1) 检查 Flow CDP 桥接与登录状态:
     python flow_bridge_runner.py check

  2) 制作严格等比 (1:1 或 9:16) 纯色底参考底板 + plates_manifest.json:
     python flow_bridge_runner.py prep-plate --input sprite.png --out-dir ./work --aspect 1:1 --bg green --pad 0.10

  3) 执行单步或 JSON 批量 Flow 2K/4K 生成 (带 MAE 防复读、断点缓存与拼图 QC):
     python flow_bridge_runner.py run --step-id C1_Peel --ref ./work/refs/ref_sprite_1x1.png --out-dir ./work --aspect 1:1 --prompt "..."
     python flow_bridge_runner.py run --jobs-json ./jobs.json --out-dir ./work
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

# 允许直接调用全局安装的 gflow，或回退到本地源码目录 ./google-flow-cli
try:
    from gflow.cdp import FlowCDPBackend
except ImportError:
    _fallback = Path(r"./google-flow-cli")
    if _fallback.is_dir():
        sys.path.insert(0, str(_fallback))
    from gflow.cdp import FlowCDPBackend


BG_COLORS: Dict[str, Tuple[int, int, int]] = {
    "green":   (0, 255, 0),
    "white":   (255, 255, 255),
    "black":   (0, 0, 0),
    "magenta": (255, 0, 255),
}

DEFAULT_FLOW_URL = "https://flow.google.com/"
DEFAULT_STAGE_DIR = Path.home() / ".gflow" / "_skill_stage"


def cmd_check(args: argparse.Namespace) -> int:
    backend = FlowCDPBackend(
        host=args.host,
        port=args.port,
        flow_url=args.flow_url,
    )
    status = backend.check_status()
    print(json.dumps(status, ensure_ascii=False, indent=2))
    if not status.get("browser_running"):
        print("\n[提示] 未检测到调试浏览器，请先运行: gflow auth login --wait", file=sys.stderr)
        return 2
    if not status.get("authenticated"):
        print("\n[提示] 浏览器尚未登录 Google Flow，请在浏览器窗口完成登录后重试。", file=sys.stderr)
        return 3
    return 0


def build_aspect_plate(
    rgba_path: Path,
    out_dir: Path,
    aspect: str = "1:1",
    bg_name: str = "green",
    pad_frac: float = 0.08,
    h_pad_frac: Optional[float] = None,
    v_pad_frac: Optional[float] = None,
    fill_tiny_holes: bool = True,
    key_name: Optional[str] = None,
) -> Tuple[Path, dict]:
    """将直线 Alpha RGBA 素材居中合成到严格等比 (1:1 / 9:16) 纯色底板上，并输出映射元数据。"""
    refs_dir = out_dir / "refs"
    refs_dir.mkdir(parents=True, exist_ok=True)

    im = Image.open(rgba_path).convert("RGBA")
    arr = np.asarray(im, dtype=np.uint8)
    alpha = arr[..., 3]
    ys, xs = np.where(alpha > 12)
    if len(xs) == 0:
        raise ValueError(f"输入图片完全透明: {rgba_path}")

    bx0, bx1 = int(xs.min()), int(xs.max()) + 1
    by0, by1 = int(ys.min()), int(ys.max()) + 1
    crop = arr[by0:by1, bx0:bx1]
    ch, cw = crop.shape[:2]

    hp = pad_frac if h_pad_frac is None else h_pad_frac
    vp = pad_frac if v_pad_frac is None else v_pad_frac

    if aspect == "1:1":
        req_w = int(np.ceil(cw * (1.0 + 2.0 * hp)))
        req_h = int(np.ceil(ch * (1.0 + 2.0 * vp)))
        side = max(req_w, req_h, 1024)
        pw, ph = side, side
        out_w, out_h = 1024, 1024
    elif aspect == "9:16":
        req_w = cw * (1.0 + 2.0 * hp)
        req_h = ch * (1.0 + 2.0 * vp)
        ph = int(np.ceil(max(req_h, req_w * 16.0 / 9.0)))
        pw = int(round(ph * 9.0 / 16.0))
        out_w, out_h = 1152, 2048
    else:
        raise ValueError(f"不支持的比例 {aspect}，仅支持 '1:1' 或 '9:16'")

    ox = (pw - cw) // 2
    oy = (ph - ch) // 2

    bg_rgb = np.array(BG_COLORS[bg_name], dtype=np.float32)
    a_f = crop[..., 3:4].astype(np.float32) / 255.0
    rgb_f = crop[..., :3].astype(np.float32)
    comp = np.where(a_f > 0.55, rgb_f, rgb_f * a_f + bg_rgb * (1.0 - a_f))

    if fill_tiny_holes:
        fg = crop[..., 3] > 25
        filled = ndimage.binary_fill_holes(fg)
        tiny_hole = filled & (~fg)
        lbl, n = ndimage.label(tiny_hole)
        if n > 0:
            szs = ndimage.sum(tiny_hole, lbl, range(1, n + 1))
            for k, sz in enumerate(szs, 1):
                if sz < 120:
                    comp[lbl == k] = rgb_f[lbl == k]

    plate = np.zeros((ph, pw, 3), dtype=np.uint8)
    plate[..., 0] = int(bg_rgb[0])
    plate[..., 1] = int(bg_rgb[1])
    plate[..., 2] = int(bg_rgb[2])
    plate[oy:oy + ch, ox:ox + cw] = np.clip(np.round(comp), 0, 255).astype(np.uint8)

    tag = key_name or rgba_path.stem
    out_path = refs_dir / f"ref_{tag}_{aspect.replace(':', 'x')}_{bg_name}.png"
    Image.fromarray(plate, "RGB").resize((out_w, out_h), Image.Resampling.LANCZOS).save(out_path)

    meta = {
        "key": tag,
        "source_png": str(rgba_path.resolve()),
        "aspect": aspect,
        "bg": bg_name,
        "src_w": int(im.width),
        "src_h": int(im.height),
        "crop_box_in_src": [bx0, by0, bx1, by1],
        "plate_w": pw,
        "plate_h": ph,
        "paste_xy_in_plate": [ox, oy],
        "ref_w": out_w,
        "ref_h": out_h,
        "ref_path": str(out_path.resolve()),
    }
    return out_path, meta


def cmd_prep_plate(args: argparse.Namespace) -> int:
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = out_dir / "plates_manifest.json"
    manifest: Dict[str, Any] = {}
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    in_path = Path(args.input)
    files = sorted(in_path.glob("*.png")) if in_path.is_dir() else [in_path]
    if not files:
        print(f"未找到 PNG 文件: {in_path}", file=sys.stderr)
        return 1

    for fp in files:
        k = args.key if (args.key and len(files) == 1) else fp.stem
        out_p, meta = build_aspect_plate(
            rgba_path=fp,
            out_dir=out_dir,
            aspect=args.aspect,
            bg_name=args.bg,
            pad_frac=args.pad,
            h_pad_frac=args.h_pad,
            v_pad_frac=args.v_pad,
            fill_tiny_holes=not args.no_fill_holes,
            key_name=k,
        )
        manifest[k] = meta
        print(f"[prep-plate] {k:24s} ({args.aspect}, {args.bg}) plate={meta['plate_w']}x{meta['plate_h']} -> {out_p}")

    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"已写入清单: {manifest_path}")
    return 0


def prep_ref_jpg(src_path: Path, stage_dir: Path, tag: str, max_side: int = 1600) -> Path:
    stage_dir.mkdir(parents=True, exist_ok=True)
    out = stage_dir / f"{tag}.jpg"
    im = Image.open(src_path)
    if im.mode == "RGBA":
        bg = Image.new("RGB", im.size, (255, 255, 255))
        bg.paste(im, (0, 0), im)
        im = bg
    else:
        im = im.convert("RGB")
    if max(im.size) > max_side:
        im.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    im.save(out, format="JPEG", quality=98)
    return out


def run_flow_step(
    backend: FlowCDPBackend,
    step_id: str,
    ref_paths: List[Path],
    prompt: str,
    raw_dir: Path,
    dl_dir: Path,
    stage_dir: Path,
    aspect: str = "1:1",
    model: str = "banana2.1",
    image_size: str = "2k",
    thinking_level: str = "high",
    count: int = 1,
    echo_thresh: float = 1.8,
    timeout: float = 200.0,
    max_retries: int = 2,
    force: bool = False,
) -> List[Path]:
    cached = [raw_dir / (f"{step_id}.png" if count == 1 else f"{step_id}_c{i}.png") for i in range(count)]
    if all(p.exists() for p in cached) and not force:
        print(f"  [cache] {step_id:28s} -> {[p.name for p in cached]}")
        return cached

    ref_jpgs = [str(prep_ref_jpg(rp, stage_dir, f"{step_id}_r{i}")) for i, rp in enumerate(ref_paths)]
    ref0_arr = np.asarray(Image.open(ref_paths[0]).convert("RGB"), dtype=np.float32)
    dl_sub = dl_dir / step_id
    dl_sub.mkdir(parents=True, exist_ok=True)

    last_err: Optional[Exception] = None
    for attempt in range(1, max_retries + 1):
        t0 = time.time()
        print(f"  [Flow] {step_id:28s} ({aspect} {image_size} x{count}, refs={len(ref_jpgs)}) attempt {attempt}/{max_retries} ...", flush=True)
        try:
            res = backend.generate(
                kind="i2i",
                prompt=prompt,
                output_dir=dl_sub,
                aspect_ratio=aspect,
                model=model,
                count=count,
                image_paths=ref_jpgs,
                thinking_level=thinking_level,
                image_size=image_size,
                timeout=timeout,
            )
            outs = res.get("output_paths") or []
            if not outs:
                raise RuntimeError(f"Empty outputs for {step_id}: {res}")

            saved: List[Path] = []
            maes: List[float] = []
            for ci, op in enumerate(outs[:count]):
                im = Image.open(op).convert("RGB")
                cmp_arr = np.asarray(
                    im.resize((ref0_arr.shape[1], ref0_arr.shape[0]), Image.Resampling.BILINEAR),
                    dtype=np.float32,
                )
                mae = float(np.mean(np.abs(cmp_arr - ref0_arr)))
                maes.append(mae)
                dst = raw_dir / (f"{step_id}.png" if count == 1 else f"{step_id}_c{ci}.png")
                im.save(dst, format="PNG")
                saved.append(dst)

            if all(m < echo_thresh for m in maes) and attempt < max_retries:
                raise RuntimeError(f"Ref-echo detected (maes={[round(m, 2) for m in maes]} < {echo_thresh}) -> retrying")

            print(
                f"  [Flow] {step_id:28s} DONE in {time.time() - t0:.1f}s -> "
                f"{[p.name for p in saved]} (mae={[round(m, 2) for m in maes]})",
                flush=True,
            )
            return saved
        except Exception as exc:
            last_err = exc
            print(f"  [Flow] {step_id} attempt {attempt} FAILED: {exc}", flush=True)
            time.sleep(3.0)
    raise RuntimeError(f"{step_id} 失败: {last_err}")


def save_contact_gallery(items: List[Tuple[str, Path]], out_path: Path) -> None:
    if not items:
        return
    sample = Image.open(items[0][1])
    is_tall = sample.height > sample.width * 1.2
    tw, th = (340, 604) if is_tall else (380, 380)
    cols = min(4, max(2, len(items)))
    rows = (len(items) + cols - 1) // cols
    pad, bar = 8, 26
    sheet = Image.new("RGB", (cols * (tw + pad) + pad, rows * (th + bar + pad) + pad), (24, 28, 38))
    dr = ImageDraw.Draw(sheet)
    for idx, (lbl, p) in enumerate(items):
        r, c = divmod(idx, cols)
        x0, y0 = pad + c * (tw + pad), pad + r * (th + bar + pad)
        im = Image.open(p).convert("RGB")
        im.thumbnail((tw, th), Image.Resampling.LANCZOS)
        tile = Image.new("RGB", (tw, th), (18, 22, 28))
        tile.paste(im, ((tw - im.width) // 2, (th - im.height) // 2))
        sheet.paste(tile, (x0, y0 + bar))
        dr.rectangle([x0, y0, x0 + tw, y0 + bar], fill=(54, 72, 54) if lbl.startswith("REF:") else (46, 54, 82))
        dr.text((x0 + 6, y0 + 6), lbl[:44], fill=(242, 246, 255))
    sheet.save(out_path)
    print(f"已保存拼图质检图: {out_path} ({sheet.size})")


def cmd_run(args: argparse.Namespace) -> int:
    out_dir = Path(args.out_dir)
    raw_dir = out_dir / "raw_2k"
    dl_dir = out_dir / "_flow_dl"
    raw_dir.mkdir(parents=True, exist_ok=True)
    dl_dir.mkdir(parents=True, exist_ok=True)

    jobs: List[dict] = []
    if args.jobs_json:
        raw_jobs = json.loads(Path(args.jobs_json).read_text(encoding="utf-8"))
        jobs = raw_jobs["jobs"] if isinstance(raw_jobs, dict) else raw_jobs
    else:
        if not args.step_id or not args.ref or not args.prompt:
            print("单步模式必须提供 --step-id, --ref 与 --prompt（或改用 --jobs-json）", file=sys.stderr)
            return 1
        jobs = [{
            "step_id": args.step_id,
            "refs": args.ref,
            "prompt": args.prompt,
            "aspect": args.aspect,
            "count": args.count,
            "image_size": args.size,
        }]

    backend = FlowCDPBackend(
        host=args.host,
        port=args.port,
        flow_url=args.flow_url,
        dedicated_tab=not args.shared_tab,
    )
    backend.ensure_browser(headless=False)
    time.sleep(2.0)

    gallery_items: List[Tuple[str, Path]] = []
    for jb in jobs:
        sid = jb["step_id"]
        refs = [Path(r) for r in (jb["refs"] if isinstance(jb["refs"], list) else [jb["refs"]])]
        gallery_items.append((f"REF: {sid}", refs[0]))
        outs = run_flow_step(
            backend=backend,
            step_id=sid,
            ref_paths=refs,
            prompt=jb["prompt"],
            raw_dir=raw_dir,
            dl_dir=dl_dir,
            stage_dir=DEFAULT_STAGE_DIR,
            aspect=jb.get("aspect", args.aspect),
            model=jb.get("model", args.model),
            image_size=jb.get("image_size", args.size),
            thinking_level=jb.get("thinking", args.thinking),
            count=int(jb.get("count", args.count)),
            echo_thresh=float(jb.get("echo_thresh", args.echo_thresh)),
            timeout=float(jb.get("timeout", args.timeout)),
            max_retries=args.retries,
            force=args.force,
        )
        for p in outs:
            gallery_items.append((p.stem, p))

    save_contact_gallery(gallery_items, out_dir / "qc_flow_gallery.png")
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="Google Flow CDP Bridge & Onion-Peel Plate Runner")
    ap.add_argument("--host", default="127.0.0.1", help="CDP 主机 (默认 127.0.0.1)")
    ap.add_argument("--port", type=int, default=9222, help="CDP 端口 (默认 9222)")
    ap.add_argument("--flow-url", default=DEFAULT_FLOW_URL, help="Flow 项目/首页 URL")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_chk = sub.add_parser("check", help="检查浏览器 CDP 与 Google Flow 登录状态")
    p_chk.set_defaults(func=cmd_check)

    p_prep = sub.add_parser("prep-plate", help="制作严格等比 (1:1 / 9:16) 纯色底参考底板")
    p_prep.add_argument("--input", required=True, help="输入 RGBA PNG 文件或目录")
    p_prep.add_argument("--out-dir", required=True, help="输出工作目录（生成 refs/ 与 plates_manifest.json）")
    p_prep.add_argument("--aspect", choices=["1:1", "9:16"], default="1:1")
    p_prep.add_argument("--bg", choices=list(BG_COLORS.keys()), default="green")
    p_prep.add_argument("--pad", type=float, default=0.08, help="四边留白比例 (常规 0.08，3D卷绕 0.42)")
    p_prep.add_argument("--h-pad", type=float, default=None, help="单独覆盖左右留白比例")
    p_prep.add_argument("--v-pad", type=float, default=None, help="单独覆盖上下留白比例")
    p_prep.add_argument("--key", default=None, help="单文件模式自定义 manifest key")
    p_prep.add_argument("--no-fill-holes", action="store_true", help="禁用微小反光针孔自动填补")
    p_prep.set_defaults(func=cmd_prep_plate)

    p_run = sub.add_parser("run", help="执行单步或 JSON 批量 Flow 2K/4K 剥洋葱生成")
    p_run.add_argument("--out-dir", required=True, help="输出工作目录（生成 raw_2k/ 与 qc_flow_gallery.png）")
    p_run.add_argument("--jobs-json", default=None, help="批量任务 JSON 文件路径")
    p_run.add_argument("--step-id", default=None, help="单步 ID")
    p_run.add_argument("--ref", action="append", default=None, help="参考底板路径（可多次传入）")
    p_run.add_argument("--prompt", default=None, help="英文剥洋葱提示词")
    p_run.add_argument("--aspect", choices=["1:1", "9:16"], default="1:1")
    p_run.add_argument("--model", default="banana2.1")
    p_run.add_argument("--size", choices=["1k", "2k", "4k"], default="2k")
    p_run.add_argument("--thinking", choices=["low", "medium", "high"], default="high")
    p_run.add_argument("--count", type=int, default=1)
    p_run.add_argument("--echo-thresh", type=float, default=1.8, help="Ref-Echo 防复读 MAE 阈值")
    p_run.add_argument("--timeout", type=float, default=200.0)
    p_run.add_argument("--retries", type=int, default=2)
    p_run.add_argument("--force", action="store_true", help="忽略缓存强制重新生成")
    p_run.add_argument("--shared-tab", action="store_true", help="复用当前已打开页面而非新建专用 Tab")
    p_run.set_defaults(func=cmd_run)
    return ap


def main() -> int:
    ap = build_parser()
    args = ap.parse_args()
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
