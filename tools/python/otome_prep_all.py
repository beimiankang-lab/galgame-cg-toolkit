# -*- coding: utf-8 -*-
"""Prepare all target CG/BG entries of 少女领域 data.xp3 as decompressed .bin + meta for C# Cx decryption."""
import sys, mmap, os, zlib, shutil
sys.path.insert(0, r'D:\Galgame\_CG提取工具\nine_tool_a_ref\carrotciallo\repo\9nine-ep1-chs-main')
from tool import xp3

XP3 = r'D:\Galgame\少女领域\data.xp3'
WORK = r'C:\Users\46311\AppData\Local\Temp\otome_cx_all'
if os.path.exists(WORK):
    shutil.rmtree(WORK)
os.makedirs(WORK)

# CG/BG target prefixes: evimage (event CG), bgimage (background), image (misc CG/UI)
PREFIXES = ('evimage/', 'bgimage/', 'image/')

with open(XP3, 'rb') as fp:
    data = mmap.mmap(fp.fileno(), 0, access=mmap.ACCESS_READ)
    entries = xp3.parse_xp3(data, show_log=False)
    n = 0
    for i, e in enumerate(entries):
        if not e.name or not e.name.startswith(PREFIXES) or not e.segms or e.adlr is None:
            continue
        # collect decompressed bytes across all segments
        chunks = []
        ok = True
        for s in e.segms:
            raw = bytes(data[s.offset:s.offset+s.zsize])
            if s.flags & 1:  # zlib
                try:
                    raw = zlib.decompress(raw)
                except Exception as ex:
                    ok = False
                    break
            chunks.append(raw)
        if not ok:
            continue
        dec = b''.join(chunks)
        stem = f'{i:05d}'
        with open(os.path.join(WORK, stem + '.bin'), 'wb') as f:
            f.write(dec)
        with open(os.path.join(WORK, stem + '.meta'), 'w', encoding='utf-8') as f:
            f.write(f'{e.adlr.hash:08x}\n{e.name}\n')
        n += 1
    data.close()
print('PREPARED', n, 'entries ->', WORK)
