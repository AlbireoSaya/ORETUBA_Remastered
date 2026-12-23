"""Read-only trial input binder. No output PCK, game execution, installation or production authority."""
import argparse
import json
from pathlib import Path
import sys
sys.dont_write_bytecode=True
import inspect08b as ck
from context04 import f,m,a,legacy,gates,policy,require
from inspect08b import links,sync,route04,prelude04

HERE=Path(__file__).resolve().parent
require(f.digest(HERE/"inspect08b.py")=="a32672e05e0f2fc1ae09e95d4d5c44b2b8692d10457cd8cf7618511550cb0356","reader")
RESOURCE="resources:r02:fe14e2dc917ef516405fdb24d6b6a10fda7478800e273735045ffec6550756f4"
SYNC="events-sync:r01:c48baf116d270f751343377b4d587f4388960d22093c5376263dc927af06648c"
FLASH="be9773230dd7cf4c7793a2a893de18d3e3d90daccc5f090e9bb1c73673c24e57"
DEPENDENCY=f.I/"streaming/settled-r02-dependencies.json"


ACTORS="actors:r06:4edeb95ca69d8fcbaf49c8a1e3e59fb57b7f3e8cd9b16432d4bdb3da1c1a6803"
BRIDGE="bridge:r09:0205fe70711809d47dba6f9a0190b2769cd53025e57b901e6873f0efe4d9c7ca"
HOST="formal/presentation.gd"


def real_ot(parent,files):
    require(policy.AUTHORITY.get(HOST)=="bridge","wrong owner")
    raw=parent[HOST].splitlines(keepends=True)
    for line in (1207,1222):
        before=b'action.get("wait") == "complete")'
        extra=b', ("OT" if location.get("source") is String and location.source == "OT" else ""))'
        require(raw[line-1].count(before)==1 and b"await _stage.apply(" in raw[line-1],"caller drift")
        raw[line-1]=raw[line-1].replace(before,before[:-1]+extra)
    require(b"".join(raw)==files[HOST] and f.sha(files[HOST])==
            "e8500a88a72ce9c528e4b8555c4d41dba8c5036c9d00383d5c226e37931d07dd","unexpected presentation change")
    require(b'func apply(command: String, args: Dictionary, asset: Dictionary, catalog, wait_for_end: bool, source: String = "") -> Dictionary:' in files[ck.STAGE],
            "requires the actual source-aware actor stage")
    require(files[ck.AYA].count(b"PortraitHooks.Motion.aya06_context(host._stage,self,site,render)")==1,"Aya06 caller")
    require(all(k==ck.AYA or b".aya06_context(" not in b for k,b in files.items() if k.endswith(".gd")),
            "unapproved Aya06 caller")


def validate_delta(report,approved,files,specs):
    prior=report["changed_transition_dependencies"]
    require(set(prior)=={ck.STAGE,ck.BRIDGE}==approved["delta"].keys(),"two changed dependency keys expected")
    seals={a.signature(s)[0]:a.signature(s)[2] for s in specs}
    require(approved["adapter"]==f.sha(files[ck.ADAPTER]) and approved["performance"]==seals["performance"]
            and approved["inherits"]==ck.QUALIFIED["transition"],"wrong transition proof")
    presentation=approved["presentation"]
    require(presentation["change_lines"]==[1207,1222] and presentation["bridge_r09"]==seals["bridge"]
            and presentation["sha"]==f.sha(files[HOST]) and presentation["unchanged_from_r08"]==
            {k:f.sha(files[k]) for k in [ck.BRIDGE,"formal/player.gd"]},"wrong presentation proof")
    dep=json.loads(f.pinned(f.I/ck.DATA["transition"],ck.QUALIFIED["transition"]))["dependencies"]
    for key,owner,version in [(ck.STAGE,"actors","r06"),(ck.BRIDGE,"bridge","r09")]:
        row=approved["delta"][key]
        require(row["version"]==version and row["seal"]==seals[owner] and row["sha"]==prior[key]
                and row["previous_sha"]==dep[key] and row["unchanged_direct_calls"],"dependency drift "+key)
    require(set(approved["delta"][ck.BRIDGE]["unchanged_direct_calls"])=={"stock_context","cut_context"},
            "stock/cut API not checked")
    require(b"static func aya06_context(stage: Node, runtime: RefCounted, site: int, render: Dictionary) -> Dictionary:" in files[ck.BRIDGE]
            and b".aya06_context(" in files[ck.AYA],"missing Aya06 contract")


def signed_set(old,actors,bridge):
    newer=["identity:r03","title:r02","performance:mix07"]
    bound=[k+":"+ck.TARGET[k] for k in newer]+[RESOURCE]
    replaced={"identity","title","performance","resources","actors"}
    require(actors==ACTORS and bridge==BRIDGE,"exact actors r06 + bridge r09 required")
    bound.extend((actors,bridge))
    replaced.add("bridge")
    specs=sorted(bound+[s for s in old["modules"] if a.signature(s)[0] not in replaced])
    require(len(specs)==10 and {a.signature(s)[0] for s in specs}==set(f.MODULES),"module set")
    require("events:r03:"+sync.SEAL in specs,"retain OTV host")
    return specs


def read_inputs(*,actors=None,bridge=None,extra=SYNC,dependency=None,replay=None):
    # A partial report and an unverified dependency receipt cannot reach the package builder.
    parent=sync.packet()
    old=json.loads(f.pinned(sync.START/"delta.json",sync.PARENT))
    specs=signed_set(old,actors,bridge)
    sheets={}
    payload={}
    overlay={}
    sidecars={}
    _,base=m.snapshot()
    with route04.extension():
        index=f.index()
        for spec in specs:
            name,version,pin=a.signature(spec)
            if spec in old["modules"]:
                raw=f.pinned(sync.START/"seals"/(name+".json"),pin)
                row=json.loads(raw)
            elif replay is not None:
                raw=f.pinned(replay["folder"]/"seals"/(name+".json"),pin)
                row=json.loads(raw)
            else:
                row,_=f.verify(name,version,pin)
                raw=f.canonical(row)
            require(row["version"]==version and row["module"]==name and f.sha(raw)==pin,"incorrect seal")
            sheets[name]=raw
            a.record(overlay,sidecars,name,row,a.original())
            for k,record in row["files"].items():
                if spec in old["modules"]:
                    body=parent[k]
                elif replay is not None:
                    body=replay["pack"][k]
                else:
                    body=f.member(name,k,index)
                require(record=={"bytes":len(body),"sha256":f.sha(body),"before":index.get(k,{}).get("sha256")},
                        "issue-time object mismatch "+k)
                policy.guard_member(name,k,body)
                payload[k]=body
        require(overlay.keys()==old["overlay"].keys()|{HOST},"module domain drift")
        real_ot(parent,payload)
        require(sidecars=={links.SIDE:{"bytes":80541297,"sha256":FLASH,
                "source":(f.I/"resources/r02"/links.SIDE).relative_to(f.ROOT).as_posix()}},"incorrect sidecar")
        name,tag,pin=extra.split(":")
        require(extra==SYNC and name=="events-sync" and len(pin)==64,"diagnostic extension only")
        if replay is None:
            raw,changes,manifest=sync.files(tag,pin=pin)
        else:
            manifest=f.plain(replay["folder"]/"proof/events.json",single=True).read_bytes()
            changes={k:replay["pack"][k] for k in sync.DOMAIN}
            raw=sync.form(tag,parent,changes,manifest)
        require(f.sha(raw)==pin,"wrong sync extension")
        sheets[name]=raw
        profile=ck.receipts(replay["folder"]/"proof" if replay is not None else None)
        proof={**profile,"events":manifest}
        for key,body in changes.items():
            require(key not in base and (key not in payload or overlay[key]["owner"]=="events"),key)
            overlay[key]={"owner":"events","bytes":len(body),"sha256":f.sha(body),"before":None}
            payload[key]=body
        pack=base|payload
        changed=sorted(k for k in pack.keys()|parent.keys() if k!=m.MARKER and pack.get(k)!=parent.get(k))
        require(set(changed)==ck.CORE|sync.DOMAIN|{ck.STAGE,ck.AYA,ck.BRIDGE,HOST},
                "changed outside narrow trial")
        a.validate_links(payload,pack.keys())
        m.pk.verify_refs(pack)
        legacy.exact_members(base,pack,overlay)
        route04.route_set(payload,required=True)
        route04.construction(pack)
        route04.bridge_api(pack)
        prelude04.check(payload,base)
        require(gates.guard_pack(pack,base)==old["ordered_eligibility"],"07 qualification lost")
    ck.same_links(payload,base,old)
    info=ck.evidence(parent,payload,sidecars,profile)
    if dependency is not None:
        require(actors and bridge,"partial batch cannot be accepted")
        where=DEPENDENCY if replay is None else replay["folder"]/"proof/bindings.json"
        proof["bindings"]=f.pinned(where,dependency)
        validate_delta(info,json.loads(proof["bindings"]),payload,specs)
    report={"parent":sync.PARENT,"observed":info,"precursors":{k:f.sha(b) for k,b in proof.items()},
            "legacy_descriptor_only":sorted(ck.legacy_identifiers(payload[ck.STAGE])),"changes":changed,"sidecars":sidecars,"modules":specs,"overlay":overlay,"qa_patch":extra,
            "diagnostic":True,"publishable":False,"bindings_verified":bool(actors and bridge and dependency)}
    return report,payload,sheets,proof


if __name__=="__main__":
    opt=argparse.ArgumentParser(description=__doc__)
    opt.add_argument("--actors",default=ACTORS)
    opt.add_argument("--bridge",default=BRIDGE)
    opt.add_argument("--dependency")
    opt.add_argument("--sync",default=SYNC)
    args=opt.parse_args()
    report,_,_,_=read_inputs(actors=args.actors,bridge=args.bridge,dependency=args.dependency,extra=args.sync)
    print("read only",len(report["changes"]),"binding signed",report["bindings_verified"],"trial fingerprint",f.sha(f.canonical(report)))
