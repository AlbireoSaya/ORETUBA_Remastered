"""Tiny, synthetic PCK tests confined to a fresh scratch directory. No real package writes."""
from pathlib import Path
import sys, tempfile, struct, argparse, contextlib, io
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import hotfix as h

def refused(f):
    try:
        f()
    except (ValueError,AssertionError,OSError):
        return
    raise AssertionError("operation not rejected")

def fixture(root):
    h.GAME=root/"dummy"; h.Z=root/"work"; h.Y=root/"src"; h.PRE=root/"archive"
    h.OUT=h.Z/"release"
    for p in (h.GAME,h.OUT,h.Y/"project",h.Z/"base"):
        p.mkdir(parents=True)
    h.fast={}
    h.meta={"registered":{},"members":3,"directories":[]}
    key="a.gd"
    header=b"GDPC"+struct.pack("<5IQ",4,4,7,2,2,112)+bytes(80)
    old={key:b"extends Node\n","b.gd":b"extends Node\n","project.binary":b"abc"}
    raw=h.pk.encode(header,old)
    h.PIN=h.sha(raw)
    h.meta["member_order"]=h.sha(h.canonical({k:[len(v),h.sha(v)] for k,v in old.items()}))
    h.emit(h.GAME/h.PACK,raw)
    h.emit(h.GAME/h.EXE,b"non-executable test stub")
    h.emit(h.GAME/"same.txt",b"unaltered")
    h.BASELINE={p.name:h.facts(p) for p in h.GAME.iterdir()}
    after=b"extends Node\n# test\n"
    h.emit(h.Z/"base"/key,old[key])
    h.emit(h.Y/"project"/key,after)
    assert h.GAME.parent==h.PRE.parent==root and h.GAME!=h.f.GAME
    for bad in ([],[key,key],["project.binary"],["a/../a.gd"],["missing.gd"]):
        refused(lambda:h.scope(bad,old))
    with patch.object(h,"fast",{key:{"code":["b.gd"]}}):
        refused(lambda:h.scope([key],old))
        refused(lambda:h.scope(["b.gd"],old))
    doc,_=h.description("test",[key],old)
    data=h.canonical(doc)
    h.emit(h.plan_file("test"),data)
    def args(action,**kw):
        return argparse.Namespace(**({"action":action,"label":"test","plan":h.sha(data),
            "delta":getattr(args,"delta",None),"pck":getattr(args,"pck",None)}|kw))
    refused(lambda:h.candidate(args("build",plan="0"*64)))
    d=h.candidate(args("build"))
    args.delta=h.sha(h.canonical(d));args.pck=d["pck"]
    assert d["unchanged"]==2
    h.candidate(args("check"))
    refused(lambda:h.candidate(args("check",pck=h.PIN)))
    refused(lambda:h.candidate(args("check",delta="0"*64)))
    other=old|{key:after,"b.gd":after}
    refused(lambda:h.validate(raw,old,h.pk.encode(raw,other),other,d["overlay"]))
    with patch.object(h.pub,"stopped",lambda p:h.require(p==root/"dummy","bad mock root")):
        h.release(args("preflight"))
        assert not h.PRE.exists()
        with h.pub.locked(h.GAME/h.EXE,h.BASELINE[h.EXE]):
            refused(lambda:h.release(args("install")))
        assert h.pinned(h.GAME/h.PACK,h.PIN)==raw
        refused(lambda:h.release(args("install",delta="0"*64)))
        assert not h.PRE.exists()
        # A failure after the atomic replacement must return to the starting bytes.
        def fault(p,b):
            if p.name=="verified.json":
                raise ValueError("injected postcondition failure")
            return real_emit(p,b)
        real_emit=h.emit
        with patch.object(h,"emit",fault):
            refused(lambda:h.release(args("install")))
        assert h.pinned(h.GAME/h.PACK,h.PIN)==raw and h.pinned(h.PRE/h.PACK,h.PIN)==raw
        h.release(args("install"))
        h.release(args("installed"))
        refused(lambda:h.release(args("install")))
        h.OUT=root/"empty"; h.OUT.mkdir(); h.Y=root/"missing";h.Z=h.OUT
        refused(lambda:h.release(args("rollback",pck="0"*64)))
        assert h.digest(h.GAME/h.PACK)==args.pck
        h.release(args("rollback"))
        h.inventory(h.BASELINE)
        assert h.pinned(h.GAME/h.PACK,h.PIN)==raw
        refused(lambda:h.release(args("rollback")))

if __name__=="__main__":
    with tempfile.TemporaryDirectory(prefix="test-",dir=h.plain(h.OUT,directory=True)) as p:
        with contextlib.redirect_stdout(io.StringIO()):
            fixture(Path(p))
    print("synthetic 3-member fixture OK: 1 changed, 2 unchanged; lock, stale pins, failed postcondition, exact offline rollback")
