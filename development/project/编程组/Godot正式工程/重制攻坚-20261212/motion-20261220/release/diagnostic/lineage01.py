"""Read the immutable diagnostic archive by its parent chain. Never fetch live module sources."""
import argparse
import json
import sys
from pathlib import Path
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"tools04"))
from context04 import f,m,a,require,gates
import publication

CASES=[
 ("combined03",None,None,"f7d1f75e13945736714b65d135e2dae2b7dee74b7a34a86e34e25ac4433567bf"),
 ("combined04","combined03",1,"9bcace4450e82fe06cbec8450cc0336b85d3c7ac0f6c85ff137d9b8bdbdf9529"),
 ("combined05","combined04",18,"276343df4c4663f11f873ec3cf06e9e4413f7db39a0b5094eabc3b689c16020b"),
 ("combined06","combined05",2,"c26d1a7dba33de5f83573919d22bd944ffff4ab0ec7c72c03bb390686fc8e742"),
 ("combined-eventbench01","combined04",5,"d3900d24770db2d2aa74cf8b529be7c64581021e81ea0611b7ed6a7bdfb315fc"),
 ("combined-eventbench02","combined-eventbench01",1,"311043f92ceaadc711b8ff1954bf31b8cbc5badd478ae9233c1ab416269037a9")]
OWNERS={"combined04":{"performance"},"combined05":{"bridge","actors"},"combined06":{"bridge","performance"},
        "combined-eventbench01":{"events"},"combined-eventbench02":{"events"}}


def refuse(fn):
    try:
        fn()
    except (ValueError,AssertionError):
        return True
    raise ValueError("diagnostic accepted")


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument("--record",action="store_true")
    args=cli.parse_args()
    sources,rows={},{}
    _,base=m.snapshot()
    for label,parent,n,pin in CASES:
        path=f.RUNS/label
        d=json.loads(f.pinned(path/"delta.json",pin))
        pack=m.pk.parse(f.pinned(path/f.PACK,d["pck"],shared=True))
        require(d["base"]==f.PIN and d["diagnostic"] and d["publishable"] is False and
                d["label"]==label and f.sha(pack[m.MARKER])==d["qa_marker_sha256"],"wrong label")
        refuse(lambda:a.audit(label,pin,sources=False))
        refuse(lambda:publication.release_spec(label,pin,d["pck"]))
        marker=json.loads(pack.pop(m.MARKER))
        require(marker["modules"]==d["modules"] and marker["label"]==label and marker["diagnostic"]
                and marker["publishable"] is False and marker["base"]==f.PIN,"QA identity")
        require(gates.guard_pack(pack,base)==d["ordered_eligibility"],"four startup arrays")
        specs=[*d["modules"]]+[d[k] for k in ("qa_patch","qa_early") if k in d]
        effective={}
        for spec in specs:
            owner,tag,h=spec.split(":")
            seal=json.loads(f.pinned(path/"seals"/(owner+".json"),h))
            require(seal["base"]==f.PIN,"baseline")
            if owner in ("events-early","events-latency"):
                require(marker["qa_early" if owner=="events-early" else "qa_patch"]==spec
                        and seal["owner"]=="events" and seal["publishable"] is False and
                        seal["diagnostic"] and seal["label"]==tag,"event patch")
                for k,s in seal["files"].items():
                    require(s["before"]==effective.get(k,{}).get("sha256"),"wrong event patch base")
                    effective[k]={**s,"owner":"events","before":None}
            else:
                require(seal["module"]==owner and seal["version"]==tag and
                        not effective.keys()&seal["files"].keys(),"module overlap")
                for k,s in seal["files"].items():
                    effective[k]={**s,"owner":owner}
        require(effective==d["overlay"] and base.keys()<=pack.keys() and
                {k for k,b in pack.items() if base.get(k)!=b}==effective.keys(),"effective inventory")
        current=sources[label]={k:f.sha(b) for k,b in pack.items()}
        for k,s in effective.items():
            require(current[k]==s["sha256"] and len(pack[k])==s["bytes"] and
                    s["before"]==(f.sha(base[k]) if k in base else None),k)
        row={"delta":pin,"pck":d["pck"],"bytes":d["bytes"],"scripts":sum(k.endswith(".gd") for k in effective),
             "overlay_size":len(effective),"signatures":specs,"parent":parent,"sidecars":d["sidecars"],
             "changed":None,"diagnostic":True,"publishable":False}
        if parent:
            before=sources[parent]
            changed=sorted(k for k in current.keys()|before.keys() if current.get(k)!=before.get(k))
            require(d["parent_delta"]==rows[parent]["delta"] and len(changed)==n and changed==sorted(d["changes"])
                    and {effective[k]["owner"] for k in changed}==OWNERS[label]
                    and row["sidecars"]==rows[parent]["sidecars"],"unbound delta "+label)
            row["changed"]=changed
        rows[label]=row
        del pack
    for item in rows["combined03"]["sidecars"].values():
        require(f.facts(f.ROOT/item["source"])=={"bytes":item["bytes"],"sha256":item["sha256"]},"resource drift")
    report=f.canonical({"base":f.PIN,"input":f.digest(Path(__file__)),"cases":rows,"publication_refused":True})
    if args.record:
        f.emit(f.RUNS/"diagnostic-lineage01.json",report)
    print("six immutable cases",f.sha(report),"new trial PCK bytes",sum(x["bytes"] for x in list(rows.values())[1:]))


if __name__=="__main__":
    main()
