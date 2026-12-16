#!/usr/bin/env python3
"""Split embedded PNGs out of NEKOPACK MNG multi-layer images, and map
standalone PNGs back to original filenames via GenHash + filename list.
Ported from xmoezzz/NekoPackExtract MNGUnpackerNet/MNG.cs.
"""
import os, sys, glob, struct
from PIL import Image

MNG_SIG = b'\x8aMNG\r\n\x1a\n'
PNG_SIG = b'\x89PNG\r\n\x1a\n'

# GenHash table (256 bytes) from NekoPack_V3.txt sg_ucHashTable
HASHTABLE = None

def load_hashtable(txtpath):
    global HASHTABLE
    import re
    txt = open(txtpath, 'r', encoding='utf-8', errors='replace').read()
    start = txt.find('sg_ucHashTable[]')
    seg = txt[start:]
    vals = [int(x, 16) for x in re.findall(r'0x([0-9A-Fa-f]{2})', seg[:2000])]
    if len(vals) < 256:
        raise ValueError('hash table too short: %d' % len(vals))
    HASHTABLE = vals[:256]

def gen_hash(init, s):
    if isinstance(s, str):
        s = s.encode('shift_jis', errors='replace')
    h = init & 0xFFFFFFFF
    for ch in s:
        h = (0x51 * (HASHTABLE[ch] ^ h)) & 0xFFFFFFFF
    return h

def iter_chunks(data, start):
    p = start
    n = len(data)
    while p + 8 <= n:
        ln = struct.unpack_from('>I', data, p)[0]
        typ = data[p+4:p+8]
        end = p + 8 + ln + 4
        if ln > n or end > n:
            break
        yield typ, data[p+8:p+8+ln], data[p+8+ln:p+12+ln], p
        p = end

def parse_mng(path):
    """Return list of (name, png_bytes) for each embedded PNG."""
    data = open(path, 'rb').read()
    if data[:8] != MNG_SIG:
        return []
    pngs = []
    cur = None  # dict with ihdr/plte/idats/iend/name
    for typ, cdata, crc, off in iter_chunks(data, 8):
        if typ == b'FRAM':
            # data[0] flag, then null-terminated shift_jis name
            name = ''
            if len(cdata) > 1:
                raw = cdata[1:]
                z = raw.find(b'\x00')
                if z >= 0: raw = raw[:z]
                try:
                    name = raw.decode('shift_jis', errors='replace')
                except Exception:
                    name = raw.decode('latin1', errors='replace')
            cur = {'name': name}
        elif typ == b'IHDR':
            if cur is None: cur = {'name': ''}
            cur['ihdr'] = data[off-0:]  # placeholder, replaced below
            cur['ihdr'] = construct_chunk(typ, cdata, crc)
        elif typ == b'PLTE':
            if cur is not None:
                cur['plte'] = construct_chunk(typ, cdata, crc)
        elif typ == b'IDAT':
            if cur is None: cur = {'name': ''}
            cur.setdefault('idats', []).append(construct_chunk(typ, cdata, crc))
        elif typ == b'IEND':
            if cur is not None and 'ihdr' in cur:
                out = bytearray(PNG_SIG)
                out += cur['ihdr']
                if 'plte' in cur: out += cur['plte']
                for c in cur.get('idats', []): out += c
                out += construct_chunk(typ, cdata, crc)
                pngs.append((cur.get('name',''), bytes(out)))
            cur = None
        elif typ == b'MEND':
            break
    return pngs

def construct_chunk(typ, data, crc):
    return struct.pack('>I', len(data)) + typ + data + crc

def safe_name(s):
    s = s.replace('\\','_').replace('/','_')
    return ''.join(c if (c.isalnum() or c in '._-') else '_' for c in s)

def main():
    mode = sys.argv[1]
    rawdir = 'D:/Galgame/_CG提取工具/minority_raw'
    outdir = 'D:/Galgame/少女Minority_CG'
    hashtable = 'D:/Galgame/_CG提取工具/NekoPack/NekoPack_V3.txt'

    if mode == 'stats':
        mngs = sorted(glob.glob(os.path.join(rawdir, '*.mng')))
        pngs = sorted(glob.glob(os.path.join(rawdir, '*.png')))
        print('MNG count:', len(mngs), ' PNG count:', len(pngs))
        total_embed = 0
        dims = {}
        for m in mngs:
            emb = parse_mng(m)
            total_embed += len(emb)
            dims[len(emb)] = dims.get(len(emb),0)+1
        print('embedded PNG total:', total_embed)
        print('layers per MNG distribution:', dict(sorted(dims.items())))
        # sample names
        for m in mngs[:3]:
            emb = parse_mng(m)
            print(os.path.basename(m), '->', [(nm, ) for nm,_ in emb][:6])

    elif mode == 'split':
        load_hashtable(hashtable)
        # build hash->name map
        name_list = open('D:/Galgame/_CG提取工具/NekoPack/SHOUJOMINORITY_FileNameList.txt',
                         encoding='utf-8', errors='replace').read().splitlines()
        init = 0x6AE36BD7
        hmap = {}
        for nm in name_list:
            nm = nm.strip()
            if not nm: continue
            for key in (gen_hash(init, nm), gen_hash(init, nm.lower())):
                hmap.setdefault(key, nm)
        os.makedirs(outdir, exist_ok=True)
        n_embed = 0
        n_plain = 0
        unknown = 0
        manifest = []
        for m in sorted(glob.glob(os.path.join(rawdir, '*.mng'))):
            bn = os.path.basename(m)
            hstr = bn.split('_')[1].split('.')[0]
            mapped = hmap.get(int(hstr, 16))
            if mapped:
                base = os.path.splitext(mapped)[0]
            else:
                base = os.path.splitext(bn)[0]
            emb = parse_mng(m)
            for i,(nm,pb) in enumerate(emb):
                if nm:
                    fn = safe_name(nm)
                    if not fn.lower().endswith('.png'): fn += '.png'
                else:
                    fn = '%s_%02d.png' % (base, i)
                # avoid collisions
                fp = os.path.join(outdir, fn)
                k=1
                while os.path.exists(fp):
                    fp = os.path.join(outdir, '%s_%d.png' % (os.path.splitext(fn)[0], k)); k+=1
                open(fp,'wb').write(pb)
                n_embed += 1
                manifest.append((os.path.basename(fp), base))
        for p in sorted(glob.glob(os.path.join(rawdir, '*.png'))):
            bn = os.path.basename(p)
            hstr = bn.split('_')[1].split('.')[0]
            h = int(hstr, 16)
            nm = hmap.get(h)
            if nm:
                fn = safe_name(nm)
                if not fn.lower().endswith('.png'): fn += '.png'
            else:
                fn = bn
                unknown += 1
            fp = os.path.join(outdir, fn)
            k=1
            while os.path.exists(fp):
                fp = os.path.join(outdir, '%s_%d.png' % (os.path.splitext(fn)[0], k)); k+=1
            open(fp,'wb').write(open(p,'rb').read())
            n_plain += 1
        print('embedded PNGs written:', n_embed)
        print('standalone PNGs written:', n_plain, '(unmapped hashes:', unknown, ')')
        print('output dir:', outdir)

    elif mode == 'verify':
        files = sorted(glob.glob(os.path.join(outdir, '*.png')))
        bad = []
        dims = {}
        for f in files:
            try:
                im = Image.open(f); im.verify()
                w,h = im.size
                key = (w//100)*100
                dims[key] = dims.get(key,0)+1
            except Exception as e:
                bad.append((os.path.basename(f), str(e)))
        print('total PNG:', len(files), ' bad:', len(bad))
        for b in bad[:20]: print('  BAD', b)
        print('size buckets (width rounded to 100):')
        for k in sorted(dims, reverse=True):
            print('   %5d-%5d : %d' % (k, k+99, dims[k]))

if __name__ == '__main__':
    main()
