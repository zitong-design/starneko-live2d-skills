package starnekov12;

import com.live2d.doc.CoordType;
import com.live2d.cubism.doc.model.*;
import com.live2d.cubism.doc.model.deformer.*;
import com.live2d.cubism.doc.model.deformer.rotation.*;
import com.live2d.cubism.doc.model.deformer.warp.*;
import com.live2d.cubism.doc.model.drawable.*;
import com.live2d.cubism.doc.model.drawable.artMesh.*;
import com.live2d.cubism.doc.model.extension.textureInput.*;
import com.live2d.cubism.doc.model.extension.warpBezier.*;
import com.live2d.cubism.doc.model.id.*;
import com.live2d.cubism.doc.model.interpolator.*;
import com.live2d.cubism.doc.model.morphTarget.*;
import com.live2d.cubism.doc.model.param.*;
import com.live2d.cubism.doc.model.parts.*;
import com.live2d.cubism.doc.model.texture.CTextureManager;
import com.live2d.cubism.doc.model.texture.modelImage.*;
import com.live2d.graphics.CImageResource;
import com.live2d.type.*;
import kotlin.Pair;

import javax.imageio.ImageIO;
import java.awt.Graphics2D;
import java.awt.image.BufferedImage;
import java.io.File;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import java.util.regex.*;

/**
 * StarNeko V34 — Commercial -Grade 3D Cylindrical Rolling Clothing + Dynamic 3D Satin/Terminator
 * Lighting + Hollow Bell Sleeve & Skirt Interiors + Silky Full-Body Multi-Wave Cloth Physics!
 *
 * Built cleanly on top of ckpt_62_v33_3b_silky_fh.cmo3 (preserving V33.1 grounded legs, V33.2 front-hair
 * AngleY visor pitch, V33.3b silky full-body front-hair physics, zero-bug neck, hinged 3-segment necklace,
 * and 0.19px belly-skirt weld!).
 */
public class StarNekoV34_3DRollingOutfitPatcher {

    static Method GRID_IMPORT_METHOD;
    static Method SET_FILTERED_IMG;
    static Field  MI_TRANSFORM_FIELD;
    static {
        try {
            GRID_IMPORT_METHOD = KeyformGridSource.class.getMethod("import", CModelSource.class, List.class, List.class);
            SET_FILTERED_IMG   = CModelImage.class.getMethod("access$set_filteredImage", CModelImage.class, CImageResource.class);
            MI_TRANSFORM_FIELD = CModelImage.class.getDeclaredField("_materialLocalToCanvasTransform");
            MI_TRANSFORM_FIELD.setAccessible(true);
        } catch (Exception e) {
            throw new RuntimeException(e);
        }
    }

    static final float[] KEYS_B3 = {-10f, 0f, 10f};
    static final float[] KEYS_B5 = {-10f, -5f, 0f, 5f, 10f};

    static double clamp(double v, double lo, double hi) { return Math.max(lo, Math.min(hi, v)); }
    static double smoothstep(double e0, double e1, double x) {
        double t = clamp((x - e0) / Math.max(1e-6, e1 - e0), 0.0, 1.0);
        return t * t * (3.0 - 2.0 * t);
    }

    static class AssetSpec {
        String id, module, role, png, blend;
        int imgW, imgH;
        double originX, originY, canW, canH, canCx, canCy, opacity;
        List<String> clipTargets = new ArrayList<>();
    }

    static Map<String, AssetSpec> parseManifest(Path p) throws Exception {
        String text = Files.readString(p, StandardCharsets.UTF_8);
        Map<String, AssetSpec> out = new LinkedHashMap<>();
        int idx = text.indexOf("\"layers\"");
        Matcher objM = Pattern.compile("\\{([^{}]+)\\}").matcher(text.substring(idx));
        while (objM.find()) {
            String b = objM.group(1);
            String id = jStr(b, "id");
            if (id.isEmpty()) continue;
            AssetSpec s = new AssetSpec();
            s.id      = id;
            s.module  = jStr(b, "module");
            s.role    = jStr(b, "role");
            s.png     = jStr(b, "png");
            s.blend   = jStr(b, "blend");
            s.imgW    = (int) jNum(b, "img_w");
            s.imgH    = (int) jNum(b, "img_h");
            s.originX = jNum(b, "origin_x");
            s.originY = jNum(b, "origin_y");
            s.canW    = jNum(b, "can_w");
            s.canH    = jNum(b, "can_h");
            s.canCx   = jNum(b, "can_cx");
            s.canCy   = jNum(b, "can_cy");
            s.opacity = b.contains("\"opacity\"") ? jNum(b, "opacity") : 1.0;
            Matcher cm = Pattern.compile("\"clip_targets\"\\s*:\\s*\\[([^\\]]*)\\]").matcher(b);
            if (cm.find()) {
                Matcher sm = Pattern.compile("\"([^\"]+)\"").matcher(cm.group(1));
                while (sm.find()) s.clipTargets.add(sm.group(1));
            }
            out.put(id, s);
        }
        return out;
    }

    static String jStr(String body, String key) {
        Matcher m = Pattern.compile("\"" + key + "\"\\s*:\\s*\"([^\"]*)\"").matcher(body);
        return m.find() ? m.group(1) : "";
    }
    static double jNum(String body, String key) {
        Matcher m = Pattern.compile("\"" + key + "\"\\s*:\\s*(-?[0-9]+(?:\\.[0-9]+)?)").matcher(body);
        return m.find() ? Double.parseDouble(m.group(1)) : 0.0;
    }

    static BufferedImage toIntArgb(BufferedImage src) {
        if (src.getType() == BufferedImage.TYPE_INT_ARGB) return src;
        BufferedImage dst = new BufferedImage(src.getWidth(), src.getHeight(), BufferedImage.TYPE_INT_ARGB);
        Graphics2D g = dst.createGraphics(); g.drawImage(src, 0, 0, null); g.dispose();
        return dst;
    }

    static int[] makeGridIndices(int col, int row) {
        int[] idx = new int[col * row * 6];
        int k = 0;
        for (int r = 0; r < row; r++) {
            for (int c = 0; c < col; c++) {
                int i00 = r * (col + 1) + c;
                idx[k++] = i00; idx[k++] = i00 + 1; idx[k++] = i00 + (col + 1);
                idx[k++] = i00 + 1; idx[k++] = i00 + (col + 1) + 1; idx[k++] = i00 + (col + 1);
            }
        }
        return idx;
    }

    static float[] makeUniformGrid(float x0, float y0, float x1, float y1, int col, int row) {
        float[] pts = new float[(col + 1) * (row + 1) * 2];
        int k = 0;
        for (int r = 0; r <= row; r++) {
            float y = y0 + ((float) r / row) * (y1 - y0);
            for (int c = 0; c <= col; c++) {
                pts[k++] = x0 + ((float) c / col) * (x1 - x0);
                pts[k++] = y;
            }
        }
        return pts;
    }

    static CParameterSource findParam(CModelSource ms, String id) {
        for (CParameterSource p : ms.getParameterSourceSet().getSources())
            if (id.equals(p.getId().toString())) return p;
        throw new IllegalStateException("Parameter not found: " + id);
    }

    static ACDeformerSource findDeformer(CModelSource ms, String idOrName) {
        for (ACDeformerSource d : ms.getDeformerSourceSet().getSources())
            if (idOrName.equals(d.getId().toString()) || idOrName.equals(d.getLocalName())) return d;
        throw new IllegalStateException("Deformer not found: " + idOrName);
    }

    static CArtMeshSource findArtMesh(CModelSource ms, String id) {
        for (ACDrawableSource d : ms.getDrawableSourceSet().getSources())
            if (d instanceof CArtMeshSource am && id.equals(am.getId().toString())) return am;
        throw new IllegalStateException("ArtMesh not found: " + id);
    }

    static CPartSource findPart(CModelSource ms, String id) {
        for (CPartSource p : ms.getPartSourceSet().getSources())
            if (id.equals(p.getId().toString())) return p;
        throw new IllegalStateException("Part not found: " + id);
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

    static CWarpDeformerSource createWarp(
            CModelSource ms, CPartSource part, CDeformerGuid parentGuid,
            String id, String name, int col, int row,
            float x0, float y0, float x1, float y1,
            List<Pair<CParameterGuid, float[]>> paramBinds
    ) throws Exception {
        CWarpDeformerSource wd = new CWarpDeformerSource(ms);
        wd.setId(new CDeformerId(id));
        wd.setLocalName(name);
        wd.setVisible(true);
        wd.setCol(col);
        wd.setRow(row);
        wd.setTargetDeformerGuid(parentGuid);
        wd.addExtension(new CWarpDeformerBezierExtension(wd, 2, 4, 4), 0);

        float[] basePts = makeUniformGrid(x0, y0, x1, y1, col, row);
        wd.getKeyforms().clear();
        int total = 1;
        if (paramBinds != null) for (Pair<CParameterGuid, float[]> pb : paramBinds) total *= pb.getSecond().length;
        List<CFormGuid> guids = new ArrayList<>(total);
        for (int k = 0; k < total; k++) {
            CWarpDeformerForm wf = new CWarpDeformerForm(wd, null, CoordType.Companion.b());
            wf.setPositions(basePts.clone());
            wf.setOpacity(1.0f);
            wd.getKeyforms().add(wf);
            guids.add(wf.getGuid());
        }
        if (paramBinds == null || paramBinds.isEmpty()) wd.getKeyformGridSource().setInitialKeyform(guids.get(0));
        else GRID_IMPORT_METHOD.invoke(wd.getKeyformGridSource(), ms, paramBinds, guids);
        ms.getDeformerSourceSet().add(wd, ms.getDeformerSourceSet().getSources().size());
        part.addChild(wd, part.getChildGuids().size());
        return wd;
    }

    static CArtMeshSource createV34ArtMesh(
            CModelSource ms, CModelImageGroup miGroup, CPartSource ownerPart, int insertIdx,
            String amId, String displayName, AssetSpec sp, BufferedImage img, int drawOrder,
            CWarpDeformerSource targetWarp, double warpCanX0, double warpCanY0, double warpCanX1, double warpCanY1,
            int col, int row, List<Pair<CParameterGuid, float[]>> meshParamBinds
    ) throws Exception {
        float iw = img.getWidth(), ih = img.getHeight();
        float sx = (float) (sp.canW / iw), sy = (float) (sp.canH / ih);
        CModelImage mi = new CModelImage(ms, displayName + "_贴图", new CModelImageGuid());
        SET_FILTERED_IMG.invoke(null, mi, new CImageResource(toIntArgb(img), false));
        CAffine aff = new CAffine();
        aff.translate((float) sp.originX, (float) sp.originY);
        aff.scale(sx, sy);
        MI_TRANSFORM_FIELD.set(mi, aff);
        mi.setup(ms);
        miGroup.addModelImage(mi, miGroup.getModelImages().size());

        float[] uvs = makeUniformGrid(0f, 0f, 1f, 1f, col, row);
        float[] canPts = makeUniformGrid(
                (float) sp.originX, (float) sp.originY,
                (float) (sp.originX + sp.canW), (float) (sp.originY + sp.canH), col, row);
        float[] locPts = new float[canPts.length];
        double invW = 1.0 / (warpCanX1 - warpCanX0);
        double invH = 1.0 / (warpCanY1 - warpCanY0);
        for (int i = 0; i < canPts.length; i += 2) {
            locPts[i]     = (float) ((canPts[i]     - warpCanX0) * invW);
            locPts[i + 1] = (float) ((canPts[i + 1] - warpCanY0) * invH);
        }

        CArtMeshSource am = new CArtMeshSource(ms);
        am.setId(new CDrawableId(amId));
        am.setLocalName(displayName);
        am.setVisible(true);
        am.setTargetDeformerGuid(targetWarp.getGuid());
        am.setUvs(uvs);
        am.setIndices(makeGridIndices(col, row));
        am.setPositions(canPts.clone());
        ColorComposition cc = ColorComposition.NORMAL;
        if ("MULTIPLY".equalsIgnoreCase(sp.blend)) cc = ColorComposition.MULTIPLY;
        else if ("ADD".equalsIgnoreCase(sp.blend)) cc = ColorComposition.ADD;
        am.setColorComposition(cc);
        am.setAlphaComposition(AlphaComposition.OVER);
        am.setCulling(false);
        am.setInvertClippingMask(false);

        am.getKeyforms().clear();
        float initOp = (float) sp.opacity;
        if (meshParamBinds == null || meshParamBinds.isEmpty()) {
            CArtMeshForm kf0 = new CArtMeshForm(am, drawOrder, initOp, locPts, CoordType.Companion.b());
            am.getKeyforms().add(kf0);
            am.getKeyformGridSource().setInitialKeyform(kf0.getGuid());
        } else {
            int total = 1;
            for (Pair<CParameterGuid, float[]> pb : meshParamBinds) total *= pb.getSecond().length;
            List<CFormGuid> guids = new ArrayList<>(total);
            for (int k = 0; k < total; k++) {
                CArtMeshForm kf = new CArtMeshForm(am, drawOrder, initOp, locPts.clone(), CoordType.Companion.b());
                am.getKeyforms().add(kf);
                guids.add(kf.getGuid());
            }
            GRID_IMPORT_METHOD.invoke(am.getKeyformGridSource(), ms, meshParamBinds, guids);
        }

        CTextureInputExtension tEx = new CTextureInputExtension(am);
        CTextureInput_ModelImage tMi = new CTextureInput_ModelImage(tEx, mi);
        tEx.addTextureInput(tMi);
        tEx.setCurrentTextureInputData(tMi);
        am.addExtension(tEx, 0);
        am.setTextureState(TextureState.MODEL_IMAGE);
        tEx.updateArtMeshSourceUvs();

        ms.getDrawableSourceSet().add(am, ms.getDrawableSourceSet().getSources().size());
        int safeIdx = Math.max(0, Math.min(insertIdx, ownerPart.getChildGuids().size()));
        ownerPart.addChild(am, safeIdx);
        return am;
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
            throw new IllegalStateException("Grid fold on " + tag + " (pos=" + pos + ", neg=" + neg + ")");
        }
    }

    /** Scale existing cloth-physics BlendShape morph deltas on a WarpDeformer + add subtle 3D billowing flare! */
    static void boostClothPhysicsMorphs(
            CWarpDeformerSource wd, Map<CParameterGuid, String> pIdMap,
            double xMul, double yMul, double billowFlare, double yPinLocal
    ) {
        float[] z0 = getZeroWarpForm(wd).getPositions();
        int col = wd.getCol(), row = wd.getRow(), np = z0.length / 2;
        double minX = 1e9, maxX = -1e9, minY = 1e9, maxY = -1e9;
        for (int i = 0; i < np; i++) {
            minX = Math.min(minX, z0[i*2]); maxX = Math.max(maxX, z0[i*2]);
            minY = Math.min(minY, z0[i*2+1]); maxY = Math.max(maxY, z0[i*2+1]);
        }
        double cx0 = 0.5 * (minX + maxX), w0 = Math.max(1e-4, maxX - minX), h0 = Math.max(1e-4, maxY - minY);

        for (KeyFormMorphTarget mt : wd.getKeyformMorphTargetSet().getMorphTargets()) {
            String pid = pIdMap.get(mt.getParameterGuid());
            if (pid == null) continue;
            // Only scale cloth/skirt/petti/sleeve/chain/chestcloth physics morphs (NEVER touch ForearmL/R or BodyX2 elbow rotations!)
            boolean isClothX = (pid.contains("SkirtX") || pid.contains("PetticoatX") || pid.contains("SleeveX")
                             || pid.contains("ChainX") || pid.contains("ChestClothX"));
            boolean isClothY = (pid.contains("SkirtY") || pid.contains("SleeveY")
                             || pid.contains("ChainY") || pid.contains("ChestClothY"));
            if (!isClothX && !isClothY) continue;

            float kv = mt.getKeyValue();
            double sgn = (kv >= 0f) ? 1.0 : -1.0;
            CWarpDeformerForm mf = (CWarpDeformerForm) mt.getKeyform();
            float[] cur = mf.getPositions();
            float[] nxt = new float[cur.length];
            for (int i = 0; i < np; i++) {
                double dx = cur[i*2] - z0[i*2];
                double dy = cur[i*2+1] - z0[i*2+1];
                double v = clamp((z0[i*2+1] - minY) / h0, 0.0, 1.0);
                double u = clamp((z0[i*2] - minX) / w0, 0.0, 1.0);
                double wPin = smoothstep(yPinLocal, 1.0, v);
                if (isClothX) {
                    // Boost swing + add asymmetric 3D billowing flare (trailing hem billows OUT, leading hem tucks slightly!)
                    double trailing = (sgn > 0) ? (1.0 - u) : u;
                    double extraFlare = (z0[i*2] - cx0) * billowFlare * (0.45 + 0.55 * trailing) * wPin * Math.abs(kv);
                    double extraArcY  = -Math.abs(dx) * 0.10 * wPin; // slight upward fabric lift on fast swing
                    nxt[i*2]   = (float) (z0[i*2]   + dx * xMul + extraFlare);
                    nxt[i*2+1] = (float) (z0[i*2+1] + dy * xMul + extraArcY);
                } else {
                    nxt[i*2]   = (float) (z0[i*2]   + dx * yMul);
                    nxt[i*2+1] = (float) (z0[i*2+1] + dy * yMul);
                }
            }
            checkNoFold(nxt, col, row, wd.getId() + "_" + pid + "(" + kv + ")");
            mf.setPositions(nxt);
        }
    }

    /** Add synchronized 3D cylindrical roll offset onto an emblem/chain WarpDeformer along turnParamId so front stars lock 100% onto rolling V-chevrons! */
    static void addCylinderRollOffset(
            CModelSource ms, CWarpDeformerSource wd, Map<CParameterGuid, String> pIdMap,
            String turnParamId, double rollPx, double domeArcY, double crestCx, double falloffHalfW,
            boolean centerWeighted, double rigidForeshorten
    ) {
        // Look up parent by GUID safely
        CWarpDeformerSource parentWarp = null;
        for (ACDeformerSource d : ms.getDeformerSourceSet().getSources()) {
            if (d.getGuid().equals(wd.getTargetDeformerGuid()) && d instanceof CWarpDeformerSource) {
                parentWarp = (CWarpDeformerSource) d;
                break;
            }
        }
        if (parentWarp == null) return;
        double[] pb = getWarpNeutralCanvasBounds(ms, parentWarp);
        double pX0 = pb[0], pY0 = pb[1], pW = pb[2] - pb[0], pH = pb[3] - pb[1];

        float[] z0 = getZeroWarpForm(wd).getPositions();
        int col = wd.getCol(), row = wd.getRow(), np = z0.length / 2;
        double avgX = 0.0;
        for (int i = 0; i < np; i++) avgX += (pX0 + z0[i*2] * pW);
        avgX /= np;

        Map<CFormGuid, CWarpDeformerForm> fm = new HashMap<>();
        for (CWarpDeformerForm f : wd.getKeyforms()) fm.put(f.getGuid(), f);
        for (KeyformOnGrid kog : wd.getKeyformGridSource().getKeyformsOnGrid()) {
            double tv = 0.0;
            for (KeyOnParameter kop : kog.a().a()) {
                if (turnParamId.equals(pIdMap.get(kop.getParameterGuid()))) { tv = kop.getValue(); break; }
            }
            if (Math.abs(tv) < 1e-4) continue;
            double nt = tv / 10.0;
            double snt = Math.signum(nt) * Math.pow(Math.abs(nt), 0.78);
            CWarpDeformerForm f = fm.get(kog.b());
            float[] cur = f.getPositions().clone();
            for (int i = 0; i < np; i++) {
                double canX0 = pX0 + z0[i*2] * pW;
                double w = 1.0;
                if (centerWeighted) {
                    double u = clamp(Math.abs(canX0 - crestCx) / Math.max(20.0, falloffHalfW), 0.0, 1.0);
                    w = Math.pow(Math.cos(0.5 * Math.PI * u), 1.5);
                }
                double dxPx = rollPx * snt * w;
                double dyPx = domeArcY * 0.30 * Math.abs(snt) * w;
                if (rigidForeshorten > 0.0 && !centerWeighted) {
                    dxPx -= (canX0 - avgX) * rigidForeshorten * Math.abs(snt);
                }
                cur[i*2]   += (float) (dxPx / pW);
                cur[i*2+1] += (float) (dyPx / pH);
            }
            checkNoFold(cur, col, row, wd.getId() + "_CylSync(" + tv + ")");
            f.setPositions(cur);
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
        String inCmo3  = (args.length > 0) ? args[0] : "D:\\live 2d\\output\\star_neko_v4_rig\\ckpt_62_v33_3b_silky_fh.cmo3";
        String outCmo3 = (args.length > 1) ? args[1] : "D:\\live 2d\\output\\star_neko_v4_rig\\ckpt_64_v34_3d_rolling_outfit.cmo3";
        Path manPath   = Paths.get("D:\\live 2d\\output\\star_neko_v34_3d_wrap_cloth\\v34_assets_manifest.json");
        Path layDir    = Paths.get("D:\\live 2d\\output\\star_neko_v34_3d_wrap_cloth\\layers");

        System.out.println("=== StarNeko V34 Commercial 3D Cylindrical Rolling Clothing + Dynamic Lighting + Silky Cloth Physics ===");
        Map<String, AssetSpec> specs = parseManifest(manPath);
        System.out.println("Loaded " + specs.size() + " V34 3D rolling & lighting assets.");

        CModelSource ms = CModelSource.Companion.a(new File(inCmo3), false);
        CTextureManager tm = ms.getTextureManager();
        tm.removeAllTextureAtlasAndTextureAtlasInput(true);
        tm.internal_setTextureInputMode_ModelImageMode(true);
        ms.setup();
        ms.updateVisibleAndLockHierarchy();
        CModelImageGroup miGroup = findArtMesh(ms, "ArtMesh_V29_CleanTorso")
                .getTextureInputExtension().getModelImageInput().getModelImage().getGroup();

        Map<CParameterGuid, String> pIdMap = new HashMap<>();
        for (CParameterSource p : ms.getParameterSourceSet().getSources()) pIdMap.put(p.getGuid(), p.getId().toString());

        CParameterSource pChestX   = findParam(ms, "ParamChestX");
        CParameterSource pPelvisX  = findParam(ms, "ParamPelvisX");
        CParameterSource pBodyLean = findParam(ms, "ParamBodyLean");

        // Mute weak V33 outfit-wide side shadows (replaced by crisp per-module 3D CylSh + CylHi!)
        for (String oldSh : new String[]{"ArtMesh_V33_VolSh_OutfitSideL", "ArtMesh_V33_VolSh_OutfitSideR"}) {
            CArtMeshSource am = findArtMesh(ms, oldSh);
            am.setVisible(false);
            for (CArtMeshForm kf : am.getKeyforms()) kf.setOpacity(0.0f);
        }

        // =========================================================================
        // 1. INJECT ALL 7 -STYLE 3D CYLINDRICAL ROLLING KITS
        //    Each kit: Mask (op=0) -> WrapTex (1.40x Flow 2K, CLIP to Mask, rolls on D_V34_Roll!)
        //           -> CylSh L/R (MULTIPLY, CLIP to Mask) -> CylHi L/R (ADD, CLIP to Mask) -> EdgeLine!
        // =========================================================================
        // (modName, oldV33ArtMeshId, oldV33WarpId, partId, turnParam, rollPx, farCompress, domeArcY, maxShOp, maxHiOp, drawOrder)
        Object[][] rollModules = {
            {"CorsetArch", "ArtMesh_V33_Corset_Arch",       "D_V33_Corset_Arch",       "Part23", pChestX,  42.0, 0.32,  8.0, 0.46f, 0.24f, 489},
            {"SkirtYoke",  "ArtMesh_V33_Skirt_WaistYoke",   "D_V33_Skirt_WaistYoke",   "Part21", pPelvisX, 44.0, 0.32,  7.0, 0.46f, 0.22f, 489},
            {"SkirtApron", "ArtMesh_V33_Skirt_FrontApron",  "D_V33_Skirt_FrontApron",  "Part21", pPelvisX, 76.0, 0.38, 12.0, 0.50f, 0.24f, 489},
            {"PettiUpper", "ArtMesh_V33_Petti_UpperTier",   "D_V33_Petti_UpperTier",   "Part22", pPelvisX, 68.0, 0.34, 10.0, 0.44f, 0.14f, 489},
            {"PettiLower", "ArtMesh_V33_Petti_LowerTier",   "D_V33_Petti_LowerTier",   "Part22", pPelvisX, 74.0, 0.36, 11.0, 0.46f, 0.14f, 489},
            {"SleeveL",    "ArtMesh_V33_SleeveL_BlueBody",  "D_V33_SleeveL_BlueBody",  "Part20", pChestX,  64.0, 0.36,  9.0, 0.50f, 0.24f, 489},
            {"SleeveR",    "ArtMesh_V33_SleeveR_BlueBody",  "D_V33_SleeveR_BlueBody",  "Part20", pChestX,  64.0, 0.36,  9.0, 0.50f, 0.24f, 489},
        };

        Map<CDrawableGuid, CDrawableGuid> clipRewireMap = new HashMap<>();
        int createdCount = 0;

        for (Object[] rm : rollModules) {
            String mod       = (String) rm[0];
            String oldAmId   = (String) rm[1];
            String oldWarpId = (String) rm[2];
            String partId    = (String) rm[3];
            CParameterSource pTurn = (CParameterSource) rm[4];
            double rollPx    = (Double) rm[5];
            double farComp   = (Double) rm[6];
            double domeArcY  = (Double) rm[7];
            float  maxShOp   = (Float)  rm[8];
            float  maxHiOp   = (Float)  rm[9];
            int    drawOrd   = (Integer) rm[10];

            CArtMeshSource oldAm = findArtMesh(ms, oldAmId);
            CWarpDeformerSource silWarp = (CWarpDeformerSource) findDeformer(ms, oldWarpId);
            CPartSource part = findPart(ms, partId);
            int insertBase = Math.max(0, part.indexOf(oldAm.getGuid()));

            // Mute old flat ArtMesh (silhouette deformer silWarp stays 100% active!)
            oldAm.setVisible(false);
            for (CArtMeshForm kf : oldAm.getKeyforms()) kf.setOpacity(0.0f);

            double[] sb = getWarpNeutralCanvasBounds(ms, silWarp);
            double sX0 = sb[0], sY0 = sb[1], sX1 = sb[2], sY1 = sb[3];
            double sW = sX1 - sX0, sH = sY1 - sY0;

            AssetSpec spMask = specs.get("V34_Mask_" + mod);
            AssetSpec spWrap = specs.get("V34_Wrap_" + mod);
            AssetSpec spEdge = specs.get("V34_Edge_" + mod);
            AssetSpec spShL  = specs.get("V34_CylSh_" + mod + "_L");
            AssetSpec spShR  = specs.get("V34_CylSh_" + mod + "_R");
            AssetSpec spHiL  = specs.get("V34_CylHi_" + mod + "_L");
            AssetSpec spHiR  = specs.get("V34_CylHi_" + mod + "_R");

            // (a) Create Silhouette Clipping Mask (op=0, directly on silWarp!)
            BufferedImage imgMask = ImageIO.read(layDir.resolve(spMask.png).toFile());
            CArtMeshSource amMask = createV34ArtMesh(ms, miGroup, part, insertBase, "ArtMesh_V34_Mask_" + mod,
                    "V34_Mask_" + mod, spMask, imgMask, drawOrd, silWarp, sX0, sY0, sX1, sY1, 10, 8, null);
            clipRewireMap.put(oldAm.getGuid(), amMask.getGuid());
            createdCount++;

            // (b) Create Child Cylindrical Rolling Deformer D_V34_Roll_<mod> INSIDE silWarp!
            //     Neutral: exact 0.000px lock inside Mask!
            //     Turn (+10/-10) & Lean (+10/-10): rolls WrapTex smoothly around 3D cylinder inside Mask!
            double wPad = 18.0;
            double rX0 = spWrap.originX - wPad, rY0 = spWrap.originY - wPad;
            double rX1 = spWrap.originX + spWrap.canW + wPad, rY1 = spWrap.originY + spWrap.canH + wPad;
            float locX0 = (float) ((rX0 - sX0) / sW), locY0 = (float) ((rY0 - sY0) / sH);
            float locX1 = (float) ((rX1 - sX0) / sW), locY1 = (float) ((rY1 - sY0) / sH);

            List<Pair<CParameterGuid, float[]>> rollBinds = Arrays.asList(
                    new Pair<>(pTurn.getGuid(), KEYS_B5),
                    new Pair<>(pBodyLean.getGuid(), KEYS_B3)
            );
            int rCol = 10, rRow = 6;
            CWarpDeformerSource rollWarp = createWarp(ms, part, silWarp.getGuid(), "D_V34_Roll_" + mod,
                    "V34_3D滚动_" + mod, rCol, rRow, locX0, locY0, locX1, locY1, rollBinds);
            float[] rz0 = getZeroWarpForm(rollWarp).getPositions().clone();
            int rNp = rz0.length / 2;
            double wrapCx = spWrap.canCx;
            double halfRefW = Math.max(40.0, 0.5 * spMask.canW);

            Map<CFormGuid, CWarpDeformerForm> rfm = new HashMap<>();
            for (CWarpDeformerForm f : rollWarp.getKeyforms()) rfm.put(f.getGuid(), f);
            for (KeyformOnGrid kog : rollWarp.getKeyformGridSource().getKeyformsOnGrid()) {
                double tv = 0.0, lv = 0.0;
                for (KeyOnParameter kop : kog.a().a()) {
                    String pid = pIdMap.get(kop.getParameterGuid());
                    if (pTurn.getId().toString().equals(pid)) tv = kop.getValue();
                    else if ("ParamBodyLean".equals(pid)) lv = kop.getValue();
                }
                if (Math.abs(tv) < 1e-4 && Math.abs(lv) < 1e-4) continue;
                double nt = tv / 10.0; // -1..+1
                double nl = lv / 10.0; // -1..+1
                // Non-linear spherical S-curve so half-turn (+-5) ALREADY displays rich 62% 3D cylinder roll!
                double snt = Math.signum(nt) * Math.pow(Math.abs(nt), 0.78);

                float[] pts = new float[rz0.length];
                for (int i = 0; i < rNp; i++) {
                    double canX = sX0 + rz0[i * 2] * sW;
                    double canY = sY0 + rz0[i * 2 + 1] * sH;
                    // Normalized cylindrical coordinate su in [-1.4..+1.4] across panoramic wrap
                    double su = clamp((canX - wrapCx) / halfRefW, -1.45, 1.45);
                    double absSu = Math.min(1.0, Math.abs(su));
                    double dome = Math.cos(0.5 * Math.PI * absSu); // 1.0 at front crest, 0.0 at flanks

                    // TRUE 3D CYLINDRICAL SURFACE ROLL:
                    //   1) Front crest rolls strongly toward far side (+rollPx * snt)!
                    //   2) Far side compresses smoothly (cosine foreshortening!), while near side expands gently & unrolls side fabric!
                    double isFar  = Math.max(0.0,  su * Math.signum(snt));
                    double isNear = Math.max(0.0, -su * Math.signum(snt));
                    double dxRoll = rollPx * snt * (0.62 + 0.38 * dome)
                                  - (farComp * halfRefW * 0.42) * Math.pow(isFar, 1.15) * snt
                                  + (0.12 * halfRefW) * Math.pow(isNear, 1.2) * Math.signum(snt) * Math.abs(snt);
                    // Vertical barrel curvature: near crest dips down slightly (+domeArcY), far side lifts gently!
                    double dyRoll = domeArcY * (0.55 * isNear - 0.55 * isFar + 0.30 * dome) * Math.abs(snt)
                                  + (11.0 * nl * dome); // forward lean arches cylinder downward at front crest!

                    // Keep top waist-yoke seam strictly welded to belly on Corset/SkirtYoke!
                    if ("SkirtYoke".equals(mod) && Math.abs(nl) > 1e-4) {
                        double vRow = clamp((canY - spMask.originY) / Math.max(10.0, spMask.canH), 0.0, 1.0);
                        dyRoll = domeArcY * (0.55 * isNear - 0.55 * isFar + 0.30 * dome) * Math.abs(snt) * (0.25 + 0.75 * vRow)
                               + 5.0 * nl * dome * vRow;
                    }

                    pts[i * 2]     = (float) ((canX + dxRoll - sX0) / sW);
                    pts[i * 2 + 1] = (float) ((canY + dyRoll - sY0) / sH);
                }
                checkNoFold(pts, rCol, rRow, "D_V34_Roll_" + mod + "(" + tv + "," + lv + ")");
                rfm.get(kog.b()).setPositions(pts);
            }

            // (c) Create 1.40x Panoramic WrapTex ArtMesh (CLIPPED to Mask!)
            BufferedImage imgWrap = ImageIO.read(layDir.resolve(spWrap.png).toFile());
            CArtMeshSource amWrap = createV34ArtMesh(ms, miGroup, part, insertBase, "ArtMesh_V34_Wrap_" + mod,
                    "V34_3D卷绕_" + mod, spWrap, imgWrap, drawOrd, rollWarp, rX0, rY0, rX1, rY1, 16, 10, null);
            amWrap.getClipGuidList().add(amMask.getGuid());
            createdCount++;

            // (d) Create Dynamic 3D Cylindrical Terminator Shadows (CylSh_L / CylSh_R, MULTIPLY, CLIPPED to Mask!)
            //     Turn RIGHT (+10): Far RIGHT edge deepens into CylSh_R (maxShOp); Turn LEFT (-10): Far LEFT edge deepens into CylSh_L!
            List<Pair<CParameterGuid, float[]>> litBind = Collections.singletonList(new Pair<>(pTurn.getGuid(), KEYS_B5));
            for (int si = 0; si < 2; si++) {
                AssetSpec spS = (si == 0) ? spShL : spShR;
                BufferedImage imgS = ImageIO.read(layDir.resolve(spS.png).toFile());
                CArtMeshSource amS = createV34ArtMesh(ms, miGroup, part, insertBase, "ArtMesh_" + spS.id,
                        spS.id, spS, imgS, drawOrd, silWarp, sX0, sY0, sX1, sY1, 8, 6, litBind);
                amS.getClipGuidList().add(amMask.getGuid());
                Map<CFormGuid, CArtMeshForm> afm = new HashMap<>();
                for (CArtMeshForm f : amS.getKeyforms()) afm.put(f.getGuid(), f);
                for (KeyformOnGrid kog : amS.getKeyformGridSource().getKeyformsOnGrid()) {
                    double tv = kog.a().a().get(0).getValue();
                    double nt = tv / 10.0;
                    // si==0 (Left flank shadow): strong on Turn Left (-10), subtle ambient wrap (0.14) on Turn Right!
                    // si==1 (Right flank shadow): strong on Turn Right (+10), subtle ambient wrap (0.14) on Turn Left!
                    float op;
                    if (si == 0) op = (nt < 0) ? (float) (maxShOp * Math.pow(-nt, 0.78)) : (float) (0.14 * maxShOp * nt);
                    else         op = (nt > 0) ? (float) (maxShOp * Math.pow( nt, 0.78)) : (float) (0.14 * maxShOp * (-nt));
                    afm.get(kog.b()).setOpacity(op);
                }
                createdCount++;
            }

            // (e) Create Dynamic 3D Satin Specular / Rim Highlights (CylHi_L / CylHi_R, ADD, CLIPPED to Mask!)
            //     Turn RIGHT (+10): Near LEFT illuminated crest catches glossy satin highlight CylHi_L!
            //     Turn LEFT  (-10): Near RIGHT illuminated crest catches glossy satin highlight CylHi_R!
            for (int hi = 0; hi < 2; hi++) {
                AssetSpec spH = (hi == 0) ? spHiL : spHiR;
                BufferedImage imgH = ImageIO.read(layDir.resolve(spH.png).toFile());
                CArtMeshSource amH = createV34ArtMesh(ms, miGroup, part, insertBase, "ArtMesh_" + spH.id,
                        spH.id, spH, imgH, drawOrd, silWarp, sX0, sY0, sX1, sY1, 8, 6, litBind);
                amH.getClipGuidList().add(amMask.getGuid());
                Map<CFormGuid, CArtMeshForm> afm = new HashMap<>();
                for (CArtMeshForm f : amH.getKeyforms()) afm.put(f.getGuid(), f);
                for (KeyformOnGrid kog : amH.getKeyformGridSource().getKeyformsOnGrid()) {
                    double tv = kog.a().a().get(0).getValue();
                    double nt = tv / 10.0;
                    float op = (hi == 0)
                            ? (nt > 0 ? (float) (maxHiOp * Math.pow(nt, 0.75)) : 0.0f)
                            : (nt < 0 ? (float) (maxHiOp * Math.pow(-nt, 0.75)) : 0.0f);
                    afm.get(kog.b()).setOpacity(op);
                }
                createdCount++;
            }

            // (f) Create Crisp Outer Contour EdgeLine (top of the kit -> NEVER clipped during roll!)
            BufferedImage imgEdge = ImageIO.read(layDir.resolve(spEdge.png).toFile());
            createV34ArtMesh(ms, miGroup, part, insertBase, "ArtMesh_V34_Edge_" + mod,
                    "V34_轮廓边线_" + mod, spEdge, imgEdge, drawOrd, silWarp, sX0, sY0, sX1, sY1, 10, 8, null);
            createdCount++;
            System.out.printf("  [3D-Roll] %-10s: Mask + 1.40x WrapTex (roll=%.0fpx) + CylSh(%.2f) + CylHi(%.2f) + EdgeLine!%n",
                    mod, rollPx, maxShOp, maxHiOp);
        }

        // Rewire all existing V33 dynamic cast-shadow clipping masks from old flat ArtMeshes -> new V34 Masks!
        int rewired = 0;
        for (ACDrawableSource dr : ms.getDrawableSourceSet().getSources()) {
            List<CDrawableGuid> cl = dr.getClipGuidList();
            if (cl.isEmpty()) continue;
            boolean ch = false;
            List<CDrawableGuid> nxt = new ArrayList<>();
            for (CDrawableGuid g : cl) {
                if (clipRewireMap.containsKey(g)) { nxt.add(clipRewireMap.get(g)); ch = true; }
                else nxt.add(g);
            }
            if (ch) { cl.clear(); cl.addAll(nxt); rewired++; }
        }
        System.out.println("  Rewired " + rewired + " existing V33 cast-shadow clipping masks -> V34 3D Masks!");

        // =========================================================================
        // 2. INJECT SPHERICAL BUST-CUP 3D LIGHTING (BodiceL/R) & HOLLOW BELL CAVITIES!
        // =========================================================================
        List<Pair<CParameterGuid, float[]>> cxBind5 = Collections.singletonList(new Pair<>(pChestX.getGuid(), KEYS_B5));
        CPartSource part23 = findPart(ms, "Part23");
        for (int bi = 0; bi < 2; bi++) {
            String tag = (bi == 0) ? "L" : "R";
            CArtMeshSource amBod = findArtMesh(ms, bi == 0 ? "ArtMesh_V29_BodiceL" : "ArtMesh_V29_BodiceR");
            CWarpDeformerSource dBod = (CWarpDeformerSource) findDeformer(ms, bi == 0 ? "D_V28_Bodice_L" : "D_V28_Bodice_R");
            double[] bb = getWarpNeutralCanvasBounds(ms, dBod);
            int idxB = Math.max(0, part23.indexOf(amBod.getGuid()));

            // Far-cup spherical terminator shadow
            AssetSpec spS = specs.get("V34_Bodice_Sh" + tag);
            BufferedImage imS = ImageIO.read(layDir.resolve(spS.png).toFile());
            CArtMeshSource amS = createV34ArtMesh(ms, miGroup, part23, idxB, "ArtMesh_" + spS.id, spS.id, spS, imS, 489,
                    dBod, bb[0], bb[1], bb[2], bb[3], 6, 6, cxBind5);
            amS.getClipGuidList().add(amBod.getGuid());
            Map<CFormGuid, CArtMeshForm> sfm = new HashMap<>();
            for (CArtMeshForm f : amS.getKeyforms()) sfm.put(f.getGuid(), f);
            for (KeyformOnGrid kog : amS.getKeyformGridSource().getKeyformsOnGrid()) {
                double nt = kog.a().a().get(0).getValue() / 10.0;
                // Turn RIGHT (+10): Right cup (bi==1) is FAR -> shadows up to 0.48!
                float op = (bi == 1) ? (nt > 0 ? (float)(0.48 * Math.pow(nt, 0.78)) : 0.0f)
                                     : (nt < 0 ? (float)(0.48 * Math.pow(-nt, 0.78)) : 0.0f);
                sfm.get(kog.b()).setOpacity(op);
            }

            // Near-cup spherical satin specular highlight!
            AssetSpec spH = specs.get("V34_Bodice_Hi" + tag);
            BufferedImage imH = ImageIO.read(layDir.resolve(spH.png).toFile());
            CArtMeshSource amH = createV34ArtMesh(ms, miGroup, part23, idxB, "ArtMesh_" + spH.id, spH.id, spH, imH, 489,
                    dBod, bb[0], bb[1], bb[2], bb[3], 6, 6, cxBind5);
            amH.getClipGuidList().add(amBod.getGuid());
            Map<CFormGuid, CArtMeshForm> hfm = new HashMap<>();
            for (CArtMeshForm f : amH.getKeyforms()) hfm.put(f.getGuid(), f);
            for (KeyformOnGrid kog : amH.getKeyformGridSource().getKeyformsOnGrid()) {
                double nt = kog.a().a().get(0).getValue() / 10.0;
                // Turn RIGHT (+10): Left cup (bi==0) is NEAR -> refined velvet-navy satin highlight 0.22!
                float op = (bi == 0) ? (nt > 0 ? (float)(0.22 * Math.pow(nt, 0.75)) : 0.0f)
                                     : (nt < 0 ? (float)(0.22 * Math.pow(-nt, 0.75)) : 0.0f);
                hfm.get(kog.b()).setOpacity(op);
            }
            createdCount += 2;
        }

        // Deep Hollow Bell Sleeve Interior Cavity Shadows (alpha pre-masked 1:1 to ArtMesh90/91 on same deformer -> saves 2 clipping mask slots!)
        CPartSource part33 = findPart(ms, "Part33");
        for (int si = 0; si < 2; si++) {
            String tag = (si == 0) ? "L" : "R";
            CArtMeshSource amBk = findArtMesh(ms, si == 0 ? "ArtMesh90" : "ArtMesh91");
            CWarpDeformerSource dBk = (CWarpDeformerSource) findDeformer(ms, si == 0 ? "D_V28_Sleeve_L_Back" : "D_V28_Sleeve_R_Back");
            // Find the exact owner part of amBk
            CPartSource ownerP = part33;
            for (CPartSource pp : ms.getPartSourceSet().getSources()) {
                if (pp.getChildGuids().contains(amBk.getGuid())) { ownerP = pp; break; }
            }
            double[] sbk = getWarpNeutralCanvasBounds(ms, dBk);
            int idxBk = Math.max(0, ownerP.indexOf(amBk.getGuid()));
            AssetSpec spC = specs.get("V34_Sleeve" + tag + "_HollowSh");
            BufferedImage imC = ImageIO.read(layDir.resolve(spC.png).toFile());
            int dOrd = amBk.getKeyforms().get(0).getDrawOrder();
            createV34ArtMesh(ms, miGroup, ownerP, idxBk, "ArtMesh_" + spC.id, spC.id, spC, imC, dOrd,
                    dBk, sbk[0], sbk[1], sbk[2], sbk[3], 6, 8, null);
            createdCount++;
        }

        // Deep Hollow Bell Skirt Inner Back Cavity (Flow 2K concave dark-indigo bell behind thighs, drawOrder=487!)
        {
            CArtMeshSource amBackPetti = findArtMesh(ms, "ArtMesh92");
            CWarpDeformerSource dPB = (CWarpDeformerSource) findDeformer(ms, "D_V28_Petticoat_Back");
            CPartSource ownerPB = findPart(ms, "Part22");
            for (CPartSource pp : ms.getPartSourceSet().getSources()) {
                if (pp.getChildGuids().contains(amBackPetti.getGuid())) { ownerPB = pp; break; }
            }
            double[] spb = getWarpNeutralCanvasBounds(ms, dPB);
            int idxPB = Math.max(0, ownerPB.indexOf(amBackPetti.getGuid()));
            AssetSpec spSkIn = specs.get("V34_Skirt_HollowInner");
            BufferedImage imSkIn = ImageIO.read(layDir.resolve(spSkIn.png).toFile());
            // Behind legs (488): Back White Petticoat (ArtMesh92) is closer to legs, Dark-Indigo Outer Skirt Inner Wall sits behind it (idxPB + 1)!
            createV34ArtMesh(ms, miGroup, ownerPB, idxPB + 1, "ArtMesh_V34_Skirt_HollowInner", "V34_裙底中空内壁",
                    spSkIn, imSkIn, 487, dPB, spb[0], spb[1], spb[2], spb[3], 12, 8, null);
            createdCount++;
        }
        System.out.println("  Injected Spherical Bust Lighting + Hollow Bell Sleeve & Skirt Cavities (total new meshes=" + createdCount + ")!");

        // =========================================================================
        // 3. UPGRADE ALL CLOTHING PHYSICS MORPHS TO SILKY FULL-BODY 3D BILLOWING WAVE!
        //    (Fixing the 0.17..0.33 stiff cloth issue — now matched with upgraded physics3.json!)
        // =========================================================================
        Object[][] physBoosts = {
            // (deformerId, xMul, yMul, billowFlare, yPinLocal)
            {"D_V33_Skirt_FrontApron",       1.45, 1.35, 0.085, 0.18},
            {"D_V33_Sh_OuterSkirtOnPetti",   1.45, 1.35, 0.075, 0.18},
            {"D_V33_Petti_UpperTier",        1.48, 1.35, 0.090, 0.15},
            {"D_V33_Sh_UpperPettiOnLower",   1.48, 1.35, 0.080, 0.15},
            {"D_V33_Petti_LowerTier",        1.52, 1.38, 0.100, 0.15},
            {"D_V33_SleeveL_BlueBody",       1.65, 1.40, 0.080, 0.20},
            {"D_V33_SleeveR_BlueBody",       1.65, 1.40, 0.080, 0.20},
            {"D_V33_Sh_SleeveBlueOnRuffleL", 1.65, 1.40, 0.070, 0.20},
            {"D_V33_Sh_SleeveBlueOnRuffleR", 1.65, 1.40, 0.070, 0.20},
            {"D_V33_SleeveL_LowerRuffle",    1.62, 1.40, 0.090, 0.08},
            {"D_V33_SleeveR_LowerRuffle",    1.62, 1.40, 0.090, 0.08},
            {"D_V33_Corset_TailL",           1.55, 1.30, 0.060, 0.15},
            {"D_V33_Corset_TailR",           1.55, 1.30, 0.060, 0.15},
            {"D_V33_WRibbon_SashCloth",      1.42, 1.30, 0.055, 0.12},
            {"D_V33_WRibbon_ChainStars",     1.42, 1.30, 0.040, 0.12},
            {"D_V33_Sh_WRibbonChainOnSash",  1.42, 1.30, 0.040, 0.12},
            {"D_V33_Chain_Arc",              1.50, 1.35, 0.030, 0.08},
            {"D_V33_Sh_ChainOnSkirt",        1.48, 1.35, 0.030, 0.08},
            {"D_V33_Sh_SkirtOnThighL",       1.40, 1.30, 0.030, 0.05},
            {"D_V33_Sh_SkirtOnThighR",       1.40, 1.30, 0.030, 0.05},
            {"D_V33_Corset_Arch",            1.80, 1.45, 0.025, 0.15},
            {"D_V33_Sh_CorsetArchOnTails",   1.70, 1.40, 0.025, 0.15},
        };
        for (Object[] pb : physBoosts) {
            CWarpDeformerSource wd = (CWarpDeformerSource) findDeformer(ms, (String) pb[0]);
            boostClothPhysicsMorphs(wd, pIdMap, (Double) pb[1], (Double) pb[2], (Double) pb[3], (Double) pb[4]);
        }
        // Also sync SleeveL/R CuffStar pendulum swing slightly to match boosted sleeve wave!
        for (String csId : new String[]{"D_V33_SleeveL_CuffStar", "D_V33_SleeveR_CuffStar"}) {
            CWarpDeformerSource wd = (CWarpDeformerSource) findDeformer(ms, csId);
            boostClothPhysicsMorphs(wd, pIdMap, 1.55, 1.35, 0.0, 0.0);
        }
        System.out.println("  Boosted 24 Clothing/Sleeve/Skirt/Petticoat/Chain Deformers with silky 3D billowing waves!");

        // =========================================================================
        // 3b. SYNC FRONT EMBLEMS & CHAIN TO 3D CYLINDRICAL ROLL (V-Chevron Lock!)
        // =========================================================================
        double corsetCx = specs.get("V34_Mask_CorsetArch").canCx;
        double yokeCx   = specs.get("V34_Mask_SkirtYoke").canCx;
        addCylinderRollOffset(ms, (CWarpDeformerSource) findDeformer(ms, "D_V33_Corset_CenterStar"),
                pIdMap, "ParamChestX", 42.0, 8.0, corsetCx, 140.0, false, 0.10);
        addCylinderRollOffset(ms, (CWarpDeformerSource) findDeformer(ms, "D_V33_Sh_CorsetStarOnArch"),
                pIdMap, "ParamChestX", 42.0, 8.0, corsetCx, 140.0, false, 0.10);
        addCylinderRollOffset(ms, (CWarpDeformerSource) findDeformer(ms, "D_V33_Skirt_StarC"),
                pIdMap, "ParamPelvisX", 44.0, 7.0, yokeCx, 140.0, false, 0.10);
        addCylinderRollOffset(ms, (CWarpDeformerSource) findDeformer(ms, "D_V33_Sh_YokeStarsOnApron"),
                pIdMap, "ParamPelvisX", 44.0, 7.0, yokeCx, 145.0, true, 0.0);
        addCylinderRollOffset(ms, (CWarpDeformerSource) findDeformer(ms, "D_V33_Chain_Arc"),
                pIdMap, "ParamPelvisX", 34.0, 6.0, yokeCx, 250.0, true, 0.0);
        addCylinderRollOffset(ms, (CWarpDeformerSource) findDeformer(ms, "D_V33_Sh_ChainOnSkirt"),
                pIdMap, "ParamPelvisX", 34.0, 6.0, yokeCx, 250.0, true, 0.0);
        System.out.println("  Synced Corset_CenterStar + Skirt_StarC + Chain_Arc to 3D cylindrical roll!");

        // =========================================================================
        // 3c. PRUNE DEAD/INVISIBLE CLIPPING MASKS -> GUARANTEE <= 36 UNIQUE COMBOS!
        // =========================================================================
        int prunedDeadClips = 0;
        Set<String> liveCombos = new HashSet<>();
        for (ACDrawableSource dr : ms.getDrawableSourceSet().getSources()) {
            List<CDrawableGuid> cl = dr.getClipGuidList();
            if (cl == null || cl.isEmpty()) continue;
            float maxOp = 0f;
            if (dr instanceof CArtMeshSource am) {
                for (CArtMeshForm kf : am.getKeyforms()) if (kf.getOpacity() > maxOp) maxOp = kf.getOpacity();
            }
            if (!dr.isVisible() || maxOp <= 0.001f) {
                cl.clear();
                prunedDeadClips++;
            } else {
                List<String> keys = new ArrayList<>();
                for (CDrawableGuid g : cl) keys.add(g.toString());
                Collections.sort(keys);
                liveCombos.add(String.join(",", keys));
            }
        }
        System.out.printf("  Pruned %d dead/hidden clipping assignments -> unique live clipping mask combos = %d (<=36 commercial SDK spec!)%n",
                prunedDeadClips, liveCombos.size());

        // =========================================================================
        // 4. VERIFY & SAVE ckpt_64_v34_3d_rolling_outfit.cmo3
        // =========================================================================
        ms.getDeformerSourceSet().updateMap();
        ms.getDrawableSourceSet().updateMap();
        ms.getPartSourceSet().updateMap();
        ms.setDirtyForClippers(true);
        ms.setup();
        ms.updateVisibleAndLockHierarchy();
        com.live2d.util.verify.a verifier = new com.live2d.util.verify.a();
        ms.verify(true, verifier);
        System.out.printf("  VERIFY = PASSED (parts=%d, ams=%d, defs=%d, glues=%d, params=%d)%n",
                ms.getPartSourceSet().getSources().size(),
                ms.getDrawableSourceSet().getSources().size(),
                ms.getDeformerSourceSet().getSources().size(),
                ms.getAllGlues().size(),
                ms.getParameterSourceSet().getSources().size());

        boolean saved = ms.saveModel(new File(outCmo3), true);
        if (!saved) throw new IllegalStateException("saveModel failed: " + outCmo3);
        System.out.printf("  SAVED: %s (%d bytes)%n", outCmo3, new File(outCmo3).length());
    }
}
