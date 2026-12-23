"""小鸠 04 同构图。追踪画右眼鼻侧动笔与闭睫原稿两层相遇时的形状。"""
import argparse
import numpy as np
from line_capture import Real,Native,OUT,HERE,pin,digest,need,encode
from lens_audit import grid,FR
from line_sensor import luma
from wide_sequence import save

def column(g,X,Y,U,V,j,t):
    ids=np.flatnonzero((g[:,j]<t)&(V[:,j]>=254)&(V[:,j]<284))
    bars=[]
    for seq in np.split(ids,np.flatnonzero(np.diff(ids)!=1)+1):
        if len(seq):
            z,w=seq[0],seq[-1]
            bars.append([int(Y[z,j]),int(Y[w,j]),round(float(V[z,j]),2),round(float(V[w,j]),2),int(np.min(g[seq,j]))])
    return {"x":int(X[0,j]),"u":round(float(U[0,j]),2),"runs":bars}

def measure(frame,x,y,u,v,ok):
    g=luma(frame)
    coverage=(u>=309)&(u<324)&(v>=254)&(v<284)
    need(ok[coverage].all(),"眼角采样不全")
    mid=(u>=314)&(u<317)&(v>=263)&(v<278)
    need(mid.sum()>=12,"不适用这一原图区域")
    valid=np.flatnonzero(coverage.any(0))
    bars=[column(g,x,y,u,v,j,140)for j in valid]
    gap=[]
    for item in bars:
        for a,b in zip(item["runs"],item["runs"][1:]):
            step=b[0]-a[1]-1
            if step>=2 and a[1]>a[0]and b[1]>b[0]:
                gap.append([item["x"],item["u"],step])
    return {"mean":round(float(g[mid].mean()),3),"below":[int((g[mid]<t).sum())for t in (110,140,166)],
            "n":int(mid.sum()),"blank_span":gap,"bars":bars}

def run(label,create):
    c=Real(label)
    ids=[k for k in c.targets if k[9:].startswith("kob04")]
    need(ids and "portrait:kob04j"in ids and list(c.frames)==FR,"需要第 04 组实拍")
    records=[]
    with Native(c) as src:
        x,y=np.meshgrid(np.arange(309.,324.),np.arange(254.,284.))
        for k in ids:
            e=c.profiles[k]["facial"]["eyes"][1];donor=c.ref[k]
            need(e["side"]==1 and donor,"对应画右闭睫")
            scale,dx,dy=c.lids[k][1:4]
            need(donor=="portrait:kob04e" and scale==1 and dx in (-12.,0.) and dy==0.,"供图配准有变")
            base,mask=src.sample(k,x-dx,y-dy);lid,visible=src.sample(donor,x,y)
            q={"id":k,"reference":donor,"source_to_closed":[scale,dx,dy],
               "original":measure(base,x-dx,y-dy,x,y,mask),
               "shut":measure(lid,x,y,x,y,visible),"frames":[]}
            for f in FR:
                rgb,xx,yy,u,v,ok=grid(c,k,1,f)
                entry=measure(rgb,xx,yy,u+dx,v+dy,ok)
                q["frames"].append({"t":f,**entry})
            records.append(q)
        originals=src.inputs.copy()
    d=OUT/"lines"/label
    q={"label":label,"capture":c.identity,"sources":originals,"items":len(ids),
       "scripts":pin(HERE,["kob_inner.py","lens_audit.py","line_capture.py","line_sensor.py","wide_sequence.py"]),
       "scope":"均值框以闭睫 E 的 314≤x<317、263≤y<278 为准，J 同位，B/F/L 原图顺移12像素。bars 记录闭睫 x309–323 区间对应的屏幕列及暗笔，runs 依次为屏幕上下端、折回原画纵坐标上下端、最暗亮度。原图和供图为原画像素。blank_span 是相邻两条至少2px的暗笔隔开的行数。含原闭睫本有折线，不能按白隙一概判错。"}
    q["data"]=save(d/"inner.jsonl","".join(encode(item)+"\n" for item in records),create)
    print(label,save(d/"inner.receipt.json",encode(q,True)+"\n",create),len(ids))
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("tags",nargs="+");p.add_argument("--create",action="store_true")
    a=p.parse_args()
    for t in a.tags:run(t,a.create)
