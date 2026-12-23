"""单列原图高度保持不变，以同次实际闭睫延展下部搜索，分画面内外眼角追踪。"""
import argparse
import json
from pathlib import Path
import numpy as np
from motion_edges import FRAMES, connected, f, median_column, TOOLS
from line_capture import Real, Native, HERE, OUT, encode, read, digest, need
from line_sensor import track
from wide_sequence import pin, save

def reach(c,ar,k,i,primary):
    profile=c.profiles[k]["facial"]["eyes"][i]
    a,b,w,h=profile["rect"]
    cx,cy=a+w*.5,b+h*.5
    states=[c.records[k][t][1]["eyes"] for t in FRAMES]
    scale=np.float64([v["scale"] for v in states])
    centers=np.float64([v["anchors"][i] for v in states])
    sx,sy=scale[0]
    # Use one actual screen pixel per step. Reference grid and denominator
    # remain those of motion_edges. The extended field is for search only.
    xstart=np.floor(centers[0,0]-.45*w*sx)
    ystart=np.floor(centers[0,1]-.68*h*sy)
    x=cx+(np.arange(xstart,centers[0,0]+.45*w*sx)+.5-centers[0,0])/sx
    y=cy+(np.arange(ystart,centers[0,1]+1.02*h*sy+2)+.5-centers[0,1])/sy
    X,Y=np.meshgrid(x,y)
    u=(x-a)/w
    top=track(profile,u,"upper",b)
    bot=track(profile,u,"lower",b+h)
    origin,valid=ar.sample(k,X,Y)
    threshold=primary["ref_threshold"]
    def pigment(q):
        return ((2.*q[...,1]+q[...,2])/3.<threshold)&(q[...,0]<min(220.,threshold+34.))
    upper=(Y-top)*sy>=-2.
    old=upper&((Y-bot)*sy<=max(3,.15*h*sy))&valid
    ref=connected((pigment(origin)&old)[None])[0]
    valid_cols=ref.any(0)
    lo=ref.argmax(0);hi=len(y)-1-ref[::-1].argmax(0)
    height=np.maximum(hi-lo+1,1)
    body=valid_cols&(height>=np.maximum(5,.38*(bot-top)*sy))&(top<bot)&(abs(u-.5)<.41)
    span=primary.get("column_range")
    center=body&(x>=span[0]-.003)&(x<=span[1]+.003) if span else body
    iris=profile.get("iris",[])
    if primary["mode"]=="iris" and len(iris)==4 and iris[2]>0:
        center=body&(np.abs(x-iris[0])<=.4*iris[2])
    elif primary["mode"]=="center":center=body&(abs(u-.5)<=.21)
    # Any ambiguity in the original support is recorded rather than
    # silently equating the wider field with the earlier narrow search.
    equivalent=int(center.sum())==primary["support"] and median_column(height[center])==primary["original_height"]
    px=np.floor((x-cx)*scale[:,0,None]+centers[:,0,None]).astype(int)
    py=np.floor((y-cy)*scale[:,1,None]+centers[:,1,None]).astype(int)
    frames=[]
    available=[]
    for j,st in enumerate(states):
        l,t,ww,hh=st["roi"]
        xx=px[j]-l;yy=py[j]-t
        frames.append(c.array(st)[np.clip(yy,0,hh-1)[:,None],np.clip(xx,0,ww-1)[None,:]])
        available.append(((yy>=0)&(yy<hh))[:,None]&((xx>=0)&(xx<ww))[None,:])
    rgb=np.stack(frames).astype(np.float32)
    support=np.stack(available)&valid&upper
    dark=connected(pigment(rgb)&support)
    # Use the shared stroke in four genuinely closed samples (#56–59).
    # Find a broad dark band near the lid, then independently follow
    # the actual local slope in each column, never fill a missing frame.
    ink=dark[10:14].sum(0)>=3
    thick=max(2,.081*h*sy)
    hpx=h*sy
    z=np.arange(len(y))[:,None]
    live=(dark.sum(0)<25)
    share=np.mean((2*rgb[10:14,:,:,1]+rgb[10:14,:,:,2])/3.,axis=0)
    weight=np.clip(1.-share/max(threshold,1.),0,1)*ink*(.67+.33*live)
    weight*=np.clip(1.-.37*np.abs((Y-b)/h-.69),.37,1.)*((Y-b)/h>.095)
    central=body&(abs(u-.5)<.31)
    signal=np.convolve(weight[:,central].sum(1),np.ones(2*int(thick*.5)+1),mode="same")
    chosen=int(np.argmax(signal))
    spread=max(4.,.295*hpx)
    nearby=weight*(abs(z-chosen)<spread)
    mass=nearby.sum(0)
    centroid=(nearby*z).sum(0)/np.maximum(1.e-7,mass)
    fit=np.full(len(x),float(chosen))
    of=body&(mass>.15)
    if of.sum()>=5:
        base=np.column_stack((np.ones_like(u),u-.5,(u-.5)**2))
        for _ in range(3):
            bias=np.minimum(1.,thick/np.maximum(1.,abs(centroid-fit)))
            wt=(bias*np.sqrt(mass)*of)[:,None]
            curve=np.linalg.lstsq(wt*base,(wt[:,0]*centroid),rcond=None)[0]
            fit=np.clip(base@curve,chosen-spread,chosen+spread)
    local=np.where((mass>.1)&(abs(centroid-fit)<thick*1.7),centroid,fit)
    # No extra search outside the observed closed stroke. The initial
    # original window, threshold and source height do not grow with it.
    inside=old|(abs(z-local)<=max(3,1.78*thick))
    stationary=(~live)&(abs(z-local)>max(3,.143*hpx))
    visible=connected(dark&inside&~stationary)
    ok=visible.any(1)
    upper_index=visible.argmax(1)
    lower_index=len(y)-1-visible[:,::-1].argmax(1)
    yp=(py+.5-centers[:,1,None])/scale[:,1,None]*sy
    positions=np.stack([yp[np.arange(len(FRAMES))[:,None],idx] for idx in (upper_index,lower_index)])
    left=body&(u>=.115)&(u<=.36)
    right=body&(u>=.64)&(u<=.885)
    side=primary["side"]
    # Image-left eye has the outer corner at lower x.
    regions={"center":center,"outer":(right if side==1 else left),"inner":(left if side==1 else right)}
    traces={}
    for nm,cols in regions.items():
        n=int(cols.sum())
        limit=max(3,int(np.ceil(.50*n)))
        common=cols&ok[:-1]&ok[1:]
        size=common.sum(1)
        shifts=np.diff(positions,axis=1)
        ratios=shifts/height
        seq=[]
        for j in range(29):
            at=common[j]
            if size[j]<limit:
                seq.append(None)
                continue
            seq.append([int(size[j]),*[f(p) for p in np.median(shifts[:,j,at],axis=1)],
                        *[f(p) for p in np.median(ratios[:,j,at],axis=1)]])
        marked=[]
        for j,step in enumerate(seq):
            if step is None:continue
            for idx,name in enumerate(("upper","lower")):
                ratio=step[idx+3];pixels=step[idx+1]
                if abs(ratio)<.13 or abs(pixels)<2:continue
                before=seq[j-1] if j>0 else None
                after=seq[j+1] if j<28 else None
                preceding=before[idx+3] if before is not None else None
                following=after[idx+3] if after is not None else None
                prior=[abs(v) for v in (preceding,following) if v is not None]
                reversal=any(v is not None and v*np.sign(ratio)<-.105 for v in (preceding,following))
                abrupt=bool(len(prior)==2 and abs(ratio)>=.22 and abs(ratio)-max(prior)>=.13)
                if not (reversal or abrupt or abs(ratio)>=.34):continue
                at=common[j]
                index=np.flatnonzero(at)[np.argmin(abs(ratios[idx,j,at]-ratio))]
                same_dir=float(np.mean(ratios[idx,j,at]*np.sign(ratio)>=.105))
                edge=(upper_index if idx==0 else lower_index)
                where=[[int(px[t,index]),int(py[t,edge[t,index]])] for t in [j,j+1]]
                marked.append({"from":j+46,"to":j+47,"edge":name,"step":ratio,"px":pixels,
                    "sign_share":f(same_dir),"reverse":bool(reversal),"isolated":abrupt,"screen":where})
        traces[nm]={"columns":n,"measured":int((size>=limit).sum()),"height":median_column(height[cols]),
                    "steps":seq,"focus":marked}
    return {"eye":i,"side":side,"source_height_matches":equivalent,"closed_fit_support":int(of.sum()),
            "closed_fit_source_y":f(float(y[chosen])) if signal[chosen]>0 else None,"traces":traces}
def run(tag,create):
    c=Real(tag)
    folder=OUT/"lines"/tag
    meta=read(folder/"edges.receipt.json")
    need(meta["actual"]==c.identity and meta["frames"]==FRAMES and meta["scripts"]==pin(HERE,TOOLS) and
         meta["outputs"]==pin(folder,meta["outputs"]),"上轮实采或算法不同")
    rows=[]
    with (folder/"motion_edges.jsonl").open(encoding="utf8") as infile, Native(c) as ar:
        for n,(key,line) in enumerate(zip(c.targets,infile,strict=True),1):
            base=json.loads(line)
            need(base["id"]==key and base["number"]==n,"逐行错位")
            eyes=[reach(c,ar,key,q["eye"],q) for q in base["eyes"]]
            rows.append({"id":key,"number":n,"label":tag,"eyes":eyes})
        source=ar.inputs
    need(c.identity==pin(c.batch,c.identity) and source==meta["inputs"],"输入漂移")
    result=save(folder/"edge_bands.jsonl","".join(encode(row)+"\n" for row in rows),create)
    series=[(row["id"],z) for row in rows for z in row["eyes"]]
    weak=[[k,v["eye"],r,q["measured"]] for k,v in series for r,q in v["traces"].items() if q["measured"]!=29]
    mismatch=[[k,v["eye"]] for k,v in series if not v["source_height_matches"]]
    summary={key:sum(q["traces"][key]["measured"] for _,q in series) for key in ("center","inner","outer")}
    cover={"label":tag,"items":len(rows),"eyes":len(series),"opportunities_per_band":len(series)*29,
           "observed":summary,"weak":weak,"source_discrepancy":mismatch,"basis":digest(folder/"edges.receipt.json"),
           "record":result,"script":digest(Path(__file__)),"frames":FRAMES,
           "step_fields":["共同列","上缘像素","下缘像素","上缘占原墨高","下缘占原墨高"],
           "scope":"第零段46到47，逐列相邻帧共用分母。空位不补值。中心和内外侧分别统计，可重叠。"}
    print(tag,save(folder/"bands.receipt.json",encode(cover,True)+"\n",create),summary,len(weak),len(mismatch),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("labels",nargs="+");p.add_argument("--create",action="store_true")
    a=p.parse_args()
    for t in a.labels:run(t,a.create)
