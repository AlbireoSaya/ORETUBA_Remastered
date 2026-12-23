"""Recompute 04 integration checks using only frozen inputs. The fixture never touches the product."""
import argparse
from contextlib import ExitStack
import json
from pathlib import Path
from types import SimpleNamespace as Args
from unittest.mock import patch
import tempfile
import sys

sys.dont_write_bytecode=True
from context04 import HERE,OUT,f,a,m,legacy,policy,gates,require,PREVIOUS
import route04 as route
import prelude04 as pre
import latency04 as latency
import publication
import selftest03 as frozen
from selftest03 import require,reject,passed,install_source,CHECKS

D4="9bcace4450e82fe06cbec8450cc0336b85d3c7ac0f6c85ff137d9b8bdbdf9529"
D5="276343df4c4663f11f873ec3cf06e9e4413f7db39a0b5094eabc3b689c16020b"
DE="d3900d24770db2d2aa74cf8b529be7c64581021e81ea0611b7ed6a7bdfb315fc"
QE="e65c3c34c7342c10f548b5b7f2bbbdec4effd97168d5ddfc3cbe8a8d8a739527"
LOAD="a7f1a106c6b4488801bedd1522ecee5c0136f498301d397c12fb0d2d8a45fbc9"
RUNNER="f0b807ac1ece6dfc00ec25a8d65fc122e444f8cc9f2cb95fb3703f8462fa5a89"
CASES={"combined04":D4,"combined05":D5,"combined-eventbench01":DE}


def observed():
    folder=HERE.parent/"diagnostic"
    require(f.digest(folder/"preload_host.py")==RUNNER,"observer drift")
    sys.path.insert(0,str(folder))
    import preload_host as host
    require(Path(host.__file__).resolve()==folder/"preload_host.py","observer path")
    reports={}
    packages={}
    for label,pin in CASES.items():
        where=f.RUNS/label
        d=reports[label]=json.loads(f.pinned(where/"delta.json",pin))
        b=packages[label]=m.pk.parse(f.pinned(where/f.PACK,d["pck"],shared=True))
        passed(label+": correct QA identity",d["diagnostic"] and not d["publishable"] and
               d["base"]==f.PIN and f.sha(b[m.MARKER])==d["qa_marker_sha256"])
        reject(label+": publication cannot accept",lambda:publication.release_spec(label,pin,d["pck"]))
        reject(label+": candidate cannot accept",lambda:a.audit(label,pin,sources=False))
        if label=="combined05":
            proof,_,_,_=host.identity(label,pin,d["pck"])
            real=host.audit(f.RUNS/"load-05",proof)
            passed("verified native engine evidence for all 78 including ten parents",
                   real["scripts"]==78 and real["prelude"]==10 and real["ok"] and
                   f.pinned(f.RUNS/"load-05/verdict.json",LOAD)==f.canonical(real))
    q=packages["combined05"]; p=packages["combined04"]
    changes={k for k in q.keys()|p.keys() if k!=m.MARKER and p.get(k)!=q.get(k)}
    passed("04 -> 05 actors and bridge only",len(changes)==18 and
           all(reports["combined05"]["overlay"][k]["owner"] in ("actors","bridge") for k in changes))
    return reports,packages


def actor_tests(base,packed,new,old):
    partial={k:new[k] for k in packed["overlay"]}
    candidate=base|partial
    route.construction(base)
    route.route_set(partial,required=True)
    route.bridge_api(candidate)
    pre.check(partial,base)
    passed("one approved preload substitution",set(route.CALLERS)=={"formal/otr_visual_live_presentation.gd"}
           and new[route.R24]==base[route.R24] and all(candidate[k]==base[k] for k in route.CONSTRUCTION))
    fixed=gates.fixed_tables(base,gates.previous())
    passed("33 authorized, no overlap with protected 127",len(legacy.AUTHORITY)==33
           and len(fixed["protected"])==127 and not legacy.AUTHORITY.keys()&set(fixed["protected"]))
    legacy.exact_members(base,candidate,packed["overlay"])
    passed("05 signed overlay equals effective changes",gates.guard_pack(candidate,base)==packed["ordered_eligibility"])
    for k in sorted(route.CONSTRUCTION):
        altered=candidate|{k:base[k]+b" "}
        reject("protected "+k,lambda:gates.guard_pack(altered,base))
    for k in sorted(route.ROUTE):
        reject("omitted "+k,lambda:route.route_set({x:v for x,v in partial.items() if x!=k},required=True))
    for k in sorted(set(route.CALLERS)|{route.DISPATCH}):
        reject("surplus bytes "+k,lambda:route.route_set(partial|{k:partial[k]+b"\n"},required=True))
    for k in sorted({route.R24,*route.CONSTRUCTION}):
        reject("unexpected inclusion "+k,lambda:route.route_set(partial|{k:base[k]},required=True))
    for line in [b"func _init():\n\tpass",b"var unexpected := Paint.new()",b"extends RefCounted",
                 b"func _init(a,b) -> void:\n\tsuper(a,b)\n\tmodel.retire()"]:
        reject("renderer "+line.decode(), lambda:route.route_set(partial|{
            route.RENDER:new[route.RENDER]+b"\n"+line+b"\n"},required=True))
    reject("old stock API",lambda:route.bridge_api(old))
    reject("missing poses",lambda:route.bridge_api({k:b for k,b in candidate.items() if k!="motion/actors/poses.gd"}))
    for k in sorted(policy.CANDIDATES):
        reject("mixed 04 indentation "+k,lambda:pre.check_one(k,base[k],old[k]))
        reject("missing 05 super "+k,lambda:pre.check_one(k,base[k],new[k].replace(
            b"super.rerender(index)",b"# super.rerender(index)")))
        reject("missing 05 hook "+k,lambda:pre.check_one(k,base[k],new[k].replace(
            b'preload("res://motion/actors/hooks.gd")',b'preload("res://motion/actors/pages.gd")')))
        pre.check_one(k,base[k],new[k]+b'\n\t# ignored comment\nconst Ignored = """\n\t inside string\n"""\n')
        passed("ignore tabs inside strings and comments "+k)
    for k in ("motion/actors/qa.gd","motion/actors/probe.gd","motion/events/demo.gd"):
        reject("diagnostic "+k,lambda:policy.guard_member("actors",k,b"extends Node"))
    reject("diagnostic body",lambda:policy.guard_member("actors",route.RENDER,b"func _qa_probe():\n\tpass"))
    reject("removed acceptance for hub",lambda:legacy.acceptance({},{"system/hub.gd":{}},[]))
    return fixed


def event_tests(p,q,work):
    which={k for k in p.keys()|q.keys() if q.get(k)!=p.get(k) and k!=m.MARKER}
    passed("exact five cold-event changes",which==latency.ALLOWED)
    parts={k:q[k] for k in sorted(which)}
    latency.validate(parts,p)
    receipt=f.pinned(f.RUNS/"combined-eventbench01/seals/events-latency.json",QE)
    reject("event experiment not a production signature",lambda:a.signature("events-latency:r01:"+QE))
    for k in sorted(which):
        reject("missing "+k,lambda:latency.validate({x:b for x,b in parts.items() if x!=k},p))
        reject("unbound "+k,lambda:latency.validate(parts|{k:parts[k]+b"\n"},p))
    for k in ("motion/events/hooks.gd","motion/events/index.json","formal/player.gd","motion/events/other.gdshader"):
        reject("overlap "+k,lambda:latency.validate(parts|{k:b"# other\n"},p))
    root=f.subdirectory(work,"events")
    with patch.object(latency,"ROOT",root):
        for k,b in parts.items():
            install_source(root/"project"/k,b)
        install_source(root/"seals/r01.json",receipt)
        item=latency.verify("r01",QE)
        passed("replayed exclusive diagnostic seal",item["publishable"] is False and item["diagnostic"])
        reject("diagnostic seal drift",lambda:latency.verify("r01","1"*64))
        reject("duplicate patch",lambda:latency.make("r01",list(parts)+[latency.PAPER]))
        (root/"project"/latency.PAPER).write_bytes(b"# modified")
        reject("changed patch after signature",lambda:latency.verify("r01",QE))


def synthetic(stack,work,base,trial):
    modules=f.subdirectory(work,"fixture")
    temp=f.subdirectory(work,"temporary")
    release=f.subdirectory(temp,"release")
    approvals=f.subdirectory(release,"tools03")
    for obj,key,path in ((f,"F",modules),(f,"I",temp),(f,"RUNS",release),
                         (a,"RUNS",release),(legacy,"OUT",approvals)):
        stack.enter_context(patch.object(obj,key,path))
    signed=[]
    for module in f.MODULES:
        keys={k for k,v in legacy.AUTHORITY.items() if v==module and k not in policy.EXPERIMENTS}
        if module not in {"options","performance"}:
            keys.add("motion/"+module+".gd")
        if module=="actors":
            keys|=route.ROUTE|set(pre.BINDINGS.values())|{"motion/actors/poses.gd"}
        keys.update({"title":["routes/eyes/skin.gdshaderinc"],"identity":["motion/identity/index.json"],
            "resources":["motion/asset_io.gd","motion/resources/index.json"],"voice":["motion/voice/curves.bin"],
            "events":["motion/events/index.json","motion/events/links.json"]}.get(module,[]))
        for k in sorted(keys):
            b=base.get(k,b"extends Node\n")+b"\n# isolated fixture\n"
            if k.endswith(".json"):
                b=b"{}\n"
            if k in (route.ROUTE|set(policy.CANDIDATES)|{"motion/bridge.gd"}):
                b=trial[k]
            install_source(modules/module/"project"/k,b)
        sides=[]
        if module=="resources":
            install_source(temp/module/"WinglessMotion.assets",b"fixture")
            sides=["WinglessMotion.assets=I/WinglessMotion.assets"]
        obj=f.create(module,"offline",list(keys),sides)
        policy.validate_seal(obj)
        if module=="actors":
            route.validate_source(obj)
        data=f.canonical(obj)
        install_source(modules/module/"seals/offline.json",data)
        signed.append(module+":offline:"+f.sha(data))
    label="tools03-fixture04"
    plan=f.canonical({"format":"wingless-reviewed-inputs/1","label":label,"base":f.PIN,
                    "modules":sorted(signed),"guide":frozen.GUIDE,"measured":{}})
    f.emit(legacy.plan_file(label),plan)
    args=Args(label=label,action="build",plan_sha256=f.sha(plan))
    route.candidate(args)
    passed("isolated ten-module native build with original measured gate")
    args.action="check"
    args.sha256=f.digest(release/label/"delta.json")
    args.archived=False
    route.candidate(args)
    passed("live fixture replay")
    (modules/"actors/project"/route.DISPATCH).write_bytes(b"changed")
    reject("source drift",lambda:route.candidate(args))
    args.archived=True
    route.candidate(args)
    passed("independent sealed fixture replay")
    return f.digest(release/label/f.PACK)


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--record")
    opts=p.parse_args()
    reports,packages=observed()
    _,base=m.snapshot()
    saved=legacy.AUTHORITY.copy()
    with tempfile.TemporaryDirectory(prefix="review-",dir=OUT) as temp,ExitStack() as stack:
        work=Path(temp)
        stack.enter_context(route.extension())
        old,new=packages["combined04"],packages["combined05"]
        fixed=actor_tests(base,reports["combined05"],new,old)
        event_tests(old,packages["combined-eventbench01"],work)
        trial=synthetic(stack,work,base,new)
    passed("isolated scope restored",legacy.AUTHORITY==saved and f.OWNERS==policy.ORIGINAL and not work.exists())
    passed("settings02 unchanged",f.digest(f.GAME/f.PACK)==f.PIN)
    evidence=f.canonical({"format":"wingless-extension-proof/4","base":f.PIN,"previous":PREVIOUS,
            "sources":{p.name:f.digest(p) for p in sorted(HERE.glob("*.py"))},"diagnostics":CASES,
            "native_verdict":LOAD,"native_launcher":RUNNER,"protected":fixed["protected"],
            "ordered":gates.verify_ordered(base,gates.previous()),"checks":CHECKS,
            "fixture_sha256":trial,"trial_is_not_a_release":True,"installed":False})
    if opts.record:
        f.emit(OUT/(f.version(opts.record)+".json"),evidence)
    print("PASS",len(CHECKS),f.sha(evidence))


if __name__=="__main__":
    main()
