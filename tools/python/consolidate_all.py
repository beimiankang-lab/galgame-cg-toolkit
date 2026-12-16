#!/usr/bin/env python3
"""把所有已解析游戏的图片统一汇总到 D:\Galgame\CG\<游戏>\<类别>\.
复制(不移动)以保留原始提取结果. Vol2 依据 CG 编号区分剧情CG与成人CG.
"""
import os, re, shutil, collections

CG = r'D:\Galgame\CG'
TOOL = r'D:\Galgame\_CG提取工具'

# Vol2 成人 CG 编号段 (来自 adultsonly.xp3)
ADULT_NUMS = {3, 4, 15, 16, 17, 18, 21, 22, 23, 24}


def longpath(p):
    return "\\\\?\\" + os.path.abspath(p) if os.name == 'nt' else p


def copy_flat(src_dir, dst_dir, exts=('.png', '.jpg', '.jpeg', '.bmp', '.webp')):
    """复制 src_dir 下所有(含子目录)指定扩展名文件到 dst_dir 根, 扁平化."""
    os.makedirs(longpath(dst_dir), exist_ok=True)
    n = 0
    for dp, dn, fn in os.walk(src_dir):
        for f in fn:
            if not f.lower().endswith(exts):
                continue
            s = os.path.join(dp, f)
            d = os.path.join(dst_dir, f)
            if os.path.exists(longpath(d)):
                base, ext = os.path.splitext(f)
                k = 2
                while os.path.exists(longpath(os.path.join(dst_dir, '%s_%d%s' % (base, k, ext)))):
                    k += 1
                d = os.path.join(dst_dir, '%s_%d%s' % (base, k, ext))
            shutil.copy2(longpath(s), longpath(d))
            n += 1
    return n


def copy_subtree(src, dst):
    """整棵子树复制(src 的子目录名保留为 dst 下的子目录)."""
    if not os.path.isdir(src):
        return 0
    n = 0
    for dp, dn, fn in os.walk(src):
        rel = os.path.relpath(dp, src)
        target = os.path.join(dst, rel) if rel != '.' else dst
        os.makedirs(longpath(target), exist_ok=True)
        for f in fn:
            shutil.copy2(longpath(os.path.join(dp, f)), longpath(os.path.join(target, f)))
            n += 1
    return n


def classify_vol2_name(fname):
    low = fname.lower()
    if low.startswith('thum_'):
        return 'CG缩略图'
    if low.startswith('cg2_sd') or '演出用' in low:
        return 'CG-演出SD'
    if low.startswith('censored_'):
        return 'CG-成人打码'
    m = re.match(r'cg2_(\d+)', low)
    if m:
        return 'CG-成人' if int(m.group(1)) in ADULT_NUMS else 'CG-事件'
    if low.startswith('scene'):
        return 'CG-场景'
    return None


def do_vol0():
    g = os.path.join(CG, '猫娘乐园Vol.0')
    base = os.path.join(TOOL, 'vol0_named')
    counts = collections.Counter()
    for dp, dn, fn in os.walk(base):
        for f in fn:
            if not f.lower().endswith('.png'):
                continue
            rel = os.path.relpath(dp, base).split(os.sep)
            cat = rel[0] if rel != '.' and rel[0] else '根'
            low = f.lower()
            # 根目录 zero_*.png 被错分成 "其他_zero_*.png" 目录
            if cat.startswith('其他_zero_') or low.startswith('zero_'):
                cat = 'CG-事件'
            elif cat == 'CG缩略图':
                cat = 'CG-缩略图'
            elif cat == '图像_UI':
                cat = '界面UI'
            elif cat == 'UI立绘':
                cat = '立绘'
            elif cat == '背景_BG':
                cat = '背景'
            elif cat.startswith('其他_') and cat not in ('其他_rule', '其他_sysscn', '其他_system'):
                cat = 'CG-事件'
            elif cat.startswith('其他_'):
                cat = '系统UI'
            d = os.path.join(g, cat)
            os.makedirs(longpath(d), exist_ok=True)
            s = os.path.join(dp, f)
            dd = os.path.join(d, f)
            if os.path.exists(longpath(dd)):
                b, e = os.path.splitext(f)
                k = 2
                while os.path.exists(longpath(os.path.join(d, '%s_%d%s' % (b, k, e)))):
                    k += 1
                dd = os.path.join(d, '%s_%d%s' % (b, k, e))
            shutil.copy2(longpath(s), longpath(dd))
            counts[cat] += 1
    print('Vol0:', dict(counts))


def do_vol1():
    g = os.path.join(CG, '猫娘乐园Vol.1')
    src = os.path.join(TOOL, 'vol1_cg')
    total = 0
    for cat in os.listdir(src):
        d = os.path.join(src, cat)
        if os.path.isdir(d):
            total += copy_flat(d, os.path.join(g, cat))
    print('Vol1: copied', total)


def do_vol2():
    g = os.path.join(CG, '猫娘乐园Vol.2')
    base = os.path.join(TOOL, 'vol2_named')
    counts = collections.Counter()
    for dp, dn, fn in os.walk(base):
        for f in fn:
            if not f.lower().endswith('.png'):
                continue
            rel = os.path.relpath(dp, base).split(os.sep)
            cat = rel[0] if rel != '.' and rel[0] else '根'
            low = f.lower()
            # 其他_*.png 目录里是 CG 内容
            if cat.startswith('其他_') and cat.endswith('.png'):
                cat2 = classify_vol2_name(f) or 'CG-事件'
            elif cat == 'CG缩略图':
                cat2 = 'CG-缩略图'
            elif cat == '图像_UI':
                cat2 = '界面UI'
            elif cat == 'UI立绘':
                cat2 = '立绘'
            elif cat == '背景_BG':
                cat2 = '背景'
            elif cat.startswith('其他_'):
                cat2 = '系统UI'
            else:
                cat2 = cat
            d = os.path.join(g, cat2)
            os.makedirs(longpath(d), exist_ok=True)
            s = os.path.join(dp, f)
            dd = os.path.join(d, f)
            if os.path.exists(longpath(dd)):
                b, e = os.path.splitext(f)
                k = 2
                while os.path.exists(longpath(os.path.join(d, '%s_%d%s' % (b, k, e)))):
                    k += 1
                dd = os.path.join(d, '%s_%d%s' % (b, k, e))
            shutil.copy2(longpath(s), longpath(dd))
            counts[cat2] += 1
    print('Vol2:', dict(counts))


EXISTING = {
    '猫娘乐园After': r'D:\Galgame\猫娘乐园After_CG',
    '猫娘乐园Vol.4': r'D:\Galgame\猫娘乐园Vol.4_CG',
    '可塑性记忆': r'D:\Galgame\可塑性记忆_CG',
    '少女Minority': r'D:\Galgame\少女Minority_CG',
}


def do_existing():
    for game, src in EXISTING.items():
        dst = os.path.join(CG, game)
        n = copy_subtree(src, dst)
        print('%s: copied %d' % (game, n))


if __name__ == '__main__':
    os.makedirs(longpath(CG), exist_ok=True)
    do_vol0()
    do_vol1()
    do_vol2()
    do_existing()
    print('DONE')
