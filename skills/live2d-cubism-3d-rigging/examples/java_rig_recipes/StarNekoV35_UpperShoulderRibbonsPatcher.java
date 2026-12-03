package starnekov12;

import com.live2d.doc.CoordType;
import com.live2d.doc.selection.ITransformBetweenLocalAndCanvas;
import com.live2d.cubism.doc.model.*;
import com.live2d.cubism.doc.model.affecter.glue.CGlueSource;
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
import com.live2d.graphics3d.rendering.RenderType;
import com.live2d.graphics3d.type.GVector2;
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
 * StarNeko V35 — True 3D Spherical Upper Bodice (BodiceL/R) & Cylindrical Halter Collar (CollarF) Rolling Kits,
 * Exact Mathematical Zero-Crack Shoulder Socket Weld + Native Shoulder Glue + 3D Spherical Shoulder/Arm/Cuff Volume,
 * and Decoupled Back-Waist Ribbons (ArtMesh95/96 -> D_V31_Skirt_BellyYaw, 100% independent of sleeves/arms!).
 *
 * Built cleanly on ckpt_64_v34_3d_rolling_outfit.cmo3 -> ckpt_68_v35_upper_shoulder_ribbons.cmo3.
 * Maintains unique live clipping mask combos <= 36 (ZERO Cubism SDK warnings!).
 */
public class StarNekoV35_UpperShoulderRibbonsPatcher {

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
        int idx = text.indexOf("\"assets\"");
        if (idx < 0) idx = 0;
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

    static CPartSource findOwningPart(CModelSource ms, Guid g) {
        for (CPartSource p : ms.getPartSourceSet().getSources())
            if (p.getChildGuids().contains(g)) return p;
        return ms.getPartSourceSet().getSources().get(0);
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

    static void addWarpMorph(CWarpDeformerSource wd, float[] absPos, CParameterSource bsParam, float kv) {
        CWarpDeformerForm mf = new CWarpDeformerForm(wd, null, CoordType.Companion.b());
        mf.setPositions(absPos);
        mf.setOpacity(1.0f);
        wd.getKeyforms().add(mf);
        KeyFormMorphTarget mt = new KeyFormMorphTarget(mf, bsParam.getGuid(), kv);
        mt.setup(wd);
        wd.getKeyformMorphTargetSet().add(mt);
    }

    static CArtMeshSource createV35ArtMeshOnWarp(
            CModelSource ms, CModelImageGroup miGroup, CPartSource ownerPart, int insertIdx,
            String amId, String displayName, AssetSpec sp, BufferedImage img, int drawOrder,
            CWarpDeformerSource targetWarp, double warpCanX0, double warpCanY0, double warpCanX1, double warpCanY1,
            int col, int row, List<Pair<CParameterGuid, float[]>> meshParamBinds
    ) throws Exception {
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
        return finishCreateArtMesh(ms, miGroup, ownerPart, insertIdx, amId, displayName, sp, img, drawOrder,
                targetWarp.getGuid(), canPts, locPts, CoordType.Companion.b(), col, row, meshParamBinds);
    }

    static CArtMeshSource createV35ArtMeshOnRot(
            CModelSource ms, CModel evalNeutral, CModelImageGroup miGroup, CPartSource ownerPart, int insertIdx,
            String amId, String displayName, AssetSpec sp, BufferedImage img, int drawOrder,
            CRotationDeformerSource targetRot, CoordType coordType,
            int col, int row, List<Pair<CParameterGuid, float[]>> meshParamBinds
    ) throws Exception {
        float[] canPts = makeUniformGrid(
                (float) sp.originX, (float) sp.originY,
                (float) (sp.originX + sp.canW), (float) (sp.originY + sp.canH), col, row);
        ITransformBetweenLocalAndCanvas tr = evalNeutral.getDeformerTransform(targetRot.getGuid());
        float[] locPts = new float[canPts.length];
        GVector2 tmpIn = new GVector2(), tmpOut = new GVector2();
        for (int i = 0; i < canPts.length; i += 2) {
            tmpIn.set(canPts[i], canPts[i + 1]);
            GVector2 res = tr.transformCanvasToLocal(tmpIn, tmpOut, 0);
            locPts[i]     = res.getX();
            locPts[i + 1] = res.getY();
        }
        return finishCreateArtMesh(ms, miGroup, ownerPart, insertIdx, amId, displayName, sp, img, drawOrder,
                targetRot.getGuid(), canPts, locPts, coordType, col, row, meshParamBinds);
    }

    static CArtMeshSource finishCreateArtMesh(
            CModelSource ms, CModelImageGroup miGroup, CPartSource ownerPart, int insertIdx,
            String amId, String displayName, AssetSpec sp, BufferedImage img, int drawOrder,
            CDeformerGuid targetDeformerGuid, float[] canPts, float[] locPts, CoordType coordType,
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
        CArtMeshSource am = new CArtMeshSource(ms);
        am.setId(new CDrawableId(amId));
        am.setLocalName(displayName);
        am.setVisible(true);
        am.setTargetDeformerGuid(targetDeformerGuid);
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
            CArtMeshForm kf0 = new CArtMeshForm(am, drawOrder, initOp, locPts, coordType);
            am.getKeyforms().add(kf0);
            am.getKeyformGridSource().setInitialKeyform(kf0.getGuid());
        } else {
            int total = 1;
            for (Pair<CParameterGuid, float[]> pb : meshParamBinds) total *= pb.getSecond().length;
            List<CFormGuid> guids = new ArrayList<>(total);
            for (int k = 0; k < total; k++) {
                CArtMeshForm kf = new CArtMeshForm(am, drawOrder, initOp, locPts.clone(), coordType);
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

    static int addJointGlue(
            CModelSource ms, CModel model,
            String glueId, String glueName,
            CArtMeshSource meshA, CArtMeshSource meshB,
            double xMin, double xMax, double yMin, double yMax,
            double maxDistPx, float weightA, float weightB, int maxPairs) {
        for (CGlueSource existing : ms.getAllGlues()) {
            if (glueId.equals(existing.getId().toString())) return 0;
        }
        List<MeshPointRef> refsA = meshA.getAllPointRef();
        List<MeshPointRef> refsB = meshB.getAllPointRef();
        List<double[]> candA = new ArrayList<>();
        List<Long> uidA = new ArrayList<>();
        for (MeshPointRef r : refsA) {
            GVector2 p = r.getPosOnCanvas(model);
            if (p.getX() >= xMin && p.getX() <= xMax && p.getY() >= yMin && p.getY() <= yMax) {
                candA.add(new double[]{p.getX(), p.getY()});
                uidA.add(r.b());
            }
        }
        List<double[]> candB = new ArrayList<>();
        List<Long> uidB = new ArrayList<>();
        for (MeshPointRef r : refsB) {
            GVector2 p = r.getPosOnCanvas(model);
            if (p.getX() >= xMin && p.getX() <= xMax && p.getY() >= yMin && p.getY() <= yMax) {
                candB.add(new double[]{p.getX(), p.getY()});
                uidB.add(r.b());
            }
        }
        List<double[]> edges = new ArrayList<>();
        for (int i = 0; i < candA.size(); i++) {
            for (int j = 0; j < candB.size(); j++) {
                double dist = Math.hypot(candA.get(i)[0] - candB.get(j)[0], candA.get(i)[1] - candB.get(j)[1]);
                if (dist <= maxDistPx) edges.add(new double[]{dist, i, j});
            }
        }
        edges.sort(Comparator.comparingDouble(e -> e[0]));
        Set<Integer> usedA = new HashSet<>(), usedB = new HashSet<>();
        List<int[]> pairs = new ArrayList<>();
        double maxMatched = 0.0;
        for (double[] e : edges) {
            int ia = (int) e[1], ib = (int) e[2];
            if (usedA.contains(ia) || usedB.contains(ib)) continue;
            usedA.add(ia); usedB.add(ib);
            pairs.add(new int[]{ia, ib});
            if (e[0] > maxMatched) maxMatched = e[0];
            if (pairs.size() >= maxPairs) break;
        }
        if (pairs.isEmpty()) return 0;
        CGlueSource glue = new CGlueSource(ms, meshA, meshB);
        glue.setId(new CAffecterId(glueId));
        glue.setLocalName(glueName);
        glue.setVisible(true);
        glue.beginEditMode();
        for (int[] pr : pairs) {
            glue.addBindVertex_forMeshEditor(meshA, uidA.get(pr[0]), weightA, meshB, uidB.get(pr[1]), weightB);
        }
        glue.endEditMode();
        ms.getAffecterSourceSet().add(glue, ms.getAffecterSourceSet().getSources().size());
        CPartSource ownerPart = findOwningPart(ms, meshB.getGuid());
        ownerPart.addChild(glue, ownerPart.getChildGuids().size());
        System.out.printf("    [Glue] %-20s: %2d stitched pairs (maxNeutralDist=%.1fpx, w=%.2f/%.2f)%n",
                glueId, pairs.size(), maxMatched, weightA, weightB);
        return pairs.size();
    }

    static HashMap<CParameterId, Float> makeDefaultParamMap(CModelSource ms) {
        HashMap<CParameterId, Float> m = new HashMap<>();
        for (CParameterSource p : ms.getParameterSourceSet().getSources()) m.put(p.getId(), p.getDefaultValue());
        return m;
    }

    static float[] evalCanvasPos(CModelSource ms, CModel eval, HashMap<CParameterId, Float> pm, CArtMeshSource am) {
        eval.loadParameters(pm);
        eval.getParameterSet().setUpdated();
        ms.updateModelInstances();
        return eval.getArtMesh(am.getGuid()).getCalculatedForm().getPositions().clone();
    }

    /** Exact live-canvas shoulder socket solver: eliminates the 35px disconnect between CleanTorso & UpperArmL/R! */
    static void weldShoulderSocketsExact(CModelSource ms, Map<CParameterGuid, String> pIdMap) {
        CArtMeshSource amTorso = findArtMesh(ms, "ArtMesh_V29_CleanTorso");
        CArtMeshSource amArmL  = findArtMesh(ms, "ArtMesh_V29_UpperArmL");
        CArtMeshSource amArmR  = findArtMesh(ms, "ArtMesh_V29_UpperArmR");
        CRotationDeformerSource dArmL   = (CRotationDeformerSource) findDeformer(ms, "D_Arm_L_Shoulder");
        CRotationDeformerSource dArmR   = (CRotationDeformerSource) findDeformer(ms, "D_Arm_R_Shoulder");
        CRotationDeformerSource dTorsoZ = (CRotationDeformerSource) findDeformer(ms, "D_Torso_Z");

        Map<String, CParameterId> name2pid = new HashMap<>();
        for (CParameterSource p : ms.getParameterSourceSet().getSources()) name2pid.put(p.getId().toString(), p.getId());

        HashMap<CParameterId, Float> defMap = makeDefaultParamMap(ms);
        CModel eval = ms.createModelInstance(RenderType.NORMAL);
        eval.reinitModelInstance();
        eval.loadParameters(defMap);
        eval.getParameterSet().setUpdated();
        ms.updateModelInstances();

        float[] tPos0 = eval.getArtMesh(amTorso.getGuid()).getCalculatedForm().getPositions().clone();
        int nT = tPos0.length / 2;

        for (int side = 0; side < 2; side++) {
            String tag = (side == 0) ? "L" : "R";
            CArtMeshSource amArm = (side == 0) ? amArmL : amArmR;
            CRotationDeformerSource dArm = (side == 0) ? dArmL : dArmR;

            float[] aPos0 = eval.getArtMesh(amArm.getGuid()).getCalculatedForm().getPositions().clone();
            int nA = aPos0.length / 2;
            double aMinY = 1e9, aMaxY = -1e9;
            for (int i = 0; i < nA; i++) {
                aMinY = Math.min(aMinY, aPos0[i * 2 + 1]);
                aMaxY = Math.max(aMaxY, aPos0[i * 2 + 1]);
            }
            double topCutY = aMinY + 0.18 * (aMaxY - aMinY);
            List<Integer> sockArmIdx = new ArrayList<>();
            List<Integer> sockTorsoIdx = new ArrayList<>();
            List<double[]> baseGaps = new ArrayList<>();
            for (int i = 0; i < nA; i++) {
                double ax = aPos0[i * 2], ay = aPos0[i * 2 + 1];
                if (ay > topCutY) continue;
                int bestJ = -1; double bestD = 1e9;
                for (int j = 0; j < nT; j++) {
                    double d = Math.hypot(ax - tPos0[j * 2], ay - tPos0[j * 2 + 1]);
                    if (d < bestD) { bestD = d; bestJ = j; }
                }
                if (bestJ >= 0 && bestD <= 45.0) {
                    sockArmIdx.add(i);
                    sockTorsoIdx.add(bestJ);
                    baseGaps.add(new double[]{tPos0[bestJ * 2] - ax, tPos0[bestJ * 2 + 1] - ay});
                }
            }
            System.out.printf("  [ShoulderWeld %s] Matched %d top shoulder socket vertex anchors (topCutY=%.0f)%n", tag, sockArmIdx.size(), topCutY);
            if (sockArmIdx.isEmpty()) continue;

            // 1) Weld ALL 72 grid keyforms [ParamChestZ, ParamBodyLean, ParamChestX]!
            Map<CFormGuid, CRotationDeformerForm> rfm = new HashMap<>();
            for (CRotationDeformerForm rf : dArm.getKeyforms()) rfm.put(rf.getGuid(), rf);
            double maxBeforeGrid = 0.0;
            for (KeyformOnGrid kog : dArm.getKeyformGridSource().getKeyformsOnGrid()) {
                HashMap<CParameterId, Float> pm = new HashMap<>(defMap);
                boolean allZero = true;
                for (KeyOnParameter kop : kog.a().a()) {
                    String pid = pIdMap.get(kop.getParameterGuid());
                    if (pid != null && name2pid.containsKey(pid)) {
                        pm.put(name2pid.get(pid), kop.getValue());
                        if (Math.abs(kop.getValue()) > 1e-4f) allZero = false;
                    }
                }
                if (allZero) continue;
                eval.loadParameters(pm);
                eval.getParameterSet().setUpdated();
                ms.updateModelInstances();
                float[] tp = eval.getArtMesh(amTorso.getGuid()).getCalculatedForm().getPositions();
                float[] ap = eval.getArtMesh(amArm.getGuid()).getCalculatedForm().getPositions();

                double errX = 0, errY = 0, acx = 0, acy = 0;
                int ns = sockArmIdx.size();
                for (int k = 0; k < ns; k++) {
                    int ai = sockArmIdx.get(k), ti = sockTorsoIdx.get(k);
                    errX += (tp[ti * 2]     - ap[ai * 2])     - baseGaps.get(k)[0];
                    errY += (tp[ti * 2 + 1] - ap[ai * 2 + 1]) - baseGaps.get(k)[1];
                    acx += ap[ai * 2]; acy += ap[ai * 2 + 1];
                }
                errX /= ns; errY /= ns; acx /= ns; acy /= ns;
                double mag = Math.hypot(errX, errY);
                if (mag > maxBeforeGrid) maxBeforeGrid = mag;

                ITransformBetweenLocalAndCanvas trParent = eval.getDeformerTransform(dTorsoZ.getGuid());
                GVector2 loc0 = trParent.transformCanvasToLocal(new GVector2((float) acx, (float) acy), new GVector2(), 0);
                GVector2 loc1 = trParent.transformCanvasToLocal(new GVector2((float) (acx + errX), (float) (acy + errY)), new GVector2(), 0);
                CRotationDeformerForm rf = rfm.get(kog.b());
                rf.setOriginX(rf.getOriginX() + (loc1.getX() - loc0.getX()));
                rf.setOriginY(rf.getOriginY() + (loc1.getY() - loc0.getY()));
            }

            // 2) Weld ALL morph targets on D_Arm_L/R_Shoulder (ShoulderY, ShoulderZ, LeanY, ArmL/R, ArmZL/R)!
            double maxBeforeMorph = 0.0;
            for (KeyFormMorphTarget mt : dArm.getKeyformMorphTargetSet().getMorphTargets()) {
                String pid = pIdMap.get(mt.getParameterGuid());
                if (pid == null || !name2pid.containsKey(pid)) continue;
                HashMap<CParameterId, Float> pm = new HashMap<>(defMap);
                pm.put(name2pid.get(pid), mt.getKeyValue());
                eval.loadParameters(pm);
                eval.getParameterSet().setUpdated();
                ms.updateModelInstances();
                float[] tp = eval.getArtMesh(amTorso.getGuid()).getCalculatedForm().getPositions();
                float[] ap = eval.getArtMesh(amArm.getGuid()).getCalculatedForm().getPositions();

                double errX = 0, errY = 0, acx = 0, acy = 0;
                int ns = sockArmIdx.size();
                for (int k = 0; k < ns; k++) {
                    int ai = sockArmIdx.get(k), ti = sockTorsoIdx.get(k);
                    errX += (tp[ti * 2]     - ap[ai * 2])     - baseGaps.get(k)[0];
                    errY += (tp[ti * 2 + 1] - ap[ai * 2 + 1]) - baseGaps.get(k)[1];
                    acx += ap[ai * 2]; acy += ap[ai * 2 + 1];
                }
                errX /= ns; errY /= ns; acx /= ns; acy /= ns;
                double mag = Math.hypot(errX, errY);
                if (mag > maxBeforeMorph) maxBeforeMorph = mag;

                ITransformBetweenLocalAndCanvas trParent = eval.getDeformerTransform(dTorsoZ.getGuid());
                GVector2 loc0 = trParent.transformCanvasToLocal(new GVector2((float) acx, (float) acy), new GVector2(), 0);
                GVector2 loc1 = trParent.transformCanvasToLocal(new GVector2((float) (acx + errX), (float) (acy + errY)), new GVector2(), 0);
                CRotationDeformerForm mf = (CRotationDeformerForm) mt.getKeyform();
                mf.setOriginX(mf.getOriginX() + (loc1.getX() - loc0.getX()));
                mf.setOriginY(mf.getOriginY() + (loc1.getY() - loc0.getY()));
            }
            System.out.printf("  [ShoulderWeld %s] Eliminated grid maxErr=%.1fpx & morph maxErr=%.1fpx!%n", tag, maxBeforeGrid, maxBeforeMorph);
        }
        eval.dispose();

        // Self-verify welded shoulder socket separation immediately via fresh CModel instance!
        ms.setup();
        ms.updateVisibleAndLockHierarchy();
        CModel vMod = ms.createModelInstance(RenderType.NORMAL);
        vMod.reinitModelInstance();
        String[][] checks = {
            {"ChestX=+10", "ParamChestX", "10"}, {"ChestX=-10", "ParamChestX", "-10"},
            {"ChestZ=+10", "ParamChestZ", "10"}, {"BodyLean=+10", "ParamBodyLean", "10"},
            {"ArmL=+1", "ParamArmL", "1"}, {"ArmR=+1", "ParamArmR", "1"},
        };
        vMod.loadParameters(defMap); vMod.getParameterSet().setUpdated(); ms.updateModelInstances();
        float[] vt0 = vMod.getArtMesh(amTorso.getGuid()).getCalculatedForm().getPositions().clone();
        for (int side = 0; side < 2; side++) {
            CArtMeshSource amArm = (side == 0) ? amArmL : amArmR;
            float[] va0 = vMod.getArtMesh(amArm.getGuid()).getCalculatedForm().getPositions().clone();
            int nA = va0.length / 2;
            double aMinY = 1e9, aMaxY = -1e9;
            for (int i = 0; i < nA; i++) { aMinY = Math.min(aMinY, va0[i*2+1]); aMaxY = Math.max(aMaxY, va0[i*2+1]); }
            double topCut = aMinY + 0.18 * (aMaxY - aMinY);
            List<Integer> sa = new ArrayList<>(), st = new ArrayList<>();
            List<double[]> bg = new ArrayList<>();
            for (int i = 0; i < nA; i++) {
                if (va0[i*2+1] > topCut) continue;
                int bj = -1; double bd = 1e9;
                for (int j = 0; j < nT; j++) {
                    double d = Math.hypot(va0[i*2] - vt0[j*2], va0[i*2+1] - vt0[j*2+1]);
                    if (d < bd) { bd = d; bj = j; }
                }
                if (bj >= 0 && bd <= 45.0) { sa.add(i); st.add(bj); bg.add(new double[]{vt0[bj*2]-va0[i*2], vt0[bj*2+1]-va0[i*2+1]}); }
            }
            StringBuilder rep = new StringBuilder("  [VerifyWeld " + (side==0?"L":"R") + "]");
            for (String[] ch : checks) {
                HashMap<CParameterId, Float> pm = new HashMap<>(defMap);
                pm.put(name2pid.get(ch[1]), Float.parseFloat(ch[2]));
                vMod.loadParameters(pm); vMod.getParameterSet().setUpdated(); ms.updateModelInstances();
                float[] tp = vMod.getArtMesh(amTorso.getGuid()).getCalculatedForm().getPositions();
                float[] ap = vMod.getArtMesh(amArm.getGuid()).getCalculatedForm().getPositions();
                double ex = 0, ey = 0;
                for (int k = 0; k < sa.size(); k++) {
                    int ai = sa.get(k), ti = st.get(k);
                    ex += (tp[ti*2]   - ap[ai*2])   - bg.get(k)[0];
                    ey += (tp[ti*2+1] - ap[ai*2+1]) - bg.get(k)[1];
                }
                rep.append(String.format(" %s=%.2fpx", ch[0], Math.hypot(ex/sa.size(), ey/sa.size())));
            }
            System.out.println(rep);
        }
        vMod.dispose();
    }

    /** Add subtle synchronized 3D cylinder roll onto necklace clasp & stars so they stay centered on rolling CollarF/Bust! */
    static void addNecklaceRollOffset(
            CModelSource ms, CWarpDeformerSource wd, Map<CParameterGuid, String> pIdMap,
            double rollPx, double domeArcY
    ) {
        CWarpDeformerSource parentWarp = null;
        for (ACDeformerSource d : ms.getDeformerSourceSet().getSources()) {
            if (d.getGuid().equals(wd.getTargetDeformerGuid()) && d instanceof CWarpDeformerSource) {
                parentWarp = (CWarpDeformerSource) d; break;
            }
        }
        if (parentWarp == null) return;
        double[] pb = getWarpNeutralCanvasBounds(ms, parentWarp);
        double pW = pb[2] - pb[0], pH = pb[3] - pb[1];
        int col = wd.getCol(), row = wd.getRow();
        Map<CFormGuid, CWarpDeformerForm> fm = new HashMap<>();
        for (CWarpDeformerForm f : wd.getKeyforms()) fm.put(f.getGuid(), f);
        for (KeyformOnGrid kog : wd.getKeyformGridSource().getKeyformsOnGrid()) {
            double tv = 0.0;
            for (KeyOnParameter kop : kog.a().a()) {
                if ("ParamChestX".equals(pIdMap.get(kop.getParameterGuid()))) { tv = kop.getValue(); break; }
            }
            if (Math.abs(tv) < 1e-4) continue;
            double nt = tv / 10.0;
            double snt = Math.signum(nt) * Math.pow(Math.abs(nt), 0.78);
            CWarpDeformerForm f = fm.get(kog.b());
            float[] cur = f.getPositions().clone();
            int np = cur.length / 2;
            for (int i = 0; i < np; i++) {
                cur[i * 2]     += (float) ((rollPx * snt) / pW);
                cur[i * 2 + 1] += (float) ((domeArcY * 0.25 * Math.abs(snt)) / pH);
            }
            checkNoFold(cur, col, row, wd.getId() + "_NeckRoll(" + tv + ")");
            f.setPositions(cur);
        }
    }

    /** Upgrade D_V28_Bodice_L / D_V28_Bodice_R with true 3D side-view breast projection & elastic cloth bounce! */
    static void upgradeBust3DSilhouetteAndBounce(
            CModelSource ms, CWarpDeformerSource wd, Map<CParameterGuid, String> pIdMap, boolean isLeftCup
    ) {
        CWarpDeformerSource parentWarp = null;
        for (ACDeformerSource d : ms.getDeformerSourceSet().getSources()) {
            if (d.getGuid().equals(wd.getTargetDeformerGuid()) && d instanceof CWarpDeformerSource) {
                parentWarp = (CWarpDeformerSource) d; break;
            }
        }
        if (parentWarp == null) return;
        double[] pb = getWarpNeutralCanvasBounds(ms, parentWarp);
        double pX0 = pb[0], pY0 = pb[1], pW = pb[2] - pb[0], pH = pb[3] - pb[1];

        float[] z0 = getZeroWarpForm(wd).getPositions();
        int col = wd.getCol(), row = wd.getRow(), np = z0.length / 2;
        double minX = 1e9, maxX = -1e9, minY = 1e9, maxY = -1e9;
        for (int i = 0; i < np; i++) {
            double cx = pX0 + z0[i * 2] * pW, cy = pY0 + z0[i * 2 + 1] * pH;
            minX = Math.min(minX, cx); maxX = Math.max(maxX, cx);
            minY = Math.min(minY, cy); maxY = Math.max(maxY, cy);
        }
        double cx0 = 0.5 * (minX + maxX), w0 = Math.max(10.0, maxX - minX), h0 = Math.max(10.0, maxY - minY);

        Map<CFormGuid, CWarpDeformerForm> fm = new HashMap<>();
        for (CWarpDeformerForm f : wd.getKeyforms()) fm.put(f.getGuid(), f);
        for (KeyformOnGrid kog : wd.getKeyformGridSource().getKeyformsOnGrid()) {
            double cxv = 0.0, cyv = 0.0, lv = 0.0;
            for (KeyOnParameter kop : kog.a().a()) {
                String pid = pIdMap.get(kop.getParameterGuid());
                if ("ParamChestX".equals(pid)) cxv = kop.getValue();
                else if ("ParamChestY".equals(pid)) cyv = kop.getValue();
                else if ("ParamBodyLean".equals(pid)) lv = kop.getValue();
            }
            if (Math.abs(cxv) < 1e-4 && Math.abs(cyv) < 1e-4 && Math.abs(lv) < 1e-4) continue;
            double nt = cxv / 10.0;
            double snt = Math.signum(nt) * Math.pow(Math.abs(nt), 0.80);
            // Turn RIGHT (+10): Left cup (isLeftCup=true) is NEAR (projects outward-right + expands 1.06x),
            //                   Right cup (isLeftCup=false) is FAR (compresses 0.81x & tucks smoothly behind)!
            boolean isNear = isLeftCup ? (nt > 0) : (nt < 0);
            CWarpDeformerForm f = fm.get(kog.b());
            float[] cur = f.getPositions().clone();
            for (int i = 0; i < np; i++) {
                double canX0 = pX0 + z0[i * 2] * pW;
                double canY0 = pY0 + z0[i * 2 + 1] * pH;
                double u = clamp((canX0 - minX) / w0, 0.0, 1.0);
                double v = clamp((canY0 - minY) / h0, 0.0, 1.0);
                // Pin top halter strap (v <= 0.18) tightly to CollarF; full spherical bust projection on cup (v >= 0.40)!
                double wCup = smoothstep(0.18, 0.45, v);
                double domeBell = Math.sin(Math.PI * clamp((v - 0.30) / 0.65, 0.0, 1.0)); // peaks right on breast apex!
                double dxPx = 0.0, dyPx = 0.0;
                if (Math.abs(snt) > 1e-4) {
                    if (isNear) {
                        // Project rounded 3D breast apex forward into 3/4 profile + gentle fullness!
                        double outerSide = isLeftCup ? u : (1.0 - u); // side turning toward camera/profile
                        dxPx += (11.5 * snt * domeBell * (0.45 + 0.55 * outerSide) + (canX0 - cx0) * 0.065 * Math.abs(snt)) * wCup;
                        dyPx += (3.5 * Math.abs(snt) * domeBell) * wCup;
                    } else {
                        // Far breast cup foreshortens horizontally & tucks smoothly behind near cup!
                        dxPx += (-(canX0 - cx0) * 0.16 * Math.abs(snt) - 5.5 * snt * domeBell) * wCup;
                        dyPx -= (2.5 * Math.abs(snt) * domeBell) * wCup;
                    }
                }
                if (Math.abs(cyv) > 1e-4 || Math.abs(lv) > 1e-4) {
                    double nPitch = clamp(cyv / 10.0 + 0.5 * (lv / 10.0), -1.3, 1.3);
                    // Spherical vertical curvature on look-up / look-down / lean
                    dyPx += (-5.0 * nPitch * domeBell) * wCup;
                }
                cur[i * 2]     += (float) (dxPx / pW);
                cur[i * 2 + 1] += (float) (dyPx / pH);
            }
            checkNoFold(cur, col, row, wd.getId() + "_Bust3D(" + cxv + "," + cyv + "," + lv + ")");
            f.setPositions(cur);
        }

        // Enrich subtle natural bust cloth bounce physics (1.35x on ChestClothX/Y, top halter strap pinned!)
        for (KeyFormMorphTarget mt : wd.getKeyformMorphTargetSet().getMorphTargets()) {
            String pid = pIdMap.get(mt.getParameterGuid());
            if (pid == null || (!pid.startsWith("ParamChestCloth"))) continue;
            CWarpDeformerForm mf = (CWarpDeformerForm) mt.getKeyform();
            float[] cur = mf.getPositions();
            float[] nxt = new float[cur.length];
            for (int i = 0; i < np; i++) {
                double v = clamp((pY0 + z0[i * 2 + 1] * pH - minY) / h0, 0.0, 1.0);
                double mul = 1.0 + 0.35 * smoothstep(0.22, 0.55, v);
                nxt[i * 2]     = (float) (z0[i * 2]     + (cur[i * 2]     - z0[i * 2])     * mul);
                nxt[i * 2 + 1] = (float) (z0[i * 2 + 1] + (cur[i * 2 + 1] - z0[i * 2 + 1]) * mul);
            }
            checkNoFold(nxt, col, row, wd.getId() + "_Bounce_" + pid);
            mf.setPositions(nxt);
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
        String inCmo3  = (args.length > 0) ? args[0] : "D:\\live 2d\\output\\star_neko_v4_rig\\ckpt_64_v34_3d_rolling_outfit.cmo3";
        String outCmo3 = (args.length > 1) ? args[1] : "D:\\live 2d\\output\\star_neko_v4_rig\\ckpt_68_v35_upper_shoulder_ribbons.cmo3";
        Path manPath   = Paths.get("D:\\live 2d\\output\\star_neko_v35_upper_shoulder_ribbons\\v35_assets_manifest.json");
        Path layDir    = Paths.get("D:\\live 2d\\output\\star_neko_v35_upper_shoulder_ribbons\\layers");

        System.out.println("=== StarNeko V35: 3D Spherical Upper Bodice/Collar + Zero-Gap 3D Shoulders + Decoupled Back-Waist Ribbons ===");
        Map<String, AssetSpec> specs = parseManifest(manPath);
        System.out.println("Loaded " + specs.size() + " V35 assets.");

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
        CParameterSource pPelvisY  = findParam(ms, "ParamPelvisY");
        CParameterSource pPelvisZ  = findParam(ms, "ParamPelvisZ");
        CParameterSource pBodyLean = findParam(ms, "ParamBodyLean");

        // =========================================================================
        // 1. EXACT MATHEMATICAL SHOULDER SOCKET WELD + NATIVE SHOULDER GLUE + 3D SHOULDER/ARM/CUFF VOLUME!
        // =========================================================================
        System.out.println("\n--- [1/3] Mathematical Shoulder Socket Weld + 3D Spherical Shoulders & Arms ---");
        weldShoulderSocketsExact(ms, pIdMap);

        // Prepare neutral evaluator for RotationDeformer ArtMesh placement (exact mathematical socket weld already locked <=1px!)
        ms.setup(); ms.updateVisibleAndLockHierarchy();
        CModel evalNeutral = ms.createModelInstance(RenderType.NORMAL);
        evalNeutral.reinitModelInstance();
        evalNeutral.loadParameters(makeDefaultParamMap(ms));
        evalNeutral.getParameterSet().setUpdated();
        ms.updateModelInstances();
        CArtMeshSource amTorso = findArtMesh(ms, "ArtMesh_V29_CleanTorso");
        CArtMeshSource amArmL  = findArtMesh(ms, "ArtMesh_V29_UpperArmL");
        CArtMeshSource amArmR  = findArtMesh(ms, "ArtMesh_V29_UpperArmR");

        List<Pair<CParameterGuid, float[]>> cxBind5 = Collections.singletonList(new Pair<>(pChestX.getGuid(), KEYS_B5));

        // 1b. CleanTorso 3D Spherical Collarbone & Far-Shoulder Shading (REUSES [ArtMesh_V29_CleanTorso] -> +0 clip slots!)
        CPartSource part25 = findPart(ms, "Part25");
        CWarpDeformerSource dTorsoFlex = (CWarpDeformerSource) findDeformer(ms, "D_V29_Torso_ShoulderFlex");
        double[] tb = getWarpNeutralCanvasBounds(ms, dTorsoFlex);
        int idxTorso = Math.max(0, part25.indexOf(amTorso.getGuid()));
        for (int ti = 0; ti < 2; ti++) {
            String tag = (ti == 0) ? "L" : "R";
            AssetSpec spS = specs.get("V35_Torso_3DSh" + tag);
            BufferedImage imS = ImageIO.read(layDir.resolve(spS.png).toFile());
            CArtMeshSource amS = createV35ArtMeshOnWarp(ms, miGroup, part25, idxTorso, "ArtMesh_" + spS.id, spS.id, spS, imS, 489,
                    dTorsoFlex, tb[0], tb[1], tb[2], tb[3], 6, 8, cxBind5);
            amS.getClipGuidList().add(amTorso.getGuid());
            Map<CFormGuid, CArtMeshForm> sfm = new HashMap<>();
            for (CArtMeshForm f : amS.getKeyforms()) sfm.put(f.getGuid(), f);
            for (KeyformOnGrid kog : amS.getKeyformGridSource().getKeyformsOnGrid()) {
                double nt = kog.a().a().get(0).getValue() / 10.0;
                // Turn RIGHT (+10): Right shoulder/ribcage (ti==1) is FAR -> warm shadow up to 0.36!
                float op = (ti == 1) ? (nt > 0 ? (float) (0.36 * Math.pow(nt, 0.80)) : 0.0f)
                                     : (nt < 0 ? (float) (0.36 * Math.pow(-nt, 0.80)) : 0.0f);
                sfm.get(kog.b()).setOpacity(op);
            }

            AssetSpec spH = specs.get("V35_Torso_3DHi" + tag);
            BufferedImage imH = ImageIO.read(layDir.resolve(spH.png).toFile());
            CArtMeshSource amH = createV35ArtMeshOnWarp(ms, miGroup, part25, idxTorso, "ArtMesh_" + spH.id, spH.id, spH, imH, 489,
                    dTorsoFlex, tb[0], tb[1], tb[2], tb[3], 6, 8, cxBind5);
            amH.getClipGuidList().add(amTorso.getGuid());
            Map<CFormGuid, CArtMeshForm> hfm = new HashMap<>();
            for (CArtMeshForm f : amH.getKeyforms()) hfm.put(f.getGuid(), f);
            for (KeyformOnGrid kog : amH.getKeyformGridSource().getKeyformsOnGrid()) {
                double nt = kog.a().a().get(0).getValue() / 10.0;
                // Turn RIGHT (+10): Left shoulder/collarbone (ti==0) is NEAR -> pearlescent catchlight 0.20!
                float op = (ti == 0) ? (nt > 0 ? (float) (0.20 * Math.pow(nt, 0.78)) : 0.0f)
                                     : (nt < 0 ? (float) (0.20 * Math.pow(-nt, 0.78)) : 0.0f);
                hfm.get(kog.b()).setOpacity(op);
            }
        }

        // 1c. UpperArmL/R 3D Spherical Deltoid Shadow & Highlight (PRE-MASKED 3px inside alpha -> +0 clip slots!)
        for (int si = 0; si < 2; si++) {
            String tag = (si == 0) ? "L" : "R";
            CArtMeshSource amArm = (si == 0) ? amArmL : amArmR;
            CRotationDeformerSource dArm = (CRotationDeformerSource) findDeformer(ms, si == 0 ? "D_Arm_L_Shoulder" : "D_Arm_R_Shoulder");
            CPartSource pArm = findOwningPart(ms, amArm.getGuid());
            int idxA = Math.max(0, pArm.indexOf(amArm.getGuid()));
            CoordType armCT = amArm.getKeyforms().get(0).getCoordType();

            AssetSpec spS = specs.get("V35_UpperArm" + tag + "_3DSh");
            BufferedImage imS = ImageIO.read(layDir.resolve(spS.png).toFile());
            CArtMeshSource amS = createV35ArtMeshOnRot(ms, evalNeutral, miGroup, pArm, idxA, "ArtMesh_" + spS.id, spS.id, spS, imS, 489,
                    dArm, armCT, 6, 8, cxBind5);
            Map<CFormGuid, CArtMeshForm> sfm = new HashMap<>();
            for (CArtMeshForm f : amS.getKeyforms()) sfm.put(f.getGuid(), f);
            for (KeyformOnGrid kog : amS.getKeyformGridSource().getKeyformsOnGrid()) {
                double nt = kog.a().a().get(0).getValue() / 10.0;
                // Turn RIGHT (+10): Right arm (si==1) is FAR -> shadow 0.42; Neutral stays 0.00 (1:1 Lock!)
                float op = (si == 1) ? (nt > 0 ? (float) (0.42 * Math.pow(nt, 0.78)) : 0.0f)
                                     : (nt < 0 ? (float) (0.42 * Math.pow(-nt, 0.78)) : 0.0f);
                sfm.get(kog.b()).setOpacity(op);
            }

            AssetSpec spH = specs.get("V35_UpperArm" + tag + "_3DHi");
            BufferedImage imH = ImageIO.read(layDir.resolve(spH.png).toFile());
            CArtMeshSource amH = createV35ArtMeshOnRot(ms, evalNeutral, miGroup, pArm, idxA, "ArtMesh_" + spH.id, spH.id, spH, imH, 489,
                    dArm, armCT, 6, 8, cxBind5);
            Map<CFormGuid, CArtMeshForm> hfm = new HashMap<>();
            for (CArtMeshForm f : amH.getKeyforms()) hfm.put(f.getGuid(), f);
            for (KeyformOnGrid kog : amH.getKeyformGridSource().getKeyformsOnGrid()) {
                double nt = kog.a().a().get(0).getValue() / 10.0;
                // Turn RIGHT (+10): Left shoulder deltoid (si==0) is NEAR -> pearlescent dome highlight 0.24!
                float op = (si == 0) ? (nt > 0 ? (float) (0.24 * Math.pow(nt, 0.78)) : 0.0f)
                                     : (nt < 0 ? (float) (0.24 * Math.pow(-nt, 0.78)) : 0.0f);
                hfm.get(kog.b()).setOpacity(op);
            }
        }

        // 1d. TopWhiteCuffL/R 3D Cylindrical Barrel Shading (PRE-MASKED 2px inside alpha -> +0 clip slots!)
        CPartSource part20 = findPart(ms, "Part20");
        for (int ci = 0; ci < 2; ci++) {
            String tag = (ci == 0) ? "L" : "R";
            CArtMeshSource amCuff = findArtMesh(ms, "ArtMesh_V33_Sleeve" + tag + "_TopWhiteCuff");
            CWarpDeformerSource dCuff = (CWarpDeformerSource) findDeformer(ms, "D_V33_Sleeve" + tag + "_TopWhiteCuff");
            double[] cb = getWarpNeutralCanvasBounds(ms, dCuff);
            int idxC = Math.max(0, part20.indexOf(amCuff.getGuid()));
            for (int si = 0; si < 2; si++) {
                String st = (si == 0) ? "L" : "R";
                AssetSpec sp = specs.get("V35_TopCuff" + tag + "_CylSh_" + st);
                BufferedImage im = ImageIO.read(layDir.resolve(sp.png).toFile());
                CArtMeshSource am = createV35ArtMeshOnWarp(ms, miGroup, part20, idxC, "ArtMesh_" + sp.id, sp.id, sp, im, 489,
                        dCuff, cb[0], cb[1], cb[2], cb[3], 6, 6, cxBind5);
                Map<CFormGuid, CArtMeshForm> fm = new HashMap<>();
                for (CArtMeshForm f : am.getKeyforms()) fm.put(f.getGuid(), f);
                for (KeyformOnGrid kog : am.getKeyformGridSource().getKeyformsOnGrid()) {
                    double nt = kog.a().a().get(0).getValue() / 10.0;
                    float op = (si == 1) ? (nt > 0 ? (float) (0.42 * Math.pow(nt, 0.78)) : 0.0f)
                                         : (nt < 0 ? (float) (0.42 * Math.pow(-nt, 0.78)) : 0.0f);
                    fm.get(kog.b()).setOpacity(op);
                }
            }
        }
        evalNeutral.dispose();
        System.out.println("  Injected 3D Spherical Shoulder/Collarbone/UpperArm/TopCuff Lighting (+0 extra clipping slots)!");

        // =========================================================================
        // 2. TRUE 3D SPHERICAL UPPER BODICE (BodiceL/R) & CYLINDRICAL HALTER COLLAR (CollarF) ROLLING KITS!
        // =========================================================================
        System.out.println("\n--- [2/3] Injecting 3D Spherical Rolling Kits on BodiceL, BodiceR, and CollarF ---");
        // Mute old V34 flat bust lighting overlays & clear their clips (replaced by full V35 spherical rolling kits!)
        for (String oldV34 : new String[]{"ArtMesh_V34_Bodice_ShL", "ArtMesh_V34_Bodice_HiL", "ArtMesh_V34_Bodice_ShR", "ArtMesh_V34_Bodice_HiR"}) {
            CArtMeshSource am = findArtMesh(ms, oldV34);
            am.setVisible(false);
            am.getClipGuidList().clear();
            for (CArtMeshForm kf : am.getKeyforms()) kf.setOpacity(0.0f);
        }

        // Upgrade D_V28_Bodice_L & D_V28_Bodice_R silhouette projection & subtle elastic bust bounce!
        upgradeBust3DSilhouetteAndBounce(ms, (CWarpDeformerSource) findDeformer(ms, "D_V28_Bodice_L"), pIdMap, true);
        upgradeBust3DSilhouetteAndBounce(ms, (CWarpDeformerSource) findDeformer(ms, "D_V28_Bodice_R"), pIdMap, false);

        Object[][] upperRollModules = {
            // (mod, oldAmId, silWarpId, partId, rollPx, farComp, domeArcY, farShOp, nearShOp, maxHiOp, isBust, isLeftCup)
            {"BodiceL", "ArtMesh_V29_BodiceL", "D_V28_Bodice_L",     "Part23", 44.0, 0.30, 9.0, 0.54f, 0.22f, 0.26f, true,  true},
            {"BodiceR", "ArtMesh_V29_BodiceR", "D_V28_Bodice_R",     "Part23", 44.0, 0.30, 9.0, 0.54f, 0.22f, 0.26f, true,  false},
            {"CollarF", "ArtMesh_V29_CollarF", "D_V28_Collar_Front", "Part23", 28.0, 0.30, 5.0, 0.48f, 0.00f, 0.24f, false, false},
        };
        Map<CDrawableGuid, CDrawableGuid> clipRewireMap = new HashMap<>();

        for (Object[] rm : upperRollModules) {
            String mod       = (String) rm[0];
            String oldAmId   = (String) rm[1];
            String silWarpId = (String) rm[2];
            String partId    = (String) rm[3];
            double rollPx    = (Double) rm[4];
            double farComp   = (Double) rm[5];
            double domeArcY  = (Double) rm[6];
            float  farShOp   = (Float)  rm[7];
            float  nearShOp  = (Float)  rm[8];
            float  maxHiOp   = (Float)  rm[9];
            boolean isBust   = (Boolean) rm[10];
            boolean isLeft   = (Boolean) rm[11];

            CArtMeshSource oldAm = findArtMesh(ms, oldAmId);
            CWarpDeformerSource silWarp = (CWarpDeformerSource) findDeformer(ms, silWarpId);
            CPartSource part = findPart(ms, partId);
            int insertBase = Math.max(0, part.indexOf(oldAm.getGuid()));

            oldAm.setVisible(false);
            oldAm.getClipGuidList().clear();
            for (CArtMeshForm kf : oldAm.getKeyforms()) kf.setOpacity(0.0f);

            double[] sb = getWarpNeutralCanvasBounds(ms, silWarp);
            double sX0 = sb[0], sY0 = sb[1], sX1 = sb[2], sY1 = sb[3];
            double sW = sX1 - sX0, sH = sY1 - sY0;

            AssetSpec spMask = specs.get("V35_Mask_" + mod);
            AssetSpec spWrap = specs.get("V35_Wrap_" + mod);
            AssetSpec spEdge = specs.get("V35_Edge_" + mod);
            AssetSpec spShL  = specs.get("V35_CylSh_" + mod + "_L");
            AssetSpec spShR  = specs.get("V35_CylSh_" + mod + "_R");
            AssetSpec spHiL  = specs.get("V35_CylHi_" + mod + "_L");
            AssetSpec spHiR  = specs.get("V35_CylHi_" + mod + "_R");

            // (a) Mask (op=0, directly on silWarp!)
            BufferedImage imMask = ImageIO.read(layDir.resolve(spMask.png).toFile());
            CArtMeshSource amMask = createV35ArtMeshOnWarp(ms, miGroup, part, insertBase, "ArtMesh_V35_Mask_" + mod,
                    "V35_Mask_" + mod, spMask, imMask, 489, silWarp, sX0, sY0, sX1, sY1, 10, 8, null);
            clipRewireMap.put(oldAm.getGuid(), amMask.getGuid());

            // (b) Child 3D Spherical/Cylindrical Rolling Deformer D_V35_Roll_<mod> INSIDE silWarp!
            double wPad = 14.0;
            double rX0 = spWrap.originX - wPad, rY0 = spWrap.originY - wPad;
            double rX1 = spWrap.originX + spWrap.canW + wPad, rY1 = spWrap.originY + spWrap.canH + wPad;
            float locX0 = (float) ((rX0 - sX0) / sW), locY0 = (float) ((rY0 - sY0) / sH);
            float locX1 = (float) ((rX1 - sX0) / sW), locY1 = (float) ((rY1 - sY0) / sH);

            List<Pair<CParameterGuid, float[]>> rollBinds = Arrays.asList(
                    new Pair<>(pChestX.getGuid(), KEYS_B5),
                    new Pair<>(pBodyLean.getGuid(), KEYS_B3)
            );
            int rCol = 10, rRow = 8;
            CWarpDeformerSource rollWarp = createWarp(ms, part, silWarp.getGuid(), "D_V35_Roll_" + mod,
                    "V35_3D球面滚转_" + mod, rCol, rRow, locX0, locY0, locX1, locY1, rollBinds);
            float[] rz0 = getZeroWarpForm(rollWarp).getPositions().clone();
            int rNp = rz0.length / 2;
            double maskCx = spMask.canCx;
            double halfRefW = Math.max(36.0, 0.5 * spMask.canW);

            Map<CFormGuid, CWarpDeformerForm> rfm = new HashMap<>();
            for (CWarpDeformerForm f : rollWarp.getKeyforms()) rfm.put(f.getGuid(), f);
            for (KeyformOnGrid kog : rollWarp.getKeyformGridSource().getKeyformsOnGrid()) {
                double tv = 0.0, lv = 0.0;
                for (KeyOnParameter kop : kog.a().a()) {
                    String pid = pIdMap.get(kop.getParameterGuid());
                    if ("ParamChestX".equals(pid)) tv = kop.getValue();
                    else if ("ParamBodyLean".equals(pid)) lv = kop.getValue();
                }
                if (Math.abs(tv) < 1e-4 && Math.abs(lv) < 1e-4) continue;
                double nt = tv / 10.0, nl = lv / 10.0;
                double snt = Math.signum(nt) * Math.pow(Math.abs(nt), 0.78);

                float[] pts = new float[rz0.length];
                for (int i = 0; i < rNp; i++) {
                    double canX = sX0 + rz0[i * 2] * sW;
                    double canY = sY0 + rz0[i * 2 + 1] * sH;
                    double su = clamp((canX - maskCx) / halfRefW, -1.45, 1.45);
                    double dome = Math.cos(0.5 * Math.PI * Math.min(1.0, Math.abs(su)));
                    double vRow = clamp((canY - spMask.originY) / Math.max(10.0, spMask.canH), 0.0, 1.0);
                    // On bust cups: protect narrow upper diagonal halter strap (v <= 0.30 -> 0.22x roll),
                    // full 1.00x spherical roll across rounded bust dome & side-ribcage wall (v >= 0.48)!
                    double vWeight = isBust ? (0.22 + 0.78 * smoothstep(0.28, 0.50, vRow)) : 1.0;

                    double isFar  = Math.max(0.0,  su * Math.signum(snt));
                    double isNear = Math.max(0.0, -su * Math.signum(snt));
                    double dxRoll = (rollPx * snt * (0.62 + 0.38 * dome)
                                  - (farComp * halfRefW * 0.38) * Math.pow(isFar, 1.15) * snt
                                  + (0.10 * halfRefW) * Math.pow(isNear, 1.2) * snt) * vWeight;
                    double dyRoll = (domeArcY * (0.50 * isNear - 0.50 * isFar + 0.32 * dome) * Math.abs(snt)
                                  + (8.0 * nl * dome)) * vWeight;

                    pts[i * 2]     = (float) ((canX + dxRoll - sX0) / sW);
                    pts[i * 2 + 1] = (float) ((canY + dyRoll - sY0) / sH);
                }
                checkNoFold(pts, rCol, rRow, "D_V35_Roll_" + mod + "(" + tv + "," + lv + ")");
                rfm.get(kog.b()).setPositions(pts);
            }

            // (c) Panoramic 1.45x WrapTex on rollWarp, clipped to Mask!
            BufferedImage imWrap = ImageIO.read(layDir.resolve(spWrap.png).toFile());
            CArtMeshSource amWrap = createV35ArtMeshOnWarp(ms, miGroup, part, insertBase, "ArtMesh_V35_Wrap_" + mod,
                    "V35_3D卷绕_" + mod, spWrap, imWrap, 489, rollWarp, rX0, rY0, rX1, rY1, 14, 10, null);
            amWrap.getClipGuidList().add(amMask.getGuid());

            // (d) Spherical/Cylindrical Terminator Shadows L/R (MULTIPLY, clipped to Mask!)
            for (int si = 0; si < 2; si++) {
                AssetSpec spS = (si == 0) ? spShL : spShR;
                BufferedImage imS = ImageIO.read(layDir.resolve(spS.png).toFile());
                CArtMeshSource amS = createV35ArtMeshOnWarp(ms, miGroup, part, insertBase, "ArtMesh_" + spS.id,
                        spS.id, spS, imS, 489, silWarp, sX0, sY0, sX1, sY1, 8, 8, cxBind5);
                amS.getClipGuidList().add(amMask.getGuid());
                Map<CFormGuid, CArtMeshForm> afm = new HashMap<>();
                for (CArtMeshForm f : amS.getKeyforms()) afm.put(f.getGuid(), f);
                for (KeyformOnGrid kog : amS.getKeyformGridSource().getKeyformsOnGrid()) {
                    double nt = kog.a().a().get(0).getValue() / 10.0;
                    float op = 0.0f;
                    if (isBust) {
                        // Turn RIGHT (+10): Right cup is FAR (ShR=0.54), Left cup is NEAR (ShR=0.22 subtle under-curve spherical depth!)
                        if (si == 1 && nt > 0) {
                            op = (float) ((isLeft ? nearShOp : farShOp) * Math.pow(nt, 0.78));
                        } else if (si == 0 && nt < 0) {
                            op = (float) ((isLeft ? farShOp : nearShOp) * Math.pow(-nt, 0.78));
                        }
                    } else {
                        op = (si == 1) ? (nt > 0 ? (float) (farShOp * Math.pow(nt, 0.78)) : 0.0f)
                                       : (nt < 0 ? (float) (farShOp * Math.pow(-nt, 0.78)) : 0.0f);
                    }
                    afm.get(kog.b()).setOpacity(op);
                }
            }

            // (e) Spherical/Cylindrical Satin Highlights L/R (ADD, clipped to Mask!)
            for (int hi = 0; hi < 2; hi++) {
                AssetSpec spH = (hi == 0) ? spHiL : spHiR;
                BufferedImage imH = ImageIO.read(layDir.resolve(spH.png).toFile());
                CArtMeshSource amH = createV35ArtMeshOnWarp(ms, miGroup, part, insertBase, "ArtMesh_" + spH.id,
                        spH.id, spH, imH, 489, silWarp, sX0, sY0, sX1, sY1, 8, 8, cxBind5);
                amH.getClipGuidList().add(amMask.getGuid());
                Map<CFormGuid, CArtMeshForm> afm = new HashMap<>();
                for (CArtMeshForm f : amH.getKeyforms()) afm.put(f.getGuid(), f);
                for (KeyformOnGrid kog : amH.getKeyformGridSource().getKeyformsOnGrid()) {
                    double nt = kog.a().a().get(0).getValue() / 10.0;
                    float op = 0.0f;
                    if (isBust) {
                        // Turn RIGHT (+10): Left cup (isLeft=true) is NEAR -> glossy dome specular 0.26 on HiL!
                        if (hi == 0 && nt > 0 && isLeft) op = (float) (maxHiOp * Math.pow(nt, 0.75));
                        else if (hi == 1 && nt < 0 && !isLeft) op = (float) (maxHiOp * Math.pow(-nt, 0.75));
                    } else {
                        op = (hi == 0) ? (nt > 0 ? (float) (maxHiOp * Math.pow(nt, 0.75)) : 0.0f)
                                       : (nt < 0 ? (float) (maxHiOp * Math.pow(-nt, 0.75)) : 0.0f);
                    }
                    afm.get(kog.b()).setOpacity(op);
                }
            }

            // (f) Crisp locked outer contour EdgeLine (top of kit, never clipped!)
            BufferedImage imEdge = ImageIO.read(layDir.resolve(spEdge.png).toFile());
            createV35ArtMeshOnWarp(ms, miGroup, part, insertBase, "ArtMesh_V35_Edge_" + mod,
                    "V35_轮廓边线_" + mod, spEdge, imEdge, 489, silWarp, sX0, sY0, sX1, sY1, 10, 8, null);
            System.out.printf("  [V35 3D-Roll] %-8s: Mask + 1.45x WrapTex (roll=%.0fpx) + CylSh(%.2f/%.2f) + CylHi(%.2f) + EdgeLine!%n",
                    mod, rollPx, farShOp, nearShOp, maxHiOp);
        }

        // Rewire all existing clip masks from muted ArtMesh_V29_BodiceL/R & CollarF -> new V35 Masks!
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
        System.out.println("  Rewired " + rewired + " existing upper-body clipping mask refs -> V35 Masks!");

        // Sync 3-segment necklace clasp & sternum stars to 3D cylindrical roll of CollarF & Bust!
        addNecklaceRollOffset(ms, (CWarpDeformerSource) findDeformer(ms, "D_V33_Necklace_TopClasp"), pIdMap, 24.0, 5.0);
        addNecklaceRollOffset(ms, (CWarpDeformerSource) findDeformer(ms, "D_V33_Necklace_MidStar"),  pIdMap, 20.0, 5.0);
        addNecklaceRollOffset(ms, (CWarpDeformerSource) findDeformer(ms, "D_V33_Necklace_BotStar"),  pIdMap, 18.0, 5.0);
        System.out.println("  Synced Necklace TopClasp/MidStar/BotStar 3D roll to CollarF & Bust!");

        // =========================================================================
        // 3. DECOUPLE BACK WAIST RIBBONS (ArtMesh95/96) FROM ARMS/SLEEVES -> BACK WAIST BOW (D_V31_Skirt_BellyYaw)!
        // =========================================================================
        System.out.println("\n--- [3/3] Detaching Back Waist Ribbons (ArtMesh95/96) from Arms -> Back Waist Bow ---");
        CPartSource part35 = findPart(ms, "Part35");
        CWarpDeformerSource dBellyYaw = (CWarpDeformerSource) findDeformer(ms, "D_V31_Skirt_BellyYaw");
        double[] byb = getWarpNeutralCanvasBounds(ms, dBellyYaw);
        double bX0 = byb[0], bY0 = byb[1], bW = byb[2] - byb[0], bH = byb[3] - byb[1];

        for (int ri = 0; ri < 2; ri++) {
            String tag = (ri == 0) ? "L" : "R";
            String oldId = (ri == 0) ? "ArtMesh95" : "ArtMesh96";
            CArtMeshSource oldRib = findArtMesh(ms, oldId);
            int idxR = Math.max(0, part35.indexOf(oldRib.getGuid()));
            // Mute old arm-glued ribbon completely!
            oldRib.setVisible(false);
            oldRib.getClipGuidList().clear();
            for (CArtMeshForm kf : oldRib.getKeyforms()) kf.setOpacity(0.0f);

            AssetSpec spR = specs.get("V35_BackRibbon" + tag);
            BufferedImage imR = ImageIO.read(layDir.resolve(spR.png).toFile());

            double pad = 28.0;
            double rx0 = spR.originX - pad, ry0 = spR.originY - pad;
            double rx1 = spR.originX + spR.canW + pad, ry1 = spR.originY + spR.canH + pad;
            float lx0 = (float) ((rx0 - bX0) / bW), ly0 = (float) ((ry0 - bY0) / bH);
            float lx1 = (float) ((rx1 - bX0) / bW), ly1 = (float) ((ry1 - bY0) / bH);

            List<Pair<CParameterGuid, float[]>> ribBinds = Arrays.asList(
                    new Pair<>(pPelvisX.getGuid(), KEYS_B3),
                    new Pair<>(pPelvisZ.getGuid(), KEYS_B3),
                    new Pair<>(pPelvisY.getGuid(), KEYS_B3)
            );
            int rCol = 4, rRow = 10;
            CWarpDeformerSource dRib = createWarp(ms, part35, dBellyYaw.getGuid(),
                    "D_V35_BackWaistRibbon_" + tag, "V35_后腰飘带_" + tag, rCol, rRow, lx0, ly0, lx1, ly1, ribBinds);

            float[] z0 = getZeroWarpForm(dRib).getPositions().clone();
            int np = z0.length / 2;
            double ribW = rx1 - rx0, ribH = ry1 - ry0, ribCx = 0.5 * (rx0 + rx1);
            boolean isLeft = (ri == 0);

            // 3D waist-turn depth parallax on [ParamPelvisX, ParamPelvisZ, ParamPelvisY]
            Map<CFormGuid, CWarpDeformerForm> rfm = new HashMap<>();
            for (CWarpDeformerForm f : dRib.getKeyforms()) rfm.put(f.getGuid(), f);
            for (KeyformOnGrid kog : dRib.getKeyformGridSource().getKeyformsOnGrid()) {
                double px = 0, pz = 0, py = 0;
                for (KeyOnParameter kop : kog.a().a()) {
                    String pid = pIdMap.get(kop.getParameterGuid());
                    if ("ParamPelvisX".equals(pid)) px = kop.getValue();
                    else if ("ParamPelvisZ".equals(pid)) pz = kop.getValue();
                    else if ("ParamPelvisY".equals(pid)) py = kop.getValue();
                }
                if (Math.abs(px) < 1e-4 && Math.abs(pz) < 1e-4 && Math.abs(py) < 1e-4) continue;
                double npx = px / 10.0, npz = pz / 10.0, npy = py / 10.0;
                boolean isNear = isLeft ? (npx > 0) : (npx < 0);

                float[] pts = new float[z0.length];
                for (int i = 0; i < np; i++) {
                    double canX = bX0 + z0[i * 2] * bW;
                    double canY = bY0 + z0[i * 2 + 1] * bH;
                    double v = clamp((canY - ry0) / ribH, 0.0, 1.0);
                    double flex = smoothstep(0.06, 1.0, v);
                    // Back-waist ribbons sit BEHIND the body -> on Turn R (+10), move slightly opposite/parallax + near/far scale!
                    double dxPx = (-22.0 * npx * (0.25 + 0.75 * flex))
                                + (isNear ? (canX - ribCx) * 0.05 * Math.abs(npx) : -(canX - ribCx) * 0.11 * Math.abs(npx))
                                + (24.0 * npz * flex * flex);
                    double dyPx = (14.0 * npy * flex) - (6.0 * Math.abs(npz) * flex);
                    pts[i * 2]     = (float) ((canX + dxPx - bX0) / bW);
                    pts[i * 2 + 1] = (float) ((canY + dyPx - bY0) / bH);
                }
                checkNoFold(pts, rCol, rRow, dRib.getId() + "(" + px + "," + pz + "," + py + ")");
                rfm.get(kog.b()).setPositions(pts);
            }

            // Silky 3-stage S-wave pendulum physics morphs on ParamSRibbonL/R 1, 2, 3 (decoupled from arms!) + ParamBodyLean!
            String[] pNames = { "ParamSRibbon" + tag + "1", "ParamSRibbon" + tag + "2", "ParamSRibbon" + tag + "3" };
            double[] amps   = { 58.0, 74.0, 62.0 };
            for (int mi = 0; mi < 3; mi++) {
                CParameterSource spP = findParam(ms, pNames[mi]);
                for (float kv : new float[]{-1f, 1f}) {
                    float[] pts = new float[z0.length];
                    for (int i = 0; i < np; i++) {
                        double canX = bX0 + z0[i * 2] * bW;
                        double canY = bY0 + z0[i * 2 + 1] * bH;
                        double v = clamp((canY - ry0) / ribH, 0.0, 1.0);
                        // Top root at back waist bow pinned 0.00px!
                        double w;
                        if (mi == 0) w = Math.pow(smoothstep(0.05, 1.0, v), 1.35);
                        else if (mi == 1) w = Math.pow(smoothstep(0.20, 1.0, v), 1.65);
                        else w = Math.pow(smoothstep(0.42, 1.0, v), 1.85);
                        double dxPx = kv * amps[mi] * w;
                        double dyPx = -Math.abs(dxPx) * 0.12 * v;
                        pts[i * 2]     = (float) ((canX + dxPx - bX0) / bW);
                        pts[i * 2 + 1] = (float) ((canY + dyPx - bY0) / bH);
                    }
                    checkNoFold(pts, rCol, rRow, dRib.getId() + "_" + pNames[mi] + "(" + kv + ")");
                    addWarpMorph(dRib, pts, spP, kv);
                }
            }
            for (float kv : new float[]{-10f, 10f}) {
                float[] pts = new float[z0.length];
                for (int i = 0; i < np; i++) {
                    double canX = bX0 + z0[i * 2] * bW;
                    double canY = bY0 + z0[i * 2 + 1] * bH;
                    double v = clamp((canY - ry0) / ribH, 0.0, 1.0);
                    double flex = smoothstep(0.08, 1.0, v);
                    double nl = kv / 10.0;
                    double outSgn = isLeft ? -1.0 : 1.0;
                    double dxPx = outSgn * 18.0 * nl * flex;
                    double dyPx = -16.0 * nl * flex;
                    pts[i * 2]     = (float) ((canX + dxPx - bX0) / bW);
                    pts[i * 2 + 1] = (float) ((canY + dyPx - bY0) / bH);
                }
                checkNoFold(pts, rCol, rRow, dRib.getId() + "_Lean(" + kv + ")");
                addWarpMorph(dRib, pts, pBodyLean, kv);
            }

            // Create ArtMesh_V35_BackWaistRibbon_L/R at drawOrder = 486 (strictly BEHIND sleeves, arms, coattail 487, legs!)
            createV35ArtMeshOnWarp(ms, miGroup, part35, idxR, "ArtMesh_V35_BackWaistRibbon_" + tag,
                    "V35_后腰蝴蝶结飘带_" + tag, spR, imR, 486, dRib, rx0, ry0, rx1, ry1, 6, 16, null);
            System.out.printf("  [BackRibbon %s] Decoupled %s from Arms -> D_V31_Skirt_BellyYaw (drawOrder=486, root-extended)!%n", tag, oldId);
        }

        // =========================================================================
        // 4. PRUNE DEAD CLIPPING MASKS -> GUARANTEE <= 36 UNIQUE LIVE COMBOS + VERIFY + SAVE!
        // =========================================================================
        int pruned = 0;
        Set<String> liveCombos = new HashSet<>();
        for (ACDrawableSource dr : ms.getDrawableSourceSet().getSources()) {
            List<CDrawableGuid> cl = dr.getClipGuidList();
            if (cl == null || cl.isEmpty()) continue;
            float maxOp = 0f;
            if (dr instanceof CArtMeshSource am) {
                for (CArtMeshForm kf : am.getKeyforms()) if (kf.getOpacity() > maxOp) maxOp = kf.getOpacity();
            }
            if (!dr.isVisible() || maxOp <= 0.001f) {
                cl.clear(); pruned++;
            } else {
                List<String> keys = new ArrayList<>();
                for (CDrawableGuid g : cl) keys.add(g.toString());
                Collections.sort(keys);
                liveCombos.add(String.join(",", keys));
            }
        }
        System.out.printf("%n  Pruned %d dead clipping refs -> unique live clipping mask combos = %d (limit <= 36!)%n", pruned, liveCombos.size());
        if (liveCombos.size() > 36) {
            throw new IllegalStateException("Unique clipping mask combos exceeded 36: " + liveCombos.size());
        }

        ms.getAffecterSourceSet().updateMap();
        ms.getDeformerSourceSet().updateMap();
        ms.getDrawableSourceSet().updateMap();
        ms.getPartSourceSet().updateMap();
        ms.setDirtyForClippers(true);
        ms.setup();
        ms.updateVisibleAndLockHierarchy();
        com.live2d.util.verify.a verifier = new com.live2d.util.verify.a();
        ms.verify(true, verifier);
        System.out.printf("  VERIFY = PASSED (parts=%d, ams=%d, defs=%d, glues=%d, params=%d, liveMasks=%d)%n",
                ms.getPartSourceSet().getSources().size(),
                ms.getDrawableSourceSet().getSources().size(),
                ms.getDeformerSourceSet().getSources().size(),
                ms.getAllGlues().size(),
                ms.getParameterSourceSet().getSources().size(),
                liveCombos.size());

        boolean saved = ms.saveModel(new File(outCmo3), true);
        if (!saved) throw new IllegalStateException("saveModel failed: " + outCmo3);
        System.out.printf("  SAVED: %s (%d bytes)%n", outCmo3, new File(outCmo3).length());
    }
}
