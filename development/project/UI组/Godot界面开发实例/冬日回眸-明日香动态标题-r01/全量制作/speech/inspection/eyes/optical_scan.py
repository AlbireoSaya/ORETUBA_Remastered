"""直接采样实拍交界处的动态亮点、暗针、直线、睫缝与原笔，按单眼尺度定位。"""
import numpy as np
from line_capture import Native,Real,HERE,pin,need,encode
from line_sensor import luma,track
from eye_tips import face_side
FR=list(range(46,76))
def largest(mask):
    # Longest contiguous run in each frame; a hole terminates the run.
    xx=np.arange(mask.shape[2],dtype=np.int16)
    q=xx-np.maximum.accumulate(np.where(mask,np.int16(-1),xx),axis=2)
    flat=q.reshape(len(mask),-1)
    m=flat.argmax(1)
    return flat[np.arange(len(mask)),m],m//len(xx),m%len(xx)
def pushed(v,axis,step):
    q=np.roll(v,step,axis=axis)
    if axis==2:q[:,:,slice(0,step) if step>0 else slice(step,None)]=False
    else:q[:,slice(0,step) if step>0 else slice(step,None)]=False
    return q
def optical(c,ar,k,i):
    e=c.profiles[k]["facial"]["eyes"][i];side=face_side(c,k,i)
    a,b,w,h=e["rect"];cx=a+w/2;cy=b+h/2
    states=[c.records[k][t][1]["eyes"]for t in FR]
    anchors=np.float64([r["anchors"][i]for r in states])
    scales=np.float64([r["scale"]for r in states])
    sx,sy=scales[0];W=w*sx;H=h*sy
    # Source-aligned native sampling. No bilinear resynthesis of the actual pixels.
    xx=np.arange(-int(.56*W),int(.56*W)+1)
    yy=np.arange(-int(.76*H),int(.84*H)+1)
    u=.5+xx/W;v=.5+yy[:,None]/H
    X,Y=np.broadcast_arrays(cx+xx/sx,cy+yy[:,None]/sy)
    src,ok=ar.sample(k,X,Y)
    good=ok.copy();q=[]
    px=np.floor((X[0]-cx)*scales[:,0,None]+anchors[:,0,None]).astype(int)
    py=np.floor((Y[:,0]-cy)*scales[:,1,None]+anchors[:,1,None]).astype(int)
    for j,st in enumerate(states):
        l,t,r,m=st["roi"];x=px[j]-l;y=py[j]-t
        good&=((x>=0)&(x<r))&((y>=0)&(y<m))[:,None]
        q.append(luma(c.array(st)[np.clip(y,0,m-1)[:,None],np.clip(x,0,r-1)]).astype(np.float32))
    G=np.stack(q)
    opened=G[[0,1,2,28,29]]
    open_max=np.maximum(opened.max(0),luma(src))
    open_min=np.minimum(opened.min(0),luma(src))
    shut=G[10:14]
    yU=(Y-track(e,u,"upper",b))*sy
    yL=(Y-track(e,u,"lower",b+h))*sy
    midpoint=(u>.04)&(u<.96)
    band=midpoint&good&(yU>-.1*H)&(yL<.18*H)
    upper=good&(u>.10)&(u<.85)&(yU>=2.5*sy)&(yU<.42*H)
    lower=good&midpoint&(v>.48)&(v<1.23)
    corner=good&((u<.29)|(u>.71))&(v>.18)&(v<1.2)
    outside=good&((u<.12)|(u>.88))&(v>.26)&(v<1.15)
    current=G<130
    white=G>204
    bracket=np.zeros_like(current)
    for dx,dy in ((1,0),(0,1),(1,1),(-1,1)):
        plus=np.roll(current,(dy,dx),(1,2))|np.roll(current,(2*dy,2*dx),(1,2))
        minus=np.roll(current,(-dy,-dx),(1,2))|np.roll(current,(-2*dy,-2*dx),(1,2))
        bracket|=plus&minus
    bracket[:,:2]=False;bracket[:,-2:]=False;bracket[:,:,:2]=False;bracket[:,:,-2:]=False
    before=np.concatenate((G[:1],G[:-1]));after=np.concatenate((G[1:],G[-1:]))
    hi=G-np.maximum(before,after);lo=np.minimum(before,after)-G
    reg_white=white&bracket&upper&(open_max<153)&(G-open_max>=80)&(hi>=45)
    reg_needle=(G<118)&(open_min>173)&(lo>=85)&(corner|lower)&(shut.min(0)>150)
    # Narrow dark islands on exposed skin. Suppress genuine nose, lid and donor points.
    ink=(G<117)&corner&(open_min>174)&(shut.min(0)>165)
    bridged=(G>170)
    isolated=ink.copy()
    for ax in (1,2):
        for sign in (-1,1):
            isolated&=pushed(bridged,ax,sign)|pushed(bridged,ax,2*sign)|pushed(bridged,ax,3*sign)
    # A fork requires two live, separated strands and a shared tip, rather
    # than an arbitrary light region over a naturally dark eye.
    gap=np.zeros_like(ink);branch=np.zeros_like(ink)
    for span in sorted({2,3,max(3,round(.095*H)),max(4,round(.16*H))}):
        pair=current&pushed(current,1,span+1)&pushed(white,1,max(1,span//2))&lower
        pair&=(open_min>158)|(shut.min(0)>165)
        gap|=pair
        tip=current&pushed(current,1,span+1)&pushed(current,1,max(1,span//2))
        join=np.zeros_like(tip)
        for dist in [2,4,max(5,round(W*.10))]:
            join|=pushed(tip,2,dist)|pushed(tip,2,-dist)
        branch|=pair&join
    # Strong dark-to-light edge at x or y. Both the original and the direct
    # closed drawing must lack that directional contrast at the same location.
    slot=(good&((v>.43)|(abs(u-.5)>.31))&(v<1.22))
    seams=[]
    for ax in (1,2):
        dx=np.diff(G,axis=ax,prepend=G.take([0],axis=ax))
        ref=np.max(np.abs(dx[[0,1,2,10,11,12,13,28,29]]),axis=0)
        mask=(np.abs(dx)>66)&(ref<28)&slot
        seams.append(mask if ax==1 else mask.transpose(0,2,1))
    # A new cut into pre-existing hair should retain its steep rectangular
    # edge while changing from the original dark region to skin.
    light_side=(G>198)&outside&(open_max<137)&(shut.max(0)<166)
    events=[]
    def at(j,r,x):return [int(px[j,x]),int(py[j,r])]
    def save(name,mask,threshold,base,mode="line",measure="像素",look=.55):
        if mode=="area":
            value=mask.sum((1,2))
            j=int(np.argmax(value));x0,y0=np.where(mask[j])[1],np.where(mask[j])[0]
            screen=[at(j,y0.min(),x0.min()),at(j,y0.max(),x0.max())] if len(y0) else []
        else:
            value,row,col=largest(mask);j=int(np.argmax(value))
            if value[j]:
                r=row[j];x=col[j];x0=x-value[j]+1
                screen=([at(j,x0,r),at(j,x,r)] if mode=="vertical" else [at(j,r,x0),at(j,r,x)])
            else:screen=[]
        v=int(value[j])
        if not v or v<threshold*look:return
        m=max(np.ceil(threshold*look),min(v,np.ceil(threshold)))
        frames=(np.flatnonzero(value>=m)+46).tolist()
        events.append(dict(type=name,side=side,frames=frames,screen=screen,peak=j+46,px=v,
                           unit=round(v/max(base,1),5),score=round(v/threshold,4),measure=measure,
                           series=value.astype(int).tolist()))
    area=W*H
    save("瞬时亮隙",reg_white,max(5,area*.0026),area,"area","原睁与前后均暗的夹亮像素数")
    save("单帧暗针",reg_needle,max(4,area*.0025),area,"area","邻帧和原睁闭均亮的瞬暗像素数")
    save("孤立眼角",isolated,max(5,area*.0023),area,"area","眼角四周为浅色的孤墨面积")
    save("睫线分叉",branch,max(7,.11*W),W)
    save("分离副笔",gap,max(10,.18*W),W)
    save("横直边",seams[0],max(7,.135*W),W)
    save("竖直边",seams[1],max(6,.18*H),H,"vertical")
    save("发缘变浅",light_side,max(12,.012*area),area,"area","原睁闭均暗的眼外变浅像素数")
    return {"eye":i,"side":side,"width":round(W,2),"height":round(H,2),
            "covered":round(float(good.mean()),5),"events":events}

from line_capture import OUT,digest
from wide_sequence import save as write
import argparse
def run(tag,create=False):
    c=Real(tag)
    need(list(c.frames)==FR,"30帧")
    folder=OUT/"lines"/tag
    rows=[]
    with Native(c)as ar:
        for n,k in enumerate(c.targets,1):
            sides=[optical(c,ar,k,i) for i in range(len(c.profiles[k]["facial"]["eyes"]))]
            rows.append({"label":tag,"id":k,"number":n,"eyes":sides})
        src=ar.inputs.copy()
    rec={"label":tag,"signature":c.identity,"n":len(rows),"frames":FR,"sources":src,"scripts":pin(HERE,["optical_scan.py","line_capture.py","line_sensor.py","eye_tips.py"])}
    rec["data"]=write(folder/"optical.jsonl","".join(encode(r)+"\n"for r in rows),create)
    print(tag,write(folder/"optical.receipt.json",encode(rec,True)+"\n",create))
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("labels",nargs="+");p.add_argument("--create",action="store_true")
    a=p.parse_args()
    for n in a.labels:run(n,a.create)
