"""Bind HF4 to the frozen one-byte change; publish only an approved complete inventory."""
from stage_hf4 import *
import argparse

def manifest():
    receipt=check(JOB/PCK,*inputs())
    require(receipt==read(JOB/"delta.json"),"Candidate drift")
    files=plan()
    require(files[DOC]!=digest(HERE/DOC) and "自动显示约七秒" in (HERE/DOC).read_text("utf-8"),"Wrong instructions")
    for name in (EXE,CMD):
        require(digest(DONOR/name)==files[name],"HF2 binary drift")
    files.update({PCK: receipt["pck"], DOC:digest(HERE/DOC)})
    return {"sha256":files,"parent":PLAN,"target":str(FINAL),"delta":[PCK,DOC],
            "receipt":digest(JOB/"delta.json"),"tools":{p.name:digest(p) for p in
            (HERE/"stage_hf4.py",HERE/"publish_hf4.py",E5/"prepare_hf3.py")}}

def publish(approved):
    path=JOB/"install-plan.json"
    require(digest(path)==approved and not FINAL.exists(),"Unapproved plan or occupied target")
    contract=manifest()
    require(contract==read(path),"Plan drift")
    files=contract["sha256"]
    staged=read(WORK/"staged.json")
    require(staged["source"]==previous.PLAN and staged["script"]==digest(E5/"prepare_hf3.py") and
            staged["inventory"]==verify(STAGE,previous.initial(),False),"Stage drift")
    for n,src in [(CMD,DONOR/CMD),(DOC,HERE/DOC),(PCK,JOB/PCK),(EXE,DONOR/EXE)]:
        plain(src)
        require(src.resolve()==src and stream_copy(src,STAGE/n)==files[n] and digest(STAGE/n)==files[n],
                "Final file drift "+n)
    inventory=verify(STAGE,files,False)
    STAGE.rename(FINAL)
    save(JOB/"installed.json",{"inventory":inventory,"plan":approved,"pck":files[PCK],"exe":files[EXE],"unique_files":True})
    require(verify(FINAL,files)==inventory,"Final inventory drift")
    report={"inventory":inventory,"plan":approved,"critical":{n:digest(FINAL/n) for n in (PCK,DOC,CMD,EXE)},
            "delta":[PCK,DOC],"unchanged":len(files)-2}
    save(JOB/"postcheck.json",report)
    print(report)

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=["plan","publish"])
    parser.add_argument("--approved-plan")
    args=parser.parse_args()
    if args.action=="plan":
        data=manifest()
        save(JOB/"install-plan.json",data)
        print(digest(JOB/"install-plan.json"),data["sha256"][PCK],data["sha256"][DOC])
    else:
        publish(args.approved_plan)
