#!/usr/bin/env python3
"""
install_skills.py — One-command installer for StarNeko Live2D Agent Skills.

Copies skills/flow-onion-peel-cutout and skills/live2d-cubism-3d-rigging into the
standard skill discovery directory of Antigravity, Claude Code, Codex, or Cursor.

Usage:
  python scripts/install_skills.py --target antigravity
  python scripts/install_skills.py --target claude
  python scripts/install_skills.py --target codex
  python scripts/install_skills.py --target cursor
  python scripts/install_skills.py --target all
"""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

TARGETS = {
    "antigravity": Path.home() / ".gemini" / "config" / "skills",
    "claude": Path.home() / ".claude" / "skills",
    "codex": Path.home() / ".codex" / "skills",
    "cursor": Path.cwd() / ".cursor" / "skills",
}


def install_to(src_skills_dir: Path, dst_root: Path, dry_run: bool = False) -> None:
    dst_root.mkdir(parents=True, exist_ok=True)
    for skill_dir in sorted(p for p in src_skills_dir.iterdir() if p.is_dir() and (p / "SKILL.md").exists()):
        dst = dst_root / skill_dir.name
        if dry_run:
            print(f"[DRY-RUN] Would install {skill_dir.name} -> {dst}")
            continue
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(skill_dir, dst)
        print(f"[OK] Installed {skill_dir.name} -> {dst}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Install StarNeko Live2D Agent Skills")
    ap.add_argument(
        "--target",
        required=True,
        choices=["antigravity", "claude", "codex", "cursor", "all"],
        help="Target AI coding agent skill directory",
    )
    ap.add_argument("--dry-run", action="store_true", help="Print actions without copying files")
    args = ap.parse_args()

    repo_root = Path(__file__).resolve().parent.parent
    src_skills = repo_root / "skills"
    if not src_skills.is_dir():
        raise SystemExit(f"skills/ directory not found at {src_skills}")

    selected = list(TARGETS.keys()) if args.target == "all" else [args.target]
    for name in selected:
        print(f"=== Target: {name} ({TARGETS[name]}) ===")
        install_to(src_skills, TARGETS[name], dry_run=args.dry_run)


if __name__ == "__main__":
    main()
