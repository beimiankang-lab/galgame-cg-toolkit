# -*- coding: utf-8 -*-
"""Verify all images under CG\美少女万华镜 can be decoded by PIL."""
import os, sys, collections
from PIL import Image

root = r'D:\Galgame\CG\美少女万华镜'
ok = 0
bad = []
sizes = collections.Counter()
exts = collections.Counter()
for dp, ds, fs in os.walk(root):
    for f in fs:
        p = os.path.join(dp, f)
        exts[os.path.splitext(f)[1].lower()] += 1
        try:
            with Image.open(p) as im:
                im.load()
                sizes[im.size] += 1
            ok += 1
        except Exception as e:
            bad.append((os.path.relpath(p, root), str(e)[:120]))
print('OK', ok, 'BAD', len(bad))
print('EXT', dict(exts))
print('TOP SIZES', sizes.most_common(12))
for rel, err in bad[:40]:
    print('BAD:', rel, '::', err)
