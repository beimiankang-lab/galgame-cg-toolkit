#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, re
src = r'D:\Galgame\_CG提取工具\nine_tool_a_ref\GARbroMod\schemes_dump.txt'
with open(src, 'r', encoding='utf-16') as f:
    lines = f.read().splitlines()
targets = {
    'riddlejoker': 2826,
    'senrenbanka': 3047,
    'cafestella': 408,
}
for tag, ln in targets.items():
    print(f'\n========== {tag} @line {ln} ==========')
    for j in range(ln-1, min(ln+18, len(lines))):
        s = lines[j]
        print(f'{j+1}: {s[:300]}')
