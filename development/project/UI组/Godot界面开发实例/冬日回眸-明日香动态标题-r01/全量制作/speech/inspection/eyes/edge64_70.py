"""只量第69至70批第64帧的下缘灰色原笔，并排除第66帧同位原有短线。"""
from delta70 import *
def main(create):
    p=read(DEST/"summary.json")
    need(digest(DEST/'summary.json')=="1ca3501ccefd4ce53ae0b8cc69c68b32b7e803f0201c0d239877e191e0e37236","70批摘要")
    a,anchor,_=signed('blinkwide69');b,base,_=signed('blinkwide70')
    need(anchor==p["sources"]["previous"]and base==p["sources"]["source"],"输入复算")
    idx={(c.label,q["id"],v["side"]):v for c in (a,b)for q in records(OUTDIR/c.label/"readings.jsonl")for v in q["eyes"]}
    out=[]
    edges={("asu_c05x",1):[1530,1536,465,478],("asu_d05x",1):[1529,1535,462,481],("asu_d08x",1):[1501,1507,437,451],
           ("asu_c05x",0):[1034,1042,455,475],("asu_d05x",0):[1034,1042,455,475]}
    for k,times in p["motion"].items():
        if not times:continue
        for i,e in enumerate(a.profiles[k]["facial"]["eyes"]):
            side=face_side(a,k,i);extra=edges.get((k[9:],side))
            if not extra and 64 not in times:continue
            r={"id":k,"side":side}
            if 64 in times:
                for c in (a,b):
                    z=setup(c,k,i,idx[c.label,k,side])
                    m,_,_=grey(z);g=z.M[18]
                    m&=(g>.24)&(g<.915)&(g-z.O>.065)&(z.C-g>.075)
                    r[c.label]={"count":int(m.sum()),"largest":ranges(z,18,m)[:2]}
            if extra:
                x,y,g,*_=matrix(a,k,i,e)[20];u,v,h,*_=matrix(b,k,i,e)[20]
                need((x==u).all()and(y==v).all(),"投影")
                x1,x2,y1,y2=extra
                d=np.abs(g.astype(int)-h)[(y>=y1)&(y<=y2)][:,(x>=x1)&(x<=x2)]
                r["f66"]={"rect":extra,"peak":int(d.max()),"delta10":int((d.max(2)>=10).sum())}
            out.append(r)
    report={"script":digest(HERE/"edge64_70.py"),"prior":digest(DEST/"summary.json"),"notes":"沿用 vertical_probe 的旧墨转灰同列条件，仅读取有同帧变化的图。外眼角窄线按相同范围统计任一RGB通道最大绝对差，另给差达10的屏幕像素数。",
            "results":out}
    print(save(DEST/"lower64.json",encode(report,True)+"\n",create),len(out))
    for q in out:
        if q.get(b.label,{}).get("count",0)>q.get(a.label,{}).get("count",0)+8:
            print(q["id"],q["side"],q[a.label]["count"],q[b.label]["count"])
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--create",action="store_true")
    main(p.parse_args().create)
