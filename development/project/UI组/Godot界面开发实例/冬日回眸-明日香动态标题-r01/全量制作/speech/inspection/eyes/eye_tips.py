"""四个过渡时刻眼角的原屏读数。只计量，不绘图。"""
from collections import Counter
import numpy as np
from audit import active,need
from inspect_pixels import rnd,sample

QUAD=(52,64,65,66)

def translated(c,key,i,f):
    st=c.records[key][f][1]["eyes"]
    x,y,w,h=st["roi"]
    cx,cy=st["anchors"][i]
    sx,sy=st["scale"]
    _,_,sw,sh=c.profiles[key]["facial"]["eyes"][i]["rect"]
    ww,hh=sx*sw,sy*sh
    uu=(np.arange(w)+x+.5-cx)/ww+.5
    vv=(np.arange(h)+y+.5-cy)/hh+.5
    x0,x1=np.searchsorted(uu,[-.20,1.20])
    y0,y1=np.searchsorted(vv,[.17,1.32])
    need(x1>x0 and y1>y0,"空观察窗")
    return (c.array(st)[y0:y1,x0:x1].astype(np.int16),uu[None,x0:x1],vv[y0:y1,None],
        int(x+x0),int(y+y0),ww,hh)

def components(binary):
    # 统计满足一列至少两道深笔、两道之间至少一个亮像素的情况。外发丝、眼镜和泪缘都可命中。
    pair=binary[:-1]&binary[1:]
    first=np.maximum.accumulate(np.vstack((np.zeros_like(binary[:1]),pair)),axis=0)
    return first,pair

def region(a,x,y):
    yi,xi=np.nonzero(a)
    return [int(len(xi)),[int(x+xi.min()),int(y+yi.min()),int(x+xi.max()),int(y+yi.max())] if xi.size else []]

def face_side(c,key,i):
    eyes=c.profiles[key]["facial"]["eyes"]
    if "side" in eyes[i]:return eyes[i]["side"]
    need(len(eyes)==2 and eyes[0]["rect"][0]<eyes[1]["rect"][0],"眼睛左右不明")
    return i

def read_tip(c,key,i,f):
    a,u,v,x,y,ww,hh=translated(c,key,i,f)
    r,g,b=np.moveaxis(a,-1,0)
    l=(r*3+g*6+b)//10
    lower=(v>=.51)&(v<=1.20)&(u>=-.12)&(u<=1.12)
    center=(u>=.12)&(u<=.88)
    edge=lower&((u<=.23)|(u>=.77))
    side=face_side(c,key,i)
    nose=edge&((u<.5) if side else (u>.5))
    outer=edge&~nose
    ink=(l<111)&(u>=-.1)&(u<=1.1)&(v<1.2)
    seen,pair=components(ink)
    gap=np.maximum.accumulate(seen&(l>180),axis=0)
    second=pair&gap[:-1]&lower[:-1]
    # 睑下浅红轮廓，红色较高、两侧皮肤明亮，中间绿值回落。采样距离随屏幕上的眼高变化。
    d=max(2,min(5,round(.055*hh)))
    peach=np.zeros_like(ink)
    if len(a)>2*d:
        near=np.minimum(g[:-2*d],g[2*d:])
        q=g[d:-d]
        peach[d:-d]=(near>=173)&(q>=130)&(near-q>=9)&(r[d:-d]>209)&(b[d:-d]>100)
    peach&=lower
    cols=peach.any(axis=0)
    longest=0
    if np.any(cols):
        indices=np.diff(np.r_[False,cols,False].astype(np.int16))
        longest=int(max(np.flatnonzero(indices==-1)-np.flatnonzero(indices==1)))
    return {"f":f,"screen_wh":[rnd(ww),rnd(hh)],"nose":region(nose&ink,x,y),"outer":region(outer&ink,x,y),
        "lower_dark":region(lower&ink,x,y),"double_columns":int(second.any(axis=0).sum()),
        "center_double":int((second&center).any(axis=0).sum()),"peach":region(peach,x,y),
        "peach_columns":int(cols.sum()),"peach_contiguous":longest,"sample_distance":d}

def eye_row(c,k,i):
    e=c.profiles[k]["facial"]["eyes"][i]
    out={"eye":i,"side":face_side(c,k,i),"rect":e["rect"],"frames":[read_tip(c,k,i,f) for f in QUAD]}
    return out

def compare_eye(c,b,k,i,t):
    # 同一真实时刻逐像素对照，屏幕坐标/标定须一致。记录眼角新增与退色和眼底的亮暗变化。各眼窗口可局部重叠。
    ta=c.records[k][t][1]["eyes"];tb=b.records[k][t][1]["eyes"]
    need(c.profiles[k]["facial"]["eyes"][i]["rect"]==b.profiles[k]["facial"]["eyes"][i]["rect"],"区域改变")
    need(all(ta[n]==tb[n] for n in ("roi","anchors","source_size","scale","phase","sha256","recipe_id","parts")),"原件或屏幕坐标变化")
    a,u,v,x,y,ww,hh=translated(c,k,i,t)
    old,*_=translated(b,k,i,t)
    def lum(m):return (m[:,:,0]*3+m[:,:,1]*6+m[:,:,2])//10
    now,prev=lum(a),lum(old)
    lower=(v>=.51)&(v<=1.20)&(u>=-.12)&(u<=1.12)
    tips=lower&((u<=.23)|(u>=.77))
    dark_old=prev<111
    dark_new=now<111
    delta=now-prev
    return {"f":t,"delta":region(np.any(a!=old,axis=-1),x,y),"removed_dark":region(tips&dark_old&(now>172),x,y),
        "new_dark":region(tips&dark_new&(prev>172),x,y),"lower_changed":region(lower&(np.abs(delta)>=32),x,y),
        "lower_lighter":region(lower&(delta>=64),x,y),"lower_darker":region(lower&(delta<=-64),x,y)}

def summarize(rows):
    eyes=[e for r in rows for e in r["eyes"]]
    table={}
    for j,t in enumerate(QUAD):
        w=[e["frames"][j] for e in eyes]
        table[str(t)]={key:sum(q[key] for q in w) for key in ("peach_columns","center_double","double_columns")}
        table[str(t)]["at_least_five_double"]=sum(q["double_columns"]>=5 for q in w)
        table[str(t)]["at_least_five_peach"]=sum(q["peach_contiguous"]>=5 for q in w)
    return {"frames":table,"targets":len(rows),"moving_eyes":len(eyes)}
