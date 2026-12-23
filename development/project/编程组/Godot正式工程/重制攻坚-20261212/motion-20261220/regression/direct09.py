"""Same single-cut experiment as direct.py with the corrected instrumentation helper r09."""
import argparse
import hashlib
from pathlib import Path

import combined
import direct
import isolate
import relay
from regress import I, HERE, PACK, exact, read, sha, need, leaf

VERSION="r09"
PCK="c3936efad0eef891504cfbdf79415f1009d855aa89b90bfb329ca406bf1611d2"
DELTA="ce25905b05a4233f618fcd0dc952387ec30de204e4e45c8e4fd927943289a879"
PROBE="e35eb79890ec16824548352f8b89f6a0367877be3ca121b5d8536f587ff3f90c"
HELPER="formal/streaming_diagnostic_only.gd"


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label",type=leaf)
    cli.add_argument("--scheduled",action="store_true")
    a=cli.parse_args()
    a.case,a.sha,a.mode,a.delta,a.version="duet",PCK,"live",DELTA,VERSION
    need(sha(HERE/"direct.py")=="510113fea3c66d63fd1814a83165cf78c71024cea39a9c361820321f180f2607","parent probe")
    checks=isolate.configure()
    checks["scene"]=relay.inputs(a.case)
    content=direct.source()
    need(hashlib.sha256(content).hexdigest()==PROBE,"sealed probe")
    combined.parse_gd(content)
    checks["trial"]={p.name:sha(exact(p)) for p in (Path(__file__),HERE/"direct.py",HERE/"relay.py",HERE/"isolate.py",HERE/"combined.py",relay.EXTRA)}
    checks["trial"]["generated"]=PROBE
    _,side=combined.candidate("combined04",direct.PARENT,"live",direct.PROOF)
    old=exact(I/"streaming/r07/diagnostic/delta.json",I/"streaming")
    need(sha(old)==direct.DELTA,"r07 reference")
    folder=exact(I/"streaming/r09/diagnostic",I/"streaming")
    pack=exact(folder/PACK,folder)
    delta=exact(folder/"delta.json",folder)
    row=read(delta)
    old_overlay=read(old)["overlay"]
    need(sha(delta)==DELTA and row["base"]==direct.PARENT and row["pck"]==sha(pack)==PCK and
         row["bytes"]==pack.stat().st_size and row["module"]=="streaming" and row["diagnostic"]
         and not row["publishable"] and row["label"]==VERSION and set(row["overlay"])==set(old_overlay) and
         [k for k,v in old_overlay.items() if row["overlay"][k]!=v]==[HELPER],"r09 helper change only")
    checks["parent"]={"delta":direct.PROOF,"pck":direct.PARENT,"prior_overlay":direct.DELTA}
    if a.label=="audit":
        print(checks["trial"])
        return
    job,r=relay.launch(a,content,checks,pack,side)
    result=direct.verify(job,r)
    isolate.close(job,result)
    print("DIRECT",len(result["runs"]["direct"].get("direct",[])))


if __name__=="__main__":
    main()
