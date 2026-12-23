"""Seal an explicitly isolated AI_07 events.gd change over the approved cold-test B."""
import argparse
import json
from pathlib import Path
import re
import sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"tools04"))
from context04 import f,m,policy,require

PARENT="d3900d24770db2d2aa74cf8b529be7c64581021e81ea0611b7ed6a7bdfb315fc"
PCK="3a5388f32f89b01c1b6a74d9ec196a4435734316d10f72b71ac4984b481c6949"
BEFORE="e1526911ed6bf21d9b4ada5aa09a2ab714f84ce967201d960cfd44817662b5db"
START=f.RUNS/"combined-eventbench01"
ROOT=f.F/"events/latency/early"
KEY="motion/events.gd"


def verify_edit(base,after):
    require(f.sha(base)==BEFORE and after!=base,"event manager baseline")
    a=b"\t_watch(node,tex,entry,ref,marker)\n"
    b=b"func gallery("
    require(a in base and base.count(b)==1,"hook boundary")
    first=base[:base.index(b)]
    prefix=first[:first.index(a)+len(a)]
    suffix=base[base.index(b):]
    replace=b"func observe(node: CanvasItem) -> void:"
    found=re.findall(rb"(?m)^func observe\(node: *CanvasItem, *fresh: *bool *= *true\) -> void:$",after)
    require(len(found)==1,"expected explicit fresh flag")
    expected=prefix.replace(b"observe(node)\n",b"observe(node,false)\n").replace(replace,found[0])
    require(after.startswith(expected) and after.endswith(suffix),"source drift outside rebind and observe")
    addition=after[len(expected):-len(suffix)]
    require(re.findall(rb"(?m)^func (\w+)\(",addition)==[b"_stage_mesh"] and
            re.search(rb"(?m)^func _stage_mesh\(key: *int, *record: *Dictionary\) -> void:$",addition)
            and b"fresh" in addition and b'"OT"' in addition,"missing explicit source condition or frame callback")
    require(not re.search(rb"(?i)(?:(?:preload|load)\s*\(|res://|file:///|\b[a-z]:[\\/]|__diagnostic__|\x00)",addition),
            "new external input")
    after.decode("utf8")
    policy.guard_member("events",KEY,after)


def body(tag,src,pkg):
    verify_edit(pkg[KEY],src)
    m.pk.verify_refs(pkg|{KEY:src})
    return f.canonical({"format":"wingless-events-early/1","owner":"events","diagnostic":True,
        "publishable":False,"label":f.version(tag),"base":f.PIN,"parent_delta":PARENT,"parent_pck":PCK,
        "files":{KEY:{"before":BEFORE,"sha256":f.sha(src),"bytes":len(src)}}})


def signature(tag,create=False,pin=None):
    d=json.loads(f.pinned(START/"delta.json",PARENT))
    require(d["pck"]==PCK and d["diagnostic"] and d["publishable"] is False,"B only")
    pack=m.pk.parse(f.pinned(START/f.PACK,PCK,shared=True))
    src=f.plain(ROOT/"project"/KEY,single=True).read_bytes()
    signed=body(tag,src,pack)
    if create:
        require(pin is None,"already sealed")
        f.emit(f.subdirectory(ROOT,"seals")/(f.version(tag)+".json"),signed)
        pin=f.sha(signed)
    require(f.pinned(ROOT/"seals"/(f.version(tag)+".json"),pin)==signed,"changed C patch")
    return signed,src


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("action",choices=["seal","verify"])
    cli.add_argument("tag")
    cli.add_argument("--sha256")
    args=cli.parse_args()
    require(args.action!="verify" or args.sha256,"pin required")
    raw,_=signature(args.tag,args.action=="seal",args.sha256)
    print("events-early:"+args.tag+":"+f.sha(raw))
