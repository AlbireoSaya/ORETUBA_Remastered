"""对同列上下睫、其间皮肤和原线做联合读数。只记录实采坐标与数值。"""
from pathlib import Path
import argparse
from collections import Counter
import numpy as np
from line_capture import Real,Native,FRAMES,OUT,encode,digest,pin,need,read,active
from line_sensor import sample_frame,track,luma,tone,fl,xy
from eye_tips import face_side
from wide_sequence import save,HERE

TOOLS=["line_pairs.py","line_capture.py","line_sensor.py","inspect_pixels.py","sequence.py","eye_tips.py","audit.py","wide_sequence.py"]
def get(a,q):
    return np.take_along_axis(a,q[:,None,:],axis=1)[:,0]
def same(a1,a2,g1,g2):
    d=np.maximum(np.abs(a1-a2),np.abs(g1-g2))
    return d<26
def runs(mask,weight,hi,lo):
    n,w=mask.shape;idx=np.arange(w)
    prior=np.column_stack([np.zeros(n,bool),mask[:,:-1]])
    limit=mask&prior&(np.abs(hi-np.roll(hi,1,axis=1))<=2)&(np.abs(lo-np.roll(lo,1,axis=1))<=2)
    start=np.maximum.accumulate(np.where(limit,-1,idx),axis=1)
    ln=np.where(mask,idx-start+1,0)
    power=np.cumsum(np.where(mask,weight,0.),axis=1)
    total=power-np.take_along_axis(np.column_stack([np.zeros(n),power]),start,axis=1)
    value=np.sqrt(np.maximum(total,0)*ln)
    chosen=np.argmax(value,axis=1)
    at=np.arange(n)
    return start[at,chosen],chosen,ln[at,chosen],value[at,chosen]

def detect(c,k,i,ar,ts=None,zero=None):
    ts=list(ts or c.frames)
    eye=c.profiles[k]["facial"]["eyes"][i];rect=eye["rect"];a,b,w,h=rect
    frames=[c.records[k][t][1]["eyes"] for t in ts]
    sc=np.asarray([q["scale"] for q in frames])
    cx=np.asarray([q["anchors"][i] for q in frames])
    sx,sy=np.median(sc,axis=0)
    # Full textural detail at the current screen density, no whole-frame
    # resizing. Cover the tip of the original contour on both sloped eyes.
    nx=max(25,int(np.ceil(w*1.18*sx)));ny=max(21,int(np.ceil(h*1.73*sy)))
    xx=np.linspace(a-w*.09,a+w*1.09,nx,dtype=np.float32)
    yy=np.linspace(b-h*.18,b+1.55*h,ny,dtype=np.float32)
    x,y=np.meshgrid(xx,yy);u=(xx-a)/w
    top=track(eye,u,"upper",b);bottom=track(eye,u,"lower",b+h)
    grid=np.arange(ny)[None,:,None]
    dx,dy=float(xx[1]-xx[0]),float(yy[1]-yy[0])
    safe0=(y>top-.04*h)&(y<b+1.5*h)
    current,valid=zip(*(sample_frame(c,k,t,i,x,y,rect) for t in ts))
    L=luma(np.stack(current));ok=np.stack(valid)
    rgb,valid=ar.sample(k,x,y);source=luma(rgb)
    ok&=valid&safe0
    op=[ts.index(t) for t in (zero or [46,47,48,74,75]) if t in ts]
    opened=np.median(L[op],axis=0) if op else source
    state=np.array([q["blink"] for q in frames])
    full=np.flatnonzero(state>=.991)
    actual=np.median(L[full],axis=0) if full.size else None
    donor=None
    if c.ref[k] and k in c.lids:
        _,s,tx,ty,*_=c.lids[k]
        aux,visible=ar.sample(c.ref[k],x*s+tx,y*s+ty);donor=np.where(visible,luma(aux),255.)
    # Select the deepest local ink, then the nearest lighter interval, then
    # the upper pigment. Reject touching bands, the brow, and out-of-gamut
    # samples. Keep the actual columns of each measurement.
    dark=(L<=146)&ok
    previous=np.concatenate([L[:,:1],L[:,:-1]],axis=1)
    following=np.concatenate([L[:,1:],L[:,-1:]],axis=1)
    valley=dark&(L<=previous)&(L<following)
    low_zone=(y>=np.maximum(b+.43*h,bottom-.24*h))&(y<=b+1.48*h)
    low=np.where(valley&low_zone,grid,0).max(axis=1)
    upper_distance=max(5,round(.52*h/dy))
    # A stroke may be thick. Reject a tiny local minimum between two
    # dark pixels by requiring a well-defined bright band before it.
    step=max(1,min(3,round(.05*h/dy)))
    hi0=(grid>=low[:,None,:]-upper_distance)&(grid<low[:,None,:]-step)
    nearest=np.where(ok&hi0&(L>=156),grid,0).max(axis=1)
    hi=np.where(valley&(grid<nearest[:,None,:])&(grid>=low[:,None,:]-upper_distance-1),grid,0).max(axis=1)
    gap=np.where(ok&(grid>hi[:,None,:])&(grid<low[:,None,:]),L,0).argmax(axis=1)
    U,G,D=[get(L,j) for j in [hi,gap,low]]
    first=np.maximum(U,D)
    paired=(low>0)&(hi>0)&(gap-hi>=1)&(low-gap>=1)&(G>=161)&(G-first>=54)
    # A bright tail provides independent evidence the lower mark ends on
    # skin rather than running into a large strand of foreground hair.
    end=np.minimum(low+max(3,int(.14*h/dy)),ny-1)
    paired&=(get(L,end)>D+30)
    def marked(q):
        if q is None:return (np.zeros_like(low,dtype=bool),)*3
        t=np.minimum.reduce([q,np.roll(q,1,0),np.roll(q,-1,0)])[None]
        return get(t,hi)<148,get(t,low)<148,get(q[None],gap)>148
    su,sd,sg=marked(source);ou,od,og=marked(opened)
    du,dd,dg=marked(donor);cu,cd,cg=marked(actual)
    was=(su&sd&sg)|(ou&od&og)
    designed=du&dd&dg
    held=cu&cd&cg
    split=paired&~was&~designed
    # Distinguish the old rim below the new line from the new closed lid
    # below the old opening. Single-file and recipe identities remain separate.
    old=split&sd&od&~(du&dd)&~(cu&cd)
    lower=split&~sd&~od&(su|ou)&(cd|dd)
    diffuse=split&~old&~lower
    groups={"old_lower":old,"new_lower":lower,"unresolved":diffuse,"open_pair":paired&was,
           "closed_pair":paired&~was&designed,"at_rest":split&held&~designed,
           "extra_while_shut":paired&~designed&(state[:,None]>.93)&(donor is not None),
           "donor_open_mix":paired&((du&~dd&sd)|(dd&~du&su))}
    stats={}
    for name,mask in groups.items():
        lo,up,length,weight=runs(mask,G-first,hi,low)
        lens=length*dx*sc[:,0]
        top_value=weight*dx*sc[:,0]
        d={"width":np.rint(lens*10).astype(int).tolist(),"total":int(mask.sum()),"peak":None}
        if np.max(top_value)>0:
            p=int(np.argmax(top_value));x1,x2=int(lo[p]),int(up[p])
            mid=(x1+x2)//2;region=np.arange(x1,x2+1)
            def station(j):
                ys=[int(p0[p,j]) for p0 in [hi,gap,low]]
                def trace(q):
                    return [round(float(q[y0,j])) for y0 in ys] if q is not None else None
                anchor=cx[p]+(np.array([xx[j],yy[ys[-1]]])-[a+w*.5,b+h*.5])*sc[p]
                return {"x":fl(xx[j]),"y":[fl(yy[y0]) for y0 in ys],"screen_lower":xy(*anchor),
                    "current":trace(L[p]),"before":trace(L[p-1]) if p else None,"after":trace(L[p+1]) if p+1<len(ts) else None,
                    "native":trace(source),"open":trace(opened),"donor":trace(donor),"shut":trace(actual)}
            def describe(yy0):
                row=yy[yy0[p,region]]
                diff=(row[-1]-row[0])*sc[p,1];len0=max(dx,float(xx[x2]-xx[x1]))*sc[p,0]
                chord=np.linspace(row[0],row[-1],len(region))
                return [fl(diff/len0),fl(np.sqrt(((row-chord)**2).mean())*sc[p,1])]
            d["peak"]={"frame":ts[p],"line":c.records[k][ts[p]][0],"length":fl(lens[p]),
              "time_s":fl(c.records[k][ts[p]][1]["t"]),"closure":fl(state[p]),"width_fraction":fl(length[p]*dx/w),
              "upper_slope_rms":describe(hi),"lower_slope_rms":describe(low),
              "contrast":fl(np.median((G-first)[p,region])),
              "upper_gap_lower":[station(j) for j in (x1,mid,x2)]}
        stats[name]=d
    return {"eye":i,"side":face_side(c,k,i),"rect":rect,"spacing":xy(dx*sx,dy*sy),"samples":[nx,ny],
            "direct_open":bool(op),"direct_shut":bool(full.size),"donor_registered":donor is not None,"stats":stats}
def run(label,create):
    c=Real(label)
    dest=OUT/"lines"/label
    rows=[]
    with Native(c) as ar:
        for n,k in enumerate(c.targets,1):
            eyes=[detect(c,k,i,ar) for i in range(len(c.profiles[k]["facial"]["eyes"]))]
            rows.append({"id":k,"number":n,"frames":list(c.frames),"closure":c.ref[k],"eyes":eyes})
        inputs=ar.inputs
    need(c.identity==pin(c.batch,c.identity),"输入漂移")
    saved=save(dest/"pairs.jsonl","".join(encode(q)+"\n" for q in rows),create)
    counts=Counter(t for r in rows for t in r["eyes"][0]["stats"] if any(
        (p:=eye["stats"][t]["peak"]) and p["width_fraction"]>=.15 and p["length"]>=6 for eye in r["eyes"]))
    current={"batch":label,"items":len(rows),"threshold":{"width_fraction":.15,"length":6},
             "windows":c.n_screens,"counts":dict(counts),"input":c.identity,"sources":inputs,
             "record":saved,"width_divisor":10,"scripts":pin(HERE,TOOLS)}
    print(label,save(dest/"pairs.receipt.json",encode(current)+"\n",create),dict(counts),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("labels",nargs="+");p.add_argument("--create",action="store_true")
    a=p.parse_args()
    for tag in a.labels:run(tag,a.create)
