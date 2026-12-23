"""Check the pinned evidence against the witness PCKs. Never assemble a package or change donor data."""
import argparse
import json
import sys
sys.dont_write_bytecode=True
from policy03 import f,m,require
from gates03 import read_case_deltas


def verify():
    cases=read_case_deltas()
    count,script_rows=0,0
    for key,row in cases.items():
        if "pck" in row:
            manifest=f.I/f.relative(row["manifest"])
            header=json.loads(f.pinned(manifest,row["sha256"],shared=True))
            require(header["base"]==f.PIN and header["diagnostic"] and header["publishable"] is False
                    and row["pck"]==header["pck"],key)
            changes=header["overlay"]
            if key=="combined01":
                changes={k:v["sha256"] for k,v in changes.items()}
            require(changes==row["changes"],key)
            package=m.pk.parse(f.pinned(manifest.parent/f.PACK,row["pck"],shared=True))
            require(m.MARKER in package and all(f.sha(package[k])==pin for k,pin in changes.items()),key)
            count+=1
        elif "manifest" in row:
            manifest=f.F/f.relative(row["manifest"])
            signed=json.loads(f.pinned(manifest,row["sha256"]))
            require(signed["base"]==f.PIN and
                    {k:v["sha256"] for k,v in signed["files"].items()}==row["changes"],key)
        else:
            require(key=="startup/experiment_sources",key)
            # Only the two fixed script digests were captured. Recheck their original location when requested.
            continue
        script_rows+=len(row["changes"])
    require(count==13,"missing original diagnostics")
    return {"diagnostic_packages":count,"all_rows_including_seals":script_rows,
            "startup_snapshot":cases["startup/experiment_sources"]["changes"]}


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--current-startup",action="store_true")
    args=parser.parse_args()
    evidence=verify()
    if args.current_startup:
        for k,expected in evidence["startup_snapshot"].items():
            require(f.digest(f.F/"startup/project"/k)==expected,"startup revision changed: "+k)
    print(json.dumps(evidence,sort_keys=True))
