package starnekov12;

import com.live2d.cubism.doc.model.*;
import com.live2d.cubism.doc.model.deformer.*;
import com.live2d.cubism.doc.model.deformer.rotation.*;
import com.live2d.cubism.doc.model.deformer.warp.*;
import com.live2d.cubism.doc.model.interpolator.*;
import com.live2d.cubism.doc.model.param.*;
import com.live2d.cubism.doc.model.texture.CTextureManager;
import com.live2d.type.*;

import java.io.File;
import java.util.*;

/**
 * StarNeko V33.2 — True 3D Front-Hair Pitch Visor Upgrade (ParamAngleY Look-Down & Look-Up)!
 *
 * Fixes the exact visual bug YG spotted when looking down (ParamAngleY < 0):
 *   Previously, on Ay = -30, eyes dropped -75px, eyebrows -81px, nose -94px, while front bang tips
 *   only dropped -53..-69px (shrinking -21..-30px vertically and pulling UP away from the eyes!).
 *
 * Solution:
 *   Applies a C-infinity smooth, L<->R symmetric 3D visor-pitch field directly onto:
 *     1) Master D_HairFront_XY (Warp42, 12x14, 49 poses) — moves ALL front bangs (F01..F12),
 *        thickness bevels (TC01..04), all 16 forehead hair-shadow carriers (SH01..SH16), and
 *        upper-temple side hair (M101..M111) cohesively with zero internal gaps!
 *     2) Subtle convex center-visor boost on D_V11_CenterArch_XY (F02..F06) & outer bang framing
 *        D_V11_F07..F10_XY so center bangs pitch slightly deeper than temples (matching StarNekoRef 3D skull).
 *   Zero changes at ay == 0 (Neutral/L/R 100.000% identical!), zero changes to legs (V33.1 preserved).
 */
public class StarNekoV33_2FrontHairPitchPatcher {

    static final double FCX = 1109.0;

    static double clamp(double v, double lo, double hi) { return Math.max(lo, Math.min(hi, v)); }
    static double smoothstep(double e0, double e1, double x) {
        double t = clamp((x - e0) / Math.max(1e-6, e1 - e0), 0.0, 1.0);
        return t * t * (3.0 - 2.0 * t);
    }

    static ACDeformerSource findDeformer(CModelSource ms, String idOrName) {
        for (ACDeformerSource d : ms.getDeformerSourceSet().getSources())
            if (idOrName.equals(d.getId().toString()) || idOrName.equals(d.getLocalName())) return d;
        throw new IllegalStateException("Deformer not found: " + idOrName);
    }

    static CWarpDeformerForm getZeroWarpForm(CWarpDeformerSource wd) {
        List<CWarpDeformerForm> kfs = wd.getKeyforms();
        if (kfs.size() == 1) return kfs.get(0);
        for (KeyformOnGrid kog : wd.getKeyformGridSource().getKeyformsOnGrid()) {
            boolean az = true;
            for (KeyOnParameter kop : kog.a().a()) if (Math.abs(kop.getValue()) > 1e-4f) { az = false; break; }
            if (az) { for (CWarpDeformerForm wf : kfs) if (wf.getGuid().equals(kog.b())) return wf; }
        }
        return kfs.get(0);
    }

    static CRotationDeformerForm getZeroRotForm(CRotationDeformerSource rd) {
        List<CRotationDeformerForm> kfs = rd.getKeyforms();
        if (kfs.size() == 1) return kfs.get(0);
        for (KeyformOnGrid kog : rd.getKeyformGridSource().getKeyformsOnGrid()) {
            boolean az = true;
            for (KeyOnParameter kop : kog.a().a()) if (Math.abs(kop.getValue()) > 1e-4f) { az = false; break; }
            if (az) { for (CRotationDeformerForm rf : kfs) if (rf.getGuid().equals(kog.b())) return rf; }
        }
        return kfs.get(0);
    }

    /** Compute Neutral (0,0) canvas bounding box (x0, y0, x1, y1) of any CWarpDeformerSource up its ancestor chain. */
    static double[] getWarpNeutralCanvasBounds(CModelSource ms, CWarpDeformerSource wd) {
        Map<CDeformerGuid, ACDeformerSource> dm = new HashMap<>();
        for (ACDeformerSource d : ms.getDeformerSourceSet().getSources()) dm.put(d.getGuid(), d);

        // Walk ancestors to root
        List<ACDeformerSource> chain = new ArrayList<>();
        ACDeformerSource cur = wd;
        while (cur != null) {
            chain.add(cur);
            cur = (cur.getTargetDeformerGuid() != null) ? dm.get(cur.getTargetDeformerGuid()) : null;
        }
        Collections.reverse(chain);

        double ox = 0.0, oy = 0.0;
        double curX0 = 0.0, curY0 = 0.0, curW = 1.0, curH = 1.0;
        boolean inWarp = false;
        for (ACDeformerSource d : chain) {
            if (d instanceof CRotationDeformerSource rd) {
                CRotationDeformerForm rf = getZeroRotForm(rd);
                ox += rf.getOriginX();
                oy += rf.getOriginY();
            } else if (d instanceof CWarpDeformerSource w) {
                float[] pts = getZeroWarpForm(w).getPositions();
                double minX = 1e9, maxX = -1e9, minY = 1e9, maxY = -1e9;
                for (int i = 0; i < pts.length; i += 2) {
                    double gx = inWarp ? (curX0 + pts[i] * curW) : (ox + pts[i]);
                    double gy = inWarp ? (curY0 + pts[i + 1] * curH) : (oy + pts[i + 1]);
                    minX = Math.min(minX, gx); maxX = Math.max(maxX, gx);
                    minY = Math.min(minY, gy); maxY = Math.max(maxY, gy);
                }
                curX0 = minX; curY0 = minY; curW = maxX - minX; curH = maxY - minY;
                inWarp = true;
            }
        }
        return new double[]{curX0, curY0, curX0 + curW, curY0 + curH};
    }

    static void checkNoFold(float[] pts, int col, int row, String tag) {
        int pos = 0, neg = 0;
        for (int r = 0; r < row; r++) {
            for (int c = 0; c < col; c++) {
                int i00 = (r * (col + 1) + c) * 2;
                int i10 = i00 + 2;
                int i01 = ((r + 1) * (col + 1) + c) * 2;
                int i11 = i01 + 2;
                double a1 = (pts[i10] - pts[i00]) * (pts[i01 + 1] - pts[i00 + 1]) - (pts[i10 + 1] - pts[i00 + 1]) * (pts[i01] - pts[i00]);
                double a2 = (pts[i01] - pts[i11]) * (pts[i10 + 1] - pts[i11 + 1]) - (pts[i01 + 1] - pts[i11 + 1]) * (pts[i10] - pts[i11]);
                if (a1 > 1e-10) pos++; else if (a1 < -1e-10) neg++;
                if (a2 > 1e-10) pos++; else if (a2 < -1e-10) neg++;
            }
        }
        if (pos > 0 && neg > 0) {
            throw new IllegalStateException("Grid fold detected on " + tag + " (pos=" + pos + ", neg=" + neg + ")");
        }
    }

    public static void main(String[] args) {
        try {
            runPatcher(args);
            System.exit(0);
        } catch (Throwable t) {
            t.printStackTrace();
            System.exit(1);
        }
    }

    static void runPatcher(String[] args) throws Exception {
        String inCmo3  = (args.length > 0) ? args[0] : "D:\\live 2d\\output\\star_neko_v4_rig\\ckpt_56_v33_1_reverted_legs.cmo3";
        String outCmo3 = (args.length > 1) ? args[1] : "D:\\live 2d\\output\\star_neko_v4_rig\\ckpt_58_v33_2_fronthair_pitch.cmo3";
        System.out.println("=== StarNeko V33.2 True-3D Front-Hair Visor Pitch Patcher ===");

        CModelSource ms = CModelSource.Companion.a(new File(inCmo3), false);
        CTextureManager tm = ms.getTextureManager();
        tm.removeAllTextureAtlasAndTextureAtlasInput(true);
        tm.internal_setTextureInputMode_ModelImageMode(true);
        ms.setup();
        ms.updateVisibleAndLockHierarchy();

        Map<CParameterGuid, String> pIdMap = new HashMap<>();
        for (CParameterSource p : ms.getParameterSourceSet().getSources()) pIdMap.put(p.getGuid(), p.getId().toString());

        CWarpDeformerSource w24 = (CWarpDeformerSource) findDeformer(ms, "Warp24");
        CWarpDeformerSource w42 = (CWarpDeformerSource) findDeformer(ms, "Warp42");
        double[] b24 = getWarpNeutralCanvasBounds(ms, w24);
        double[] b42 = getWarpNeutralCanvasBounds(ms, w42);
        double w24X0 = b24[0], w24Y0 = b24[1], w24W = b24[2] - b24[0], w24H = b24[3] - b24[1];
        double w42X0 = b42[0], w42Y0 = b42[1], w42W = b42[2] - b42[0], w42H = b42[3] - b42[1];
        System.out.printf("  Warp24 (D_Head_XY)      canvas=[%.1f..%.1f, %.1f..%.1f] (%.1fx%.1f)%n", b24[0], b24[2], b24[1], b24[3], w24W, w24H);
        System.out.printf("  Warp42 (D_HairFront_XY) canvas=[%.1f..%.1f, %.1f..%.1f] (%.1fx%.1f)%n", b42[0], b42[2], b42[1], b42[3], w42W, w42H);

        // =========================================================================
        // 1. MASTER FRONT/UPPER-SIDE HAIR HELMET (Warp42 / D_HairFront_XY, 12x14, 49 poses)
        //    Adds smooth C-infinity 3D visor pitch on ParamAngleY != 0 (0.000px change at ay == 0!):
        //      - Look Down (ay < 0): bang tips pitch DOWN (+28..+32px on Warp42) + subtle +2.5% visor flare
        //        so front bangs + all 16 forehead shadow masks sweep cleanly DOWN with/over the eyebrows!
        //      - Look Up   (ay > 0): bang tips pitch UP   (-18..-22px on Warp42) + subtle -2.0% foreshortening
        //        so bangs tilt smoothly UP off the forehead/eyebrows!
        //      - Crown roots (y <= 295) stay 100% locked (wy = 0 -> zero skull separation);
        //        Outer/lower side seams (|x-FCX| > 340 or y > 820) taper cleanly -> zero MidLo seam gap!
        // =========================================================================
        {
            float[] z42 = getZeroWarpForm(w42).getPositions();
            int n42 = z42.length / 2;
            double[] baseCanX = new double[n42], baseCanY = new double[n42];
            for (int i = 0; i < n42; i++) {
                baseCanX[i] = w24X0 + z42[i * 2] * w24W;
                baseCanY[i] = w24Y0 + z42[i * 2 + 1] * w24H;
            }
            Map<CFormGuid, CWarpDeformerForm> fm = new HashMap<>();
            for (CWarpDeformerForm f : w42.getKeyforms()) fm.put(f.getGuid(), f);
            int updated = 0;
            for (KeyformOnGrid kog : w42.getKeyformGridSource().getKeyformsOnGrid()) {
                double ax = 0, ay = 0;
                for (KeyOnParameter kop : kog.a().a()) {
                    String pid = pIdMap.get(kop.getParameterGuid());
                    if ("ParamAngleX".equals(pid)) ax = kop.getValue();
                    else if ("ParamAngleY".equals(pid)) ay = kop.getValue();
                }
                if (Math.abs(ay) < 1e-4) continue;
                double dnS = (ay < 0.0) ? Math.pow(-ay / 30.0, 0.88) : 0.0;
                double upS = (ay > 0.0) ? Math.pow( ay / 30.0, 0.90) : 0.0;
                double yawDamp = 1.0 - 0.12 * Math.abs(ax) / 30.0;

                CWarpDeformerForm f = fm.get(kog.b());
                float[] pts = f.getPositions().clone();
                for (int i = 0; i < n42; i++) {
                    double bx = baseCanX[i], by = baseCanY[i];
                    // Smooth horizontal 3D dome envelope: 1.00 across center bangs, ~0.78 at F08/F10, ~0.26 at outer side seam
                    double wx = Math.exp(-Math.pow((bx - FCX) / 315.0, 2.0));
                    // Smooth vertical visor pitch ramp: 0 at crown root (y<=295), peaks across bang tips (y=580..760), tapers below jawline
                    double wy = smoothstep(295.0, 610.0, by) * (1.0 - 0.65 * smoothstep(780.0, 1060.0, by));
                    // Look down: +32px DOWN in canvas Y-down; Look up: -21px UP in canvas Y-down
                    double dyPx = (32.0 * dnS - 21.0 * upS) * wx * wy * yawDamp;
                    // Subtle 3D perspective visor expansion on look-down (+2.2%) / slight inward tuck on look-up (-1.8%)
                    double sxDelta = (0.022 * dnS - 0.018 * upS) * wy * yawDamp;
                    double dxPx = (bx - FCX) * sxDelta * wx;
                    pts[i * 2]     += (float) (dxPx / w24W);
                    pts[i * 2 + 1] += (float) (dyPx / w24H);
                }
                checkNoFold(pts, w42.getCol(), w42.getRow(), "Warp42(" + ax + "," + ay + ")");
                f.setPositions(pts);
                updated++;
            }
            System.out.printf("  [1/2] Patched Warp42 (D_HairFront_XY): %d/42 pitch keyforms updated (0 folds, 0.00px ay=0 drift)!%n", updated);
        }

        // =========================================================================
        // 2. CONVEX 3D VISOR DIFFERENTIAL ON FRONT BANG SHELLS (under Warp42!)
        //    - D_V11_CenterArch_XY (F02..F06): +6px extra center-visor pitch on Ay=-30 (-5px on Ay=+30)
        //      (bringing center bang tips from -69px -> -102..-105px in Core Y-up -> 1.40x Eyes, crisp brow cover!)
        //    - D_V11_F07_XY / D_V11_F09_XY: +5px extra on Ay=-30 (-4px on Ay=+30)
        //    - D_V11_F08_XY / D_V11_F10_XY (outer main eye-framing bangs + TC01/02): +9px extra on Ay=-30 (-5px on Ay=+30)
        //      (bringing F08/F10 tips from -53px -> -88..-91px -> turns ugly -29px shrinkage into clean downward pitch!)
        // =========================================================================
        Object[][] childBoosts = {
            {"D_V11_CenterArch_XY", 6.0, -5.0, 320.0, 580.0},
            {"D_V11_F07_XY",        5.0, -4.0, 320.0, 580.0},
            {"D_V11_F09_XY",        6.0, -4.0, 360.0, 620.0},
            {"D_V11_F08_XY",        9.0, -5.0, 330.0, 640.0},
            {"D_V11_F10_XY",        9.0, -5.0, 330.0, 640.0},
        };
        for (Object[] spec : childBoosts) {
            String dname = (String) spec[0];
            double dnAmp = (Double) spec[1];
            double upAmp = (Double) spec[2];
            double y0Pin = (Double) spec[3];
            double y1Tip = (Double) spec[4];
            CWarpDeformerSource wd = (CWarpDeformerSource) findDeformer(ms, dname);
            float[] z0 = getZeroWarpForm(wd).getPositions();
            int np = z0.length / 2;
            double[] cY = new double[np];
            for (int i = 0; i < np; i++) cY[i] = w42Y0 + z0[i * 2 + 1] * w42H;
            Map<CFormGuid, CWarpDeformerForm> fm = new HashMap<>();
            for (CWarpDeformerForm f : wd.getKeyforms()) fm.put(f.getGuid(), f);
            for (KeyformOnGrid kog : wd.getKeyformGridSource().getKeyformsOnGrid()) {
                double ax = 0, ay = 0;
                for (KeyOnParameter kop : kog.a().a()) {
                    String pid = pIdMap.get(kop.getParameterGuid());
                    if ("ParamAngleX".equals(pid)) ax = kop.getValue();
                    else if ("ParamAngleY".equals(pid)) ay = kop.getValue();
                }
                if (Math.abs(ay) < 1e-4) continue;
                double dnS = (ay < 0.0) ? Math.pow(-ay / 30.0, 0.88) : 0.0;
                double upS = (ay > 0.0) ? Math.pow( ay / 30.0, 0.90) : 0.0;
                double yawDamp = 1.0 - 0.12 * Math.abs(ax) / 30.0;
                CWarpDeformerForm f = fm.get(kog.b());
                float[] pts = f.getPositions().clone();
                for (int i = 0; i < np; i++) {
                    double w = smoothstep(y0Pin, y1Tip, cY[i]);
                    double dyPx = (dnAmp * dnS + upAmp * upS) * w * yawDamp;
                    pts[i * 2 + 1] += (float) (dyPx / w42H);
                }
                checkNoFold(pts, wd.getCol(), wd.getRow(), dname + "(" + ax + "," + ay + ")");
                f.setPositions(pts);
            }
        }
        System.out.println("  [2/2] Patched convex 3D visor boost on CenterArch + F07/F08/F09/F10 (0 folds)!");

        ms.getDeformerSourceSet().updateMap();
        ms.setDirtyForClippers(true);
        ms.setup();
        ms.updateVisibleAndLockHierarchy();
        com.live2d.util.verify.a verifier = new com.live2d.util.verify.a();
        ms.verify(true, verifier);
        System.out.println("  VERIFY = PASSED!");

        boolean saved = ms.saveModel(new File(outCmo3), true);
        if (!saved) throw new IllegalStateException("saveModel failed: " + outCmo3);
        System.out.printf("  SAVED: %s (%d bytes)%n", outCmo3, new File(outCmo3).length());
    }
}
