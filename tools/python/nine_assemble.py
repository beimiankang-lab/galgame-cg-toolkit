# -*- coding: utf-8 -*-
"""
9-nine CG 批量装配脚本（最后一公里）

用法：
  python nine_assemble.py --game 雪色雪花雪余痕 --decrypt <解密模块路径>

解密模块需提供函数：
  decrypt_entry(raw: bytes, adlr: int, entry_index: int) -> bytes
    输入：XP3 条目原始密文字节、该条目的 adlr(校验值)、条目序号
    输出：解密后的完整 PNG 字节（应能通过 PIL 打开）

本脚本负责：
  1. 解析 evimage.xp3 索引，逐个读取密文条目
  2. 调用解密模块
  3. 用 nine_names_all.json 的 hnfn 表按 adlr 还原真实文件名
  4. 输出到 D:\Galgame\CG\<游戏名>\
  5. PIL 验证每张图，统计成功/失败
"""
import sys, os, json, argparse, importlib.util, struct

BASE = r'D:\Galgame'
CG = os.path.join(BASE, 'CG')
TOOL = r'D:\Galgame\_CG提取工具'
NAMES_JSON = os.path.join(TOOL, 'nine_names_all.json')

GAME_XP3 = {
    '9-nine-春色春恋春熙风': 'evimage.xp3',
    '9-nine-九次九日九重色': 'evimage.xp3',
    '9-nine-天色天歌天籁音': 'evimage.xp3',
    '9nine-新章': 'evimage.xp3',
    '9-nine-雪色雪花雪余痕': 'evimage.xp3',
}


def load_names():
    return json.load(open(NAMES_JSON, encoding='utf-8'))


def load_decrypt(path):
    spec = importlib.util.spec_from_file_location('nine_decrypt_impl', path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    fn = getattr(m, 'decrypt_entry', None)
    if fn is None:
        raise RuntimeError('解密模块缺少 decrypt_entry(raw, adlr, entry_index) 函数')
    return fn


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--game', required=True, help='游戏名（nine_names_all.json 的键）')
    ap.add_argument('--decrypt', required=True, help='解密模块 .py 路径')
    ap.add_argument('--outdir', default=None, help='输出目录，默认 D:\\Galgame\\CG\\<游戏名>')
    args = ap.parse_args()

    sys.path.insert(0, TOOL)
    import nekopara_xp3_unpack as U

    names = load_names()
    if args.game not in names:
        print('未知游戏。可选：', list(names.keys()))
        return
    name_map = names[args.game]  # hash8hex -> 真实文件名

    xp3 = os.path.join(BASE, args.game, GAME_XP3[args.game])
    outdir = args.outdir or os.path.join(CG, args.game, '事件CG')
    os.makedirs(outdir, exist_ok=True)

    decrypt = load_decrypt(args.decrypt)

    entries, rawnames = U.parse_index(U.read_index_blob(xp3))
    print(f'{args.game}: {len(entries)} 条目, 输出 {outdir}')

    ok = fail = skipped = 0
    fails = []
    with open(xp3, 'rb') as f:
        for i, e in enumerate(entries):
            adlr, segs, nm, enc = e
            # adlr 低8位hex是 hnfn 表键
            key = f'{adlr & 0xffffffff:08x}'
            realname = name_map.get(key)
            if realname is None:
                skipped += 1
                continue
            if not str(realname).lower().endswith('.png'):
                skipped += 1
                continue
            bz, ofs, osize, asize = segs[0]
            f.seek(ofs)
            raw = f.read(asize)
            try:
                png = decrypt(raw, adlr, i)
                # 校验 PNG 魔数
                if not png.startswith(b'\x89PNG\r\n\x1a\n'):
                    raise ValueError('输出非PNG魔数: ' + png[:8].hex())
                outpath = os.path.join(outdir, os.path.basename(realname))
                with open(outpath, 'wb') as of:
                    of.write(png)
                ok += 1
            except Exception as ex:
                fail += 1
                fails.append((key, realname, str(ex)[:100]))
            if (i + 1) % 100 == 0:
                print(f'  {i+1}/{len(entries)} ok={ok} fail={fail} skip={skipped}')

    print(f'\n完成: ok={ok} fail={fail} skip={skipped}')
    if fails:
        print('失败样例(前10):')
        for k, n, e in fails[:10]:
            print(f'  {k} {n}: {e}')

    # PIL 验证
    try:
        from PIL import Image
        files = [os.path.join(outdir, f) for f in os.listdir(outdir) if f.lower().endswith('.png')]
        vok = 0
        for p in files:
            try:
                with Image.open(p) as im:
                    im.verify()
                vok += 1
            except Exception:
                pass
        print(f'PIL验证: {vok}/{len(files)} 通过')
    except Exception:
        pass


if __name__ == '__main__':
    main()
