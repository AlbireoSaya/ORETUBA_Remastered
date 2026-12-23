"""Recheck recorded OT timings in either order and compare the approved AI_07 raster receipts."""
import argparse
from pathlib import Path
import json
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import compare
import read_trace
from early import timeline
from profile_event import base, WORK, exact, need, read, sha, event

R59=base.I.parent/"speech/release/eventtrial59/probe.json"
PINS=[
    read_trace.COLD_SHA,read_trace.WARM_SHA,
    "31825fe75f9b53a1e1753be429878566120c0f863c3b0875a4fb2f6abb2cd78e",
    "0c23b83d11c7fe5e08757d31a198ef2ae9cb614ad6d993a95ff632831e636c32",
    "5d8fa2336243814497a8a758ef2e7c98ea29e3c77381563d47db0a8a9cfeebe1",
    "c359dfd83c57c1a62e623a24c678d9cbc86699cf26efb83416ae6b907cf1a695",
    "992b8a13d850057a8122b5f2fca944d9f9a204967c3cecae153829739b96eba3",
]
PHASES={f"phase{i+1:02}":pin for i,pin in enumerate(PINS)}
REF="ab5b0a186a9ac946bda82565af32a341f9b7a99f5b499b5e1e6db267c286b5a5"


def reference():
    need(sha(exact(R59))==REF,"R59 comparison changed")
    r=read(R59)["details"]["event"]["switches"]["art_compare"]
    need(r["sha256"]==event.IMAGE and r["id"]=="cg:ai_07" and r["rect"]==[0,0,800,600]
         and r["size"]==[1600,1200] and not r["input_mips"] and not r["hdr2d"]
         and r["renderer"]["get_current_rendering_method"]=="gl_compatibility","R59 geometry")
    need(len(r["samples"])==len(compare.PHASES),"R59 phase count")
    for n,(t,c) in enumerate(compare.PHASES):
        row=r["samples"][n]
        need(row["n"]==n and row["format"]==5 and row["bytes"]==7680000
             and abs(row["t"]-t)<.000001 and abs(row["close"]-c)<.000001,"R59 phase mismatch")
    return [row["sha"] for row in r["samples"]]


def ordered(label):
    r=timeline.reconstruct(label)
    if label in PHASES:
        need(r["seal"]==PHASES[label] and r["observer"]==timeline.OBS,"receipt binding")
    else:
        need(r["observer"]==timeline.CANCEL and r["invalidation"] is not None,"missing cancellation")
    # The historical check requires voice before the mesh post. Preserve and report that result.
    try:
        old=read_trace.timings(label)
    except RuntimeError as error:
        need(str(error)=="cannot establish start of original voice" and r["order"]=="mesh-before-voice",
             "unexplained failure in original checker")
        prior={"unsupported_order":str(error)}
    else:
        need(old["receipt"]==r["seal"] and old["at81_to_text_ms"]==r["from_81_to_text_ms"]
             and old["phase_ms"]["mesh_frame"]==r["mesh_ms"] and old["voice"]["overlap_frames"]==r["status"]["voice_draws"],
             "old/new measurement mismatch")
        # Two callbacks on the same AudioStreamPlayer, both stamped by the real observer.
        prior={"relative_to_voice_node_ms":old["phase_ms"]["voice_node_to_text"]}
        need(abs(prior["relative_to_voice_node_ms"]-r["voice_node_to_text_ms"])<1.,"different audio callback")
    seq=r["sequence_ms"]
    if r["version"]=="combined-eventbench02":
        need(r["order"]=="mesh-before-voice" and seq["mount"][0]==seq["mesh_post"][0]<seq["voice_added"][0]==seq["text"][0]
             and r["status"]["voice_active_at_text"] and r["status"]["voice_draws"]>0,"C synchronization not established")
    return dict(r,legacy=prior)


def history(labels):
    need(sha(exact(HERE.parent/"early/timeline.py"))=="937d648f6d2a62545608ba257870d23bd4c897538a57c30b1a4ade784a04f3f5"
         and sha(exact(HERE.parent/"compare.py"))=="a17b909e48506aa410cbe65915cb24f2821d57a98822659e36180193de41ce4f",
         "replay source drift")
    ref=reference()
    clocks=[ordered(label) for label in PHASES]
    if "cancel01" in labels:
        clocks.append(ordered("cancel01"))
    labs=compare.verify(["lab01","lab02","lab03"]+[n for n in labels if n.startswith("lab")])
    report={}
    for name,run in labs.items():
        if name=="lab04":
            report[name]=run
            continue
        detail=run["data"]
        same=[i for i,h in enumerate(detail["hashes"][:5]) if h==ref[i]]
        report[name]=dict(receipt=run["receipt"],revision=run["revision"],r59_equal_positions=same,
                          comparisons=detail["comparisons"],unequal=detail["unequal"],timings=detail["probes"])
    return dict(schema="events-time-and-pixels/1",reference=REF,clocks=clocks,labs=report)


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("labels",nargs="*",help="Optional completed cancel01, lab04, lab05, lab06")
    cli.add_argument("--details",action="store_true")
    args=cli.parse_args()
    need(set(args.labels)<={"cancel01","lab04","lab05","lab06"} and len(set(args.labels))==len(args.labels),"unknown or duplicate recording")
    result=history(args.labels)
    if args.details:
        print(json.dumps(result,ensure_ascii=False,indent=2))
    else:
        print("case order startup>text 81>text max-gap mesh text voice>text overlap legacy cancellations")
        for r in result["clocks"]:
            print(r["case"],r["order"],*[r[k] for k in ("engine_to_text_ms","from_81_to_text_ms","max_draw_gap_ms","mesh_ms",
                  "text_ms","voice_node_to_text_ms")],r["status"]["voice_draws"],r["legacy"],r["invalidation"])
        for name,r in result["labs"].items():
            if name=="lab04":
                print(name,"no pictures",r["data"]["aggregate_ms"],r["data"]["programs"])
            else:
                print(name,r["receipt"],r["comparisons"],r["unequal"],"R59",r["r59_equal_positions"],
                      {k:v["draw_ms"] for k,v in r["timings"].items()})
