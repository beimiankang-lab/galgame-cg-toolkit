# -*- coding: utf-8 -*-
import sys, os, io, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import extract

D = r'D:\Galgame\苍之彼方的四重奏\Aokana_Data'
DATLIST = ['bg.dat','bg2.dat','evcg.dat','evcg2.dat','adult.dat','sprites.dat','sprites2.dat','patch.dat']

# 全局索引: name(带扩展名) -> (dat, pos, len, key)
idx = {}
for dat in DATLIST:
    p = os.path.join(D, dat)
    if not os.path.exists(p): continue
    with open(p,'rb') as f:
        for name,pos,l,k in extract.getInfo(f):
            idx[name] = (dat,pos,l,k)
print('全局索引文件数:', len(idx))

def find_layer(stem):
    # 图层 stem 可能对应多个目录, 优先 hi-res
    cands = []
    for prefix in ['evcg_hi','evcg','hevcg_hi','hevcg','sd_hi','sd']:
        n = f'{prefix}/{stem}.webp'
        if n in idx: cands.append((prefix,n))
    return cands

# vcglist 覆盖度
vcg_path = os.path.join(os.path.dirname(os.path.abspath(__file__)),'defs','vcglist.csv')
lines = [ln.strip() for ln in open(vcg_path,'r',encoding='utf-8',errors='replace') if ln.strip()]
missing = collections.Counter()
full = 0
partial = 0
for ln in lines:
    toks = ln.split()
    layers = toks[1:]
    for stem in layers:
        c = find_layer(stem)
        if not c:
            missing[stem] += 1
print('vcglist 行数:', len(lines))
print('缺失图层 token 数:', len(missing), '总缺失次数:', sum(missing.values()))
for stem,cnt in missing.most_common(30):
    print('   MISS', stem, cnt)

# 检查第一个 token(CG名)是否有图层
nologo = 0
for ln in lines:
    toks = ln.split()
    if len(toks) < 2: nologo += 1
print('无图层的行:', nologo)

# bglist 覆盖度
bgp = os.path.join(os.path.dirname(os.path.abspath(__file__)),'defs','bglist.csv')
bg_names=[]
for ln in open(bgp,'r',encoding='utf-8',errors='replace'):
    bg_names += ln.split()
print('\nbglist 名称数:', len(bg_names))
bgmiss=[n for n in bg_names if not any((f'{pre}/{n}.webp' in idx) for pre in ['bg_hi','bg'])]
print('bglist 缺失:', len(bgmiss), bgmiss[:20])
