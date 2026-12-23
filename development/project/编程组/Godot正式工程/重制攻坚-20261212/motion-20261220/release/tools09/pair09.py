"""A five-file release scope. Both calibration data and member digests must match."""
import json,re
from context09 import (f,require,pair07,pair08,read_parent,HERE09,DOC06,FACE,SHADER,
                       BR13,BRFILES,BRIDGE,HOST,PLAYER,ROLL)
import bind09
import domain09

FIXED=pair08.FIXED
CHANGED=pair08.CHANGED|{SHADER}
UNCHANGED={k:r for k,r in DOC06["overlay"].items() if k not in CHANGED}
require(len(UNCHANGED)==147 and len(FIXED)==8 and FIXED["performance"]==ROLL,"wrong inheritance")


def approved():
    from lock09 import BINDING_SHA256
    require(isinstance(BINDING_SHA256,str) and re.fullmatch("[a-f0-9]{64}",BINDING_SHA256),
            "no final 09 calibration has been approved")
    raw=f.pinned(HERE09/"calibration09.json",BINDING_SHA256)
    target=json.loads(raw)
    require(f.canonical(target)==raw and target["format"]==bind09.FORMAT and target["bridge"]==BR13,
            "wrong canonical 09 calibration")
    return target


def bridge(target):
    # Independent of the calibration table: use the reviewed r13 seal, its three members and nothing else.
    rows={k:{field:value for field,value in target[k].items() if field!="owner"} for k in BRFILES}
    doc={"format":"wingless-motion-seal/1","base":f.PIN,"index":f.INDEX,"module":"bridge","version":"r13",
         "files":rows,"sidecars":{}}
    require("bridge:r13:"+f.sha(f.canonical(doc))==BR13,"r13 content changed")


def roster(rows):
    require(rows.keys()==DOC06["overlay"].keys(),"unexpected overlay member")
    require(all(rows[k]==v for k,v in UNCHANGED.items()),"change outside 09 scope")
    for key in sorted(CHANGED):
        row,old=rows[key],DOC06["overlay"][key]
        owner="bridge" if key in BRFILES else "actors"
        require(row.keys()==old.keys() and row["owner"]==old["owner"]==owner and row["before"]==old["before"]
                and row["sha256"]!=old["sha256"] and row["bytes"]>0,"missing 09 owner change "+key)
    bridge(rows)
    target=approved()
    require(all(rows[k]==target["files"][k]|{"owner":"actors"} for k in (FACE,SHADER)),"unsigned actor member")


def check_actors(parts,prior,target):
    evidence,groups=domain09.crosscheck(prior)
    domain09.verify_records(target["registration"],evidence,groups)
    actual=bind09.binding(parts[FACE],parts[SHADER],prior,target["rows"],evidence,groups)
    require(actual==target,"calibration or exact actor input drift")
    return actual


def conditions(parts,base):
    prior=read_parent()[1]
    require({k for k in DOC06["overlay"] if parts[k]!=prior[k]}==CHANGED,"cross-trial mixture")
    delta=pair07.boundary(parts,base,prior)
    pair08.voice_sites(parts,prior,delta)
    return {"bridge":delta,"actors":check_actors(parts,prior,approved())}
