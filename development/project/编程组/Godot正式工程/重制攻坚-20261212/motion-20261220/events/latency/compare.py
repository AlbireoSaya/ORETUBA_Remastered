"""Read-only verification of isolated first-use measurements. No Godot or source assets needed."""
import argparse
import json
import math
from pathlib import Path
from read_trace import open_case
from profile_event import base, sha, read, need, exact, PCK

PINS={
    "lab01":"cf60e955c3f7066729ffa67d60008f56d8576aafeb25fc31481324624c6167d3",
    "lab02":"c87c7e9eec589618e3f23ec447105deaa19c4ed1a7d219a50d59d3c0dc930942",
    "lab03":"2cf95be11feb6d577a2fef3e3bef8e14846b48a716e78a69e14d2d7fb4f7642f",
    "lab04":"b45f8850d4beac114252821975e8691c579109573fcd37817abefa9584854c0d",
    "lab05":"9d9f29ceb2ed20a596eba3a848a4f0003c2e3e2fc9a1468dd417f388985bb2da",
    "lab06":"710dc9da056ba081737e13cd67b683942dd2ae681f60620d34ad63175a77b029",
}
PHASES=[(0.,0.),(1.16,.28),(1.20,.64),(1.23,1.),(2.73,0.)]
MORE=[(1.04+.02*n,x) for n,x in enumerate([.02,.09,.15,.21,.37,.57,.81,.95,.84,.62,.31,.03])]
REV={"lab01":50,"lab02":50,"lab03":50,"lab04":56,"lab05":56,"lab06":56}


def ms(a,b):
    return round((b-a)/1000,3)


def frames(result,rev):
    rows=result["lab"]
    source=rows["full"]["samples"]
    plan=PHASES if rev==50 else PHASES+MORE
    need(len(source)==len(plan)==len({q["sha"] for q in source}),"repeated baseline")
    report={}
    for name,row in rows.items():
        samples=row["samples"]
        key=[0,4] if name=="plain" else list(range(len(plan)))
        need([v["n"] for v in samples]==key,"wrong phases or order")
        diff=[]
        for v in samples:
            n=v["n"]
            need(abs(v["t"]-plan[n][0])<.000001 and abs(v["close"]-plan[n][1])<.000001,"different time/closure")
            need(v["equal"]==(v["sha"]==source[n]["sha"]),"raw byte and measured digest disagree")
            need(row["bound"]<=v["start"]<=v["pre"]<=v["post"]<=v["readback"],"invalid timing")
            if not v["equal"]:
                diff.append({"slot":n,"observed":v.get("delta")})
        report[name]=dict(first_ms=ms(row["start"],samples[0]["post"]),draw_ms=ms(samples[0]["pre"],samples[0]["post"]),
                          next_ms=[ms(v["pre"],v["post"]) for v in samples[1:]],count=len(key),different=diff)
    del report["full"]["different"]
    return {"samples":len(plan),"hashes":[q["sha"] for q in source],"probes":report,
            "comparisons":sum(v["count"] for k,v in report.items() if k!="full"),
            "unequal":sum(len(v.get("different",[])) for v in report.values())}


def blanks(result,seat):
    rows=result["blanks"]
    names=[x["variant"] for x in rows if x["cycle"]==0]
    need(names==["minimal","plain","typical","custom","styles","legacy","reference"] and
         [p["variant"] for p in rows]==names*2,"unexpected blank programs")
    start=seat["terminal"]["creation_time"]/1e7-11644473600
    samples=seat["samples"]
    def observation(row):
        when=row["unix"]-start
        sample=min(samples,key=lambda r:abs(r[0]-when))
        return {"rss":sample[1],"private":sample[2],"cpu":sample[3],"offset_ms":round((sample[0]-when)*1000,2),
                "render_memory":{k:v for k,v in row.items() if k!="unix"}}
    measured={}
    for k in names:
        cuts=[x for x in rows if x["variant"]==k]
        need([c["cycle"] for c in cuts]==[0,1] and all(x["start"]<=x["canvas"]<=x["post"] for x in cuts),k)
        measured[k]={"first_ms":ms(cuts[0]["start"],cuts[0]["post"]),
                     "draw_ms":[ms(r["pre"],r["post"]) for r in cuts]}
    return {"programs":measured,"aggregate_ms":[round(sum(measured[k]["draw_ms"][n] for k in names[1:-1]),3) for n in (0,1)],
            "before_cohorts":observation(rows[1]["before"]),"after_cohorts":observation(rows[5]["after"]),
            "after_reference":observation(rows[6]["after"]),"after_free":observation(result["after_blank"]),
            "note":"Empty 2x2 geometry. Program retention, not measured picture quality. Memory counters include host."}


def verify(names):
    sets={}
    refs={}
    for name in names:
        pin,run,seat,result=open_case(name)
        need(run["probe"]==PINS[name] and run["pck"]==PCK and not seat["faults"],"wrong diagnostic")
        rev=REV[name]
        if name=="lab04":
            report=blanks(result,seat)
        else:
            report=frames(result,rev)
            need(refs.setdefault(rev,report["hashes"])==report["hashes"],"different baseline rasters in one revision")
        sets[name]=dict(receipt=pin,revision=rev,data=report)
    return sets


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("names",nargs="+",choices=list(PINS))
    cli.add_argument("--brief",action="store_true")
    args=cli.parse_args()
    output=verify(args.names)
    for name,r in output.items():
        record=r["data"]
        if args.brief and name!="lab04":
            print(name,r["receipt"],record["comparisons"],record["unequal"],{k:row["draw_ms"] for k,row in record["probes"].items()})
        else:
            print(json.dumps({name:r},ensure_ascii=False,indent=2))
