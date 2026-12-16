# -*- coding: utf-8 -*-
import sys, os, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import extract

d = r'D:\Galgame\苍之彼方的四重奏\Aokana_Data'
dats = ['bg.dat','bg2.dat','evcg.dat','evcg2.dat','adult.dat','sprites.dat','sprites2.dat','system.dat','patch.dat']

for dat in dats:
    p = os.path.join(d, dat)
    if not os.path.exists(p):
        print(f'### {dat}: MISSING'); continue
    try:
        with open(p,'rb') as f:
            files = extract.getInfo(f)
    except Exception as e:
        print(f'### {dat}: ERROR {e}'); continue
    dirs = collections.Counter()
    exts = collections.Counter()
    total = 0
    for name, pos, length, k in files:
        total += length
        dirs[name.split('/')[0] if '/' in name else '(root)'] += 1
        exts[os.path.splitext(name)[1].lower()] += 1
    print(f'### {dat}: {len(files)} files, {total/1024/1024:.1f} MB')
    print('   dirs:', dict(dirs.most_common(20)))
    print('   exts:', dict(exts.most_common(20)))
