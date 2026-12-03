#!/usr/bin/env python3
"""
download_release_assets.py — Fetch StarNeko V36.2 binary reference assets from GitHub Releases.

Downloads:
  - star_neko_v36_2_fixed.cmo3       -> examples/cmo3/
  - star_neko_v36_2_latest.psd       -> examples/psd/
  - StarNeko_V36_2_VTS_Export.zip    -> extracted into examples/star_neko_export/
  - SHA256SUMS.txt                   -> verified automatically if present

Usage:
  python scripts/download_release_assets.py --repo <OWNER>/<REPO> --tag v1.0.0
"""

from __future__ import annotations

import argparse
import hashlib
import shutil
import urllib.request
import zipfile
from pathlib import Path
from typing import Dict

ASSETS = [
    "star_neko_v36_2_fixed.cmo3",
    "star_neko_v36_2_latest.psd",
    "StarNeko_V36_2_VTS_Export.zip",
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def download(url: str, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    print(f"[GET] {url}")
    req = urllib.request.Request(url, headers={"User-Agent": "starneko-live2d-skills-downloader/1.0"})
    with urllib.request.urlopen(req) as resp, dst.open("wb") as out:
        total = int(resp.headers.get("Content-Length", "0") or "0")
        done = 0
        while True:
            chunk = resp.read(1024 * 512)
            if not chunk:
                break
            out.write(chunk)
            done += len(chunk)
            if total > 0:
                pct = done * 100.0 / total
                print(f"\r      {done/1048576:6.1f} / {total/1048576:6.1f} MB ({pct:5.1f}%)", end="", flush=True)
    print("\n      done.")


def parse_checksums(path: Path) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        parts = line.strip().split()
        if len(parts) >= 2:
            out[parts[1].lstrip("*")] = parts[0].lower()
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description="Download StarNeko V36.2 reference binaries from GitHub Releases")
    ap.add_argument("--repo", required=True, help="GitHub repository slug, e.g. myuser/starneko-live2d-skills")
    ap.add_argument("--tag", default="v1.0.0", help="Release tag (default: v1.0.0)")
    ap.add_argument("--skill", default="live2d-cubism-3d-rigging", choices=["live2d-cubism-3d-rigging", "flow-onion-peel-cutout", "both"], help="Which skill examples/ directory to populate")
    args = ap.parse_args()

    repo_root = Path(__file__).resolve().parent.parent
    cache_dir = repo_root / "out" / "release_cache" / args.tag
    base_url = f"https://github.com/{args.repo}/releases/download/{args.tag}"

    sums: Dict[str, str] = {}
    sums_path = cache_dir / "SHA256SUMS.txt"
    try:
        download(f"{base_url}/SHA256SUMS.txt", sums_path)
        sums = parse_checksums(sums_path)
    except Exception as exc:
        print(f"[WARN] SHA256SUMS.txt not fetched ({exc}); proceeding without hash verification.")

    for name in ASSETS:
        local_f = cache_dir / name
        if not local_f.exists():
            download(f"{base_url}/{name}", local_f)
        if name in sums:
            actual = sha256_file(local_f)
            if actual.lower() != sums[name]:
                raise SystemExit(f"[FAIL] SHA-256 mismatch for {name}: expected {sums[name]}, got {actual}")
            print(f"[OK] SHA-256 verified: {name}")

    targets = ["live2d-cubism-3d-rigging", "flow-onion-peel-cutout"] if args.skill == "both" else [args.skill]
    for sk in targets:
        ex_dir = repo_root / "skills" / sk / "examples"
        (ex_dir / "cmo3").mkdir(parents=True, exist_ok=True)
        (ex_dir / "psd").mkdir(parents=True, exist_ok=True)
        (ex_dir / "star_neko_export").mkdir(parents=True, exist_ok=True)
        shutil.copy2(cache_dir / "star_neko_v36_2_fixed.cmo3", ex_dir / "cmo3" / "star_neko_v36_2_fixed.cmo3")
        shutil.copy2(cache_dir / "star_neko_v36_2_latest.psd", ex_dir / "psd" / "star_neko_v36_2_latest.psd")
        with zipfile.ZipFile(cache_dir / "StarNeko_V36_2_VTS_Export.zip", "r") as zf:
            zf.extractall(ex_dir / "star_neko_export")
        print(f"[READY] Populated {ex_dir}")


if __name__ == "__main__":
    main()
