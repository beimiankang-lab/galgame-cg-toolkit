#!/usr/bin/env python3
"""Nekopara Vol.0/1/2 全量 XP3 解包器 -- 基于 adler32 校验通过的算法.

加密参数 (来自 krkrxp3 encryption.go):
- Vol.1 (Steam): masterKey=0x1548E29C secondary=0xD7 xorFirstByte=False
- Vol.0/Vol.2  : masterKey=0x1548E29C secondary=0xD7 xorFirstByte=True
  (此版本是光盘版/非 Steam 的 key; 已用 1182/1182 和 1332/1332 adler32 验证)

adlerKey = adlr ^ masterKey
xorKey   = fold4(adlerKey); if xorKey==0 -> secondary
if xorFirstByte: out[0] ^= (adlerKey & 0xFF); if 0 -> masterKey & 0xFF
all bytes ^= xorKey
"""
import sys, os, struct, zlib, re
sys.path.insert(0, r'D:\Galgame\_CG提取工具')
import nekopara_xp3_unpack as U

PARAMS = {
    'vol0': (0x1548E29C, 0xD7, True),
    'vol1': (0x1548E29C, 0xD7, False),
    'vol2': (0x1548E29C, 0xD7, True),
}

GAMES = {
    'vol0': r'D:\Galgame\猫娘乐园 Vol.0 水无月猫猫们的日常！',
    'vol1': r'D:\Galgame\猫娘乐园 Vol.1 La Soleil 开店了！',
    'vol2': r'D:\Galgame\猫娘乐园 Vol.2 甜蜜猫娘姐妹',
}
# 要处理的归档 (跳过 voice/bgm/sound/emote 动画立绘等纯音频/非CG)
ARCS = {
    'vol0': ['data.xp3', 'evimage.xp3'],
    'vol1': ['data.xp3', 'adultsonly.xp3', 'evimage.xp3'],
    'vol2': ['data.xp3', 'adultsonly.xp3', 'evimage.xp3'],
}
SKIP_EXT = re.compile(r'\.(ogg|wav|mp3|amv|wmv|avi|ttf|otf|csv|tjs|ks|scn|ini|txt|func|sli|dat|xml)$', re.I)


def xor_data(data, adlr, mk, sk, xf):
    adlerKey = (adlr ^ mk) & 0xFFFFFFFF
    xorKey = ((adlerKey >> 24) ^ (adlerKey >> 16) ^ (adlerKey >> 8) ^ adlerKey) & 0xFF
    if xorKey == 0:
        xorKey = sk
    out = bytearray(data)
    if xf and out:
        fk = adlerKey & 0xFF
        if fk == 0:
            fk = mk & 0xFF
        out[0] ^= fk
    if xorKey:
        t = bytes(b ^ xorKey for b in range(256))
        for i in range(len(out)):
            out[i] = t[out[i]]
    return bytes(out)


def process_archive(path, outdir, mk, sk, xf, verify=True):
    entries, name_map = U.parse_index(U.read_index_blob(path))
    print("[%s] entries=%d" % (os.path.basename(path), len(entries)), flush=True)
    ok = bad = wrote = 0
    with open(path, 'rb') as f:
        for i, (adlr, segs, nm, enc) in enumerate(entries):
            real = name_map.get(adlr, nm) or ('unnamed_%04d' % i)
            if SKIP_EXT.search(real):
                continue
            total = sum(a for (_, _, _, a) in segs)
            chunks = []
            for (bz, ofs, osize, asize) in segs:
                f.seek(ofs)
                raw = f.read(asize)
                if bz & 1:
                    try: raw = zlib.decompress(raw)
                    except Exception: raw = b''
                chunks.append(raw)
            data = b''.join(chunks)
            if enc:
                if (zlib.adler32(data) & 0xFFFFFFFF) != adlr:
                    data = xor_data(data, adlr, mk, sk, xf)
                if verify and total <= 64 * 1024 * 1024:
                    if (zlib.adler32(data) & 0xFFFFFFFF) == adlr:
                        ok += 1
                    else:
                        bad += 1
                        if bad <= 5:
                            print("  BAD %s" % real[:60])
            if data:
                out = os.path.join(outdir, U.safe_name(real))
                if os.name == 'nt':
                    out = "\\\\?\\" + os.path.abspath(out)
                os.makedirs(os.path.dirname(out), exist_ok=True)
                with open(out, 'wb') as o:
                    o.write(data)
                wrote += 1
    print("[%s] wrote=%d verify OK=%d BAD=%d" % (os.path.basename(path), wrote, ok, bad), flush=True)
    return ok, bad, wrote


def main():
    targets = sys.argv[1:] or list(GAMES.keys())
    for tag in targets:
        game = GAMES[tag]
        mk, sk, xf = PARAMS[tag]
        out = r'D:\Galgame\_CG提取工具\%s_raw' % tag
        os.makedirs(out, exist_ok=True)
        print("\n========== %s -> %s ==========" % (tag, out), flush=True)
        for arc in ARCS[tag]:
            p = os.path.join(game, arc)
            if os.path.exists(p):
                process_archive(p, out, mk, sk, xf)
            else:
                print("MISSING", p)


if __name__ == '__main__':
    main()
