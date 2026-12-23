"""No engine or candidate. Verify both coordinates and the caller's register against real sources."""
from pathlib import Path
import copy,sys
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import domain09 as d
from context09 import require,f,read_parent


def run():
    actual,groups=d.crosscheck(read_parent()[1])
    d.verify_records(actual,actual,groups)
    failures={}

    def must_fail(tag,wrong,why):
        try:
            d.verify_records(wrong,actual,groups)
        except ValueError as exc:
            require(why in str(exc),"unexpected failure "+tag+" "+str(exc))
            failures[tag]=str(exc)
            return
        raise ValueError("unrejected "+tag)

    for key in sorted(d.EXCLUDED):
        must_fail(key,actual|{key:actual["portrait:kob03b"]},"extra formal portrait")
    for key in sorted(d.SOCKETS):
        for side in ("0","1"):
            must_fail(key+"/drop"+side,actual|{key:{side:actual[key][side]}},"extra eye")
            for position in range(4):
                bad=copy.deepcopy(actual[key])
                bad[side]["mark"][position]=9999
                must_fail(key+"/"+side+"/large"+str(position),actual|{key:bad},"outside target canvas")
    # A point can be in the target but outside the registered donor or its crop.
    key="portrait:kob07h"
    for name,x,reason in [("right_map",0,"outside closed canvas"),("crop",50,"donor window"),
                          ("stale_pair",209.21,"changed registered"),("left_to_right",360,"wrong eye side")]:
        bad=copy.deepcopy(actual[key])
        bad["0"]["mark"][0]=x
        must_fail(name,actual|{key:bad},reason)
    for key in sorted(d.MONO):
        bad=copy.deepcopy(actual[key])
        bad["1"]["slot"]=1
        must_fail(key,actual|{key:bad},"render slot")
    key="portrait:extra_hiy_024_v1204"
    bad=copy.deepcopy(actual[key])
    bad["1"]["map"][0]=1
    must_fail("wrong scale",actual|{key:bad},"placement")
    key="portrait:kob03b"
    bad=copy.deepcopy(actual[key])
    bad["0"]["donor"]="portrait:kob08c"
    must_fail("wrong donor",actual|{key:bad},"donor or placement")
    return {"source":d.PIN,"actor_domain":d.ACTOR_PIN,"records":f.sha(f.canonical(actual)),
            "new_points":75,"prior_left":sorted(d.LEFT),"mono":sorted(d.MONO),"rejected":failures}


if __name__=="__main__":
    report=run()
    print(report["records"],len(report["rejected"]),f.sha(f.canonical(report)))
