"""Sign only an explicit, non-publishable event latency patch against events:r02."""
import json
import re
from context04 import f,a,m,require,policy

PIN="a05ae439e5e369de4919f078a1416e4f0f3d633da5ef10e188ffc348cc9993de"
WITNESS="79805a56d17ee8c85d2d1101f27dae49fa4a41091346fcb7df79b0d08863075f"
ROOT=f.F/"events/latency"
BASE=f.RUNS/"combined02"
PREFIX="motion/events/"
CURRENT={PREFIX+x for x in ("contract.gd","surface.gd","paper.gdshader")}
NEW={PREFIX+x for x in ("basic.gdshader","plain.gdshader")}
ALLOWED=CURRENT|NEW
CONTRACT=PREFIX+"contract.gd"
SURFACE=PREFIX+"surface.gd"
PAPER=PREFIX+"paper.gdshader"


def witness():
    original=f.pinned(f.F/"events/seals/r02.json",PIN)
    require(f.pinned(BASE/"seals/events.json",PIN)==original,"events baseline")
    sealed=json.loads(original)
    delta=json.loads(f.pinned(BASE/"delta.json",WITNESS))
    require("events:r02:"+PIN in delta["modules"] and delta["diagnostic"],"expected QA witness")
    pack=m.pk.parse(f.pinned(BASE/f.PACK,delta["pck"],shared=True))
    require(CURRENT<=sealed["files"].keys() and not NEW.intersection(pack),"original layout")
    for key,item in sealed["files"].items():
        require(f.sha(pack[key])==item["sha256"],"base event drift: "+key)
    return pack


def validate(parts,base):
    require(parts and set(parts)<=ALLOWED,"event patch scope")
    require(CONTRACT in parts and (PAPER in parts or SURFACE in parts),"linked contract and implementation required")
    require(not NEW.intersection(parts) or SURFACE in parts,"new shaders need a bound surface")
    for k,b in parts.items():
        require(b and b!=base.get(k) and b"\x00" not in b,"unchanged or invalid event delta: "+k)
        require(not re.search(r"(?i)(?:\b[a-z]:[\\/]|file:///)",b.decode("utf-8-sig")),k)
        policy.guard_member("events",k,b)
    # Only two data-bound checksum literals are allowed to change. All image IDs,
    # unlock conditions, gallery links, access tables and shared shader references persist.
    expected=base[CONTRACT]
    final=base|parts
    for label,key in ((b"SHADER",PAPER),(b"SURFACE",SURFACE)):
        value=f.sha(base[key]).encode()
        token=b'const '+label+b' := "'+value+b'"'
        require(expected.count(token)==1,"unrecognized contract")
        expected=expected.replace(token,token.replace(value,f.sha(final[key]).encode()))
    require(parts[CONTRACT]==expected,"unexpected change to events:r02 access or asset contract")
    for key in sorted(NEW):
        token=key.removeprefix(PREFIX).split(".")[0].upper().encode()
        path=b'res://'+key.encode()
        code=final[SURFACE]
        if key not in parts:
            require(path not in code,"unlisted optional shader: "+key)
            continue
        match=re.findall(rb'(?m)^const[ \t]+'+token+rb'[ \t]*:=[ \t]*"([a-f0-9]{64})"[ \t]*\r?$',code)
        require(match==[f.sha(parts[key]).encode()] and path in code and b"FileAccess.get_sha256(" in code
                and len(re.findall(rb"\b"+token+rb"\b",code))>=2,"optional shader binding: "+key)
    a.validate_links(parts,final.keys())
    for key,b in parts.items():
        for path in re.findall(rb'(?:preload|load|FileAccess.get_sha256)\(\s*"res://([^"]+)"',b):
            require(path.decode() in final,"unresolved dependency in "+key)
    m.pk.verify_refs(final)


def make(label,keys):
    require(len(keys)==len(set(keys)) and set(keys)<=ALLOWED and keys,"event key list")
    base=witness()
    parts={k:f.plain(ROOT/"project"/f.relative(k),single=True).read_bytes() for k in keys}
    validate(parts,base)
    return {"format":"wingless-events-latency/1","label":f.version(label),"diagnostic":True,
            "publishable":False,"owner":"events","baseline":"events:r02:"+PIN,"base":f.PIN,
            "files":{k:{"sha256":f.sha(b),"bytes":len(b),"before":f.sha(base[k]) if k in base else None}
                     for k,b in parts.items()}}


def verify(label,pin):
    source=f.pinned(ROOT/"seals"/(f.version(label)+".json"),pin)
    approved=make(label,list(json.loads(source)["files"]))
    require(f.canonical(approved)==source,"latency patch source drift")
    return approved


def command(args):
    tag=f.version(args.label)
    if args.action=="events-seal":
        lines=f.plain(ROOT/f.relative(args.list)).read_text(encoding="utf-8-sig").splitlines()
        raw=f.canonical(make(tag,[k for k in lines if k.strip()]))
        f.emit(f.subdirectory(ROOT,"seals")/(tag+".json"),raw)
        pin=f.sha(raw)
    else:
        pin=args.sha256
    verify(tag,pin)
    print("events-latency:"+tag+":"+pin)
