"""本轮 973 张四帧逐项筛查。原眼窗仅读取，一切量值仅安排目视优先级。"""
import argparse,json
from collections import Counter,defaultdict
import numpy as np
from sweep import Sparse,group,OUT,H,QUAD,FRAMES,save,encode,digest,need,pin,HERE,read,askey,active,sample,rnd
from eye_tips import compare_eye

BATCH="blinksweep01"
PARENT=OUT/"four"/BATCH
REC="dd7b5a2f1e8dabfda201ac70c33ab80ea68e3c2fc99524005cd94ef8a67d1042"
SIDE=(51,52,53,63,64,65,66,67)
def loads(f):return list(map(json.loads,f.read_bytes().splitlines()))

def pattern(c,k,i):
    # 固定眼角区域采用 69×57 个原图坐标。以 52 和 65 的共同形态为主，排除眼虹膜中心，64/66 为近闭与重睁对照。
    e=c.profiles[k]["facial"]["eyes"][i]
    l,t,w,h=e["rect"]
    u,v=np.meshgrid(np.linspace(-.16,1.16,69),np.linspace(.06,1.29,57))
    def fetch(f):
        a,m=sample(c,k,f,i,l+u*w,t+v*h)
        return (.3*a[...,0]+.6*a[...,1]+.1*a[...,2]),m
    vals,ok=zip(*(fetch(f) for f in QUAD))
    valid=np.logical_and.reduce(ok)
    a,b,d,z=vals
    side=(v>.56)&(v<1.19)&valid&((u<=.22)|(u>=.78))
    low=(v>.81)&(v<1.23)&valid&(u>=-.02)&(u<=1.02)
    upper=(v>.1)&(v<.48)&valid&(u>=0)&(u<=1)
    common=side&((a<116)&(d<116))&(b>173)&(z>155)
    pale=(low|side)&((a>196)&(d>196))&(b<136)&(z<136)
    tiny=side&(b<118)&(a>184)&(d>184)&(z>170)
    bright=side&(b>202)&(a<125)&(d<125)&(z<125)
    under=low&(a<111)&(d<111)&(z<111)&(b>185)
    persistent=upper&(a<95)&(d<95)&(z<95)&(b<95)
    def loc(mask):
        y,x=np.nonzero(mask)
        return [len(x),[rnd(l+u[0,x.min()]*w),rnd(t+v[y.min(),0]*h),rnd(l+u[0,x.max()]*w),rnd(t+v[y.max(),0]*h)] if x.size else []]
    return {"repeat_dark":loc(common),"repeat_pale":loc(pale),"near_closed_ink":loc(tiny),
            "near_closed_light":loc(bright),"lower_repeat":loc(under),"upper_shared":loc(persistent),
            "mad_52_65":rnd(np.mean(np.abs(a-d)[side])),"mad_64_65":rnd(np.mean(np.abs(b-d)[side])),
            "mad_65_66":rnd(np.mean(np.abs(d-z)[side]))}

def adjacent(g,k):
    a=[]
    for t in SIDE:
        row=g.records[k][t][1]
        x=row["eyes"];a.append([t,g.records[k][t][0],rnd(x["blink"])])
    # 附属相邻帧眼心变化依真图归一。无需把 53→63 视作一次跃变。
    transitions=[(51,52),(52,53),(63,64),(64,65),(65,66),(66,67)]
    results=[]
    for i,e in enumerate(g.profiles[k]["facial"]["eyes"]):
        if not (active(e) and e["blink"]):continue
        l,t,w,h=e["rect"]
        u,v=np.meshgrid(np.linspace(-.12,1.12,65),np.linspace(.04,1.18,53))
        end=(v>.51)&((u<=.22)|(u>=.78))
        core=(v>.12)&(v<1)&(u>.15)&(u<.85)
        samples={f:sample(g,k,f,i,l+w*u,t+h*v) for f in SIDE}
        scores=[]
        for f,n in transitions:
            p,m=samples[f];q,o=samples[n];d=np.abs(p-q)
            scores.append([f,n,rnd(d[m&o&core].mean()),rnd(d[m&o&end].mean())])
        results.append({"eye":i,"changes":scores})
    return {"tag":g.label,"lines":a,"edges":results}

def old_measures(cur,old,k):
    delta=[];frames=[];same=[]
    for f in QUAD:
        a=cur.records[k][f][1]["eyes"];b=old.records[k][f][1]["eyes"]
        need(all(a[x]==b[x] for x in ("id","sha256","recipe_id","parts","source_size","anchors","scale","roi","phase")),"取景身份或位置变化")
        eq=np.array_equal(cur.array(a),old.array(b))
        (same if eq else frames).append(f)
    for i,e in enumerate(cur.profiles[k]["facial"]["eyes"]):
        if not (active(e) and e["blink"]):continue
        readings=[compare_eye(cur,old,k,i,t) for t in QUAD]
        delta.append({"eye":i,"readings":readings})
    return {"id":k,"from":old.label,"number":old.targets.index(k)+1,"same":same,"changed":frames,"eye_delta":delta}

def prior():
    inputs={};fixed=defaultdict(list);natural=defaultdict(list)
    def require(f,sha=None):
        seen=digest(f)
        if sha:need(seen==sha,"旧审查材料变化")
        inputs[f.relative_to(H).as_posix()]=seen
        return f
    # 仅统计各批当时的明确未决项，不借后续的不同相位销项。每张可同时拥有多项。
    base=H/"eyes_audit"
    for row in loads(require(base/"parts03-plan02/findings.jsonl","1e03e6adcf07b303ed79b58cc4b81a5b4a5eb0e07553be5e624b77a352fd7817")):
        if row["status"]=="current" and row["severity"] in ("fix","check"):
            fixed[row["id"]].append([row["label"],row["severity"],row["phase"],row["note"]])
    for row in loads(require(base/"eyes10-observations01/issues.jsonl","526bd4a1e646871d053f1340436b7661f1d7bbcad719fce7caba791dba88ab8b")):
        for f in row["findings"]:
            if f["severity"] in ("fix","check"):fixed[row["id"]].append([row["label"],f["severity"],f["phase"],f["note"]])
    repeats=[]
    for group in ("art_images","art_scenery","art_visual","original_ot","voice_sample","cg_motion"):
        d=read(require(H/"eye_sight"/group/"eyes11.json"))
        for r in d["findings"]:
            if r["severity"] in ("fix","check"):fixed[r["id"]].append([d["label"],r["severity"],r["phase"],r["note"]])
    for tag in ("eyes11","eyes12"):
        d=read(require(OUT/"trials"/tag/"observations.json"))
        for x in d["followup"]:fixed[x["id"]].append([tag,"check",",".join(x["phases"]),x["what"]])
    for f in sorted((H/"eye_natural_sight").glob("*/blinkwide01.json")):
        d=read(require(f))
        need(d["meta_sha256"]=="33fc36e8566f2324d4daa282269c3e5bd9c7c99bc6589700115cd9ab8aadc4c8" and
             d["rgb_sha256"]=="f5bc2ff16f9798577a17e7c6d22c206bb1cd5b80ff6dafdcb969e9bffabe9df7" and tuple(d["frames"])==FRAMES,"原连续帧包")
        repeats.extend(d["ids"])
        for x in d["findings"]:
            if x["severity"] in ("fix","check"):natural[x["id"]].append([d["group"],x["severity"],x["phase"],x["note"]])
    need(len(set(repeats))==len(repeats)==173,"原 173 复看不全")
    return inputs,fixed,natural

def run(create):
    f=PARENT/"receipt.json"
    need(digest(f)==REC,"四相记录版本")
    rec=read(f);need(digest(PARENT/"per-id.jsonl")==rec["per_id"],"测点行变化")
    c=Sparse(BATCH);need(c.identity==rec["inputs"],"实拍摘要变化")
    fixed_inputs,fixed,notes=prior()
    source=askey(loads(PARENT/"per-id.jsonl"));old={};refs={}
    previous=[];occupied=defaultdict(list);tags=defaultdict(list);follow=[];summary={}
    for tag in ("blinkwide01","blink08","blink13","blinkwide06"):
        g=group(tag)
        matches=set(g.targets)&c.required
        old[tag]=g.identity
        peer=tag in rec["overlap"]
        if peer:
            need(rec["comparisons"][tag]==g.identity and not rec["overlap"][tag]["different_pixels"] and not rec["overlap"][tag]["different_metadata"],"同源四帧变化")
        for k in g.targets:
            if k not in matches:continue
            tags[k].append([tag,g.targets.index(k)+1])
            if peer:
                refs[k]=adjacent(g,k);continue
            data=old_measures(c,g,k);previous.append(data);occupied[k].append(data)
        if not peer:
            ss=[x for x in previous if x["from"]==tag]
            summary[tag]={"ids":len(matches),"matched":sum(len(x["same"]) for x in ss),
              "same_ids":[x["id"] for x in ss if not x["changed"]],"changed_by_tick":dict(Counter(str(t) for x in ss for t in x["changed"]))}
        else:summary[tag]={"ids":len(matches),"matched":4*len(matches)}
    need(len(occupied)==186 and len(refs)==31,"原组去重数")
    rows=[]
    for n,k in enumerate(c.targets,1):
        measurements=[]
        for e in source[k]["eyes"]:
            m=pattern(c,k,e["eye"]);m["eye"]=e["eye"];m["side"]=e["side"]
            measurements.append(m)
        r={"number":n,"id":k,"source":BATCH,"actor":c.rows[k]["actor_id"],"previous_numbers":tags[k],
           "eyes":measurements,"frames":list(QUAD),"previous_five":sorted(set(x[0] for x in fixed[k])),
           "previous_natural":sorted(set(x[1] for x in notes[k])),"adjacent":k in refs}
        rows.append(r)
        if notes[k] or fixed[k] or k in refs:
            follow.append({"id":k,"number":n,"five":fixed[k],"natural":notes[k],"adjacent":refs.get(k)})
    count={}
    for cat,name in (("repeat_dark","52、65 眼角重复变暗"),("repeat_pale","52、65 眼底重复变亮"),
                  ("near_closed_ink","64 眼角单独变暗"),("near_closed_light","64 眼角单独变亮"),("lower_repeat","52、65、66 共同眼底深笔")):
        rank=sorted(((max(e[cat][0] for e in r["eyes"]),r["id"]) for r in rows),reverse=True)
        cut=max(7,rank[9][0])
        hit={k for score,k in rank if score>=cut}
        count[cat]={"min":cut,"number":len(hit),"top":rank[:10]}
        for r in rows:
            if r["id"] in hit:r.setdefault("signals",[]).append(name)
    for r in rows:
        signals=r.setdefault("signals",[])
        hint="，".join(signals)
        if not hint:hint="核对上下睫和眼角轮廓"
        if r["adjacent"]:hint+="。有相邻帧实拍可查"
        if r["previous_five"]:hint+="。另核五态旧问题"
        if r["previous_natural"]:hint+="。另核旧连续帧记录"
        r["hint"]=hint+"。"
    scores=sorted((max(s[3] for e in v["edges"] for s in e["changes"]),k) for k,v in refs.items())[::-1]
    table={"effective_baseline":len(occupied),"baseline":summary,"latest_neighbours":len(refs),"max_adjacent_tips":scores[:8],
      "risk_groups":count,"old_five_in_range":sum(bool(fixed[k]) for k in c.required),"prior_natural_in_range":sum(bool(notes[k]) for k in c.required),
      "signals":sum(bool(r["signals"]) for r in rows),"old_five_per_source":dict(Counter(t for r in rows for t in r["previous_five"]))}
    out={}
    for name,data in [("risk.jsonl",rows),("old-delta.jsonl",previous),("old-notes.jsonl",follow)]:
        out[name]=save(PARENT/name,"".join(encode(r)+"\n" for r in data),create)
    result={"batch":BATCH,"basis":REC,"summary":table,"original_groups":old,"observations":fixed_inputs,"outputs":out,"scripts":pin(HERE,["screen_risks.py","eye_tips.py","sweep.py"])}
    sha=save(PARENT/"screen.json",encode(result,True)+"\n",create)
    print(sha,out)
    print(encode({k:v for k,v in table.items() if k!="risk_groups"}))
    for k,v in count.items():print(k,v["number"],v["min"],v["top"][:5])

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--create",action="store_true");run(p.parse_args().create)
