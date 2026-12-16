#!/usr/bin/env python3
"""NEKOPACK (V3) archive extractor, ported from xmoezzz/NekoPackExtract.
Handles NEKOPACK images (.png/.mng/.psd/.ogg/.txt). MNG multi-layer images
are further split into PNGs by mng_tool.py.
"""
import sys, os, struct

def u32(b, o):
    return struct.unpack_from('<I', b, o)[0]

def d32(x):
    return x & 0xFFFFFFFF

def gen_key(seed):
    t1 = d32(seed ^ d32(seed + 0x5D588B65))
    t2 = d32(t1 ^ d32(seed - 0x359D3E2A))
    t3 = d32(t2 ^ d32(t1 - 0x70E44324))
    t4 = d32(t3 ^ d32(t2 + 0x6C078965))
    # key as 4 uint16 (little endian): t3 low/high, t4 low/high
    return [t3 & 0xFFFF, (t3 >> 16) & 0xFFFF, t4 & 0xFFFF, (t4 >> 16) & 0xFFFF]

def decode(buf, seed):
    k = gen_key(seed)
    n = len(buf) // 8
    for blk in range(n):
        o = blk * 8
        vals = [struct.unpack_from('<H', buf, o + 2 * j)[0] for j in range(4)]
        for j in range(4):
            dv = (vals[j] ^ k[j]) & 0xFFFF
            struct.pack_into('<H', buf, o + 2 * j, dv)
            k[j] = (k[j] + dv) & 0xFFFF

def read_buffer(f):
    head = f.read(8)
    if len(head) < 8:
        return None
    seed, length = struct.unpack('<II', head)
    if length > 500_000_000:
        raise ValueError('bad chunk length %d' % length)
    padding = (length + 7) & ~7
    data = bytearray(f.read(length))
    if len(data) < padding:
        data.extend(b'\x00' * (padding - len(data)))
    if seed != 0:
        decode(data, seed)
    return bytes(data[:length])

def sniff(data):
    if data[:4] == b'OggS': return '.ogg'
    if data[:4] == b'\x89PNG': return '.png'
    if data[:4] == b'\x8aMNG': return '.mng'
    if data[:4] == b'8BPS': return '.psd'
    if data[:2] == b'\xff\xd8': return '.jpg'
    if data and all(c == 0 or 32 <= c < 127 or c in (9,10,13) for c in data[:64]):
        if b'\x00' not in data[:64]: return '.txt'
    return ''

def parse_index(data):
    entries = []
    p = 0
    n = len(data)
    while p + 8 <= n:
        dhash = u32(data, p); p += 4
        count = u32(data, p); p += 4
        if count > 100000 or p + count * 8 > n:
            break
        for _ in range(count):
            nh = u32(data, p); p += 4
            ln = u32(data, p); p += 4
            entries.append((nh, ln))
    return entries

def scan(path):
    f = open(path, 'rb')
    sig = f.read(8)
    hsh = u32(f.read(4), 0)
    pad = u32(f.read(4), 0)
    print('file: %s  sig=%r hash=0x%08X pad=0x%08X' % (os.path.basename(path), sig, hsh, pad))
    idx = read_buffer(f)
    print('index decrypted length:', len(idx))
    entries = parse_index(idx)
    print('entries:', len(entries))
    kinds = {}
    total = 0
    for nh, ln in entries:
        data = read_buffer(f)
        if data is None:
            print('  UNEXPECTED EOF at entry'); break
        ext = sniff(data)
        kinds[ext or 'bin'] = kinds.get(ext or 'bin', 0) + 1
        total += 1
    f.close()
    print('read %d data blocks' % total)
    for k, v in sorted(kinds.items(), key=lambda x: -x[1]):
        print('   %-6s %d' % (k or '(none)', v))

def extract(path, outdir):
    f = open(path, 'rb')
    f.read(16)  # signature + hash + padding
    idx = read_buffer(f)
    entries = parse_index(idx)
    print('entries:', len(entries))
    os.makedirs(outdir, exist_ok=True)
    kinds = {}
    for i, (nh, ln) in enumerate(entries):
        data = read_buffer(f)
        if data is None: break
        ext = sniff(data)
        kinds[ext or 'bin'] = kinds.get(ext or 'bin', 0) + 1
        fn = 'f%04d_%08X%s' % (i, nh, ext or '.bin')
        with open(os.path.join(outdir, fn), 'wb') as o:
            o.write(data)
    f.close()
    print('extracted', sum(kinds.values()), 'files to', outdir)
    for k, v in sorted(kinds.items(), key=lambda x: -x[1]):
        print('   %-6s %d' % (k or '(none)', v))

if __name__ == '__main__':
    if sys.argv[1] == 'scan':
        scan(sys.argv[2])
    elif sys.argv[1] == 'extract':
        extract(sys.argv[2], sys.argv[3])
