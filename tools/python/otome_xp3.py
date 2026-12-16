# -*- coding: utf-8 -*-
"""通用 XP3 索引解析 + 提取 (标准 XP3v1/v2, 可选加密内容)"""
import os, struct, zlib

SIG = b'XP3\r\n \n\x1a'   # 8 bytes

def parse_index(path):
    size = os.path.getsize(path)
    with open(path,'rb') as f:
        head = f.read(32)
    assert head[:8] == SIG, 'not XP3: %r' % head[:8]
    # 该游戏在 magic 后有 3 字节额外头, info_off 在 offset 11
    info_off = struct.unpack('<Q', head[11:19])[0]
    with open(path,'rb') as f:
        f.seek(info_off)
        idx = f.read(min(size-info_off, 8*1024*1024))
    flag0 = idx[0]
    packed = struct.unpack('<Q', idx[1:9])[0]
    unpacked = struct.unpack('<Q', idx[9:17])[0]
    raw = zlib.decompress(idx[17:17+packed])
    assert len(raw) == unpacked, (len(raw), unpacked)
    # 解析 chunk: name / File(含 info 子块)
    entries = []
    pos = 0
    cur_name = None
    while pos + 12 <= len(raw):
        tag = raw[pos:pos+4]
        length = struct.unpack('<Q', raw[pos+4:pos+12])[0]
        body = raw[pos+12:pos+12+length]
        if tag == b'name':
            cur_name = body[4:].decode('utf-16-le').rstrip('\x00')
        elif tag == b'File':
            off = struct.unpack('<Q', body[0:8])[0]
            size_c = struct.unpack('<Q', body[8:16])[0]
            size_o = struct.unpack('<Q', body[16:24])[0]
            # File body 内跟 info 子块: 'info' + u64 len + u8 flag + [u8 method]
            compressed = False
            ip = 24
            while ip + 12 <= len(body):
                itag = body[ip:ip+4]
                ilen = struct.unpack('<Q', body[ip+4:ip+12])[0]
                ibody = body[ip+12:ip+12+ilen]
                if itag == b'info' and len(ibody) >= 1:
                    compressed = (ibody[0] & 0x07) == 1
                ip += 12 + ilen
            entries.append({'name': cur_name, 'off': off, 'size_c': size_c,
                            'size_o': size_o, 'compressed': compressed})
        elif tag not in (b'File', b'name', b'info'):
            pass
        pos += 12 + length
    return entries

def extract(path, entries, outdir, want_ext=None):
    os.makedirs(outdir, exist_ok=True)
    ok = bad = 0
    with open(path,'rb') as f:
        for e in entries:
            name = e['name'] or 'unnamed'
            if want_ext and os.path.splitext(name)[1].lower() not in want_ext:
                continue
            dst = os.path.join(outdir, os.path.basename(name.replace('\\','/')))
            f.seek(e['off'])
            data = f.read(e['size_c'])
            try:
                if e['compressed']:
                    data = zlib.decompress(data)
                assert len(data) == e['size_o'], (len(data), e['size_o'])
                with open(dst,'wb') as o: o.write(data)
                ok += 1
            except Exception as ex:
                bad += 1
                if bad < 10: print('BAD', name, ex)
    return ok, bad

if __name__ == '__main__':
    import sys, collections
    p = sys.argv[1] if len(sys.argv)>1 else r'D:\Galgame\少女领域\data.xp3'
    entries = parse_index(p)
    print('entries', len(entries))
    dirs, exts = collections.Counter(), collections.Counter()
    for e in entries:
        n = (e['name'] or '?').replace('\\','/')
        dirs[n.split('/')[0]] += 1
        exts[os.path.splitext(n)[1].lower()] += 1
    print('dirs:', dict(dirs.most_common(40)))
    print('exts:', dict(exts.most_common(40)))
    nc = sum(1 for e in entries if e['compressed'])
    print('compressed entries:', nc)
    for e in entries[:15]:
        print(' ', e['name'], e['off'], e['size_c'], e['size_o'], 'C' if e['compressed'] else '-')
