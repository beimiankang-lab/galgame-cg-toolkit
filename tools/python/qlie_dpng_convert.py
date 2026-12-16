# -*- coding: utf-8 -*-
"""把 QLIE DPNG (tiled PNG) 合成为完整 PNG。
用法: qlie_dpng_convert.py <src_dir> <dst_dir>
递归扫描 src_dir 下所有 DPNG 文件，合成后按相对路径写入 dst_dir；
普通 PNG/JPG 直接复制。
"""
import os, sys, struct, io, shutil
from PIL import Image

def is_dpng(path):
    try:
        with open(path, 'rb') as f:
            return f.read(4) == b'DPNG'
    except Exception:
        return False

def convert_dpng(src, dst):
    data = open(src, 'rb').read()
    if len(data) < 0x14 or data[:4] != b'DPNG':
        raise ValueError('not DPNG')
    tc = struct.unpack_from('<i', data, 8)[0]
    w, h = struct.unpack_from('<II', data, 12)
    if tc <= 0 or w == 0 or h == 0 or w > 20000 or h > 20000:
        raise ValueError(f'bad DPNG header tc={tc} w={w} h={h}')
    canvas = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    pos = 0x14
    placed = 0
    for i in range(tc):
        if pos + 28 > len(data):
            raise ValueError(f'tile {i} header out of range')
        x, y, tw, th, size = struct.unpack_from('<iiiii', data, pos)
        pos += 28
        if size == 0:
            pos += size
            continue
        if pos + size > len(data):
            raise ValueError(f'tile {i} data out of range at {pos} size={size}')
        tile_data = data[pos:pos + size]
        pos += size
        if tile_data[:8] != b'\x89PNG\r\n\x1a\n':
            raise ValueError(f'tile {i} not PNG magic: {tile_data[:8].hex()}')
        tile = Image.open(io.BytesIO(tile_data)).convert('RGBA')
        if tile.size != (tw, th):
            raise ValueError(f'tile {i} size mismatch {tile.size} vs {(tw,th)}')
        canvas.paste(tile, (x, y))
        placed += 1
    os.makedirs(os.path.dirname(dst) or '.', exist_ok=True)
    canvas.save(dst, 'PNG')
    return placed

def main():
    src_dir, dst_dir = sys.argv[1], sys.argv[2]
    total = ok = fail = 0
    for root, dirs, files in os.walk(src_dir):
        for fn in files:
            sp = os.path.join(root, fn)
            rel = os.path.relpath(sp, src_dir)
            dp = os.path.join(dst_dir, rel)
            ext = os.path.splitext(fn)[1].lower()
            if is_dpng(sp):
                total += 1
                try:
                    dp = os.path.splitext(dp)[0] + '.png'
                    convert_dpng(sp, dp)
                    ok += 1
                except Exception as e:
                    fail += 1
                    if fail <= 20:
                        print(f'FAIL {rel}: {e}')
            elif ext in ('.png', '.jpg', '.jpeg', '.bmp', '.gif'):
                os.makedirs(os.path.dirname(dp) or '.', exist_ok=True)
                shutil.copy2(sp, dp)
    print(f'DONE dpng_total={total} dpng_ok={ok} fail={fail}')

if __name__ == '__main__':
    main()
