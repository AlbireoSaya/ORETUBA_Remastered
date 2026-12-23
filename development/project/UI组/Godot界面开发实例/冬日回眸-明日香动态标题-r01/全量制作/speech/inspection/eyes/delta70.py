"""第70批变动窗复算。以第69批对应输入为准，新增图号仅接原已测实包同键。"""
from delta69 import *
DEST=STORE/"delta-70"
def sets():
    a,previous,m69=signed("blinkwide69")
    b,current,m70=signed("blinkwide70")
    root=R.parent
    prior=STORE/"delta-69/summary.json"
    need(digest(prior)=="e7a1c03e2c5973c7005e6dffc556a7dc8530613241f48ed4c8cc2265decf767a","上批签名")
    old=read(prior)
    need(a.identity==old["sources"]["capture"]and m69==old["sources"]["matrix"],"上批输入")
    fp=root/"renderer/eyes/blinkwide70-scope.json"
    need(m70=="c26cac7809f12d5a7e4c5356c012ca2bdb65b3bf7e6d019fd92ffb197d103304" and digest(fp)=="0a4f6858d80503e4b6b527d08217f8a46a81e3f816364f1268db1913deb30514","实机矩阵")
    need(b.identity["result.json"]=="1c338465def6b6543f694f17fbdbef0e356d3e6cc075e814795f04326cf60a2d" and all(b.runtime[k]==v["after"]for k,v in read(fp)["candidate"].items()),"实机签名")
    need(len(a.targets)==75 and len(b.targets)==87 and set(a.targets)<=set(b.targets),"同图范围")
    motion={k:paired(a,b,k)for k in a.targets}
    issues=defaultdict(set);proof={}
    for group in ("fix","check"):
        src=root/"eye_natural_sight"/group/"trial69.json"
        sign=read(src);proof[group]=digest(src)
        need(sign["confirmed"]and sign["pin"]==digest(root/"eyes_audit/scope-trial69/manifest.json"),"旧意见")
        for page in sign["pages"]:
            for f in page["findings"]:
                if f["severity"]=="fix":issues[f['id']].update(f["frames"])
    need(len(issues)==8 and sum(map(len,issues.values()))==29,"旧意见去重")
    return a,b,motion,dict(issues),{"previous":previous,"matrix":m70,"scope":digest(fp),"source":current,"capture":b.identity,"proof":proof}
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
            if (k,side)in points and d:
                r=read_lights(a,b,k,i,d,ind,points[k,side]);light.append(r)
            if side==1 and k in moves:recheck.append(glints(a,b,k,i,moves[k]))
            if not d and k not in issues:continue
            before=matrix(a,k,i,e);after=matrix(b,k,i,e)
            for t in sorted(set(issues.get(k,[]))|{66}):
                note=measure(a,b,k,i,t,before[t-46],after[t-46])
                notes.append(note)
            def add(loc,xx,u,v,frames):
                marks.extend(columns(a,b,k,i,side,frames,loc,xx,u,v,before,after))
            if side==1 and k=="portrait:hiy_c11x":
                add("右侧发", [1472,1474,1475,1477,1478,1480,1482],305,405,[46,50,51,52,56,65,66,67,68,75])
            if k.startswith("portrait:hiy_c") and (k in issues or k=="portrait:hiy_c20l"):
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
            if k in ('portrait:asu07d','portrait:asu08d','portrait:asu07k')and not side:
                add("左侧发缝",list(range(349,367)),221,270,[46,50,51,64,65,66,67,68,71])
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
                q["lower64"]=bands(z,64)[0][:2]
                q["bottom66"]=bands(z,66)[0][:2]
                return q
            old=feature(z0)
            new=feature(setup(b,k,i,now))if varied else old
            curves.append({"id":k,"side":side,"old_light":(k,side)in points,"same":not varied,"before":old,"after":new})
    need(len(light)==sum(bool(motion[k]) for k,s in points) and len(recheck)==3 and sum(1 for q in notes if q["frame"]in issues.get(q['id'],[]))==58,"测量漏位")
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
    files={"旧意见29帧.tsv":tsv(fix),"第66帧外缘.tsv":tsv(lines),"日和子颊光.tsv":tsv(channels),"lights49.jsonl":stream(light),"moved.jsonl":stream(recheck),
           "regions.jsonl":stream(notes),"edges.jsonl":stream(curves),"columns.jsonl":stream(marks)}
    loc=next((OUTDIR/'cohorts-01'/'comparisons'/b.label).glob('from*'))
    need(pin(loc,read(loc/"receipt.json")["outputs"])==read(loc/"receipt.json")["outputs"],"差量表")
    summary={"sources":pins,"images":len(b.targets),"common":len(motion),"new":sorted(set(b.targets)-set(a.targets)),"changed":sum(bool(d)for d in motion.values()),"frames":sum(map(len,motion.values())),
             "same":[k for k,v in motion.items()if not v],"motion":motion,"findings":29,"affected":cnt,"lane":len(curves),"col":len(marks),
             "min_glint":min(q["min"]for q in light),"pairs":sum(q["n"]for q in light),"eyes":len(light),"new_51_67":[q["id"]for q in curves if q["before"]["narrow"]!="strong"and q["after"]["narrow"]=="strong"],
             "previous_receipt":digest(STORE/"delta-69/summary.json"),"risks":digest(loc/"receipt.json"),
             "note":"实采差量，左右按画面。第66帧灰差为注册眼外侧0.3眼宽至外采界内，明度42至204，65与67相近且中间偏离两端均超21的采点数。瞬变另排除邻帧1像素范围内已有颜色。窄竖按第66帧相对2至6列侧翼、以及第65和67帧的对比度差。各项只用作量化定位，不能独判缺陷；未变侧复用旧结果。原49眼只重算有变化的窗。",
             "scripts":pin(HERE,["delta70.py","delta69.py","delta68.py","glint_shift68.py","anchor_delta68.py","edge_delta66.py","corner_delta66.py","pen_delta.py","cheek_pairs.py","vertical_probe.py","vertical_report.py"]),
             "hashes":{n:save(DEST/n,s,create)for n,s in files.items()}}
    print(save(DEST/"summary.json",encode(summary,True)+"\n",create),{k:summary[k]for k in("changed","frames","affected","lane","col","min_glint","pairs","new_51_67")})
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--create",action="store_true")
    main(p.parse_args().create)
