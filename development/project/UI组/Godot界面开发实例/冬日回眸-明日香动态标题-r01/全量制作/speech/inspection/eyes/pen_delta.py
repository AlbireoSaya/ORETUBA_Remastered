"""同姿自然眼窗原笔对齐数测。仅处理本次实际改动，不含颊光。"""
from vertical_probe import *
from ghost_cohorts import stream
from collections import Counter,defaultdict
from motion_edges import probe
from eye_tips import face_side
from line_capture import Native
F=(50,51,67,68)
ROOT64=STORE/"pen-63-64"
def paired(c,d,k):
    def state(arm,t):return arm.records[k][t][1]["eyes"]
    changed=[]
    need(c.ref[k]==d.ref[k] and c.profiles[k]["facial"]["eyes"]==d.profiles[k]["facial"]["eyes"],"原眼或供体不同")
    for t in T:
        s,z=state(c,t),state(d,t)
        need(all(s[x]==z[x] for x in ("scale","anchors","roi","blink","sha256","recipe_id","parts")),"眼窗未对齐")
        if not np.array_equal(c.array(s),d.array(z)):changed.append(t)
    return changed
def solve():
    c,cprior,cm=signed("blinkwide63");d,dprior,dm=signed("blinkwide64")
    root=R.parent/"renderer/eyes"
    pp=root/"wide69"/"pen-evidence.json"
    cp=root/"wide68"/"coverage.json"
    cal=read(pp)["rows"];scope=read(cp)["static"]
    need(dm=="b8443246772390bd601f70a33c31be2f1473cad426d6656b5269f9d2a0918261"and cm=="11dbd1da712d64071b3d19f426c51a111373b258af209ecfe4d5ac2503576b25","摄录凭据")
    need(set(cal)<=set(scope)<=set(d.targets)<=set(c.targets)and len(scope)==55 and len(cal)==50 and len(d.targets)==72,"范围")
    change={k:paired(c,d,k)for k in d.targets}
    return c,d,cal,scope,change,{"cal":digest(pp),"static":digest(cp),"previous":cprior,"current":dprior,"m63":cm,"m64":dm}
def load(c,name):
    return {(q["id"],e["eye"]):e for q in records(OUTDIR/c.label/name)for e in q["eyes"]}
def pen_zone(z,cols,base):
    if not cols:return []
    a,b,w,h=z.e["rect"]
    q=np.array(cols,dtype=float).reshape(-1,5)
    x=z.u*w+a
    idx=np.argmin(abs(x[:,None]-q[:,0][None,:]),axis=1)
    up=q[idx,1]/10;lo=q[idx,2]/10
    V=(z.v*h+b)[:,None]
    X=(abs(x-q[idx,0])<=1.1)&(q[idx,3]>=64)
    mask=X&(V>=up-1)&(V<lo+1)&z.valid
    use=mask&(z.O<.39)
    native=X&use.any(0)
    hair=(q[idx,4]==0)|(q[idx,4]<up-1)
    center=(z.u>.12)&(z.u<.88)
    # Quantify open dark ink visible near the fixed source position in a lowered eyelid phase.
    zone=(z.C>.62)&use&((V-up)/(lo-up+1.e-6)<.8)
    measure=zone&center&hair
    n=int(measure.any(0).sum())
    evidence=[]
    for f in F:
        p=z.M[f-46];stale=measure&(p<.42)&(p-z.O<.24)
        # A lowered mark has new ink under the old ink with a separating light gap.
        yy=np.arange(len(z.v))[:,None]
        last=np.where(stale,yy,-1).max(0)
        below=(V>=lo+1)&(V<lo+.46*h)&(p<.42)&(z.O>.51)&z.valid
        edge=np.where(below,yy,len(yy)).min(0)
        trough=np.where((yy>last)&(yy<edge)&z.valid,p,-2).max(0)
        hit=stale.any(0)&(edge<len(yy))&(trough>.68)
        oldspan=span(stale)
        gapspan=span(stale&hit)
        def hitbox(region):
            width,count,l,r,t,bb=region
            return {"width":width,"columns":count,"site":box(z,f-46,l,r,t,bb)if width else None}
        evidence.append({"frame":f,"native_cols":int(native.sum()),"valid_static_cols":n,"old":hitbox(oldspan),"gap":hitbox(gapspan)})
    return evidence
def record_edges(c,A,k,ee):
    p=probe(c,A,k,ee)
    times=[f for f in p['frames'] if 48<=f["frame"]<=53 or 65<=f["frame"]<=73]
    diffs=[]
    for s,e in enumerate(p["steps"]):
        if e["from"]not in (48,49,50,51,52,65,66,67,68,69,70,71,72,73):continue
        x,y=p["frames"][s:s+2]
        if None not in (x['ink_height_ratio'],y['ink_height_ratio']):
            diffs.append({**e,"height_change":round(y["ink_height_ratio"]-x["ink_height_ratio"],4)})
        else:diffs.append({**e,"height_change":None})
    return {"n":p["support"],"mode":p["mode"],"columns":p["column_range"],"h":p["original_height"],"frames":times,"steps":diffs}
def run(create):
    c,d,cal,scope,change,pins=solve()
    need(all(v==([49,50,51,67,68,69,70,71,72,73]if k in cal else [])for k,v in change.items()),"超出本轮目标范围")
    src=read(STORE/c.label/"receipt.json")
    need(src["data"]==digest(STORE/c.label/"eyes.jsonl") and pin(HERE,src["scripts"])==src["scripts"],"前轮竖笔")
    a,b=(load(r,"readings.jsonl")for r in (c,d))
    t1,t2=(load(r,"transitions.jsonl")for r in (c,d))
    vref={(q["id"],e["eye"]):e for q in records(STORE/c.label/"eyes.jsonl")for e in q["eyes"]}
    def trim(m):
        return {n:[v for v in vals if v['frame']in F]for n,vals in m["signals"].items()if n in ("fade","dual","linger","fork")}
    out=[]
    with Native(d)as archive:
        for k in d.targets:
            r={"id":k,"in_scope":k in scope,"updated":k in cal,"changes":change[k],"eyes":[]}
            out.append(r)
            if k not in scope:continue
            if k in cal:need(cal[k][0]==c.ref[k],"供体不符")
            for i,e in enumerate(c.profiles[k]["facial"]["eyes"]):
                side=face_side(c,k,i)
                old=vref[k,i]
                info={"eye":i,"side":side,"baseline":[old["status"],old["white_status"]]}
                r["eyes"].append(info)
                if not change[k]:continue
                cols=cal[k][5][side]
                zs=setup(c,k,i,a[k,i])
                z=setup(d,k,i,b[k,i])
                active=np.any(zs.G!=z.G)
                v=vert(z);w=white(z)
                info.update(active=bool(active),bound=len(cols)//5,vertical=v["51_67"],vmeasures=[t for t in v["pairs"]if t["phase"]==[51,67]],white=highlight_status(w),white_values=w,old_white=old["white"],transitions=[trim(t1[k,i]),trim(t2[k,i])])
                if not active:continue
                info.update(pen=[pen_zone(zs,cols,a[k,i]),pen_zone(z,cols,b[k,i])],motion=[record_edges(arm,archive,k,i)for arm in (c,d)])
    signature={"inputs":pins,"sources":pin(HERE,["pen_delta.py","motion_edges.py","vertical_probe.py","line_sensor.py","ghost_scan.py","ghost_transition.py"]),
     "prior_vertical":digest(STORE/c.label/"receipt.json"),"matched":len(scope),"modified":len(cal),"fixed":len(scope)-len(cal),"outside":len(change)-len(scope),
     "actual_changed":sum(map(len,change.values())),"active_eyes":sum(len([v for v in r["eyes"]if v.get('active')])for r in out),
     "scope":"同供体同标定全窗比对。仅在实际改变眼侧复量上下墨线与孔径。第50、51、67、68帧二层暗墨须有中间明隙且闭眼时原位退出，排除发丝标记与轮廓端点。未量颊光。","data":save(ROOT64/"delta.jsonl",stream(out),create)}
    print(save(ROOT64/"receipt.json",encode(signature,True)+"\n",create),signature["actual_changed"],signature["active_eyes"])
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--create",action="store_true")
    run(p.parse_args().create)
