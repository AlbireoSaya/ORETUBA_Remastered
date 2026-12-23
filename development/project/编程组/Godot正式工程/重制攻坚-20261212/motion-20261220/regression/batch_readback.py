"""Offline review of signed trials. No engine, images or play data written. The optional receipt is a new JSON file."""
from __future__ import annotations
import argparse
from pathlib import Path

import readback
import relay_readback
import regress as base
from regress import WORK,HERE,read,sha,need,exact,emit,leaf


def take(case,record,checked):
    evidence={}
    for name,segment in record["runs"].items():
        frames=segment["frames"]
        note=checked["runs"][name]
        clocks=[]
        for r in frames:
            c=r["clock"]
            if c.get("on") and c.get("site")=={"otr":10972,"mixed":9148,"filter":3668,"reverse":3864}[case]:
                clocks.append(c)
        side=250 if case in ("filter","reverse") else 150
        shown=[s["elapsed"] for s in clocks]
        direct=record["runs"]["direct"]["frames"]
        destination=direct[-1]["where"][-1]
        settled=[r for r in frames if r["where"][-1]==destination and not r["clock"].get("on")]
        native=[]
        for c in clocks:
            if case=="otr":
                native.append(c["from"]==21 and c["to"]==22 and c["overlay"] and not c["fault"] and
                              all(q["a"]["display"]==q["b"]["display"]==q["expected"] for q in c["dual"]))
            elif case=="mixed":
                native.append(c["phase"] is not None and c["draw"] is not None and abs(c["draw"]-c["phase"])<.0001
                              and c["age"]==c["elapsed"] and c["pose"]==c["index"] and c["threshold"]==150)
            else:
                pages=c["filter_pages"]
                native.append(len(pages)==2 and c["pages"]==2 and c["age"]==c["elapsed"] and c["pose"]==c["index"] and
                              c["draw"] is not None and c["phase"] is not None and abs(c["draw"]-c["phase"])<.0001
                              and sorted(len(p["children"]) for p in pages)==[1,2])
        trailing=[[r["frame"],a["id"],a["target"],a["wait"]] for r in settled for a in r["actors"] if a["pending"] or a["wait"]>0]
        cover_ms=(settled[-1]["ms"]-settled[0]["ms"]) if settled else 0
        positions=[f for f in frames if f["where"][-1]==destination and f["voice"].get("playing")]
        streams={(r["voice"].get("stream"),r["voice"].get("start")) for r in positions}
        evidence[name]={"body":destination,"frames":len(frames),"before_ms":[x for x in shown if 0<=x<side],
                  "after_ms":[x for x in shown if x>=side],"pose_correct":note["internally_consistent"] if clocks else None,
                  "native_consistency":all(native) if clocks else None,"tail_ms":round(cover_ms,3),
                  "tail_order":note["terminal"],"delayed":trailing,"active_streams":len(streams),
                  "released":not frames[-1]["bindings"] if not frames[-1]["actors"] else None}
    slots={}
    for slot,recorded in record["saved"].items():
        fields=("duration","site","elapsed","active","where","layers","background")
        slots[slot]={"restored":recorded.get("restored"),"original_ms":recorded["elapsed"],
            "equivalent":all(recorded.get(field)==recorded.get("read",{}).get(field)
                             ==recorded.get("after_wire",{}).get(field) for field in fields)}
    return {"timing":evidence,"slots":slots,"total_images":len(checked["images"]),
            "released_to_title":record["released"],"fast_accepted":record["fast_accepted"]}


def summarize(label):
    folder=exact(WORK/label,WORK)
    run=read(folder/"run.json")
    case=run["case"]
    job,body,summary,digest=readback.sealed(label,case)
    base.terminal_ok(read(job/"seat.json"))
    need(sha(exact(folder/"probe.gd",folder))==run["probe"]==run["checks"]["trial"]["generated"],"probe mismatch")
    output={"case":case,"pck":run["pck"],"version":run["version"],"receipt":digest,"probe":run["probe"]}
    if case=="duet":
        output["story"]=relay_readback.assessment(label,relay_readback.sleeve())
        for key in ("scope_checks","after_title"):
            if key in summary:output[key]=summary[key]
        if "after_title" in summary:
            article=summary["after_title"]
            need(article["file"]==sha(exact(job/"actors-qa.json",job)) and article["prior"]==sha(job/"result.json") and
                 article["script"]==sha(exact(folder/"host/actors_qa.gd",folder/"host")),"later actor records")
    elif case=="handoff":
        groups={}
        for name,entry in summary["takes"].items():
            subject=exact(job/(name+".json"),job)
            need(sha(subject)==entry["take_sha256"]==body["takes"][name]["sha256"],name)
            need(all(sha(exact(job/fn,job))==pin for fn,pin in entry["images"].items()),"sample inventory")
            groups[name]=take(name,read(subject),entry)
        output["groups"]=groups
    elif case in ("talk","restores","journey"):
        for name,entry in summary.items():
            need(sha(exact(job/(name+".json"),job))==entry["sha256"]==body["frozen"][name],name)
            for fn,pin in entry["analysis"].get("pictures",{}).items():
                need(sha(exact(job/fn,job))==pin,"sample inventory")
        output["groups"]=summary
    elif case in ("edge","side","full","rewind","choices","event","vita"):
        output["assessment"]=summary
    else:
        raise ValueError("Use the original case-specific viewer for "+case)
    return output


def describe(label,report):
    print(label,report["receipt"][:12],report["version"])
    if report["case"]=="handoff":
        for name,group in report["groups"].items():
            print(name,[(t,d["pose_correct"],d["native_consistency"],len(d["delayed"]),d["tail_ms"]) for t,d in group["timing"].items()])
    if "story" in report:
        print({t:[v["cut_samples_valid"],v["sleeve_endpoints"],len(v["delayed"])] for t,v in report["story"]["runs"].items()})
    if report["case"] in ("talk","restores","journey"):
        for tag,row in report["groups"].items():
            result=row["analysis"]
            print(tag,result.get("all_observed",result.get("observations",list(result))))
    if report["case"] in ("full","edge","side"):
        print([(k,v.get("correct_sides",v.get("native"))) for k,v in report["assessment"]["cases"].items()])


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("labels",nargs="+",type=leaf)
    cli.add_argument("--out",type=leaf)
    opts=cli.parse_args()
    result={"script":sha(Path(__file__)),"runs":{}}
    for label in opts.labels:
        row=summarize(label)
        describe(label,row)
        result["runs"][label]=row
    if opts.out:
        dst=WORK/(opts.out+".json")
        emit(dst,result)
        need(read(dst)==result,"readback")
        print(dst.name,sha(dst))


if __name__=="__main__":
    main()
