"""Dump Deformer hierarchy and Parameter binding map from any .cmo3 via Cubism 5.3 JRE.

Usage:
    python scripts/cmo3_topology_exporter.py --cmo3 examples/cmo3/star_neko_v36_2_fixed.cmo3 --out-dir ./tmp_topo
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from cubism_rig_auditor import audit_topology

DEFAULT_CUBISM_APP = Path(os.environ.get("CUBISM_APP_DIR", r"C:\Program Files\Live2D Cubism 5.3\app"))


def collect_classpath(app_dir: Path) -> str:
    jars = []
    for p in sorted((app_dir / "lib").glob("*.jar")):
        name = p.name.lower()
        if any(skip in name for skip in ("natives", "bridge", "agent", "javassist", "junit", "hamcrest")):
            continue
        jars.append(str(p))
    jogl_dir = app_dir / "lib" / "jogl"
    if jogl_dir.exists():
        for p in sorted(jogl_dir.glob("*.jar")):
            if "natives" not in p.name.lower():
                jars.append(str(p))
    return ";".join(jars)


def main() -> int:
    parser = argparse.ArgumentParser(description="Export .cmo3 deformer tree & param bindings using Cubism 5.3 JRE.")
    parser.add_argument("--cmo3", type=Path, required=True, help="Path to .cmo3 file")
    parser.add_argument("--out-dir", type=Path, required=True, help="Output directory for JSON manifests")
    parser.add_argument("--cubism-app", type=Path, default=DEFAULT_CUBISM_APP, help="Cubism 5.3 app directory")
    parser.add_argument(
        "--java-src",
        type=Path,
        default=Path(__file__).resolve().parent.parent / "examples" / "java_rig_recipes" / "StarNekoV36_DumpTopology.java",
        help="Optional path to StarNekoV36_DumpTopology.java",
    )
    args = parser.parse_args()

    java_exe = args.cubism_app / "jre" / "bin" / "java.exe"
    if not java_exe.exists():
        print(f"ERROR: Cubism JRE not found at {java_exe}", file=sys.stderr)
        return 1
    if not args.cmo3.exists():
        print(f"ERROR: .cmo3 not found at {args.cmo3}", file=sys.stderr)
        return 1

    cp = collect_classpath(args.cubism_app)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    lib_path = str(args.cubism_app / "dll64")

    with tempfile.TemporaryDirectory(prefix="cmo3_topo_") as tmp:
        build_dir = Path(tmp) / "classes"
        build_dir.mkdir()
        subprocess.run(
            ["javac", "-encoding", "UTF-8", "-cp", cp, "-d", str(build_dir), str(args.java_src)],
            check=True,
        )
        subprocess.run(
            [
                str(java_exe),
                "-Xmx4g",
                f"-DlogsFilePath={Path(tmp) / 'cubism.log'}",
                f"-Djava.library.path={lib_path}",
                "-cp",
                f"{build_dir};{cp}",
                "starnekov12.StarNekoV36_DumpTopology",
                str(args.cmo3),
                str(args.out_dir),
            ],
            check=True,
        )

    return audit_topology(
        args.out_dir / "star_neko_v36_2_deformer_tree.json",
        args.out_dir / "star_neko_v36_2_param_binding_map.json",
    )


if __name__ == "__main__":
    sys.exit(main())
