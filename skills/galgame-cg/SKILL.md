---
name: galgame-cg
description: 解析 Galgame（美少女游戏）的 CG/BG 图片。当用户要求提取、解包、导出某款 galgame 的 CG、立绘、背景图，或给出游戏目录要求"解析 CG"时使用。覆盖 XP3(Krkr)、PAZ(Minori)、QLiE pack、g00(Rewrite)、Aokana 图层合成等常见格式。
---

# Galgame CG 解析器

把游戏目录里的加密/打包资源提取成平铺 PNG，输出到 `D:\Galgame\CG\<游戏名>\`。

## 铁律（先读）

1. **原生游戏目录只读**——只读取，绝不修改/删除游戏目录里的任何文件。所有产物写到独立目录。
2. **输出约定**：`D:\Galgame\CG\<游戏名>\` 下平铺 PNG，无子目录。收尾必须校验 PNG magic（`89 50 4E 47 0D 0A 1A 0A`）且坏图=0。
3. **密钥/控制块不硬编码**：从使用者合法持有的游戏副本本地生成。repo 里只放"怎么提取"的步骤。
4. **CG 图片本身、游戏本体不进 git**。

## 决策树：先看格式，再选工具

### 第 1 步：识别归档格式

```powershell
Get-ChildItem <游戏目录> -Recurse -File |
  Where-Object Extension -in '.xp3','.paz','.pack','.g00','.int','.psb' |
  Group-Object Extension | Select Name,Count
```

| 看到的文件 | 引擎 | 归档格式 | 跳到 |
|---|---|---|---|
| `data.xp3` / `evimage.xp3` 等 | Krkr / Kirikiri / M2 | XP3 | §2 |
| `bg.paz` / `st.paz` / `sys.paz` | Minori | PAZ (Blowfish) | §3 |
| `data0.pack` / `data1.pack` | QLiE | QLiE pack | §4 |
| `g00/` 目录里 `*.g00` | Rewrite (Key) | g00 | §5 |
| 图层 `.bmp` + `vcg*.txt` 清单 | Aokana | 自定义图层 | §6 |
| `*.int`（如 `image_ev.int`） | 猫娘乐园 Vol.3 (CatSystem2) | KIF | §7 |
| 连续 PNG 拼成的 `cnbg*` | 汉化组资源 | FUYINPAK | §8 |
| `*_body.bin` + `*_info.psb.m` | PSB / M2 | 加密 PSB | §10 |
| `image.dat` (NEKOPACK V3) | 少女 Minority | NekoPack/MNG | §11 |
| `bak.pak`/`grp.pak` (KCAP) | 白色相簿2 | KCAP | §12 |

### 第 2 步：XP3 (Krkr)

XP3 索引加密方案有多种，**先 dump 索引头判断 scheme**：
- 索引含 `sen:` chunk → **SenrenCxCrypt**（柚子社：千恋万花等）
- 索引含 `hnfn` + `File` chunk，条目名是 MD5 hex → **RiddleCxCrypt**（Riddle Joker、星光咖啡馆）或 **neko** 方案（猫娘乐园）
- 索引含 `neko` 块 → 该块就是**文件名表**（`uint32 adler + uint16 长度 + UTF-16LE 路径`），可还原真实文件名
- 索引明文但条目内容加密 → Cx 变体，需从 exe/DLL 或 `xp3filter.tjs` 扫控制块（CB）

工具：
- `tools/csharp/batch_xp3.cs` — 强制指定 scheme 批量解 XP3（GARbroMod CLI 按 exe 名匹配失败时用这个）
- 具体 scheme 参数与本地密钥生成步骤见 `registry/games.json` + `docs/formats.md`

**柚子社三件套特殊处理**：
1. `evimage`/`bgimage` → 直接 PNG。
2. `fgimage` → TLG5/6，用 `tools/csharp/tlg2png.cs`（§9）转 PNG。
3. `evimage.xp3` 里的 `.pimg` 是嵌套 PSB/Emote 纹理容器，用 `tools/csharp/extract_pimg.cs` 抽取（会被按 image 类型过滤漏掉）。

### 第 3 步：PAZ (Minori)

`bg.paz`/`st.paz` 是 Blowfish 加密的 PAZ。GARbroMod 密钥表有 scheme，但 CLI 按 exe 名匹配失败（中文目录名）——用 `tools/csharp/paz_extract.cs` 按 signature 强制指定 scheme。`cnbg.paz` 可能是汉化组 FUYINPAK（§8）。`sys.paz` 是 UI 贴图，按惯例不算 CG，跳过。

### 第 4 步：QLiE pack

`tools/csharp/qlie_extract.cs` + `tools/python/qlie_dpng_convert.py`（部分版本是 dpng 压缩，需二次转换）。密钥从同系列 exe 提取。

### 第 5 步：g00 (Rewrite)

`tools/python/g00_decode.py <g00目录> <输出目录>`。Rewrite 和 Rewrite Harvest festa 各跑一次。输出名保留原扩展（`BG001.g00.png`）避免 `.g00`/`.g01` 同名冲突。

### 第 6 步：Aokana 图层合成

`tools/python/aokana_extractor/extract_aokana.py`，按 `vcg*.txt` 清单合成 A/B/C alpha 层，优先 hi-res + cn 语言层；BG 走 `bglist.csv`。

### 第 7 步：猫娘乐园 Vol.3 KIF

Vol.3 不是 XP3，是 CatSystem2 的 `image_ev.int` 等。Blowfish 密钥取自游戏 exe 的 PE 资源，HG-3 RLE+delta 解码。用 `tools/python/vol3_extract.py` / `vol3_kif.py` / `vol3_hg3.py`。

### 第 8 步：FUYINPAK

`tools/python/fuyinpak_extract.py` — 连续 PNG 按 chunk 切分。

### 第 9 步：TLG → PNG

`tools/csharp/tlg2png.cs`（需按目标游戏改硬编码路径）或 GARbroMod 的 TLG 支持。转换后删除中间 `.tlg`。

### 第 10 步：加密 PSB (可塑性记忆)

用 FreeMote `PsbDecompile.exe -k <本地密钥>` 解编译 `*_info.psb.m`，内嵌图片用 Pillow 校验。密钥生成见 `docs/dependencies.md`。

### 第 11 步：NEKOPACK V3 / MNG (少女 Minority)

`tools/python/nekopack_tool.py` + `mng_tool.py`。MNG 透明层按 hash 表映射，每组最大层即完整 CG。

### 第 12 步：KCAP (白色相簿2)

无加密，Okumura LZSS。优先复用已解码副本（只读复制），见 `tools/python/wa2_copy.py`。

## 收尾（必须做）

```powershell
# 1. 拍平嵌套目录（默认 dry-run，确认后 --apply）
python tools/python/flatten_cg.py --apply
# 2. PNG magic / 坏图校验
python tools/python/final_verify.py <输出目录>
```

坏图必须为 0，残留子目录 `.tlg`/`.pimg` 必须为 0。

## 工具与依赖

见 `tools/README.md`（工具调用表）、`docs/dependencies.md`（Python/C#/GARbroMod/密钥来源）、`docs/formats.md`（格式细节）、`docs/pitfalls.md`（踩坑）。`registry/games.json` 是已解析游戏的档案表（引擎/格式/scheme 名/工具/已知坑/PNG 数）。

> 标"硬编码"的工具是当年一次性任务脚本：算法可复用，路径需按目标游戏改。
