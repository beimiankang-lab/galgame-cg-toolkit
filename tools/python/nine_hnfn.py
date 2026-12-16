import os,struct,sys,json,hashlib
sys.path.insert(0,r'D:\Galgame\_CG提取工具')
import nekopara_xp3_unpack as U

def parse_hnfn(idx):
    out=[]
    pos=0
    while pos+12<=len(idx):
        magic=idx[pos:pos+4]; sz=struct.unpack_from('<Q',idx,pos+4)[0]
        pl=idx[pos+12:pos+12+sz]
        if magic==b'hnfn' and sz>=6:
            h=struct.unpack_from('<I',pl,0)[0]
            # name: UTF-16LE nul-terminated starting at 4
            raw=pl[4:]
            try: name=raw.decode('utf-16-le','replace').split('\x00')[0]
            except Exception: name=''
            out.append((h,name))
        pos+=12+sz
        if magic==b'File': break
    return out

for gd in [r'D:\Galgame\9-nine-雪色雪花雪余痕',r'D:\Galgame\9-nine-春色春恋春熙风']:
    for xpf in ['evimage.xp3']:
        p=os.path.join(gd,xpf)
        idx=U.read_index_blob(p)
        tbl=parse_hnfn(idx)
        print("==",os.path.basename(gd),"hnfn count",len(tbl))
        for h,n in tbl[:12]:
            print("  %08x"%h,repr(n.encode('unicode_escape').decode()))
        # 验证：File条目的nm前4字节 == hnfn hash ?
        e,names=U.parse_index(idx)
        hset={h for h,_ in tbl}
        hit=0
        for adlr,segs,nm,enc in e:
            if int(nm[:8],16) in hset: hit+=1
        print("  File条目nm前4字节命中hnfn hash:",hit,"/",len(e))
        # 保存表
        outp=r'D:\Galgame\_CG提取工具\nine_hnfn_'+os.path.basename(gd)+'.json'
        with open(outp,'w',encoding='utf-8') as f:
            json.dump({"%08x"%h:n for h,n in tbl},f,ensure_ascii=False,indent=0)
        print("  saved",outp)
