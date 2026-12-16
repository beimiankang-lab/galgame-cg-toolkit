#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""全量校验：源 g00/g01 数量 == PNG 数量，且每张 PNG 可正常 load、尺寸合法。"""
import os, sys
from PIL import Image

def verify(src, dst):
    srcs = []
    for dp, _, ns in os.walk(src):
        for n in ns:
            if n.lower().endswith(('.g00', '.g01')):
                srcs.append(os.path.join(dp, n))
    pngs = []
    for dp, _, ns in os.walk(dst):
        for n in ns:
            if n.lower().endswith('.png'):
                pngs.append(os.path.join(dp, n))
    print('SRC count=%d  PNG count=%d' % (len(srcs), len(pngs)))
    missing = []
    for s in srcs:
        expect = os.path.join(dst, os.path.basename(s) + '.png')
        if not os.path.exists(expect):
            missing.append(expect)
    print('missing=%d' % len(missing))
    for m in missing[:10]:
        print('  MISSING', m)
    bad = []
    zero = []
    for i, p in enumerate(pngs):
        try:
            im = Image.open(p)
            im.load()
            if im.width == 0 or im.height == 0:
                zero.append(p)
        except Exception as e:
            bad.append((p, str(e)[:60]))
        if (i + 1) % 2000 == 0:
            print('  ...checked %d' % (i + 1))
    print('unreadable=%d  zero-size=%d' % (len(bad), len(zero)))
    for p, e in bad[:10]:
        print('  BAD', p, e)
    total_mb = sum(os.path.getsize(p) for p in pngs) / 1024 / 1024
    print('total PNG size=%.1f MB' % total_mb)

if __name__ == '__main__':
    verify(sys.argv[1], sys.argv[2])
