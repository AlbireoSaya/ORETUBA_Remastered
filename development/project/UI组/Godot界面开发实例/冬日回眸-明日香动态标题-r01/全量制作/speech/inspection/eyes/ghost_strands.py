"""侧眉、发束与眼角补测。仅量同一实拍的同位前后变化，保留不明笔触。"""
from ghost_scan import *
from line_sensor import track

def track_extra(c,k,i,earlier):
    e,s,G,X,Y,W,H,u,v,good,centers,scales=grids(c,k,i)
    # Extend above the fitted eye for actual forelock and oblique brow ends.
    a,b,w,h=e["rect"];bs=e.get("brow",[])
    span_height=(b-bs[1])/h if len(bs)==4 else .4
    start=max(.25,min(1.85,span_height+.12))
    sx,sy=scales[0]
    u=np.arange(-int(.79*W),int(.79*W)+1)/W+.5
    v=np.arange(-int((.5+start)*H),int(.38*H)+1)/H+.5
    X=np.floor(centers[:,0,None]+(u-.5)*w*scales[:,0,None]).astype(int)
    Y=np.floor(centers[:,1,None]+(v-.5)*h*scales[:,1,None]).astype(int)
    T0=(0,1,2,4,5,6,10,18,19,21,22,23,28,29)
    sm={};good=np.ones((len(v),len(u)),bool)
    ink=earlier["ink"];scale=max(40.,earlier["skin"]-ink)
    for j in T0:
        entry=s[j]
        l,t,r,d=entry["roi"];x=X[j]-l;y=Y[j]-t
        good&=((x>=0)&(x<r))&((y>=0)&(y<d))[:,None]
        rgb=c.array(entry)[np.clip(y,0,d-1)[:,None],np.clip(x,0,r-1)]
        sm[j]=((rgb[...,1].astype(np.float32)*2+rgb[...,2])/3-ink)/scale
    old=np.median([sm[j]for j in OPEN],0)
    high=np.maximum.reduce([sm[j]for j in OPEN])
    low=np.minimum.reduce([sm[j]for j in OPEN])
    U=u[None,:];V=v[:,None]
    zone=(U>-.24)&(U<1.24)&(V<.02)&(V>-.48)
    droop=np.minimum.reduce([sm[j]for j in (6,10,19)])
    # Locked to the upper lash or higher. Exclude the moving pupil interior.
    outline=(track(e,u,"upper",b)-b)/h
    chair=good&(V<np.minimum(.21,outline+.035))&(V>-.50)
    exterior=U>.69 if earlier["side"]else U<.31
    signals={}
    def mark(j,kind,flag):
        width,n,l,r,t,z=span(flag)
        row={"frame":j+46,"px":width,"cols":n,"fraction":round(width/W,4)}
        if n:
            part=flag[t:z+1,l:r+1];x0,x1=X[j,l],X[j,r];y0,y1=Y[j,t],Y[j,z]
            row["screen"]=[int(v)for v in (x0,y0,x1,y1)]
            row["points"]=int(part.sum())
            row["levels"]=[round(float(np.median(im[t:z+1,l:r+1][part])*scale+ink),1)for im in [old,sm[j],droop]]
            row["source"]=[round(float(a+w*.5+(px+.5-centers[j,0])/scales[j,0]),2)for px in (x0,x1)]+[
                           round(float(b+h*.5+(py+.5-centers[j,1])/scales[j,1]),2)for py in (y0,y1)]
        signals.setdefault(kind,[]).append(row)
    # A missing oblique line can straddle the upper limit of the eye.
    erased=good&zone&(droop>.64)&(droop-old>.34)&(old<.54)&(droop-high>.13)
    for j in (6,10,19):
        mark(j,"outer_brow",erased&exterior)
        mark(j,"inner_brow",erased&~exterior)
    # Run a row-level test. A wide horizontal step must be locally supported.
    edge=chair&(U>-.10)&(U<1.10)&(V>-.31)
    for j in (4,5,6,10,18,19,21,22,23):
        g=sm[j]
        pale=(g>.67)&(old<.57)&(g-old>.30)
        step=(g-above(g,1,2.)>.20)&(above(old,1,2.)<.64)
        speck=(g<.44)&(old>.68)&(old-g>.27)
        rem=step&edge&pale
        sums=np.zeros_like(rem)
        for dy in (-1,0,1):
            sums|=np.roll(rem,dy,axis=0)
        # The output row is a narrow, at most three-pixel-high locus.
        idx=np.argmax(sums.sum(1))
        chosen=np.zeros_like(rem)
        chosen[max(0,idx-1):idx+2]=rem[max(0,idx-1):idx+2]
        mark(j,"hair_flat",chosen)
        mark(j,"upper_point",speck&edge)
    return {"side":earlier["side"],"eye":i,"covered":round(float(good[zone].mean()),5)if zone.any()else 0.,
            "origin":bool(len(bs)==4),"signals":signals}
def extra(tag,create):
    need(tag in LABELS or re.fullmatch(r"blinkwide\d{2}[a-z]?",tag),"指定自然眨眼批号")
    c=Course(tag)if tag in LABELS else Real(tag);d=OUTDIR/tag
    m=read(d/"receipt.json")
    need(m["capture"]==c.identity and m["sha"]==digest(d/"readings.jsonl")and pin(HERE,m["scripts"])==m["scripts"],"采集变动")
    rows=[]
    for k,entry in zip(c.targets,records(d/"readings.jsonl"),strict=True):
        need(k==entry["id"],"图号")
        eyes=[track_extra(c,k,j,e)for j,e in enumerate(entry["eyes"])]
        rows.append({"id":k,"number":entry["number"],"label":tag,"eyes":eyes})
    out={"prior":digest(d/"receipt.json"),"script":digest(HERE/"ghost_strands.py"),"n":len(rows),
         "definition":"眉梢为52/56/65三相同位持续变化。眉毛、发影与原眼折可能重叠。头发横切沿三像素高相邻行的突变跟踪，原图语义须由画面确认。"}
    out["data"]=save(d/"strands.jsonl","".join(encode(r)+"\n"for r in rows),create)
    print(tag,save(d/"strands.receipt.json",encode(out,True)+"\n",create),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("labels",nargs="+");p.add_argument("--create",action="store_true")
    a=p.parse_args()
    for tag in a.labels:extra(tag,a.create)
