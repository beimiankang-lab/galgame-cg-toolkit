import os, json, re, struct

base = r"D:\Galgame\_CG提取工具\nine_tool_a_ref\GARbroMod"
dump = os.path.join(base, "schemes_dump.txt")
raw_bytes = open(dump, "rb").read()
if raw_bytes[:2] in (b"\xff\xfe", b"\xfe\xff"):
    raw = raw_bytes.decode("utf-16", "replace")
else:
    raw = raw_bytes.decode("utf-8", "replace")
lines = raw.splitlines()

schemes = {}
cur = None
for ln in lines:
    m = re.match(r"=== SCHEME: (.+?) => GameRes\.Formats\.KiriKiri\.CxEncryption", ln)
    if m:
        cur = m.group(1).strip()
        schemes[cur] = {}
        continue
    if ln.startswith("=== SCHEME:"):
        cur = None
        continue
    if not cur:
        continue
    d = schemes[cur]
    m = re.search(r"m_mask = (\d+)", ln)
    if m:
        d["mask"] = int(m.group(1)); continue
    m = re.search(r"m_offset = (\d+)", ln)
    if m:
        d["offset"] = int(m.group(1)); continue
    m = re.search(r"PrologOrder: Byte\[3\] = ([\d,]+)", ln)
    if m:
        d["prolog_order"] = [int(x) for x in m.group(1).split(",")]; continue
    m = re.search(r"OddBranchOrder: Byte\[6\] = ([\d,]+)", ln)
    if m:
        d["odd_branch_order"] = [int(x) for x in m.group(1).split(",")]; continue
    m = re.search(r"EvenBranchOrder: Byte\[8\] = ([\d,]+)", ln)
    if m:
        d["even_branch_order"] = [int(x) for x in m.group(1).split(",")]; continue

sd = os.path.join(base, "schemes_cb")
def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())

bins = {}
for f in os.listdir(sd):
    if f.lower().endswith(".bin"):
        p = os.path.join(sd, f)
        if os.path.getsize(p) == 4096:
            vals = struct.unpack("<1024I", open(p, "rb").read())
            bins[norm(f[:-4])] = vals

out = {}
for name, d in schemes.items():
    if not all(k in d for k in ("mask", "offset")):
        continue
    key = norm(name)
    cb = next((v for k, v in bins.items() if k == key or key in k or k in key), None)
    rec = dict(d)
    rec["cb_loaded"] = cb is not None
    if cb:
        rec["control_block"] = list(cb)
    out[name] = rec
    print(f"{name}: mask={d['mask']} offset={d['offset']} CB={'full '+str(len(cb)) if cb else 'unmatched'}")

dst = r"D:\Galgame\_CG提取工具\garmod_9nine_schemes.json"
json.dump(out, open(dst, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("WROTE", dst)
