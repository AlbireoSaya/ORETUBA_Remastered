"""在实际眼窗追眼下肤色切口。区分亮度台阶、红晕截线和原有线稿。"""
import argparse
from pathlib import Path
import numpy as np
from line_capture import Real, Native, HERE, OUT, R, read, digest, pin, need, encode
from line_sensor import track, sample_frame, luma
from motion_edges import FRAMES
from wide_sequence import save
from eye_tips import face_side

def skin(rgb):
    a,b,c=rgb[...,0],rgb[...,1],rgb[...,2]
    return (a>204)&(b>=134)&(c>=113)&(a>=b-4)&(b>=c-23)&(a-c>=3)&(a-c<127)
def signals(rgb,y,x,bottom,height,sx,sy):
    value=luma(rgb)
    red=rgb[...,0]-rgb[...,1]
    # A two-pixel separation at display scale, widened only on large portraits.
    jump=max(1,min(3,int(round(.019*height*sy))))
    va,vb=value[...,:-jump*2,:],value[...,jump*2:,:]
    ra,rb=red[...,:-jump*2,:],red[...,jump*2:,:]
    valid=skin(rgb)
    surface=valid[...,:-jump*2,:]&valid[...,jump*2:,:]&valid[...,jump:-jump,:]
    here=(y[jump:-jump]-bottom)*sy
    under=(here>=max(2,sy*height*.036))&(here<=.58*sy*height+3)
    return vb-va,rb-ra,surface&under,jump
def longline(score,slopes):
    # Follow both the screen horizontal and the initial slant. Find
    # connected length and contrast at every plausible height separately.
    nf,nh,nw=score.shape
    xx=np.arange(nw)
    yy=np.arange(nh)[:,None]
    best=np.zeros(nf)
    output=[None]*nf
    for slope in slopes:
        dy=np.round((xx-(nw-1)*.5)*slope).astype(int)
        y=yy+dy
        val=np.where((y>=0)&(y<nh),score[:,y.clip(0,nh-1),xx],0)
        valid=val>0
        previous=np.maximum.accumulate(np.where(valid,-1,xx),axis=2)
        length=(xx-previous)*valid
        cs=np.cumsum(val,axis=2)
        before=np.take_along_axis(np.pad(cs,((0,0),(0,0),(1,0))),previous+1,axis=2)
        strength=np.sqrt(np.maximum(0,cs-before)*length)
        for t,(row,end) in enumerate(zip(*np.unravel_index(strength.reshape(nf,-1).argmax(1),(nh,nw)))):
            v=strength[t,row,end]
            if v<=best[t]:continue
            best[t]=v;start=previous[t,row,end]+1
            output[t]=(int(start),int(end),y[row,start:end+1],slope)
    return best,output
def side(c,ar,key,i):
    prof=c.profiles[key]["facial"]["eyes"][i]
    rect=prof["rect"];a,b,w,h=rect
    states=[c.records[key][t][1]["eyes"] for t in FRAMES]
    sx,sy=np.median([v["scale"] for v in states],axis=0)
    x=np.linspace(a-.115*w,a+1.115*w,max(16,round(w*1.23*sx)+1))
    y=np.linspace(b+.44*h,b+1.63*h,max(16,round(h*1.19*sy)+1))
    X,Y=np.meshgrid(x,y)
    xx=(x-a)/w
    lower=track(prof,xx,"lower",b+h)
    raw,ok=ar.sample(key,X,Y)
    rgb,live=zip(*(sample_frame(c,key,t,i,X,Y,rect)for t in FRAMES))
    rgb=np.float32(rgb);live=np.stack(live)
    base=np.median(rgb[[0,1,2,28,29]],axis=0)
    # Only paired skin pixels are compared. Existing dark eyelashes,
    # sclera and distinct hair remain a separate kind of evidence.
    v,cx,vm,j=signals(rgb,Y,X,lower,h,sx,sy)
    a0,c0,rm,_=signals(raw,Y,X,lower,h,sx,sy)
    a1,c1,bm,_=signals(base,Y,X,lower,h,sx,sy)
    safe=live&ok&live[0]&live[-1]
    gate=vm&bm&rm&safe[:,:-2*j]&safe[:,j:-j]&safe[:,2*j:]
    active=np.asarray([st["blink"]>.0 for st in states])
    gate&=active[:,None,None]
    for yy in range(1,2*j):
        gate&=skin(rgb[:,yy:yy+v.shape[1]])&skin(raw[yy:yy+v.shape[1]])&skin(base[yy:yy+v.shape[1]])
    # Exclude a lash or eyebrow just above the test interval. The full
    # dark-edge record in trace_lines remains available for those areas.
    guard=max(3,int(round(h*sy*.059)))
    fullskin=(skin(rgb)&skin(base)&skin(raw)&safe)
    bad=np.pad(np.cumsum(~fullskin,axis=1,dtype=np.int16),((0,0),(1,0),(0,0)))
    idx=np.arange(v.shape[1])
    open_patch=bad[:,idx+2*j+1]==bad[:,np.maximum(0,idx-guard)]
    original=np.array([0,1,2,28,29])
    def near(values):
        return np.maximum.reduce((values,np.pad(values[:-1],((1,0),(0,0))),np.pad(values[1:],((0,1),(0,0)))))
    now0=near(np.maximum(np.abs(a0),np.abs(v[original]).max(0)))
    now1=near(np.maximum(np.abs(c0),np.abs(cx[original]).max(0)))
    dy=np.abs(v)-now0
    dc=np.abs(cx)-now1
    difference=np.max(np.abs(rgb-base),axis=-1)
    evidence=np.maximum(dy,dc)
    weight=np.where(gate&(evidence>=5)&(np.maximum(difference[:,:-2*j],difference[:,2*j:])>=7),evidence,0)
    slopes=[0.,-.15,.15]
    tilt=float(prof.get("tilt") or 0)*sy/sx
    if abs(tilt)>.20:slopes.append(min(.50,max(-.5,tilt)))
    _,full_traces=longline(weight,slopes)
    lengths_full=[0 if z is None else z[1]-z[0]+1 for z in full_traces]
    strength,traces=longline(np.where(open_patch,weight,0),slopes)
    length=[];ranked=[]
    for t,z in enumerate(traces):
        if z is None:
            length.append(0);continue
        start,end,line,slope=z
        width=end-start+1
        length.append(width)
        columns=np.arange(start,end+1)
        sx0,sy0=states[t]["scale"]
        ax,ay=states[t]["anchors"][i]
        def loc(offset):
            u=columns[offset];q=line[offset];k=q+j
            return {"source":[round(float(x[u]),2),round(float(y[k]),2)],
               "screen":[round(float(ax+(x[u]-a-.5*w)*sx0),2),round(float(ay+(y[k]-b-.5*h)*sy0),2)],
               "light":[round(float(z),2)for z in (v[t,q,u],a0[q,u],a1[q,u])],
               "red":[round(float(z),2)for z in (cx[t,q,u],c0[q,u],c1[q,u])]}
        sampled=weight[t,line,columns]
        ranked.append({"frame":FRAMES[t],"width":width,"strength":round(float(strength[t]),2),"slope":round(slope,3),
                 "median_change":round(float(np.median(sampled)),2),"position":[loc(0),loc(width//2),loc(-1)]})
    ranked.sort(key=lambda z:-z["strength"])
    return {"eye":i,"side":face_side(c,key,i),"source_box":rect,"sample_separation":2*j,"clear_above":guard,"width_px_approx":length,
            "max_span":max(length),"including_lash_edge":lengths_full,"original_open_mask_support":int(np.count_nonzero(bm&rm)),
            "peak":ranked[0] if ranked else None,"next":ranked[1:3]}
def run(tag,create):
    c=Real(tag)
    need(list(c.frames)==FRAMES,"需要相邻30帧")
    rows=[]
    with Native(c) as a:
        for n,key in enumerate(c.targets,1):
            eyes=[side(c,a,key,i) for i in range(len(c.profiles[key]["facial"]["eyes"]))]
            rows.append({"id":key,"number":n,"label":tag,"eyes":eyes})
        sources=a.inputs
    need(c.identity==pin(c.batch,c.identity),"实机来源变更")
    path=OUT/"lines"/tag
    store=save(path/"skin.jsonl","".join(encode(v)+"\n"for v in rows),create)
    report={"label":tag,"items":len(rows),"eyes":sum(len(v["eyes"])for v in rows),"frames":FRAMES,
            "inputs":c.identity,"sources":sources,"record":store,"script":digest(Path(__file__)),
            "dependencies":pin(HERE,["line_capture.py","line_sensor.py","motion_edges.py","wide_sequence.py","eye_tips.py"]),
            "scope":"同一区域两端须均为原稿、同次睁眼和本时相肤色。纵向对照实际亮度与红减绿通道差。仅作切口线索。较淡渐变、剪裁区和镜梁不在此判据内。"}
    print(tag,save(path/"skin.receipt.json",encode(report,True)+"\n",create),sum(any(z["max_span"]>=9 for z in v["eyes"])for v in rows))
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("tags",nargs="+");p.add_argument("--create",action="store_true")
    a=p.parse_args()
    for t in a.tags:run(t,a.create)
