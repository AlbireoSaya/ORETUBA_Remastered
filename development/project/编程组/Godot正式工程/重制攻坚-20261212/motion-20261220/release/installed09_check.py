"""Offline checks only. Never acquire a seat, start Wingless or emit a game run."""
from pathlib import Path
from unittest.mock import patch
import argparse, copy, json, sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import installed09 as t
from installed09 import require, sha, canonical


def tests():
    case="installed-motion09"
    proof=t.evidence(case)
    expected=proof["target"]
    old=t.baseline.original()
    out=t.case_dir(case)
    denied={}
    def reject(label,reason,fn):
        try:
            fn()
        except ValueError as exc:
            require(reason in str(exc) and label not in denied,"wrong guard "+label)
            denied[label]=str(exc)
            return
        raise ValueError("accepted invalid case "+label)
    require(t.state(proof,old,False)=="baseline-only" and t.state(proof,expected,True)=="installed","identity")
    reject("baseline ticket","not installed",lambda:t.state(proof,old,True))
    for name in expected:
        wrong=copy.deepcopy(expected)
        wrong[name]["sha256"]="f"*64
        reject("drift/"+name,"has drifted",lambda:t.state(proof,wrong,True))
    reject("no sidecar","has drifted",lambda:t.state(proof,{k:v for k,v in expected.items() if k!=t.ASSET},True))
    reject("extra file","has drifted",lambda:t.state(proof,expected|{"other":{}},True))
    reject("bad seat","wrong seat",lambda:t.approved(proof,"f"*64))
    reject("case escape","invalid case",lambda:t.case_dir("../installed-motion09"))
    reject("existing","case already exists",lambda:busy(proof))
    with patch.object(t,"execute",side_effect=AssertionError("unexpected seat")) as no_run,\
         patch.object(t.baseline,"inventory",return_value=old),\
         patch.object(sys,"argv",["installed09.py","--seat",sha(canonical(proof))]):
        reject("baseline seat","not installed",t.main)
        require(not no_run.called,"seat entered")
    with patch.object(t,"DELTA","f"*64):
        reject("unknown delta","pin mismatch",lambda:t.evidence(case))
    with patch.object(t,"LOAD","f"*64):
        reject("unknown actual preload","pin mismatch",lambda:t.evidence(case))
    # The generic reader can run in isolation. The private launch and slot routines are never invoked.
    v=t.runtime()
    require(all(old[k]["sha256"]==h for k,h in v.BASE.items() if k not in (t.PACK,t.DOC)),"stock runtime")
    # Exercise the unchanged r40 all-ages/muted seed without creating a directory or file.
    files={}
    def remember(p,text,*args,**kw):
        files[p]=text
    profile=out/"roaming"/t.PROFILE
    with patch.object(Path,"mkdir",side_effect=lambda *a,**k:None),patch.object(Path,"write_text",remember),\
         patch.object(Path,"read_text",lambda p,**k:files[p]),patch.object(t,"plain",lambda p,**k:p),\
         patch.dict(t.os.environ,{}):
        env,check=v.environment(out,argparse.Namespace(resume=None,personal=True,legacy=False,probe=None))
        require(check==profile,"profile seed")
        env.update(TMPDIR=env["TEMP"],HOME=env["USERPROFILE"],XDG_CACHE_HOME=env["LOCALAPPDATA"],
                   CUDA_CACHE_PATH=env["LOCALAPPDATA"],__GL_SHADER_DISK_CACHE_PATH=env["LOCALAPPDATA"])
        t.initial(out,profile,env)
        reject("bad profile","all-ages",lambda:t.initial(out,out/"other",env))
        reject("data escape","unsafe environment",lambda:t.initial(out,profile,env|{"APPDATA":str(t.ROOT)}))
        for name in ("settings.cfg","content-rating.cfg"):
            p=profile/name
            original=files[p]
            files[p]=""
            reject(name,"all-ages",lambda:t.initial(out,profile,env))
            files[p]=original
    # Adapt only the in-memory fixture fields to test the new target; no installed evidence is emitted.
    fixed=t.ROOT/"临时/Wingless-Settings-20261220/qa/installed02"
    launch=t.document(fixed/"launch.json","2f43ebeefc1f0455f161603dc57bc9c20648c60d9f3a32eba1d54dd49dd175e0")
    term=t.document(fixed/"terminal.json","51ae55793ac260964d9843ba60596d9dd31f7a350945a427e80b5c063a406fe5")
    reject("stock receipt","invocation",lambda:t.validate_session(out,launch,term,"test"))
    launch.update(profile=str(profile),revision=t.LABEL,pck=t.PCK)
    term.update(log=str(profile/"logs/godot.log"),pck=t.PCK)
    t.validate_session(out,launch,term,"fixture")
    for k,value in [("args",launch["args"]+["--editor"]),("probe","yes"),("resume","old"),("profile",str(out)),
                    ("revision","settings02"),("host_override","bad"),("actions",[])]:
        reject("launch/"+k,"invocation",lambda:t.validate_session(out,launch|{k:value},term,"test"))
    for k,value in [("desktop_mode","other"),("timed_out",True),("returncode",1),("desktop_owned",False),
                    ("desktop_closed",False),("observer_errors",["bad"]),("errors",["bad"])]:
        reject("term/"+k,"lifecycle",lambda:t.validate_session(out,launch,term|{k:value},"test"))
    reject("stages","exit sequence",lambda:t.validate_session(out,launch,term|{"stages":[]},"test"))
    reject("error log","invalid engine log",lambda:t.validate_session(out,launch,term,"SCRIPT ERROR"))
    return {"case":case,"runner":proof["runner"],"count":len(denied),"rejected":denied,
            "scope":"Offline synthetic negatives and original fixture schema. No live run."}


def busy(proof):
    with patch.object(t.os.path,"lexists",return_value=True):
        t.approved(proof,sha(canonical(proof)))


if __name__=="__main__":
    print(canonical(tests()).decode("utf8"),end="")
