import os, sys, shutil, hashlib, collections

sys.stdout.reconfigure(encoding="utf-8")

ROOT = r"D:\Galgame\CG"
SKIP_DIRS = {"_复用临时"}
IMG_EXT = {".png", ".jpg", ".jpeg", ".bmp", ".gif", ".webp"}

APPLY = "--apply" in sys.argv


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def unique_name(existing_lower, name):
    """若 name 已占用,生成 name_2.ext / name_3.ext ..."""
    stem, ext = os.path.splitext(name)
    i = 2
    while True:
        cand = f"{stem}_{i}{ext}"
        if cand.lower() not in existing_lower:
            return cand
        i += 1


total_moved = total_same = total_renamed = total_errors = 0
report = []

for game in sorted(os.listdir(ROOT)):
    gd = os.path.join(ROOT, game)
    if not os.path.isdir(gd) or game in SKIP_DIRS:
        continue

    # 收集所有文件(含非图片,避免丢数据)
    all_files = []
    for dp, ds, fs in os.walk(gd):
        for f in fs:
            all_files.append(os.path.join(dp, f))

    root_files = [p for p in all_files if os.path.dirname(p) == gd]
    nested = [p for p in all_files if os.path.dirname(p) != gd]

    if not nested:
        report.append((game, len(all_files), 0, 0, 0, 0))
        continue

    # 根目录文件作为基准
    occupied = {}
    for p in root_files:
        occupied[os.path.basename(p).lower()] = p

    moved = same = renamed = errors = 0
    ren_samples = []

    for p in sorted(nested):
        name = os.path.basename(p)
        low = name.lower()
        if low not in occupied:
            # 无重名,直接移。occupied 记录"当前可读的实际路径":
            # APPLY 时文件已移到 dest;DRY-RUN 时仍在源 p,都保证 md5 可读。
            dest = os.path.join(gd, name)
            if APPLY:
                shutil.move(p, dest)
                occupied[low] = dest
            else:
                occupied[low] = p
            moved += 1
            continue

        # 有重名,比内容
        try:
            same_content = md5(p) == md5(occupied[low])
        except Exception as e:
            errors += 1
            if len(ren_samples) < 5:
                ren_samples.append(f"  [读取失败] {os.path.relpath(p, gd)}: {e}")
            continue

        if same_content:
            # 内容一样,删源留一份
            if APPLY:
                os.remove(p)
            same += 1
        else:
            # 内容不同,重命名保留
            dest_name = unique_name(occupied, name)
            dest = os.path.join(gd, dest_name)
            if APPLY:
                shutil.move(p, dest)
            occupied[dest_name.lower()] = dest
            renamed += 1
            if len(ren_samples) < 8:
                ren_samples.append(f"  {os.path.basename(os.path.dirname(p))}/{name} -> {dest_name}")

    # 删除空子目录
    if APPLY:
        for dp, ds, fs in os.walk(gd, topdown=False):
            if dp == gd:
                continue
            try:
                if not os.listdir(dp):
                    os.rmdir(dp)
            except Exception:
                pass

    total_moved += moved
    total_same += same
    total_renamed += renamed
    total_errors += errors
    report.append((game, len(all_files), moved, same, renamed, errors))
    for s in ren_samples:
        report.append((None, s, 0, 0, 0, 0))

print("=== 拍平计划 ===")
print(f"{'游戏':<28} {'原文件':>7} {'直接移':>7} {'同内容删':>9} {'不同改名':>9} {'错误':>5}")
for r in report:
    if r[0] is None:
        print(r[1])
    else:
        g, n, m, s, rn, e = r
        mark = "*" if (m or s or rn) else " "
        print(f"{mark}{g:<27} {n:>7} {m:>7} {s:>9} {rn:>9} {e:>5}")
print(f"\n总计: 直接移 {total_moved}, 同内容删 {total_same}, 不同改名 {total_renamed}, 错误 {total_errors}")

if total_errors:
    print("\n!!! 有读取错误,未做改动 !!!")
    sys.exit(1)

if not APPLY:
    print("\n[DRY-RUN] 加 --apply 才会真正执行")
    sys.exit(0)

print("\n=== 执行后校验 ===")
for game in sorted(os.listdir(ROOT)):
    gd = os.path.join(ROOT, game)
    if not os.path.isdir(gd) or game in SKIP_DIRS:
        continue
    subdirs = [os.path.relpath(os.path.join(dp, f), gd)
               for dp, ds, fs in os.walk(gd) for f in fs]
    nested = [x for x in subdirs if os.sep in x]
    count = len(subdirs)
    sz = sum(os.path.getsize(os.path.join(dp, f))
             for dp, ds, fs in os.walk(gd) for f in fs) / 1024 / 1024
    print(f"  {game}: {count} 文件, {sz:.1f} MB, 残留子目录文件={len(nested)}")
