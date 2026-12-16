import os,random
from PIL import Image
CG=r'D:\Galgame\CG'
random.seed(7)
grand=0
print("=== 最终汇总 ===")
for game in sorted(os.listdir(CG)):
    gp=os.path.join(CG,game)
    if not os.path.isdir(gp): continue
    cats=[]
    total=0
    pngs=[]
    for d in sorted(os.listdir(gp)):
        dp=os.path.join(gp,d)
        if os.path.isdir(dp):
            c=sum(len(f) for _,_,f in os.walk(dp))
            # 仅PNG
            pn=[os.path.join(r,f) for r,_,fs in os.walk(dp) for f in fs if f.lower().endswith(".png")]
            cats.append((d,c)); total+=c; pngs+=pn
    grand+=total
    print(f"\n{game}: {total} 文件")
    print("   "+", ".join(f"{d}:{c}" for d,c in cats))
    if pngs:
        sample=random.sample(pngs,min(8,len(pngs)))
        ok=0
        for p in sample:
            try:
                with Image.open(p) as im: im.verify()
                ok+=1
            except Exception: pass
        print(f"   抽样{len(sample)}张: 通过{ok}")
print(f"\n========== 总计 {grand} 文件 ==========")
