"""r02 measured poses followed only by the sealed, separate post-story tests."""
from pathlib import Path
import sys

import regress as base
import r02
from regress import need,sha,exact,F,HERE

TURNS="f6e12b4104d723a5dd951bcd7a081f5d528ad058fd5a79871b149a98a355473c"
TARGET=F/"actors/tests/turns.gd"


def validate():
    need(sha(exact(TARGET,F/"actors/tests"))==TURNS,"post-story identity")
    need(sha(exact(HERE/"r02.py"))=="de3efba1213cc80f7e3cbc4b5cf0c606ac74cf0e3acf1a0ef208100098cd8328","r02 launcher")
    content=r02.source()
    need(exact(r02.FROZEN,base.WORK).read_bytes()==content,"primary probe")
    return {p.name:sha(p) for p in (Path(__file__),TARGET,r02.FROZEN)}


def main():
    checked=validate()
    if sys.argv[1:]==["audit"]:
        print(checked)
        return
    need(sys.argv[1]=="run" and sys.argv[5:9]==["live","routes","--case","poses"] and
         sys.argv.count("--actors-qa")==1 and sys.argv[sys.argv.index("--actors-qa")+1]==TURNS and
         "--scheduled" in sys.argv and "--delta" in sys.argv,"post-story check scope")
    base.ACTORS_QA=TARGET
    previous=base.audit
    base.audit=lambda:previous()|{"post-story":checked}
    r02.main()


if __name__=="__main__":
    main()
