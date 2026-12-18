# Galgame CG 解析 — 通用 Agent 规则

本仓库把 Galgame 的 CG/立绘/背景从加密归档里导出成平铺 PNG。被要求"解析某游戏 CG"时，按下面流程走。详细的决策树见 `skills/galgame-cg/SKILL.md`，格式细节见 `docs/`，逐游戏档案见 `registry/games.json`。

## 铁律

1. **原生游戏目录只读**——只读取，绝不修改/删除游戏目录里的任何文件。产物写到独立目录。
2. **输出约定**：`D:\Galgame\CG\<游戏名>\` 下平铺 PNG，无子目录。收尾必须校验 PNG magic（`89 50 4E 47 0D 0A 1A 0A`）且坏图=0、无残留子目录/`.tlg`/`.pimg`。
3. **密钥/控制块不硬编码**：从使用者合法持有的游戏副本本地生成，repo 里只有"怎么提取"的步骤。
4. **CG 图片、游戏本体、密钥、第三方二进制不进 git**。

## 决策树（先看格式再选工具）

```powershell
Get-ChildItem <游戏目录> -Recurse -File |
  Where-Object Extension -in '.xp3','.paz','.pack','.g00','.int','.psb' |
  Group-Object Extension | Select Name,Count
```

| 看到的文件 | 引擎 | 归档 | 工具 |
|---|---|---|---|
| `data.xp3`/`evimage.xp3` | Krkr/Kirikiri/M2 | XP3(Cx) | `csharp/batch_xp3.cs`；柚子社再补 `extract_pimg.cs` + `tlg2png.cs` |
| `bg.paz`/`st.paz` | Minori | PAZ(Blowfish) | `csharp/paz_extract.cs`（按 signature 强制 scheme） |
| `data0.pack`/`data1.pack` | QLiE | QLiE pack | `csharp/qlie_extract.cs` + `python/qlie_dpng_convert.py` |
| `*.g00` | Rewrite(Key) | g00 | `python/g00_decode.py` |
| 图层 `.bmp` + `vcg*.txt` | Aokana | 自定义图层 | `python/aokana_extractor/extract_aokana.py` |
| `*.int` | 猫娘乐园 Vol.3 | CatSystem2 KIF | `python/vol3_extract.py` / `vol3_kif.py` |
| 连续 PNG 的 `cnbg*` | 汉化组 | FUYINPAK | `python/fuyinpak_extract.py` |
| `*_info.psb.m` | PSB/M2 | 加密 PSB | FreeMote `PsbDecompile -k` |
| `image.dat` | 少女 Minority | NEKOPACK V3/MNG | `python/nekopack_tool.py` / `mng_tool.py` |

XP3 索引特征判 scheme：`sen:` chunk → SenrenCxCrypt（柚子社）；`hnfn`+MD5 条目名 → RiddleCxCrypt；`neko` 块 = 文件名表。GARbro CLI 按 exe 名匹配，中文目录名会失败，用 `batch_xp3.cs` 强制指定。

## 收尾（必须）

```powershell
python tools/python/flatten_cg.py --apply      # 拍平嵌套目录（默认 dry-run）
python tools/python/final_verify.py <输出目录>  # PNG magic / 坏图校验
```

## 依赖与环境

纯 Python 3.11+（Pillow / cryptography，多数脚本只用标准库）+ .NET Framework 4.x `csc.exe` + GARbroMod 的 DLL/Formats.dat（自行下载）。详见 `docs/dependencies.md` 和 `tools/README.md`。工具里标"硬编码"的是一次性任务脚本：算法可复用，路径需按目标游戏改。
