# 总纲：Cubism 5.3 接入架构与 3D → 2D 降维数学全书

---

## 一、Cubism 5.3 坐标系与数据结构契约（所有自动化与手绑的公共基准）

任何 AI Agent 或工程脚本在操作 Live2D Cubism 5.3 之前，必须先统一其底层坐标系与存储结构：

1. **画布坐标系（Canvas Space）**：
   - 星猫标准主画布为 `W = 2160 px`、`H = 3840 px`（9:16 全身立绘），原点 `(0, 0)` 位于**画布左上角**，`+X` 向右，`+Y` 向下。
   - **跨分辨率归一化约定**：后文所有关键坐标均同时给出星猫 `2160×3840` 实测像素值与归一化比例 `(x/W, y/H)`，迁移到任意分辨率（如 `1080×1920` 或 `4096×4096`）只需乘以目标 `(W, H)`。
2. **WarpDeformer（曲面变形器）数据布局**：
   - 网格由 `(nCol + 1) × (nRow + 1)` 个控制点构成，内部以扁平交错数组存储：`positions = [x0, y0, x1, y1, ...]`，索引 `idx = row * (nCol + 1) + col`。
   - 归一化局部坐标：$$u = \frac{\text{col}}{n_{\text{col}}} \in [0, 1],\quad v = \frac{\text{row}}{n_{\text{row}}} \in [0, 1],\quad s_u = 2u - 1 \in [-1, 1]$$
3. **RotationDeformer（旋转变形器）数据布局**：
   - 核心 4 元组：`(originX, originY, angleDeg, scale)`，配合 `reflectX / reflectY` 与 `opacity`。
   - **黄金法则**：所有刚体 Z 轴倾斜（歪头 `ParamAngleZ`、躯干侧倾 `ParamChestZ`、肩/肘/腕关节 `D_Arm_*`、髋/膝 `D_Leg_*`）必须用 RotationDeformer；**严禁在 WarpDeformer 上直接模拟大角度刚体旋转**（会造成面积塌缩与边线锯齿）。
4. **ArtMesh（网格）与参数关键帧**：
   - 单个节点的总关键帧数等于所绑定参数键数的**笛卡尔积**：$$K_{\text{total}} = \prod_{i=1}^{m} k_i$$
   - 工程硬上限：**单节点直接绑定参数不超过 `3` 个（$K_{\text{total}} \le 27$，特殊 `7` 键曲线不超过 `72`）**，超出必须用父子变形器正交拆层。

---

## 二、Cubism 5.3 三通道接入全流程与避坑规范

| 接入通道 | 协议 / 入口 | 适用任务 | 典型延迟 |
|---|---|---|---|
| **1. JVM Deep Bridge** | `127.0.0.1:22034`（`CubismEditor5_MCP.bat` 注入 `-javaagent:cubism-mcp-agent.jar`） | 活体读写 Parts/ArtMesh/Deformer/Parameters、驱动参数、截图与离屏渲染、点选 Swing 菜单与弹窗 | `10~50 ms` |
| **2. 官方 External App WS** | `127.0.0.1:22033`（RFC 6455 WebSocket，22 个官方方法） | 外部软件实时推拉参数、读取物理设置、订阅 `.moc3`/`.physics3` 导出事件 | `1~5 ms` |
| **3. 离线 `Live2D_Cubism.jar` Java CLI** | `app/jre/bin/java.exe` 直接反序列化 `CModelSource` | 批量生成数百变形器与数千关键帧、修复 `.cmo3` 视图/选点扩展、导出 PSD 与拓扑 JSON | 毫秒级批处理 |

### 1. MCP 活体桥接标准调用序列
```text
1. cubism_status()                                  # 确认 22034(JVM Bridge) 与 22033(WS) 在线状态
2. cubism_launch(target="editor_mcp", file_path=...)# 若未启动或为官方原版，切为桥接版（单实例互斥，不可双开）
3. cubism_get_scene(include="parts,artmeshes,deformers,parameters", filter="...")
4. cubism_select_objects(ids=[...], mode="replace") # 锁定目标网格/变形器
5. cubism_animate_poses(poses=[...], capture_screenshots=true)  # 批量驱动姿态并生成拼图验收
```

### 2. 离线 Java CLI 接入四大必避雷区与标准模板
1. **必须声明命名 `package`**（如 `package starnekov12;`）：默认无名包会与签名包 `Live2D_Cubism.jar` 中的混淆类冲突，抛出 `SecurityException`。
2. **显式拼装 Classpath（严禁 `app\lib\*`）**：加载 `app\lib\*.jar`（剔除 `*natives*/*bridge*/*agent*/*javassist*/*junit*/*hamcrest*`）并**显式补入 `app\lib\jogl\*.jar`**（缺少会导致 `NoClassDefFoundError: com/jogamp/opengl/GL3`）。
3. **挂载原生库**：`-Djava.library.path="app\dll64"` 与 `-DlogsFilePath=<tmp_log>`。
4. **末尾必须 `System.exit(0)`**：`CImageResource` 会创建非守护 `Timer` 线程，否则 JVM 永不退出。

### 3. `.cmo3` 编辑器视图/选点修复公式（[StarNekoV36_EditorRepair.java](../examples/java_rig_recipes/StarNekoV36_EditorRepair.java)）
Java 批处理生成 `.cmo3` 后必须执行以下 3 步收尾，否则编辑器只渲染 6 个部件或点击网格报 `NullPointerException`：
1. **补齐选点扩展**：遍历所有 `CArtMeshSource`，缺失则挂载 `new CEditableMeshExtension(am)` 与 `new CMeshGeneratorExtension(am)`（星猫实测补齐 `289` 组）；
2. **多图集安全重排顺序**：先将图集内**全部** `ModelImageEntry` 加入 `CTextureAtlas` → 执行 `ta.setDirty_cachedAtlasImage(true); ta.updateTexture(true, true, null);` → 最后才绑 `CTextureInput_TextureAtlasRegion` 并调 `updateArtMeshSourceUvs()`；
3. **切回原生编辑模式保存**：保存前调用 `tm.changeModelTextureInput_toModelImage()`，让编辑器以原生 `MODEL_IMAGE` 打开（同时保留已打包好的 6×4K 图集以便秒级导出 `.moc3`）。

![Cubism 6x4K 多图集导出](../assets/01_cubism_6x4k_atlases.png)
![12x 高清贴图升级前后对比](../assets/02_hd_texture_12x_compare.png)

---

## 三、3D 空间视角 → 2D 降维五大数学模型

在 2D 画布上做出真 3D 体积感，本质上是把三维空间变换投影到 $(x, y)$ 平面，并用分层与混合模式补足丢失的 $Z$ 维度：

### 模型 1：球面 / 柱面正交投影（转头 / 转身 / 弧面包裹）
设头颅或胸腔半径为 $R$，某特征点初始方位角为 $\phi$（正面中心 $\phi=0$，两侧轮廓 $\phi=\pm\pi/2$），绕竖直轴旋转 $\theta = \theta_{\max}\cdot \text{sign}(t)|t|^\gamma$（星猫实测非线性指数 $\gamma \in [0.78, 0.82]$，让半转 `t=0.5` 即呈现约 `62%` 的立体感）：
$$x'(\theta) = R\sin(\phi + \theta),\quad \Delta x \approx R\cos\phi\sin\theta,\quad \text{局部宽度压缩比 } s_x(\theta) = \cos\theta$$
- **中心点（$\phi=0$）**：$\Delta x = R\sin\theta$ 最大；
- **背转远侧边缘（$\phi \to \text{sign}(\theta)\frac{\pi}{2}$）**：按 `Math.pow(isFar, 1.15)` 强力向内压缩；近侧边缘按 `Math.pow(isNear, 1.2)` 微展。

### 模型 2：伪厚度壁展开（消灭纸片感）
平面图层转角到侧面时厚度趋近 $0$；在轮廓外侧预置窄带厚度壁（前发 `TC01/02`、脸颊 `TC03/04`），仅向背转侧展开：
$$w_{\text{wall}}(\theta_x) = w_{\max}\cdot \max(0, \pm \sin\theta_x)^\gamma,\quad \alpha_{\text{wall}}(\theta_x) = \text{smoothstep}(0.05, 0.35, |\theta_x|/\theta_{\max})$$

### 模型 3：双面中空后内壁（筒状立体袖口 / 裙摆 / 立领）
真实圆筒由外壁与内壁组成。将内壁拆为独立图层 `*_后内壁` 放在肢体后方：
$$\Delta x_{\text{back}} = -k_{\text{hollow}}\cdot \Delta x_{\text{front}}\quad (k_{\text{hollow}} \in [0.35, 0.55])$$
转动时正面外壁与背面内壁反向错位，露出真实中空筒腔深度。

### 模型 4：法线转明暗（`MULTIPLY` 体积影 + `ADD` 边缘高光/底光）
设表面法线与主光夹角随转向 $\theta$ 变化，星猫在圆柱两侧叠加动态光影层，不透明度遵循幂律响应（实测来自 `StarNekoV34/35/36`）：
$$\alpha_{\text{sh}}(n_t) = \alpha_{\text{sh},\max}\cdot \max(0, \mp n_t)^{0.78},\quad \alpha_{\text{hi}}(n_t) = \alpha_{\text{hi},\max}\cdot \max(0, \pm n_t)^{0.75}$$
其中 `n_t = param / paramMax` 为归一化参数；底面打光 `UnderLight` 沿竖直归一化坐标 $v$ 呈 `pow((v - 0.48)/0.52, 1.35) * 0.78` 分布。

### 模型 5：`1.40×` 柱面卷绕贴图 + 剪贴蒙版
把贴身花纹按 `1.40×` 宽度平铺绘制，剪贴在随人体剪影变形的 `Mask` 内；转身时花纹在 `Mask` 内按中心鼓起曲线 $\text{dome}(u) = \cos(\frac{\pi}{2}|s_u|)$ 刚性滑过，最大滑动量受限于留白安全区：$|\Delta u_{\max}| \le 0.20\,W_{\text{mask}}$，外描边由独立 `轮廓边线_*` 锁死。

---

## 配套工程与脚本

- **修复与拓扑工具**：[StarNekoV36_EditorRepair.java](../examples/java_rig_recipes/StarNekoV36_EditorRepair.java) | [StarNekoV36_DumpTopology.java](../examples/java_rig_recipes/StarNekoV36_DumpTopology.java)
- **CLI 工具**：[cubism_rig_auditor.py](../scripts/cubism_rig_auditor.py) | [cmo3_topology_exporter.py](../scripts/cmo3_topology_exporter.py)

---

## 四、网格布线拓扑、WarpDeformer 控制点与顶点级变形三大层级

在 Cubism 5.3 中，任意一个 ArtMesh 顶点在渲染帧中的最终二维坐标由**三级变换管线**叠加算出：
$$P_{\text{final}} = T_{\text{rot}} \circ W_{\text{bezier}}\!\left(P_0 + \Delta P_{\text{mesh\_grid}} + \sum_{k} w_k\,\Delta P_{\text{morph}, k}\right)$$
其中 $P_0$ 为静息三角网格顶点坐标，$\Delta P_{\text{mesh\_grid}}$ 为直绑在 `CArtMeshSource` 上的主网格变形，$w_k\,\Delta P_{\text{morph}, k}$ 为累加式 `MorphTarget`（BlendShape）物理/表情偏移，$W_{\text{bezier}}$ 为父级 `CWarpDeformerSource` 双三次贝塞尔曲面插值，$T_{\text{rot}}$ 为祖先 `CRotationDeformerSource` 刚体仿射链。

### 1. 三种网格变形手段选型决策表（星猫 V36.2 实测分布）

| 变形层级 | 星猫实测数量 | 适用对象与判断依据 | 优缺点与硬规则 |
|---|---|---|---|
| **① WarpDeformer 控制点网格** | `270` 个（主流 `4×8` 占 39 个、`4×6` 占 23 个） | 大面积整体弯曲、多图层同步九轴/波浪（头发、裙摆、腿部、躯干） | 控制点稀疏（如 `4×8` 仅 `45` 点），可一次平滑驱动整组图层，且不污染单个 ArtMesh 关键帧 |
| **② ArtMesh 直绑顶点变形** | `115 / 392` 个 | 精细轮廓线变形、开合边缘与体积光影（眼线、眼白、嘴唇、3D 圆柱阴影 `CylSh/Hi`、后臀） | 逐顶点控制精度最高（如 `ArtMesh_V21_Mouth_Mask` `77v/120t`），但**严禁直绑 > 2 个主参数** |
| **③ MorphTarget 累加式变形** | `137` 变形器 + `14` 网格 | **物理波浪与 VBridger 微表情**（`HairFrontX1..3`、`TongueOut`、`CheekPuff`、`EyePhys1/2`） | **绝对不与主九宫格做笛卡尔积相乘！** 多个 MorphTarget 线性叠加：$\Delta P = \sum w_k \Delta P_k$ |

### 2. ArtMesh 三角网格布线五条工业铁律
1. **边缘留白（Contour Margin）**：网格最外圈轮廓点必须距透明边界外扩 **`4~8 px`**，绝不紧贴像素边缘切线（否则双线性插值与变形拉伸会切掉半透抗锯齿边）。
2. **防狭长三角面（Anti-Sliver Aspect Ratio）**：三角面长宽比必须 **`< 3:1`**，严禁一端 1 点连到另一端 5 点的扇形长刺三角（旋转或大弯曲时会出现锯齿撕裂）。
3. **结构线与弯折线布点（Edge-Loop Alignment）**：在眼睛闭合弧线、嘴唇内外沿、膝盖/手肘关节、裙褶折痕处，必须沿曲线方向成对铺设**双排平行结构边环（Edge Loop）**，内部填充均匀格点。
4. **WarpDeformer 分辨率与细分度**：在 `CWarpDeformerSource` 中，`col × row` 控制点（如 `6×10`、`8×12`）决定贝塞尔转换维度；对于长条波浪部件（如后发 `4×12`、腿部 `6×24`），纵向分段数 $row$ 必须 $\ge 2 \times \text{物理摆链顶点数}$。
5. **Java API 遍历控制点与顶点实操模板**：
```java
// 1) 修改 WarpDeformer 控制点 (col+1) * (row+1) 个 (x, y)
CWarpDeformerSource wd = (CWarpDeformerSource) findDeformer(ms, "D_V11_CenterArch_XY");
int cols = wd.getCol(), rows = wd.getRow(); // 控制点行列 = (cols+1, rows+1)
for (CWarpDeformerForm wf : wd.getKeyforms()) {
    float[] pts = wf.getPositions(); // len = 2 * (cols+1) * (rows+1)
    for (int r = 0; r <= rows; r++) {
        for (int c = 0; c <= cols; c++) {
            int i = (r * (cols + 1) + c) * 2;
            double u = (double) c / cols, v = (double) r / rows;
            pts[i] += dx(u, v); pts[i + 1] += dy(u, v);
        }
    }
}
// 2) 修改 ArtMesh 顶点
CArtMeshSource am = (CArtMeshSource) ms.getDrawableSource("ArtMesh_V21_Mouth_Tongue");
for (CArtMeshForm af : am.getKeyforms()) {
    float[] vpos = af.getPositions(); // len = 2 * vertex_count
}
```
