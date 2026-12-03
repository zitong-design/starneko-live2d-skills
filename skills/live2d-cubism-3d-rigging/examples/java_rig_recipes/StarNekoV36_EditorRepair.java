package starnekov12;

import com.live2d.cubism.doc.model.*;
import com.live2d.cubism.doc.model.drawable.*;
import com.live2d.cubism.doc.model.drawable.artMesh.*;
import com.live2d.cubism.doc.model.extension.*;
import com.live2d.cubism.doc.model.extension.editableMesh.*;
import com.live2d.cubism.doc.model.extension.meshGenerator.*;
import com.live2d.cubism.doc.model.extension.textureInput.*;
import com.live2d.cubism.doc.model.texture.CTextureManager;
import com.live2d.cubism.doc.model.texture.modelImage.*;
import com.live2d.cubism.doc.model.texture.textureAtlas.*;
import com.live2d.type.CAffine;
import com.live2d.type.CDrawableGuid;
import com.live2d.type.CModelImageGuid;

import java.io.File;
import java.util.*;

/**
 * Repairs ckpt_73_v36_2_final_multi4k.cmo3 for clean Cubism Editor 5.3 viewport rendering & selection:
 *  1. Attaches CEditableMeshExtension + CMeshGeneratorExtension to all ArtMeshes missing them (fixes selection NPE).
 *  2. Re-packs all 6 TextureAtlases in the strict safe order:
 *     add ALL ModelImageEntry objects -> ta.setDirty_cachedAtlasImage(true); ta.updateTexture(true, true, null)
 *     -> ONLY THEN attach CTextureInput_TextureAtlasRegion & call updateArtMeshSourceUvs().
 *  3. Switches the saved document back to MODEL_IMAGE editing mode (tm.changeModelTextureInput_toModelImage()),
 *     preserving the 6 clean 4096x4096 atlases for instant export while ensuring 100% native-res viewport rendering.
 */
public class StarNekoV36_EditorRepair {

    static final int ATLAS_SIZE = 4096;
    static final int MARGIN = 12;

    static class PackItem {
        CModelImage mi;
        List<CArtMeshSource> meshes = new ArrayList<>();
        float scale;
        int w, h;
        int ax, ay;
        int sheetIdx;
    }

    static class Shelf {
        int y, height, curX;
        Shelf(int y, int height) { this.y = y; this.height = height; this.curX = MARGIN; }
    }

    static class Sheet {
        int idx;
        List<Shelf> shelves = new ArrayList<>();
        int nextY = MARGIN;
        List<PackItem> items = new ArrayList<>();
        Sheet(int idx) { this.idx = idx; }

        boolean tryPlace(PackItem it) {
            int pw = it.w + MARGIN;
            int ph = it.h + MARGIN;
            Shelf best = null;
            int bestWaste = Integer.MAX_VALUE;
            for (Shelf s : shelves) {
                if (it.h <= s.height && s.curX + pw <= ATLAS_SIZE - MARGIN) {
                    int waste = s.height - it.h;
                    if (waste < bestWaste) { bestWaste = waste; best = s; }
                }
            }
            if (best != null) {
                it.ax = best.curX;
                it.ay = best.y;
                it.sheetIdx = idx;
                best.curX += pw;
                items.add(it);
                return true;
            }
            if (nextY + ph <= ATLAS_SIZE - MARGIN && MARGIN + pw <= ATLAS_SIZE - MARGIN) {
                Shelf s = new Shelf(nextY, it.h);
                it.ax = s.curX;
                it.ay = s.y;
                it.sheetIdx = idx;
                s.curX += pw;
                shelves.add(s);
                nextY += ph;
                items.add(it);
                return true;
            }
            return false;
        }
    }

    public static void main(String[] args) {
        try {
            File inFile = new File(args[0]);
            File outFile = new File(args[1]);
            System.out.println("=== StarNeko V36.2 Editor Repair ===");
            CModelSource ms = CModelSource.Companion.a(inFile, false);
            ms.setup();
            ms.updateVisibleAndLockHierarchy();

            // 1. Attach missing CEditableMeshExtension & CMeshGeneratorExtension to ALL ArtMeshes
            int addedEdit = 0, addedGen = 0;
            for (ACDrawableSource d : ms.getDrawableSourceSet().getSources()) {
                if (!(d instanceof CArtMeshSource am)) continue;
                boolean hasEdit = false, hasGen = false;
                for (ACExtension ex : am.getExtensions()) {
                    if (ex instanceof CEditableMeshExtension) hasEdit = true;
                    if (ex instanceof CMeshGeneratorExtension) hasGen = true;
                }
                if (!hasEdit) {
                    CEditableMeshExtension eme = new CEditableMeshExtension(am);
                    am.addExtension(eme, am.getExtensions().size());
                    addedEdit++;
                }
                if (!hasGen) {
                    CMeshGeneratorExtension mge = new CMeshGeneratorExtension(am);
                    am.addExtension(mge, am.getExtensions().size());
                    addedGen++;
                }
            }
            System.out.printf("Extensions repaired: added CEditableMeshExtension=%d, CMeshGeneratorExtension=%d%n",
                    addedEdit, addedGen);

            // 2. Collect visible + clip-carrier ArtMeshes
            Set<CDrawableGuid> usedAsClip = new HashSet<>();
            for (ACDrawableSource d : ms.getDrawableSourceSet().getSources()) {
                if (d instanceof CArtMeshSource am && am.isVisible()) {
                    usedAsClip.addAll(am.getClipGuidList());
                }
            }

            CTextureManager tm = ms.getTextureManager();
            tm.removeAllTextureAtlasAndTextureAtlasInput(true);
            tm.changeModelTextureInput_toModelImage();
            ms.setup();
            ms.updateVisibleAndLockHierarchy();

            Map<CModelImageGuid, PackItem> byMiGuid = new LinkedHashMap<>();
            int totalActiveMeshes = 0;
            for (ACDrawableSource d : ms.getDrawableSourceSet().getSources()) {
                if (!(d instanceof CArtMeshSource am)) continue;
                boolean isClip = usedAsClip.contains(am.getGuid());
                if (!am.isVisible() && !isClip) continue;

                CTextureInputExtension tex = am.getTextureInputExtension();
                CTextureInput_ModelImage tmi = tex.getModelImageInput();
                if (tmi == null || tmi.getModelImage() == null) {
                    System.out.println("  [WARN] Active mesh missing ModelImage: " + am.getId());
                    continue;
                }
                CModelImage mi = tmi.getModelImage();
                totalActiveMeshes++;
                PackItem item = byMiGuid.get(mi.getGuid());
                if (item == null) {
                    item = new PackItem();
                    item.mi = mi;
                    byMiGuid.put(mi.getGuid(), item);
                }
                item.meshes.add(am);
            }

            List<PackItem> items = new ArrayList<>(byMiGuid.values());
            for (PackItem it : items) {
                boolean allSoftOrMask = true;
                for (CArtMeshSource am : it.meshes) {
                    float op = am.getKeyforms().isEmpty() ? 1f : am.getKeyforms().get(0).getOpacity();
                    String nm = am.getLocalName();
                    boolean isSoft = (op <= 0.001f)
                            || am.getColorComposition().toString().contains("正片叠底")
                            || am.getColorComposition().toString().toUpperCase().contains("MULTIPLY")
                            || nm.contains("投影") || nm.contains("暗影") || nm.contains("圆柱影") || nm.contains("遮罩");
                    if (!isSoft) { allSoftOrMask = false; break; }
                }
                float s = allSoftOrMask ? 0.5f : 1.0f;
                int mw = it.mi.getWidth(), mh = it.mi.getHeight();
                int maxDim = ATLAS_SIZE - 2 * MARGIN;
                if (Math.ceil(mw * s) > maxDim) s = (float) maxDim / mw;
                if (Math.ceil(mh * s) > maxDim) s = (float) maxDim / mh;
                it.scale = s;
                it.w = Math.max(4, (int) Math.ceil(mw * s));
                it.h = Math.max(4, (int) Math.ceil(mh * s));
            }

            items.sort((a, b) -> {
                if (b.h != a.h) return Integer.compare(b.h, a.h);
                return Integer.compare(b.w, a.w);
            });

            List<Sheet> sheets = new ArrayList<>();
            sheets.add(new Sheet(0));
            for (PackItem it : items) {
                boolean placed = false;
                for (Sheet sh : sheets) {
                    if (sh.tryPlace(it)) { placed = true; break; }
                }
                if (!placed) {
                    Sheet ns = new Sheet(sheets.size());
                    if (!ns.tryPlace(it)) {
                        throw new IllegalStateException("Cannot place " + it.mi.getName() + " (" + it.w + "x" + it.h + ")");
                    }
                    sheets.add(ns);
                }
            }
            System.out.printf("Packing %d active ArtMeshes (%d ModelImages) into %d x 4096x4096 atlases...%n",
                    totalActiveMeshes, items.size(), sheets.size());

            // 3. SAFE ORDER: Add ALL entries -> updateTexture() -> ONLY THEN bind ArtMesh inputs & UVs!
            for (Sheet sh : sheets) {
                CTextureAtlas ta = new CTextureAtlas(ms, "Texture" + sh.idx, ATLAS_SIZE, ATLAS_SIZE);
                ta.setup(ms);
                tm.addTextureAtlas(ta, tm.getTextureAtlases().size());

                Map<PackItem, CTextureAtlas.ModelImageEntry> entryMap = new LinkedHashMap<>();
                for (PackItem it : sh.items) {
                    CAffine miToAtlas = new CAffine();
                    miToAtlas.translate((float) it.ax, (float) it.ay);
                    miToAtlas.scale(it.scale, it.scale);

                    CTextureAtlas.ModelImageEntry entry = new CTextureAtlas.ModelImageEntry(ta, it.mi.getGuid(), new CAffine());
                    entry.setup();
                    entry.setupWithModelImageLocalToAtlasTransform(miToAtlas);
                    ta.getModelImages().add(entry);
                    entryMap.put(it, entry);
                }

                // Render FULL atlas image containing ALL entries BEFORE calling updateArtMeshSourceUvs()!
                ta.setDirty_cachedAtlasImage(true);
                ta.updateTexture(true, true, null);

                for (Map.Entry<PackItem, CTextureAtlas.ModelImageEntry> me : entryMap.entrySet()) {
                    PackItem it = me.getKey();
                    CTextureAtlas.ModelImageEntry entry = me.getValue();
                    for (CArtMeshSource am : it.meshes) {
                        CTextureInputExtension tex = am.getTextureInputExtension();
                        CTextureInput_ModelImage tmi = tex.getModelImageInput();
                        CTextureInput_TextureAtlasRegion tar = new CTextureInput_TextureAtlasRegion(tex, ta);
                        tar.setAtlasLocalToCanvasTransform(entry.getAtlasLocalToCanvasTransform().copy());
                        if (tmi != null && tmi.getOptionalTransformOnCanvas() != null) {
                            tar.setOptionalTransformOnCanvas(tmi.getOptionalTransformOnCanvas().copy());
                        }
                        tex.addTextureInput(tar);
                        tex.setCurrentTextureInputData(tar);
                        am.setTextureState(TextureState.TEXTURE_ATLAS);
                        tex.updateArtMeshSourceUvs();
                    }
                }
                System.out.printf("  Built Texture%d: %d entries, dirty=%s%n",
                        sh.idx, ta.getModelImages().size(), ta.isDirty_cachedAtlasImage());
            }

            tm.internal_setTextureInputMode_ModelImageMode(false);
            ms.setDirtyForClippers(true);
            ms.setup();
            ms.updateVisibleAndLockHierarchy();
            boolean exportReady = tm.checkTextureAtlasForExport(false, false, false, false);
            System.out.println("checkTextureAtlasForExport = " + exportReady);

            // Switch back to MODEL_IMAGE editing mode so Cubism Editor opens fast and renders 100% natively!
            tm.changeModelTextureInput_toModelImage();
            ms.setDirtyForClippers(true);
            ms.setup();
            ms.updateVisibleAndLockHierarchy();
            System.out.println("Final editor mode isModelImageMode = " + tm.isTextureInputModelImageMode());

            com.live2d.util.verify.a verifier = new com.live2d.util.verify.a();
            ms.verify(true, verifier);
            System.out.println("VERIFY PASSED");

            boolean saved = ms.saveModel(outFile, true);
            if (!saved) throw new IllegalStateException("saveModel returned false!");
            System.out.printf("SAVED: %s (%d bytes)%n", outFile, outFile.length());
            System.exit(0);
        } catch (Throwable t) {
            t.printStackTrace();
            System.exit(1);
        }
    }
}
