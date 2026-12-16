#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SIGLUS/RealLive .g00/.g01 -> PNG 解码器（依据 GARbro ImageG00.cs 逐语义移植）。

用法:
  python g00_decode.py <输入目录> <输出目录> [--limit N] [--one]
  python g00_decode.py <单个文件> <输出目录>
"""
import os, sys, struct, zlib
from PIL import Image

def lz_decompress(data, pos, min_count, bytes_pp):
    """返回 (output_bytes, new_pos)。"""
    packed_size = struct.unpack_from('<i', data, pos)[0] - 8
    pos += 4
    output_size = struct.unpack_from('<i', data, pos)[0]
    pos += 4
    output = bytearray(output_size)
    dst = 0
    bits = 2
    n = len(data)
    while dst < output_size and packed_size > 0:
        bits >>= 1
        if bits == 1:
            if pos >= n: break
            bits = data[pos] | 0x100
            pos += 1
            packed_size -= 1
        if bits & 1:
            if pos + bytes_pp > n: break
            for k in range(bytes_pp):
                output[dst + k] = data[pos + k]
            pos += bytes_pp
            dst += bytes_pp
            packed_size -= bytes_pp
        else:
            if packed_size < 2 or pos + 2 > n: break
            offset = struct.unpack_from('<H', data, pos)[0]
            pos += 2
            packed_size -= 2
            count = (offset & 0xF) + min_count
            offset >>= 4
            offset *= bytes_pp
            count *= bytes_pp
            src = dst - offset
            if src < 0: break
            # 裁剪到输出缓冲，容忍个别文件的 packed_size/末块不规范
            count = min(count, output_size - dst)
            if count <= 0: break
            for i in range(count):
                output[dst + i] = output[src + i]
            dst += count
    return bytes(output), pos

def decode_g00(data):
    """返回 (PIL.Image, type) 或抛异常。"""
    t = data[0]
    w = struct.unpack_from('<H', data, 1)[0]
    h = struct.unpack_from('<H', data, 3)[0]
    if t > 2 or w == 0 or w > 0x8000 or h == 0 or h > 0x8000:
        raise ValueError('bad header type=%d w=%d h=%d' % (t, w, h))
    if t == 0:
        out, _ = lz_decompress(data, 5, 1, 3)
        need = w * h * 3
        if len(out) < need:
            raise ValueError('v0 short: got %d need %d' % (len(out), need))
        # BGR -> RGB，用 PIL raw mode 直接读，避免 Python 逐像素循环
        return Image.frombytes('RGB', (w, h), out[:need], 'raw', 'BGR'), t
    if t == 1:
        out, _ = lz_decompress(data, 5, 2, 1)
        if len(out) < 2: raise ValueError('v1 short palette')
        colors = struct.unpack_from('<H', out, 0)[0]
        src = 2
        # GARbro: Color.FromArgb(out[src+3], out[src+2], out[src+1], out[src])
        # => 原始字节序 [B, G, R, A]；PIL P 调色板按 [R,G,B,A] 排，带 alpha。
        palette = []
        for i in range(colors):
            b, g, r, a = out[src], out[src+1], out[src+2], out[src+3]
            palette.extend((r, g, b, a))
            src += 4
        need = w * h
        idx = out[src:src+need]
        if len(idx) < need:
            raise ValueError('v1 short index: got %d need %d' % (len(idx), need))
        img = Image.frombytes('P', (w, h), bytes(idx[:need]))
        pal = palette + [0, 0, 0, 0] * (256 - colors)
        img.putpalette(pal[:1024], 'RGBA')
        return img.convert('RGBA'), t
    # type 2
    tile_count = struct.unpack_from('<i', data, 5)[0]
    if tile_count <= 0 or tile_count > 0x10000:
        raise ValueError('v2 bad tile_count=%d' % tile_count)
    p = 9
    tiles = []
    for i in range(tile_count):
        tx = struct.unpack_from('<i', data, p)[0]; p += 4
        ty = struct.unpack_from('<i', data, p)[0]; p += 4
        p += 0x10  # skip 16
        tiles.append([tx, ty, 0, 0])
    stream, _ = lz_decompress(data, p, 2, 1)
    if len(stream) < 4: raise ValueError('v2 short stream')
    cnt = struct.unpack_from('<i', stream, 0)[0]
    if cnt != tile_count:
        raise ValueError('v2 tile_count mismatch %d != %d' % (cnt, tile_count))
    sp = 4
    for i in range(tile_count):
        off = struct.unpack_from('<I', stream, sp)[0]; sp += 4
        ln = struct.unpack_from('<i', stream, sp)[0]; sp += 4
        tiles[i][2] = off; tiles[i][3] = ln
    main = None
    for t2 in tiles:
        if t2[3] != 0:
            main = t2; break
    if main is None:
        raise ValueError('v2 no non-empty tile')
    tp = main[2]
    if tp + 4 > len(stream): raise ValueError('v2 tile off oob')
    tile_type = struct.unpack_from('<H', stream, tp)[0]
    subtile_count = struct.unpack_from('<H', stream, tp+2)[0]
    if tile_type != 1:
        raise ValueError('v2 tile_type=%d' % tile_type)
    sp = tp + 4 + 0x70
    canvas = bytearray(w * h * 4)
    dst_stride = w * 4
    for i in range(subtile_count):
        if sp + 92 > len(stream): raise ValueError('v2 subtile header oob')
        sx = struct.unpack_from('<H', stream, sp)[0]
        sy = struct.unpack_from('<H', stream, sp+2)[0]
        sp += 6  # x,y,skip i16
        sw = struct.unpack_from('<H', stream, sp)[0]
        sh = struct.unpack_from('<H', stream, sp+2)[0]
        sp += 4
        sp += 0x52  # skip 82
        sx += main[0]; sy += main[1]
        if sx + sw > w or sy + sh > h:
            raise ValueError('v2 subtile oob sx=%d sy=%d sw=%d sh=%d w=%d h=%d' % (sx, sy, sw, sh, w, h))
        need = sw * sh * 4
        if sp + need > len(stream): raise ValueError('v2 subtile data oob')
        tile_data = stream[sp:sp+need]; sp += need
        for row in range(sh):
            d = (sy + row) * dst_stride + sx * 4
            s = row * sw * 4
            canvas[d:d+sw*4] = tile_data[s:s+sw*4]
    # BGRA -> RGBA，用 PIL raw mode 直接读
    return Image.frombytes('RGBA', (w, h), bytes(canvas), 'raw', 'BGRA'), t

def decode_g00_multitile(data):
    """type2 变体：多个非空 tile 块各自带 subtile 数据（如地图大图）。

    标准 G00 type2 只有一个非空 tile，GARbro 只取第一个；此变体需遍历全部。
    返回 (PIL.Image, 2)。
    """
    w = struct.unpack_from('<H', data, 1)[0]
    h = struct.unpack_from('<H', data, 3)[0]
    tile_count = struct.unpack_from('<i', data, 5)[0]
    p = 9
    txy = []
    for i in range(tile_count):
        tx = struct.unpack_from('<i', data, p)[0]
        ty = struct.unpack_from('<i', data, p + 4)[0]
        txy.append((tx, ty))
        p += 24
    stream, _ = lz_decompress(data, p, 2, 1)
    cnt = struct.unpack_from('<i', stream, 0)[0]
    sp = 4
    tiles = []
    for i in range(cnt):
        off = struct.unpack_from('<I', stream, sp)[0]
        ln = struct.unpack_from('<i', stream, sp + 4)[0]
        sp += 8
        tiles.append((off, ln))
    canvas = bytearray(w * h * 4)
    dst_stride = w * 4
    drawn = 0
    for i, (off, ln) in enumerate(tiles):
        if ln == 0 or off + 4 > len(stream):
            continue
        tt, sub_count = struct.unpack_from('<HH', stream, off)
        if tt != 1:
            continue
        sp2 = off + 4 + 0x70
        tx, ty = txy[i] if i < len(txy) else (0, 0)
        for j in range(sub_count):
            if sp2 + 92 > len(stream):
                break
            sx = struct.unpack_from('<H', stream, sp2)[0]
            sy = struct.unpack_from('<H', stream, sp2 + 2)[0]
            sp2 += 6
            sw = struct.unpack_from('<H', stream, sp2)[0]
            sh = struct.unpack_from('<H', stream, sp2 + 2)[0]
            sp2 += 4 + 0x52
            sx += tx; sy += ty
            if sx + sw > w or sy + sh > h or sw == 0 or sh == 0:
                continue
            need = sw * sh * 4
            if sp2 + need > len(stream):
                continue
            tile_data = stream[sp2:sp2 + need]
            sp2 += need
            for row in range(sh):
                d = (sy + row) * dst_stride + sx * 4
                s = row * sw * 4
                canvas[d:d + sw * 4] = tile_data[s:s + sw * 4]
                drawn += 1
    if drawn == 0:
        raise ValueError('multitile: no subtile drawn')
    return Image.frombytes('RGBA', (w, h), bytes(canvas), 'raw', 'BGRA'), 2

def iter_files(inp):
    if os.path.isfile(inp):
        yield inp
    else:
        for dp, _, ns in os.walk(inp):
            for n in ns:
                if n.lower().endswith(('.g00', '.g01')):
                    yield os.path.join(dp, n)

def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    flags = set(a for a in sys.argv[1:] if a.startswith('--'))
    inp, outdir = args[0], args[1]
    limit = None
    for a in flags:
        if a.startswith('--limit='):
            limit = int(a.split('=', 1)[1])
    os.makedirs(outdir, exist_ok=True)
    ok = bad = 0
    tcount = {}
    skip_existing = '--fresh' not in flags
    for p in iter_files(inp):
        # 保留原扩展名以免 .g00/.g01 同名互相覆盖：BG001.g00 -> BG001.g00.png
        name = os.path.basename(p) + '.png'
        dst = os.path.join(outdir, name)
        if skip_existing and os.path.exists(dst) and os.path.getsize(dst) >= 500:
            ok += 1
            continue
        try:
            data = open(p, 'rb').read()
            img, t = decode_g00(data)
            # type2 标准路径只取第一个非空 tile；若结果全透明但存在多个非空 tile，
            # 改用 multitile 路径重解（如地图大图 dg_fd_mapw_*）。
            if t == 2 and img.getextrema()[3] == (0, 0):
                try:
                    img2, t2 = decode_g00_multitile(data)
                    if img2.getextrema()[3] != (0, 0):
                        img = img2
                except Exception:
                    pass
            img.save(dst, 'PNG', compress_level=1)
            ok += 1
            tcount[t] = tcount.get(t, 0) + 1
        except Exception as e:
            bad += 1
            print('BAD', p, '->', str(e)[:120])
        if limit and ok + bad >= limit:
            break
    print('DONE ok=%d bad=%d types=%s outdir=%s' % (ok, bad, tcount, outdir))

if __name__ == '__main__':
    main()
