"""Sign only the six explicit sync trial files. The signature cannot be used as a production module."""
from __future__ import annotations
import argparse
import json
import re
import sys
from pathlib import Path
import zipfile

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"tools04"))
from context04 import f,a,m,policy,require
import latency04 as old
PARENT="d299a55273076f017717f99f7f901ab6b4c5fc6b10a3cca9f8cd3fba2f81d341"
PCK="be9f60fb269b427598fa4ac31bfe1ee5ed1d4c4719efda06e89db839d94f81b2"
SEAL="2a65f146f7816bb40d7a80badf90b9f0d2bcce471759fc05fbeee142c7d1e334"
GATE="d93d9b85fb521aaac17bb9854b87913e684d84d73ecbbc9cf4b338df4fa56e2d"
C_MANAGER="eb142a195989efee9f0a25243eb3164eefe2da9e7ae90345d85fde29cbde5332"
MANAGER="8557ce359a4caba5d988e2e269b776be1b20aa7f8c17a35ad9fbe0e4d2953b21"
ROOT=f.F/"events/latency/sync"
START=f.RUNS/"combined07"
KEY="motion/events.gd"
HOST="formal/otv_full_stage_host.gd"
DOMAIN=old.ALLOWED|{KEY}
with zipfile.ZipFile(f.RUNS/"tools04.zip") as z:
    require(f.digest(f.RUNS/"tools04.zip")==GATE,"04 approval snapshot")
    for k,h in json.loads(z.read("manifest.json"))["files"].items():
        if k.endswith(".py") and "/" not in k:
            require(f.digest(HERE.parent/"tools04"/k)==h,"04 gate drift: "+k)


def packet():
    meta=json.loads(f.pinned(START/"delta.json",PARENT))
    require(meta["pck"]==PCK and meta["diagnostic"] and meta["publishable"] is False and
            "events:r03:"+SEAL in meta["modules"],"approved parent required")
    base=m.pk.parse(f.pinned(START/f.PACK,PCK,shared=True))
    signed=json.loads(f.pinned(START/"seals/events.json",SEAL))
    require(len(signed["files"])==9 and all(f.sha(base[k])==v["sha256"] for k,v in signed["files"].items()),
            "events:r03 mismatch")
    require(f.sha(base[HOST])=="5b2d44d248a84f23bd332320ba9bb21d341707accfa47297724bd3717d963268","OTV host")
    return base


def validate(base,delta,record):
    require(set(delta)==DOMAIN and len(DOMAIN)==6,"six-file scope")
    require(record["schema"]=="events-sync-diagnostic/1" and record["base"]==SEAL and
            record["diagnostic"] is True and record["publishable"] is False and
            record["files"]=={k:f.sha(b) for k,b in delta.items()},"sync source drift")
    source=record["source"]
    require(len(source)==3 and re.fullmatch(r"\d{2,3}",source[0]) and re.fullmatch(r"[a-f0-9]{64}",source[1])
            and source[2]==f.sha(delta[old.PAPER]),"paper SHA does not match chosen renderer")
    body=delta[KEY]
    add=b'\tcard.fixed_expression = entry.mode=="breath" and record.state.get("closure",-1.0)==0.0\n'
    require(body.count(b"\tcard.rect = entry.rect\n"+add)==1 and f.sha(body)==MANAGER and
            f.sha(body.replace(add,b""))==C_MANAGER,"manager may only extend cold C at the agreed card site")
    policy.guard_member("events",KEY,body)
    old.validate({k:v for k,v in delta.items() if k!=KEY},base)
    surface=delta[old.SURFACE]
    for k in sorted(old.NEW):
        token=Path(k).stem.upper().encode()
        require(surface.count(b'\t\tpath="res://'+k.encode()+b'"\n\t\texpected='+token+b'\n')==1,
                "shader and checksum mismatched: "+k)
    verify=b'\tif not expected.is_empty() and FileAccess.get_sha256(path)!=expected:\n\t\treturn null\n'
    require(surface.count(verify+b'\tvar program:=load(path) as Shader')==1 and
            b'card.get("fixed_expression",false)' in surface,"unverified shader or missing fixed-expression link")
    m.pk.verify_refs(base|delta)


def form(label,base,parts,source):
    record=json.loads(source)
    validate(base,parts,record)
    meta={"format":"wingless-events-sync/1","label":f.version(label),"owner":"events",
          "diagnostic":True,"publishable":False,"base":f.PIN,"parent":PARENT,"parent_pck":PCK,
          "baseline":"events:r03:"+SEAL,"plan":f.sha(source),"tools04":GATE,
          "files":{k:{"sha256":f.sha(b),"bytes":len(b),"before":f.sha(base[k]) if k in base else None}
                   for k,b in parts.items()}}
    return f.canonical(meta)


def files(label,*,pin=None,plan=None):
    require((pin is None)!=(plan is None),"supply the exact manifest or signature")
    if pin is not None:
        seal=f.pinned(ROOT/"seals"/(f.version(label)+".json"),pin)
        plan=json.loads(seal)["plan"]
    source=f.pinned(ROOT/"manifest.json",plan)
    record=json.loads(source)
    require(f.digest(ROOT/"build.py")==record["helper"],"generator drift")
    listed=f.plain(ROOT/"production.txt",single=True).read_text("utf-8-sig").splitlines()
    require(listed==sorted(DOMAIN),"exact sorted file list required")
    parts={k:f.plain(ROOT/"project"/f.relative(k),single=True).read_bytes() for k in listed}
    raw=form(label,packet(),parts,source)
    if pin is None:
        f.emit(f.subdirectory(ROOT,"seals")/(f.version(label)+".json"),raw)
        pin=f.sha(raw)
    require(f.pinned(ROOT/"seals"/(f.version(label)+".json"),pin)==raw,"sync signature drift")
    return raw,parts,source


if __name__=="__main__":
    cmd=argparse.ArgumentParser(description=__doc__)
    sub=cmd.add_subparsers(dest="action",required=True)
    for action,param in (("seal","--plan"),("verify","--sha256")):
        op=sub.add_parser(action)
        op.add_argument("label")
        op.add_argument(param,required=True)
    args=cmd.parse_args()
    signed,_,_=files(args.label,plan=getattr(args,"plan",None),pin=getattr(args,"sha256",None))
    print("events-sync:"+args.label+":"+f.sha(signed))
