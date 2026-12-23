"""Extend relay01 with a real button, Ctrl and a paused save return. No synthetic progress or script substitutions."""
from __future__ import annotations
import argparse
import hashlib
from pathlib import Path

import combined
import isolate
import relay
import regress as base
from regress import HERE,need,sha,exact

PART=HERE/"guard.gdpart"


def source():
    need(sha(HERE/"relay.py")=="2b53eaf9fc746f126df39e640a6e959bd5115e03e184a9b9dcb1f8b37decbba0" and
         sha(relay.EXTRA)=="bf500e871e4825a256bfb7491a92b7ce4ecbe58304ca82d78ca5d28be4163efa","signed relay")
    original=relay.source()
    need(hashlib.sha256(original).hexdigest()=="e35f9717cd57bef38acee7f76c431b0d44271e7a75a1243ef4d8fb49371e820e","exact template")
    changes=[
        ('\tvar row:=_relay_state()\n','\tvar row:=_relay_state()\n\tif _checking_inputs:row.policy=_policy_sample()\n'),
        ('\t\tif _at_target<0:_at_target=now\n','\t\tif _at_target<0:_at_target=now\n\t\tif _checking_inputs:_first_target(row)\n'),
        ('\tgame.state_changed.disconnect(_trace_state)','\tif not await _accepted_passes():return\n\tgame.state_changed.disconnect(_trace_state)'),
    ]
    text=original.decode("utf8")
    for before,after in changes:
        need(text.count(before)==1,"unexpected probe")
        text=text.replace(before,after)
    result=text.encode("utf8")+b"\n"+PART.read_bytes()
    need(result.count(b".save_png(")==1,"inherited scan only")
    return result


def verify(job,v):
    summary=relay.inspect(job,v)
    observed={}
    for name in ("button","ctrl"):
        evidence=v["inputs"][name]
        rows=v["runs"][name]["frames"]
        target=next(r for r in rows if r["frame"]==evidence["at_draw"])
        released=[r for r in rows if r["frame"]>target["frame"]]
        need(released and target["where"][-1]=="line-942","replay ended prematurely")
        held=[r["policy"] for r in rows if r["policy"]["fast"] or r["policy"]["seeking"]]
        observed[name]={"accepted":evidence["accepted"],"held":len(held),
            "held_stock_or_live":sum(bool(p["stock"]) or p["live"] for p in held),
            "held_extra_cut":sum(bool(p["cut"]) for p in held if name=="ctrl" or p["kind"]!="action"),
            "release_frame":target["frame"],"after_frame":released[0]["frame"],
            "end_hold":evidence["done"]["ctrl"],"after_pose":released[0]["clock"].get("pose"),
            "after_phase":released[0]["clock"].get("draw"),
            "native_samples":len(summary["runs"][name]["sampled"]),
            "single_pose_when_active":summary["runs"][name]["internally_consistent"]}
    summary["physical_input"]=observed
    if v.get("suspension"):
        p=v["suspension"]
        frozen=[p[k] for k in ("open","middle","end")]
        resume=p["resumed"]
        summary["navigation"]={"interval_ms":(frozen[-1]["at"]-frozen[0]["at"])/1000,
            "frozen_ms":[r["clock"]["elapsed"] for r in frozen],
            "layer_alphas":[[l["alpha"],l["own"]] for l in frozen[0]["layers"].values()],
            "layers_unchanged":all(r["layers"]==frozen[0]["layers"] for r in frozen),
            "paused":all(r["overlay"] and r["paused"] and not any((r["live"],r["stock"],r["cut"])) for r in frozen),
            "resumed_ms":resume["clock"]["elapsed"],"old_elapsed_before_jump":p["before_jump"]["clock"]["elapsed"],
            "return_inactive":all(r["where"][-1]=="line-938" and not r["clock"]["on"] and not r["clock"]["overlay"]
                                  for r in (p["returned"],p["end_jump"])),
            "released":p["end_jump"]["stock_layers"]==0}
    return summary


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label",type=base.leaf)
    cli.add_argument("version",type=base.leaf)
    cli.add_argument("sha")
    cli.add_argument("--delta",required=True)
    cli.add_argument("--mode",choices=("live","off"),default="live")
    cli.add_argument("--scheduled",action="store_true")
    a=cli.parse_args()
    a.case="duet"
    checks=isolate.configure()
    checks["scene"]=relay.inputs(a.case)
    content=source()
    combined.parse_gd(content)
    checks["trial"]={p.name:sha(exact(p)) for p in (Path(__file__),HERE/"relay.py",HERE/"isolate.py",HERE/"combined.py",relay.EXTRA,PART)}
    checks["trial"]["generated"]=hashlib.sha256(content).hexdigest()
    pack,side=combined.candidate(a.version,a.sha,a.mode,a.delta)
    if a.label=="audit":
        print(checks["trial"])
        return
    job,r=relay.launch(a,content,checks,pack,side)
    result=verify(job,r)
    isolate.close(job,result)
    print("GUARD",result["physical_input"],result.get("navigation"))


if __name__=="__main__":
    main()
