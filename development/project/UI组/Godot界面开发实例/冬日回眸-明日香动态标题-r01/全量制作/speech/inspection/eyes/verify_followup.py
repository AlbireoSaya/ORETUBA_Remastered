"""复核新一轮实拍的眼下重复点、原泪缘及原画身份。只读本试演已签实拍。"""
import argparse,contextlib,io,json,re
import numpy as np
from audit import H,OUT,PROBE,need,digest,read,encode,askey,PHASES
from inspect_pixels import rnd
from sequence import Series
from cheek import tone
import transitions,check_cheek,revisit

HERE=PROBE.parent
SIGNED={"parts03.freeze.json":"c582ee506fb79326b370a1676152d4844f92888977a8d2b3868f0e5544f04e09",
        "eyes08.freeze.json":"952556674894f6fbb88f1a37aceb7d1581cf6fde86d62202eb95ed55d730686c"}
FILES=("companion.gd","eyes.gdshaderinc","face.gd","portrait.gdshader","joins.json","lids.json")
FOUR=OUT/"trials/eyes08/points.json"
COLUMNS=("id","sha256","recipe_id","parts","source_size","roi","scale","anchors")
PH=PHASES[:5]

def hashes(root,names):
    for name in names:
        need((root/name).resolve().is_relative_to(root.resolve()),"不在采集内")
    return {name:digest(root/name) for name in names}

def put(file,records,create):
    raw=(encode(records,True)+"\n").encode("utf8")
    if create:
        with file.open("xb") as handle:handle.write(raw)
    need(file.read_bytes()==raw,"复算差异 "+file.name)

def same_runtime(c,version,linked):
    base=H/"renderer/eyes"
    chosen={}
    for f in FILES:
        # 查已保留的候选件。未替换的两个引擎文件允许复用初次正式全员候选的相同字节。
        for v in (version,"wide07"):
            path=base/v/f
            if path.is_file() and digest(path)==c.runtime["motion/faces/"+f]:
                chosen[f]={"version":v,"sha256":digest(path)}
                break
        need(f in chosen,"没有匹配的候选 "+f)
    for f in ("lids.json","joins.json"):
        need(chosen[f]["version"]==version,f+" 版本")
    c.lids=read(base/version/"lids.json")
    both={}
    if linked:
        proof=HERE/(linked+".freeze.json")
        bl=read(proof)
        load=H/"release"/linked/"launch.json"
        need(digest(load)==bl["actual"]["launch.json"] and bl["runtime"]==c.runtime,"自然取景来源不同")
        before=read(load)["before"]
        need(before==read(c.batch/"launch.json")["before"],"与自然取景运行对象不同")
        both={"linked":linked,"sha256":digest(proof),"runtime_files":len(before)}
    return {"files":chosen,"match":both}

def checks(c,base):
    view=read(base/"viewed.json")
    need(view["label"]==c.label and view["landmarks_sha256"]==c.identity["landmarks.jsonl"],"查看批次")
    need(len(view["states"])==view["directly_viewed"] and sum(map(len,view["states"].values()))==view["individual_windows"],"登记计数")
    for k,t in view["states"].items():
        need(k in c.records and sorted(set(t))==t and set(t)<={"t%04d"%s for s in PH},"未拍相位")
    summary={"ids":view["directly_viewed"],"windows":view["individual_windows"]}
    rows=read(base/"observations.json")
    need(rows["label"]==c.label and rows["landmarks_sha256"]==view["landmarks_sha256"],"定位摘要")
    findings=askey(rows["followup"]+rows["clear"])
    need(findings.keys()==view["states"].keys(),"未登记直接复看项")
    for k,r in findings.items():
        need(r["number"]==c.targets.index(k)+1 and r["phases"] and set(r["phases"])<=set(view["states"][k])
             and r["what"].strip(),k+" 编号或相位")
    return {**summary,"followup":len(rows["followup"]),"specific_symptom_clear":len(rows["clear"])}

def glint_points(c,old):
    rows=[]
    for p in read(FOUR)["targets"]:
        exact=p["id"]
        ids=[exact]
        if exact.startswith("portrait:miy"):
            ids=[p["donor"][:-1]+s for s in ("","b","d","f","g","i","k")]
        for k in ids:
            if k not in c.records:continue
            i=p["eye"]
            _,_,w,h=c.profiles[k]["facial"]["eyes"][i]["rect"]
            row={"id":k,"reference":exact,"same_register":c.lids[k][:4]==[p["donor"],1.,0.,0.],
                 "donor":c.ref[k],"phase_ms":list(PH)}
            # 仅在确证同供图、同尺度和零偏移时，把同位亮点作为一组来比较。
            if k!=exact and not (row["same_register"] and old.ref[k]==p["donor"]
                      and old.lids[k][:4]==[p["donor"],1.,0.,0.]):continue
            for which in (("added","normal") if k==exact else ("added",)):
                xy=p[which+"_xy"]
                values=[tone(c,k,i,t,*xy,w,h) for t in PH]
                ref=tone(old,k,i,925,*xy,w,h)
                source="parts03"
                if which=="added" and exact==k:
                    source=p["batch"]
                    ref=p["observed"]
                row[which]={"xy":xy,"values":values,"before":ref,"baseline":source,
                   "closed_delta":[rnd(a-b) for a,b in zip(values[2],ref)]}
            rows.append(row)
    return rows

def checksums(label,version,linked,scan):
    base=OUT/"trials"/label
    initial=read(HERE/"parts03.freeze.json")
    need(SIGNED==hashes(HERE,SIGNED) and read(HERE/"eyes08.freeze.json")["data"]["points.json"]==digest(FOUR),"原测点变化")
    report=read(base/"receipt.json")
    need(report["rows_sha256"]==digest(base/"series.jsonl") and report["sources"]==hashes(HERE,report["sources"]),"实采表")
    controls=OUT/"revisit/parts03/controls.json"
    need(initial["present"]["controls.json"]==digest(controls),"原泪区变化")
    before=askey(read(controls)["controls"])
    c=Series(label,False)
    need(c.identity==report["captured"] and report["frames"]==len(c.records)*5 and report["states"]==len(c.records)*6,"覆盖")
    runtime=same_runtime(c,version,linked)
    seen=checks(c,base)
    old=Series("parts03",False)
    need(initial["original"]==old.identity,"原始全员版变化")
    v=H/"renderer/eyes/wide07/lids.json"
    need(old.runtime["motion/faces/lids.json"]==digest(v),"旧供图")
    old.lids=read(v)
    changes={}
    for t in PH:
        changed=[]
        for k in c.targets:
            a=old.records[k][t][1]["eyes"];b=c.records[k][t][1]["eyes"]
            need(all(a[q]==b[q] for q in COLUMNS),k+" 画幅、锚点或身份改变")
            if not np.array_equal(old.array(a),c.array(b)):changed.append(k)
        changes[str(t)]=changed
    tracking=glint_points(c,old)
    glints=revisit.glints(c)
    wet=[]
    for row in map(json.loads,(base/"series.jsonl").read_bytes().splitlines()):
        for e in row["eyes"]:
            if not e["tears"]:continue
            k,i=row["id"],e["eye"]
            wet.append({"id":k,"eye":i,"before":before[k]["eyes"][i]["tears"]["bright"],"after":e["tears"]["bright"]})
    need(len(wet)==report["tear_eyes"],"泪区数")
    if label=="eyes09":
        need((len(c.targets),len(tracking),len(glints),len(wet))==(252,16,4,8),"第九批目标数")
    swap={k:[old.ref[k],c.ref[k]] for k in c.targets if c.ref[k]!=old.ref[k]}
    out={"label":label,"runtime":runtime,"direct":seen,"phase_ms":list(PH),"sources_changed":swap,
        "changed":changes,"reference_glints":glints,"fixed_source_points":tracking,"tear_regions":wet}
    old.intact();c.intact()
    put(base/"followup.json",out,scan)
    print("时刻变化",encode({t:len(ids) for t,ids in changes.items()}),"供图变化",len(swap),"亮点数",len(tracking),"泪区数",len(wet),encode(seen))
    print(encode([(r["id"],r["added"]["values"][2],r["added"]["closed_delta"]) for r in tracking]))
    return out

def run(label,version,linked,scan,freeze,recompute):
    for s,pat in [(label,r"(eyes|parts)[0-9]{2}[a-z]?"),(version,r"wide[0-9]{2}[a-z]?"),(linked,r"blink[0-9]{2}[a-z]?|")]:
        need(re.fullmatch(pat,s),"批次名")
    if recompute:
        with contextlib.redirect_stdout(io.StringIO()):
            transitions.run(label,False,True)
            check_cheek.run(label,True)
    out=checksums(label,version,linked,scan)
    if scan:return
    base=OUT/"trials"/label
    rec=read(base/"receipt.json")
    sources=[*rec["sources"],*SIGNED,"verify_followup.py","check_cheek.py","cheek.py","revisit.py","boundaries.py",
             "guide.py","fringe.py","复测-"+label+".md"]
    files=["receipt.json","series.jsonl","check_cheek.json","viewed.json","observations.json","followup.json"]
    proof={"batch":label,"candidate":version,"reference_points":digest(FOUR),"runtime":out["runtime"],
           "sources":hashes(HERE,sources),"captures":rec["captured"],"results":hashes(base,files)}
    dest=HERE/(label+".followup.freeze.json")
    put(dest,proof,freeze)
    print(dest.name,digest(dest))

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("label")
    p.add_argument("version")
    p.add_argument("--link",default="")
    p.add_argument("--recompute",action="store_true")
    actions=p.add_mutually_exclusive_group()
    actions.add_argument("--scan",action="store_true")
    actions.add_argument("--freeze",action="store_true")
    a=p.parse_args()
    run(a.label,a.version,a.link,a.scan,a.freeze,a.recompute)
