"""r01 driver with a later comparison frame and the real previous-choice confirmation."""
from pathlib import Path
import hashlib
import sys

import regress as base
import isolate
import combined
from regress import HERE,WORK,F,sha,exact,need

CHILD=WORK/"r02-probe"
FROZEN=CHILD/"regression.gd"
RESILIENCE="b432ddd2c5f903998825346e6275aa8b64c6236b925685a29778e7803f4229a0"


def source():
    isolate.configure()
    old=base.PROBE.read_text("utf8")
    marker='await _advance_to(target,"line-942",.33)'
    menu='\tawait press(back)\n\tvar returned:='
    need(old.count(marker)==2 and old.count(menu)==1,"r01 changed")
    new=old.replace(marker,'await _advance_to(target,"line-942",.72)').replace(menu,
        '\tawait press(back)\n\tif game._confirm.visible:await press(game._confirm.get_ok_button())\n\tvar returned:=')
    return new.encode("utf8")


def main():
    content=source()
    if sys.argv[1:]==["seal"]:
        combined.parse_gd(content)
        CHILD.mkdir()
        with (exact(CHILD,WORK)/"regression.gd").open("xb") as file:
            file.write(content)
        print("probe",sha(FROZEN))
        return
    need(sha(exact(FROZEN,WORK))==hashlib.sha256(content).hexdigest(),"probe digest")
    if "--delta" in sys.argv:
        ix=sys.argv.index("--delta")
        need(sys.argv[1]=="run" and sys.argv[5]!="base","delta only for a live release candidate")
        combined.authorize(sys.argv[ix+1])
        del sys.argv[ix:ix+2]
    elif sys.argv[1]=="run":
        need(sys.argv[5]=="base","include the approved --delta SHA for candidates")
    if "--actors-qa" in sys.argv and sys.argv[sys.argv.index("--actors-qa")+1]==RESILIENCE:
        base.ACTORS_QA=exact(F/"actors/tests/resilience.gd",F/"actors/tests")
        need(sha(base.ACTORS_QA)==RESILIENCE,"secondary trial changed")
    base.PROBE=FROZEN
    original=base.audit
    base.audit=lambda:original()|{"r02":{p.name:sha(p) for p in
                    (Path(__file__),HERE/"combined.py",HERE/"isolate.py",HERE/"regression.gd")}}
    base.main()


if __name__=="__main__":
    main()
