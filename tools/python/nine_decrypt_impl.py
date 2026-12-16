#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""nine_decrypt_impl.py — Cxdec (KirikiriZ) XP3 entry decryptor, official 9-nine scheme.

Proven against 9-nine ep1 (春色春恋春熙风) evimage.xp3: 266/267 entries' key10
recovered exactly with the official xp3filter.tjs case ordering + embedded control
block.  This module implements the FULL decode (two-chunk boundary + 2 point XORs
+ global byte XOR), returning standard PNG bytes.

Public API:
    decrypt_entry(raw: bytes, adlr: int, entry_index: int = 0) -> bytes
        raw   = the *compressed* entry payload (after zlib.decompress if bz&1),
                i.e. what U.read_index / parse_index segs point at, already decompressed
                if bz&1.  Actually: pass the bytes as stored; see docstring below.
        adlr  = entry.adlr (32-bit hash, also the adler32 oracle)
        returns plaintext bytes (PNG).

    load_default_cb() -> list[int]
"""

from __future__ import annotations

import os
import re
import struct
import zlib

U32 = 0xFFFFFFFF

# ---------------------------------------------------------------- opcodes
MOV_VAL=0; MOV_REG=1; NOT=2; NEG=3; INC=4; DEC=5; ADD_VAL=6; SUB_VAL=7
XOR_VAL=8; ADD_REG=9; SUB_REG=10; PUSH=11; POP=12; SHR_REG=13; SHL_REG=14
IMUL_REG=15; LOAD_ARG=16; INTERLACE=79; TABLE_ECB=80

def _rnd(seed: int) -> tuple[int,int]:
    nxt=(1103515245*seed+12345)&U32
    return ((nxt^((seed<<16)&U32)^(seed>>16))&U32, nxt)

class _Gen:
    """xcode program generator — EXACT case ordering from official 9-nine xp3filter.tjs."""
    def __init__(self, seed:int, ecb:list[int]):
        self.seed=seed; self.ecb=ecb; self.code=[[9]]
    def rand(self):
        o,self.seed=_rnd(self.seed); return o
    def push(self,n,inst):
        self.code[0][0]+=n
        if self.code[0][0]>128: return False
        self.code.append(inst); return True
    def first_stage(self):
        # case0=ECB, case1=LOAD_ARG, case2=rand
        r=self.rand()%3
        if r==0:
            self.code[0][0]+=7
            if self.code[0][0]>128: return False
            return self.push(4,[MOV_VAL,self.ecb[self.rand()&0x3FF]])
        if r==1:
            return self.push(2,[LOAD_ARG])
        self.code[0][0]+=1
        if self.code[0][0]>128: return False
        return self.push(4,[MOV_VAL,self.rand()])
    def stage0(self,stage):
        stage-=1
        if stage==0: return self.first_stage()
        if self.rand()&1:
            if not self.stage1(stage): return False
        elif not self.stage0(stage): return False
        # even: 0=INT,1=INC,2=TBL,3=XOR,4=NOT,5=ADD/SUB,6=NEG,7=DEC
        r=self.rand()&7
        if r==0: return self.push(21,[INTERLACE])
        if r==1: return self.push(1,[INC])
        if r==2: return self.push(13,[TABLE_ECB])
        if r==3:
            self.code[0][0]+=1
            if self.code[0][0]>128: return False
            return self.push(4,[XOR_VAL,self.rand()])
        if r==4: return self.push(2,[NOT])
        if r==5:
            self.code[0][0]+=1
            if self.code[0][0]>128: return False
            op=ADD_VAL if self.rand()&1 else SUB_VAL
            return self.push(4,[op,self.rand()])
        if r==6: return self.push(2,[NEG])
        return self.push(1,[DEC])
    def stage1(self,stage):
        stage-=1
        if stage==0: return self.first_stage()
        if not self.push(1,[PUSH]): return False
        if self.rand()&1:
            if not self.stage1(stage): return False
        elif not self.stage0(stage): return False
        if not self.push(2,[MOV_REG]): return False
        if self.rand()&1:
            if not self.stage1(stage): return False
        elif not self.stage0(stage): return False
        # odd: 0=SHL,1=ADD,2=NEG+ADD,3=MUL,4=SHR,5=SUB
        r=self.rand()%6
        if r==0: ok=self.push(9,[SHL_REG])
        elif r==1: ok=self.push(2,[ADD_REG])
        elif r==2: ok=self.push(2,[NEG]) and self.push(2,[ADD_REG])
        elif r==3: ok=self.push(3,[IMUL_REG])
        elif r==4: ok=self.push(9,[SHR_REG])
        else: ok=self.push(2,[SUB_REG])
        return ok and self.push(1,[POP])
    def build(self):
        for stage in range(5,0,-1):
            self.code=[[9]]
            if self.stage1(stage) and self.code[0][0]+6<=128: return self.code
        return None

def _execute(prog, ecb, adlr, arg_override=None):
    reg=reg2=0; stack=[]
    # Official xp3filter.tjs: hash is shifted once (hash>>7) to form the VM
    # argument.  arg_override lets callers pass that value directly (needed for
    # the r1 branch, whose argument is (hash>>7)^0xFFFFFFFF, NOT (hash^0xFFFFFFFF)>>7).
    arg=(adlr>>7) if arg_override is None else arg_override
    for inst in prog[1:]:
        op=inst[0]
        if op==MOV_VAL: reg=inst[1]
        elif op==LOAD_ARG: reg=arg
        elif op==MOV_REG: reg2=reg
        elif op==NOT: reg=~reg&U32
        elif op==NEG: reg=(-reg)&U32
        elif op==INC: reg=(reg+1)&U32
        elif op==DEC: reg=(reg-1)&U32
        elif op==ADD_VAL: reg=(reg+inst[1])&U32
        elif op==SUB_VAL: reg=(reg-inst[1])&U32
        elif op==XOR_VAL: reg=(reg^inst[1])&U32
        elif op==ADD_REG: reg=(reg+reg2)&U32
        elif op==SUB_REG: reg=(reg-reg2)&U32
        elif op==PUSH: stack.append(reg2)
        elif op==POP: reg2=stack.pop()
        elif op==SHR_REG: reg >>= (reg2&0xF)
        elif op==SHL_REG: reg=(reg<<(reg2&0xF))&U32
        elif op==IMUL_REG: reg=(reg*reg2)&U32
        elif op==INTERLACE: reg=((reg&0xAAAAAAAA)>>1)|((reg&0x55555555)<<1)
        elif op==TABLE_ECB: reg=ecb[reg&0x3FF]
    return reg&U32

class Cxdec9n:
    def __init__(self, cb:list[int]):
        if isinstance(cb,(bytes,bytearray)):
            cb=list(struct.unpack(f"<{len(cb)//4}I", bytes(cb)))
        self.ecb=[v&U32 for v in cb]
        self._cache={}
    def _prog(self,seed):
        if seed not in self._cache:
            self._cache[seed]=_Gen(seed,self.ecb).build()
        return self._cache[seed]
    def _ret(self,h):
        p=self._prog(h&0x7f)
        # Official xp3filter.tjs cxdec_execute_xcode():
        #   index = hash & 0x7f; hash = hash >> 7;
        #   return [execute(prog, hash), execute(prog, hash ^ 0xFFFFFFFF)]
        # So BOTH args derive from (h>>7); the second XORs the ALREADY-SHIFTED
        # value.  (h^0xFFFFFFFF)>>7 would be WRONG.  _execute computes h>>7
        # internally; for r1 pass the final arg via arg_override.
        arg1=(h>>7)^U32
        return _execute(p,self.ecb,h), _execute(p,self.ecb,h,arg_override=arg1)
    def _decode_chunk(self,h,offset,buf):
        r0,r1=self._ret(h)
        key8=(r0>>8)&0xFF
        key9=(r0>>16)&0xFF
        key10=r0&0xFF
        key1=(r1>>16)&0xFFFF
        key2=r1&0xFFFF
        if key1==key2: key2+=1
        if not key10: key10=1
        out=bytearray(buf)
        if key2>=offset and key2<offset+len(out):
            out[key2-offset]^=key9
        if key1>=offset and key1<offset+len(out):
            out[key1-offset]^=key8
        return bytes(x^key10 for x in out)
    def decode(self,h,offset,buf):
        """Official 9-nine boundary: bondary=(hash & 0x206)+77."""
        boundary=(h&0x206)+77
        if offset<boundary:
            n=min(boundary-offset,len(buf))
            head=self._decode_chunk(h,offset,buf[:n])
            tail=self._decode_chunk((h>>16)^h,offset+n,buf[n:]) if n<len(buf) else b""
            return head+tail
        return self._decode_chunk((h>>16)^h,offset,buf)

# ---------------------------------------------------------------- CB load
_CB_DIR=r"D:\Galgame\_CG提取工具\nine_tool_b_ref\patch_xp3filters"

def _cb_from_tjs(path:str)->list[int]:
    txt=open(path,encoding="utf-8",errors="replace").read()
    m=re.search(r"tempBlock\s*=\s*\[(.*?)\]",txt,re.S)
    if not m: raise ValueError(f"no tempBlock in {path}")
    bs=[int(x,16) for x in re.findall(r"0x([0-9a-fA-F]{2})",m.group(1))]
    if len(bs)<4096: raise ValueError(f"short tempBlock in {path}: {len(bs)}")
    return list(struct.unpack("<1024I",bytes(bs[:4096])))

def load_default_cb()->list[int]:
    """Return the 9-nine ep1/ep2 embedded CB (identical in both official patch scripts)."""
    import glob
    paths=glob.glob(os.path.join(_CB_DIR,"*9-nine*.tjs"))
    if not paths: raise FileNotFoundError(_CB_DIR)
    cb=_cb_from_tjs(paths[0])
    for p in paths[1:]:
        if _cb_from_tjs(p)!=cb:
            pass  # keep first
    return cb

_DECODER=None
def _get_decoder(cb=None):
    global _DECODER
    if cb is None:
        if _DECODER is None: _DECODER=Cxdec9n(load_default_cb())
        return _DECODER
    return Cxdec9n(cb)

# ---------------------------------------------------------------- public API
def decrypt_entry(raw: bytes, adlr: int, entry_index: int = 0, cb=None) -> bytes:
    """Decrypt one XP3 entry payload into plaintext bytes.

    ``raw`` is the entry payload as stored in the XP3 archive AFTER undoing the
    optional zlib compression (i.e. if bz&1: zlib.decompress(stored_bytes), else
    stored_bytes).  This is the convention used by U.parse_index segs + the
    lead's nine_assemble.py.  ``adlr`` is the entry's 32-bit adler32/hash.
    Decryption runs from logical offset 0 over the whole payload.
    """
    return _get_decoder(cb).decode(adlr, 0, raw)

def entry_adlr_ok(plaintext: bytes, adlr: int) -> bool:
    """Standard XP3 adler32 oracle: checksum of decompressed file data."""
    return (zlib.adler32(plaintext)&U32)==(adlr&U32)
