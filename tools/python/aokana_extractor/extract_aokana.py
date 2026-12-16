# -*- coding: utf-8 -*-
"""提取苍之彼方的四重奏 CG+BG
- CG: 依据 defs/vcglist.csv 把 A/B/C 分块 alpha 合成为完整 CG (hi-res 2560x1440 优先, cn 语言层优先)
- BG: 依据 defs/bglist.csv 直接导出背景 (hi-res 优先)
- SD: vcglist 里 sd/ 前缀的 Q版 CG 也合成
输出到 D:\Galgame\CG\苍之彼方的四重奏 (图片全在根目录, 美式命名)
"""
import sys, os, io, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import extract
from PIL import Image

D = r'D:\Galgame\苍之彼方的四重奏\Aokana_Data'
TOOL = os.path.dirname(os.path.abspath(__file__))
OUT = r'D:\Galgame\CG\苍之彼方的四重奏'
DATLIST = ['bg.dat','bg2.dat','evcg.dat','evcg2.dat','adult.dat','sprites.dat','sprites2.dat','patch.dat']

# 全局索引: name -> (dat, pos, len, key)
idx = {}
handles = {}
for dat in DATLIST:
    p = os.path.join(D, dat)
    if not os.path.exists(p): continue
    f = open(p,'rb'); handles[dat] = f
    for name,pos,l,k in extract.getInfo(f):
        idx[name] = (dat,pos,l,k)

def load_img(name):
    dat,pos,l,k = idx[name]
    f = handles[dat]; f.seek(pos)
    return Image.open(io.BytesIO(extract.dd(f.read(l),k))).convert('RGBA')

# 图层查找: 优先 hi, 然后语言 cn>en>tc>jp>无语言
PREFIXES = ['evcg_hi','evcg','hevcg_hi','hevcg','sd_hi','sd','bg_hi','bg']
LANGS = ['cn','en','tc','jp']

def find_best(stem):
    cands = []
    for pre in PREFIXES:
        for lang in LANGS:
            n = f'{pre}/{lang}/{stem}.webp'
            if n in idx: cands.append((pre, lang, n))
        n = f'{pre}/{stem}.webp'
        if n in idx: cands.append((pre, 'none', n))
    if not cands: return None
    # 打分: hi 优先, 语言 cn 优先
    def score(c):
        pre, lang, n = c
        hi = 1 if '_hi' in pre else 0
        langscore = {'cn':4,'en':3,'tc':2,'jp':1,'none':0}[lang]
        return (hi, langscore)
    cands.sort(key=score, reverse=True)
    return cands[0][2]

# 读取 vcglist
vcg_lines = [ln.strip().split() for ln in open(os.path.join(TOOL,'defs','vcglist.csv'),'r',encoding='utf-8',errors='replace') if ln.strip()]

# 统计
stats = {'cg_ok':0,'cg_fail':0,'layers_missing':0,'bg_ok':0,'bg_fail':0}
failed = []
os.makedirs(OUT, exist_ok=True)

def safe_name(s):
    return ''.join(c if c not in '\\/:*?"<>|' else '_' for c in s)

# --- 合成 CG ---
for toks in vcg_lines:
    cgname = toks[0]
    layers = toks[1:]
    chosen = []
    for stem in layers:
        n = find_best(stem)
        if n: chosen.append(n)
        else: stats['layers_missing'] += 1
    if not chosen:
        stats['cg_fail'] += 1; failed.append((cgname,'no layers')); continue
    try:
        base = load_img(chosen[0])
        for ln in chosen[1:]:
            layer = load_img(ln)
            if layer.size != base.size: layer = layer.resize(base.size)
            base = Image.alpha_composite(base, layer)
        dest = os.path.join(OUT, safe_name(cgname)+'.png')
        base.save(dest)
        stats['cg_ok'] += 1
    except Exception as e:
        stats['cg_fail'] += 1; failed.append((cgname, str(e)))

# --- 导出 BG ---
bg_names = []
for ln in open(os.path.join(TOOL,'defs','bglist.csv'),'r',encoding='utf-8',errors='replace'):
    bg_names += ln.split()
for name in bg_names:
    # 优先 bg_hi, 然后 bg
    n = None
    for pre in ['bg_hi','bg']:
        if f'{pre}/{name}.webp' in idx: n = f'{pre}/{name}.webp'; break
    if not n:
        stats['bg_fail'] += 1; failed.append((name,'bg missing')); continue
    try:
        im = load_img(n)
        im.save(os.path.join(OUT, safe_name(name)+'.png'))
        stats['bg_ok'] += 1
    except Exception as e:
        stats['bg_fail'] += 1; failed.append((name, str(e)))

print('=== 结果 ===')
print(f"CG 合成成功: {stats['cg_ok']}, 失败: {stats['cg_fail']}")
print(f"BG 导出成功: {stats['bg_ok']}, 失败: {stats['bg_fail']}")
print(f"缺失图层 token 次数: {stats['layers_missing']}")
print('失败样例:', failed[:20])
for f in handles.values(): f.close()
