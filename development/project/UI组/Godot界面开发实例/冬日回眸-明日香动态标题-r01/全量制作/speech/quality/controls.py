"""Prove static art, end and mute compatibility over common screen coordinates even as sampling windows move."""
import argparse,re
from frames import TMP,HERE,sha,evidence
from audit import serial,jsonl,persist
from changes import read
from tracks import crop_same
PHASES=("art","end","mute")
def confirm(old,new,run):
    p,q=TMP/old/run,TMP/new/run
    left,a=read(p);right,b=read(q)
    assert left["tools"]==right["tools"]
    common=sorted(set(a)&set(b))
    assert common
    inspect={uid for uid in common if a[uid]["roi"]!=b[uid]["roi"] or
             any(a[uid]["rgb_sha"][phase]!=b[uid]["rgb_sha"][phase] for phase in PHASES)}
    def gaps(label,metadata):
        if not inspect:return {}
        trace,rows=evidence(label)
        assert trace==metadata["inputs"]
        return {r["id"]:(r,{t:data[t] for t in PHASES}) for r,_,data in rows if r["id"] in inspect}
    src=gaps(old,left);dst=gaps(new,right);probes=[]
    assert set(src)==set(dst)==inspect
    for uid in sorted(inspect):
        l,li=src[uid];r,ri=dst[uid]
        assert l["id"]==r["id"]==uid
        detail={"id":uid,"old_window":l["roi"],"new_window":r["roi"],"states":{}}
        for phase in PHASES:
            exact,large,area=crop_same(li[phase],l["roi"],ri[phase],r["roi"])
            detail["states"][phase]={"count":area,"changed":exact,"changed10":large,
                "anchor_drift":max(abs(x-y) for x,y in zip(l["states"][phase]["center"],r["states"][phase]["center"]))}
        probes.append(detail)
    summary={"old":old,"new":new,"common":len(common),"new_only":len(set(b)-set(a)),"removed":len(set(a)-set(b)),
             "same_window_identical":len(common)-len(inspect),"overlap_compared":len(inspect),
             "different_pixels":{t:sum(v["states"][t]["changed"] for v in probes) for t in PHASES},
             "issue_ids":[z["id"] for z in probes if any(z["states"][t]["changed"] for t in PHASES)],
             "inputs":[sha(p/"manifest.json"),sha(q/"manifest.json")],
             "tools":{s:sha(HERE/s) for s in ["frames.py","controls.py","changes.py","tracks.py"]}}
    return probes,summary

if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("old");cli.add_argument("new");cli.add_argument("--run",default="");cli.add_argument("--check",action="store_true")
    cli.add_argument("--strict",action="store_true")
    a=cli.parse_args()
    assert all(re.fullmatch(r"[A-Za-z0-9_-]+(?:\+[A-Za-z0-9_-]+)*",x) for x in (a.old,a.new))
    assert re.fullmatch("[A-Za-z0-9_-]*",a.run)
    rows,summary=confirm(a.old,a.new,a.run)
    persist(TMP/a.new/a.run/("vs_"+a.old),{"control_details.jsonl":jsonl(rows),"control_summary.json":serial(summary)},a.check)
    print({k:v for k,v in summary.items() if k not in ("inputs","tools")})
    if a.strict and summary["issue_ids"]:raise SystemExit("Recorded control mismatch")
