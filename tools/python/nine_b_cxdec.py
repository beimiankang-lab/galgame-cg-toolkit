#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""nine_tool_b: Cxdec control-block + xcode VM decryption (pure Python).

Algorithm ported from:
  - xp3filter.tjs (Kirikiri in-game script) via UniGal-Unpacker
    src/unigal/engines/kirikiri/cxdec_tjs.py
  - tools/tjs_reference.js (strict JS/TJS translation)

control block: 4096 bytes = 1024 u32 ECB table, e.g. 9nine_ep1.bin.

Public API:
    CxdecTjs(ecb_bytes).decrypt(hash, offset, data) -> bytes
"""
from __future__ import annotations

import struct
import zlib

U32 = 0xFFFFFFFF
_XOR_TABLES: dict[int, bytes] = {}

# xcode instruction opcodes (from xp3filter.tjs)
MOV_VAL = 0
MOV_REG = 1
NOT = 2
NEG = 3
INC = 4
DEC = 5
ADD_VAL = 6
SUB_VAL = 7
XOR_VAL = 8
ADD_REG = 9
SUB_REG = 10
PUSH = 11
POP = 12
SHR_REG = 13
SHL_REG = 14
IMUL_REG = 15
LOAD_ARG = 16
INTERLACE = 79
TABLE_ECB = 80


def xor_table(key: int) -> bytes:
    tbl = _XOR_TABLES.get(key)
    if tbl is None:
        tbl = bytes(i ^ key for i in range(256))
        _XOR_TABLES[key] = tbl
    return tbl


class CxdecTjsError(ValueError):
    pass


class CxdecTjs:
    def __init__(self, ecb):
        if isinstance(ecb, (bytes, bytearray)):
            if len(ecb) != 4096:
                raise CxdecTjsError(f"control block must be 4096 bytes, got {len(ecb)}")
            ecb = struct.unpack("<1024I", ecb)
        self.ecb = [v & U32 for v in ecb]
        self._programs: dict[int, list[list[int]]] = {}

    @staticmethod
    def _rand(seed: int) -> tuple[int, int]:
        # 32-bit LCG; Python big-int arithmetic is exact (same as BigInt JS ref).
        nxt = (1103515245 * seed + 12345) & U32
        out = (nxt ^ ((seed << 16) & U32) ^ (seed >> 16)) & U32
        return out, nxt

    class _Gen:
        """xcode program generator (keeps RNG state and instruction-length count)."""

        def __init__(self, ecb: list[int], seed: int):
            self.ecb = ecb
            self.seed = seed
            self.code: list[list[int]] = [[9]]  # TJS: [5+4]

        def rand(self) -> int:
            out, self.seed = CxdecTjs._rand(self.seed)
            return out

        def push(self, length: int, inst: list[int]) -> bool:
            self.code[0][0] += length
            if self.code[0][0] > 128:
                return False
            self.code.append(inst)
            return True

        def first_stage(self) -> bool:
            r = self.rand() % 3
            if r == 2:
                self.code[0][0] += 7
                if self.code[0][0] > 128:
                    return False
                return self.push(4, [MOV_VAL, self.ecb[self.rand() & 0x3FF]])
            if r == 1:
                self.code[0][0] += 1
                if self.code[0][0] > 128:
                    return False
                return self.push(4, [MOV_VAL, self.rand()])
            return self.push(2, [LOAD_ARG])

        def stage0(self, stage: int) -> bool:
            stage -= 1
            if stage == 0:
                return self.first_stage()
            if self.rand() & 1:
                if not self.stage1(stage):
                    return False
            elif not self.stage0(stage):
                return False
            r = self.rand() & 7
            if r == 5:
                return self.push(2, [NOT])
            if r == 4:
                return self.push(2, [NEG])
            if r == 2:
                return self.push(1, [INC])
            if r == 6:
                return self.push(1, [DEC])
            if r == 7:
                return self.push(21, [INTERLACE])
            if r == 3:
                self.code[0][0] += 1
                if self.code[0][0] > 128:
                    return False
                return self.push(4, [XOR_VAL, self.rand()])
            if r == 0:
                self.code[0][0] += 1
                if self.code[0][0] > 128:
                    return False
                op = ADD_VAL if self.rand() & 1 else SUB_VAL
                return self.push(4, [op, self.rand()])
            if r == 1:
                return self.push(13, [TABLE_ECB])
            return True

        def stage1(self, stage: int) -> bool:
            stage -= 1
            if stage == 0:
                return self.first_stage()
            if not self.push(1, [PUSH]):
                return False
            if self.rand() & 1:
                if not self.stage1(stage):
                    return False
            elif not self.stage0(stage):
                return False
            if not self.push(2, [MOV_REG]):
                return False
            if self.rand() & 1:
                if not self.stage1(stage):
                    return False
            elif not self.stage0(stage):
                return False
            r = self.rand() % 6
            if r == 2:
                ok = self.push(2, [ADD_REG])
            elif r == 5:
                ok = self.push(2, [SUB_REG])
            elif r == 0:
                ok = self.push(2, [NEG]) and self.push(2, [ADD_REG])
            elif r == 3:
                ok = self.push(3, [IMUL_REG])
            elif r == 1:
                ok = self.push(9, [SHL_REG])
            else:
                ok = self.push(9, [SHR_REG])
            return ok and self.push(1, [POP])

        def build(self) -> list[list[int]] | None:
            for stage in range(5, 0, -1):
                self.code = [[9]]
                if self.stage1(stage) and self.code[0][0] + 6 <= 128:
                    return self.code
            return None

    def _build_program(self, seed: int) -> list[list[int]]:
        prog = self._programs.get(seed)
        if prog is None:
            prog = self._Gen(self.ecb, seed).build()
            if prog is None:
                raise CxdecTjsError(f"xcode build failed (seed={seed})")
            self._programs[seed] = prog
        return prog

    def _execute(self, program: list[list[int]], arg: int) -> int:
        reg = reg2 = 0
        stack: list[int] = []
        for inst in program[1:]:
            op = inst[0]
            if op == MOV_VAL:
                reg = inst[1]
            elif op == LOAD_ARG:
                reg = arg
            elif op == MOV_REG:
                reg2 = reg
            elif op == NOT:
                reg = ~reg & U32
            elif op == NEG:
                reg = (-reg) & U32
            elif op == INC:
                reg = (reg + 1) & U32
            elif op == DEC:
                reg = (reg - 1) & U32
            elif op == ADD_VAL:
                reg = (reg + inst[1]) & U32
            elif op == SUB_VAL:
                reg = (reg - inst[1]) & U32
            elif op == XOR_VAL:
                reg = (reg ^ inst[1]) & U32
            elif op == ADD_REG:
                reg = (reg + reg2) & U32
            elif op == SUB_REG:
                reg = (reg - reg2) & U32
            elif op == PUSH:
                stack.append(reg2)
            elif op == POP:
                reg2 = stack.pop()
            elif op == SHR_REG:
                reg = reg >> (reg2 & 0xF)
            elif op == SHL_REG:
                reg = (reg << (reg2 & 0xF)) & U32
            elif op == IMUL_REG:
                reg = (reg * reg2) & U32
            elif op == INTERLACE:
                reg = ((reg >> 1) & 0x55555555) | ((reg << 1) & 0xAAAAAAAA)
            elif op == TABLE_ECB:
                reg = self.ecb[reg & 0x3FF]
            else:
                raise CxdecTjsError(f"unknown xcode instruction: {op}")
        return reg & U32

    def xcode(self, h: int) -> tuple[int, int, int, int, int, int, int, int]:
        """Return (r0, r1, key8, key9, key10, key1, key2, prog_len)."""
        seed = h & 0x7F
        arg = h >> 7
        prog = self._build_program(seed)
        r0 = self._execute(prog, arg)
        r1 = self._execute(prog, arg ^ U32)
        key8 = (r0 >> 8) & 0xFF
        key9 = (r0 >> 16) & 0xFF
        key10 = r0 & 0xFF
        key1 = r1 >> 16
        key2 = r1 & 0xFFFF
        if key1 == key2:
            key2 += 1
        if key10 == 0:
            key10 = 1
        return r0, r1, key8, key9, key10, key1, key2, prog[0][0]

    def _decode_chunk(self, h: int, offset: int, data: bytes) -> bytes:
        r0, r1, key8, key9, key10, key1, key2, _ = self.xcode(h)
        out = bytearray(data)
        if key2 >= offset and key2 < offset + len(out):
            out[key2 - offset] ^= key9
        if key1 >= offset and key1 < offset + len(out):
            out[key1 - offset] ^= key8
        return bytes(out).translate(xor_table(key10))

    def decrypt(self, h: int, offset: int, data: bytes) -> bytes:
        """h = entry.adlr, offset = logical offset of this segment."""
        boundary = (h & 0x134) + 0x736
        if offset < boundary:
            n = min(boundary - offset, len(data))
            head = self._decode_chunk(h, offset, data[:n])
            tail = self._decode_chunk((h >> 16) ^ h, offset + n, data[n:])
            return head + tail
        return self._decode_chunk((h >> 16) ^ h, offset, data)


def load_control_block(path: str) -> bytes:
    with open(path, "rb") as f:
        b = f.read()
    if len(b) != 4096:
        raise ValueError(f"{path}: expected 4096 bytes, got {len(b)}")
    return b
