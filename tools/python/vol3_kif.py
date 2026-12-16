#!/usr/bin/env python3
"""CatSystem2 KIF (*.int) archive reader — decrypts entry table and data.

Algorithm (msg_tool int.rs + regomne/bstream, verified on Nekopara Vol.3):
  Header: 'KIF\\0' + entry_count(u32) + '__key__.dat' + seed(u32) @0x4C
  Blowfish key = MT1999(seed).rand() as 4 LE bytes
  Entries from 0x50: name[64] + (off+i)(u32) + size(u32), decrypted via
      BF_LE(off+i, size), where BF_LE packs two u32 LSB-first as two 32-bit
      integers, does standard Blowfish ECB on their big-endian bytes, and
      writes the two resulting u32 back LSB-first.
  Data: same BF_LE on each 8-byte block; tail bytes <8 kept plaintext.
"""
import os, struct
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.backends import default_backend

MT_N, MT_M, MATRIX_A = 624, 397, 0x9908b0df
UPPER, LOWER = 0x80000000, 0x7fffffff

class MT1999:
    """msg_tool twister.rs MersenneTwister::new(s_rand(seed)) — init_by_array variant."""
    def __init__(self, seed):
        self.mt = [0]*MT_N
        self.s_rand(seed)
        self.idx = MT_N
    def s_rand(self, seed):
        for i in range(MT_N):
            upper = seed & 0xffff0000
            seed = (seed * 69069 + 1) & 0xffffffff
            self.mt[i] = upper | ((seed & 0xffff0000) >> 16)
            seed = (seed * 69069 + 1) & 0xffffffff
        self.idx = MT_N
    def _twist(self):
        mt = self.mt
        for i in range(MT_N):
            y = (mt[i] & UPPER) | (mt[(i+1) % MT_N] & LOWER)
            mt[i] = mt[(i + MT_M) % MT_N] ^ (y >> 1) ^ (MATRIX_A if y & 1 else 0)
        self.idx = 0
    def rand(self):
        if self.idx >= MT_N:
            self._twist()
        y = self.mt[self.idx]
        self.idx += 1
        y ^= y >> 11
        y ^= (y << 7) & 0x9d2c5680
        y ^= (y << 15) & 0xefc60000
        y ^= y >> 18
        return y & 0xffffffff

def _bf_pair(dec, l, r):
    return struct.unpack('>II', dec.update(struct.pack('>II', l, r)))

def decrypt_name(raw: bytes, key: int):
    """Beaufort-style filename decryption; returns cp932-decoded string."""
    k = ((key >> 24) + (key >> 16) + (key >> 8) + key) & 0xff
    out = bytearray()
    for v in raw:
        if v == 0:
            break
        if 0x41 <= v <= 0x5a or 0x61 <= v <= 0x7a:
            if 0x61 <= v <= 0x7a:
                j = 0x7a - v
            else:
                j = 0x5a - v + 26
            j = (j - (k % 0x34)) % 0x34
            j = 0x33 - j
            out.append(0x7a - j if j < 26 else 0x41 - (j - 26))
        else:
            out.append(v)
        k = (k + 1) & 0xff
    return out.decode('cp932', 'replace')

class KIFArchive:
    def __init__(self, path):
        self.path = path
        with open(path, 'rb') as f:
            head = f.read(0x50)
            if head[:4] != b'KIF\x00':
                raise ValueError('Not a KIF archive: %r' % head[:4])
            self.entry_count = struct.unpack_from('<I', head, 4)[0]
            keyname = head[8:8+12].split(b'\x00')[0]
            if keyname != b'__key__.dat':
                raise ValueError('No __key__.dat entry: %r' % keyname)
            self.seed = struct.unpack_from('<I', head, 0x4c)[0]
            mt = MT1999(self.seed)
            bfkey = struct.pack('<I', mt.rand())
            self.bfkey_int = struct.unpack('<I', bfkey)[0]
            self.dec = Cipher(algorithms.Blowfish(bfkey), modes.ECB(),
                              backend=default_backend()).decryptor()
            self.entries = []
            f.seek(0x50)
            for i in range(1, self.entry_count):
                rec = f.read(0x48)
                if len(rec) < 0x48:
                    break
                raw_name = rec[:0x40]
                off_enc, len_enc = struct.unpack_from('<II', rec, 0x40)
                a, b = _bf_pair(self.dec, off_enc + i, len_enc)
                self.entries.append({'index': i, 'raw_name': raw_name,
                                     'offset': a, 'size': b})
        self._names = None
    def _decrypted_names(self, key=0xf9749224):
        if self._names is None:
            mt = MT1999(self.seed)
            self._names = []
            for e in self.entries:
                mt.s_rand((key + e['index']) & 0xffffffff)
                self._names.append(decrypt_name(e['raw_name'], mt.rand()))
        return self._names
    def names(self, key=0xf9749224):
        return self._decrypted_names(key)
    def read_raw(self, index):
        """Read encrypted entry data (no Blowfish) for special containers."""
        e = self.entries[index]
        with open(self.path, 'rb') as f:
            f.seek(e['offset'])
            return f.read(e['size'])
    def read_head(self, index, nbytes=8):
        """Decrypt just the first block(s) — enough to sniff the magic."""
        e = self.entries[index]
        with open(self.path, 'rb') as f:
            f.seek(e['offset'])
            data = f.read(max(nbytes, 8))
        n = len(data) & ~7
        out = bytearray()
        for j in range(0, n, 8):
            l = int.from_bytes(data[j:j+4], 'little')
            r = int.from_bytes(data[j+4:j+8], 'little')
            a, b = _bf_pair(self.dec, l, r)
            out += a.to_bytes(4, 'little') + b.to_bytes(4, 'little')
        return (bytes(out) + data[n:])[:nbytes]
    def read(self, index):
        e = self.entries[index]
        with open(self.path, 'rb') as f:
            f.seek(e['offset'])
            data = f.read(e['size'])
        n = len(data) & ~7
        out = bytearray()
        for j in range(0, n, 8):
            l = int.from_bytes(data[j:j+4], 'little')
            r = int.from_bytes(data[j+4:j+8], 'little')
            a, b = _bf_pair(self.dec, l, r)
            out += a.to_bytes(4, 'little') + b.to_bytes(4, 'little')
        return bytes(out) + data[n:]

if __name__ == '__main__':
    import sys
    p = sys.argv[1]
    a = KIFArchive(p)
    print('archive:', p, 'entries:', len(a.entries) + 1, 'seed:', hex(a.seed))
    names = a.names()
    for i in range(min(len(names), 20)):
        print(' ', i, repr(names[i]), a.entries[i]['offset'], a.entries[i]['size'])
