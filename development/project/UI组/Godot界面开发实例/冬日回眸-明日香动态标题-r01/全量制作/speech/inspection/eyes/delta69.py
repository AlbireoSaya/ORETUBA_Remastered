"""第69批同姿离线差量。检测只定位帧内变化，不生成图，不更改原规则。"""
from delta68 import *
from anchor_delta68 import sample
from glint_shift68 import seek
import cheek_pairs as bp
BASE=STORE/"delta-68"
DEST=STORE/"delta-69"
def sets():
    a,prior,_=inputs(68)
    b,link,sig=signed("blinkwide69")
    scope=R.parent/'renderer/eyes/blinkwide69-scope.json'
    need(sig=="8109f0d348d2d797318e17360e5a9af494d5b753a34a36be3c5d63587c29dec5","69矩阵")
    need(b.identity["result.json"]=="e4ddf0fb197c64e1dd141791f5a18982dbe2b40a15be96ecd7ab7a0f20b07560","69结果")
    need(digest(scope)=="0477c2df17a415b223a4570463d6c77ef3623478682f10c6ef2006cf10c9fec2","69范围")
    cfg=read(scope)
    need(len(b.targets)==75 and a.targets==b.targets and all(b.runtime[k]==v["after"]for k,v in cfg["candidate"].items()),"设备批次")
    need(cfg['cheek_contour']==read(R.parent/'renderer/eyes/blinkwide68-scope.json')['cheek_contour'],"原颊点范围变化")
    need(digest(BASE/'summary.json')=="1d5420a63d355b61adbc901703b2557b21497d20cb326e90b622e36f2060e3a9" and pin(BASE,read(BASE/'points.receipt.json')["outputs"])==read(BASE/'points.receipt.json')['outputs'],"前批复算")
    issues=defaultdict(set);proof={}
    for group in ("fix","check"):
        src=R.parent/"eye_natural_sight"/group/"trial68.json"
        sign=read(src);proof[group]=digest(src)
        need(sign["confirmed"]and sign["pin"]==digest(R.parent/"eyes_audit/scope-trial68/manifest.json"),"意见签名")
        for page in sign["pages"]:
            for f in page["findings"]:
                if f["severity"]=="fix":issues[f['id']].update(f["frames"])
    need(len(issues)==9 and sum(map(len,issues.values()))==53,"旧意见")
    motion={k:paired(a,b,k)for k in a.targets}
    return a,b,motion,dict(issues),{"previous":prior,"matrix":sig,"scope":digest(scope),"source":link,"capture":b.identity,"proof":proof}
def boundary(z,side):
    u=z.u[None,:];v=z.v[:,None];outer=(u<=.30)if side==0 else(u>=.70)
    outside=outer&z.valid&(v>.08)&(v<1.24)
    # Include a lower lid margin on the nasal side, independently.
    nose=((u>.7)if side==0 else (u<.30))&z.valid&(v>.26)&(v<1.20)
    c=z.G[20];ups=z.G[19];downs=z.G[21]
    def peak(mask):
        def near(a):
            # Conservatively test against both neighbours including one cell
            # tolerance for subpixel head shift in the registered eye grid.
            px=np.pad(a,1,mode='edge')
            lo=np.minimum.reduce([px[i:i+a.shape[0],j:j+a.shape[1]]for i in range(3)for j in range(3)])
            hi=np.maximum.reduce([px[i:i+a.shape[0],j:j+a.shape[1]]for i in range(3)for j in range(3)])
            return lo,hi
        ulo,uhi=near(ups);dlo,dhi=near(downs)
        transient=((np.minimum(ulo,dlo)-c>=18)|(c-np.maximum(uhi,dhi)>=18))
        achro=((c>42)&(c<204)&(abs(ups-downs)<32)&(abs(c-ups)>21)&(abs(c-downs)>21))
        def summary(a):
            cm=a&mask
            w,cols,l,r,t,b=span(cm)
            return {"n":int(cm.sum()),"w":w,"columns":cols,"site":box(z,20,l,r,t,b)if w else None}
        return {"gray":summary(achro),"pulse":summary(transient)}
    return {"outer":peak(outside),"inner":peak(nose)}
def stripe(z,side):
    c=z.G[20];r0=z.G[19];r2=z.G[21]
    outer=z.u<=.32 if side==0 else z.u>=.68
    mask=z.valid & outer & ((z.v[:,None]>.13)&(z.v[:,None]<1.25))
    best=[]
    for p in (2,3,4,5,6):
        def depth(w):return np.minimum(w[:,:-2*p],w[:,2*p:])-w[:,p:-p]
        local=depth(c)
        q=mask[:,p:-p]&(local>=27)&(local-depth(r0)>=20)&(local-depth(r2)>=20)
        hh=np.arange(q.shape[0],dtype=int)[:,None]
        le=hh-np.maximum.accumulate(np.where(q,-1,hh),axis=0)
        y,t=map(int,np.unravel_index(le.argmax(),le.shape));l=int(le[y,t])
        if l<5:continue
        sg=t+p;row=slice(y+1-l,y+1)
        best.append({"rows":l,"flank":p,"height":round(float(l/z.H),3),"contrast":round(float(np.median(local[row,t])),1),
            "levels":[[round(float(np.median(m[row,j])),1)for j in(sg-p,sg,sg+p)]for m in (r0,c,r2)],
            "site":box(z,20,sg,sg,y+1-l,y)})
    return max(best,key=lambda b:(b["rows"],b["contrast"])) if best else None
def read_lights(a,b,k,i,d,all_data,old):
    src=old["previous"];spot=old["former"]
    e=b.profiles[k]['facial']['eyes'][i]
    iris=e["iris"]
    cdata=matrix(b,k,i,e)
    active={t:sample(cdata[t-46],src,spot)for t in T if t in d}
    exact={t:active.get(t,old['data'][str(t)])for t in T}
    vals=[exact[t][0]['peak']for t in range(53,65)]
    # The same pair rules as before. Only recompute them for keys with changed samples.
    if d:
        seeds=bp.seeds(cdata,iris)
        candidates=[bp.points(cdata,iris,p)for p in seeds]
        rec={"status":"repeated"if any(t["events"]for t in candidates)else"absent","candidates":candidates}
        bp.detail(cdata,iris,seeds,rec)
        n=len(rec["pairs"])
    else:n=0
    return {"id":k,"side":old['side'],"source":src,"former":spot,"min":min(vals),"before_min":old["min0"],
            "n":n,"after":active,"reused":[t for t in T if t not in d]}
def glints(a,b,k,i,q):
    e=b.profiles[k]['facial']['eyes'][i]
    iris=e["iris"]
    ref=q["origin"]
    alt=[*q["source"],*ref[2:]]
    wnd=[]
    for p in (a,b):
        data=matrix(p,k,i,e);timeline=[]
        for j,(x,y,g,l,t,sx,sy) in enumerate(data):
            ori=seek(data[j],ref,iris);new=seek(data[j],alt,iris)
            # The full channel between known lower and displaced peaks covers a possible partial return.
            ix=np.flatnonzero(abs(x-ref[0])<=1.4*ref[2])
            iy=np.flatnonzero((y>=q["source"][1]-4.5)&(y<=ref[1]+5.5))
            ar=g[iy[:,None],ix].min(2)
            peak=int(ar.max())
            h,v=np.where(ar>=peak-3)
            ymean=round(float(np.mean(y[iy[h]])),2)
            xmean=round(float(np.mean(x[ix[v]])),2)
            timeline.append({"frame":j+46,"original":ori,"displaced":new,"channel":[peak,xmean,ymean]})
        wnd.append(timeline)
    return {"id":k,"side":1,"origin":ref,"secondary":q["source"],"before":wnd[0],"after":wnd[1]}
def main(create):
    a,b,motion,issues,pins=sets()
    points={(r["id"],r["side"]):r for r in records(BASE/'points.jsonl')}
    moves={r["id"]:r for r in records(BASE/'moves.jsonl')if r.get("main")and r['id'].startswith('portrait:hiy_c')}
    light=[];recheck=[];curves=[];marks=[];notes=[]
    ind={}
    for arm in (a,b):
        ind[arm.label]={(q['id'],r["side"]):r for q in records(OUTDIR/arm.label/"readings.jsonl")for r in q["eyes"]}
    for k,d in motion.items():
        for i,e in enumerate(a.profiles[k]['facial']['eyes']):
            side=face_side(a,k,i);was=ind[a.label][k,side];now=ind[b.label][k,side]
            if (k,side)in points:
                r=read_lights(a,b,k,i,d,ind,points[k,side]);light.append(r)
            if side==1 and k in moves:recheck.append(glints(a,b,k,i,moves[k]))
            if not d and (k,side)not in points and k not in issues and k!='portrait:hiy_c11x':continue
            before=matrix(a,k,i,e);after=matrix(b,k,i,e)
            for t in sorted(set(issues.get(k,[]))|{66}):
                note=measure(a,b,k,i,t,before[t-46],after[t-46])
                notes.append(note)
            def add(loc,xx,u,v,frames):
                marks.extend(columns(a,b,k,i,side,frames,loc,xx,u,v,before,after))
            if side==1 and k=="portrait:hiy_c11x":
                add("右侧发", [1472,1474,1475,1477,1478,1480,1482],305,405,[46,50,51,52,56,65,66,67,68,75])
            if k in issues and k.startswith("portrait:hiy_c"):
                if k.endswith("l"): 
                    for loc,which,xx,y1,y2 in SITES[:3]:
                        if side==which:
                            if loc=="画右发夹下":add(loc,list(range(1334,1359)),320,380,[46,50,51,66,67,68])
                            else:add(loc,xx,y1,y2,[50,51,66,67,68])
                elif side==0:add("左外眦",[961,968,978,983,991,*SITES[3][2]],365,473,[49,50,51,52,65,66,67,68,69,70])
            if k.startswith(("portrait:asu_c","portrait:asu_d"))and k.endswith('x')and side==1 and 66 in d:
                add("右外缘",list(range(1487,1553,2))+[1522,1524],390,508,[46,65,66,67])
            if k=="portrait:kan01b"and not side:
                add("左外缘",[265,266,267,268,269,270,271,272,273],220,277,[50,51,65,66,67,68,69,70])
            if k=="portrait:asu_b16x"and not side:
                add("左外缘",list(range(969,1077,4)),405,542,[46,65,66,67])
            m0=before[20];m1=after[20]
            x,y,g,l,t,sx,sy=m0
            # Reuse a single reading when no frame moved inside this eye's measured support.
            a1,a2,w,h=e["rect"]
            def variant(f):
                u=before[f-46][0]
                keep=(u>=a1-.21*w)&(u<=a1+1.21*w)
                return not np.array_equal(before[f-46][2][:,keep],after[f-46][2][:,keep])
            varied=any(variant(f)for f in d)
            z0=setup(a,k,i,was)
            def feature(z):
                q=boundary(z,side);q["stripe"]=stripe(z,side)
                v=vert(z);q["narrow"]=v["51_67"]
                return q
            old=feature(z0)
            new=feature(setup(b,k,i,now))if varied else old
            curves.append({"id":k,"side":side,"old_light":(k,side)in points,"same":not varied,"before":old,"after":new})
    need(len(light)==49 and len(recheck)==3 and sum(1 for q in notes if q["frame"]in issues.get(q['id'],[]))==106,"测量漏位")
    fix=[["图号","时点","左差异像素","右差异像素","左变亮/变暗","右变亮/变暗","左差异位置","右差异位置"]]
    byid={(q["id"],q["frame"],q["side"]):q for q in notes};cnt=0
    for k,frames in issues.items():
        for f in sorted(frames):
            row=[byid[k,f,s]for s in (0,1)];cnt+=int(any(q["changed"]for q in row))
            fix.append([k,f,*[hit(q["changed"])for q in row],*[f'{hit(q["light"])}/{hit(q["dark"])}'for q in row],*[txt(q["abs13"])for q in row]])
    lines=[["图号","画面侧","原49眼","第66帧实际变化","外侧灰差旧","外侧灰差新","外侧瞬变旧","外侧瞬变新","窄竖行数旧","窄竖行数新","新竖线源框","51与67旧判","51与67新判"]]
    for q in curves:
        k=q["id"];s=q["side"];old=q["before"];new=q["after"];m=new["stripe"]
        lines.append([k,"右"if s else"左","是"if q["old_light"]else"否",hit(byid[k,66,s]["changed"]),
              *[p["outer"][target]["n"]for target in ("gray","pulse")for p in (old,new)],
              *[(p["stripe"]or{}).get("rows",0)for p in (old,new)],m["site"]["source"]if m else"",old["narrow"],new["narrow"]])
    channels=[["图号","帧","旧位先前","旧位本轮","移位处先前","移位处本轮","两点间最亮本轮","中心x","中心y"]]
    for q in recheck:
        for v,r in zip(q["before"],q["after"],strict=True):
            channels.append([q["id"],r["frame"],v["original"][0],r["original"][0],v["displaced"][0],r["displaced"][0],*r["channel"]])
    files={"旧意见53帧.tsv":tsv(fix),"第66帧外缘.tsv":tsv(lines),"日和子颊光.tsv":tsv(channels),"lights49.jsonl":stream(light),"moved.jsonl":stream(recheck),
           "regions.jsonl":stream(notes),"edges.jsonl":stream(curves),"columns.jsonl":stream(marks)}
    loc=next((OUTDIR/'cohorts-01'/'comparisons'/b.label).glob('from*'))
    need(pin(loc,read(loc/"receipt.json")["outputs"])==read(loc/"receipt.json")["outputs"],"差量表")
    summary={"sources":pins,"images":len(motion),"changed":sum(bool(d)for d in motion.values()),"frames":sum(map(len,motion.values())),
             "same":[k for k,v in motion.items()if not v],"motion":motion,"findings":53,"affected":cnt,"lane":len(curves),"col":len(marks),
             "min_glint":min(q["min"]for q in light),"pairs":sum(q["n"]for q in light),"eyes":len(light),"new_51_67":[q["id"]for q in curves if q["before"]["narrow"]!="strong"and q["after"]["narrow"]=="strong"],
             "previous_receipt":digest(BASE/"summary.json"),"risks":digest(loc/"receipt.json"),
             "note":"实采差量，左右按画面。第66帧灰差为注册眼外侧0.3眼宽至外采界内，明度42至204，65与67相近且中间偏离两端均超21的采点数。瞬变另排除邻帧1像素范围内已有颜色。窄竖按第66帧相对2至6列侧翼、以及第65和67帧的对比度差。各项只用作量化定位，不能独判缺陷；未变侧复用旧结果。原49眼只重算有变化的窗。",
             "scripts":pin(HERE,["delta69.py","delta68.py","glint_shift68.py","anchor_delta68.py","edge_delta66.py","corner_delta66.py","pen_delta.py","cheek_pairs.py","vertical_probe.py","vertical_report.py"]),
             "hashes":{n:save(DEST/n,s,create)for n,s in files.items()}}
    print(save(DEST/"summary.json",encode(summary,True)+"\n",create),{k:summary[k]for k in("changed","frames","affected","lane","col","min_glint","pairs","new_51_67")})
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--create",action="store_true")
    main(p.parse_args().create)
