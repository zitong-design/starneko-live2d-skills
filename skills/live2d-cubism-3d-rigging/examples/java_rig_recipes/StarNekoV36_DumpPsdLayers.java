package starnekov12;

import com.live2d.cubism.doc.model.CModel;
import com.live2d.cubism.doc.model.CModelSource;
import com.live2d.cubism.doc.model.drawable.ColorComposition;
import com.live2d.cubism.doc.model.drawable.artMesh.CArtMesh;
import com.live2d.cubism.doc.model.drawable.artMesh.CArtMeshForm;
import com.live2d.cubism.doc.model.drawable.artMesh.CArtMeshSource;
import com.live2d.cubism.doc.model.extension.textureInput.CTextureInput_ModelImage;
import com.live2d.cubism.doc.model.parts.CPartSource;
import com.live2d.cubism.doc.model.texture.modelImage.CModelImage;
import com.live2d.graphics3d.rendering.RenderType;
import com.live2d.type.CAffine;

import javax.imageio.ImageIO;
import java.awt.*;
import java.awt.geom.AffineTransform;
import java.awt.geom.Path2D;
import java.awt.image.BufferedImage;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.List;

/**
 * Exports all active ArtMesh layers from a repaired .cmo3 at neutral pose
 * into cropped RGBA PNGs + layers_meta.json for clean 8-bit RGB PSD assembly.
 */
public class StarNekoV36_DumpPsdLayers {

    private static String escapeJson(String s) {
        if (s == null) return "";
        StringBuilder sb = new StringBuilder(s.length() + 8);
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            switch (c) {
                case '"' -> sb.append("\\\"");
                case '\\' -> sb.append("\\\\");
                case '\b' -> sb.append("\\b");
                case '\f' -> sb.append("\\f");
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

    private static String mapBlend(ColorComposition cc) {
        if (cc == null) return "norm";
        return switch (cc) {
            case MULTIPLY, MULTIPLY_R2 -> "mul ";
            case ADD, ADD_R2, ADD_R2_TSL -> "lddg";
            default -> "norm";
        };
    }

    private static AffineTransform solveTriangleAffine(
            double sx0, double sy0, double sx1, double sy1, double sx2, double sy2,
            double dx0, double dy0, double dx1, double dy1, double dx2, double dy2) {
        double dsx1 = sx1 - sx0, dsy1 = sy1 - sy0;
        double dsx2 = sx2 - sx0, dsy2 = sy2 - sy0;
        double det = dsx1 * dsy2 - dsx2 * dsy1;
        if (Math.abs(det) < 1e-6) return null;

        double invDet = 1.0 / det;
        double a11 = dsy2 * invDet, a12 = -dsx2 * invDet;
        double a21 = -dsy1 * invDet, a22 = dsx1 * invDet;

        double ddx1 = dx1 - dx0, ddx2 = dx2 - dx0;
        double ddy1 = dy1 - dy0, ddy2 = dy2 - dy0;

        double m00 = ddx1 * a11 + ddx2 * a21;
        double m01 = ddx1 * a12 + ddx2 * a22;
        double m10 = ddy1 * a11 + ddy2 * a21;
        double m11 = ddy1 * a12 + ddy2 * a22;

        double m02 = dx0 - (m00 * sx0 + m01 * sy0);
        double m12 = dy0 - (m10 * sx0 + m11 * sy0);
        return new AffineTransform(m00, m10, m01, m11, m02, m12);
    }

    private static Path2D.Double makeInflatedTriangle(
            double x0, double y0, double x1, double y1, double x2, double y2, double pad) {
        double cx = (x0 + x1 + x2) / 3.0;
        double cy = (y0 + y1 + y2) / 3.0;
        double[][] pts = {{x0, y0}, {x1, y1}, {x2, y2}};
        Path2D.Double p = new Path2D.Double();
        for (int i = 0; i < 3; i++) {
            double vx = pts[i][0] - cx;
            double vy = pts[i][1] - cy;
            double len = Math.hypot(vx, vy);
            double px = len > 1e-5 ? pts[i][0] + (vx / len) * pad : pts[i][0];
            double py = len > 1e-5 ? pts[i][1] + (vy / len) * pad : pts[i][1];
            if (i == 0) p.moveTo(px, py);
            else p.lineTo(px, py);
        }
        p.closePath();
        return p;
    }

    public static void main(String[] args) {
        try {
            File cmo3File = new File(args[0]);
            File outDir = new File(args[1]);
            outDir.mkdirs();

            System.out.println("=== StarNeko V36.2 Dump PSD Layers ===");
            CModelSource ms = CModelSource.Companion.a(cmo3File, false);
            ms.setup();
            ms.updateVisibleAndLockHierarchy();

            int cw = ms.getCanvas().getPixelWidth();
            int ch = ms.getCanvas().getPixelHeight();
            System.out.printf("Canvas: %d x %d%n", cw, ch);

            CModel model = ms.createModelInstance(RenderType.NORMAL);
            List<CArtMesh> meshes = model.getAllArtMeshes();
            System.out.printf("Total ArtMeshes in model: %d%n", meshes.size());

            // Diagnostic: check UV v-orientation against ModelImageLocalToCanvasTransform
            boolean checkedDiag = false;
            boolean flipV = false;
            for (CArtMesh am : meshes) {
                CArtMeshSource src = am.getSource();
                if (!src.isVisibleInHierarchy()) continue;
                CTextureInput_ModelImage miIn = src.getTextureInputExtension() != null
                        ? src.getTextureInputExtension().getModelImageInput() : null;
                CModelImage mi = miIn != null ? miIn.getModelImageOrNull() : null;
                if (mi == null) continue;
                CArtMeshForm form = am.getCalculatedForm();
                float[] pos = form != null ? form.getPositions() : am.getPositions();
                float[] uvs = src.getUvs();
                if (pos == null || uvs == null || pos.length < 2) continue;

                CAffine aff = mi.getModelImageLocalToCanvasTransform();
                int mw = mi.getWidth();
                int mh = mi.getHeight();
                double errDirect = 0, errFlip = 0;
                int nV = Math.min(pos.length / 2, uvs.length / 2);
                for (int i = 0; i < nV; i++) {
                    float u = uvs[i * 2], v = uvs[i * 2 + 1];
                    float px = pos[i * 2], py = pos[i * 2 + 1];
                    java.awt.geom.Point2D d1 = aff.transform(new java.awt.geom.Point2D.Double(u * mw, v * mh), null);
                    java.awt.geom.Point2D d2 = aff.transform(new java.awt.geom.Point2D.Double(u * mw, (1.0f - v) * mh), null);
                    errDirect += Math.hypot(px - d1.getX(), py - d1.getY());
                    errFlip += Math.hypot(px - d2.getX(), py - d2.getY());
                }
                flipV = errFlip < errDirect;
                System.out.printf("UV Diag on %s: pos[0]=(%.1f,%.1f) uv[0]=(%.3f,%.3f) errDirect=%.2f errFlip=%.2f -> flipV=%s%n",
                        src.getId().toString(), pos[0], pos[1], uvs[0], uvs[1], errDirect, errFlip, flipV);
                checkedDiag = true;
                break;
            }
            if (!checkedDiag) {
                throw new IllegalStateException("No visible ArtMesh with ModelImage found!");
            }

            List<String> metaEntries = new ArrayList<>();
            int idx = 0;
            int dumped = 0;
            int skippedInvisible = 0;
            int skippedEmpty = 0;

            for (CArtMesh am : meshes) {
                CArtMeshSource src = am.getSource();
                if (!src.isVisibleInHierarchy()) {
                    skippedInvisible++;
                    continue;
                }
                CTextureInput_ModelImage miIn = src.getTextureInputExtension() != null
                        ? src.getTextureInputExtension().getModelImageInput() : null;
                CModelImage mi = miIn != null ? miIn.getModelImageOrNull() : null;
                if (mi == null || mi.getFilteredImage() == null || mi.getFilteredImage().getImage() == null) {
                    skippedEmpty++;
                    continue;
                }
                BufferedImage srcImg = mi.getFilteredImage().getImage().getJBufferedImage();
                if (srcImg == null) {
                    skippedEmpty++;
                    continue;
                }

                CArtMeshForm form = am.getCalculatedForm();
                float[] pos = form != null ? form.getPositions() : am.getPositions();
                float[] uvs = src.getUvs();
                int[] tris = am.getIndices();
                if (pos == null || uvs == null || tris == null || pos.length < 6 || tris.length < 3) {
                    skippedEmpty++;
                    continue;
                }

                float opacityF = form != null ? form.getOpacity() : 1.0f;
                int drawOrder = form != null ? form.getDrawOrder() : am.getDrawOrder();
                boolean layerVisible = opacityF > 0.001f;
                int psdOpacity = layerVisible ? Math.max(1, Math.min(255, Math.round(opacityF * 255.0f))) : 255;

                // Compute tight bounding box in canvas space
                double minX = Double.POSITIVE_INFINITY, minY = Double.POSITIVE_INFINITY;
                double maxX = Double.NEGATIVE_INFINITY, maxY = Double.NEGATIVE_INFINITY;
                for (int i = 0; i < pos.length; i += 2) {
                    double x = pos[i], y = pos[i + 1];
                    if (x < minX) minX = x;
                    if (y < minY) minY = y;
                    if (x > maxX) maxX = x;
                    if (y > maxY) maxY = y;
                }
                int left = Math.max(0, (int) Math.floor(minX) - 2);
                int top = Math.max(0, (int) Math.floor(minY) - 2);
                int right = Math.min(cw, (int) Math.ceil(maxX) + 2);
                int bottom = Math.min(ch, (int) Math.ceil(maxY) + 2);
                int cropW = right - left;
                int cropH = bottom - top;
                if (cropW <= 0 || cropH <= 0) {
                    skippedEmpty++;
                    continue;
                }

                BufferedImage outImg = new BufferedImage(cropW, cropH, BufferedImage.TYPE_INT_ARGB);
                Graphics2D g2 = outImg.createGraphics();
                g2.setRenderingHint(RenderingHints.KEY_INTERPOLATION, RenderingHints.VALUE_INTERPOLATION_BILINEAR);
                g2.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);
                g2.setComposite(AlphaComposite.SrcOver);

                int sw = srcImg.getWidth();
                int sh = srcImg.getHeight();
                for (int t = 0; t + 2 < tris.length; t += 3) {
                    int i0 = tris[t], i1 = tris[t + 1], i2 = tris[t + 2];
                    double dx0 = pos[i0 * 2] - left, dy0 = pos[i0 * 2 + 1] - top;
                    double dx1 = pos[i1 * 2] - left, dy1 = pos[i1 * 2 + 1] - top;
                    double dx2 = pos[i2 * 2] - left, dy2 = pos[i2 * 2 + 1] - top;

                    double su0 = uvs[i0 * 2] * sw;
                    double sv0 = (flipV ? (1.0 - uvs[i0 * 2 + 1]) : uvs[i0 * 2 + 1]) * sh;
                    double su1 = uvs[i1 * 2] * sw;
                    double sv1 = (flipV ? (1.0 - uvs[i1 * 2 + 1]) : uvs[i1 * 2 + 1]) * sh;
                    double su2 = uvs[i2 * 2] * sw;
                    double sv2 = (flipV ? (1.0 - uvs[i2 * 2 + 1]) : uvs[i2 * 2 + 1]) * sh;

                    AffineTransform at = solveTriangleAffine(su0, sv0, su1, sv1, su2, sv2, dx0, dy0, dx1, dy1, dx2, dy2);
                    if (at == null) continue;

                    g2.setClip(makeInflatedTriangle(dx0, dy0, dx1, dy1, dx2, dy2, 0.55));
                    g2.drawImage(srcImg, at, null);
                }
                g2.dispose();

                String pngName = String.format("layer_%04d.png", idx);
                File pngFile = new File(outDir, pngName);
                if (!pngFile.exists()) {
                    ImageIO.write(outImg, "PNG", pngFile);
                }

                CPartSource part = src.getParent();
                String partName = (part != null && part.getNameOrIdString() != null && !part.getNameOrIdString().isEmpty())
                        ? part.getNameOrIdString() : "Root";
                String idStr = src.getId().toString();
                String guidStr = src.getGuid().toString();
                String nameStr = src.getNameOrIdString();
                if (nameStr == null || nameStr.isEmpty()) nameStr = idStr;

                StringBuilder clipJson = new StringBuilder("[");
                if (src.getClipGuidList() != null) {
                    boolean firstClip = true;
                    for (Object cg : src.getClipGuidList()) {
                        if (!firstClip) clipJson.append(", ");
                        clipJson.append("\"").append(escapeJson(cg.toString())).append("\"");
                        firstClip = false;
                    }
                }
                clipJson.append("]");
                boolean invertClip = src.getInvertClippingMask();

                String entry = String.format(Locale.US,
                        "    {\"idx\": %d, \"guid\": \"%s\", \"id\": \"%s\", \"name\": \"%s\", \"part_name\": \"%s\", " +
                        "\"draw_order\": %d, \"opacity\": %d, \"blend\": \"%s\", \"visible\": %s, " +
                        "\"clip_guids\": %s, \"invert_clip\": %s, " +
                        "\"left\": %d, \"top\": %d, \"width\": %d, \"height\": %d, \"png\": \"%s\"}",
                        idx, escapeJson(guidStr), escapeJson(idStr), escapeJson(nameStr), escapeJson(partName),
                        drawOrder, psdOpacity, mapBlend(src.getColorComposition()), layerVisible ? "true" : "false",
                        clipJson.toString(), invertClip ? "true" : "false",
                        left, top, cropW, cropH, pngName);
                metaEntries.add(entry);
                idx++;
                dumped++;
            }

            File metaFile = new File(outDir, "layers_meta.json");
            try (Writer w = new OutputStreamWriter(new FileOutputStream(metaFile), StandardCharsets.UTF_8)) {
                w.write(String.format("{\n  \"canvas_w\": %d,\n  \"canvas_h\": %d,\n  \"layers\": [\n", cw, ch));
                w.write(String.join(",\n", metaEntries));
                w.write("\n  ]\n}\n");
            }
            System.out.printf("Dumped %d layers (skippedInvisible=%d, skippedEmpty=%d) -> %s%n",
                    dumped, skippedInvisible, skippedEmpty, metaFile.getAbsolutePath());
        } catch (Throwable t) {
            t.printStackTrace();
            System.exit(1);
        }
        System.exit(0);
    }
}
