"""日和子镜片下的亮隙和原虹膜下缘。读取实际屏幕，不写图。"""
import argparse
from pathlib import Path
import numpy as np
from line_capture import Real,Native,OUT,HERE,encode,need,digest,pin
from line_sensor import sample_frame,track,luma
from wide_sequence import save

MASTER="blinkwide35"
TAGLEN=25
FR=list(range(46,76))
SPECIAL=[50,51,52,65,66,67,68,69]
SCRIPTS=["lens_audit.py","line_capture.py","line_sensor.py","inspect_pixels.py","wide_sequence.py","audit.py"]
def grid(c,k,i,f):
    st=c.records[k][f][1]['eyes']
    x0,y0,w,h=c.profiles[k]['facial']['eyes'][i]['rect']
    sx,sy=st['scale']
    cx,cy=st['anchors'][i]
    l,t,q,p=st["roi"]
    x1,x2=int(cx-.56*w*sx),int(cx+.56*w*sx)
    y1,y2=int(cy-.67*h*sy),int(cy+.73*h*sy)
    X,Y=np.meshgrid(np.arange(x1,x2),np.arange(y1,y2))
    valid=(Y>=t)&(Y<t+p)&(X>=l)&(X<l+q)
    U=(X+.5-cx)/sx+w/2+x0
    V=(Y+.5-cy)/sy+h/2+y0
    im=c.array(st)[np.clip(Y-t,0,p-1),np.clip(X-l,0,q-1)].astype(np.float32)
    return im,X,Y,U,V,valid

def upper(c,ar,k,f):
    # RGB from the current frame is native. Sub-pixel registration applies
    # to the contrast controls only; it never synthesizes new candidate dots.
    im,X,Y,U,V,ok=grid(c,k,0,f)
    g=luma(im)
    eye=c.profiles[k]['facial']['eyes'][0]
    a,b,w,h=eye['rect']
    u=(U[0]-a)/w
    top=track(eye,u,'upper',b)
    white=(g>204)&(np.min(im,axis=2)>172)
    dark=(g<130)&ok
    bracket=np.zeros_like(ok)
    for dx,dy in ((0,1),(1,0),(1,1),(-1,1)):
        left=np.roll(dark,(dy,dx),(0,1))|np.roll(dark,(2*dy,2*dx),(0,1))
        right=np.roll(dark,(-dy,-dx),(0,1))|np.roll(dark,(-2*dy,-2*dx),(0,1))
        bracket |= left&right
    bracket[:2]=False
    bracket[-2:]=False
    bracket[:,:2]=False
    bracket[:,-2:]=False
    near=(V>=top+2.5)&(V<top+.42*h)&(u>.10)&(u<.85)
    op,vo=sample_frame(c,k,46,0,U,V,eye["rect"])
    nat,vn=ar.sample(k,U,V)
    domain=near&ok&vo&vn
    control=np.maximum(luma(op),luma(nat))
    raw=domain&white&bracket
    bright=raw&(control<153)&(g-control>=80)
    # Broad support is logged too. A moving highlight can still land here.
    broad=domain&white&(control<153)&(g-control>=80)
    gain=g-control
    # Preserve an x,y trace and contrast against BOTH sources and adjacent frames.
    around={}
    for t in (f-1,f+1):
        if t in FR:
            v,ov=sample_frame(c,k,t,0,U,V,eye["rect"])
            around[t]=np.where(ov,luma(v),-1)
    dots=[]
    for y,x in zip(*np.where(bright)):
        dots.append([int(X[y,x]),int(Y[y,x]),round(float(U[y,x]),1),round(float(V[y,x]),1),
                     int(g[y,x]),int(luma(op[y,x])),int(luma(nat[y,x])),
                     *[int(around[t][y,x]) if t in around else -1 for t in (f-1,f+1)]])
    return {"valid":int(domain.sum()),"raw":int(raw.sum()),"strong":len(dots),
            "broad":int(broad.sum()),"max_gain":int(gain[bright].max())if len(dots) else None,
            "dots":dots}

def fit(im,X,Y,U,V,ok,e,level):
    # Do not force horizontal. Measure the slope in the actual viewport
    # and retain the offsets from eye tilt and a fitting residual.
    ix,iy,rx,ry=e["iris"]
    slope=e["tilt"]
    g=luma(im)
    band=abs(U[0]-ix)<=.52*rx
    line=iy+(U[0]-ix)*slope
    near=(V>=line-ry*.22)&(V<=line+ry*.83)&(g<level)&ok
    legal=band&near.any(0)
    col=np.flatnonzero(legal)
    if len(col)<6:return None
    last=np.where(near,np.arange(len(V))[:,None],-1).max(0)[col]
    if (last<2).any() or (last+4>=len(Y)).any() or not ok[last+4,col].all():return None
    y=last+Y[0,0];x=X[0,col]
    xc=x-x.mean()
    m,a=np.polyfit(xc,y,1)
    residual=y-(a+xc*m)
    rms=float(np.sqrt(np.mean(residual**2)))
    # A gap is never bridged in the longest visible run criterion.
    span=max(map(len,np.split(x,np.flatnonzero(np.diff(x)>1)+1)))
    return {"n":int(len(x)),"span":int(span),"ratio":round(len(x)/int(band.sum()),3),
            "x":[int(x[0]),int(x[-1])],"slope":round(float(m),4),"base_tilt":slope,
            "rms":round(rms,4),"last":list(map(int,y)),"columns":list(map(int,x)),
            "stops":[round(float(np.median(g[last+j,col])),1)for j in (-2,-1,0,1,2,3,4)]}

def lower(c,k,f):
    im,X,Y,U,V,ok=grid(c,k,1,f)
    eye=c.profiles[k]["facial"]["eyes"][1]
    if len(eye.get("iris")or[])!=4:return None
    a=fit(im,X,Y,U,V,ok,eye,136)
    if a:
        a["other"]=[None if not (z:=fit(im,X,Y,U,V,ok,eye,t))else
                    [z["span"],z["slope"],z["rms"]]for t in (112,156)]
    return a

def low_mark(v,base):
    if not v or not base:return False
    return bool(v["span"]>=12 and v["ratio"]>=.8 and v["rms"]<=1. and
                v["rms"]+.6<base["rms"] and v["stops"][6]-v["stops"][0]>=85)

def run(label,create):
    c=Real(label)
    plan=Real(MASTER) if label!=MASTER else c
    keys=plan.targets[:TAGLEN]
    need(len(keys)==25 and all("hiy" in k for k in keys)and "portrait:hiy05g" in keys,"镜片主样")
    need(list(c.frames)==FR,"只接受连续采样")
    out=OUT/"lines"/label
    rows=[]
    with Native(c)as src:
        for key in c.targets:
            if key not in keys:continue
            need(len(c.profiles[key]["facial"]["eyes"])==2,"缺少一侧定位")
            frames=[]
            for f in FR:
                upper_data=upper(c,src,key,f)
                low=lower(c,key,f)
                frames.append({"t":f,"left":upper_data,"right":low})
            marks=[s['t']for s in frames if s["t"]in [52,65]and low_mark(s["right"],frames[0]["right"])]
            sparks=[s['t']for s in frames if s['t'] in SPECIAL and s['left']['strong']>=2]
            rows.append({"id":key,"number":c.targets.index(key)+1,"frames":frames,
                         "mark_left":sparks,"mark_right":marks})
        sources=src.inputs.copy()
    need(len(rows)>0,"无镜片样本")
    need(pin(c.batch,c.identity)==c.identity,"采集中途改变")
    meta={"label":label,"capture":c.identity,"basis":plan.identity["target.json"],
          "base_set":keys,"n":len(rows),"frames":FR,
          "strong_left":[v["id"] for v in rows if v["mark_left"]],
          "flat_right":[v["id"]for v in rows if v["mark_right"]],
          "dots":["屏幕x","屏幕y","原x","原y","当前亮度","同次46","原稿","前帧","后帧"],
          "left":"左上眼带。亮点须在 2px 内某方向被暗色夹住，比原稿和同批睁眼均亮至少80。可能包含随动高光。邻帧或越界无观测用 -1。",
          "right":"右瞳中央宽度约为瞳宽52%，按眼轴寻找下端。至少12个连续屏幕列，有效八成，偏离直线的均方根≤1px，且比同次原睁小0.6px以上。前后亮度有别。仅作查找，眼镜反光、接近合拢的眼缝、原有睫笔均可混入。",
          "stops":"同列下界上2行到下4行的亮度中位数。other 为112、156两种对比阈值的连续列数、斜率、残差。",
          "sources":sources,"scripts":pin(HERE,SCRIPTS)}
    meta["lines"]=save(out/"lens.jsonl","".join(encode(v)+"\n"for v in rows),create)
    print(label,save(out/"lens.receipt.json",encode(meta,True)+"\n",create),len(rows),len(meta["strong_left"]),len(meta["flat_right"]))
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("labels",nargs="+");p.add_argument("--create",action="store_true")
    a=p.parse_args()
    for n in a.labels:run(n,a.create)
