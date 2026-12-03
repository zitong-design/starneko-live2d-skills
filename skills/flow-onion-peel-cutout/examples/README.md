# 星猫（StarNeko）参考工程文件与开箱即用测试集

本目录包含 `flow-onion-peel-cutout` 技能配套的真实商业级工程参考资产（全部来自 100% 原创星猫 StarNeko 管线，不含任何外部第三方资产），可用于对照 PSD 图层结构、坐标锁清单 Schema、批处理脚本范式及离线 CLI 冒烟验证。

---

## 1. `./DOWNLOAD_ASSETS.md 与 `./DOWNLOAD_ASSETS.md — 最新 V36.2 全流程参考工程资产

| 类型与路径 | 规格 | 结构摘要 | 核心教学与复用价值 |
|---|---|---|---|
| [star_neko_v36_2_latest.psd](./DOWNLOAD_ASSETS.md) | `2160×3840` 8-bit RGB | `56` 组 / `306` 层 | **最新 V36.2 全身完整分层 PSD**：涵盖 64 层头发、2K 五官眼嘴、素体四肢（含腋窝补皮与颈柱）、多层服饰与 3D 卷绕/底光层，直接导入 PS 或 Cubism 5.3 |
| [star_neko_v36_2_fixed.cmo3](./DOWNLOAD_ASSETS.md) | Live2D Cubism 5.3 | `392` 网格 / `6×4K` 图集 | **V36.2 完整绑定工程**：已修复 `MODEL_IMAGE` 视图模式、全量 `6×4096` 纹理图集及 `CEditableMeshExtension` / `CMeshGeneratorExtension` 选点组件 |
| [StarNeko_V36_2.model3.json](./DOWNLOAD_ASSETS.md) | Cubism SDK 4 / VTS | `.moc3` + `6×4K` + `5` 表情 | **V36.2 成品导出包**（[./DOWNLOAD_ASSETS.md)）：含 `StarNeko_V36_2.moc3`、`StarNeko_V36_2.4096/texture_00..05.png`、`StarNeko_V36_2.physics3.json`、`StarNeko_V36_2.cdi3.json`、`StarNeko_V36_2.vtube.json` 及 `Exp3/*.exp3.json` |

---

## 2. `./manifests/` — 12 份真实坐标锁与图层清单 JSON

- **头发 64 层坐标与波次清单**：
  - [hair64_master_registration.json](./manifests/hair64_master_registration.json) — `F0` 母本与 `H0` 头部之间的全局对齐缩放偏移锁
  - [hair64_front12_manifest.json](./manifests/hair64_front12_manifest.json) — 12 束前发图层清单与边界框
  - [hair64_back_g9_manifest.json](./manifests/hair64_back_g9_manifest.json) — 后发组9（最外侧自由卷）12 束清单
  - [hair64_occiput3_manifest.json](./manifests/hair64_occiput3_manifest.json) — 后脑勺 3 层 3D 滚动球清单
- **服装绿幕拆解 & 3D 卷绕底板清单**：
  - [garment_v33_plates_manifest.json](./manifests/garment_v33_plates_manifest.json) — 服装绿幕打包坐标锁（`crop_box_in_src` / `paste_xy_in_plate` / `scale`）
  - [garment_v33_layers_manifest.json](./manifests/garment_v33_layers_manifest.json) — 服装 27+ 层与动态 `MULTIPLY` 投影完整表
  - [garment_v34_3dwrap_plates_manifest.json](./manifests/garment_v34_3dwrap_plates_manifest.json) — 下装/双袖 `1.40×` 3D 卷绕水平留白底板锁
  - [garment_v34_3dwrap_assets_manifest.json](./manifests/garment_v34_3dwrap_assets_manifest.json) — 3D 卷绕 5 件套导出清单
  - [garment_v35_upper_ribbons_plates_manifest.json](./manifests/garment_v35_upper_ribbons_plates_manifest.json) — 上身胸衣/立领/后腰长飘带底板锁
  - [garment_v35_upper_ribbons_assets_manifest.json](./manifests/garment_v35_upper_ribbons_assets_manifest.json) — 上身 3D 卷绕与飘带资产清单
- **面部与全身双轨记录**：
  - [face_v21_crop_meta.json](./manifests/face_v21_crop_meta.json) — 单眼/嘴巴 `1:1` 局部放大裁切与回贴元数据
  - [fullbody_dualtrack_gen_log.json](./manifests/fullbody_dualtrack_gen_log.json) — Track 1 & Track 2 Flow 生成耗时、尺寸与 MAE 记录

---

## 3. `./pipelines/` — 8 份脱敏可编译 Python 管线参考脚本

> 说明：以下脚本为星猫真实生产流水线代码脱敏参考版（需配合原项目工作目录资产运行）；日常通用任务请直接调用 `../scripts/flow_bridge_runner.py` 与 `../scripts/alpha_matte_tool.py`。

| 脚本 | 对应环节 | 核心工程技巧 |
|---|---|---|
| [starneko_hair64_peel_engine.py](./pipelines/starneko_hair64_peel_engine.py) | 头发 64 层图着色波次剥离 | 3 级 DAG 剥洋葱、非邻接分组、`count=2` 连通域摘樱桃 |
| [starneko_hair64_psd_assembler.py](./pipelines/starneko_hair64_psd_assembler.py) | 64 层头发 PSD 自动装配 | 按 Z 轴商业层级自动写入 `2160×3840` 8-bit RGB PSD |
| [starneko_garment_green_peel.py](./pipelines/starneko_garment_green_peel.py) | 服装 `#00FF00` 绿幕 13 步剥离 | `prep-plate` 等比绿幕打包、单件剥饰品与补内衬 |
| [starneko_garment_3d_wrap.py](./pipelines/starneko_garment_3d_wrap.py) | 服装 `1.40×` 3D 卷绕生成 | `h_pad_frac=0.42~0.52` 左右留白让 Flow 外绘侧壁 |
| [starneko_garment_3d_wrap_extract.py](./pipelines/starneko_garment_3d_wrap_extract.py) | 3D 卷绕 5 件套提取 | 绿幕解混、程序重建边线、左右对称镜像与凹面内壁 |
| [starneko_face_2k_split.py](./pipelines/starneko_face_2k_split.py) | 面部 2K 三底色拆解 | 左右眼与嘴巴白/黑/绿三底色 Flow 驱动 |
| [starneko_neck_shoulder_heal.py](./pipelines/starneko_neck_shoulder_heal.py) | 纯净颈柱与肩窝修复 | 下巴下 `3px` 截面向上挤出与底部收窄防幽灵肩 |
| [starneko_rematte_all64_audit.py](./pipelines/starneko_rematte_all64_audit.py) | 64 层发丝重抠与 400% 暗底审计 | 批量调用物理局部解混 + `--punch-holes` + 400% 质检拼图 |

---

## 4. `./sample_inputs/` — 5 张开箱即用测试图与 CLI 冒烟命令

可直接在技能目录下用自带脚本对这 5 张真实样本跑通全套去底与打包流程：

```bash
# 1) 1:1 纯绿幕等比底板打包（生成 ref_plate + plates_manifest.json）
python "../scripts/flow_bridge_runner.py" prep-plate ^
  --input "./sample_inputs/sample_garment_rgba.png" ^
  --out-dir "./_smoke_out/plate" ^
  --aspect 1:1 --bg green --pad 0.12

# 2) 服装绿幕 (#00FF00) 2K 去底 + 400% 暗底显微质检
python "../scripts/alpha_matte_tool.py" ^
  --input "./sample_inputs/sample_green_peel_2k.png" ^
  --output "./_smoke_out/green_skirt_rgba.png" ^
  --bg green --audit-png "./_smoke_out/qc_green_400pct.png"

# 3) 白色牙齿/猫牙绿幕去底
python "../scripts/alpha_matte_tool.py" ^
  --input "./sample_inputs/sample_green_teeth_fangs.png" ^
  --output "./_smoke_out/green_teeth_rgba.png" ^
  --bg green

# 4) 白底发丝物理局部解混 + 封闭发缝抠孔 + 400% 暗底显微质检
python "../scripts/alpha_matte_tool.py" ^
  --input "./sample_inputs/sample_white_hair_sheet.png" ^
  --output "./_smoke_out/white_hair_rgba.png" ^
  --bg white --punch-holes --white-thresh 236 --chroma-thresh 20 ^
  --audit-png "./_smoke_out/qc_white_400pct.png"

# 5) 眼部高光黑底 (#000000) 提亮去预乘
python "../scripts/alpha_matte_tool.py" ^
  --input "./sample_inputs/sample_black_eye_highlight.png" ^
  --output "./_smoke_out/black_hi_rgba.png" ^
  --bg black --noise-floor 16
```
