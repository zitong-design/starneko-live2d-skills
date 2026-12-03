---
name: flow-onion-peel-cutout
description: >-
  Google Flow (gflow / FlowCDPBackend) CDP 桥接自动化、2K/4K 高分辨率“剥洋葱法（Onion-Peeling）”逻辑拆图，
  以及拆图后纯色底（#00FF00 绿幕 / #FFFFFF 白底 / #000000 黑底 / #FF00FF 洋红 / 黑白双底差分）无损去底透明化与 400% 暗底显微质检全流程指南。
  当用户需要桥接 Google Flow、用 AI 进行 Live2D/游戏立绘高分辨率分层拆图（头发/服装/五官/3D 卷绕贴图）、或把拆图结果消除白边/绿边转为透明 PNG 时使用本技能。
---

# Google Flow 桥接、高分辨率剥洋葱拆图与无损去底透明化

本技能沉淀自 Live2D 商业级 64 层发丝 + 3D 服装拆图实战，覆盖从 **CDP 浏览器桥接** → **1:1 等比底板与剥洋葱拆图** → **物理级去底透明化（零白边/零绿边）** → **亚像素配准与 400% 暗底显微质检** 的完整闭环。

---

## 端到端 5 阶段管线总览

| 阶段 | 核心动作 | 关键输入 / 输出 | 必检门禁 |
|---|---|---|---|
| **阶段 0：桥接与登录态验收** | 启动带持久化 Profile 的 Chrome/Edge（CDP `127.0.0.1:9222`），确认已登录 `flow.google.com` | `gflow doctor` / `flow_bridge_runner.py check` | `authenticated: true` 且页面存在输入框 |
| **阶段 1：等比纯色底板打包** | 把原图/部件按目标比例（`1:1` 或 `9:16`）居中铺在纯色底上 | 参考底板 PNG + `plates_manifest.json` | 底板四边留白 `7%~45%`，记录精确 `crop_box_in_src` 与 `paste_xy_in_plate` |
| **阶段 2：剥洋葱 2K/4K 拆图** | 按顺序剥离 DAG / 图着色非邻接微表驱动 Flow 生成 | 2K（`2048×2048` / `1536×2730`）或 4K 原图 | MAE 防复读校验（`mae > 1.8~3.5`），拼图目检无错位/断根 |
| **阶段 3：物理级去底透明化** | 按主体色选择对应解混算法（绿/白/黑/洋红/双底差分） | 直线 Alpha（Straight Alpha）透明 PNG | 4px 外扩 RGB Bleed，保护高光与青蓝反光不被误抠 |
| **阶段 4：回缩配准与显微质检** | 预乘 LANCZOS 回缩 + Sobel 边缘对齐 + 400% 暗底检查 | 1:1 对齐部件图层 + 400% QC 图 | `white_res == 0`、`green_spill` 残边清零、400% 暗底无白/绿光晕 |

### 三条铁律
1. **严禁直接几何硬切**：直接裁剪会把遮挡处切成平头或空洞，Live2D 一动就穿帮；必须用剥洋葱法让 Flow **完整手绘补全下层被遮挡的发根、额头或布料，并剥离烘焙投影**。
2. **先做 1:1 坐标锁，再谈生成**：任何喂给 Flow 的参考图必须先锁定标准比例（`1:1` 或 `9:16`）和足够边距，生成后靠 `plates_manifest.json` + 边缘配准 1:1 映回原画布。
3. **透明通道必须带 RGB Bleed**：把底色变透明后，必须把前景实色向外扩渗 `3~4px` 填满透明区 RGB，否则 OpenGL / Live2D / Unity 双线性采样和 Mipmap 会把透明区残留的 `#00FF00` 或 `#FFFFFF` 渗成一圈绿边或白边。

---

## 第一部分：如何桥接 Google Flow

本地已封装 `google-flow-cli`（安装 `google-flow-cli` 后通过全局命令 `gflow` 调用），支持 **CDP 浏览器桥接（默认，走已登录网页额度、零 API 费用）** 与 **Gemini REST API（`--backend gemini`）** 双后端。

### 1. 常用 CLI 与自检命令

```bash
# 1) 环境与浏览器/依赖自检
gflow doctor

# 2) 启动带持久化 Profile 的浏览器并等待扫码/账号登录（首次或会话过期时执行）
gflow auth login --wait

# 3) 查看支持的模型及简写别名
gflow models --aliases

# 4) 单次 2K/4K 图生图（Nano Banana 2.1 默认推荐）
gflow image i2i ./ref_plate.jpg "prompt..." -m banana2.1 --aspect 1:1 --size 2K --thinking high
```

### 2. CDP 桥接核心原理（拆图脚本为什么能全自动抓真 2K/4K）
- **浏览器启动参数**：以 `--remote-debugging-port=9222 --remote-allow-origins=* --user-data-dir=~/.gflow/profiles/default/browser-profile` 启动 Chrome/Edge，并开启 `--disable-background-timer-throttling` 防止后台降速。
- **必须有头（`headless=False`）**：Flow 的文件上传、Angular 控件和原生下载按钮依赖真实窗口与 `Emulation.setFocusEmulationEnabled`；不要用无头模式跑 CDP 拆图。
- **双通道捕获**：通过 CDP WebSocket 监听 `Network.responseReceived` / `Network.loadingFinished`（拦截 `batchexecute`、`flowMedia`、`aisandbox-pa.googleapis.com`）与 DOM `/asb/` 媒体节点。
- **真 2K/4K 原图获取**：网页预览图分辨率较小；当传入 `image_size="2k"` 或 `"4k"` 时，`FlowCDPBackend` 会自动点击生成卡片 → 点击 `Download media` → 点击菜单中的 `2K` 或 `4K` 选项，通过 `Browser.setDownloadBehavior` 劫持真实高分辨率文件落地。

### 3. Python 批量拆图标准调用模板

日常批处理可直接调用技能自带脚本 [flow_bridge_runner.py](./scripts/flow_bridge_runner.py)，或在自有脚本中复用 `FlowCDPBackend`：

```python
from pathlib import Path
from PIL import Image
import numpy as np
from gflow.cdp import FlowCDPBackend

backend = FlowCDPBackend(flow_url="https://flow.google.com/", dedicated_tab=True)
backend.ensure_browser(headless=False)

# 参考图建议先转为高质量 JPG (q=96~98) 暂存，避免 PNG 体积过大上传超时
ref_jpg = Path("stage_ref.jpg")
Image.open("ref_plate.png").convert("RGB").save(ref_jpg, format="JPEG", quality=98)

res = backend.generate(
    kind="i2i",
    prompt=prompt_text,
    output_dir=Path("./_flow_dl/step_01"),
    aspect_ratio="1:1",       # 仅用 "1:1" 或 "9:16"
    model="banana2.1",        # 默认推荐 gemini-nano-banana-2.1
    count=1,                  # 复杂发丝建议 count=2 抽卡挑最优
    image_paths=[str(ref_jpg)],
    thinking_level="high",
    image_size="2k",          # "2k" -> 2048x2048 / 1536x2730; "4k" 更慢
    timeout=180.0,
)

# Ref-Echo 防复读检查：Flow 偶发直接原封不动吐回参考图
out_path = Path(res["output_paths"][0])
ref_arr = np.asarray(Image.open("ref_plate.png").convert("RGB"), dtype=np.float32)
out_arr = np.asarray(Image.open(out_path).convert("RGB").resize((ref_arr.shape[1], ref_arr.shape[0])), dtype=np.float32)
mae = float(np.mean(np.abs(out_arr - ref_arr)))
assert mae > 1.8, f"检测到疑似原图复读 (MAE={mae:.2f})，需重试"
```

> 详细 API 参数、环境变量与 7 类常见故障排查见 [flow-cdp-bridge.md](./references/flow-cdp-bridge.md)。

---

## 第二部分：如何用“剥洋葱法”进行高分辨率拆图

### 1. 制作 1:1 等比纯色底参考底板（先打包、后生成）
不要把任意长宽比的截图直接喂给 Flow，否则 Flow 会自动裁切或缩放导致坐标漂移。使用 [flow_bridge_runner.py](./scripts/flow_bridge_runner.py) 的 `prep-plate` 子命令生成等比底板与 `plates_manifest.json`：

```bash
python "skills/flow-onion-peel-cutout/scripts\flow_bridge_runner.py" prep-plate ^
  --input "D:\path\to\sprite_rgba.png" ^
  --out-dir "D:\path\to\work_dir" ^
  --aspect 1:1 ^
  --bg green ^
  --pad 0.10
```

- **`1:1` 底板**：以 `max(w, h) * (1 + 2*pad)` 构正方形，缩放至 `1024×1024` 送入 Flow，2K 输出为 `2048×2048`。适合头部、五官、上衣、裙片、衬裙。
- **`9:16` 底板**：以 `W/H = 9/16` 构竖框，缩放至 `1152×2048` 送入 Flow，2K 输出为 `~1536×2730`。适合全身、长袖、长飘带、长后发。
- **3D 卷绕延展底板**：需要向左右外扩侧壁时，水平留白 `h_pad_frac` 放大到 `0.38~0.52`（两边各留足纯绿幕让 Flow 外绘侧视图）。

### 2. 四大核心领域深度拆解导航（总纲 + 四大专篇）

完整方法论总纲见 [onion-peeling-playbook.md](./references/onion-peeling-playbook.md)，各部位的具体分层逻辑、三视图配合方式与避坑参数直达下方专篇：

| 拆解领域 | 层级规模与底色 | 核心实战技法（点击查看完整逐层表与代码级参数） |
|---|---|---|
| **1. 头发 60+ 层**<br>（前/中/后发 + 3D 后脑勺） | **64 层**<br>(`1:1`/`9:16`, `#FFFFFF`) | 详见 [hair-64layer-peeling.md](./references/hair-64layer-peeling.md)<br>• **三视图分工**：正面定 1:1 坐标、侧面定 Z 轴前后纵深与发根起止、背面定后发 3 级纵深（组9外飞卷/组10腰长波/组11脊柱帘）与头顶发旋。<br>• **7 波次 DAG**：`H0→P_H1` 露额头与发际线拱；前中后发用**图着色微表**（每张仅 2~3 束隔 `500px+` + `count=2` 连通域摘樱桃）；`F0→P_F1→P_F2→P_F3` 3 级顺序剥后发（中缝 `B303/B304` 必须单出防直刀切）；加叠瓦 `+105px` 补肉与 `B401..B403` 3D 球体。 |
| **2. 服装超精细拆解**<br>（内衬/饰品/3D 卷绕） | **27+ 层 + 3D 套件**<br>(`1:1`/`9:16`, `#FFFFFF→#00FF00`) | 详见 [garment-3d-peeling.md](./references/garment-3d-peeling.md)<br>• **阶段 A（全身双轨）**：Track 1 `F0→F3` 脱衣链 + Track 2 不粘连编组孤立（鞋底防抠穿）。<br>• **阶段 B（单件绿幕 13 步）**：切入单件 `#00FF00` 剥除星钻/腰链/烘焙阴影，补全塞入腰封/袖口内的 `+45~70px` 布料与裙子/立领凹面内壁；**Hybrid 保留原图刚性硬件 + 程序重建动态 `MULTIPLY` 投影**。<br>• **阶段 C（3D 卷绕与三视图纠偏）**：左右留 `42~52%` 绿幕外扩 `1.40×` 卷绕 `5 件套`（外围 `alpha=255` 补边防破洞）+ 单侧镜像对称 + 对照背面图把后腰飘带脱离袖子并向上补根 `+28%`。 |
| **3. 素体与四肢**<br>（躯干/颈/腋窝/手腿） | **14~20 层**<br>(`9:16`, `#FFFFFF`) | 详见 [body-anatomy-peeling.md](./references/body-anatomy-peeling.md)<br>• **合规防拦截**：`F4` 保留平涂白抹胸+白底裤（0% 拦截），中轴 `white_thresh=246` 与外臂手 `238` 分区抠图。<br>• **纯净颈柱**：下巴下 `3px` 测纯净截面向上挤出插进下巴、底部收窄进立领内（零飞出/零幽灵肩）。<br>• **腋窝/肩窝无缝融合**：保持原画布尺寸 0 漂移原地替换，`CleanTorso` 仅在 `vf=0.14..0.50` 向腋窝补皮 `+52px`，`UpperArm` 补平内凹口 + `32px` 羽化溶边。<br>• **四肢关节帽与护指**：肩/肘(`0.42`)/腕(`0.745`) 圆球帽（肩帽 `& fg` 防戳出空气）；手部禁用闭运算保指缝并用高斯卷积修粉笔斑；双腿补不越中线的髋部穹顶（可选膝帽拆大小腿）。 |
| **4. 面部与五官**<br>（果冻眼/AEIOU 嘴/猫耳） | **35+ 层**<br>(`1:1` 2K 局部, 白/黑/绿) | 详见 [face-head-peeling.md](./references/face-head-peeling.md)<br>• **2K 局部精拆 + 刚性嵌回**：`H0→H1→H2→H3→H4` 链条同时用差分/比值提取 `Sclera`、原生 `blush` 腮红与口腔 Mask。<br>• **10 层果冻眼**：睫毛/双眼皮/完整椭圆虹膜/瞳孔走白底（`Main` 底层 `100%` 不透明压 `22px` 防半透缝），高光/月牙反光走 **`#000000` 黑底**，共享仿射钉回原眶。<br>• **10 层 AEIOU 嘴**：唇线/口腔/舌头走白底，上下牙+独立猫牙走 **`#00FF00` 绿底**，配 `H3` 采样的上下 `LipSkin` 嘴皮。<br>• **3D 猫耳 + 统一前发投影**：猫耳拆外廓毛壳/内耳/耳毛；全前发共享同一张 `Union` 投影层杜绝双倍叠黑。 |

---

## 第三部分：拆图后如何把底色改成零白边/零绿边透明 PNG

### 1. 底色选型决策表（拆图前先选对底）

| 主体特征 | 推荐底色 | 对应 `--bg` | 禁止选用的底色及原因 |
|---|---|---|---|
| **服装 / 白色蕾丝 / 牙齿 / 浅肤色** | 纯绿幕 `#00FF00` | `green` | 禁白底（白蕾丝/白牙/高光会与白底融在一起被抠穿） |
| **深色/蓝紫色头发 / 睫毛 / 瞳孔** | 纯白底 `#FFFFFF` | `white` | 绿幕易在细碎暗紫发丝边缘留下绿灰边，且极细发丝反差不如白底 |
| **眼部高光 / 发光特效 / 辉光（ADD 层）** | 纯黑底 `#000000` | `black` | 白底会让半透明白光丢失纯度，黑底可直接按最大亮度提 Alpha |
| **主体本身含大面积绿色/青绿色** | 洋红底 `#FF00FF` | `magenta` | 禁绿幕（主体绿色会被当背景抠穿） |
| **半透明薄纱 / 轻烟 / 透光蕾丝** | 白底 + 黑底双图 | `dual` | 单底无法同时唯一解出半透明层的真实前景色与 Alpha |

### 2. 一键去底与 400% 显微质检脚本

技能内置 [alpha_matte_tool.py](./scripts/alpha_matte_tool.py) 已完整封装 5 套物理去底算法、预乘 LANCZOS 回缩、Sobel 边缘配准、4px RGB Bleed 与 400% 暗底显微质检：

```bash
# 示例 A：服装绿幕 (#00FF00) 去底 + 400% 暗底质检 + 映回原图坐标
python "skills/flow-onion-peel-cutout/scripts\alpha_matte_tool.py" ^
  --input "D:\path\to\raw_2k\C1_Corset.png" ^
  --output "D:\path\to\layers\C1_Corset_rgba.png" ^
  --bg green ^
  --plate-manifest "D:\path\to\work_dir\plates_manifest.json" ^
  --plate-key "Corset" ^
  --audit-png "D:\path\to\qc_green_400pct.png"

# 示例 B：头发白底 (#FFFFFF) 物理局部解混去白边 + 封闭发缝抠孔 + 400% 暗底质检
python "skills/flow-onion-peel-cutout/scripts\alpha_matte_tool.py" ^
  --input "D:\path\to\raw_sheets" ^
  --output "D:\path\to\parts_bank" ^
  --bg white --punch-holes --white-thresh 236 --chroma-thresh 20 ^
  --audit-png "D:\path\to\qc_white_400pct.png"

# 示例 C：眼部高光黑底 (#000000) 去底
python "skills/flow-onion-peel-cutout/scripts\alpha_matte_tool.py" ^
  --input "D:\path\to\E4_Highlights_Black.png" ^
  --output "D:\path\to\E4_Highlights_rgba.png" ^
  --bg black --noise-floor 16
```

### 3. 五大去底核心机制速查（避坑关键）

1. **绿幕 `#00FF00` 局部解混（`green`）**
   - 用 `g_exc = g - max(r, b)` 区分背景与前景；边缘反演 `C_obs = α·C_fg + (1-α)·(0,255,0)`。
   - **青蓝水晶保护**：像星猫身上的青蓝水晶/亮青光（`b > 140`），不可粗暴把 `G` 钳死到 `max(R,B)`，必须允许 `rb_max + 22` 的自然青色余量。
2. **白底 `#FFFFFF` 物理局部解混（`white`）**
   - 仅用四边泛洪无法清除被卷发围住的封闭白孔；但全图按亮度抠白又会误伤发丝高光！
   - **核心判别器**：对每个封闭白区外扩 `2~4px` 检查周界——发缝背景孔周界是深色描边（`dark_frac >= 0.35` 或 `perim_lum < 155`）→ **抠除**；发丝高光周界是亮紫/粉调色（`dark_frac ≈ 0`）→ **保留**。
   - **物理局部解混**：沿边缘向内缩 `2px` 采样真实 `C_fg`，反解 `C_obs = α·C_fg + (1-α)·255`，仅对亮度高于局部 `C_fg` 的像素降 Alpha 并恢复直色，400% 暗底放大 **0 像素灰白镶边**。
   - **例外**：白衣/白眼白必须加 `--no-punch-holes`，否则内部白色布料/巩膜会被当孔抠掉。
3. **黑底 `#000000` 提亮抠图（`black`）**：`alpha = clip((max(R,G,B) - noise_floor) / (255 - noise_floor))`，再做 `C_fg = C_obs / max(alpha, 1e-3)` 去预乘恢复纯色。
4. **洋红底 `#FF00FF`（`magenta`）**：对称采用 `m_exc = min(r, b) - g`，并对 `r`/`b` 通道做局部去溢色。
5. **黑白双底精确差分（`dual`）**：同图分别铺在纯白与纯黑底生成后，用闭式解 `α = 1 - ||C_W - C_B|| / (255·√3)` 与 `C_fg = C_B / α` 无损还原半透明薄纱。
6. **RGB Bleed（4px 外扩填充）与 400% 验收门禁**：
   - 必须使用 `distance_transform_edt` 把实色边缘像素的 RGB 向透明区外扩 `4px`（先清零远端透明区脏色，再外扩边缘色）。
   - 验收必须看 **400% 最近邻放大 + 深色背景（`(20,24,36)`）** 质检图，并核对量化指标：`white_res`（`alpha>30 & min_rgb>=235 & chroma<=18`）与 `green_spill` 残边像素趋近于 `0`。

> 完整数学推导、参数调优与双底差分/对齐细节见 [alpha-matting-defringe.md](./references/alpha-matting-defringe.md)。

---

## 附件清单（含 100% 原创星猫参考图与工程资产）

- **操作手册**：
  - [flow-cdp-bridge.md](./references/flow-cdp-bridge.md) — Google Flow CDP 桥接、环境配置、API 规范与排障表
  - [onion-peeling-playbook.md](./references/onion-peeling-playbook.md) — 剥洋葱总纲（双轨架构、三视图原则、底板映射与配准）
  - [hair-64layer-peeling.md](./references/hair-64layer-peeling.md) — **头发 60+ 层专篇**：三视图纵深分工、7 波次 64 层拆表、叠瓦补肉与后脑勺球体
  - [garment-3d-peeling.md](./references/garment-3d-peeling.md) — **服装拆解专篇**：双轨初剥、绿幕 13 步剥离、Hybrid 硬件与 1.40× 3D 卷绕套件
  - [body-anatomy-peeling.md](./references/body-anatomy-peeling.md) — **素体与四肢专篇**：防拦截素体底板、纯净颈柱、腋窝补皮、32px 肩羽化与关节帽
  - [face-head-peeling.md](./references/face-head-peeling.md) — **面部五官专篇**：2K 局部精拆、3D 猫耳、10 层果冻眼、10 层 AEIOU 嘴与统一阴影
  - [alpha-matting-defringe.md](./references/alpha-matting-defringe.md) — 5 套去底算法数学原理、预乘缩放、4px RGB Bleed 与 400% 质检标准
  - [reference-gallery.md](./references/reference-gallery.md) — **20 张星猫全流程参考图与 400%/6× 显微质检图鉴**（位于 [./assets/](./assets/)）
- **参考工程文件（[examples/README.md](./examples/README.md)）**：
  - **最新完整分层 PSD 与修复工程文件**：[star_neko_v36_2_latest.psd](./examples/DOWNLOAD_ASSETS.md)（V36.2 全身完整 306 层 PSD）、[star_neko_v36_2_fixed.cmo3](./examples/DOWNLOAD_ASSETS.md)（已修复 Cubism 5.3 贴图/选点视图的绑定工程）、[StarNeko_V36_2.model3.json](./examples/DOWNLOAD_ASSETS.md)（可直接跑 VTS 的导出成品包）
  - **坐标锁清单与管线代码**：[./examples/manifests/](./examples/manifests/)（12 份 JSON 清单）、[./examples/pipelines/](./examples/pipelines/)（8 份脱敏生产脚本）、[./examples/sample_inputs/](./examples/sample_inputs/)（5 张开箱即用 CLI 测试图）
- **可直接运行脚本**：
  - [flow_bridge_runner.py](./scripts/flow_bridge_runner.py) — Flow 状态检测、等比纯色底板打包与 2K/4K 批处理生成器
  - [alpha_matte_tool.py](./scripts/alpha_matte_tool.py) — 5 底色物理去底透明化、清单回缩对齐与 400% 暗底显微质检工具
