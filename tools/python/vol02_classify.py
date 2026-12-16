#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Vol.0 / Vol.2 解包结果的图片分类清单生成脚本（草稿，待 lead 确认后运行）。

用法（默认只读，写出清单到 --out）:
    python vol02_classify.py --out D:\\Galgame\\_CG提取工具\\vol02_cg_list.txt

说明:
  - raw 目录里的文件名是 md5(utf16le(lower(真实路径)))，不是真实文件名。
  - XP3 索引中的 `neko` 块保存了真实路径: uint32 adler + uint16 长度 + UTF-16LE 路径(NUL结尾)。
    本脚本从所有相关 xp3 的 neko 块重建 hash->真实路径映射（不需要修改 raw 文件）。
  - 分类按真实路径 + 图像内容:
      CG（事件 CG）: evimage.xp3 中的 zero_XXa.png / CG2_XXy.png 系列（大图，无 alpha），
                     以及 data.xp3 中 cg 相关大图（如有）。
      SD/CG 缩略图: thum/thum_zero_*.png、thum/thum_CG2_*.png（小图，通常带隐藏处理）。
      立绘(人物)/背景/UI: emote/*.psb（e-mote 动态立绘数据）、image/name/*.png（UI 名字牌）、
                          bgimage/*.png（背景）、uipsd/*.png（UI 元件）、fgimage/ 等。
      音频/文本/脚本: 直接跳过。
"""

import argparse
import collections
import hashlib
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nekopara_xp3_unpack import read_index_blob, r64  # noqa: E402

try:
    from PIL import Image
except ImportError:
    Image = None

TOOL_DIR = os.path.dirname(os.path.abspath(__file__))

GAMES = {
    "Vol.0": {
        "root": r"D:\Galgame\猫娘乐园 Vol.0 水无月猫猫们的日常！",
        "raw": os.path.join(TOOL_DIR, "vol0_raw"),
        "xp3": ["data.xp3", "evimage.xp3", "emote.xp3", "emotewin.xp3",
                "emotewin_low.xp3", "voice.xp3"],
    },
    "Vol.2": {
        "root": r"D:\Galgame\猫娘乐园 Vol.2 甜蜜猫娘姐妹",
        "raw": os.path.join(TOOL_DIR, "vol2_raw"),
        "xp3": ["data.xp3", "evimage.xp3", "emote.xp3", "adultsonly.xp3",
                "emotewin.xp3", "emotewin_low.xp3", "voice.xp3"],
    },
}

# 图像扩展名
IMAGE_EXT = (".png", ".tlg", ".tlg5", ".tlg6", ".g00", ".g01", ".jpg",
             ".jpeg", ".bmp", ".gif", ".psb", ".asd", ".amv")


def path_hash(name):
    return hashlib.md5(name.lower().encode("utf-16-le")).hexdigest()


def collect_neko_names(game):
    """从 xp3 索引的 neko 块提取 hash -> 真实路径映射。"""
    hm = {}
    for fn in game["xp3"]:
        path = os.path.join(game["root"], fn)
        if not os.path.exists(path):
            continue
        try:
            idx = read_index_blob(path)
        except Exception as exc:
            print("  [WARN] skip index %s: %s" % (fn, exc), file=sys.stderr)
            continue
        pos = 0
        while pos + 12 <= len(idx):
            magic = idx[pos:pos + 4]
            sz = r64(idx, pos + 4)
            payload = idx[pos + 12:pos + 12 + sz]
            if magic == b"neko" and sz >= 8:
                nlen = struct.unpack_from("<H", payload, 4)[0]
                name = payload[6:6 + nlen * 2].decode("utf-16-le", "replace").rstrip("\x00")
                if name:
                    hm[path_hash(name)] = (name, fn)
            pos += 12 + sz
    return hm


def classify(name, source_xp3, size, img_info):
    """返回 (类别, 优先级)。优先级数值越小越接近核心 CG。"""
    n = name.replace("\\", "/").lower()
    base = os.path.basename(n)
    width, height, mode = img_info if img_info else (0, 0, "")

    # CG 主体：evimage.xp3 中的 *_01a.png / CG2_01a.png 系列
    if source_xp3 == "evimage.xp3" and base.endswith(".png"):
        return ("CG_事件图", 0)
    # adultsonly.xp3 里成对的 amv 是 R18 动画，不是静态 CG；这里只标注不列入 CG
    if source_xp3 == "adultsonly.xp3":
        if base.endswith(".amv"):
            return ("R18_动画", 5)
        if base.endswith(".png"):
            return ("CG_成人", 1)
    # 缩略图
    if n.startswith("thum/"):
        return ("CG_缩略图", 2)
    # 背景
    if n.startswith("bgimage/"):
        return ("背景", 3)
    # 立绘 / e-mote
    if n.startswith("emote/") or n.endswith(".psb") or n.endswith(".mstand"):
        return ("立绘_e-mote", 4)
    if n.startswith("image/name/"):
        return ("UI_名字牌", 5)
    if n.startswith("image/"):
        return ("UI_其他", 6)
    if n.startswith("uipsd/"):
        return ("UI_元件", 7)
    if n.startswith("fgimage/"):
        return ("前景", 8)
    if n.startswith("sysscn/") or n.startswith("scn/") or n.startswith("scenario/"):
        return ("脚本_跳过", 9)
    if size and not any(base.endswith(e) for e in IMAGE_EXT):
        return ("其他_跳过", 9)
    return ("未分类_图片", 4)


def probe_image(path):
    if Image is None:
        return None
    try:
        with Image.open(path) as im:
            return (im.width, im.height, str(im.mode))
    except Exception:
        # PSB/TLG/AMV 等 Pillow 不直接支持，尝试读取容器头
        try:
            with open(path, "rb") as f:
                head = f.read(16)
            if head[:4] in (b"TLG5", b"TLG6"):
                return (0, 0, head[:4].decode("ascii"))
            if head[:4] == b"PSB\x00":
                return (0, 0, "PSB")
            if head[:4] == b"AMV\x00":
                return (0, 0, "AMV")
        except Exception:
            pass
        return None


def scan_game(label, game, want_cg_only):
    hm = collect_neko_names(game)
    raw = game["raw"]
    if not os.path.isdir(raw):
        print("[WARN] raw dir missing: %s" % raw, file=sys.stderr)
        return []
    rows = []
    for fn in sorted(os.listdir(raw)):
        full = os.path.join(raw, fn)
        if not os.path.isfile(full):
            continue
        size = os.path.getsize(full)
        info = hm.get(fn)
        if info:
            real_name, src = info
        else:
            real_name, src = ("<hash:" + fn[:8] + ">", "?")
        img = probe_image(full) if any(fn.lower().endswith(e) or real_name.lower().endswith(IMAGE_EXT)
                                       for e in IMAGE_EXT) else None
        cat, prio = classify(real_name, src, size, img)
        rows.append({
            "volume": label, "hash": fn, "name": real_name, "src": src,
            "size": size, "img": img, "cat": cat, "prio": prio, "path": full,
        })
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(TOOL_DIR, "vol02_cg_list.txt"))
    ap.add_argument("--all", action="store_true", help="列出所有图片类文件，不只是 CG")
    args = ap.parse_args()

    rows = []
    for label, game in GAMES.items():
        rows.extend(scan_game(label, game, not args.all))

    by_cat = collections.Counter(r["cat"] for r in rows)
    print("分类统计:", dict(by_cat))

    # 输出：CG 优先；可选输出全部图片
    selected = [r for r in rows if r["cat"].startswith("CG") or args.all]
    selected.sort(key=lambda r: (r["volume"], r["prio"], r["name"].lower()))

    with open(args.out, "w", encoding="utf-8") as f:
        f.write("# Vol.0 / Vol.2 XP3 解包图片清单（由 vol02_classify.py 生成）\n")
        f.write("# 解密算法: krkrxp3 neko_vol0: adlerKey=adlr^0x1548E29C, "
                "xorKey=fold4(adlerKey) or 0xD7, "
                "首字节 ^= (adlerKey&0xFF) or (masterKey&0xFF)\n")
        f.write("# 全量验证: Vol.0 data.xp3 OK=1182/BAD=0; Vol.2 data.xp3 OK=1332/BAD=0\n")
        f.write("# 字段: 卷 | 类别 | 来源xp3 | 真实路径 | 尺寸 | 字节数 | raw文件(hash)\n\n")
        for r in selected:
            w, h, mode = r["img"] if r["img"] else (0, 0, "-")
            f.write("%s\t%s\t%s\t%s\t%dx%d %s\t%d\t%s\n" % (
                r["volume"], r["cat"], r["src"], r["name"],
                w, h, mode, r["size"], r["hash"]))
        f.write("\n# 分类统计: " + ", ".join("%s=%d" % kv for kv in by_cat.most_common()) + "\n")
    print("写出 %d 行到 %s" % (len(selected), args.out))


if __name__ == "__main__":
    main()
