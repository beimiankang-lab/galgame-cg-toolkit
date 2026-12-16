# 归档格式速查

## XP3 (Krkr / Kirikiri / M2)

索引由 chunk 组成：每个 chunk = 4 字节 tag + 8 字节 size + body。

| 索引 chunk 特征 | 方案 | 说明 |
|---|---|---|
| `sen:` | SenrenCxCrypt | zlib 压缩的名字表；柚子社 |
| `hnfn` + `File`，条目名 MD5 hex | RiddleCxCrypt | Riddle Joker / 星光咖啡馆 |
| `neko` 块 | neko 方案 | 猫娘乐园；neko 块 = 文件名表 |
| 明文索引 + 加密内容 | Cx 变体 | 需控制块 CB |
| `Hxv4` | Hxv4 | 另一套机制（ChaCha20），与 Cx 无关 |

- 条目 hash 常是 `adler32(明文)` 或 `md5(UTF-16LE(lower(path)))`。
- **neko 名字表结构**：`uint32 adler + uint16 长度(nul终止含) + UTF-16LE 路径`；校验 `hash(adler) == md5(utf16le(lower(name))) 前 4 字节`。
- 内容解密后可能是 PNG 或嵌套容器（`.pimg`）。

### 柚子社 Cx 变体参数族

`SenrenCxCrypt` / `CabbageCxCrypt` / `NanaCxCrypt` / `RiddleCxCrypt` 同族，差异在名字段 ID 与 key 派生（key1/key2/YuzKey 数组）。参数从 GARbroMod 的 scheme 表 dump（见 `tools/python/dump_yuzu_scheme.py`），不硬编码。

## PAZ (Minori)

`bg.paz` / `st.paz` / `sys.paz`，Blowfish 加密。scheme 从 GARbroMod 密钥表按 signature 指定。PAZ 内条目多为 TLG 或 PNG。

## QLiE pack

`data0.pack` / `data1.pack`，QLiE 引擎。部分条目是 dpng（需 `qlie_dpng_convert.py` 二次转换）。

## g00 (Rewrite)

`g00/*.g00`，Key 的 Rewrite 引擎自定义格式，`g00_decode.py` 解码。

## Aokana 图层

多层 BMP + `vcg*.txt` / `vcglist` 清单，按清单合成（首 token = CG 名）。`bg_hi` 优先导出 BG。

## NekoPack / int (猫娘乐园)

`image_ev.int` 等。Vol.0/2 用 neko 算法（首字节 XOR `adlerKey&0xFF`，全字节 XOR `fold4(adlerKey^masterKey)`，masterKey=0x1548E29C）；Vol.3 另一套（HG3 / kif）。文件名从 neko 块还原。

## FUYINPAK (汉化组)

`cnbg.paz` 等，连续 PNG 拼接，按 PNG magic 切分（`fuyinpak_extract.py`）。

## TLG5 / TLG6

柚子社/Minori 立绘格式。TLG0 头，版本 5/6 用不同解码；`TlgFormat.Read()` 解码后由 GARbro `PngFormat.Write()` 输出。GARbro 源码 `ArcFormats/KiriKiri/ImageTLG.cs`（1172 行）是参考实现。

## PSB / Emote `.pimg`

`.pimg` 是 PSB 容器（`PSB` magic，`PzbOpener`/`PsbOpener`），内含多张纹理（RGBA8 / L8 / A8L8 / RGBA4444 / DXT5 等），用 `PsbTextureDecoder` 解码成 PNG。
