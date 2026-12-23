"""同眼原深笔转灰的逐相补测。记录交接是否从49或71移到相邻帧。"""
from ghost_scan import *
PERIOD=[*range(1,10),*range(17,29)]

def transitions(c,k,i,baseline):
    e,s,G,X,Y,W,H,u,v,valid,anchors,scales=grids(c,k,i)
    a,b,w,h=e["rect"];side=face_side(c,k,i)
    need(baseline["side"]==side and baseline["eye"]==i,"原眼标定")
    black=float(baseline["ink"]);skin=float(baseline["skin"]);contrast=skin-black
    scale=max(40.,contrast)
    A=(G-black)/scale
    O=np.median(A[OPEN],axis=0)
    C=np.median(A[10:14],axis=0)
    U=u[None,:];V=v[:,None];Y0=np.arange(len(v))[:,None]
    top=(track(e,u,"upper",b)-b)/h
    box=(V>=-.21)&(V<=1.30)&(U>-.09)&(U<1.09)
    coverage=float(valid[box].mean())
    box&=valid
    upper=box&(V<.74)&(V>=top-.16)&(V<top+.48)
    corner=box&((U<.27)|(U>.73))&(V>=.03)&(V<=1.18)
    outer=(U<.5 if side==0 else U>.5)
    findings={}
    def record(name,j,mask):
        width,count,l,r,t,d=span(mask)
        q={"frame":j+46,"px":width,"cols":count,"fraction":round(width/W,4)}
        if width:
            xx,yy=int(X[j,l]),int(Y[j,t])
            x2,y2=int(X[j,r]),int(Y[j,d])
            q["screen"]=[xx,yy,x2,y2]
            q["source"]=[round(float(a+.5*w+(x+.5-anchors[j,0])/scales[j,0]),2)for x in (xx,x2)]+[
             round(float(b+.5*h+(y+.5-anchors[j,1])/scales[j,1]),2)for y in (yy,y2)]
            flag=mask[t:d+1,l:r+1]
            q["active"]=int(flag.sum())
            q["levels"]=[round(float(np.median(g[t:d+1,l:r+1][flag])),2)for g in (O*scale+black,G[max(0,j-1)],G[j],G[min(29,j+1)],C*scale+black)]
        findings.setdefault(name,[]).append(q)
    # The two light/dark changes must occur in the same x positions with
    # a measurable separation. Retain faded arcs even without a visible gap.
    for j in PERIOD:
        next_j=j+1 if j<10 else j-1
        g=A[j];adj=A[next_j]
        fade=upper&(O<.35)&(g>.23)&(g<.78)&(adj>.61)&(g-O>.20)&(adj-g>.13)
        low=upper&(O>.58)&(g<.79)&(g>.10)&(adj<.46)&(O-g>.16)&(g-adj>.08)
        y0=np.where(fade,Y0,len(v)+1).min(0);y1=np.where(low,Y0,-1).max(0)
        ok=(y1-y0>=max(2,.052*H))&(y1-y0<.48*H)
        record("fade",j,fade);record("dual",j,(fade|low)&ok)
        # Delayed motion may remain grey for more than one sample.
        # Use the next two inward samples for a second, separately typed reading.
        jj=min(j+2,10)if j<10 else max(j-2,16)
        adj2=A[jj]
        oldedge=upper&(O<.35)&(g>.23)&(g<.78)&(adj2>.61)&(g-O>.20)&(adj2-g>.13)
        newedge=upper&(O>.58)&(g<.79)&(g>.10)&(adj2<.46)&(O-g>.16)&(g-adj2>.08)
        top0=np.where(oldedge,Y0,len(v)+1).min(0);bot1=np.where(newedge,Y0,-1).max(0)
        pair=(bot1-top0>=max(2,.052*H))&(bot1-top0<.48*H)
        record("linger",j,(oldedge|newedge)&pair)
        if j in (4,5,6,7,18,19,20,21,22,23):
            # Bright break by a new terminal. A closing eyelid or fringe can cover
            # the same local pixels. This is a locator, not a stroke identity.
            edge=corner&(V>.2)&(g>.87)&(g-C>.28)
            under=np.zeros_like(valid)
            for dz in range(1,max(3,round(H*.108))):under[:-dz]|=g[dz:]<.35
            record("slit",j,edge&outer&under)
            # Test a short bright separation between two dark parts of the
            # terminal. The split persists in some originals, so measure a gain.
            rise=edge&outer&(g>.73)
            above_tip=np.zeros_like(valid)
            for dz in range(1,max(3,round(H*.16))):above_tip[dz:]|=g[:-dz]<.48
            record("fork",j,rise&under&above_tip&(O-g<.10))
    for name in ("fade","dual","slit"):
        seen={q["frame"]:q for q in findings[name]}
        need(all(seen[q["frame"]]==q for q in baseline["signals"][name]),"与定位器主口径不符 "+k)
    peak={}
    for branch,group in (("closing",range(47,56)),("opening",range(63,75))):
        for name in ("fade","dual","linger","slit","fork"):
            candidates=[q for q in findings[name]if q["frame"]in group]
            best=max(candidates,key=lambda q:(q["px"],q["cols"],q.get("active",0)))
            peak.setdefault(branch,{})[name]=[best["px"],[q["frame"]for q in candidates if best["px"] and q["px"]==best["px"]]]
    return {"eye":i,"side":side,"valid":baseline["valid"],"peak":peak,"signals":findings}

def run(tag,create):
    need(tag in LABELS or re.fullmatch(r"blinkwide\d{2}[a-z]?",tag),"指定自然眨眼批号")
    c=Course(tag)if tag in LABELS else Real(tag)
    d=OUTDIR/tag
    m=read(d/"receipt.json")
    need(m["capture"]==c.identity and m["sha"]==digest(d/"readings.jsonl")and pin(HERE,m["scripts"])==m["scripts"],"采集变动")
    rows=[];t=time.perf_counter()
    for k,entry in zip(c.targets,records(d/"readings.jsonl"),strict=True):
        need(k==entry["id"],"图号")
        eyes=[transitions(c,k,j,e)for j,e in enumerate(entry["eyes"])]
        rows.append({"id":k,"number":entry["number"],"label":tag,"eyes":eyes})
    need(pin(c.batch,c.identity)==c.identity,"原采变动")
    out={"prior":digest(d/"receipt.json"),"script":digest(HERE/"ghost_transition.py"),"n":len(rows),
        "frames":[x+46 for x in PERIOD],"corners":[50,51,52,53,64,65,66,67,68,69],
        "definition":"fade及dual沿用主测，向闭合方向取邻一帧。linger 另取内两帧，临界后止于闭合段。slit及fork只量外角同位亮缝和上下墨色分离，无法归属具体笔画。peak 按最大跨度列各侧帧号。"}
    out["data"]=save(d/"transitions.jsonl","".join(encode(r)+"\n"for r in rows),create)
    print(tag,save(d/"transitions.receipt.json",encode(out,True)+"\n",create),round(time.perf_counter()-t,2),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("labels",nargs="+");p.add_argument("--create",action="store_true")
    a=p.parse_args()
    for tag in a.labels:run(tag,a.create)
