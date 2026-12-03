package starnekov12;

import com.live2d.cubism.doc.model.ACForm;
import com.live2d.cubism.doc.model.CModel;
import com.live2d.cubism.doc.model.CModelSource;
import com.live2d.cubism.doc.model.deformer.ACDeformer;
import com.live2d.cubism.doc.model.deformer.ACDeformerSource;
import com.live2d.cubism.doc.model.deformer.rotation.CRotationDeformer;
import com.live2d.cubism.doc.model.deformer.rotation.CRotationDeformerForm;
import com.live2d.cubism.doc.model.deformer.rotation.CRotationDeformerSource;
import com.live2d.cubism.doc.model.deformer.warp.CWarpDeformer;
import com.live2d.cubism.doc.model.deformer.warp.CWarpDeformerForm;
import com.live2d.cubism.doc.model.deformer.warp.CWarpDeformerSource;
import com.live2d.cubism.doc.model.drawable.ACDrawableSource;
import com.live2d.cubism.doc.model.drawable.artMesh.CArtMeshSource;
import com.live2d.cubism.doc.model.interpolator.KeyOnParameter;
import com.live2d.cubism.doc.model.interpolator.KeyformBindingSource;
import com.live2d.cubism.doc.model.interpolator.KeyformGridSource;
import com.live2d.cubism.doc.model.interpolator.KeyformOnGrid;
import com.live2d.cubism.doc.model.morphTarget.KeyFormMorphTarget;
import com.live2d.cubism.doc.model.param.CParameterSource;
import com.live2d.graphics3d.rendering.RenderType;
import com.live2d.type.CDeformerGuid;
import com.live2d.type.CParameterGuid;

import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.*;

/**
 * Profiles ALL WarpDeformers (270) and RotationDeformers (23) in a .cmo3 file:
 *  - Exact neutral canvas bounding box [x0, y0, x1, y1] or pivot (cx, cy, angle, scale)
 *  - Parent/child deformer and ArtMesh membership
 *  - Exact keyform breakpoints for every bound parameter
 *  - Measured 9-zone (top/mid/bot, left/center/right, scale, max_disp) deltas in both
 *    canvas pixels and dimensionless % of Warp W/H for every single-axis extreme & MorphTarget.
 */
public class StarNekoV36_DumpWarpDetails {

    private static String esc(String s) {
        if (s == null) return "";
        StringBuilder sb = new StringBuilder(s.length() + 8);
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            switch (c) {
                case '"' -> sb.append("\\\"");
                case '\\' -> sb.append("\\\\");
                case '\n' -> sb.append("\\n");
                case '\r' -> sb.append("\\r");
                case '\t' -> sb.append("\\t");
                default -> {
                    if (c < 0x20) sb.append(String.format("\\u%04x", (int) c));
                    else sb.append(c);
                }
            }
        }
        return sb.toString();
    }

    private static String jsonStrList(List<String> items) {
        StringBuilder sb = new StringBuilder("[");
        for (int i = 0; i < items.size(); i++) {
            if (i > 0) sb.append(", ");
            sb.append("\"").append(esc(items.get(i))).append("\"");
        }
        sb.append("]");
        return sb.toString();
    }

    private static double[] bbox(float[] pts) {
        double minX = Double.POSITIVE_INFINITY, minY = Double.POSITIVE_INFINITY;
        double maxX = Double.NEGATIVE_INFINITY, maxY = Double.NEGATIVE_INFINITY;
        for (int i = 0; i < pts.length; i += 2) {
            double x = pts[i], y = pts[i + 1];
            if (x < minX) minX = x;
            if (y < minY) minY = y;
            if (x > maxX) maxX = x;
            if (y > maxY) maxY = y;
        }
        return new double[]{minX, minY, maxX, maxY, maxX - minX, maxY - minY};
    }

    /**
     * Transform local deformer positions into canvas space using parent's neutral transform
     * (or identity if no parent).
     */
    private static float[] toCanvas(CModel model, CDeformerGuid parentGuid, float[] localPts) {
        if (localPts == null) return null;
        float[] out = Arrays.copyOf(localPts, localPts.length);
        if (parentGuid == null) return out;
        ACDeformer parent = model.getDeformer(parentGuid);
        if (parent instanceof CWarpDeformer pwd) {
            pwd.transformLocalToCanvas(out, out, out.length / 2, 0, 2);
        } else if (parent instanceof CRotationDeformer prd) {
            prd.transformLocalToCanvas(out, out, out.length / 2, 0, 2);
        }
        return out;
    }

    private static String formatWarpDeltaJson(
            String label, float keyVal,
            float[] baseCanvas, float[] keyCanvas,
            int cols, int rows, double baseW, double baseH) {
        int nPts = Math.min(baseCanvas.length, keyCanvas.length) / 2;
        if (nPts == 0) return null;
        double[] b0 = bbox(baseCanvas);
        double[] b1 = bbox(keyCanvas);
        double dcx = ((b1[0] + b1[2]) * 0.5) - ((b0[0] + b0[2]) * 0.5);
        double dcy = ((b1[1] + b1[3]) * 0.5) - ((b0[1] + b0[3]) * 0.5);
        double sx = b0[4] > 1e-3 ? b1[4] / b0[4] : 1.0;
        double sy = b0[5] > 1e-3 ? b1[5] / b0[5] : 1.0;

        int stride = cols + 1;
        int midR = rows / 2;
        int midC = cols / 2;
        double topDx = 0, topDy = 0, midDx = 0, midDy = 0, botDx = 0, botDy = 0;
        double leftDx = 0, leftDy = 0, rightDx = 0, rightDy = 0;
        int topN = 0, midN = 0, botN = 0, leftN = 0, rightN = 0;
        double maxDisp = 0;

        for (int r = 0; r <= rows; r++) {
            for (int c = 0; c <= cols; c++) {
                int idx = r * stride + c;
                if (idx >= nPts) continue;
                double dx = keyCanvas[idx * 2] - baseCanvas[idx * 2];
                double dy = keyCanvas[idx * 2 + 1] - baseCanvas[idx * 2 + 1];
                double d = Math.hypot(dx, dy);
                if (d > maxDisp) maxDisp = d;
                if (r == 0) { topDx += dx; topDy += dy; topN++; }
                if (r == midR) { midDx += dx; midDy += dy; midN++; }
                if (r == rows) { botDx += dx; botDy += dy; botN++; }
                if (c == 0) { leftDx += dx; leftDy += dy; leftN++; }
                if (c == cols) { rightDx += dx; rightDy += dy; rightN++; }
            }
        }
        if (topN > 0) { topDx /= topN; topDy /= topN; }
        if (midN > 0) { midDx /= midN; midDy /= midN; }
        if (botN > 0) { botDx /= botN; botDy /= botN; }
        if (leftN > 0) { leftDx /= leftN; leftDy /= leftN; }
        if (rightN > 0) { rightDx /= rightN; rightDy /= rightN; }

        double pctX = baseW > 1.0 ? (dcx / baseW) * 100.0 : 0.0;
        double pctY = baseH > 1.0 ? (dcy / baseH) * 100.0 : 0.0;
        double diag = Math.hypot(baseW, baseH);
        double maxPct = diag > 1.0 ? (maxDisp / diag) * 100.0 : 0.0;

        return String.format(Locale.US,
                "{\"param\": \"%s\", \"val\": %.3f, \"center_dxy\": [%.1f, %.1f], \"center_pct\": [%.1f, %.1f], " +
                "\"scale_xy\": [%.3f, %.3f], \"top_dxy\": [%.1f, %.1f], \"mid_dxy\": [%.1f, %.1f], \"bot_dxy\": [%.1f, %.1f], " +
                "\"left_dxy\": [%.1f, %.1f], \"right_dxy\": [%.1f, %.1f], \"max_px\": %.1f, \"max_pct\": %.1f}",
                esc(label), keyVal, dcx, dcy, pctX, pctY, sx, sy,
                topDx, topDy, midDx, midDy, botDx, botDy, leftDx, leftDy, rightDx, rightDy, maxDisp, maxPct);
    }

    private static String formatRotDeltaJson(
            String label, float keyVal,
            CRotationDeformerForm baseF, CRotationDeformerForm keyF) {
        double dox = keyF.getOriginX() - baseF.getOriginX();
        double doy = keyF.getOriginY() - baseF.getOriginY();
        double dang = keyF.getAngle() - baseF.getAngle();
        double dsc = baseF.getScale() > 1e-4 ? keyF.getScale() / baseF.getScale() : 1.0;
        return String.format(Locale.US,
                "{\"param\": \"%s\", \"val\": %.3f, \"d_origin\": [%.1f, %.1f], \"d_angle\": %.2f, \"scale_ratio\": %.4f}",
                esc(label), keyVal, dox, doy, dang, dsc);
    }

    public static void main(String[] args) {
        try {
            File cmo3File = new File(args[0]);
            File outFile = new File(args[1]);
            outFile.getParentFile().mkdirs();

            CModelSource ms = CModelSource.Companion.a(cmo3File, false);
            ms.setup();
            ms.updateVisibleAndLockHierarchy();
            int cw = ms.getCanvas().getPixelWidth();
            int ch = ms.getCanvas().getPixelHeight();

            CModel model = ms.createModelInstance(RenderType.NORMAL);
            List<ACDeformerSource> deformers = ms.getAllDeformers();

            Map<String, String> defGuidToId = new HashMap<>();
            Map<String, List<String>> childDefs = new HashMap<>();
            Map<String, List<String>> childMeshes = new HashMap<>();
            for (ACDeformerSource d : deformers) {
                String id = d.getId().toString();
                defGuidToId.put(d.getGuid().toString(), id);
                childDefs.put(id, new ArrayList<>());
                childMeshes.put(id, new ArrayList<>());
            }
            for (ACDeformerSource d : deformers) {
                CDeformerGuid pg = d.getTargetDeformerGuid();
                if (pg != null) {
                    String pid = defGuidToId.get(pg.toString());
                    if (pid != null) childDefs.get(pid).add(d.getId().toString());
                }
            }
            for (ACDrawableSource ds : ms.getDrawableSourceSet().getSources()) {
                if (!(ds instanceof CArtMeshSource am)) continue;
                CDeformerGuid pg = am.getTargetDeformerGuid();
                if (pg != null) {
                    String pid = defGuidToId.get(pg.toString());
                    if (pid != null) {
                        String nm = am.getNameOrIdString();
                        childMeshes.get(pid).add(nm != null && !nm.isEmpty() ? nm : am.getId().toString());
                    }
                }
            }

            Map<String, String> paramGuidToId = new HashMap<>();
            Map<String, Float> paramGuidToDef = new HashMap<>();
            for (CParameterSource p : ms.getAllParameters()) {
                String g = p.getGuid().toString();
                paramGuidToId.put(g, p.getId().toString());
                paramGuidToDef.put(g, p.getDefaultValue());
            }

            List<String> entries = new ArrayList<>();
            for (ACDeformerSource d : deformers) {
                String id = d.getId().toString();
                String name = d.getNameOrIdString();
                boolean isWarp = d instanceof CWarpDeformerSource;
                String type = isWarp ? "Warp" : "Rotation";
                CDeformerGuid pGuid = d.getTargetDeformerGuid();
                String parentDefId = pGuid != null ? defGuidToId.getOrDefault(pGuid.toString(), "") : "";
                String partName = d.getParent() != null ? d.getParent().getNameOrIdString() : "Root";

                int col = 0, row = 0;
                double[] canvasBbox = new double[]{0, 0, 0, 0, 0, 0};
                double rotAngle = 0, rotScale = 1.0;
                float[] baseCanvasPts = null;
                CRotationDeformerForm baseRotForm = null;

                if (isWarp) {
                    CWarpDeformerSource wd = (CWarpDeformerSource) d;
                    col = wd.getCol();
                    row = wd.getRow();
                    CWarpDeformer inst = model.getWarpDeformer(wd.getGuid());
                    float[] calcPts = (inst != null && inst.getCalculatedForm() != null)
                            ? inst.getCalculatedForm().getPositions() : null;
                    if (calcPts != null && calcPts.length >= 2) {
                        baseCanvasPts = calcPts;
                        canvasBbox = bbox(calcPts);
                    } else if (wd.getDefaultKeyForm() != null && wd.getDefaultKeyForm().getPositions() != null) {
                        baseCanvasPts = toCanvas(model, pGuid, wd.getDefaultKeyForm().getPositions());
                        canvasBbox = bbox(baseCanvasPts);
                    }
                } else if (d instanceof CRotationDeformerSource rd) {
                    baseRotForm = rd.getDefaultKeyForm();
                    CRotationDeformer inst = model.getRotationDeformer(rd.getGuid());
                    CRotationDeformerForm cf = inst != null ? inst.getCalculatedForm() : baseRotForm;
                    if (cf != null) {
                        float[] orig = new float[]{cf.getOriginX(), cf.getOriginY()};
                        // If inst.getCalculatedForm() is already in canvas space, orig is canvas; check magnitude
                        float[] origC = (inst != null && inst.getCalculatedForm() != null)
                                ? new float[]{cf.getOriginX(), cf.getOriginY()}
                                : toCanvas(model, pGuid, orig);
                        canvasBbox = new double[]{origC[0], origC[1], origC[0], origC[1], 0, 0};
                        rotAngle = cf.getAngle();
                        rotScale = cf.getScale();
                    }
                }

                // Collect bound parameter breakpoints
                KeyformGridSource kgs = d.getKeyformGridSource();
                Map<String, List<Float>> paramKeys = new LinkedHashMap<>();
                Map<String, CParameterGuid> paramIdToGuid = new LinkedHashMap<>();
                if (kgs != null) {
                    for (KeyformBindingSource kb : kgs.getKeyformBindings()) {
                        if (kb.getParameterId() == null) continue;
                        String pid = kb.getParameterId().toString();
                        List<Float> ks = new ArrayList<>(kb.getKeys());
                        Collections.sort(ks);
                        paramKeys.put(pid, ks);
                        paramIdToGuid.put(pid, kb.getParameterGuid());
                    }
                }

                // Find default grid keyform + single-axis min/max extreme deltas
                List<String> gridDeltas = new ArrayList<>();
                if (kgs != null && !paramKeys.isEmpty()) {
                    // Build lookup from param values map -> KeyformOnGrid
                    List<KeyformOnGrid> kogs = kgs.getKeyformsOnGrid();
                    // Find closest key to default for each bound param
                    Map<String, Float> defClosest = new HashMap<>();
                    for (Map.Entry<String, List<Float>> e : paramKeys.entrySet()) {
                        float defVal = paramGuidToDef.getOrDefault(paramIdToGuid.get(e.getKey()).toString(), 0.0f);
                        float best = e.getValue().get(0);
                        float bestDiff = Math.abs(best - defVal);
                        for (float v : e.getValue()) {
                            float diff = Math.abs(v - defVal);
                            if (diff < bestDiff) { best = v; bestDiff = diff; }
                        }
                        defClosest.put(e.getKey(), best);
                    }

                    // Helper to find matching KeyformOnGrid for exact map of param->val
                    ACForm neutralGridForm = null;
                    for (KeyformOnGrid kog : kogs) {
                        boolean match = true;
                        for (KeyOnParameter kop : kog.a().a()) {
                            String pid = paramGuidToId.get(kop.getParameterGuid().toString());
                            if (pid != null && defClosest.containsKey(pid)) {
                                if (Math.abs(kop.getValue() - defClosest.get(pid)) > 1e-3f) { match = false; break; }
                            }
                        }
                        if (match) { neutralGridForm = d.getKeyForm(kog.b()); break; }
                    }
                    float[] neutralGridCanvas = null;
                    if (isWarp && neutralGridForm instanceof CWarpDeformerForm nwf && nwf.getPositions() != null) {
                        neutralGridCanvas = toCanvas(model, pGuid, nwf.getPositions());
                    } else if (isWarp) {
                        neutralGridCanvas = baseCanvasPts;
                    }
                    CRotationDeformerForm neutralRot = (!isWarp && neutralGridForm instanceof CRotationDeformerForm nrf)
                            ? nrf : baseRotForm;

                    for (Map.Entry<String, List<Float>> e : paramKeys.entrySet()) {
                        String targetPid = e.getKey();
                        List<Float> ks = e.getValue();
                        if (ks.size() < 2) continue;
                        List<Float> extremes = new ArrayList<>();
                        float defK = defClosest.get(targetPid);
                        float minK = ks.get(0), maxK = ks.get(ks.size() - 1);
                        if (Math.abs(minK - defK) > 1e-3f) extremes.add(minK);
                        if (Math.abs(maxK - defK) > 1e-3f) extremes.add(maxK);
                        for (float extVal : extremes) {
                            ACForm extForm = null;
                            for (KeyformOnGrid kog : kogs) {
                                boolean match = true;
                                for (KeyOnParameter kop : kog.a().a()) {
                                    String pid = paramGuidToId.get(kop.getParameterGuid().toString());
                                    if (pid == null || !defClosest.containsKey(pid)) continue;
                                    float want = pid.equals(targetPid) ? extVal : defClosest.get(pid);
                                    if (Math.abs(kop.getValue() - want) > 1e-3f) { match = false; break; }
                                }
                                if (match) { extForm = d.getKeyForm(kog.b()); break; }
                            }
                            if (extForm == null) continue;
                            if (isWarp && extForm instanceof CWarpDeformerForm ewf && neutralGridCanvas != null && ewf.getPositions() != null) {
                                float[] extCanvas = toCanvas(model, pGuid, ewf.getPositions());
                                String j = formatWarpDeltaJson(targetPid, extVal, neutralGridCanvas, extCanvas, col, row, canvasBbox[4], canvasBbox[5]);
                                if (j != null) gridDeltas.add(j);
                            } else if (!isWarp && extForm instanceof CRotationDeformerForm erf && neutralRot != null) {
                                gridDeltas.add(formatRotDeltaJson(targetPid, extVal, neutralRot, erf));
                            }
                        }
                    }
                }

                // MorphTargets (BlendShapes)
                List<String> morphDeltas = new ArrayList<>();
                List<KeyFormMorphTarget> mts = d.getKeyformMorphTargets();
                if (mts != null) {
                    for (KeyFormMorphTarget mt : mts) {
                        if (mt.getParameterSource() == null || mt.getParameterSource().getId() == null) continue;
                        String mpid = mt.getParameterSource().getId().toString();
                        float mval = mt.getKeyValue() != null ? mt.getKeyValue() : 0.0f;
                        ACForm bf = mt.getBaseKeyform();
                        ACForm kf = mt.getKeyform();
                        if (bf == null || kf == null) continue;
                        if (isWarp && bf instanceof CWarpDeformerForm bwf && kf instanceof CWarpDeformerForm kwf
                                && bwf.getPositions() != null && kwf.getPositions() != null) {
                            float[] bC = toCanvas(model, pGuid, bwf.getPositions());
                            float[] kC = toCanvas(model, pGuid, kwf.getPositions());
                            String j = formatWarpDeltaJson(mpid, mval, bC, kC, col, row, canvasBbox[4], canvasBbox[5]);
                            if (j != null) morphDeltas.add(j);
                        } else if (!isWarp && bf instanceof CRotationDeformerForm brf && kf instanceof CRotationDeformerForm krf) {
                            morphDeltas.add(formatRotDeltaJson(mpid, mval, brf, krf));
                        }
                    }
                }

                // Format param_keys JSON
                StringBuilder pkJson = new StringBuilder("{");
                int pki = 0;
                for (Map.Entry<String, List<Float>> e : paramKeys.entrySet()) {
                    if (pki++ > 0) pkJson.append(", ");
                    pkJson.append("\"").append(esc(e.getKey())).append("\": [");
                    for (int j = 0; j < e.getValue().size(); j++) {
                        if (j > 0) pkJson.append(", ");
                        pkJson.append(String.format(Locale.US, "%.2f", e.getValue().get(j)));
                    }
                    pkJson.append("]");
                }
                pkJson.append("}");

                int kfTotal = d.getKeyforms() != null ? d.getKeyforms().size() : 0;
                String entry = String.format(Locale.US,
                        "    {\"id\": \"%s\", \"name\": \"%s\", \"type\": \"%s\", \"part\": \"%s\", \"visible\": %s, " +
                        "\"parent\": \"%s\", \"child_deformers\": %s, \"child_artmeshes\": %s, " +
                        "\"col\": %d, \"row\": %d, \"keyform_total\": %d, " +
                        "\"canvas_bbox\": [%.1f, %.1f, %.1f, %.1f], \"canvas_wh\": [%.1f, %.1f], " +
                        "\"norm_bbox\": [%.4f, %.4f, %.4f, %.4f], " +
                        "\"rot_neutral\": [%.2f, %.3f], " +
                        "\"param_keys\": %s, \"grid_deltas\": [%s], \"morph_deltas\": [%s]}",
                        esc(id), esc(name), type, esc(partName), d.isVisibleInHierarchy() ? "true" : "false",
                        esc(parentDefId), jsonStrList(childDefs.get(id)), jsonStrList(childMeshes.get(id)),
                        col, row, kfTotal,
                        canvasBbox[0], canvasBbox[1], canvasBbox[2], canvasBbox[3], canvasBbox[4], canvasBbox[5],
                        canvasBbox[0] / cw, canvasBbox[1] / ch, canvasBbox[2] / cw, canvasBbox[3] / ch,
                        rotAngle, rotScale,
                        pkJson.toString(), String.join(", ", gridDeltas), String.join(", ", morphDeltas));
                entries.add(entry);
            }

            try (Writer w = new OutputStreamWriter(new FileOutputStream(outFile), StandardCharsets.UTF_8)) {
                w.write(String.format(Locale.US,
                        "{\n  \"canvas_w\": %d,\n  \"canvas_h\": %d,\n  \"deformer_count\": %d,\n  \"deformers\": [\n",
                        cw, ch, entries.size()));
                w.write(String.join(",\n", entries));
                w.write("\n  ]\n}\n");
            }
            System.out.printf("Exported Warp Atlas: %d deformers -> %s%n", entries.size(), outFile.getAbsolutePath());
        } catch (Throwable t) {
            t.printStackTrace();
            System.exit(1);
        }
        System.exit(0);
    }
}
