"""Offline auditor for Live2D Cubism runtime exports and .cmo3 deformer topology.

Usage:
    python scripts/cubism_rig_auditor.py audit-export examples/star_neko_export
    python scripts/cubism_rig_auditor.py audit-topology examples/manifests/star_neko_v36_2_deformer_tree.json examples/manifests/star_neko_v36_2_param_binding_map.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List


def audit_export(export_dir: Path) -> int:
    """Validate .model3.json, .moc3, textures, physics3.json, expressions, and .vtube.json."""
    model3_files = list(export_dir.glob("*.model3.json"))
    if not model3_files:
        print(f"FAIL: No *.model3.json found in {export_dir}")
        return 1
    model3_path = model3_files[0]
    m3 = json.loads(model3_path.read_text(encoding="utf-8"))
    refs = m3.get("FileReferences", {})

    errors: List[str] = []
    warnings: List[str] = []

    moc_rel = refs.get("Moc", "")
    moc_path = export_dir / moc_rel
    if not moc_rel or not moc_path.exists():
        errors.append(f"Missing Moc: {moc_rel}")
        moc_info = "missing"
    else:
        raw = moc_path.read_bytes()
        magic = raw[:4].decode("ascii", "replace")
        ver = raw[4] if len(raw) > 4 else -1
        if magic != "MOC3":
            errors.append(f"Invalid MOC3 magic: {magic!r}")
        moc_info = f"{magic} v{ver} ({len(raw):,} bytes)"

    textures = refs.get("Textures", [])
    missing_tex = [t for t in textures if not (export_dir / t).exists()]
    if missing_tex:
        errors.append(f"Missing textures: {missing_tex}")

    cdi_rel = refs.get("DisplayInfo", "")
    cdi_param_ids: set[str] = set()
    if cdi_rel and (export_dir / cdi_rel).exists():
        cdi = json.loads((export_dir / cdi_rel).read_text(encoding="utf-8"))
        cdi_param_ids = {p["Id"] for p in cdi.get("Parameters", [])}
    elif cdi_rel:
        errors.append(f"Missing DisplayInfo: {cdi_rel}")

    phys_rel = refs.get("Physics", "")
    phys_groups = 0
    bad_weight_groups: List[str] = []
    if phys_rel and (export_dir / phys_rel).exists():
        phys = json.loads((export_dir / phys_rel).read_text(encoding="utf-8"))
        settings = phys.get("PhysicsSettings", [])
        phys_groups = len(settings)
        for ps in settings:
            w_sum = sum(float(i.get("Weight", 0.0)) for i in ps.get("Input", []))
            if w_sum <= 0.0:
                bad_weight_groups.append(ps.get("Id", "?"))
            for inp in ps.get("Input", []):
                pid = inp.get("Source", {}).get("Id", "")
                if cdi_param_ids and pid and pid not in cdi_param_ids:
                    warnings.append(f"Physics {ps.get('Id')} references unknown param {pid}")
        if bad_weight_groups:
            warnings.append(f"Physics groups with 0 input weight: {bad_weight_groups}")
    elif phys_rel:
        errors.append(f"Missing Physics: {phys_rel}")

    exps = refs.get("Expressions", [])
    missing_exp = [e.get("File", "") for e in exps if not (export_dir / e.get("File", "")).exists()]
    if missing_exp:
        errors.append(f"Missing expressions: {missing_exp}")

    vt_files = list(export_dir.glob("*.vtube.json"))
    vt_channels = 0
    vb_channels = 0
    if vt_files:
        vt = json.loads(vt_files[0].read_text(encoding="utf-8"))
        v_refs = vt.get("FileReferences", {})
        for k in ("Icon", "Model"):
            rel = v_refs.get(k, "")
            if rel and not (export_dir / rel).exists():
                errors.append(f"VTS missing {k}: {rel}")
        pset = vt.get("ParameterSettings", [])
        vt_channels = len(pset)
        vb_channels = sum(1 for p in pset if str(p.get("Name", "")).startswith("VB "))

    print(f"=== Export Audit: {model3_path.name} ===")
    print(f"Moc3       : {moc_info}")
    print(f"Textures   : {len(textures)} (missing={len(missing_tex)})")
    print(f"Parameters : {len(cdi_param_ids)} in cdi3")
    print(f"Physics    : {phys_groups} groups")
    print(f"Expressions: {len(exps)} (missing={len(missing_exp)})")
    print(f"VTS/VBridg : {vt_channels} total channels ({vb_channels} VBridger/ARKit)")
    print(f"Warnings   : {len(warnings)}")
    for w in warnings[:10]:
        print(f"  WARN: {w}")
    print(f"Errors     : {len(errors)}")
    for e in errors[:10]:
        print(f"  ERR : {e}")
    return 1 if errors else 0


def audit_topology(tree_path: Path, param_map_path: Path) -> int:
    """Inspect .cmo3 deformer hierarchy depth, keyform multiplication, and parameter utilization."""
    tree = json.loads(tree_path.read_text(encoding="utf-8"))
    pmap = json.loads(param_map_path.read_text(encoding="utf-8"))

    deformers: List[Dict[str, Any]] = tree.get("deformers", [])
    meshes: List[Dict[str, Any]] = tree.get("artmeshes", [])
    params: List[Dict[str, Any]] = pmap.get("parameters", [])

    by_id = {d["id"]: d for d in deformers}

    def depth(def_id: str) -> int:
        d = 0
        cur = def_id
        seen = set()
        while cur and cur in by_id and cur not in seen:
            seen.add(cur)
            cur = by_id[cur].get("parent_deformer", "")
            d += 1
        return d

    max_def_depth = max((depth(d["id"]) for d in deformers), default=0)
    warps = sum(1 for d in deformers if "Warp" in d.get("type", ""))
    rots = sum(1 for d in deformers if "Rotation" in d.get("type", ""))
    high_kf_nodes = [
        (n["id"], n.get("name", ""), len(n.get("bound_params", [])), n.get("keyform_total", 0))
        for n in (deformers + meshes)
        if n.get("keyform_total", 0) > 27
    ]
    used_params = sum(1 for p in params if p.get("deformer_count", 0) + p.get("artmesh_count", 0) > 0)

    print(f"=== Topology Audit: {tree_path.name} ===")
    print(f"Deformers  : {len(deformers)} (Warp={warps}, Rotation={rots}, MaxDepth={max_def_depth})")
    print(f"ArtMeshes  : {len(meshes)}")
    print(f"Parameters : {len(params)} total, {used_params} actively bound")
    print(f"Keyform>27 : {len(high_kf_nodes)} nodes (combinatorial multiplication check)")
    for nid, nname, np_cnt, kf_cnt in sorted(high_kf_nodes, key=lambda x: -x[3])[:10]:
        print(f"  HIGH_KF: {nid} ({nname}) params={np_cnt} keyforms={kf_cnt}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit Live2D Cubism exports and .cmo3 topology.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_exp = sub.add_parser("audit-export", help="Audit a runtime export folder (.model3.json/.moc3/.physics3/.vtube)")
    p_exp.add_argument("export_dir", type=Path)

    p_top = sub.add_parser("audit-topology", help="Audit dumped deformer_tree.json and param_binding_map.json")
    p_top.add_argument("tree_json", type=Path)
    p_top.add_argument("param_map_json", type=Path)

    args = parser.parse_args()
    if args.cmd == "audit-export":
        return audit_export(args.export_dir)
    if args.cmd == "audit-topology":
        return audit_topology(args.tree_json, args.param_map_json)
    return 1


if __name__ == "__main__":
    sys.exit(main())
