"""Plan the independent HF5 installation. Stage without a runner and publish only by approved digest."""
from proof_hf5 import *
import prepare_hf3 as previous
from prepare_hf3 import EXE, CMD, DOC, plain

STAGE=Path("E:/Wingless-20261213-HF5-stage")
FINAL=Path("E:/Wingless-20261213-HF5")
TOOLS=[HERE/"proof_hf5.py",HERE/"publish_hf5.py",previous.HERE/"prepare_hf3.py",
       previous.RELEASE/"pck.py",previous.RELEASE/"candidate.py",previous.RELEASE/"prepare.py"]

def stage():
    inventory()
    previous.STAGE,previous.FINAL,previous.WORK=STAGE,FINAL,WORK
    previous.stage()

def preflight(job):
    require(not FINAL.exists(),"Occupied target")
    receipt,_,expected=checked(job)
    verify(job/"project",expected)
    require(scripts(OVERLAY)==scripts(job/"frozen"),"Active sources differ from preview")
    delta=digest(job/"delta.json")
    require(read(job/"rebuild.json")=={"pck":receipt["pck"],"bytes":(job/PCK).stat().st_size,"delta":delta},
            "Rebuild drift")
    record=read(job/"qualified.json")
    proof=Path(record["proof"])
    require(proof.parent.parent==job/"qualification" and proof.name=="accepted.json" and
            proof.resolve()==proof and digest(proof)==record["sha256"] and record["delta"]==delta,
            "Qualification drift")
    accepted=read(proof)
    require(accepted["project"]==str(job/"project") and accepted["data"]==str(DATA)
            and not accepted["overlays"] and digest(proof.parent/"pins.json")==accepted["pins"]
            and read(proof.parent/"pins.json")==pins(job/"project")
            and digest(proof.parent/"qualified.json")==accepted["qualified"]
            and not read(proof.parent/"qualified.json")["errors"],"Incorrect eligibility receipt")
    prior=hf4.BASE/"qualification/proof-lwgu9dre/accepted.json"
    require(digest(prior)=="aaf5fd7c1de32cf3756219d9be9d38e7f9331a3e73d8ec798007a73b86ae705a"
            and read(prior)["pins"]==accepted["pins"]
            and read(prior)["scripts"]==accepted["scripts"]=={n:digest(PERF/n) for n in ("qualify.py","qualify.gd")},
            "Changed validators or source signatures")
    files=inventory()
    for name in (EXE,CMD):
        require(digest(DONOR/name)==files[name],"Donor drift")
    changes={PCK:receipt["pck"],DOC:digest(HERE/DOC)}
    require(all(files[n]!=h for n,h in changes.items()),"Expected HF5 instructions and payload")
    return {"parent":PLAN,"proof":record,"sha256":{**files,**changes},"target":str(FINAL),
            "delta":[PCK,DOC],"tools":{p.name:digest(p) for p in TOOLS},"rebuild":digest(job/"rebuild.json")}

def publish(job,approved):
    path=job/"install-plan.json"
    require(digest(path)==approved,"Unapproved plan")
    manifest=preflight(job)
    require(manifest==read(path),"Plan drift")
    files=manifest["sha256"]
    staged=read(WORK/"staged.json")
    require(staged["source"]==previous.PLAN and staged["script"]==digest(previous.HERE/"prepare_hf3.py") and
            staged["inventory"]==verify(STAGE,previous.initial(),False),"Stage drift")
    for n,src in [(CMD,DONOR/CMD),(DOC,HERE/DOC),(PCK,job/PCK),(EXE,DONOR/EXE)]:
        plain(src)
        require(src.resolve()==src and stream_copy(src,STAGE/n)==files[n],"Unexpected source "+n)
    counts=verify(STAGE,files)
    STAGE.rename(FINAL)
    require(verify(FINAL,files,False)==counts,"Rename drift")
    save(job/"installed.json",{"inventory":counts,"plan":approved,"pck":files[PCK],"exe":files[EXE],"unique_files":True})
    require(verify(FINAL,files)==counts,"Final inventory drift")
    report={"inventory":counts,"plan":approved,"critical":{n:digest(FINAL/n) for n in (PCK,DOC,CMD,EXE)},
            "delta":[PCK,DOC],"unchanged":len(files)-2}
    save(job/"postcheck.json",report)
    print(report)

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=["stage","plan","publish"])
    parser.add_argument("revision",nargs="?")
    parser.add_argument("--approved-plan")
    args=parser.parse_args()
    if args.action=="stage":
        stage()
    elif args.action=="plan":
        job=revision(args.revision)
        data=preflight(job)
        save(job/"install-plan.json",data)
        print(digest(job/"install-plan.json"),data["sha256"][PCK],data["sha256"][DOC])
    else:
        publish(revision(args.revision),args.approved_plan)
