"""Binding between the one approved physical game directory and the fixed entry."""
from duo_assets import *
from prepare_hf3 import DOC,EXE,CMD
import os
ENTRY=T.parents[1]/"成品/我们没有翅膀 重制版"
DEST=Path("E:/Wingless-20261213-HF5")
PLAN="5e5da5bd2cd1d3bfa58ee9a6a594a104332ec6276c4481be37702878708bef92"
CHECK="6c083113f111c6226611a04fa0c8a98e55c1db048de20bc117d1f7096df2b2ef"
BACK=WORK/"rollback"

def baseline():
    require(digest(PARENT/"postcheck.json")==CHECK and digest(PARENT/"install-plan.json")==PLAN,"G7 drift")
    post=read(PARENT/"postcheck.json")
    plan=read(PARENT/"install-plan.json")
    files=post["critical"]
    require(post["plan"]==PLAN and Path(plan["target"])==DEST and files[PCK]==PIN and
            set(files)=={EXE,CMD,PCK,DOC} and all(plan["sha256"][k]==v for k,v in files.items()),"G7 plan mismatch")
    return files

def fixed(expected):
    require(ENTRY.parent.resolve(strict=True)==ENTRY.parent and ENTRY.is_junction() and
            ENTRY.resolve(strict=True)==DEST==DEST.resolve(strict=True) and ENTRY.samefile(DEST),"Wrong fixed entry")
    plain(DEST,True)
    actual={}
    for key in baseline():
        p=DEST/key
        plain(p,unique=True)
        link=ENTRY/key
        require(link.resolve(strict=True)==p and p.samefile(link),"Wrong path "+key)
        actual[key]=digest(link)
    require(actual=={**baseline(),PCK:expected},"Fixed content drift")
    return actual

def check_backup():
    plain(BACK,True)
    plain(BACK/PCK,unique=True)
    require((BACK/PCK).resolve(strict=True)==BACK/PCK and digest(BACK/PCK)==PIN
            and not (BACK/PCK).samefile(DEST/PCK) and not (BACK/PCK).samefile(PARENT/PCK),
            "Missing private rollback")
    return {"entry":str(ENTRY),"physical":str(DEST),"plan":PLAN,"sha256":PIN,
            "path":str(BACK/PCK),"bytes":(BACK/PCK).stat().st_size,"unique":True}

if __name__=="__main__":
    fixed(PIN)
    require(digest(PARENT/PCK)==PIN,"Missing G7 reference")
    BACK.mkdir()
    require(stream_copy(DEST/PCK,BACK/PCK)==PIN,"Source changed during copy")
    rec=check_backup()
    save(BACK/"verified.json",rec)
    print(rec)
