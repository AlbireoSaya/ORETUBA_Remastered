"""HIY05/06 画右眼底的原图 x455–483 区间。按屏幕列测弯曲、台阶和边外衔接。"""
import argparse
import numpy as np
from line_capture import Real,Native,OUT,HERE,pin,digest,need,encode,read
from line_sensor import luma
from lens_audit import grid,FR
from wide_sequence import save

def fl(v):return round(float(v),4)

def fit(x,y):
    # y grows down the screen. Positive sag means the center is below
    # the chord. No polynomial is evaluated into a gap or used for display.
    u=(x-x.mean())/(.5*(x.max()-x.min()))
    line=np.polyfit(u,y,1)
    q=np.polyfit(u,y,2)
    err=[fl(np.sqrt(np.mean((y-np.polyval(z,u))**2)))for z in (line,q)]
    return {"sag":fl(-q[0]),"slope":fl(line[0]/(.5*(x.max()-x.min()))),
            "linear_rms":err[0],"curve_rms":err[1],
            "span_delta":fl(np.ptp(y)),"max_step":fl(np.max(np.abs(np.diff(y))))}

def sample(im,X,Y,U,V,ok,e,threshold):
    ix,iy,rx,ry=e["iris"]
    edge=iy+(U[0]-ix)*e["tilt"]
    band=(V>=edge-.45*ry)&(V<=edge+.86*ry)&ok
    g=luma(im)
    ink=(g<threshold)&band
    p=(U[0]>=455)&(U[0]<484)
    cols=np.flatnonzero(p)
    if len(cols)<12:return None
    y0=np.where(ink,np.arange(len(Y))[:,None],-1).max(0)
    # Record the immediately adjoining regions too. This is necessary
    # e.g. when x484 crosses the iris into the outer sclera.
    nearby=np.flatnonzero((U[0]>=447)&(U[0]<492))
    rows=y0[nearby]
    skirt=[[int(X[0,j]),fl(U[0,j]),int(Y[r,j]) if r>=0 else None]for j,r in zip(nearby,rows)]
    hits=cols[y0[cols]>=0]
    if not len(hits):return None
    active=max(np.split(hits,np.flatnonzero(np.diff(hits)>1)+1),key=len)
    out={"near":skirt,"expected":len(cols),"n":len(active),
         "screen":[int(X[0,active[0]]),int(X[0,active[-1]])]}
    if len(active)<max(10,.75*len(cols)):return out
    xs=X[0,active]
    last=y0[active]
    ys=Y[last,active]
    out["raw"]=fit(xs,ys)
    # The subpixel value is a scalar estimate of the threshold crossing,
    # computed only between actual adjacent dark and light samples.
    a=g[last,active]
    b=g[last+1,active]
    ok2=(b>=threshold)&(a<threshold)&ok[last+1,active]
    out["crossed"]=int(ok2.sum())
    if ok2.all():
        out["fractional"]=fit(xs,ys+(threshold-a)/(b-a))
    out["contrast"]=fl(np.median(b-a))
    return out

def run(label,create):
    d=OUT/"lines"/label
    c=Real(label)
    core=read(d/"lens.receipt.json")
    need(c.identity==core["capture"] and digest(d/"lens.jsonl")==core["lines"],"镜片批次不符")
    records=[]
    with Native(c) as ar:
        for k in c.targets:
            if k not in core["base_set"]:continue
            e=c.profiles[k]["facial"]["eyes"][1]
            # The interval refers to this scale of the two matching full poses.
            if not k.startswith(("portrait:hiy05","portrait:hiy06")):continue
            if not (460<=e["iris"][0]<474 and 225<=e["iris"][1]<229):continue
            data=[]
            for f in FR:
                args=grid(c,k,1,f)
                z=sample(*args,e,136)
                if z:
                    z["t"]=f
                    if f in (46,50,51,52,53,64,65,66,67,68):
                        extra={}
                        for v in (112,156):
                            alt=sample(*args,e,v)
                            if alt:
                                extra[str(v)]={i:alt.get(i) for i in ("n","raw","fractional")}
                        z["other"]=extra
                    data.append(z)
            xx,yy=np.meshgrid(np.arange(438.,501.),np.arange(183.,266.))
            colors,eligible=ar.sample(k,xx,yy)
            native=sample(colors,xx,yy,xx,yy,eligible,e,136)
            records.append({"id":k,"number":c.targets.index(k)+1,"native":native,"observations":data})
        sources=ar.inputs.copy()
    need(len(records)>0,"缺同尺寸样本")
    meta={"label":label,"basis":digest(d/"lens.receipt.json"),"identities":sources,
          "scripts":pin(HERE,["lens_curve.py","lens_audit.py","line_capture.py","line_sensor.py"]),
          "columns":[455,483],"n":len(records),
          "note":"只看同画幅的原 x455–483 列。sag 是拟合曲线相对弦的下弧量，向下为正，单位为实际屏幕像素，native 列以原件像素为单位。实际墨带重叠、虹膜、反光、眼镜以及外眼角出界会影响量测，不能靠弯曲量决定是否是真实睫笔。near 的三个值依次为屏幕列、原稿列、最后一笔屏幕纵坐标。"}
    meta["output"]=save(d/"lens.curve.jsonl","".join(encode(z)+"\n" for z in records),create)
    print(label,save(d/"lens.curve.receipt.json",encode(meta,True)+"\n",create),len(records))

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("labels",nargs="+");p.add_argument("--create",action="store_true")
    a=p.parse_args()
    for n in a.labels:run(n,a.create)
