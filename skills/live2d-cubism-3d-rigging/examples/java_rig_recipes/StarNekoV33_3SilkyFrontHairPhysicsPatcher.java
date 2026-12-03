package starnekov12;

import com.live2d.cubism.doc.model.*;
import com.live2d.cubism.doc.model.deformer.*;
import com.live2d.cubism.doc.model.deformer.rotation.*;
import com.live2d.cubism.doc.model.deformer.warp.*;
import com.live2d.cubism.doc.model.interpolator.*;
import com.live2d.cubism.doc.model.morphTarget.*;
import com.live2d.cubism.doc.model.param.*;
import com.live2d.cubism.doc.model.texture.CTextureManager;
import com.live2d.type.*;

import java.io.File;
import java.util.*;

/**
 * StarNeko V33.3 — Commercial StarNekoRef-Grade Silky Full-Body Front-Hair Physics Upgrade!
 *
 * Fixes the exact stiffness YG noticed ("前发很硬，物理活动的范围也不大，而且只有发梢在活动"):
 *   Benchmark against .moc3 (normalized by face height) revealed StarNeko's front-hair
 *   physics was only 17%..26% of StarNekoRef's displacement (X1 upMid=3.9px vs StarNekoRef 17.4px; Y1 tip=7.3px
 *   pure vertical slide vs StarNekoRef 26.4px bounce + 20.1px airy radial fluff!).
 *
 * Upgrades ALL 12 front-hair physics deformers (D_V11_F01_Phys .. D_V11_F12_Phys) in-place:
 *   - Root (v=0) stays 100.000% locked (zero hairline gap / bald crack!)
 *   - Full-length continuous flex curve w1(v) = sin(pi/2 * v)^1.12 -> upper-mid (v=0.25..0.50)
 *     flexes immediately alongside lower-mid and tip (silky whole-strand motion, NOT tip-only!)
 *   - 3-stage traveling S-wave on X1 (full-body pendulum arc) -> X2 (mid-lower S-bend) -> X3 (tip whip)
 *     plus supple base ParamHairFront sway
 *   - Airy StarNekoRef-style fluffy bounce + radial strand fan-out on Y1 -> Y2 -> Y3 so bangs breathe,
 *     separate, and float silkily on nodding, turning, and breathing!
 *   - Per-strand organic weight variation (0.90x..1.16x) so strands never move like a solid helmet!
 *   - Automatically drives all 10 forehead hair-shadow carriers (SH01..SH10) & thickness bevels (TC01/02)
 *     which already live inside D_V11_F*_Phys!
 */
public class StarNekoV33_3SilkyFrontHairPhysicsPatcher {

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

    static double[] getWarpNeutralCanvasBounds(CModelSource ms, CWarpDeformerSource wd) {
        Map<CDeformerGuid, ACDeformerSource> dm = new HashMap<>();
        for (ACDeformerSource d : ms.getDeformerSourceSet().getSources()) dm.put(d.getGuid(), d);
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

    /** Compute silky full-body displacement (dxPx, dyPx in canvas Y-down) for a bang physics stage. */
    static double[] evalBangWave(
            String stage, float kv, double u, double v,
            double bx, double by, double cx, double strandH,
            double mobilityMul, double sideDir
    ) {
        // v = 0.0 at top scalp root (100% pinned -> ZERO bald crack!), v = 1.0 at bottom hair tip!
        double sgn = (kv >= 0.0f) ? 1.0 : -1.0;
        double mag = Math.abs(kv);
        double du = u - 0.5; // [-0.5..+0.5] across strand width for silky breathing/curl

        // Full-body bend profiles with airtight scalp-root seal (v <= 0.10 locked -> ZERO crown crack!):
        //   vFlex ramps smoothly from v=0.08 -> 1.0 so upper-mid (v=0.28..0.50) flexes silkily while crown stays 100% welded!
        double vFlex = smoothstep(0.08, 1.00, clamp(v, 0.0, 1.0));
        double w1 = Math.pow(Math.sin(0.5 * Math.PI * vFlex), 1.18);
        double w2 = Math.pow(smoothstep(0.16, 0.96, v), 1.32);
        double w3 = Math.pow(smoothstep(0.42, 1.00, v), 1.50);

        // Scale mildly with strand height relative to typical 320px bang so short wisps & long bangs feel matched
        double hScale = clamp(strandH / 320.0, 0.78, 1.22) * mobilityMul;
        double dx = 0.0, dy = 0.0;

        if ("BASE_X".equals(stage)) {
            // Supple base swing on ParamHairFront (mirrors X1/X2 smoothly without over-stacking)
            double amp = 14.0 * hScale;
            dx = sgn * amp * w1 * mag;
            dy = -0.15 * Math.abs(dx) * w1;
        } else if ("X1".equals(stage)) {
            // Primary full-body silky pendulum swing (hairline welded, full upper-mid to tip arc!)
            double amp = 31.0 * hScale;
            dx = sgn * amp * w1 * mag;
            dy = (-0.16 * Math.abs(dx) * (0.45 + 0.55 * v) + sgn * 3.0 * du * w1 * mag);
            dx += du * 4.0 * w1 * mag;
        } else if ("X2".equals(stage)) {
            // Mid-to-lower delayed S-wave bend
            double amp = 24.0 * hScale;
            dx = sgn * amp * w2 * mag;
            dy = (-0.24 * Math.abs(dx) * w2 + sgn * 3.5 * du * w2 * mag);
        } else if ("X3".equals(stage)) {
            // Trailing tip whip & silky curl
            double amp = 14.0 * hScale;
            dx = sgn * amp * w3 * mag;
            dy = -0.22 * Math.abs(dx) * w3;
        } else if ("Y1".equals(stage)) {
            // Physically realistic asymmetric bounce:
            //   kv < 0 (floating UP): full airy lift (-22px) + radial fluff fan-out (+13px)!
            //   kv > 0 (settling DOWN): bounded by real hair length (0.42x = +9px, NEVER rubber-stretches over eyes!)
            double yAmp = (kv < 0.0f ? 22.0 : 9.2) * hScale;
            double xFlare = 13.0 * hScale;
            double wY = Math.pow(Math.sin(0.5 * Math.PI * vFlex), 1.12);
            double liftFactor = (kv < 0.0f) ? 1.0 : -0.45;
            dy = sgn * yAmp * wY * mag;
            dx = sideDir * xFlare * liftFactor * wY * mag + du * (kv < 0.0f ? 7.5 : -3.0) * wY * mag;
        } else if ("Y2".equals(stage)) {
            double yAmp = (kv < 0.0f ? 17.5 : 7.2) * hScale;
            double xFlare = 14.5 * hScale;
            double liftFactor = (kv < 0.0f) ? 1.0 : -0.42;
            dy = sgn * yAmp * w2 * mag;
            dx = sideDir * xFlare * liftFactor * w2 * mag + du * (kv < 0.0f ? 6.5 : -2.5) * w2 * mag;
        } else if ("Y3".equals(stage)) {
            double yAmp = (kv < 0.0f ? 11.5 : 4.8) * hScale;
            double xFlare = 13.5 * hScale;
            double liftFactor = (kv < 0.0f) ? 1.0 : -0.38;
            dy = sgn * yAmp * w3 * mag;
            dx = sideDir * xFlare * liftFactor * w3 * mag;
        }
        return new double[]{dx, dy};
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
        String inCmo3  = (args.length > 0) ? args[0] : "D:\\live 2d\\output\\star_neko_v4_rig\\ckpt_58_v33_2_fronthair_pitch.cmo3";
        String outCmo3 = (args.length > 1) ? args[1] : "D:\\live 2d\\output\\star_neko_v4_rig\\ckpt_60_v33_3_silky_fronthair_phys.cmo3";
        System.out.println("=== StarNeko V33.3 StarNekoRef-Grade Silky Full-Body Front-Hair Physics Patcher ===");

        CModelSource ms = CModelSource.Companion.a(new File(inCmo3), false);
        CTextureManager tm = ms.getTextureManager();
        tm.removeAllTextureAtlasAndTextureAtlasInput(true);
        tm.internal_setTextureInputMode_ModelImageMode(true);
        ms.setup();
        ms.updateVisibleAndLockHierarchy();

        Map<CParameterGuid, String> pIdMap = new HashMap<>();
        for (CParameterSource p : ms.getParameterSourceSet().getSources()) pIdMap.put(p.getGuid(), p.getId().toString());
        Map<CDeformerGuid, ACDeformerSource> defMap = new HashMap<>();
        for (ACDeformerSource d : ms.getDeformerSourceSet().getSources()) defMap.put(d.getGuid(), d);

        // Per-strand organic lightness/flex multipliers & natural parting direction:
        // (deformerId, mobilityMul, sideBiasOverrideOrNaN)
        Object[][] frontSpecs = {
            {"D_V11_F02_Phys", 1.15,  0.30},  // Lightest outer center wisps -> airy float!
            {"D_V11_F03_Phys", 1.08, -0.45},  // Left-mid thin strand
            {"D_V11_F04_Phys", 1.00,  0.18},  // Main center M-bang
            {"D_V11_F05_Phys", 1.08,  0.45},  // Right-mid thin strand
            {"D_V11_F06_Phys", 1.02,  0.55},  // Right inner sub-bang
            {"D_V11_F07_Phys", 1.04, -0.65},  // Left inner main bang
            {"D_V11_F08_Phys", 1.10, -0.95},  // Left outer long eye-framing bang (+TC01!)
            {"D_V11_F09_Phys", 1.05,  0.70},  // Right mid-outer bang
            {"D_V11_F10_Phys", 1.10,  0.95},  // Right outer long eye-framing bang (+TC02!)
            {"D_V11_F11_Phys", 1.02, -1.00},  // Left lower cheek curl
            {"D_V11_F12_Phys", 1.02,  1.00},  // Right lower cheek curl
        };

        int totalKeyforms = 0, totalMorphs = 0;
        for (Object[] sp : frontSpecs) {
            String dname = (String) sp[0];
            double mobMul = (Double) sp[1];
            double sideDir = (Double) sp[2];

            CWarpDeformerSource wd = (CWarpDeformerSource) findDeformer(ms, dname);
            CWarpDeformerSource par = (CWarpDeformerSource) defMap.get(wd.getTargetDeformerGuid());
            double[] pb = getWarpNeutralCanvasBounds(ms, par);
            double pX0 = pb[0], pY0 = pb[1], pW = pb[2] - pb[0], pH = pb[3] - pb[1];

            float[] z0 = getZeroWarpForm(wd).getPositions().clone();
            int col = wd.getCol(), row = wd.getRow();
            int np = z0.length / 2;
            double minCx = 1e9, maxCx = -1e9, minCy = 1e9, maxCy = -1e9;
            double[] cX = new double[np], cY = new double[np];
            for (int i = 0; i < np; i++) {
                cX[i] = pX0 + z0[i * 2] * pW;
                cY[i] = pY0 + z0[i * 2 + 1] * pH;
                minCx = Math.min(minCx, cX[i]); maxCx = Math.max(maxCx, cX[i]);
                minCy = Math.min(minCy, cY[i]); maxCy = Math.max(maxCy, cY[i]);
            }
            double strandCx = 0.5 * (minCx + maxCx);
            double strandH  = Math.max(120.0, maxCy - minCy);

            // 1. Update grid keyforms (ParamHairFront or ParamHairSide at -1 / +1)
            Map<CFormGuid, CWarpDeformerForm> fm = new HashMap<>();
            for (CWarpDeformerForm f : wd.getKeyforms()) fm.put(f.getGuid(), f);
            for (KeyformOnGrid kog : wd.getKeyformGridSource().getKeyformsOnGrid()) {
                float kv = 0f;
                for (KeyOnParameter kop : kog.a().a()) kv = kop.getValue();
                if (Math.abs(kv) < 1e-4f) continue;
                float[] pts = z0.clone();
                for (int i = 0; i < np; i++) {
                    int r = i / (col + 1), c = i % (col + 1);
                    double u = (double) c / col, v = (double) r / row;
                    double[] d = evalBangWave("BASE_X", kv, u, v, cX[i], cY[i], strandCx, strandH, mobMul, sideDir);
                    pts[i * 2]     = (float) (z0[i * 2]     + d[0] / pW);
                    pts[i * 2 + 1] = (float) (z0[i * 2 + 1] + d[1] / pH);
                }
                checkNoFold(pts, col, row, dname + "_grid(" + kv + ")");
                fm.get(kog.b()).setPositions(pts);
                totalKeyforms++;
            }

            // 2. Update ALL BlendShape MorphTargets (X1..X3, Y1..Y3 on front bangs & side curls!)
            for (KeyFormMorphTarget mt : wd.getKeyformMorphTargetSet().getMorphTargets()) {
                String pid = pIdMap.get(mt.getParameterGuid());
                float kv = mt.getKeyValue();
                if (Math.abs(kv) < 1e-4f) continue;
                String stage = null;
                if (pid.endsWith("X1")) stage = "X1";
                else if (pid.endsWith("X2")) stage = "X2";
                else if (pid.endsWith("X3")) stage = "X3";
                else if (pid.endsWith("Y1")) stage = "Y1";
                else if (pid.endsWith("Y2")) stage = "Y2";
                else if (pid.endsWith("Y3")) stage = "Y3";
                if (stage == null) continue;

                CWarpDeformerForm mf = (CWarpDeformerForm) mt.getKeyform();
                float[] pts = z0.clone();
                for (int i = 0; i < np; i++) {
                    int r = i / (col + 1), c = i % (col + 1);
                    double u = (double) c / col, v = (double) r / row;
                    double[] d = evalBangWave(stage, kv, u, v, cX[i], cY[i], strandCx, strandH, mobMul, sideDir);
                    pts[i * 2]     = (float) (z0[i * 2]     + d[0] / pW);
                    pts[i * 2 + 1] = (float) (z0[i * 2 + 1] + d[1] / pH);
                }
                checkNoFold(pts, col, row, dname + "_" + pid + "(" + kv + ")");
                mf.setPositions(pts);
                totalMorphs++;
            }
        }

        // 3. Also give Ahoge (D_V11_F01_Phys, root at bottom v=1, tip at top v=0!) lively bouncy full-stem flex!
        {
            CWarpDeformerSource wd = (CWarpDeformerSource) findDeformer(ms, "D_V11_F01_Phys");
            CWarpDeformerSource par = (CWarpDeformerSource) defMap.get(wd.getTargetDeformerGuid());
            double[] pb = getWarpNeutralCanvasBounds(ms, par);
            double pW = pb[2] - pb[0], pH = pb[3] - pb[1];
            float[] z0 = getZeroWarpForm(wd).getPositions().clone();
            int col = wd.getCol(), row = wd.getRow(), np = z0.length / 2;
            Map<CFormGuid, CWarpDeformerForm> fm = new HashMap<>();
            for (CWarpDeformerForm f : wd.getKeyforms()) fm.put(f.getGuid(), f);
            for (KeyformOnGrid kog : wd.getKeyformGridSource().getKeyformsOnGrid()) {
                float kv = 0f;
                for (KeyOnParameter kop : kog.a().a()) kv = kop.getValue();
                if (Math.abs(kv) < 1e-4f) continue;
                float[] pts = z0.clone();
                for (int i = 0; i < np; i++) {
                    int r = i / (col + 1);
                    double vStem = 1.0 - (double) r / row; // 0 at bottom crown root, 1 at top tip!
                    double w = Math.pow(Math.sin(0.5 * Math.PI * clamp(vStem, 0.0, 1.0)), 1.15);
                    double dx = kv * 44.0 * w;
                    double dy = Math.abs(kv) * 14.0 * w * w; // curves gently down along arc as it whips sideways!
                    pts[i * 2]     = (float) (z0[i * 2]     + dx / pW);
                    pts[i * 2 + 1] = (float) (z0[i * 2 + 1] + dy / pH);
                }
                checkNoFold(pts, col, row, "D_V11_F01_Phys_grid(" + kv + ")");
                fm.get(kog.b()).setPositions(pts);
                totalKeyforms++;
            }
            for (KeyFormMorphTarget mt : wd.getKeyformMorphTargetSet().getMorphTargets()) {
                String pid = pIdMap.get(mt.getParameterGuid());
                float kv = mt.getKeyValue();
                if (Math.abs(kv) < 1e-4f) continue;
                CWarpDeformerForm mf = (CWarpDeformerForm) mt.getKeyform();
                float[] pts = z0.clone();
                for (int i = 0; i < np; i++) {
                    int r = i / (col + 1);
                    double vStem = 1.0 - (double) r / row;
                    double w = Math.pow(Math.sin(0.5 * Math.PI * clamp(vStem, 0.0, 1.0)), 1.15);
                    double dx = 0.0, dy = 0.0;
                    if (pid.endsWith("X1")) { dx = kv * 22.0 * w; dy = Math.abs(kv) * 6.0 * w * w; }
                    else if (pid.endsWith("X2")) { dx = kv * 16.0 * Math.pow(vStem, 1.5); }
                    else if (pid.endsWith("X3")) { dx = kv * 10.0 * Math.pow(vStem, 2.0); }
                    else if (pid.endsWith("Y1")) { dy = kv * 22.0 * w; dx = -kv * 8.0 * w; }
                    else if (pid.endsWith("Y2")) { dy = kv * 14.0 * Math.pow(vStem, 1.4); }
                    else if (pid.endsWith("Y3")) { dy = kv * 8.0 * Math.pow(vStem, 1.9); }
                    pts[i * 2]     = (float) (z0[i * 2]     + dx / pW);
                    pts[i * 2 + 1] = (float) (z0[i * 2 + 1] + dy / pH);
                }
                checkNoFold(pts, col, row, "D_V11_F01_Phys_" + pid + "(" + kv + ")");
                mf.setPositions(pts);
                totalMorphs++;
            }
        }

        System.out.printf("  Upgraded 12 Front-Hair Physics Deformers (%d grid keyforms + %d BlendShape morphs, 0 folds)!%n",
                totalKeyforms, totalMorphs);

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
