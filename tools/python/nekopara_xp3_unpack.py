#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""NEKOPARA (Steam) 加密 XP3 离线解包器 -- 基于 adler32 校验的 XOR 流解密.

来源: https://kungal.com/topic/4016 (Vol.1 逆向结论)
key = (adlr ^ (adlr>>8) ^ (adlr>>16) ^ (adlr>>24)) & 0xFF  ^  VOL_XOR
if key == 0: key = 0x23
首字节可能有 per-volume 特判 (通过 VOL_FIRST_ADJ 控制).
"""
import hashlib, os, re, struct, sys, zlib

MAGIC = b"XP3\r\n \n\x1a\x8b\x67\x01"
MAX_VERIFY = 64 * 1024 * 1024
XOR_TABLES = [bytes(b ^ k for b in range(256)) for k in range(256)]

# per-volume 参数 (可用 --xor / --first 覆盖)
VOL_XOR = 0x1A
VOL_FIRST_ADJ = 0  # 首字节额外 XOR 量; Vol.1 = 0


def r64(b, o):
    return struct.unpack_from("<Q", b, o)[0]


def read_index_blob(path):
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        head = f.read(len(MAGIC) + 8)
        if head[:len(MAGIC)] != MAGIC:
            raise ValueError("not nekopara XP3 (magic mismatch)")
        base = 0
        link = struct.unpack_from("<Q", head, len(MAGIC))[0]
        chunks = []
        seen = 0
        while seen < 64:
            f.seek(base + link)
            flag_b = f.read(1)
            if not flag_b:
                break
            flag = flag_b[0]
            method = flag & 7
            if method == 1:
                comp, orig = struct.unpack("<QQ", f.read(16))
                chunks.append(zlib.decompress(f.read(comp)))
            elif method == 0:
                sz = struct.unpack("<Q", f.read(8))[0]
                chunks.append(f.read(sz))
            else:
                raise ValueError("unknown index method flag=%#x" % flag)
            if not (flag & 0x80):
                break
            link = struct.unpack("<Q", f.read(8))[0]
            seen += 1
        return b"".join(chunks)


def parse_index(index):
    entries, name_map = [], {}
    pos = 0
    while pos + 12 <= len(index):
        magic = index[pos:pos+4]
        sz = r64(index, pos+4)
        payload = index[pos+12:pos+12+sz]
        pos += 12 + sz
        if magic == b"File":
            q, adlr, segs, enc = 0, None, [], None
            nm = ""
            while q + 12 <= len(payload):
                m = payload[q:q+4]
                s = r64(payload, q+4)
                p = payload[q+12:q+12+s]
                q += 12 + s
                if m == b"adlr":
                    adlr = struct.unpack_from("<I", p)[0]
                elif m == b"segm":
                    for off in range(0, s, 28):
                        bz, ofs, osize, asize = struct.unpack_from("<IQQQ", p, off)
                        segs.append((bz, ofs, osize, asize))
                elif m == b"info" and s >= 22:
                    enc = struct.unpack_from("<I", p)[0]
                    nlen = struct.unpack_from("<H", p, 20)[0]
                    nm = p[22:22+nlen*2].decode("utf-16-le", "replace")
            if adlr is not None and segs:
                entries.append([adlr, segs, nm, enc])
        elif magic in (b"eliF", b"neko") and sz >= 6:
            h = struct.unpack_from("<I", payload, 0)[0]
            nlen = struct.unpack_from("<H", payload, 4)[0]
            name_map[h] = payload[6:6+nlen*2].decode("utf-16-le", "replace").split("\x00")[0]
    return entries, name_map


def stream_key(adlr, vol_xor):
    k = (adlr ^ (adlr >> 8) ^ (adlr >> 16) ^ (adlr >> 24)) & 0xFF
    k ^= vol_xor
    return k if k else 0x23


def safe_name(name, root=""):
    name = name.replace("\\", "/").replace("%", "_")
    parts = []
    for x in name.split("/"):
        x = re.sub(r'[<>:"|?*]', "_", x).strip()
        if not x or x in (".", ".."):
            continue
        if len(x) > 180:
            stem, ext = os.path.splitext(x)
            x = stem[:150] + "_" + hashlib.md5(x.encode("utf-8")).hexdigest()[:8] + ext[:20]
        parts.append(x)
    return os.path.join(root, *parts) if parts else os.path.join(root, "_")


def extract(path, outdir, verify=False, write=True, vol_xor=VOL_XOR, first_adj=VOL_FIRST_ADJ, only_images=False, first_plain=False):
    entries, name_map = parse_index(read_index_blob(path))
    print("[%s] entries=%d" % (os.path.basename(path), len(entries)))
    ok = bad = skipped = wrote = 0
    bad_names = []
    for i, (adlr, segs, nm, enc) in enumerate(entries):
        real = name_map.get(adlr, nm)
        if not real:
            real = "unnamed_%04d" % i
        total = sum(a for (_, _, _, a) in segs)
        if only_images and not re.search(r'\.(png|g00|g01|tlg|jpg|jpeg|bmp|pimg)$', real, re.I):
            continue
        vfy = verify and total <= MAX_VERIFY
        if verify and total > MAX_VERIFY:
            skipped += 1
        chunks = []
        with open(path, "rb") as f:
            for (bz, ofs, osize, asize) in segs:
                f.seek(ofs)
                raw = f.read(asize)
                if bz & 1:
                    try:
                        raw = zlib.decompress(raw)
                    except Exception:
                        raw = b""
                chunks.append(raw)
        data = b"".join(chunks)
        if enc:
            if zlib.adler32(data) & 0xFFFFFFFF != adlr:
                k = stream_key(adlr, vol_xor)
                if first_adj:
                    if data:
                        data = bytes([data[0] ^ first_adj]) + data[1:].translate(XOR_TABLES[k])
                elif first_plain and data:
                    # 首字节为明文(未加密), 仅从第二字节起 XOR
                    data = bytes([data[0]]) + data[1:].translate(XOR_TABLES[k])
                else:
                    data = data.translate(XOR_TABLES[k])
        if vfy and enc:
            if zlib.adler32(data) & 0xFFFFFFFF == adlr:
                ok += 1
            else:
                bad += 1
                if len(bad_names) < 8:
                    bad_names.append(real)
        if write and data:
            out = os.path.join(outdir, safe_name(real))
            if os.name == "nt":
                out = "\\\\?\\" + os.path.abspath(out)
            os.makedirs(os.path.dirname(out), exist_ok=True)
            with open(out, "wb") as o:
                o.write(data)
            wrote += 1
    mode = "verify OK=%d BAD=%d SKIP=%d" % (ok, bad, skipped) if verify else "wrote=%d" % wrote
    print("[%s] %s" % (os.path.basename(path), mode))
    if bad_names:
        print("  bad samples:", bad_names)
    return ok, bad


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    verify = "--verify" in sys.argv
    write = "--no-write" not in sys.argv
    only_images = "--images-only" in sys.argv
    first_plain = "--first-plain" in sys.argv
    vol_xor = VOL_XOR
    first = VOL_FIRST_ADJ
    for a in sys.argv[1:]:
        if a.startswith("--xor="):
            vol_xor = int(a.split("=", 1)[1], 0)
        if a.startswith("--first="):
            first = int(a.split("=", 1)[1], 0)
    if len(args) < 2:
        print(__doc__)
        sys.exit(1)
    src, out = args[0], args[1]
    if write:
        os.makedirs(out, exist_ok=True)
    if os.path.isdir(src):
        for name in sorted(os.listdir(src)):
            if name.lower().endswith(".xp3"):
                try:
                    extract(os.path.join(src, name), out, verify, write, vol_xor, first, only_images, first_plain)
                except Exception as e:
                    print("[%s] ERROR: %s" % (name, e))
    else:
        extract(src, out, verify, write, vol_xor, first, only_images, first_plain)


if __name__ == "__main__":
    main()
