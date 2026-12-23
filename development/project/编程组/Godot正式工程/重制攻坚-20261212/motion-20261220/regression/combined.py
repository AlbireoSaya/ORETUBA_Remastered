"""Allow an explicitly pinned combined diagnostic only in a disposable QA host."""
from pathlib import Path
import re
import sys
import json
import regress as base
from regress import I,ROOT,PACK,ASSET,sha,read,exact,need
import isolate

STANDARD=base.candidate


def parse_gd(source):
    import os
    isolate.configure()
    for k in ("APPDATA","LOCALAPPDATA","USERPROFILE","HOME","XDG_CACHE_HOME"):
        os.environ[k]=str(exact(base.WORK/"temp",base.WORK))
    sys.path.insert(0,str(exact(I.parent/"gateway/parser")))
    from gdtoolkit.parser import parser
    need(parser.parse(source.decode("utf8")).data=="start","GDScript syntax")


def candidate(version,pin,mode,delta):
    if mode=="base":
        need(not delta,"unexpected diagnostic marker")
        return STANDARD(version,pin,mode)
    folder=exact(I/"release"/base.leaf(version),I/"release")
    reference=exact(folder/"delta.json",folder)
    need(sha(reference)==delta,"expected approved delta SHA")
    d=read(reference)
    if not d.get("diagnostic"):
        return STANDARD(version,pin,mode)
    need(d.get("publishable") is False and d.get("format")=="wingless-motion-combined-diagnostic/1" and
         d.get("diagnostic_marker")=="__diagnostic__/not_for_release.json" and d["label"]==version and
         d["base"]==base.BASE_SHA and mode in ("live","off","missing"),"isolated diagnostics only")
    pck=exact(folder/PACK,folder)
    need(sha(pck)==pin==d["pck"] and pck.stat().st_size==d["bytes"] and
         pin!=base.BASE_SHA and set(d["sidecars"])=={ASSET},"diagnostic freeze")
    rec=d["sidecars"][ASSET]
    asset=exact(ROOT/rec["source"],I/"resources")
    need(sha(asset)==rec["sha256"] and asset.stat().st_size==rec["bytes"],"resource identity")
    return pck,{} if mode=="missing" else {ASSET:asset}


def authorize(delta):
    if delta:
        need(re.fullmatch(r"[a-f0-9]{64}",delta),"full delta SHA required")
        base.candidate=lambda version,pin,mode:candidate(version,pin,mode,delta)
        audit=base.audit
        base.audit=lambda:audit()|{"approved_delta":delta,"selector":sha(Path(__file__))}


if __name__=="__main__":
    import event
    need(len(sys.argv)>2 and sys.argv[1]=="event","combined.py event <delta SHA> <event.py arguments>")
    isolate.configure()
    authorize(sys.argv[2])
    del sys.argv[1:3]
    event.main()
