# HG-3 (CatSystem2) image decoder — faithful Python/Numpy port of
# regomne/chinesize exthg3/ext.go and GARbro ImageHGx format.
# Bit reader is LSB-first (regomne/bstream ReadBit).
import struct, zlib
import numpy as np
from PIL import Image

_TBL = np.zeros((4, 256), dtype=np.uint32)
for _i in range(256):
    _v = _i & 0xc0
    _v = (_v << 6) | (_i & 0x30)
    _v = (_v << 6) | (_i & 0xc)
    _v = (_v << 6) | (_i & 3)
    _TBL[3,_i] = _v & 0xffffffff
    _TBL[2,_i] = (_v << 2) & 0xffffffff
    _TBL[1,_i] = (_v << 4) & 0xffffffff
    _TBL[0,_i] = (_v << 6) & 0xffffffff


class BitReader:
    """regomne/bstream reader: LSB-first within each byte."""
    def __init__(self, data):
        self.d = data; self.pos = 0; self.bit = 0
    def read_bit(self):
        if self.pos >= len(self.d):
            raise EOFError('ctrl bit stream exhausted')
        b = (self.d[self.pos] >> self.bit) & 1
        self.bit += 1
        if self.bit == 8:
            self.bit = 0; self.pos += 1
        return b
    def get_len(self):
        digits = 0
        while not self.read_bit():
            digits += 1
        val = 1 << digits
        for d in range(digits - 1, -1, -1):
            if self.read_bit():
                val |= 1 << d
        return val


def un_rle(data, ctrl):
    stm = BitReader(ctrl)
    copy_flag = stm.read_bit()
    out_len = stm.get_len()
    out = bytearray(out_len)
    n = 0; src = 0; dst = 0
    while dst < out_len:
        n = stm.get_len()
        if dst + n > out_len:
            n = out_len - dst
        if copy_flag:
            out[dst:dst+n] = data[src:src+n]
            src += n
        dst += n
        copy_flag = not copy_flag
    return bytes(out)


def _unpack(a):
    return (a >> 1) ^ np.where((a & 1) != 0, 0xff, 0).astype(np.uint8)


def un_delta_filter(buff, width, height, depth_bytes):
    """Faithful port of Go unDeltaFilter — returns interleaved BGRA (height,width*depth)."""
    arr = np.frombuffer(buff, dtype=np.uint8)
    sec_len = len(arr) // 4
    if sec_len * 4 != len(arr):
        arr = arr[:sec_len*4]
    q = [arr[i*sec_len:(i+1)*sec_len].astype(np.uint32) for i in range(4)]
    val = (_TBL[0,q[0]] | _TBL[1,q[1]] | _TBL[2,q[2]] | _TBL[3,q[3]])
    out = np.empty(sec_len*4, dtype=np.uint8)
    o = out.reshape(-1,4)
    o[:,0] = _unpack((val & 0xff).astype(np.uint8))
    o[:,1] = _unpack(((val >> 8) & 0xff).astype(np.uint8))
    o[:,2] = _unpack(((val >> 16) & 0xff).astype(np.uint8))
    o[:,3] = _unpack(((val >> 24) & 0xff).astype(np.uint8))
    stride = width * depth_bytes
    expect = stride * height
    if out.size < expect:
        raise ValueError('delta output %d < expected %d' % (out.size, expect))
    with np.errstate(over='ignore'):
        # horizontal delta on first row only (per channel), then vertical delta
        # on all rows. np.cumsum on uint8 wraps like the Go byte additions.
        first = out[:stride]
        for c in range(depth_bytes):
            first[c::depth_bytes] = np.cumsum(first[c::depth_bytes], dtype=np.uint8)
        out = out[:expect].reshape(height, stride)
        np.cumsum(out, axis=0, dtype=np.uint8, out=out)
    return out


def decode_hg3(data):
    """Yield (block_index, image_id, PIL.Image) for each image in an HG-3 blob."""
    magic, hdr_size, info = struct.unpack('<4sII', data[:12])
    if magic != b'HG-3' or hdr_size != 12:
        raise ValueError('not HG-3: %r' % magic[:8])
    pos = 12
    n = len(data)
    block_idx = 0
    while pos + 8 <= n:
        next_off, image_id = struct.unpack('<II', data[pos:pos+8])
        p = pos + 8
        tag, sec_next, sec_len = struct.unpack('<8sII', data[p:p+16])
        if tag != b'stdinfo\x00':
            raise ValueError('first section not stdinfo: %r at %d' % (tag, p))
        p += 16
        v = struct.unpack('<10I', data[p:p+40])
        p += 40
        width, height, bitdepth = v[0], v[1], v[2]
        if bitdepth not in (24, 32):
            raise ValueError('bitdepth %d' % bitdepth)
        while sec_next != 0:
            tag, sec_next, sec_len = struct.unpack('<8sII', data[p:p+16])
            p += 16
            payload = p
            if tag[:4] == b'img0' and tag[:7] != b'img_jpg':
                unk, img_h, dc_len, du_len, cc_len, cu_len = struct.unpack('<6I', data[p:p+24])
                p += 24
                comp_data = data[p:p+dc_len]; p += dc_len
                comp_ctrl = data[p:p+cc_len]; p += cc_len
                if img_h != height:
                    raise ValueError('height mismatch %d vs %d' % (img_h, height))
                raw = zlib.decompress(comp_data)
                ctrl = zlib.decompress(comp_ctrl)
                if len(raw) != du_len or len(ctrl) != cu_len:
                    raise ValueError('zlib length mismatch')
                dib = un_rle(raw, ctrl)
                pix = un_delta_filter(dib, width, height, bitdepth//8)
                pix = pix.reshape(height, width, bitdepth//8)
                if bitdepth == 32:
                    rgba = pix[:, :, [2,1,0,3]]  # BGRA -> RGBA
                    im = Image.fromarray(rgba[::-1], 'RGBA')
                else:
                    rgb = pix[:, :, [2,1,0]]
                    im = Image.fromarray(rgb[::-1], 'RGB')
                yield block_idx, image_id, im
            else:
                p = payload + sec_len
        block_idx += 1
        if next_off == 0:
            break
        pos = pos + next_off
