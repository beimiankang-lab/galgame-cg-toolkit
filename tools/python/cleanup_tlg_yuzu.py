import os
root = r"D:\Galgame\CG"
games = ["Riddle Joker", "千恋万花", "星光咖啡馆与死神之蝶"]
for g in games:
    d = os.path.join(root, g)
    tlgs = [f for f in os.listdir(d) if f.lower().endswith(".tlg")]
    removed = 0
    kept = 0
    for f in tlgs:
        png = os.path.splitext(f)[0] + ".png"
        if os.path.exists(os.path.join(d, png)):
            os.remove(os.path.join(d, f))
            removed += 1
        else:
            kept += 1  # no PNG counterpart -> keep to avoid data loss
    pngs = [f for f in os.listdir(d) if f.lower().endswith(".png")]
    bad = 0
    size = 0
    for f in pngs:
        p = os.path.join(d, f)
        size += os.path.getsize(p)
        with open(p, "rb") as fh:
            if fh.read(8) != b"\x89PNG\r\n\x1a\n":
                bad += 1
    print(f"{g}: 删除tlg={removed} 保留无对应PNG的tlg={kept} | PNG={len(pngs)} 坏图={bad} 大小={size/1024/1024:.1f} MB")
