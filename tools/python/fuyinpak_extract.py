#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""FUYINPAK (汉化补丁 cnbg.paz)：28字节头 + 连续无间隙 PNG。按签名切出。"""
import os, sys, re
from PIL import Image

SIG = b'\x89PNG\r\n\x1a\n'
IEND = b'IEND\xaeB`\x82'

def extract(src, dst):
    os.makedirs(dst, exist_ok=True)
    d = open(src, 'rb').read()
    starts = [m.start() for m in re.finditer(re.escape(SIG), d)]
    ok = 0
    for i, s in enumerate(starts):
        e = d.find(IEND, s)
        if e < 0:
            print('  no IEND for', i); continue
        e += len(IEND)
        png = d[s:e]
        name = 'cnbg_%02d.png' % (i + 1)
        path = os.path.join(dst, name)
        open(path, 'wb').write(png)
        try:
            im = Image.open(path); im.load()
            ok += 1
        except Exception as ex:
            print('  BAD', name, ex); os.remove(path)
    print('%s: found=%d ok=%d' % (os.path.basename(src), len(starts), ok))

if __name__ == '__main__':
    extract(sys.argv[1], sys.argv[2])
