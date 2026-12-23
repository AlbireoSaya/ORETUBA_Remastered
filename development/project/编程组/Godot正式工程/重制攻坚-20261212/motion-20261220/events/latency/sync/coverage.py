"""Recheck paired eye shaders and their actual relation to the formal admitted surfaces."""
from pathlib import Path
from collections import Counter,defaultdict
import argparse
import hashlib
import json
import statistics

import build
import special
import special63
import survey
from profile_event import read, exact, sha, need, base

HERE=Path(__file__).resolve().parent
PLAN="38778341371634fb1df1f22d3a65bb34836c6542556e7463311c52d69fdd5d9b"
TRIALS={
    62:("c770593804a0869dc55585be6f32a496717929e8702828ea8c14fa78ab870377","279fa1543aaf126bf2422e62862d2fa5ac5c8f2f2a1a0f84041759f17b77c9c3",special),
    64:("1baab62d1c5a8081a6410b18fa409f5088dbd6c16eab6e72d08bdecbb80feb80","ef5a0c7fecf9a385c26197db00624204b73faae15494426a753cea0506fe03b6",special63),
}
PHASES=[(0.,0.),(1.08,.15),(1.16,.28),(1.18,.47),(1.20,.64),(1.23,1.)]


def trial(number):
    stamp,source,builder=TRIALS[number]
    root=survey.R56.parent/str(number)
    live=base.I.parent/"speech/release"/("eventtrial"+str(number))
    need(sha(exact(root/"verified.json"))==stamp,"trial receipt")
    verified=read(root/"verified.json")
    for folder,group in [(root,"inputs"),(live,"stage")]:
        need(all(sha(exact(folder/name,folder))==pin for name,pin in verified[group].items()),"recorded files")
    part,setup=builder.source()
    need(hashlib.sha256(part).hexdigest()==verified["source"]==source and
         (root/"candidate.gd").read_bytes().count(part)==1,"wrong comparator")
    r=read(live/"probe.json")
    detail=r["details"]["event"]
    paired=detail["switches"]["paired"]
    rows=paired["cases"]
    n=9 if number==62 else 35
    need(not r["errors"] and detail["ok"] and not detail["failures"] and
         detail["count"]==n==len(rows)==len(set(c["id"] for c in rows)) and
         paired["pairs"]==n*len(PHASES)==verified["exact"]==verified["verified"] and not paired["different"],"missing comparison")
    need(paired["source"]==setup["DEPS"] and paired["renderer"]=="gl_compatibility"
         and paired["adapter"]=="AMD Radeon RX 5600 XT","device or source changed")
    starts={}
    draws=defaultdict(list)
    mapping={}
    for row,entry in zip(rows,setup["KEYS"],strict=True):
        key=row["variant"]
        need(all(row[k]==v for k,v in entry.items()) and row["shader"]==setup["H"][key],"dispatch or geometry")
        first=row["samples"][0]
        starts.setdefault(key,[row["n"],first["original_us"],first["derived_us"]])
        mapping[row["id"]]={"trial":number,"id":row["n"],"curve":key}
        for sample,(moment,close) in zip(row["samples"],PHASES,strict=True):
            need(sample["equal"] and sample["original"]==sample["derived"] and len(bytes.fromhex(sample["derived"]))==32
                 and abs(sample["t"]-moment)<1e-6 and abs(sample["close"]-close)<1e-6,"different full raster")
            if close:
                draws[key].append(sample["derived_us"])
        need(len({p["original"] for p in row["samples"]})==len(PHASES),"static samples")
    return {"verified":stamp,"probe":sha(live/"probe.json"),"inputs":setup["DEPS"],"pairs":paired["pairs"],
        "first_us":starts,"subsequent_median_us":{k:statistics.median(v) for k,v in draws.items()},
        "total_original_first_us":next(iter(starts.values()))[1],"sum_derived_first_us":sum(a[2] for a in starts.values()),
        "max_derived_first_us":max(a[2] for a in starts.values()),"cases":mapping}


def run():
    need(sha(exact(HERE/"manifest.json"))==PLAN,"wrong sync plan")
    results={n:trial(n) for n in TRIALS}
    need(not set(results[62]["cases"])&set(results[64]["cases"]),"overlap")
    measured=results[62]["cases"]|results[64]["cases"]
    links=read(build.compose.SEALED/"links.json")
    cards=read(build.compose.SEALED/"index.json")["items"]
    family=survey.stats(survey.R56.parent/"63/surface.gd")["ids"]
    forms=defaultdict(list)
    calls=Counter()
    exact_profiles=set()
    routes=Counter()
    seen=Counter()
    thresholds=Counter()
    for group in ("story","gallery"):
        for label,e in links[group].items():
            key=e["id"]
            cohort="plain" if e["mode"]=="breath" else family[key]
            if cohort in ("plain","typical"):
                continue
            need(key in measured and measured[key]["curve"]==cohort,"unknown calibration "+key)
            ref=cards[key]
            raster=e.get("image",e)
            image=raster.get("sha",raster.get("sha256"))
            pid=(key,image,tuple(raster["size"]),tuple(e["rect"]))
            forms[pid].append((group,label))
            is_same=(image==ref["sha256"] and raster["size"]==ref["size"] and ref["rect"]==e["rect"])
            if is_same:
                exact_profiles.add(pid)
            route=e.get("request",{}).get("source","gallery")
            routes[route+"/"+cohort]+=1
            calls[cohort]+=1
            seen["same asset and rect" if is_same else "different rect" if ref["rect"]!=e["rect"] else
                 "different dimensions" if raster["size"]!=ref["size"] else "different bytes"]+=1
            candidate=(route=="OT" and e.get("request",{}).get("role")=="named_cg_or_overlay")
            thresholds["eligible OT request only" if candidate else "other story" if group=="story" else "viewer"]+=1
    need(len({p[0] for p in forms})==41 and len(forms)==50 and sum(calls.values())==78 and
         sum(map(len,(forms[p] for p in exact_profiles)))==28,"formal count drift")
    return {"paired":results,"formal":{"entries":dict(calls),"distinct_profiles":len(forms),"matched_profiles":len(exact_profiles),
        "entry_geometry":dict(seen),"routes":dict(routes),"registration":dict(thresholds),
        "limit":"Trials compare matched plates only. An ID does not validate all formal textures, draw order, clocks or route execution."}}


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--details",action="store_true")
    options=cli.parse_args()
    output=run()
    if not options.details:
        for rec in output["paired"].values():
            for key in ["cases","inputs","probe"]:
                del rec[key]
    print(json.dumps(output,indent=2,ensure_ascii=False))
