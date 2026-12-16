# tools/

按语言分：`csharp/`（导出器源码 + `build.ps1`）、`python/`（脚本）。

## C# 工具（GARbroMod）

编译：`.\csharp\build.ps1 -GARbroModDir <GARbroMod目录>`。生成的 exe 需放在 GARbroMod 目录运行（依赖其 DLL）。

| 工具 | 调用 | 用途 |
|---|---|---|
| `batch_xp3.cs` | `batch_xp3.exe <xp3> <title> <outdir>` | 按标题强制 scheme 批量解 XP3 图片（柚子社） |
| `batch_extract.cs` | `batch_extract.exe <xp3> <title_key> <outdir> [image\|all] [max_count]` | 通用 XP3 条目批量导出 |
| `extract_pimg.cs` | `extract_pimg.exe <xp3> <title> <outdir>` | 抽取 `.pimg` 嵌套 PSB/Emote 纹理 |
| `paz_extract.cs` | `paz_extract.exe <outdir> <paz1> [paz2 ...]` | Minori PAZ (Blowfish) 解包 |
| `qlie_extract.cs` | `qlie_extract.exe <outdir> <pack1> [pack2 ...]` | QLiE pack 解包（DPNG 需再转） |
| `otome_extract.cs` | `otome_extract.exe <indir> <outdir> [schemeName]` | 少女领域 Domain 方案（需配合 Python prep） |
| `tlg2png.cs` | `tlg2png.exe` | TLG5/6 → PNG（**当前硬编码 3 游戏路径，需按目标改**） |
| `diag_types.cs` | `diag_types.exe <xp3> <title>` | 诊断：按条目类型分组统计 |

## Python 工具

```
python <script>.py <args>
```

| 工具 | 调用 | 用途 |
|---|---|---|
| `fuyinpak_extract.py` | `<src> <dst>` | 切分 FUYINPAK 连续 PNG |
| `g00_decode.py` | `<in_dir\|file> <out_dir> [--limit=N] [--fresh]` | Rewrite g00/g01 → PNG |
| `g00_verify.py` | `<src> <dst>` | g00 导出校验 |
| `nekopack_tool.py` | `scan <archive>` / `extract <archive> <outdir>` | NEKOPACK V3 解包 |
| `nine_assemble.py` | `--game <name> --decrypt <module.py> [--outdir <dir>]` | 9-nine Cxdec 解密组装 |
| `flatten_cg.py` | `[--apply]` | 拍平嵌套 CG 目录（默认 dry-run；**硬编码 ROOT，需改**） |
| `final_verify.py` | `<输出目录>` | PNG magic / 坏图校验 |

### 9-nine 库（import 用，无 CLI）

- `nine_cx.py` — `CxScheme` / `from_bin()` / `decrypt_entry(raw, adlr)` / `adlr_ok()`
- `nine_decrypt_impl.py` — `decrypt_entry(raw, adlr, entry_index, cb)` / `load_default_cb()` / `Cxdec9n`
- `nine_b_cxdec.py` — `CxdecTjs(ecb).decrypt(hash, offset, data)` / `load_control_block(path)`

> 标"硬编码"的工具是当年一次性任务脚本：**算法可复用，路径需按目标游戏改**。欢迎 PR 参数化。
