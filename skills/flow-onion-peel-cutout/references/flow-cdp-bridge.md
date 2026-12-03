# Google Flow CDP 桥接完整技术手册

本文档基于本地已部署的 `google-flow-cli`（包名 `gflow`，可通过 `GFLOW_HOME` 指定源码目录）源码实测整理，用于指导 **零 API 费用、真 2K/4K 原图输出** 的 Google Flow 自动化桥接。

---

## 1. 双后端架构对比

| 维度 | `cdp` 后端（默认，拆图首选） | `gemini` 后端（`--backend gemini`） |
|---|---|---|
| 驱动方式 | Chrome DevTools Protocol (`127.0.0.1:9222`) 操纵真实 Chrome/Edge | 官方 REST API (`generativelanguage.googleapis.com/v1beta`) |
| 账号/费用 | 走浏览器已登录的 Google Flow 账号额度 | 消耗 `GEMINI_API_KEY` 按量计费 |
| 2K/4K 原图 | 支持自动点击 `Download media → 2K / 4K` 获取真高分原图 | 取决于 API 模型返回上限 |
| 无头支持 | **必须 `headless=False`**（需真实窗口触发文件上传与下载菜单） | 纯无头后台运行 |
| 核心实现 | `gflow/cdp.py` (`FlowCDPBackend`, `BrowserManager`, `CDPSession`) | `gflow/gemini_api.py` |

---

## 2. 环境配置、Profile 与模型别名

### 2.1 配置文件与目录（`gflow/config.py`）
- **根目录 `GFLOW_HOME`**：默认为 `~/.gflow`（Windows 下为 `C:\Users\<User>\.gflow`），可通过环境变量 `GFLOW_HOME` 覆盖。
- **持久化浏览器 Profile**：`~/.gflow/profiles/<profile>/browser-profile`（默认 `default`），保存 Google 登录 Cookie，一次登录可跨脚本长期复用。
- **浏览器路径探测顺序**：环境变量 `GFLOW_BROWSER_PATH` → `~/.gflow/config.json` 中 `browser_path` → 系统 Chrome / Edge / Chromium 标准安装路径 → `PATH`。
- **核心默认配置（`GFlowConfig`）**：
  - `cdp_host`: `"127.0.0.1"`
  - `cdp_port`: `9222`
  - `flow_url`: `"https://labs.google/fx/tools/flow"`（脚本内常用 `"https://flow.google.com/"` 或具体项目 URL `"https://flow.google.com/project/<uuid>"`）
  - `default_image_model`: `"gemini-nano-banana-2.1"`

### 2.2 模型别名映射表（`MODEL_ALIASES`）

| 常用简写 | 规范模型 ID | Flow 网页 UI 匹配正则 | 拆图建议 |
|---|---|---|---|
| `banana2.1` / `banana` / `nano-banana-2.1` | `gemini-nano-banana-2.1` | `nano\s*banana\s*2\.1\|banana\s*2\.1` | **拆图默认首选**，1:1 坐标锁定最稳、遵循复杂剥离指令最强 |
| `banana-pro` / `nano-banana-pro` | `gemini-3-pro-image` | `nano\s*banana\s*pro\|banana\s*pro` | 复杂补绘/极细纹理备选 |
| `banana2` / `nano-banana-2` | `gemini-3.1-flash-image` | `nano\s*banana\s*2(?!\.1)` | 快速草图 |
| `banana2-lite` | `gemini-3.1-flash-lite-image` | `nano\s*banana\s*2\s*lite\|banana\s*lite` | 轻量低成本 |
| `imagen3` / `imagen` | `imagen-3.0-generate-002` | `imagen` | 纯文生图 |

---

## 3. CLI 命令速查

```bash
# 检查浏览器、CDP、Python 依赖与配置状态
gflow doctor

# 启动浏览器并等待人工完成 Google 登录（支持 --profile 指定多账号）
gflow auth login --wait

# 检查当前登录态与画布元素数量
gflow auth status

# 文生图 / 图生图（--size 支持 1K / 2K / 4K，--thinking 支持 high/medium/low）
gflow image t2i "日系赛璐璐立绘，纯白背景" -m banana2.1 --aspect 1:1 --size 2K --thinking high
gflow image i2i ./ref.jpg "剥离最外层前发..." -m banana2.1 --aspect 1:1 --size 2K --thinking high --count 2

# 列出所有模型及别名
gflow models --aliases
```

---

## 4. `FlowCDPBackend` Python 自动化原理与接口规范

在 Python 批量拆图工程中，直接导入 `from gflow.cdp import FlowCDPBackend` 性能与可控性远高于反复起进程调 CLI。

### 4.1 浏览器启动与会话管理
`BrowserManager.launch()` 启动浏览器时自动注入关键参数：
- `--remote-debugging-port=9222` & `--remote-allow-origins=*`
- `--user-data-dir=<profile_dir>`
- `--disable-backgrounding-occluded-windows`
- `--disable-renderer-backgrounding`
- `--disable-background-timer-throttling`（**关键**：防止窗口最小化或失焦时 Flow 轮询被浏览器节流超时）

`CDPSession.enable_all()` 会自动启用 `Page` / `Runtime` / `DOM` / `Network`，并设置 `Emulation.setFocusEmulationEnabled(true)` 与 `Page.setWebLifecycleState("active")`。

### 4.2 核心参数详解：`backend.generate(...)`

```python
res = backend.generate(
    kind="i2i",                 # 拆图固定用 "i2i"
    prompt=prompt_str,
    output_dir=Path("./_dl"),   # 临时下载目录（每个 step 建议独立子目录）
    aspect_ratio="1:1",         # "1:1" 或 "9:16"
    model="banana2.1",
    count=1,                    # 1 或 2（发丝微表建议 count=2 抽卡）
    image_paths=[str(ref_jpg)], # 支持多张参考图（如同时喂原件+三视图）
    thinking_level="high",      # 剥洋葱逻辑复杂，固定用 "high"
    image_size="2k",            # "2k" (2048x2048) 或 "4k"
    timeout=180.0,              # 2K 建议 160~260s；4K 建议 300s+
)
```

### 4.3 `dedicated_tab=True` vs `False`
- **`dedicated_tab=True`**（推荐用于多步服装/3D 卷绕拆图）：绑定并复用同一个新建项目 Tab，每次调用都会清空上一次的提示词与参考图（`_clear_prompt_and_ingredients`），避免多轮对话上下文污染。
- **`dedicated_tab=False`**：直接复用当前已打开的 `flow.google.com` / `labs.google/fx` 页面。

### 4.4 为什么能抓到真 2K/4K 而不是模糊预览图？
1. **事件与 DOM 双监听**：监听 `Network.loadingFinished` 抓取 `batchexecute`（匹配 `https://flow.google.com/asb/...`）与 `flowMedia:batchGenerateImages` 响应，同时比对基线 `pre_asb_keys` 捕获新生成的 DOM 图片节点。
2. **原生高分下载（`_download_upscaled_asset`）**：当 `image_size` 为 `"2k"` 或 `"4k"` 时，在 `_cdp_ui_lock()` 全局锁保护下：
   - 设置 `Browser.setDownloadBehavior` 到独立临时目录 `.dl_<ts>`；
   - 点击新生成的缩略图进入详情页；
   - `trusted_click` 点击 `button[aria-label="Download media"]`；
   - 在 `.cdk-overlay-container` 菜单中查找包含 `"2K"` 或 `"4K"` 且不含 `"upgrade"` 的按钮坐标并执行真实点击；
   - 等待文件大小稳定后读入并写入目标 `dest`，最后自动按 `Back` 返回生成页。

---

## 5. 常见故障与排障表

| 报错 / 现象 | 根因 | 解决策略 |
|---|---|---|
| `AuthRequiredError` / 跳转 `accounts.google.com` | 浏览器 Profile 未登录或会话过期，或遇到验证码 | 运行 `gflow auth login --wait`（或 `flow_bridge_runner.py check`）在打开的浏览器窗口中手动完成登录再重试 |
| `Cannot query CDP targets at http://127.0.0.1:9222` | 9222 端口无监听，或之前有未开启调试端口的 Chrome 占用同一个 `user-data-dir` | 关闭占用该 Profile 的普通 Chrome 窗口，调用 `backend.ensure_browser(headless=False)` 重新拉起 |
| **输出与参考图几乎一模一样（Ref-Echo）** | Flow 偶发未执行编辑直接吐回原图 | 计算输出与参考图的 `MAE`（如 `< 1.8 ~ 3.5`），自动抛出异常触发重试（`max_retries=2~3`） |
| **下载下来的图片只有 `1024×1024` 而不是 `2048×2048`** | `_download_upscaled_asset` 未点到 `Download media` 或 `2K` 按钮（如 UI 遮挡/超时），退回抓了直链 | 检查浏览器窗口是否被最小化或弹出提示遮挡；确保 `count=1` 或等待渲染稳定后再重试 |
| `FlowGenerationError: Google Flow error: ...` | 触发安全策略提示或生成服务限流 | 检查 Prompt 中避免出现敏感身体部位描述词，使用服装/二次元游戏立绘部件等中性工程术语（`isolated 2D anime game-asset garment sprite`） |
| 上传多张参考图时失败或串图 | 参考图使用未压缩的超大 PNG（10MB+）导致上传超时 | 上传前统一用 `prep_ref_jpg(..., quality=96~98)` 转为 RGB JPG 暂存 |
| 脚本中断后重跑浪费额度 | 未做步级缓存 | 始终按 `RAW / f"{step_id}.png"` 做断点跳过，仅传 `--force` 或指定 `only_steps` 时才重跑 |
