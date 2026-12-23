"""Isolated batch only. The independent operator must approve a fully bound input digest first."""
import argparse
import json
from pathlib import Path
import sys
sys.dont_write_bytecode=True
import prepare08 as bind
from prepare08 import ck,f,m,require,links,sync

HERE=Path(__file__).resolve().parent
LABEL="combined08"
OUT=f.RUNS/LABEL
BRIDGE="bridge:r08:933f4ef419065e6b93185a5c70aa073f4d3b7ebd5793036b6a9570c461744af4"
require(f.digest(HERE/"prepare08.py")=="185b18a2b913edd27aae710c6ce548966c9ea41d0591c8f655dd8d1369d1fe9b","unapproved binder")


def build_report(actor,patch,dependencies,approved,replay=None):
    report,parts,seals,receipts=bind.read_inputs(actors=actor,bridge=BRIDGE,extra=patch,
                                               dependency=dependencies,replay=replay)
    require(report["bindings_verified"] and f.sha(f.canonical(report))==approved,"joint approval required")
    old=json.loads(f.pinned(sync.START/"delta.json",sync.PARENT))
    src,base=m.snapshot()
    qa={"label":LABEL,"base":f.PIN,"modules":report["modules"],"qa_patch":patch,"diagnostic":True,
        "publishable":False,"approved_diagnostic_inputs":approved}
    marker=f.canonical(qa)
    require(m.MARKER not in parts,"QA path conflict")
    raw,refs=m.compose(src,base,parts|{m.MARKER:marker},testing=True)
    spec=next(s for s in report["modules"] if s.startswith("performance:"))
    controls={f.PACK:{"bytes":len(raw),"sha256":f.sha(raw)}}
    record={**old,**report,**qa,**report["observed"],"controls":controls,
            "pck":f.sha(raw),"bytes":len(raw),"refs":refs,"members":len(base.keys()|parts.keys())+1,
            "qa_marker_sha256":f.sha(marker),"generator":f.digest(Path(__file__).resolve()),
            "input_reader":f.digest(HERE/"prepare08.py"),"parent_delta":sync.PARENT,
            "performance":"mix07, isolated transition trial only","actor_trial":[actor,BRIDGE],
            "experiment_spec":spec,"pose_context":{"source":"motion/actors/poses.gd",
                "sha256":f.sha(parts["motion/actors/poses.gd"]),"adapter_sha256":f.sha(parts[ck.ADAPTER])},
            "scope":"Isolated joint trial only. Obtain a fresh external load receipt before story checks.",
            "excluded":["publication","full performance acceptance","all-route claims","production synchronization"]}
    ck.route04.validate_package(record,raw)
    return f.canonical(record),raw,seals,receipts


def check(pin):
    encoded=f.pinned(OUT/"delta.json",pin)
    d=json.loads(encoded)
    raw=f.pinned(OUT/f.PACK,d["pck"],shared=True)
    expected,packed,signed,logs=build_report(d["actor_trial"][0],d["qa_patch"],d["precursors"]["bindings"],
        d["approved_diagnostic_inputs"],{"folder":OUT,"pack":m.pk.parse(raw)})
    require(encoded==expected and raw==packed,"archive replay")
    require({p.name for p in OUT.iterdir()}=={f.PACK,"delta.json","proof","seals"},"unexpected artifact")
    for key,files in [("proof",logs),("seals",signed)]:
        require({p.name for p in (OUT/key).iterdir()}=={k+".json" for k in files},"unknown "+key)
        for k,b in files.items():
            f.pinned(OUT/key/(k+".json"),f.sha(b))
    print(d["label"],pin,d["pck"],d["members"],d["refs"],len(d["changes"]),d["qa_marker_sha256"])


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    op=cli.add_subparsers(dest="operation",required=True)
    make=op.add_parser("build")
    for key in ("actors","sync","bindings","approved"):
        make.add_argument("--"+key,required=True)
    op.add_parser("check").add_argument("delta")
    args=cli.parse_args()
    if args.operation=="check":
        check(args.delta)
        return
    require(not OUT.exists(),"immutable diagnostic")
    data,raw,seals,proof=build_report(args.actors,args.sync,args.bindings,args.approved)
    OUT.mkdir()
    for key,files in [("proof",proof),("seals",seals)]:
        folder=f.subdirectory(OUT,key)
        for name,b in files.items():
            f.emit(folder/(f.version(name)+".json"),b)
    f.emit(OUT/f.PACK,raw)
    f.emit(OUT/"delta.json",data)
    check(f.sha(data))


if __name__=="__main__":
    main()
