"""Read-only reconstruction of the permitted special-eye profiles and sampled costs."""
import argparse
from collections import Counter,defaultdict
import importlib.util
import json
from pathlib import Path
import sys
import inventory as inv
import programs
import coverage
from profile_event import need,sha,read,exact,WORK

R65="e6540b5237d23c92384584a68017d8b59bd3bfc3b198969d0d87a1228e5abad9"
DISPATCH="9b41d1ecbdc1a6fd38e4ef2567f8008cd45a65f3f04841b3f4278d83146ad440"
PROBE="aceb8442834e1704a1d432d6e078ea030ec15cf6f5afe214104951c1aba57cf6"
OBSERVER="c0657e6e2e2b477c147bc16a92eac65622d7a6518fd6486ad81fe2cd9da40c57"

def verify_trial():
    need(Path(coverage.__file__).resolve()==inv.SYNC/"coverage.py","different trial reader")
    runs=coverage.run()["paired"]
    root=inv.survey.R56.parent/"65"
    live=inv.base.I.parent/"speech/release/eventtrial65"
    need(sha(exact(root/"verified.json"))==R65 and sha(exact(root/"dispatch.json"))==DISPATCH,"R65")
    checks=read(root/"verified.json")
    for directory,group in ((root,"inputs"),(live,"stage")):
        need(all(sha(exact(directory/path,directory))==v for path,v in checks[group].items()),group)
    dispatched=read(root/"dispatch.json")
    raw=read(live/"probe.json")["details"]["event"]
    need(raw["ok"] and raw["count"]==242 and not raw["failures"] and not checks["drift"] and
         checks["checks"]==dict(exit=242,poses=1936,outside=528,wire=7,peak_rgb=442,control_rgb=442,critical=455,extra=5),
         "R65 inspection")
    _,src,_,_=inv.build.validate(inv.special63.R63)
    template=inv.build.once(src.read_text("utf8"),'#include "res://routes/eyes/skin.gdshaderinc"',programs.SKIN.read_text("utf8"))
    variants=inv.special.shaders(template)
    need(dispatched["index"]==inv.build.compose.INDEX and dispatched["skin"]==sha(programs.SKIN)
         and dispatched["source"]=={"surface.gd":inv.special63.R63[1],"paper.gdshader":inv.special63.R63[2]}
         and all(dispatched["programs"][k]==inv.build.digest(v) for k,v in variants.items()),"program identity")
    ledger=[json.loads(line) for line in (live/"event.jsonl").read_bytes().splitlines()]
    need(len(ledger)==len(dispatched["registry"])==242,"trial coverage")
    reference={row["id"]:row for row in ledger}
    for row,measured in zip(dispatched["registry"],ledger,strict=True):
        need(not measured["failures"] and all(row[k]==measured[k] for k in ["id","n","sha256"])
             and row["kind"]==measured["dispatch"],"trial identity")
    cases=runs[62]["cases"]|runs[64]["cases"]
    for key,v in cases.items():
        need(reference[key]["dispatch"]==v["curve"] and reference[key]["n"]==v["id"],key)
    source=read(inv.RAW/"index.json")["items"]
    phases=raw["switches"]["categories"]
    observed=defaultdict(list)
    for record in phases:
        group=record["kind"]
        if group not in ("styles","legacy","custom"):continue
        need(record["id"] in reference and source[record["id"]]["sha256"]==reference[record["id"]]["sha256"]
             and record["visible_us"]>=record["settle_us"]>0,"entry time")
        observed[record["id"]].append([group,record["visit"],record["visible_us"]])
    return {"trial":R65,"r62_64_count":sum(r["pairs"] for r in runs.values()),
        "pair_draw_first_us":{str(n):r["first_us"] for n,r in runs.items()},
        "trial_stage_us":dict(observed),
        "special_bytes":{k:len(v.encode("utf8")) for k,v in variants.items() if k!="typical"}},cases


def evaluate(label=None):
    plans=inv.plan()
    records=inv.runtime(plans)
    timing,cases=verify_trial()
    permitted={}
    if label:
        path=exact(inv.HERE/"run.py")
        need(sha(path)==PROBE,"projection reader")
        spec=importlib.util.spec_from_file_location("official_projection_probe",path)
        run=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(run)
        need(Path(run.__file__).resolve()==path and inv.base.leaf(label).startswith("projected"),"replay only")
        source,rows,checks=run.source()
        need(rows==records and checks["observer"]==OBSERVER,"different sample")
        report=run.replay(label,source,rows,checks)
        timing["projection"]={"receipt":sha(WORK/label/"complete.json"),"summary":report}
        permitted={(r["id"],r["sha"]):r for r in records if r["n"] in report["proven"]}
    links=read(inv.RAW/"links.json")
    table=read(inv.RAW/"index.json")["items"]
    by_source=defaultdict(Counter)
    groups=defaultdict(Counter)
    allowed={}
    cold_sources=defaultdict(set)
    for profile in plans:
        kind=profile["variant"]
        visible=profile["sha"]
        key=profile["id"]
        need(cases[key]["curve"]==kind,"prior drawing")
        certified=profile["decision"]=="trial" or (key,visible) in permitted
        selected=kind if certified else "full"
        if certified:
            need(visible not in allowed and table[key]["sha256"]==profile["original"],"duplicate texture mapping")
            allowed[visible]={"id":key,"original":profile["original"],"size":profile["size"],"rect":profile["rect"],"program":kind}
        for domain,label_key in profile["links"]:
            row=links[domain][label_key]
            owner=row.get("request",{}).get("source","gallery")
            need(row["mode"]=="motion" and row["id"]==key and row["rect"]==profile["rect"],"row drift")
            by_source[owner][selected]+=1
            groups[profile["decision"]][selected]+=1
            cold_sources[owner].add(selected)
    total=sum(by_source.values(),Counter())
    need(sum(total.values())==78 and len(allowed)==16+len(permitted) and groups["held"]=={"full":28},"coverage")
    need(not any(r["sha"] in allowed for r in plans if r["decision"]=="held"),"no unlicensed profile")
    result={"timing":timing,"entry_choices":dict(total),"by_origin":dict(by_source),"by_receipt":dict(groups),
        "distinct_approved":len(allowed),"approval_sha256":inv.token(allowed),
        "classes_by_domain":{owner:sorted(v) for owner,v in cold_sources.items()},
        "limit":"Counts are possible entries, not visits. Timings from independent devices/runs must not be added as a predicted play time."}
    return result,allowed


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("projected",nargs="?")
    args=cli.parse_args()
    summary,_=evaluate(args.projected)
    print(json.dumps(summary,ensure_ascii=False,indent=2))
