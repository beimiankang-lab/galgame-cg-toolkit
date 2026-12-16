# 外部依赖

本项目只提交自己写的工具源码。以下依赖需使用者自行准备。

## Python

用 Python 3.11+。第三方包（用 pip 安装）：

```
Pillow          # 图片校验/合成
cryptography    # vol3_kif.py 的 Blowfish (Cipher/algorithms/modes)
```

大多数脚本只用标准库（`struct`/`zlib`/`hashlib`/`json`/`re`/`argparse`）。

### `tool` 包（xp3 解析）

`otome_prep_all.py` / `nine_assemble.py` 等 `from tool import xp3`，这里的 `tool` 是第三方包，来自 carrot 的 9nine 补丁仓库（`9nine-ep1-chs-main/tool/`），不在本项目内。使用者需自行获取该仓库并把 `tool/` 放到脚本可 import 的路径，或改用 `tools/python/nekopara_xp3_unpack.py`（本项目自带、功能相近的 XP3 解析器）。

## C# / .NET

- .NET Framework 4.x 的 `csc.exe`（Windows 自带，路径 `C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe`）。
- **GARbroMod**（第三方修改版 GARbro）：提供 `GameRes.dll`、`ArcFormats.dll`、`ArcLegacy.dll` 和 `GameData\Formats.dat`。本项目 C# 工具通过引用这些 DLL 调用其归档/图片解码能力。
  - Mod 版来源需使用者自行寻找（标准 GARbro 的 `Formats.dat` 不含全部 scheme）。
  - 把下载到的 GARbroMod 目录传给 `tools/csharp/build.ps1 -GARbroModDir <dir>` 即可编译。
  - 生成的 exe 运行时必须放在 GARbroMod 目录（依赖其 DLL 和 Formats.dat）。

## 密钥 / 控制块 (CB)

不随本项目分发。来源：

- 从你自己合法持有的游戏 exe/DLL 里扫（见 `docs/formats.md`）。
- 从 GARbroMod 的 `Formats.dat` dump scheme 参数（见 `tools/python/dump_yuzu_scheme.py`、`tools/csharp/dump_schemes_full.cs`）。
- 从游戏的 `xp3filter.tjs` / patch tjs 里提取控制块（9-nine 系列）。

放在本地 `registry/secrets.local.json`（已 gitignore）。
