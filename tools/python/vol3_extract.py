#!/usr/bin/env python3
"""Extract all CG images from Nekopara Vol.3 KIF (*.int) archives.

Pipeline: KIF Blowfish decrypt -> HG-3 frame decode -> PNG -> Pillow verify.
Output: D:\\Galgame\\猫娘乐园Vol.3_CG\\{事件CG,背景,其他}/
"""
import os, sys, json, time, collections, traceback
from PIL import Image
sys.path.insert(0, r'D:\Galgame\_CG提取工具')
from vol3_kif import KIFArchive
from vol3_hg3 import decode_hg3

GAME = r'D:\Galgame\猫娘乐园 Vol.3 绽香猫娘姐妹'
OUT = r'D:\Galgame\猫娘乐园Vol.3_CG'
CATS = {'image_ev.int': '事件CG', 'image_bg.int': '背景', 'image_fg.int': '其他',
        'image_sys.int': '其他', 'update00.int': '其他'}
os.makedirs(OUT, exist_ok=True)
for c in set(CATS.values()):
    os.makedirs(os.path.join(OUT, c), exist_ok=True)

stats = []
all_sizes = collections.Counter()
failures = []
total_frames = 0
t0 = time.time()

for fn, cat in CATS.items():
    path = os.path.join(GAME, fn)
    if not os.path.exists(path):
        print('SKIP missing', fn, flush=True); continue
    arc = KIFArchive(path)
    hg3_idxs = []
    for i, e in enumerate(arc.entries):
        if e['size'] < 12: continue
        if arc.read_head(i, 4) == b'HG-3':
            hg3_idxs.append(i)
    print(f'[{fn}] entries={len(arc.entries)} HG3={len(hg3_idxs)}', flush=True)
    n_frames = 0; n_ok = 0; n_bad = 0
    for i in hg3_idxs:
        e = arc.entries[i]
        label = f'{fn[:-4]}_{i:04d}'
        try:
            data = arc.read(i)
            frames = list(decode_hg3(data))
            for bidx, iid, im in frames:
                total_frames += 1; n_frames += 1
                name = f'{label}_b{bidx:02d}_f{iid:03d}.png'
                out_path = os.path.join(OUT, cat, name)
                im.save(out_path, 'PNG', optimize=False)
                with Image.open(out_path) as chk:
                    chk.verify()
                with Image.open(out_path) as chk:
                    chk.load()
                    all_sizes[chk.size] += 1
                n_ok += 1
        except Exception as ex:
            n_bad += 1
            failures.append((fn, i, str(ex)))
            print(f'  FAIL {label}: {ex}', flush=True)
    print(f'  -> frames={n_frames} verified={n_ok} failed_entries={n_bad}', flush=True)
    stats.append({'archive': fn, 'category': cat, 'entries': len(arc.entries),
                  'hg3_entries': len(hg3_idxs), 'frames': n_frames,
                  'verified': n_ok, 'failed_entries': n_bad})

# write report
report = {'elapsed_sec': round(time.time()-t0, 1), 'total_frames': total_frames,
          'verified': sum(s['verified'] for s in stats), 'archives': stats,
          'size_distribution': [{'w': w, 'h': h, 'count': c}
                                for (w, h), c in sorted(all_sizes.items(),
                                                        key=lambda x: -x[1])],
          'failures': [{'archive': a, 'entry': i, 'error': e} for a, i, e in failures]}
with open(os.path.join(OUT, '_report.json'), 'w', encoding='utf-8') as f:
    json.dump(report, f, ensure_ascii=False, indent=2)
print('DONE', json.dumps({k: report[k] for k in ('total_frames','verified','elapsed_sec')},
                         ensure_ascii=False), flush=True)
print('sizes top:', report['size_distribution'][:10], flush=True)
print('failures:', len(failures), flush=True)
