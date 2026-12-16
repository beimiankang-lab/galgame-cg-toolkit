#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""run_yuzu_extract.py — drive batch_xp3.exe to extract Yuzu-Soft CG+BG."""
import os, subprocess, time

WORK = r'D:\Galgame\_CG提取工具\nine_tool_a_ref\GARbroMod'
EXE = os.path.join(WORK, 'batch_xp3.exe')

JOBS = [
    ('Riddle Joker', 'Riddle Joker', r'D:\Galgame\Riddle Joker',
     ['evimage.xp3', 'fgimage.xp3', 'bgimage.xp3']),
    ('千恋万花', 'Senren＊Banka', r'D:\Galgame\千恋万花',
     ['evimage1080.xp3', 'fgimage1080.xp3', 'bgimage1080.xp3']),
    ('星光咖啡馆与死神之蝶', 'Café Stella to Shinigami no Chou', r'D:\Galgame\星光咖啡馆与死神之蝶',
     ['evimage.xp3', 'fgimage.xp3', 'bgimage.xp3']),
]

for game, title, src_dir, archives in JOBS:
    out = os.path.join(r'D:\Galgame\CG', game)
    os.makedirs(out, exist_ok=True)
    for arc in archives:
        src = os.path.join(src_dir, arc)
        print(f'=== [{game}] {arc} -> {out} ===', flush=True)
        t0 = time.time()
        proc = subprocess.run([EXE, src, title, out], cwd=WORK,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        txt = proc.stdout.decode('utf-8', errors='replace')
        for line in txt.splitlines():
            if line.startswith('[') or 'BAD' in line or 'FAIL' in line:
                print('  ' + line, flush=True)
        print(f'  elapsed {time.time()-t0:.1f}s, rc={proc.returncode}', flush=True)

print('=== FINAL COUNTS ===', flush=True)
for game, _, _, _ in JOBS:
    out = os.path.join(r'D:\Galgame\CG', game)
    files = [f for f in os.listdir(out) if os.path.isfile(os.path.join(out, f))]
    mb = sum(os.path.getsize(os.path.join(out, f)) for f in files) / 1024 / 1024
    print(f'{game}: {len(files)} files, {mb:.1f} MB', flush=True)
