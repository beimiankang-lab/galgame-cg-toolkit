r"""Copy WA2 CG+BG PNGs from the read-only reference repo into a flat target folder.

Source (READ ONLY, never modified):
  D:\Universal\dsh-wa2-snowfall\WA2素材\07_CG    (467 CG PNGs)
  D:\Universal\dsh-wa2-snowfall\WA2素材\03_壁纸  (251 BG PNGs)
Target:
  D:\Galgame\CG\白色相簿2   (all files flat in root)

The reference repo already holds fully extracted + verified PNGs of the KCAP
archives (bak.pak = CG, grp.pak = BG). We only copy; the source is untouched.
"""
import os
import shutil
import sys
from pathlib import Path
from PIL import Image

SRC_CG = Path(r"D:\Universal\dsh-wa2-snowfall\WA2素材\07_CG")
SRC_BG = Path(r"D:\Universal\dsh-wa2-snowfall\WA2素材\03_壁纸")
DST = Path(r"D:\Galgame\CG\白色相簿2")

APPLY = "--apply" in sys.argv


def main():
    DST.mkdir(parents=True, exist_ok=True)

    groups = [("CG", SRC_CG), ("BG", SRC_BG)]
    plan = []
    seen = {}
    for tag, src in groups:
        files = sorted(src.glob("*.png"))
        for f in files:
            plan.append((tag, f))

    # collision check on destination leaf names
    collisions = []
    for tag, f in plan:
        seen.setdefault(f.name, []).append(tag)
    for name, tags in seen.items():
        if len(tags) > 1:
            collisions.append((name, tags))

    print(f"=== 计划: CG={sum(1 for t,_ in plan if t=='CG')} "
          f"BG={sum(1 for t,_ in plan if t=='BG')} 总={len(plan)}")
    print(f"=== 文件名冲突: {len(collisions)}")
    for c in collisions[:20]:
        print("   ", c)
    if collisions:
        print("!! 有冲突,先停止,需重命名")
        return

    if not APPLY:
        print("[DRY-RUN] 加 --apply 才会真正复制")
        return

    copied = 0
    bad = []
    for tag, f in plan:
        dst = DST / f.name
        shutil.copy2(f, dst)
        # verify it decodes
        try:
            with Image.open(dst) as im:
                im.load()
                if im.format != "PNG":
                    bad.append((f.name, f"format={im.format}"))
        except Exception as e:
            bad.append((f.name, str(e)))
        copied += 1

    total = sum(p.stat().st_size for p in DST.glob("*.png"))
    print(f"=== 复制完成: {copied} 文件")
    print(f"=== 目标目录: {len(list(DST.glob('*')))} 项, {total/1048576:.1f} MB")
    print(f"=== 解码失败: {len(bad)}")
    for b in bad:
        print("   BAD", b)


if __name__ == "__main__":
    main()
