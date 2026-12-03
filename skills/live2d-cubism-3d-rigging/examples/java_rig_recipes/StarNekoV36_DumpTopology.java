package starnekov12;

import com.live2d.cubism.doc.model.CModel;
import com.live2d.cubism.doc.model.CModelSource;
import com.live2d.cubism.doc.model.deformer.ACDeformerSource;
import com.live2d.cubism.doc.model.deformer.warp.CWarpDeformerSource;
import com.live2d.cubism.doc.model.drawable.ACDrawableSource;
import com.live2d.cubism.doc.model.drawable.artMesh.CArtMesh;
import com.live2d.cubism.doc.model.drawable.artMesh.CArtMeshSource;
import com.live2d.cubism.doc.model.interpolator.KeyformBindingSource;
import com.live2d.cubism.doc.model.interpolator.KeyformGridSource;
import com.live2d.cubism.doc.model.morphTarget.KeyFormMorphTarget;
import com.live2d.cubism.doc.model.param.CParameterSource;
import com.live2d.graphics3d.rendering.RenderType;
import com.live2d.type.CDeformerGuid;

import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.*;

/**
 * Exports Deformer hierarchy tree (with Warp col/row), ArtMesh vertex/triangle/morph specs,
 * and Parameter binding map from a .cmo3 file into JSON manifests.
 */
public class StarNekoV36_DumpTopology {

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

    private static List<String> getMorphParams(List<KeyFormMorphTarget> mts) {
        List<String> out = new ArrayList<>();
        if (mts == null) return out;
        for (KeyFormMorphTarget mt : mts) {
            if (mt.getParameterSource() != null && mt.getParameterSource().getId() != null) {
                String pid = mt.getParameterSource().getId().toString();
                if (!out.contains(pid)) out.add(pid);
            }
        }
        return out;
    }

    public static void main(String[] args) {
        try {
            File cmo3File = new File(args[0]);
            File outDir = new File(args[1]);
            outDir.mkdirs();

            CModelSource ms = CModelSource.Companion.a(cmo3File, false);
            ms.setup();
            ms.updateVisibleAndLockHierarchy();
            CModel model = ms.createModelInstance(RenderType.NORMAL);

            List<ACDeformerSource> deformers = ms.getAllDeformers();
            List<CParameterSource> params = ms.getAllParameters();

            Map<String, String> defGuidToId = new HashMap<>();
            for (ACDeformerSource d : deformers) {
                defGuidToId.put(d.getGuid().toString(), d.getId().toString());
            }

            Map<String, List<String>> paramToDeformers = new LinkedHashMap<>();
            Map<String, List<String>> paramToMeshes = new LinkedHashMap<>();
            for (CParameterSource p : params) {
                String pid = p.getId().toString();
                paramToDeformers.put(pid, new ArrayList<>());
                paramToMeshes.put(pid, new ArrayList<>());
            }

            List<String> defEntries = new ArrayList<>();
            for (ACDeformerSource d : deformers) {
                String id = d.getId().toString();
                String name = d.getNameOrIdString();
                String type = d.getTypeName();
                CDeformerGuid pGuid = d.getTargetDeformerGuid();
                String parentDefId = pGuid != null ? defGuidToId.getOrDefault(pGuid.toString(), "") : "";
                String partName = d.getParent() != null ? d.getParent().getNameOrIdString() : "Root";

                int col = 0, row = 0, ctrlPts = 0;
                if (d instanceof CWarpDeformerSource wd) {
                    col = wd.getCol();
                    row = wd.getRow();
                    ctrlPts = (col + 1) * (row + 1);
                }

                KeyformGridSource kgs = d.getKeyformGridSource();
                List<String> boundParams = new ArrayList<>();
                List<Integer> keyCounts = new ArrayList<>();
                if (kgs != null) {
                    for (KeyformBindingSource kb : kgs.getKeyformBindings()) {
                        String pid = kb.getParameterId() != null ? kb.getParameterId().toString() : "";
                        if (!pid.isEmpty()) {
                            boundParams.add(pid);
                            keyCounts.add(kb.getKeys().size());
                            paramToDeformers.computeIfAbsent(pid, k -> new ArrayList<>()).add(id);
                        }
                    }
                }
                List<String> morphParams = getMorphParams(d.getKeyformMorphTargets());
                for (String mp : morphParams) {
                    paramToDeformers.computeIfAbsent(mp, k -> new ArrayList<>()).add(id);
                }
                int keyformTotal = d.getKeyforms() != null ? d.getKeyforms().size() : 0;
                defEntries.add(String.format(Locale.US,
                        "    {\"id\": \"%s\", \"name\": \"%s\", \"type\": \"%s\", \"parent_deformer\": \"%s\", \"part\": \"%s\", " +
                        "\"visible\": %s, \"col\": %d, \"row\": %d, \"ctrl_points\": %d, " +
                        "\"bound_params\": %s, \"key_counts\": %s, \"morph_params\": %s, \"keyform_total\": %d}",
                        esc(id), esc(name), esc(type), esc(parentDefId), esc(partName),
                        d.isVisibleInHierarchy() ? "true" : "false",
                        col, row, ctrlPts,
                        jsonStrList(boundParams), keyCounts.toString(), jsonStrList(morphParams), keyformTotal));
            }

            List<String> meshEntries = new ArrayList<>();
            for (ACDrawableSource ds : ms.getDrawableSourceSet().getSources()) {
                if (!(ds instanceof CArtMeshSource am)) continue;
                String id = am.getId().toString();
                String name = am.getNameOrIdString();
                CDeformerGuid pGuid = am.getTargetDeformerGuid();
                String parentDefId = pGuid != null ? defGuidToId.getOrDefault(pGuid.toString(), "") : "";
                String partName = am.getParent() != null ? am.getParent().getNameOrIdString() : "Root";

                float[] pos = am.getPositions();
                int vCount = pos != null ? pos.length / 2 : 0;
                CArtMesh inst = model.getArtMesh(am.getGuid());
                int tCount = (inst != null && inst.getIndices() != null) ? inst.getIndices().length / 3 : 0;

                KeyformGridSource kgs = am.getKeyformGridSource();
                List<String> boundParams = new ArrayList<>();
                List<Integer> keyCounts = new ArrayList<>();
                if (kgs != null) {
                    for (KeyformBindingSource kb : kgs.getKeyformBindings()) {
                        String pid = kb.getParameterId() != null ? kb.getParameterId().toString() : "";
                        if (!pid.isEmpty()) {
                            boundParams.add(pid);
                            keyCounts.add(kb.getKeys().size());
                            paramToMeshes.computeIfAbsent(pid, k -> new ArrayList<>()).add(id);
                        }
                    }
                }
                List<String> morphParams = getMorphParams(am.getKeyformMorphTargets());
                for (String mp : morphParams) {
                    paramToMeshes.computeIfAbsent(mp, k -> new ArrayList<>()).add(id);
                }
                int keyformTotal = am.getKeyforms() != null ? am.getKeyforms().size() : 0;
                int clipCount = am.getClipGuidList() != null ? am.getClipGuidList().size() : 0;
                meshEntries.add(String.format(Locale.US,
                        "    {\"id\": \"%s\", \"name\": \"%s\", \"parent_deformer\": \"%s\", \"part\": \"%s\", " +
                        "\"visible\": %s, \"vertex_count\": %d, \"triangle_count\": %d, \"clip_count\": %d, " +
                        "\"bound_params\": %s, \"key_counts\": %s, \"morph_params\": %s, \"keyform_total\": %d}",
                        esc(id), esc(name), esc(parentDefId), esc(partName),
                        am.isVisibleInHierarchy() ? "true" : "false",
                        vCount, tCount, clipCount,
                        jsonStrList(boundParams), keyCounts.toString(), jsonStrList(morphParams), keyformTotal));
            }

            File treeFile = new File(outDir, "star_neko_v36_2_deformer_tree.json");
            try (Writer w = new OutputStreamWriter(new FileOutputStream(treeFile), StandardCharsets.UTF_8)) {
                w.write(String.format("{\n  \"deformer_count\": %d,\n  \"artmesh_count\": %d,\n  \"deformers\": [\n",
                        defEntries.size(), meshEntries.size()));
                w.write(String.join(",\n", defEntries));
                w.write("\n  ],\n  \"artmeshes\": [\n");
                w.write(String.join(",\n", meshEntries));
                w.write("\n  ]\n}\n");
            }

            List<String> paramEntries = new ArrayList<>();
            for (CParameterSource p : params) {
                String pid = p.getId().toString();
                List<String> defs = paramToDeformers.getOrDefault(pid, Collections.emptyList());
                List<String> msList = paramToMeshes.getOrDefault(pid, Collections.emptyList());
                paramEntries.add(String.format(Locale.US,
                        "    {\"id\": \"%s\", \"name\": \"%s\", \"min\": %.3f, \"default\": %.3f, \"max\": %.3f, \"deformer_count\": %d, \"artmesh_count\": %d, \"deformers\": %s, \"artmeshes\": %s}",
                        esc(pid), esc(p.getName()), p.getMinValue(), p.getDefaultValue(), p.getMaxValue(),
                        defs.size(), msList.size(), jsonStrList(defs), jsonStrList(msList)));
            }

            File mapFile = new File(outDir, "star_neko_v36_2_param_binding_map.json");
            try (Writer w = new OutputStreamWriter(new FileOutputStream(mapFile), StandardCharsets.UTF_8)) {
                w.write(String.format("{\n  \"parameter_count\": %d,\n  \"parameters\": [\n", paramEntries.size()));
                w.write(String.join(",\n", paramEntries));
                w.write("\n  ]\n}\n");
            }

            System.out.printf("Exported topology: deformers=%d, artmeshes=%d, params=%d%n",
                    defEntries.size(), meshEntries.size(), paramEntries.size());
        } catch (Throwable t) {
            t.printStackTrace();
            System.exit(1);
        }
        System.exit(0);
    }
}
