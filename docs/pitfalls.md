# 踩坑记录

## GARbro / GARbroMod CLI

- **按 exe 名匹配 scheme 失败**：中文目录名（如"星光咖啡馆与死神之蝶"）导致 CLI 识别不出归档，报 `unknown format`。解决：用 C# 导出器 `batch_xp3.cs` 直接按 signature/title 强制指定 scheme。
- **GARbroMod 版本差异**：标准 GARbro 的 `Formats.dat` 不含 ep4/新章的 scheme；Mod 版 1.0.2.3 的 `Formats.dat` 更大（2,053,096 B vs 1,123,826 B），但仍未必识别所有归档。
- **MEF 组合缺失**：直接引用 `GameRes.dll`/`ArcFormats.dll` 时 `FormatCatalog` 可能没注册 TLG/PNG， converters 要在 format 列表为空时 fallback `new TlgFormat()` / 直接实例化。

## XP3 解密

- **TLG 误判为坏图**：`fgimage` 里是 TLG5/6 立绘，PNG magic 校验会全报 BAD。先转 PNG 再校验。
- **`.pimg` 嵌套被漏掉**：`evimage.xp3` 里 `.pimg` 是 PSB/Emote 纹理容器，Type=archive，被 `e.Type=="image"` 过滤跳过。千恋万花 111 个、Riddle Joker 96 个、星光 108 个，需单独抽取。
- **文件名是 MD5**：很多加密 XP3 条目名是 `md5(UTF-16LE(lower(path)))`，无法反推原名；neko 块的 `hnfn` 表可还原真实路径。
- **9-nine 雪色/新章**：经典 Cx 结构但没有匹配的公开 CB，Hxv4 假设已证伪；只能从 exe/DLL 或 xp3filter.tjs 扫 CB。
- **Cx 控制块极性**：MOV_EAX_INDIRECT 对应 `~CB`，扫描时两种极性都要试。

## Minori PAZ

- `paz_extract.exe` 要按 signature 指定 scheme，不能靠 exe 名。
- `cnbg.paz` 是 FUYINPAK（连续 PNG），不是标准 PAZ。
- `sys.paz` 是 UI 贴图（164x92 按钮/对话框），不算 CG。

## 收尾

- 输出必须平铺到游戏根目录，无子目录；用 `flatten_cg.py --apply`。
- 临时 `.tlg` 转换后要删（保留无对应 PNG 的以防丢数据）。
