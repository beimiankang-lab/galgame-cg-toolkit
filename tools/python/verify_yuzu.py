#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_yuzu.py — verify extracted PNGs: magic, IEND, dimensions, count, size."""
import os, struct

GAMES = ['Riddle Joker', '千恋万花', '星光咖啡馆与死神之蝶']

def check_png(path):
    """Return (ok, dims, err)."""
    size = os.path.getsize(path)
    if size < 45:
        return False, None, 'too small'
    with open(path, 'rb') as f:
        head = f.read(33)
        if head[:8] != b'\x89PNG\r\n\x1a\n':
            return False, None, 'bad magic'
        if head[12:16] != b'IHDR':
            return False, None, 'no IHDR'
        w, h = struct.unpack('>II', head[16:24])
        # check IEND at tail
        f.seek(size - 12)
        tail = f.read(12)
        if tail[4:8] != b'IEND':
            return False, (w, h), 'no IEND'
    return True, (w, h), None

total_files = 0
total_bad = 0
for game in GAMES:
    out = os.path.join(r'D:\Galgame\CG', game)
    files = [os.path.join(out, f) for f in os.listdir(out) if f.lower().endswith(('.png', '.png8'))]
    files += [os.path.join(out, f) for f in os.listdir(out)
              if f.lower().endswith(('.jpg', '.jpeg', '.bmp', '.tga'))]
    files = sorted(set(files))
    ok = 0; bad = 0; mb = 0.0
    dims = set()
    bad_examples = []
    for p in files:
        mb += os.path.getsize(p) / 1024 / 1024
        good, d, err = check_png(p)
        if good:
            ok += 1
            if d: dims.add(d)
        else:
            bad += 1
            if len(bad_examples) < 5:
                bad_examples.append((os.path.basename(p), err))
    total_files += len(files); total_bad += bad
    print(f'=== {game}: {len(files)} files, {ok} OK, {bad} BAD, {mb:.1f} MB ===')
    print(f'    dimensions: {sorted(dims)[:10]}{" ..." if len(dims)>10 else ""} ({len(dims)} unique)')
    if bad_examples:
        print(f'    bad examples: {bad_examples}')

print(f'\n=== TOTAL: {total_files} files, {total_bad} bad ===')
