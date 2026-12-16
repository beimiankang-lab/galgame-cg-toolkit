#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""nine_cx.py -- GARbro-faithful, fully parameterized KirikiriZ CxEncryption
Xp3 filter, ported from GARbro 1.0.0.8 ArcFormats/KiriKiri/KiriKiriCx.cs.

Public API:
    CxScheme(mask, offset, prolog_order, odd_order, even_order, cb)  -- cb: list[int] (1024 u32)
    CxScheme.from_bin(path, ...)  -- load 4096-byte u32-LE control block
    scheme.decrypt_entry(raw, adlr) -> bytes
    scheme.adlr_ok(plaintext, adlr) -> bool

Parameter tables (GARbro GameRes.Formats.KiriKiri, schemes_dump.txt):
  9 -Nine- Kokonotsu Kokonoka Kokonoiro: mask=0x206 offset=77,
      prolog=[2,1,0] odd=[1,2,3,4,0,5] even=[5,3,4,6,0,7,2,1]
  9 -Nine-:Episode 1: mask=0x12B offset=1963,
      prolog=[0,2,1] odd=[4,5,0,2,1,3] even=[5,7,1,6,3,2,0,4]
  9-nine- Deluxe Edition: mask=0x214 offset=934,
      prolog=[2,1,0] odd=[3,2,4,1,0,5] even=[1,3,7,4,2,6,0,5]
  as:9-nine- ARTEISIA: mask=594 offset=1861,
      prolog=[1,2,0] odd=[5,0,2,1,3,4] even=[4,2,5,0,7,6,3,1]
  as:9-nine- ARTEISIA [DL]: mask=506 offset=577,
      prolog=[1,2,0] odd=[3,2,5,0,4,1] even=[7,6,1,3,4,0,2,5]
"""
from __future__ import annotations
import struct, zlib

U32 = 0xFFFFFFFF
LENGTH_LIMIT = 0x80

# bytecode ids (CxByteCode enum) -- byte counts match GARbro Emit() calls
NOP=0; RETN=1; MOV_EDI_ARG=2; PUSH_EBX=3; POP_EBX=4; PUSH_ECX=5; POP_ECX=6
MOV_EBX_EAX=7; MOV_EAX_EBX=8; MOV_ECX_EBX=9; MOV_EAX_INDIRECT=10; MOV_EAX_EDI=11
ADD_EAX_EBX=12; SUB_EAX_EBX=13; IMUL_EAX_EBX=14; AND_ECX_0F=15; SHR_EBX_1=16
SHL_EAX_1=17; SHR_EAX_CL=18; SHL_EAX_CL=19; OR_EAX_EBX=20; NOT_EAX=21
NEG_EAX=22; DEC_EAX=23; INC_EAX=24
MOV_EAX_IMMED=0x101; AND_EBX_IMMED=0x102; AND_EAX_IMMED=0x103
XOR_EAX_IMMED=0x104; ADD_EAX_IMMED=0x105; SUB_EAX_IMMED=0x106
IMMED_FLAG=0x100


class CxProgram:
    """One bytecode program, generated for seed = hash & 0x7f."""
    def __init__(self, seed: int, cb: list[int]):
        self.seed = seed & U32
        self.cb = cb
        self.code: list[tuple] = []      # (opcode, immed_or_None)
        self.length = 0

    def _emit(self, op, n=1, immed=None):
        if self.length + n > LENGTH_LIMIT:
            return False
        self.length += n
        self.code.append((op, immed))
        return True

    def _nop(self, n):
        if self.length + n > LENGTH_LIMIT:
            return False
        self.length += n
        return True

    def _u32(self, x):
        return self._emit(IMMED_FLAG, 4, x)   # IMMED marker + literal

    def rnd(self):
        seed = self.seed
        nxt = (1103515245 * seed + 12345) & U32
        self.seed = nxt
        return (nxt ^ ((seed << 16) & U32) ^ (seed >> 16)) & U32

    def clear(self):
        self.code = []
        self.length = 0
        # NOTE: GARbro Clear() does NOT reset m_seed -- keep it.

    def execute(self, hash_: int) -> int:
        eax = ebx = ecx = edi = 0
        stack: list[int] = []
        edi = hash_ & U32
        i = 0
        while i < len(self.code):
            op, imm = self.code[i]
            i += 1
            if op & IMMED_FLAG:
                # consume the following word as the literal (C#: iterator.MoveNext)
                if i < len(self.code):
                    imm = self.code[i][1]
                    i += 1
                # keep op WITH flag so 0x101..0x106 still match their opcode ids
            if op == MOV_EDI_ARG: eax = edi
            elif op == PUSH_EBX: stack.append(ebx)
            elif op == POP_EBX: ebx = stack.pop()
            elif op == PUSH_ECX: stack.append(ecx)
            elif op == POP_ECX: ecx = stack.pop()
            elif op == MOV_EBX_EAX: ebx = eax
            elif op == MOV_EAX_EBX: eax = ebx
            elif op == MOV_ECX_EBX: ecx = ebx
            elif op == MOV_EAX_EDI: eax = edi
            elif op == AND_ECX_0F: ecx &= 0xF
            elif op == SHR_EBX_1: ebx >>= 1
            elif op == SHL_EAX_1: eax = (eax << 1) & U32
            elif op == SHR_EAX_CL:
                eax >>= (ecx & 0x1F)   # C# uint >> int uses ecx&31 (ecx already &0xf)
            elif op == SHL_EAX_CL: eax = (eax << (ecx & 0x1F)) & U32
            elif op == OR_EAX_EBX: eax = (eax | ebx) & U32
            elif op == NOT_EAX: eax = (~eax) & U32
            elif op == NEG_EAX: eax = (-eax) & U32
            elif op == DEC_EAX: eax = (eax - 1) & U32
            elif op == INC_EAX: eax = (eax + 1) & U32
            elif op == ADD_EAX_EBX: eax = (eax + ebx) & U32
            elif op == SUB_EAX_EBX: eax = (eax - ebx) & U32
            elif op == IMUL_EAX_EBX: eax = (eax * ebx) & U32
            elif op == MOV_EAX_IMMED: eax = imm & U32
            elif op == AND_EAX_IMMED: eax &= imm
            elif op == AND_EBX_IMMED: ebx &= imm
            elif op == XOR_EAX_IMMED: eax ^= imm
            elif op == ADD_EAX_IMMED: eax = (eax + imm) & U32
            elif op == SUB_EAX_IMMED: eax = (eax - imm) & U32
            elif op == MOV_EAX_INDIRECT:
                idx = eax
                if idx >= len(self.cb):
                    raise IndexError(f"Cx CB index {idx}")
                eax = (~self.cb[idx]) & U32  # cb is GARbro-form; TJS CBs must be inverted at load
            elif op == NOP:
                pass
            elif op == RETN:
                return eax & U32
            else:
                raise ValueError(f"unknown opcode {op}")
        raise ValueError("program without RETN")


class CxScheme:
    def __init__(self, mask: int, offset: int, prolog_order, odd_order, even_order, cb):
        self.mask = mask & U32
        self.offset = offset & U32
        self.prolog = list(prolog_order)
        self.odd = list(odd_order)
        self.even = list(even_order)
        if isinstance(cb, (bytes, bytearray)):
            cb = list(struct.unpack(f"<{len(cb)//4}I", bytes(cb)))
        self.cb = [v & U32 for v in cb]
        self._cache: dict[int, CxProgram] = {}

    @classmethod
    def from_bin(cls, path: str, mask: int, offset: int, prolog_order, odd_order, even_order, invert=False):
        cb = list(struct.unpack("<1024I", open(path, "rb").read()[:4096]))
        if invert:
            cb = [~v & U32 for v in cb]
        return cls(mask, offset, prolog_order, odd_order, even_order, cb)

    def _program(self, seed: int) -> CxProgram:
        if seed not in self._cache:
            p = CxProgram(seed, self.cb)
            for stage in range(5, 0, -1):
                p.clear()
                if self._emit_code(p, stage):
                    self._cache[seed] = p
                    break
            else:
                raise ValueError(f"stage overflow for seed {seed}")
        return self._cache[seed]

    def _emit_code(self, p: CxProgram, stage: int) -> bool:
        return (p._nop(5)
                and p._emit(MOV_EDI_ARG, 4)
                and self._emit_body(p, stage)
                and p._nop(5)
                and p._emit(RETN))

    def _emit_body(self, p: CxProgram, stage: int) -> bool:
        if stage == 1:
            return self._emit_prolog(p)
        if not p._emit(PUSH_EBX):
            return False
        a = self._emit_body(p, stage - 1) if (p.rnd() & 1) else self._emit_body2(p, stage - 1)
        if not a or not p._emit(MOV_EBX_EAX, 2):
            return False
        b = self._emit_body(p, stage - 1) if (p.rnd() & 1) else self._emit_body2(p, stage - 1)
        return bool(b and self._emit_odd(p) and p._emit(POP_EBX))

    def _emit_body2(self, p: CxProgram, stage: int) -> bool:
        if stage == 1:
            return self._emit_prolog(p)
        a = self._emit_body(p, stage - 1) if (p.rnd() & 1) else self._emit_body2(p, stage - 1)
        return bool(a and self._emit_even(p))

    def _emit_prolog(self, p: CxProgram) -> bool:
        c = self.prolog[p.rnd() % 3]
        if c == 2:
            return bool(p._nop(5) and p._emit(MOV_EAX_IMMED, 2)
                        and p._emit(IMMED_FLAG, 4, p.rnd() & 0x3FF)
                        and p._emit(MOV_EAX_INDIRECT))
        if c == 1:
            return p._emit(MOV_EAX_EDI, 2)
        return bool(p._emit(MOV_EAX_IMMED) and p._emit(IMMED_FLAG, 4, p.rnd()))

    def _emit_even(self, p: CxProgram) -> bool:
        c = self.even[p.rnd() & 7]
        if c == 0: return p._emit(NOT_EAX, 2)
        if c == 1: return p._emit(DEC_EAX)
        if c == 2: return p._emit(NEG_EAX, 2)
        if c == 3: return p._emit(INC_EAX)
        if c == 4:
            return bool(p._nop(5) and p._emit(AND_EAX_IMMED) and p._emit(IMMED_FLAG, 4, 0x3FF)
                        and p._emit(MOV_EAX_INDIRECT, 3))
        if c == 5:
            return bool(p._emit(PUSH_EBX) and p._emit(MOV_EBX_EAX, 2)
                        and p._emit(AND_EBX_IMMED, 2) and p._emit(IMMED_FLAG, 4, 0xAAAAAAAA)
                        and p._emit(AND_EAX_IMMED) and p._emit(IMMED_FLAG, 4, 0x55555555)
                        and p._emit(SHR_EBX_1, 2) and p._emit(SHL_EAX_1, 2)
                        and p._emit(OR_EAX_EBX, 2) and p._emit(POP_EBX))
        if c == 6:
            return bool(p._emit(XOR_EAX_IMMED) and p._emit(IMMED_FLAG, 4, p.rnd()))
        # c == 7
        op = ADD_EAX_IMMED if (p.rnd() & 1) else SUB_EAX_IMMED
        return bool(p._emit(op) and p._emit(IMMED_FLAG, 4, p.rnd()))

    def _emit_odd(self, p: CxProgram) -> bool:
        c = self.odd[p.rnd() % 6]
        if c == 0:
            return bool(p._emit(PUSH_ECX) and p._emit(MOV_ECX_EBX, 2)
                        and p._emit(AND_ECX_0F, 3) and p._emit(SHR_EAX_CL, 2) and p._emit(POP_ECX))
        if c == 1:
            return bool(p._emit(PUSH_ECX) and p._emit(MOV_ECX_EBX, 2)
                        and p._emit(AND_ECX_0F, 3) and p._emit(SHL_EAX_CL, 2) and p._emit(POP_ECX))
        if c == 2: return p._emit(ADD_EAX_EBX, 2)
        if c == 3: return bool(p._emit(NEG_EAX, 2) and p._emit(ADD_EAX_EBX, 2))
        if c == 4: return p._emit(IMUL_EAX_EBX, 3)
        return p._emit(SUB_EAX_EBX, 2)

    def _execute_xcode(self, key: int):
        key &= U32
        prog = self._program(key & 0x7F)
        h = (key >> 7) & U32
        return prog.execute(h), prog.execute((~h) & U32)

    def _decode_chunk(self, key: int, offset: int, buf: bytes) -> bytes:
        r1, r2 = self._execute_xcode(key)
        key1 = (r2 >> 16) & 0xFFFF
        key2 = r2 & 0xFFFF
        key3 = r1 & 0xFF
        if key1 == key2: key2 = (key2 + 1) & 0xFFFF
        if key3 == 0: key3 = 1
        out = bytearray(buf)
        if key2 >= offset and key2 < offset + len(out):
            out[key2 - offset] ^= (r1 >> 16) & 0xFF
        if key1 >= offset and key1 < offset + len(out):
            out[key1 - offset] ^= (r1 >> 8) & 0xFF
        return bytes(b ^ key3 for b in out)

    def decrypt_entry(self, raw: bytes, adlr: int) -> bytes:
        key = adlr & U32
        base = (key & self.mask) + self.offset
        if base > len(raw) or base == 0:
            return self._decode_chunk(key, 0, raw)
        head = self._decode_chunk(key, 0, raw[:base])
        tail = self._decode_chunk(((key >> 16) ^ key) & U32, base, raw[base:])
        return head + tail

    @staticmethod
    def adlr_ok(plaintext: bytes, adlr: int) -> bool:
        return (zlib.adler32(plaintext) & U32) == (adlr & U32)


# ---- built-in scheme definitions (GARbro schemes_dump.txt) ----------------
SCHEME_PARAMS = {
    "kokonoiro": dict(mask=0x206, offset=77, prolog=[2, 1, 0], odd=[1, 2, 3, 4, 0, 5], even=[5, 3, 4, 6, 0, 7, 2, 1]),
    "episode1":  dict(mask=0x12B, offset=1963, prolog=[0, 2, 1], odd=[4, 5, 0, 2, 1, 3], even=[5, 7, 1, 6, 3, 2, 0, 4]),
    "deluxe":    dict(mask=0x214, offset=934, prolog=[2, 1, 0], odd=[3, 2, 4, 1, 0, 5], even=[1, 3, 7, 4, 2, 6, 0, 5]),
    "arteisia":  dict(mask=594, offset=1861, prolog=[1, 2, 0], odd=[5, 0, 2, 1, 3, 4], even=[4, 2, 5, 0, 7, 6, 3, 1]),
    "arteisia_dl": dict(mask=506, offset=577, prolog=[1, 2, 0], odd=[3, 2, 5, 0, 4, 1], even=[7, 6, 1, 3, 4, 0, 2, 5]),
}
