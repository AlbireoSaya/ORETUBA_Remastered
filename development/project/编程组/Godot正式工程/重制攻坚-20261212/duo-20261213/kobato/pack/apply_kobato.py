"""Apply only the approved PCK at the existing H8 entry, or revert H8 r02 to r01."""
from verify_kobato import checked,GOOD
from kobato import *
from deploy import idle
import tempfile, shutil, os

def plan(job):
    old=fixed(PIN)
    require(old==baseline() and check_backup()==read(BACK/"verified.json"),"Backup drift")
    report=checked()
    again=read(job/"rebuild.json")
    audit=job/"texture-proof/result.json"
    require(again["delta"]==digest(job/"delta.json") and again["pck"]==report["pck"]
            and again["textures"]==report["textures"] and again["reimported"]==1
            and again["readback"]==digest(audit) and read(audit)=={"kobato":GOOD},"Rebuild mismatch")
    root=WORK.parent/"tests"
    test=root/"verified-r02.json"
    evidence=read(test)
    require(evidence["pck"]==report["pck"] and evidence["rev"]==job.name and
            evidence["baseline"]["pck"]==PIN and set(evidence["shots"])=={"kobato"} and
            digest(root/"verified-r01.json")==read(PARENT/"install-plan.json")["private"] and
            evidence["baseline"]==read(root/"verified-r01.json")["candidate"],"Prior test drift")
    cases={}
    for label,name in [("initial","r02-duo"),("candidate","r02-repeat")]:
        row=evidence[label]
        case=root/name
        receipt=read(case/"receipt.json")
        result=read(case/"result.json")
        require(row["run"]==name and row["receipt"]==digest(case/"receipt.json") and
                row["events"]==digest(case/"events.jsonl") and receipt["pck"]==report["pck"]
                and receipt["delta"]==read(job/"delta.json") and receipt["report"]==result and
                receipt["desktop_closed"] and receipt["cleanup_ok"],"Window receipt drift "+name)
        checks=result["checks"]
        failures={n for n,v in checks.items() if v is not True}
        require(len(checks)==76 and failures==({"preview_matches_choice"} if label=="initial" else set())
                and receipt["ok"]==result["ok"]==(not failures),"Unexpected window results "+name)
        cases[label]=result["facts"]
    initial=cases["initial"]
    final=cases["candidate"]
    require({k:final[k] for k in initial}==initial and all(initial[k]==evidence["baseline"]["facts"][k]
            for k in [*importer.NAMES,"free"]),"Other hero or free-exploration drift")
    shot=root/"r02-duo/kobato.png"
    require(evidence["shots"]["kobato"]==digest(shot),"Unexpected confirmed screenshot")
    comparison=final["render_comparison"]
    from PIL import Image
    with Image.open(shot) as im:
        require(im.mode=="RGBA" and im.size==(1280,960) and sha(im.tobytes())==comparison["selected_rgba"],
                "Selected frame differs from repeat")
    require(comparison["changed"]==325 and comparison["opaque_conflicts"]==0 and
            comparison["preview_sha"]==initial["kobato"]["center_sha"]!=comparison["selected_sha"],
            "Unexpected preview vs. selected differences")
    return {"entry":str(ENTRY),"physical":str(DEST),"delta":[PCK],"parent":PLAN,
            "before":old,"after":{**old,PCK:report["pck"]},"bytes":report["bytes"],
            "rollback":read(BACK/"verified.json"),"rebuild":digest(job/"rebuild.json"),
            "textures":digest(audit),"private":digest(test),"tools":{p.name:digest(p) for p in
                (HERE/"verify_kobato.py",HERE/"apply_kobato.py",HERE/"check_kobato.gd",PREV/"deploy.py")}}

def replace(job,approved,rollback=False):
    manifest=job/"install-plan.json"
    require(digest(manifest)==approved,"Unapproved plan")
    contract=read(manifest)
    require(contract["tools"]["apply_kobato.py"]==digest(HERE/"apply_kobato.py") and contract["tools"]["deploy.py"]==digest(PREV/"deploy.py") and
            contract["entry"]==str(ENTRY) and contract["physical"]==str(DEST) and
            contract["before"]==baseline() and contract["rollback"]==check_backup(),"Destination or backup drift")
    if rollback:
        require(read(job/"postcheck.json")["plan"]==approved,"No approved installed H8 receipt")
        src=BACK/PCK
        old,new=contract["after"],contract["before"]
        receipt=job/"rollback.json"
    else:
        require(plan(job)==contract,"Plan drift")
        src=job/PCK
        old,new=contract["before"],contract["after"]
        receipt=job/"postcheck.json"
    require(not receipt.exists() and fixed(old[PCK])==old and digest(src)==new[PCK],"Source or target drift")
    idle()
    # Stream to a fresh, non-launchable file in the physical target directory.
    # Only the owned temporary file is eligible for cleanup if the atomic rename fails.
    fd,name=tempfile.mkstemp(dir=DEST,prefix=".wingless-h8-",suffix=".tmp")
    tmp=Path(name)
    try:
        with os.fdopen(fd,"wb") as w,src.open("rb") as r:
            shutil.copyfileobj(r,w,1024*1024)
            w.flush()
            os.fsync(w.fileno())
        plain(tmp,unique=True)
        require(tmp.resolve(strict=True)==tmp and digest(tmp)==new[PCK] and fixed(old[PCK])==old,
                "Changed while staging")
        idle()
        os.replace(tmp,DEST/PCK)
    finally:
        if tmp.exists() and tmp.parent==DEST and tmp.resolve(strict=True)==tmp:
            plain(tmp,unique=True)
            tmp.unlink()
    actual=fixed(new[PCK])
    require(actual==new and digest(DEST/PCK)==new[PCK] and check_backup()==contract["rollback"],"Readback mismatch")
    record={"plan":approved,"entry":str(ENTRY),"physical":str(DEST),"critical":actual,
            "previous":old[PCK],"delta":[PCK],"bytes":(DEST/PCK).stat().st_size,"backup":check_backup()}
    save(receipt,record)
    print(record)

if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action",choices=["plan","publish","rollback"])
    cli.add_argument("revision",choices=["r02"])
    cli.add_argument("--approved-plan")
    args=cli.parse_args()
    job=JOB
    if args.action=="plan":
        data=plan(job)
        save(job/"install-plan.json",data)
        print("Approval digest",digest(job/"install-plan.json"),data["after"][PCK])
    else:
        replace(job,args.approved_plan,args.action=="rollback")
