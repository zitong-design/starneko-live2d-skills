#!/usr/bin/env python3
"""
rig_migration_planner.py — Cross-Character Live2D Rigging Migration Planner (Pure Stdlib)

Reads the measured StarNeko V36.2 293-deformer Warp Atlas + Deformer Tree and ANY target
character's 16-landmark calibration JSON, then:
  1. Excludes all 70 legacy/inactive deformer shells (43 hidden-mesh + 27 empty shells).
  2. Prunes optional feature deformers disabled for the target character (cat ears, hair buns,
     ahoge, wide sleeves, skirt/petticoat, waist chain, ribbons, tail, V34 roll overlays, etc.).
  3. Maps every retained RotationDeformer pivot and WarpDeformer bounding box + 9-zone keyform
     displacements via piecewise local anatomical affine frames (NOT naive uniform canvas scaling),
     so Chibi (3-head), Standard Anime (6-head), and Tall Male (7.5-head) rigs all land cleanly
     on the target character's exact anatomy.
  4. Computes the target character's exact Pelvis-Leg 0.000px Weld Contract and outputs both a
     machine-readable JSON blueprint (--out-json) and a step-by-step Markdown build sheet (--out-md).

Usage:
  python rig_migration_planner.py --landmarks character_landmarks.json --out-json bp.json --out-md guide.md
  python rig_migration_planner.py --landmarks character_landmarks_template.json --preset chibi_short_hair_pants_2048 --out-md chibi_plan.md
"""

from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


# ---------------------------------------------------------------------------
# StarNeko V36.2 Reference Landmarks (2160 x 3840) — Measured from cmo3
# ---------------------------------------------------------------------------
REF_CANVAS = {"width": 2160.0, "height": 3840.0}
REF_LANDMARKS: Dict[str, Any] = {
    "head_center": [1111.0, 564.0],
    "head_radius_x": 211.0,
    "head_radius_y": 274.0,
    "eye_l": [1015.0, 608.0],
    "eye_r": [1207.5, 608.0],
    "nose_tip": [1112.0, 697.0],
    "mouth_center": [1109.0, 753.0],
    "chin_bottom": [1109.0, 825.0],
    "neck_top": [1109.0, 825.0],
    "neck_base": [1100.0, 1020.0],
    "shoulder_l": [840.3, 1004.6],
    "shoulder_r": [1367.3, 994.3],
    "elbow_l": [669.2, 1488.7],
    "elbow_r": [1533.9, 1477.6],
    "wrist_l": [422.5, 1790.0],
    "wrist_r": [1777.3, 1783.2],
    "bust_center": [1107.5, 1122.0],
    "waist_center": [1100.0, 1450.0],
    "pelvis_center": [1100.0, 1840.0],
    "hip_l": [934.0, 1840.0],
    "hip_r": [1277.9, 1840.0],
    "knee_l": [931.5, 2568.0],
    "knee_r": [1309.0, 2584.0],
    "ankle_l": [905.0, 3502.5],
    "ankle_r": [1425.0, 3497.5],
    "ground_floor": [1100.0, 3730.0],
}

HAIR_LENGTH_SCALE = {
    "short": (0.55, 0.36),
    "medium": (0.80, 0.68),
    "long": (1.00, 1.00),
    "floor": (1.12, 1.32),
}

MODULE_LABELS = {
    "01_head9": "01 头部九轴与颈部骨架",
    "02_face_expr": "02 面部五官与表情系统",
    "03_fronthair": "03 前发分层与物理",
    "04_sidehair": "04 侧发防穿帮与包脸厚度",
    "05_backhair": "05 后发与后脑勺防穿帮",
    "06_torso": "06 胸腹胯三段躯干 XYZ",
    "07_legs": "07 腿部防穿帮与锚地锁死",
    "08_arms": "08 双臂肩肘腕三段骨架",
    "10_garments_upper": "10A 上衣 / 立领 / 胸衣 / 束腰",
    "10_garments_lower": "10B 下装 / 外裙 / 衬裙",
    "10_garments_sleeves": "10C 宽袖 / 袖口装饰与后内壁",
    "10_garments_accessories": "10D 燕尾 / 腰链 / 后腰飘带挂饰",
    "10_tail": "10E 兽尾双段系统",
}


# ---------------------------------------------------------------------------
# Clean Prefix-Priority Classification & Feature Tagging (223 Active / 70 Legacy)
# ---------------------------------------------------------------------------
def classify_module(d: Dict[str, Any]) -> str:
    did = d["id"]
    nm = d["name"]
    s = f"{did} {nm}"
    if did in (
        "D_Body_Root", "D_Pelvis_Move", "D_Torso_Z", "Warp12",
        "D_V22_Torso_Yaw", "D_V22_Torso_Spine", "D_V26_Body_Flesh",
        "D_V26_Bust_Base", "D_V26_Waist_Squish", "D_V26_ChestShadow_Wrap",
        "D_V25_PelvisShadow_Wrap", "D_V25_ShortsFront_3D",
        "D_V26_Buttock_L_3D", "D_V26_Buttock_R_3D",
    ):
        return "06_torso"
    if "Leg" in s or "Foot" in s or did in ("Warp", "Warp2"):
        return "07_legs"
    if "Sleeve" in s or "TopCuff" in s:
        return "10_garments_sleeves"
    if any(k in s for k in ("Arm_", "Forearm", "Wrist", "Hand", "Elbow", "Shoulder")):
        return "08_arms"
    if did in ("D_Tail_Base", "Warp3"):
        return "10_tail"
    if any(k in s for k in ("Coattail", "BackWaistRibbon", "WRibbon", "Chain")):
        return "10_garments_accessories"
    if any(k in s for k in ("Skirt", "Petti", "Apron", "Yoke")):
        return "10_garments_lower"
    if any(k in s for k in ("Collar", "Bodice", "Corset", "Waistband", "Pendant", "Necklace")):
        return "10_garments_upper"
    if did.startswith("D_V11_BG") or any(k in s for k in ("HairBack", "Occiput", "CrownCap")) or did == "Warp72":
        return "05_backhair"
    if did.startswith("D_V11_M") or any(k in s for k in ("SideWall", "FaceCut", "HairSide")) or did in ("D_V11_MidLo_L_XY", "D_V11_MidLo_R_XY"):
        return "04_sidehair"
    if (
        did.startswith("D_V11_F")
        or did.startswith("D_V11_TC01")
        or did.startswith("D_V11_TC02")
        or did in ("Warp42", "Warp33", "Warp66", "D_HairOrnament_Phys", "D_V11_CenterArch_XY", "D_V11_ScalpArch_XY")
        or any(k in s for k in ("Bang", "Ahoge", "HairThrough", "HairFront"))
    ):
        return "03_fronthair"
    if any(k in s for k in ("Eye", "Brow", "Iris", "Lash", "Mouth", "Cheek", "Blush", "Tear", "Tongue")) and "Ear_" not in did:
        return "02_face_expr"
    if any(k in s for k in ("Ear_", "Bun", "CatEar", "Head", "Face", "Neck", "Nose", "ChinShadow", "JawCut", "TC03", "TC04", "JawSh")) or "ShL" in did or "ShR" in did:
        return "01_head9"
    return "06_torso"


def required_feature_tag(d: Dict[str, Any], mod: str) -> Tuple[str, str]:
    """Return (requirement_level, feature_key_or_core)."""
    did = d["id"]
    nm = d["name"]
    s = f"{did} {nm}"
    if "Roll_" in did or "V34_3D" in nm or "V35_3D" in nm:
        return ("OPTIONAL", "has_v34_roll_textures")
    if "Ear_" in did or did in ("Warp36", "Warp37", "Warp38", "Warp39"):
        return ("OPTIONAL", "has_cat_ears")
    if "Bun" in s or did in ("Warp40", "Warp41"):
        return ("OPTIONAL", "has_hair_buns")
    if "Ahoge" in s or did == "Warp66":
        return ("OPTIONAL", "has_ahoge")
    if "HairOrnament" in s:
        return ("OPTIONAL", "has_hair_ornament")
    if "SideWall" in did:
        return ("OPTIONAL", "has_side_hair_walls")
    if mod == "10_tail":
        return ("OPTIONAL", "has_tail")
    if "Collar" in s:
        return ("OPTIONAL", "has_collar")
    if "Necklace" in s or "Pendant" in s:
        return ("OPTIONAL", "has_necklace")
    if "Corset_" in did and ("Star" in did or "Tail" in did):
        return ("OPTIONAL", "has_corset_ornaments")
    if mod == "10_garments_sleeves":
        return ("OPTIONAL", "sleeve_type==wide")
    if "Petti" in s:
        return ("OPTIONAL", "has_petticoat")
    if any(k in s for k in ("Chain", "WRibbon")):
        return ("OPTIONAL", "has_waist_chain")
    if any(k in s for k in ("Coattail", "BackWaistRibbon")):
        return ("OPTIONAL", "has_back_ribbons")
    if mod == "10_garments_lower":
        return ("OPTIONAL", "bottom_type in (skirt,dress)")
    if mod == "04_sidehair" and (did.startswith("D_V11_MidLo") or did.startswith("D_V11_M2")):
        return ("OPTIONAL", "hair_length!=short_lower")
    if mod == "05_backhair" and (did.startswith("D_V11_BG9") or did.startswith("D_V11_BG10")):
        return ("OPTIONAL", "hair_length!=short_lower")
    return ("UNIVERSAL_CORE", "core")


def is_deformer_enabled(req_level: str, feat_key: str, features: Dict[str, Any], did: str) -> Tuple[bool, str]:
    if req_level == "UNIVERSAL_CORE":
        return True, "universal_core"
    if feat_key == "sleeve_type==wide":
        ok = features.get("sleeve_type", "wide") == "wide"
        return ok, "sleeve_type!=wide (use fitted arm warp instead)" if not ok else "enabled"
    if feat_key == "bottom_type in (skirt,dress)":
        ok = features.get("bottom_type", "skirt") in ("skirt", "dress")
        return ok, f"bottom_type={features.get('bottom_type')} (pants/shorts use Leg_Outer directly)" if not ok else "enabled"
    if feat_key == "hair_length!=short_lower":
        hl = features.get("hair_length", "long")
        if hl == "short":
            return False, "hair_length=short (pruned long back/side flowing locks BG9/BG10/MidLo/M2xx)"
        return True, f"hair_length={hl}"
    ok = bool(features.get(feat_key, True))
    return ok, f"feature {feat_key}=false" if not ok else "enabled"


# ---------------------------------------------------------------------------
# Piecewise Local Anatomical Coordinate Frames
# ---------------------------------------------------------------------------
def _dist(p1: List[float], p2: List[float]) -> float:
    return math.hypot(p2[0] - p1[0], p2[1] - p1[1])


def _frame_from_landmarks(lm: Dict[str, Any]) -> Dict[str, Tuple[float, float, float, float]]:
    """
    Build local anatomical reference frames: name -> (origin_x, origin_y, span_x, span_y).
    Every deformer is mapped using the frame that governs its anatomical region.
    """
    hc = lm["head_center"]
    hrx = max(float(lm["head_radius_x"]), 10.0)
    hry = max(float(lm["head_radius_y"]), 10.0)
    eye_l = lm["eye_l"]
    eye_r = lm["eye_r"]
    eye_span = max(abs(eye_r[0] - eye_l[0]), hrx * 0.5)
    nose = lm["nose_tip"]
    mouth = lm["mouth_center"]
    chin = lm["chin_bottom"]
    ntop = lm["neck_top"]
    nbase = lm["neck_base"]
    sh_l = lm["shoulder_l"]
    sh_r = lm["shoulder_r"]
    el_l = lm["elbow_l"]
    el_r = lm["elbow_r"]
    wr_l = lm["wrist_l"]
    wr_r = lm["wrist_r"]
    bust = lm["bust_center"]
    waist = lm["waist_center"]
    pelvis = lm["pelvis_center"]
    hip_l = lm["hip_l"]
    hip_r = lm["hip_r"]
    knee_l = lm["knee_l"]
    knee_r = lm["knee_r"]
    ank_l = lm["ankle_l"]
    ank_r = lm["ankle_r"]
    floor = lm["ground_floor"]

    sh_w = max(abs(sh_r[0] - sh_l[0]), 20.0)
    torso_h = max(abs(pelvis[1] - nbase[1]), 40.0)
    neck_h = max(abs(nbase[1] - ntop[1]), 20.0)
    hip_w = max(abs(hip_r[0] - hip_l[0]), 20.0)
    leg_l_h = max(abs(floor[1] - hip_l[1]), 60.0)
    leg_r_h = max(abs(floor[1] - hip_r[1]), 60.0)
    thigh_h = max(abs(((knee_l[1] + knee_r[1]) * 0.5) - pelvis[1]), 40.0)
    arm_l_len = max(_dist(sh_l, el_l) + _dist(el_l, wr_l), 40.0)
    arm_r_len = max(_dist(sh_r, el_r) + _dist(el_r, wr_r), 40.0)

    return {
        "head": (hc[0], hc[1], hrx, hry),
        "head_pivot": (chin[0], chin[1], hrx, hry),
        "eye_l": (eye_l[0], eye_l[1], eye_span * 0.48, hry * 0.32),
        "eye_r": (eye_r[0], eye_r[1], eye_span * 0.48, hry * 0.32),
        "nose": (nose[0], nose[1], hrx * 0.25, hry * 0.20),
        "mouth": (mouth[0], mouth[1], hrx * 0.40, hry * 0.30),
        "neck": (nbase[0], ntop[1], hrx * 0.65, neck_h),
        "torso": (pelvis[0], nbase[1], sh_w, torso_h),
        "bust": (bust[0], bust[1], sh_w * 0.75, max(abs(waist[1] - nbase[1]), 30.0)),
        "pelvis": (pelvis[0], pelvis[1], hip_w, thigh_h),
        "skirt": (pelvis[0], waist[1], hip_w, max(abs(((knee_l[1] + knee_r[1]) * 0.5) - waist[1]), 50.0)),
        "leg_l": (hip_l[0], hip_l[1], hip_w * 0.60, leg_l_h),
        "leg_r": (hip_r[0], hip_r[1], hip_w * 0.60, leg_r_h),
        "foot_l": (ank_l[0], floor[1], hip_w * 0.55, max(abs(floor[1] - knee_l[1]), 40.0)),
        "foot_r": (ank_r[0], floor[1], hip_w * 0.55, max(abs(floor[1] - knee_r[1]), 40.0)),
        "arm_l": (sh_l[0], sh_l[1], arm_l_len * 0.45, arm_l_len * 0.85),
        "arm_r": (sh_r[0], sh_r[1], arm_r_len * 0.45, arm_r_len * 0.85),
        "hair_back": (hc[0], hc[1], hrx * 1.4, max(abs(pelvis[1] - hc[1]), hry * 2.0)),
        "tail": (pelvis[0], pelvis[1], hip_w * 1.1, thigh_h * 1.3),
        "root": (floor[0], floor[1], sh_w, max(abs(floor[1] - hc[1]), 100.0)),
    }


def pick_anchor_frame(d: Dict[str, Any], mod: str) -> str:
    did = d["id"]
    nm = d["name"]
    s = f"{did} {nm}"
    if did == "D_Body_Root":
        return "root"
    if did in ("D_Head_Z", "D_Head_XY_Tilt", "D_V12_Head_LeanComp"):
        return "head_pivot"
    if did in ("D_V23_Neck_Bone", "Warp17", "Warp70", "Warp71", "D_V33_Head_JawSh"):
        return "neck"
    if any(k in s for k in ("Eye_VL", "Brow_VL", "Iris_VL", "Lash_VL")):
        return "eye_l"
    if any(k in s for k in ("Eye_VR", "Brow_VR", "Iris_VR", "Lash_VR")):
        return "eye_r"
    if "Nose" in s or did == "Warp26":
        return "nose"
    if "Mouth" in s or did in ("Warp34", "Warp35"):
        return "mouth"
    if mod in ("01_head9", "02_face_expr", "03_fronthair", "04_sidehair"):
        return "head"
    if mod == "05_backhair":
        return "hair_back"
    if did == "Warp":
        return "foot_l"
    if did == "Warp2":
        return "foot_r"
    if "Leg_L" in s:
        return "leg_l"
    if "Leg_R" in s:
        return "leg_r"
    if mod == "08_arms" or mod == "10_garments_sleeves":
        if "_L" in did or "SleeveL" in did or "左" in nm or "TopCuffL" in did:
            return "arm_l"
        return "arm_r"
    if mod == "10_tail":
        return "tail"
    if mod in ("10_garments_lower", "10_garments_accessories"):
        return "skirt"
    if "Bodice" in s or "Bust" in s:
        return "bust"
    if "Collar" in s or "Necklace" in s or "Pendant" in s:
        return "neck"
    if did in ("D_Pelvis_Move", "D_V25_PelvisShadow_Wrap", "D_V25_ShortsFront_3D", "D_V26_Buttock_L_3D", "D_V26_Buttock_R_3D"):
        return "pelvis"
    return "torso"


def map_point(
    pt: Tuple[float, float],
    ref_frame: Tuple[float, float, float, float],
    tgt_frame: Tuple[float, float, float, float],
    x_mult: float = 1.0,
    y_mult: float = 1.0,
) -> Tuple[float, float]:
    rx, ry, rsx, rsy = ref_frame
    tx, ty, tsx, tsy = tgt_frame
    nx = (pt[0] - rx) / rsx
    ny = (pt[1] - ry) / rsy
    return (tx + nx * tsx * x_mult, ty + ny * tsy * y_mult)


def exact_rotation_pivot(did: str, tgt_lm: Dict[str, Any]) -> Optional[Tuple[float, float]]:
    """Exact anatomical joint override for primary RotationDeformers."""
    direct = {
        "D_Body_Root": tgt_lm["ground_floor"],
        "D_Pelvis_Move": tgt_lm["pelvis_center"],
        "D_V23_Neck_Bone": tgt_lm["neck_base"],
        "D_Head_XY_Tilt": tgt_lm["chin_bottom"],
        "D_V12_Head_LeanComp": tgt_lm["chin_bottom"],
        "D_Head_Z": tgt_lm["chin_bottom"],
        "D_Arm_L_Shoulder": tgt_lm["shoulder_l"],
        "D_Arm_L_Elbow": tgt_lm["elbow_l"],
        "D_Arm_L_Wrist": tgt_lm["wrist_l"],
        "D_Arm_R_Shoulder": tgt_lm["shoulder_r"],
        "D_Arm_R_Elbow": tgt_lm["elbow_r"],
        "D_Arm_R_Wrist": tgt_lm["wrist_r"],
    }
    if did in direct:
        return (float(direct[did][0]), float(direct[did][1]))
    if did == "D_Torso_Z":
        # 20.5% up from pelvis toward waist
        px, py = tgt_lm["pelvis_center"]
        wx, wy = tgt_lm["waist_center"]
        return (px, py - (80.0 / 390.0) * (py - wy))
    if did == "D_Tail_Base":
        px, py = tgt_lm["pelvis_center"]
        wx, wy = tgt_lm["waist_center"]
        hip_w = max(abs(tgt_lm["hip_r"][0] - tgt_lm["hip_l"][0]), 20.0)
        ref_hip_w = abs(REF_LANDMARKS["hip_r"][0] - REF_LANDMARKS["hip_l"][0])
        return (px + 5.0 * (hip_w / ref_hip_w), py - (110.0 / 390.0) * (py - wy))
    return None


def scale_delta_entry(entry: Dict[str, Any], sx: float, sy: float, is_rot: bool) -> Dict[str, Any]:
    out = dict(entry)
    if is_rot:
        if "d_origin" in out and isinstance(out["d_origin"], list) and len(out["d_origin"]) == 2:
            out["d_origin"] = [round(out["d_origin"][0] * sx, 2), round(out["d_origin"][1] * sy, 2)]
        return out
    for k in ("center_dxy", "top_dxy", "mid_dxy", "bot_dxy", "left_dxy", "right_dxy"):
        if k in out and isinstance(out[k], list) and len(out[k]) == 2:
            out[k] = [round(out[k][0] * sx, 2), round(out[k][1] * sy, 2)]
    if "max_px" in out:
        s_avg = 0.5 * (sx + sy)
        out["max_px"] = round(out["max_px"] * s_avg, 2)
    return out


# ---------------------------------------------------------------------------
# Main Migration Computation
# ---------------------------------------------------------------------------
def build_migration_plan(
    atlas: Dict[str, Any],
    tree: Dict[str, Any],
    target_cfg: Dict[str, Any],
) -> Dict[str, Any]:
    vis_any = set()
    for m in tree.get("artmeshes", []):
        if m.get("visible", True):
            vis_any.add(m["id"])
            if "name" in m:
                vis_any.add(m["name"])

    defs = atlas["deformers"]
    by_id = {d["id"]: d for d in defs}
    cmap = {d["id"]: list(d.get("child_deformers", [])) for d in defs}

    def has_vis(did: str, seen: Optional[set] = None) -> bool:
        if seen is None:
            seen = set()
        if did in seen:
            return False
        seen.add(did)
        if any(m in vis_any for m in by_id[did].get("child_artmeshes", [])):
            return True
        return any(has_vis(c, seen) for c in cmap.get(did, []) if c in by_id)

    tgt_lm = target_cfg["landmarks"]
    tgt_canvas = target_cfg["canvas"]
    features = target_cfg.get("features", {})
    hair_x_mult, hair_y_mult = HAIR_LENGTH_SCALE.get(features.get("hair_length", "long"), (1.0, 1.0))

    ref_frames = _frame_from_landmarks(REF_LANDMARKS)
    tgt_frames = _frame_from_landmarks(tgt_lm)

    kept: List[Dict[str, Any]] = []
    pruned: List[Dict[str, Any]] = []
    legacy_skipped: List[Dict[str, Any]] = []

    for d in defs:
        did = d["id"]
        if not has_vis(did):
            has_any_m = bool(d.get("child_artmeshes"))
            legacy_skipped.append({
                "id": did,
                "name": d["name"],
                "type": d["type"],
                "parent": d["parent"],
                "reason": "hidden_mesh_legacy" if has_any_m else "empty_historical_shell",
            })
            continue

        mod = classify_module(d)
        req_level, feat_key = required_feature_tag(d, mod)
        enabled, reason = is_deformer_enabled(req_level, feat_key, features, did)
        if not enabled:
            pruned.append({
                "id": did,
                "name": d["name"],
                "module": mod,
                "type": d["type"],
                "feature_key": feat_key,
                "reason": reason,
            })
            continue

        frame_name = pick_anchor_frame(d, mod)
        rf = ref_frames[frame_name]
        tf = tgt_frames[frame_name]
        xm = hair_x_mult if mod == "05_backhair" else 1.0
        ym = hair_y_mult if mod == "05_backhair" else 1.0
        sx = (tf[2] / rf[2]) * xm
        sy = (tf[3] / rf[3]) * ym

        is_rot = d["type"] == "Rotation"
        ref_bb = d["canvas_bbox"]
        if is_rot:
            exact = exact_rotation_pivot(did, tgt_lm)
            if exact is not None:
                px, py = exact
            else:
                px, py = map_point((ref_bb[0], ref_bb[1]), rf, tf, xm, ym)
            tgt_bbox = [round(px, 1), round(py, 1), round(px, 1), round(py, 1)]
            tgt_wh = [0.0, 0.0]
        else:
            y0_mult = 1.0 if (mod == "05_backhair" and ref_bb[1] < REF_LANDMARKS["head_center"][1]) else ym
            x0, y0 = map_point((ref_bb[0], ref_bb[1]), rf, tf, xm, y0_mult)
            x1, y1 = map_point((ref_bb[2], ref_bb[3]), rf, tf, xm, ym)
            if x1 < x0:
                x0, x1 = x1, x0
            if y1 < y0:
                y0, y1 = y1, y0
            tgt_bbox = [round(x0, 1), round(y0, 1), round(x1, 1), round(y1, 1)]
            tgt_wh = [round(x1 - x0, 1), round(y1 - y0, 1)]

        # Also clamp check (flag if outside canvas bounds)
        oob = (
            tgt_bbox[0] < -tgt_canvas["width"] * 0.25
            or tgt_bbox[2] > tgt_canvas["width"] * 1.25
            or tgt_bbox[1] < -tgt_canvas["height"] * 0.25
            or tgt_bbox[3] > tgt_canvas["height"] * 1.25
        )

        scaled_grid = [scale_delta_entry(g, sx, sy, is_rot) for g in d.get("grid_deltas", [])]
        scaled_morph = [scale_delta_entry(m, sx, sy, is_rot) for m in d.get("morph_deltas", [])]

        kept.append({
            "id": did,
            "name": d["name"],
            "module": mod,
            "type": d["type"],
            "requirement": req_level,
            "feature_key": feat_key,
            "anchor_frame": frame_name,
            "parent": d["parent"],
            "grid": f"{d['col']}x{d['row']}" if not is_rot else "Rotation",
            "col": d["col"],
            "row": d["row"],
            "ref_bbox": [round(v, 1) for v in ref_bb],
            "target_bbox": tgt_bbox,
            "target_wh": tgt_wh,
            "scale_xy": [round(sx, 4), round(sy, 4)],
            "param_keys": d["param_keys"],
            "keyform_total": d["keyform_total"],
            "grid_deltas": scaled_grid,
            "morph_deltas": scaled_morph,
            "out_of_bounds_warning": oob,
        })

    # Compute exact Pelvis-Leg 0.000px Weld Contract in target pixel space
    pelvis_sy = tgt_frames["pelvis"][3] / ref_frames["pelvis"][3]
    pelvis_sx = tgt_frames["pelvis"][2] / ref_frames["pelvis"][2]
    weld_contract = {
        "pelvis_y_neg10_drop_px": round(115.0 * pelvis_sy, 2),
        "hip_z2_even_drop_px": round(42.0 * pelvis_sy, 2),
        "pelvis_z_dOrig_xy_px": [round(56.0 * pelvis_sx, 2), round(32.0 * pelvis_sy, 2)],
        "hip_x2_shift_px": round(14.0 * pelvis_sx, 2),
        "ankle_pin_delta_px": [0.0, 0.0],
        "rule": (
            "D_V25_Leg_L_Outer and D_V25_Leg_R_Outer (children of D_Body_Root) MUST match "
            "D_Pelvis_Move's exact vertical drop on their top row (pelvis_y_neg10_drop_px / hip_z2_even_drop_px) "
            "while holding their bottom row at (0.0, 0.0) so feet stay pinned to the ground with 0.000px hip seam!"
        ),
    }

    # Module summary counts
    mod_counts = defaultdict(lambda: {"total": 0, "rotation": 0, "warp": 0, "core": 0, "optional": 0})
    for item in kept:
        mc = mod_counts[item["module"]]
        mc["total"] += 1
        mc["rotation" if item["type"] == "Rotation" else "warp"] += 1
        mc["core" if item["requirement"] == "UNIVERSAL_CORE" else "optional"] += 1

    return {
        "character_name": target_cfg.get("character_name", "TargetCharacter"),
        "target_canvas": tgt_canvas,
        "features": features,
        "summary": {
            "reference_total_deformers": len(defs),
            "reference_active_deformers": len(defs) - len(legacy_skipped),
            "skipped_legacy_shells": len(legacy_skipped),
            "pruned_optional_deformers": len(pruned),
            "retained_deformers": len(kept),
            "retained_rotations": sum(1 for x in kept if x["type"] == "Rotation"),
            "retained_warps": sum(1 for x in kept if x["type"] == "Warp"),
            "retained_universal_core": sum(1 for x in kept if x["requirement"] == "UNIVERSAL_CORE"),
            "retained_optional_active": sum(1 for x in kept if x["requirement"] != "UNIVERSAL_CORE"),
            "oob_warnings": sum(1 for x in kept if x["out_of_bounds_warning"]),
            "by_module": dict(sorted(mod_counts.items())),
        },
        "pelvis_leg_weld_contract": weld_contract,
        "retained_deformers": kept,
        "pruned_deformers": pruned,
        "skipped_legacy_shells": legacy_skipped,
    }


def render_markdown_plan(bp: Dict[str, Any]) -> str:
    s = bp["summary"]
    w = bp["pelvis_leg_weld_contract"]
    lines: List[str] = []
    lines.append(f"# Live2D 跨模型迁移施工单 — `{bp['character_name']}`")
    lines.append("")
    lines.append(f"- **目标画布**：`{int(bp['target_canvas']['width'])} × {int(bp['target_canvas']['height'])}`")
    lines.append(
        f"- **变形器精简结果**：参考工程 `293` 个 → 自动跳过 `{s['skipped_legacy_shells']}` 个历史空壳 → "
        f"按特征裁剪 `{s['pruned_optional_deformers']}` 个无关部件 → **最终仅需新建 `{s['retained_deformers']}` 个活跃变形器** "
        f"(`{s['retained_rotations']}` 个 Rotation + `{s['retained_warps']}` 个 Warp；其中通用核心 `{s['retained_universal_core']}` 个，启用的可选模块 `{s['retained_optional_active']}` 个)。"
    )
    lines.append(f"- **越界告警**：`{s['oob_warnings']}` 个")
    lines.append("")
    lines.append("## 1. 骨盆-腿部 0.000px 焊死契约（目标像素值）")
    lines.append("")
    lines.append("| 参数极值 | `D_Pelvis_Move` 目标位移 | `D_V25_Leg_L/R_Outer` 顶行（胯）位移 | `D_V25_Leg_L/R_Outer` 底行（踝）位移 |")
    lines.append("|---|---|---|---|")
    lines.append(f"| `ParamPelvisY = -10` | `dY = +{w['pelvis_y_neg10_drop_px']} px` | `dY = +{w['pelvis_y_neg10_drop_px']} px` | `(0.0, 0.0)` 锚地锁死 |")
    lines.append(f"| `ParamHipZ2 = ±1`（偶函数） | `dY = +{w['hip_z2_even_drop_px']} px` | `dY = +{w['hip_z2_even_drop_px']} px` | `(0.0, 0.0)` 锚地锁死 |")
    lines.append(f"| `ParamPelvisZ = ±10` | `dOrig = (±{w['pelvis_z_dOrig_xy_px'][0]}, +{w['pelvis_z_dOrig_xy_px'][1]}) px, ±7.2°` | 同步斜向压缩 | `(0.0, 0.0)` 锚地锁死 |")
    lines.append(f"| `ParamHipX2 = ±1` | `dX = ±{w['hip_x2_shift_px']} px` | `dX = ±{w['hip_x2_shift_px']} px` | `(0.0, 0.0)` 锚地锁死 |")
    lines.append("")

    lines.append("## 2. 模块保留统计")
    lines.append("")
    lines.append("| 模块 | 保留总数 | Rotation | Warp | 通用核心 | 启用可选 |")
    lines.append("|---|---:|---:|---:|---:|---:|")
    for mod, mc in s["by_module"].items():
        lines.append(f"| `{mod}` ({MODULE_LABELS.get(mod, mod)}) | {mc['total']} | {mc['rotation']} | {mc['warp']} | {mc['core']} | {mc['optional']} |")
    lines.append("")

    lines.append("## 3. RotationDeformer 骨架枢轴表（第一步先建）")
    lines.append("")
    lines.append("| ID | 语义名 | 模块 | 父节点 | 目标枢轴 `(X, Y)` | 绑定参数 | 缩放后首项位移样本 |")
    lines.append("|---|---|---|---|---|---|---|")
    for item in bp["retained_deformers"]:
        if item["type"] != "Rotation":
            continue
        pstr = ", ".join(item["param_keys"].keys()) or "— (Morph Only)"
        sample = "—"
        if item["grid_deltas"]:
            g0 = item["grid_deltas"][0]
            lbl = f"{g0.get('param', '')}={g0.get('val', '')}"
            sample = f"`{lbl}`: dOrig={g0.get('d_origin')}, dAng={g0.get('d_angle')}°, sc={g0.get('scale_ratio')}"
        elif item["morph_deltas"]:
            m0 = item["morph_deltas"][0]
            lbl = f"{m0.get('param', '')}={m0.get('val', '')}"
            sample = f"`{lbl}`: dOrig={m0.get('d_origin')}, dAng={m0.get('d_angle')}°"
        lines.append(
            f"| `{item['id']}` | {item['name']} | `{item['module']}` | `{item['parent'] or 'ROOT'}` | "
            f"`({item['target_bbox'][0]}, {item['target_bbox'][1]})` | {pstr} | {sample} |"
        )
    lines.append("")

    lines.append("## 4. 分模块 WarpDeformer 施工表（精确像素包络 + 格数 + 缩放位移）")
    lines.append("")
    by_mod = defaultdict(list)
    for item in bp["retained_deformers"]:
        if item["type"] == "Warp":
            by_mod[item["module"]].append(item)

    for mod in sorted(by_mod):
        items = by_mod[mod]
        lines.append(f"### {MODULE_LABELS.get(mod, mod)} (`{mod}`, {len(items)} Warps)")
        lines.append("")
        lines.append("| ID | 语义名 | 级别 | 锚框 | 父节点 | `col×row` | 目标包络 `[x0, y0, x1, y1]` (`W×H`) | 缩放系数 `(sx, sy)` | 绑定参数 | 极值最大位移（缩放后） |")
        lines.append("|---|---|---|---|---|---|---|---|---|---|")
        for it in items:
            bb = it["target_bbox"]
            wh = it["target_wh"]
            pkeys = ", ".join(f"`{k}`({len(v)})" for k, v in it["param_keys"].items()) or "—"
            top_d = "—"
            all_d = it["grid_deltas"] + it["morph_deltas"]
            if all_d:
                best = max(all_d, key=lambda x: x.get("max_px", 0.0))
                lbl = f"{best.get('param', '')}={best.get('val', '')}"
                top_d = f"`{lbl}`: max={best.get('max_px', 0)}px, top={best.get('top_dxy')}, bot={best.get('bot_dxy')}"
            lvl = "必选" if it["requirement"] == "UNIVERSAL_CORE" else f"可选:{it['feature_key']}"
            lines.append(
                f"| `{it['id']}` | {it['name']} | {lvl} | `{it['anchor_frame']}` | `{it['parent']}` | "
                f"`{it['grid']}` | `[{bb[0]}, {bb[1]}, {bb[2]}, {bb[3]}]` (`{wh[0]}×{wh[1]}`) | "
                f"`({it['scale_xy'][0]}, {it['scale_xy'][1]})` | {pkeys} | {top_d} |"
            )
        lines.append("")

    if bp["pruned_deformers"]:
        lines.append(f"## 5. 本角色自动裁剪的可选变形器 ({len(bp['pruned_deformers'])} 个)")
        lines.append("")
        lines.append("| ID | 语义名 | 所属模块 | 裁剪原因 |")
        lines.append("|---|---|---|---|")
        for p in bp["pruned_deformers"]:
            lines.append(f"| `{p['id']}` | {p['name']} | `{p['module']}` | `{p['reason']}` |")
        lines.append("")

    lines.append(f"## 6. 已自动排除的历史空壳 / 隐藏网格变形器 ({len(bp['skipped_legacy_shells'])} 个)")
    lines.append("")
    lines.append("这些节点在参考 `.cmo3` 中没有任何可见子 ArtMesh（V4→V33 升级遗留壳），迁移新模型时**全部跳过不建**：")
    lines.append(", ".join(f"`{x['id']}`" for x in bp["skipped_legacy_shells"]))
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    script_dir = Path(__file__).resolve().parent
    default_manifests = script_dir.parent / "examples" / "manifests"
    ap = argparse.ArgumentParser(description="Cross-character Live2D Warp/Rotation rig migration planner")
    ap.add_argument("--landmarks", required=True, help="Path to target character landmarks JSON (see character_landmarks_template.json)")
    ap.add_argument("--preset", default=None, help="Optional preset name inside _archetype_presets_examples of the landmarks file")
    ap.add_argument("--atlas", default=str(default_manifests / "star_neko_v36_2_warp_atlas.json"), help="Path to star_neko_v36_2_warp_atlas.json")
    ap.add_argument("--tree", default=str(default_manifests / "star_neko_v36_2_deformer_tree.json"), help="Path to star_neko_v36_2_deformer_tree.json")
    ap.add_argument("--out-json", default=None, help="Output JSON blueprint path")
    ap.add_argument("--out-md", default=None, help="Output Markdown build sheet path")
    args = ap.parse_args()

    with open(args.atlas, "r", encoding="utf-8") as f:
        atlas = json.load(f)
    with open(args.tree, "r", encoding="utf-8") as f:
        tree = json.load(f)
    with open(args.landmarks, "r", encoding="utf-8") as f:
        lm_cfg = json.load(f)

    if args.preset:
        presets = lm_cfg.get("_archetype_presets_examples", {})
        if args.preset not in presets:
            raise SystemExit(f"Preset '{args.preset}' not found. Available: {list(presets.keys())}")
        p = dict(presets[args.preset])
        p["character_name"] = args.preset
        lm_cfg = p

    bp = build_migration_plan(atlas, tree, lm_cfg)
    s = bp["summary"]
    print(
        f"[OK] Character={bp['character_name']} | Canvas={int(bp['target_canvas']['width'])}x{int(bp['target_canvas']['height'])} | "
        f"Retained={s['retained_deformers']} (Rot={s['retained_rotations']}, Warp={s['retained_warps']}, Core={s['retained_universal_core']}, Opt={s['retained_optional_active']}) | "
        f"Pruned={s['pruned_optional_deformers']} | LegacySkipped={s['skipped_legacy_shells']} | OOB={s['oob_warnings']}"
    )

    if args.out_json:
        out_p = Path(args.out_json)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(bp, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"     Wrote JSON blueprint -> {out_p}")

    if args.out_md:
        out_m = Path(args.out_md)
        out_m.parent.mkdir(parents=True, exist_ok=True)
        out_m.write_text(render_markdown_plan(bp), encoding="utf-8")
        print(f"     Wrote Markdown build sheet -> {out_m}")


if __name__ == "__main__":
    main()
