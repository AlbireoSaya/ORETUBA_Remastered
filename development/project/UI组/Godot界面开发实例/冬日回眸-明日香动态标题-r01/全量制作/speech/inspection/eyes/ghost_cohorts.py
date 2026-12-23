"""眨眼同位诊断二次归类。只读真实眼窗测量及先有人工回执，默认核对已有结果。"""
import argparse, collections, re
from ghost_scan import OUTDIR,ROOT,OUT,LABELS,T,HERE,need,digest,read,pin,records,save,encode
SCOPE=OUT.parents[1]/"eyes_audit"
FOLLOW=SCOPE/"scope-follow01"
POP=SCOPE/"scope-course01"/"population.jsonl"
HOME=OUTDIR/"cohorts-01"
MAN="c41369aa9866ed3e79aa7c003ff9795e47d250f8963fa72af0417fc77b5abd2a"
PHASH="1626f880fe965cbcaa9913c49fffd386c364e396ac0e21da24c7762ebf29e2da"
GRADE={"n/a":-2,"unknown":-1,"below":0,"weak":1,"strong":2}
KINDS={
 "double": "旧上睫转灰且同列下移出现新墨",
 "corner": "外角新暗边上方有亮楔",
 "grey": "实闭墨线下过渡灰影及下边界",
 "needle": "眼角内外侧细长新笔的持续跨度",
 "brow": "上缘外侧原暗笔持续褪去",
 "strand": "上缘局部三像素高带内浅色截边",
 "slit": "外角新增窄亮带且紧贴下方暗部"}
ORDER=list(KINDS)
COLUMNS={"double":["fade","dual"],"corner":["white_dark","hook_outer"],"grey":["under","grey_bar"],
 "needle":["needle_inner","needle_outer"],"brow":["outer_brow"],"strand":["hair_flat"],"slit":["slit"]}
POLICY={
 "double":"49 和 71 双相。原深色上睫转灰且与相邻内帧连续，跨度≥22px 且≥眼宽48%，峰簇支持点≥标定眼矩形4.5%。同时同列有新低笔，跨度≥6px且≥6%。",
 "corner":"52 和 65 双相。新深笔上方有明显亮色的跨度≥4px且≥眼宽10%，有一般亮暗分离的外角新笔≥眼宽20%。",
 "grey":"64 帧实闭末笔下方新增灰影宽≥11px且≥眼宽30%，下边界≥8px且≥16%。前看63后看65。",
 "needle":"50、51、68、69、70 共五相，同一边的细笔跨度至少四相达到9px且≥眼宽7%。近鼻及近鬓分别计算。",
 "brow":"52、56、65 三相同一上缘外侧原深笔消失，宽≥6px且≥眼宽16%。不能自动判断眉毛还是交叠发束。",
 "strand":"50、51、52、56、64、65、67、68、69 至少两相同眼各有≥8px且≥眼宽11%的水平浅折。未要求两相为同一束。",
 "slit":"52、65 双相外眼角原暗处出现相对亮带且短距离下方有暗色，宽≥5px且≥眼宽2.8%。不确认三角及斜缝形状。"}
def grade(r):
    if r is None:return "unknown"
    return "strong" if r>=1 else "weak" if r>=.55 else "below"

def measure(e,b,moving):
    sig=e["signals"]|b["signals"];W=e["width"];H=e["height"]
    usable=e["valid"] and min(e["coverage"],b["covered"])>=.95
    vals={}
    def fit(*tests):
        entries=[]
        for code,px,frac in tests:
            r=sig[code]
            entries.append({z["frame"]:min(z["px"]/px,z["fraction"]/frac)for z in r})
        return {f:min(t[f]for t in entries)for f in entries[0]}
    phase=fit(("fade",22,.48),("dual",6,.06))
    vals["double"]={q["frame"]:min(phase[q["frame"]],q.get("active",0)/(W*H*.045))for q in sig["fade"]}
    vals["corner"]=fit(("white_dark",4,.10),("hook_outer",.01,.20))
    vals["grey"]=fit(("under",11,.30),("grey_bar",8,.16))
    vals["brow"]=fit(("outer_brow",6,.16))
    vals["strand"]=fit(("hair_flat",8,.11))
    vals["slit"]=fit(("slit",5,.028))
    # Require recurrence on one end of the same eye. No pooling of inner and outer events.
    ends={}
    for end in COLUMNS["needle"]:
        m=fit((end,9,.07))
        ends[end]={f:m[f]for f in (50,51,68,69,70)}
    chosen=max(ends,key=lambda n:sorted(ends[n].values())[-4])
    vals["needle"]=ends[chosen]
    result={}
    for name,m in vals.items():
        nth={"needle":4,"strand":2}.get(name,len(m))
        a=sorted(m.values())[-nth] if usable and (name!="brow" or b["origin"])else None
        tier=grade(a)if moving else "n/a"
        f=[k for k,v in m.items()if v>=(1. if tier=="strong"else .55)] if tier in ("strong","weak")else []
        result[name]={"tier":tier,"score":round(a,5)if moving and a is not None else None,
             "frames":sorted(f),"ratios":{str(k):round(v,5)for k,v in m.items()},
             "px":{s:[z["px"]for z in sig[s]if z["frame"]in m]for s in COLUMNS[name]}}
        if name=="needle":result[name]["terminal"]=chosen
    return {"side":e["side"],"eye":e["eye"],"W":W,"H":H,"valid":usable,"measure":result}
def load(tag):
    d=OUTDIR/tag
    book=read(d/"receipt.json");b=read(d/"strands.receipt.json")
    need(book["label"]==tag and b["prior"]==digest(d/"receipt.json")and b['script']==digest(HERE/"ghost_strands.py"),"主测补测关联")
    need(book["sha"]==digest(d/"readings.jsonl")and b["data"]==digest(d/"strands.jsonl")and pin(HERE,book["scripts"])==book["scripts"],"脚本或读数漂移")
    if tag in LABELS:
        need(book["capture"]==read(ROOT/tag/"receipt.json")["identity"],"实包身份")
    p=read(d/"transitions.receipt.json")
    need(p["prior"]==b["prior"] and p["script"]==digest(HERE/"ghost_transition.py")and p["data"]==digest(d/"transitions.jsonl"),"过渡测量关联")
    out=[]
    for n,(x,y,u)in enumerate(zip(records(d/"readings.jsonl"),records(d/"strands.jsonl"),records(d/"transitions.jsonl"),strict=True),1):
        need(x["id"]==u["id"]and u["number"]==n and u["label"]==tag,"交接身份")
        need(x["number"]==y["number"]==n and x["id"]==y["id"]and x["label"]==y["label"]==tag and x["frames"]==T,"复算行")
        eyes=[]
        for j,(e,z,v)in enumerate(zip(x["eyes"],y["eyes"],u["eyes"],strict=True)):
            need(e["side"]==z["side"]and e["eye"]==z["eye"]==j and len(e["grey_pixels"])==len(e["fresh_ink"])==30,"眼侧")
            need(v["side"]==e["side"]and v["eye"]==j and v["valid"]==e["valid"],"过渡眼侧")
            reading=measure(e,z,x["moving"])
            reading["peak"]=v["peak"]
            reading["changes"]=change(v,e)
            eyes.append(reading)
        need(len(eyes)in (1,2)and len({v["side"]for v in eyes})==len(eyes),"可见眼数")
        row={k:x[k]for k in ("label","id","number","actor","donor","moving")}
        row["eyes"]=eyes
        row["line_range"]=[30*n-29,30*n]
        row["grades"]={k:max((e["measure"][k]["tier"]for e in eyes),key=GRADE.get)for k in ORDER}
        out.append(row)
    need(book["n"]==b["n"]==len(out)and len(out)*30==book["screens"]and book["eyes"]==sum(len(q["eyes"])for q in out),"眼窗数量")
    return out,{"primary":digest(d/"receipt.json"),"extra":digest(d/"strands.receipt.json"),"transit":digest(d/"transitions.receipt.json")}
def total(rows):
    def agg(seq):
        a=collections.Counter(seq);return {k:a[k]for k in GRADE}
    return {"ids":len(rows),"moving":sum(q["moving"]for q in rows),"screens":30*len(rows),
       "eyes":sum(len(q["eyes"])for q in rows),"classes":{name:{
            "ids":agg(q["grades"][name]for q in rows),
            "eyes":agg(e["measure"][name]["tier"]for q in rows for e in q["eyes"])}for name in ORDER},
        "strong_count_per_id":dict(sorted(collections.Counter(sum(t=="strong" for t in q["grades"].values())for q in rows if q["moving"]).items()))}
def side_by(row,i):
    return next(e for e in row["eyes"]if e["side"]==i)

def change(v,e):
    # Broad grey bands alone can be the normal lead of a moving contour.
    # Re-rank by simultaneous separated strokes; the peak may move in time.
    w=e["width"];h=e["height"]
    a={}
    for x,y in zip(v["signals"]["fade"],v["signals"]["dual"],strict=True):
        need(x["frame"]==y["frame"],"交接采样点不同")
        t=x["frame"]
        a[t]=[round(min(x["px"]/22,x["fraction"]/.48,x.get("active",0)/(w*h*.045),
                       y["px"]/6,y["fraction"]/.06),5),x["px"],y["px"]]
    def peak(frames):
        value=max(a[f][0]for f in frames)
        return [[f,*a[f]]for f in frames if a[f][0]==value and value>0]
    return {"closing":peak(range(47,56)),"opening":peak(range(63,75)),
        "upper_displaced":[k for k,l in a.items()if l[0]>=1 and k not in (49,71)],
        "fork52_65":[e["px"]for e in v["signals"]["fork"]if e["frame"]in (52,65)]}

# A judgement here concerns localization of an already noted phenomenon.
# It is not an opinion on the actual picture. Explicitly leave ambiguous
# hair topology, colored iris cuts and shape ownership outside the tests.
CASES={
 "kin01e":([(0,"double",[49,71])],"只量画左上下同列双笔，虹膜高光是否重影未判"),
 "mar01c":([(1,"corner",[52,65])],"画右白楔下分离暗边，画左细白点另看"),
 "mar01d":([(1,"brow",[52,56,65])],"画右外侧原深笔持续丢失，未确认悬点形状"),
 "mar01":([(1,"corner",[52,65])],"画右外角亮楔下新笔，画左垂角未判"),
 "hiy_c05x":([(0,"double",[49]),(0,"slit",[52,65]),(0,"grey",[64])],"画左，仅能定位亮缝和灰影，50 三角形状不测"),
 "hiy_c11l":([(0,"grey",[64])],"只量画左闭睫下灰边，51 和 52/65 发丝细断线未判"),
 "extra_pre_hiy03j":([],"51/67 深三角与下短笔间的亮缝和新楔不同，未判"),
 "asu_d12x":([(1,"strand",[67,68,69])],"画右上缘，不以画左折角代替，发梢颜色和断点未判"),
 "asu_c07l":([(0,"double",[49]),(1,"double",[49]),(1,"strand",[50,68])],"双侧灰边和画右水平截边，画左侧断齿未判"),
 "extra_mis_030_v1369":([],"浅灰发束轮廓折成 V，不能用水平色差代判其语义"),
 "hiy05l":([],"镜片内瞳缘及眼白端点，亮楔信号不足以判定瞳孔轮廓"),
 "miy03k":([],"紫虹膜底部与高光的分瓣需要颜色分离，不由灰度下结论"),
 "asu02g":([(0,"strand",[51,67,68]),(1,"strand",[51,67,68])],"上缘截边位置，不确认两绺发梢身份"),
 "hiy_c08x":([(0,"slit",[65])],"画左外角亮带，三角形状另核"),
 "hiy_c08l":([(0,"slit",[52,65])],"同型亮带有助定位，脱节形状未判"),
 "hiy_c01s":([(0,"slit",[52,65])],"画左断缝和下笔，新亮带过窄时不能量"),
 "extra_hiy_023_v186":([(0,"slit",[52,65])],"画左断缝，保留未触发记录")}
def manual(baseline,obs):
    out=[]
    for note in obs:
        k=note["id"];q=baseline[k]
        tasks,blind=CASES[k.removeprefix("portrait:")]
        details=[];ticks=set();strong=set()
        for side,name,frames in tasks:
            m=side_by(q,side)["measure"][name]
            need(set(frames)<=set(note["frames"]),"越出原证时点")
            matched=set(m["frames"])&set(frames)
            if m["tier"]=="strong":strong.update(matched)
            ticks.update(matched)
            details.append({"side":side,"type":name,"expected":frames,"localized":sorted(matched),
                            "tier":m["tier"]if matched else "not_located","px":m["px"]})
        # Claim only localized frames. Unobserved phases remain unobserved.
        tier="strong"if strong else "weak"if ticks else "miss"if tasks else "unknown"
        out.append({**{k:note[k]for k in ("id","label","number","state","frames","source_rows","group","stratum","note")},
            "marker":tier,"strong":sorted(strong),"weak_only":sorted(ticks-strong),
            "not_located":sorted(set(note["frames"])-ticks),"detail":details,"limits":blind})
    need({q["id"][9:]for q in out}==set(CASES)and len(out)==len(CASES),"人工已知项变动")
    return out
def cluster(rows):
    # Same selected guide keys are a chain for numerical review, not proof
    # of equal image content. Keep the layer, orientation and side explicit.
    groups=collections.defaultdict(list)
    for q in rows:
        if not q["moving"]:continue
        for e in q["eyes"]:
            for name,a in e["measure"].items():
                if a["score"]is None:continue
                groups[(name,e["side"],q["actor"],q["donor"],q["stratum"])].append((a["score"],q["id"],e["W"],a["frames"]))
    out=[]
    for (name,side,actor,donor,layer),pts in groups.items():
        ordered=sorted(pts,key=lambda x:(-x[0],x[1]))
        hi=[p for p in ordered if p[0]>=1];lo=[p for p in ordered if p[0]<.55]
        if not hi:continue
        ref=hi[0]
        def item(x):
            return {"id":x[1],"W":x[2],"score":x[0],"frames":x[3]}
        near=min(lo,key=lambda x:(abs(x[2]-ref[2]),x[0],x[1])) if lo else None
        out.append({"type":name,"side":side,"actor":actor,"donor":donor,"stratum":layer,"strong":len(hi),
            "weak":len(ordered)-len(hi)-len(lo),"below":len(lo),"ids":[q[1]for q in hi],
            "example":item(ref),"same_donor_low":item(near)if near else None})
    return sorted(out,key=lambda x:(ORDER.index(x["type"]),-x["strong"],-x["example"]["score"],x["example"]["id"],x["side"]))
def build():
    need(digest(FOLLOW/"manifest.json")==MAN and digest(POP)==PHASH,"分层版本")
    source=read(FOLLOW/"manifest.json")["outputs"]
    need(all(source[k]==digest(FOLLOW/k)for k in ("observations.jsonl","priority.jsonl")),"实证变动")
    p={o["id"]:o for o in records(POP)}
    obs=[o for o in records(FOLLOW/"observations.jsonl")if o["miss"]]
    target={o["id"]for o in records(FOLLOW/"priority.jsonl")}
    baseline={};refs={}
    for t in LABELS:
        rows,refs[t]=load(t)
        for q in rows:
            k=q["id"]
            need(k not in baseline and all(q[a]==p[k][a]for a in ("donor","label","number","actor")),"原采与分层不同 "+k)
            baseline[k]=q|{a:p[k][a]for a in ("stratum","pose","camera","hair","actor_id")}|{"related":k in target}
    allrows=list(baseline.values());related=[q for q in allrows if q["related"]]
    need(set(baseline)==set(p)and target<set(p)and len(related)==811 and len(allrows)==983,"分母")
    need(sum(q["moving"]for q in allrows)==982 and not baseline["portrait:aki01k"]["moving"],"静态对照")
    notes=manual(baseline,obs);clusters=cluster(allrows)
    flags=collections.Counter(q["marker"]for q in notes)
    summary={"source":refs,"manual_signature":MAN,"population_signature":PHASH,
        "all":total(allrows),"related":total(related),"other":total([q for q in allrows if not q["related"]]),
        "known":{"ids":dict(flags),"ticks":sum(len(q["frames"])for q in notes),
                 **{k:sum(len(q[k])for q in notes)for k in ("strong","weak_only","not_located")}},
        "definitions":KINDS,"rules":POLICY,
        "scope":"强弱按眼宽及像素跨度共同限定，弱为最低分达到强门槛的55%，同一人次双眼取高按来源键去重。弱与强互斥但不同类别重叠。独立眼数另列。below 只表示本条未达阈值，unknown 为未判，n/a 为静态对照。原睫与眨眼交接也会产生信号，禁止用命中总数当作缺陷数量。",
        "coverage":"每项46–75共30窗。原位睁眼参考46–48及74–75，实闭参考56–59。未使用73作全睁。changes 每向取同列双笔最高分相位，各数组为帧号、归一分、灰段像素、同列双笔跨度。峰值单独保留，不跨帧凑合。端点筛查未知不充作低风险。"}
    return allrows,clusters,notes,summary

def put(d,content,create):
    pins={f:save(d/f,text,create)for f,text in content.items()}
    receipt={"script":digest(HERE/"ghost_cohorts.py"),"outputs":pins}
    return save(d/"receipt.json",encode(receipt,True)+"\n",create)
def stream(seq):
    return "".join(encode(q)+"\n"for q in seq)
def base(create):
    rows,clusters,notes,summary=build()
    tsv=["信号\t侧别\t人物\t闭眼供体\t分层\t强\t弱\t低\t强信号代表\t代表帧\t同供体低信号\t强眼宽\t低眼宽"]
    for q in clusters:
        a=q["example"];b=q["same_donor_low"]or {}
        tsv.append("\t".join(map(str,[KINDS[q["type"]],"画右"if q["side"]else"画左",q["actor"],q["donor"],q["stratum"],
                    q["strong"],q["weak"],q["below"],a["id"],",".join(map(str,a["frames"])),b.get("id",""),a["W"],b.get("W","")])))
    content={"cohorts.jsonl":stream(rows),"clusters.jsonl":stream(clusters),"manual17.jsonl":stream(notes),
       "representatives.tsv":"\ufeff"+"\r\n".join(tsv)+"\r\n","summary.json":encode(summary,True)+"\n"}
    print("cohorts",put(HOME,content,create),summary["known"],flush=True)
def compare(tag,create):
    need(re.fullmatch(r"blinkwide\d{2}[a-z]?",tag),"仅允许与实采临时批对照")
    signed=read(HOME/"receipt.json")
    need(digest(HERE/"ghost_cohorts.py")==signed["script"]and signed["outputs"]==pin(HOME,signed["outputs"]),"基线变动")
    base={q["id"]:q for q in records(HOME/"cohorts.jsonl")}
    current,pins=load(tag)
    rows=[];prior=[]
    for q in current:
        x=base[q["id"]];prior.append(x)
        old={e["side"]:e for e in x["eyes"]}
        real={e["side"]:e for e in q["eyes"]}
        comparable=(old.keys()==real.keys()and x["moving"]==q["moving"])
        changes=[]
        for i in sorted(real.keys()&old.keys()):
            a,b=old[i],real[i]
            delta={"side":i,"width":[a["W"],b["W"]],"height":[a["H"],b["H"]],
                   "phase_peaks":[a["peak"],b["peak"]],"dual_points":[a["changes"],b["changes"]]}
            delta["signals"]={n:{k:[a["measure"][n][k],b["measure"][n][k]]
                          for k in ("tier","score","frames","px")}for n in ORDER}
            changes.append(delta)
        rows.append({"id":q["id"],"number":q["number"],"source":[x["label"],x["number"]],"label":tag,
                     "comparable":comparable,"donors":[x["donor"],q["donor"]],"eyes":changes})
    out={"baseline":digest(HOME/"receipt.json"),"trial":pins,"tag":tag,
        "scope":"所有配对按实机图号与画面侧别，不按相似构图传播。字段数组顺序为实包先、试样后。供体或眼高变更时保留各自几何归一值。",
        "before":total(prior),"after":total(current),"not_paired":[q["id"]for q in rows if not q["comparable"]]}
    d=HOME/"comparisons"/tag
    print(tag,put(d,{"summary.json":encode(out,True)+"\n","differences.jsonl":stream(rows)},create),len(rows),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--create",action="store_true");p.add_argument("--compare",nargs="+")
    a=p.parse_args()
    if a.compare:
        for t in a.compare:compare(t,a.create)
    else:base(a.create)
