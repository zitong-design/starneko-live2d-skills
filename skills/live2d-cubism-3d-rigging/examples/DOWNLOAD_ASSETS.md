# 星猫 V36.2 大体积二进制参考资产下载指引

为保持 Git 仓库轻量（`< 60 MB`，规避 GitHub 100 MB 单文件硬限制与 Git LFS 免费流量配额），以下 3 份大体积二进制参考资产托管于本仓库 **GitHub Releases**：

| 文件名 | 大小 | 用途 | 解压 / 放置目标路径 |
|---|---:|---|---|
| `star_neko_v36_2_fixed.cmo3` | `161.3 MB` | Cubism 5.3 完整全身绑定工程（`293` 变形器 / `392` 网格 / `6×4K` 图集） | `examples/cmo3/star_neko_v36_2_fixed.cmo3` |
| `star_neko_v36_2_latest.psd` | `68.2 MB` | `2160×3840` 8-bit RGB 分层立绘源（`56` 组 / `306` 有效层） | `examples/psd/star_neko_v36_2_latest.psd` |
| `StarNeko_V36_2_VTS_Export.zip` | `~54 MB` | VTube Studio 开箱即用完整导出包（`.moc3` + `6×4K` + `58` 组物理 + `33` 通道 `.vtube.json` + `5` 表情） | 解压至 `examples/star_neko_export/` |

## 一键自动下载与校验

在仓库根目录执行：

```bash
python scripts/download_release_assets.py --repo zitong-design/starneko-live2d-skills --tag v1.0.0
```

> 亦可直接打开本仓库 GitHub 右侧 **Releases → v1.0.0** 手动下载并用 `SHA256SUMS.txt` 校验完整性。
