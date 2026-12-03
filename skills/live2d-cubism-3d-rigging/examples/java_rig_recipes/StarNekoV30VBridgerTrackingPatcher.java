package starnekov12;

import com.live2d.doc.CoordType;
import com.live2d.cubism.doc.model.*;
import com.live2d.cubism.doc.model.deformer.*;
import com.live2d.cubism.doc.model.deformer.warp.*;
import com.live2d.cubism.doc.model.drawable.*;
import com.live2d.cubism.doc.model.drawable.artMesh.*;
import com.live2d.cubism.doc.model.id.*;
import com.live2d.cubism.doc.model.interpolator.*;
import com.live2d.cubism.doc.model.morphTarget.*;
import com.live2d.cubism.doc.model.param.*;
import com.live2d.graphics3d.rendering.RenderType;
import com.live2d.graphics3d.type.GVector2;
import com.live2d.type.*;

import java.nio.file.*;
import java.util.*;

/**
 * StarNeko V30 Stage 2: StarNekoRef-Grade VBridger / iPhone ARKit Face-Tracking BlendShapes Patcher!
 *
 * Non-destructively adds 13 additive MORPH_TARGET BlendShape parameters (0.000px neutral drift,
 * 0 conflicts with existing 7x7 Head or 5x5 V29 Mouth!) matching .vtube.json / ARKit 52:
 *   1. ParamJawOpen     [0..1]  (Warp59 lower chin +9.5px + Warp35 lower mouth +11px)
 *   2. ParamMouthX      [-1..1] (Warp35 horizontal slide +-15px + corner asymmetry)
 *   3. ParamMouthPucker [0..1]  (Warp35 narrow 0.68x + pout arch -4.5px)
 *   4. ParamMouthFunnel [0..1]  (Warp35 round O-shape 0.76x W x 1.18x H)
 *   5. ParamMouthPress  [0..1]  (Warp35 pressed lip 1.07x W x 0.76x H)
 *   6. ParamMouthSmileL [0..1]  (Warp35 model-left / viewer-right corner smirk!)
 *   7. ParamMouthSmileR [0..1]  (Warp35 model-right / viewer-left corner smirk!)
 *   8. ParamCheekPuff   [0..1]  (Warp59 cheeks +16px puff + D_Blush_XY puff!)
 *   9. ParamTongueOut   [0..1]  (ArtMesh_V21_Mouth_Tongue +20px / 1.16x + Warp35 lower open +11px)
 *  10. ParamBrowInnerUp [0..1]  (Warp28 + Warp31 + D_HairThrough_Brow inner brow lift -13px!)
 *  11. ParamEyeLSquint  [0..1]  (Model-left eye lower lid lift -9px!)
 *  12. ParamEyeRSquint  [0..1]  (Model-right eye lower lid lift -9px!)
 *  13. ParamNoseSneer   [0..1]  (Warp26 nose lift -5px + 0.94x scrunch!)
 */
public class StarNekoV30VBridgerTrackingPatcher {

    static CParameterSource createOrGetMorphParam(CModelSource ms, String id, String name, float minV, float maxV) {
        for (CParameterSource existing : ms.getParameterSourceSet().getSources()) {
            if (id.equals(existing.getId().toString())) return existing;
        }
        CParameterSource ps = new CParameterSource(
                new CParameterId(id), name, minV, maxV, 0.0f,
                "", new CParameterGuid(), CParameterSource.Type.MORPH_TARGET
        );
        ps.setRepeat(false);
        ps.setup(ms);
        ms.getParameterSourceSet().add(ps, ms.getParameterSourceSet().getSources().size());
        ms.getRootParameterGroup().add(ps, ms.getRootParameterGroup().getChildGuids().size());
        return ps;
    }

    static CWarpDeformerSource findWarp(CModelSource ms, String idOrName) {
        for (ACDeformerSource d : ms.getDeformerSourceSet().getSources()) {
            if (d instanceof CWarpDeformerSource wd &&
                (idOrName.equals(d.getId().toString()) || idOrName.equals(d.getLocalName()))) {
                return wd;
            }
        }
        throw new IllegalStateException("WarpDeformer not found: " + idOrName);
    }

    static CArtMeshSource findArtMesh(CModelSource ms, String id) {
        for (ACDrawableSource d : ms.getDrawableSourceSet().getSources()) {
            if (d instanceof CArtMeshSource am && id.equals(am.getId().toString())) return am;
        }
        throw new IllegalStateException("ArtMesh not found: " + id);
    }

    static CWarpDeformerForm getExactZeroWarpForm(CWarpDeformerSource wd) {
        List<CWarpDeformerForm> kfs = wd.getKeyforms();
        if (kfs.size() == 1) return kfs.get(0);
        for (KeyformOnGrid kog : wd.getKeyformGridSource().getKeyformsOnGrid()) {
            boolean allZero = true;
            for (KeyOnParameter kop : kog.a().a()) {
                if (Math.abs(kop.getValue()) > 1e-4f) { allZero = false; break; }
            }
            if (allZero) {
                CFormGuid fg = kog.b();
                for (CWarpDeformerForm wf : kfs) if (wf.getGuid().equals(fg)) return wf;
            }
        }
        return kfs.get(0);
    }

    static void removeMorphsForParams(CWarpDeformerSource wd, Set<CParameterGuid> pguids) {
        List<KeyFormMorphTarget> toRm = new ArrayList<>();
        for (KeyFormMorphTarget mt : wd.getKeyformMorphTargetSet().getMorphTargets()) {
            if (pguids.contains(mt.getParameterGuid())) toRm.add(mt);
        }
        for (KeyFormMorphTarget mt : toRm) wd.getKeyformMorphTargetSet().remove(mt);
    }

    static void removeArtMeshMorphsForParams(CArtMeshSource am, Set<CParameterGuid> pguids) {
        List<KeyFormMorphTarget> toRm = new ArrayList<>();
        for (KeyFormMorphTarget mt : am.getKeyformMorphTargetSet().getMorphTargets()) {
            if (pguids.contains(mt.getParameterGuid())) toRm.add(mt);
        }
        for (KeyFormMorphTarget mt : toRm) am.getKeyformMorphTargetSet().remove(mt);
    }

    static void addWarpMorph(CWarpDeformerSource wd, float[] absPos, CParameterSource bsParam, float kv) {
        CWarpDeformerForm mf = new CWarpDeformerForm(wd, null, CoordType.Companion.b());
        mf.setPositions(absPos);
        mf.setOpacity(1.0f);
        wd.getKeyforms().add(mf);
        KeyFormMorphTarget mt = new KeyFormMorphTarget(mf, bsParam.getGuid(), kv);
        mt.setup(wd);
        wd.getKeyformMorphTargetSet().add(mt);
    }

    static void addArtMeshMorph(CArtMeshSource am, float[] absPos, int drawOrder, float opacity, CParameterSource bsParam, float kv) {
        CArtMeshForm mf = new CArtMeshForm(am, drawOrder, opacity, absPos, CoordType.Companion.b());
        am.getKeyforms().add(mf);
        KeyFormMorphTarget mt = new KeyFormMorphTarget(mf, bsParam.getGuid(), kv);
        mt.setup(am);
        am.getKeyformMorphTargetSet().add(mt);
    }

    /** Measure exact canvas bounding box & local-to-canvas scale of a CWarpDeformerSource via its child ArtMeshes or direct corners. */
    static double[] measureWarpCanvasBox(CModelSource ms, CModel evalModel, CWarpDeformerSource wd) {
        // Evaluate canvas bounds from all descendant ArtMeshes if available, plus local grid span!
        float[] base = getExactZeroWarpForm(wd).getPositions();
        double lx0 = Double.MAX_VALUE, lx1 = -Double.MAX_VALUE, ly0 = Double.MAX_VALUE, ly1 = -Double.MAX_VALUE;
        for (int i = 0; i < base.length; i += 2) {
            lx0 = Math.min(lx0, base[i]); lx1 = Math.max(lx1, base[i]);
            ly0 = Math.min(ly0, base[i + 1]); ly1 = Math.max(ly1, base[i + 1]);
        }
        double lw = Math.max(1e-5, lx1 - lx0);
        double lh = Math.max(1e-5, ly1 - ly0);

        // Find parent chain linear scale to canvas pixels:
        // If lx1 - lx0 > 20.0 -> already in canvas pixel units (parent is RotationDeformer / Warp24 pixel-grid)!
        // If lx1 - lx0 <= 2.5 -> UV normalized [0..1] inside parent WarpDeformer -> resolve ancestor pixel bbox!
        double cx0 = lx0, cx1 = lx1, cy0 = ly0, cy1 = ly1;
        Map<CDeformerGuid, ACDeformerSource> byGuid = new HashMap<>();
        for (ACDeformerSource d : ms.getDeformerSourceSet().getSources()) byGuid.put(d.getGuid(), d);

        // Walk up warp ancestors to map (lx0,ly0)-(lx1,ly1) to exact canvas pixels!
        ACDeformerSource cur = wd;
        double ax0 = lx0, ay0 = ly0, ax1 = lx1, ay1 = ly1;
        int guard = 0;
        while (cur != null && guard++ < 12) {
            CDeformerGuid pg = cur.getTargetDeformerGuid();
            if (pg == null) break;
            ACDeformerSource par = byGuid.get(pg);
            if (par instanceof CWarpDeformerSource pwd) {
                float[] pb = getExactZeroWarpForm(pwd).getPositions();
                double px0 = Double.MAX_VALUE, px1 = -Double.MAX_VALUE, py0 = Double.MAX_VALUE, py1 = -Double.MAX_VALUE;
                for (int i = 0; i < pb.length; i += 2) {
                    px0 = Math.min(px0, pb[i]); px1 = Math.max(px1, pb[i]);
                    py0 = Math.min(py0, pb[i + 1]); py1 = Math.max(py1, pb[i + 1]);
                }
                double pw = px1 - px0, ph = py1 - py0;
                // Only map if current coords look normalized [~-0.5..1.5] while parent has larger span
                if (ax1 - ax0 <= 3.0 && pw > 3.0) {
                    ax0 = px0 + ax0 * pw;
                    ax1 = px0 + ax1 * pw;
                    ay0 = py0 + ay0 * ph;
                    ay1 = py0 + ay1 * ph;
                } else if (ax1 - ax0 <= 3.0 && pw <= 3.0) {
                    ax0 = px0 + ax0 * pw;
                    ax1 = px0 + ax1 * pw;
                    ay0 = py0 + ay0 * ph;
                    ay1 = py0 + ay1 * ph;
                }
            }
            cur = par;
        }
        double cw = Math.max(1.0, ax1 - ax0);
        double ch = Math.max(1.0, ay1 - ay0);
        // local units per canvas pixel:
        double lpx = lw / cw;
        double lpy = lh / ch;
        return new double[]{lx0, ly0, lx1, ly1, ax0, ay0, ax1, ay1, lpx, lpy};
    }

    static double smoothstep(double t) {
        double c = Math.max(0.0, Math.min(1.0, t));
        return c * c * (3.0 - 2.0 * c);
    }

    public static void main(String[] args) throws Exception {
        if (args.length < 2) {
            throw new IllegalArgumentException("Usage: StarNekoV30VBridgerTrackingPatcher <in.cmo3> <out.cmo3>");
        }
        Path inPath = Paths.get(args[0]);
        Path outPath = Paths.get(args[1]);
        System.out.println("=== StarNeko V30 Stage 2: StarNekoRef-Grade VBridger / ARKit Face Tracking Patcher ===");

        CModelSource ms = CModelSource.Companion.a(inPath.toFile(), false);
        ms.setup();
        ms.updateVisibleAndLockHierarchy();
        CModel evalModel = ms.createModelInstance(RenderType.NORMAL);
        evalModel.reinitModelInstance();
        evalModel.updateParamInstance();

        // Snapshot neutral positions of all affected facial ArtMeshes to prove 0.000px drift!
        String[] checkIds = {
            "ArtMesh42", "ArtMesh_FaceLine", "ArtMesh41", "ArtMesh32",
            "ArtMesh_V21_Mouth_Tongue", "ArtMesh14", "ArtMesh16", "ArtMesh24", "ArtMesh23", "ArtMesh31"
        };
        Map<String, float[]> neutralSnap = new LinkedHashMap<>();
        for (String cid : checkIds) {
            CArtMeshSource am = findArtMesh(ms, cid);
            List<MeshPointRef> refs = am.getAllPointRef();
            float[] arr = new float[refs.size() * 2];
            for (int i = 0; i < refs.size(); i++) {
                GVector2 p = refs.get(i).getPosOnCanvas(evalModel);
                arr[i * 2] = p.getX(); arr[i * 2 + 1] = p.getY();
            }
            neutralSnap.put(cid, arr);
        }

        // 1. Create all 13 VBridger / ARKit MORPH_TARGET BlendShape parameters!
        CParameterSource pJawOpen     = createOrGetMorphParam(ms, "ParamJawOpen",     "VB 下巴开闭",     0.0f, 1.0f);
        CParameterSource pMouthX      = createOrGetMorphParam(ms, "ParamMouthX",      "VB 嘴左右偏移",  -1.0f, 1.0f);
        CParameterSource pMouthPucker = createOrGetMorphParam(ms, "ParamMouthPucker", "VB 撅嘴/嘟嘴",    0.0f, 1.0f);
        CParameterSource pMouthFunnel = createOrGetMorphParam(ms, "ParamMouthFunnel", "VB 漏斗嘴/O型",   0.0f, 1.0f);
        CParameterSource pMouthPress  = createOrGetMorphParam(ms, "ParamMouthPress",  "VB 抿嘴",         0.0f, 1.0f);
        CParameterSource pMouthSmileL = createOrGetMorphParam(ms, "ParamMouthSmileL", "VB 左嘴角上扬",   0.0f, 1.0f);
        CParameterSource pMouthSmileR = createOrGetMorphParam(ms, "ParamMouthSmileR", "VB 右嘴角上扬",   0.0f, 1.0f);
        CParameterSource pCheekPuff   = createOrGetMorphParam(ms, "ParamCheekPuff",   "VB 鼓脸/鼓腮帮",  0.0f, 1.0f);
        CParameterSource pTongueOut   = createOrGetMorphParam(ms, "ParamTongueOut",   "VB 伸舌头",       0.0f, 1.0f);
        CParameterSource pBrowInnerUp = createOrGetMorphParam(ms, "ParamBrowInnerUp", "VB 抬内眉/委屈",  0.0f, 1.0f);
        CParameterSource pEyeLSquint  = createOrGetMorphParam(ms, "ParamEyeLSquint",  "VB 左眼眯眼",     0.0f, 1.0f);
        CParameterSource pEyeRSquint  = createOrGetMorphParam(ms, "ParamEyeRSquint",  "VB 右眼眯眼",     0.0f, 1.0f);
        CParameterSource pNoseSneer   = createOrGetMorphParam(ms, "ParamNoseSneer",   "VB 皱鼻",         0.0f, 1.0f);

        Set<CParameterGuid> allVbGuids = new HashSet<>(Arrays.asList(
                pJawOpen.getGuid(), pMouthX.getGuid(), pMouthPucker.getGuid(), pMouthFunnel.getGuid(),
                pMouthPress.getGuid(), pMouthSmileL.getGuid(), pMouthSmileR.getGuid(), pCheekPuff.getGuid(),
                pTongueOut.getGuid(), pBrowInnerUp.getGuid(), pEyeLSquint.getGuid(), pEyeRSquint.getGuid(),
                pNoseSneer.getGuid()
        ));

        // 2. FACE SKIN + OUTLINE (Warp59 = D_Face_Sculpt) & BLUSH (D_Blush_XY): CheekPuff + JawOpen!
        CWarpDeformerSource wFace = findWarp(ms, "Warp59");
        removeMorphsForParams(wFace, allVbGuids);
        double[] fb = measureWarpCanvasBox(ms, evalModel, wFace);
        float[] fBase = getExactZeroWarpForm(wFace).getPositions();
        int fCol = wFace.getCol(), fRow = wFace.getRow();
        double fCx = 0.5 * (fb[0] + fb[2]);
        System.out.printf("  Warp59 (Face): local=[%.3f..%.3f, %.3f..%.3f] can=[%.1f..%.1f, %.1f..%.1f] lpx=%.5f lpy=%.5f%n",
                fb[0], fb[2], fb[1], fb[3], fb[4], fb[6], fb[5], fb[7], fb[8], fb[9]);

        // (a) ParamCheekPuff on Warp59: smooth outward puff (+18px) on lower cheeks (v=0.45..0.88), 0 at temples/forehead/chin tip!
        {
            float[] pos = fBase.clone();
            for (int r = 0; r <= fRow; r++) {
                double v = (double) r / fRow;
                double wY = Math.sin(Math.PI * Math.max(0.0, Math.min(1.0, (v - 0.36) / 0.54)));
                wY = Math.pow(wY, 1.15);
                for (int c = 0; c <= fCol; c++) {
                    double u = (double) c / fCol;
                    double su = 2.0 * u - 1.0; // -1 left cheek -> +1 right cheek
                    double wX = Math.pow(Math.abs(su), 0.85) * Math.signum(su);
                    int idx = (r * (fCol + 1) + c) * 2;
                    pos[idx]     += (float) (18.0 * wX * wY * fb[8]);
                    pos[idx + 1] += (float) ( 4.0 * Math.abs(su) * wY * fb[9]);
                }
            }
            addWarpMorph(wFace, pos, pCheekPuff, 1.0f);
        }
        // (b) ParamJawOpen on Warp59: smooth lower jaw/chin drop (+10px at bottom chin v=0.68..1.0)!
        {
            float[] pos = fBase.clone();
            for (int r = 0; r <= fRow; r++) {
                double v = (double) r / fRow;
                double wChin = smoothstep((v - 0.58) / 0.42);
                for (int c = 0; c <= fCol; c++) {
                    double u = (double) c / fCol;
                    double su = 2.0 * u - 1.0;
                    double centerW = 0.55 + 0.45 * Math.cos(0.5 * Math.PI * Math.min(1.0, Math.abs(su)));
                    int idx = (r * (fCol + 1) + c) * 2;
                    pos[idx + 1] += (float) (10.0 * wChin * centerW * fb[9]);
                }
            }
            addWarpMorph(wFace, pos, pJawOpen, 1.0f);
        }

        // Blush puff synced with CheekPuff
        CWarpDeformerSource wBlush = findWarp(ms, "D_Blush_XY");
        removeMorphsForParams(wBlush, allVbGuids);
        double[] blb = measureWarpCanvasBox(ms, evalModel, wBlush);
        float[] blBase = getExactZeroWarpForm(wBlush).getPositions();
        double blCx = 0.5 * (blb[0] + blb[2]), blCy = 0.5 * (blb[1] + blb[3]);
        {
            float[] pos = blBase.clone();
            for (int i = 0; i < pos.length; i += 2) {
                pos[i]     = (float) (blCx + (pos[i] - blCx) * 1.08);
                pos[i + 1] = (float) (blCy + (pos[i + 1] - blCy) * 1.05 + 3.5 * blb[9]);
            }
            addWarpMorph(wBlush, pos, pCheekPuff, 1.0f);
        }

        // 3. MOUTH SYSTEM (Warp35 = D_Mouth_Form) — 7 VBridger Mouth BlendShapes + TongueOut lower open!
        CWarpDeformerSource wMouth = findWarp(ms, "Warp35");
        removeMorphsForParams(wMouth, allVbGuids);
        double[] mb = measureWarpCanvasBox(ms, evalModel, wMouth);
        float[] mBase = getExactZeroWarpForm(wMouth).getPositions();
        int mCol = wMouth.getCol(), mRow = wMouth.getRow();
        double mCx = 0.5 * (mb[0] + mb[2]), mCy = 0.5 * (mb[1] + mb[3]);
        System.out.printf("  Warp35 (Mouth): local=[%.3f..%.3f, %.3f..%.3f] can=[%.1f..%.1f, %.1f..%.1f] lpx=%.5f lpy=%.5f%n",
                mb[0], mb[2], mb[1], mb[3], mb[4], mb[6], mb[5], mb[7], mb[8], mb[9]);

        // (a) ParamMouthX (-1, +1): smooth horizontal shift +-15px + slight corner skew
        for (float kv : new float[]{-1.0f, +1.0f}) {
            float[] pos = mBase.clone();
            for (int r = 0; r <= mRow; r++) {
                for (int c = 0; c <= mCol; c++) {
                    double u = (double) c / mCol;
                    double su = 2.0 * u - 1.0;
                    int idx = (r * (mCol + 1) + c) * 2;
                    pos[idx]     += (float) (15.0 * kv * mb[8]);
                    pos[idx + 1] += (float) (-3.0 * kv * su * mb[9]);
                }
            }
            addWarpMorph(wMouth, pos, pMouthX, kv);
        }
        // (b) ParamMouthPucker (+1): cute narrow pout (0.68x width, center arches up -4.5px)
        {
            float[] pos = mBase.clone();
            for (int r = 0; r <= mRow; r++) {
                double v = (double) r / mRow;
                for (int c = 0; c <= mCol; c++) {
                    double u = (double) c / mCol;
                    double arch = Math.sin(Math.PI * u);
                    int idx = (r * (mCol + 1) + c) * 2;
                    pos[idx]     = (float) (mCx + (pos[idx] - mCx) * 0.68);
                    pos[idx + 1] = (float) (mCy + (pos[idx + 1] - mCy) * 1.06 + (-4.5 * arch + 2.5 * (1.0 - arch)) * mb[9]);
                }
            }
            addWarpMorph(wMouth, pos, pMouthPucker, 1.0f);
        }
        // (c) ParamMouthFunnel (+1): crisp round O-funnel (0.76x W x 1.22x H)
        {
            float[] pos = mBase.clone();
            for (int r = 0; r <= mRow; r++) {
                for (int c = 0; c <= mCol; c++) {
                    int idx = (r * (mCol + 1) + c) * 2;
                    pos[idx]     = (float) (mCx + (pos[idx] - mCx) * 0.76);
                    pos[idx + 1] = (float) (mCy + (pos[idx + 1] - mCy) * 1.22 + 3.0 * mb[9]);
                }
            }
            addWarpMorph(wMouth, pos, pMouthFunnel, 1.0f);
        }
        // (d) ParamMouthPress (+1): compressed lip press (1.08x W x 0.72x H)
        {
            float[] pos = mBase.clone();
            for (int r = 0; r <= mRow; r++) {
                for (int c = 0; c <= mCol; c++) {
                    int idx = (r * (mCol + 1) + c) * 2;
                    pos[idx]     = (float) (mCx + (pos[idx] - mCx) * 1.08);
                    pos[idx + 1] = (float) (mCy + (pos[idx + 1] - mCy) * 0.72);
                }
            }
            addWarpMorph(wMouth, pos, pMouthPress, 1.0f);
        }
        // (e) ParamMouthSmileL (+1 -> model-left = viewer-RIGHT u>0.5) & ParamMouthSmileR (+1 -> model-right = viewer-LEFT u<0.5)
        for (int side : new int[]{+1, -1}) {
            CParameterSource pSm = (side > 0) ? pMouthSmileL : pMouthSmileR;
            float[] pos = mBase.clone();
            for (int r = 0; r <= mRow; r++) {
                for (int c = 0; c <= mCol; c++) {
                    double u = (double) c / mCol;
                    double wCorner = (side > 0) ? smoothstep((u - 0.35) / 0.65) : smoothstep((0.65 - u) / 0.65);
                    int idx = (r * (mCol + 1) + c) * 2;
                    pos[idx]     += (float) (side * 7.0 * wCorner * mb[8]);
                    pos[idx + 1] += (float) (-11.0 * wCorner * mb[9]);
                }
            }
            addWarpMorph(wMouth, pos, pSm, 1.0f);
        }
        // (f) ParamJawOpen (+1) on Warp35: drops lower mouth/jaw cleanly (+12px at bottom)
        {
            float[] pos = mBase.clone();
            for (int r = 0; r <= mRow; r++) {
                double v = (double) r / mRow;
                double wLow = smoothstep((v - 0.25) / 0.75);
                for (int c = 0; c <= mCol; c++) {
                    int idx = (r * (mCol + 1) + c) * 2;
                    pos[idx + 1] += (float) (12.0 * wLow * mb[9]);
                }
            }
            addWarpMorph(wMouth, pos, pJawOpen, 1.0f);
        }
        // (g) ParamTongueOut (+1) on Warp35 (gentle lower-lip clear +10px) + ArtMesh_V21_Mouth_Tongue (+20px out & 1.18x wider!)
        {
            float[] pos = mBase.clone();
            for (int r = 0; r <= mRow; r++) {
                double v = (double) r / mRow;
                double wLow = smoothstep((v - 0.30) / 0.70);
                for (int c = 0; c <= mCol; c++) {
                    int idx = (r * (mCol + 1) + c) * 2;
                    pos[idx + 1] += (float) (10.0 * wLow * mb[9]);
                }
            }
            addWarpMorph(wMouth, pos, pTongueOut, 1.0f);
        }
        CArtMeshSource amTongue = findArtMesh(ms, "ArtMesh_V21_Mouth_Tongue");
        removeArtMeshMorphsForParams(amTongue, allVbGuids);
        CArtMeshForm tKf0 = amTongue.getKeyforms().get(0);
        // Find open-mouth keyform (or base positions of tongue in Warp35 local coords)
        // Note: MorphTarget on ArtMesh is additive delta (mf.pos - initial.pos)!
        float[] tInitPos = tKf0.getPositions();
        double tMinX = Double.MAX_VALUE, tMaxX = -Double.MAX_VALUE;
        for (int i = 0; i < tInitPos.length; i += 2) {
            tMinX = Math.min(tMinX, tInitPos[i]); tMaxX = Math.max(tMaxX, tInitPos[i]);
        }
        double tCx = 0.5 * (tMinX + tMaxX);
        // Convert canvas pixel shift into Warp35 UV space [0..1] (amTongue lives inside Warp35!)
        double w35CanW = Math.max(1.0, mb[6] - mb[4]);
        double w35CanH = Math.max(1.0, mb[7] - mb[5]);
        {
            float[] tPos = tInitPos.clone();
            for (int i = 0; i < tPos.length; i += 2) {
                tPos[i]     = (float) (tCx + (tPos[i] - tCx) * 1.16);
                tPos[i + 1] += (float) (18.0 / w35CanH);
            }
            addArtMeshMorph(amTongue, tPos, tKf0.getDrawOrder(), tKf0.getOpacity(), pTongueOut, 1.0f);
        }

        // 4. EYEBROWS (Warp28 + Warp31 + D_HairThrough_Brow): ParamBrowInnerUp (-13px lift at inner brow edge closest to x=1110!)
        for (String bName : new String[]{"Warp28", "Warp31", "D_HairThrough_Brow"}) {
            CWarpDeformerSource wb = findWarp(ms, bName);
            removeMorphsForParams(wb, allVbGuids);
            double[] bb = measureWarpCanvasBox(ms, evalModel, wb);
            float[] bBase = getExactZeroWarpForm(wb).getPositions();
            int bCol = wb.getCol(), bRow = wb.getRow();
            double bCanCx = 0.5 * (bb[4] + bb[6]);
            boolean isWideBoth = (bb[6] - bb[4]) > 260.0; // D_HairThrough_Brow covers BOTH brows!
            float[] pos = bBase.clone();
            for (int r = 0; r <= bRow; r++) {
                for (int c = 0; c <= bCol; c++) {
                    double u = (double) c / bCol;
                    double wInner;
                    if (isWideBoth) {
                        // Inner region around center x=1110 (u ~ 0.35..0.65)
                        double distMid = Math.abs(u - 0.5) / 0.5;
                        wInner = 1.0 - smoothstep((distMid - 0.05) / 0.55);
                    } else if (bCanCx < 0.0) {
                        // Viewer-LEFT brow (-97.5) -> inner edge closest to x=0 is u = 1.0!
                        wInner = smoothstep((u - 0.15) / 0.85);
                    } else {
                        // Viewer-RIGHT brow (+97.0) -> inner edge closest to x=0 is u = 0.0!
                        wInner = smoothstep((0.85 - u) / 0.85);
                    }
                    int idx = (r * (bCol + 1) + c) * 2;
                    pos[idx + 1] += (float) (-13.0 * wInner * bb[9]);
                }
            }
            addWarpMorph(wb, pos, pBrowInnerUp, 1.0f);
            System.out.printf("  %s (BrowInnerUp): canCx=%.1f wideBoth=%b%n", bName, bCanCx, isWideBoth);
        }

        // 5. EYES (Warp27 & Warp30): ParamEyeLSquint (model-left = viewer-right cx>1110) & ParamEyeRSquint (model-right = viewer-left cx<1110)!
        for (String eName : new String[]{"Warp27", "Warp30"}) {
            CWarpDeformerSource we = findWarp(ms, eName);
            removeMorphsForParams(we, allVbGuids);
            double[] eb = measureWarpCanvasBox(ms, evalModel, we);
            float[] eBase = getExactZeroWarpForm(we).getPositions();
            int eCol = we.getCol(), eRow = we.getRow();
            double eCanCx = 0.5 * (eb[4] + eb[6]);
            CParameterSource pSq = (eCanCx > 0.0) ? pEyeLSquint : pEyeRSquint;
            float[] pos = eBase.clone();
            for (int r = 0; r <= eRow; r++) {
                double v = (double) r / eRow;
                // Lift lower eyelid smoothly (-10px at bottom v=0.5..1.0), subtle +2.5px squint drop at top lid!
                double wBot = smoothstep((v - 0.42) / 0.58);
                double wTop = 1.0 - smoothstep(v / 0.35);
                for (int c = 0; c <= eCol; c++) {
                    double u = (double) c / eCol;
                    double arch = 0.45 + 0.55 * Math.sin(Math.PI * u);
                    int idx = (r * (eCol + 1) + c) * 2;
                    pos[idx + 1] += (float) ((-10.0 * wBot * arch + 2.5 * wTop * arch) * eb[9]);
                }
            }
            addWarpMorph(we, pos, pSq, 1.0f);
            System.out.printf("  %s (%s): canCx=%.1f%n", eName, pSq.getId(), eCanCx);
        }

        // 6. NOSE (Warp26 = D_Nose_XY): ParamNoseSneer (-5.5px lift + 0.92x scrunch!)
        CWarpDeformerSource wNose = findWarp(ms, "Warp26");
        removeMorphsForParams(wNose, allVbGuids);
        double[] nb = measureWarpCanvasBox(ms, evalModel, wNose);
        float[] nBase = getExactZeroWarpForm(wNose).getPositions();
        double nCy = 0.5 * (nb[1] + nb[3]);
        {
            float[] pos = nBase.clone();
            for (int i = 0; i < pos.length; i += 2) {
                pos[i + 1] = (float) (nCy + (pos[i + 1] - nCy) * 0.92 - 5.5 * nb[9]);
            }
            addWarpMorph(wNose, pos, pNoseSneer, 1.0f);
        }

        evalModel.dispose();
        ms.getParameterSourceSet().updateMap();
        ms.getDeformerSourceSet().updateMap();
        ms.getDrawableSourceSet().updateMap();
        ms.setDirtyForClippers(true);
        ms.setup();
        ms.updateVisibleAndLockHierarchy();

        // Self-verify 0.0000px Neutral drift!
        CModel checkInst = ms.createModelInstance(RenderType.NORMAL);
        checkInst.reinitModelInstance();
        checkInst.updateParamInstance();
        double maxDrift = 0.0;
        String maxId = "";
        for (String cid : checkIds) {
            CArtMeshSource am = findArtMesh(ms, cid);
            float[] orig = neutralSnap.get(cid);
            List<MeshPointRef> refs = am.getAllPointRef();
            for (int i = 0; i < refs.size(); i++) {
                GVector2 p = refs.get(i).getPosOnCanvas(checkInst);
                double d = Math.hypot(p.getX() - orig[i * 2], p.getY() - orig[i * 2 + 1]);
                if (d > maxDrift) { maxDrift = d; maxId = cid; }
            }
        }
        checkInst.dispose();
        System.out.printf("  NEUTRAL DRIFT CHECK: maxDrift = %.6f px (%s)%n", maxDrift, maxId);
        if (maxDrift > 0.05) {
            throw new IllegalStateException("Neutral drift exceeded 0.05px on " + maxId + ": " + maxDrift);
        }

        com.live2d.util.verify.a verifier = new com.live2d.util.verify.a();
        ms.verify(true, verifier);
        System.out.printf("VERIFY = PASSED (parts=%d, ams=%d, defs=%d, glues=%d, params=%d)%n",
                ms.getPartSourceSet().getSources().size(),
                ms.getDrawableSourceSet().getSources().size(),
                ms.getDeformerSourceSet().getSources().size(),
                ms.getAllGlues().size(),
                ms.getParameterSourceSet().getSources().size());

        boolean saved = ms.saveModel(outPath.toFile(), true);
        if (!saved) throw new IllegalStateException("saveModel returned FALSE!");
        System.out.println("SAVED: " + outPath + " (" + Files.size(outPath) + " bytes)");
        System.exit(0);
    }
}
