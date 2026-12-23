"""Atomic, hash-bound H8 PCK update and rollback at the existing fixed entry."""
from guide_pack import *
import subprocess, tempfile, shutil

def plan(job):
    old=fixed(PIN)
    require(check_backup()==read(BACK/"verified.json"),"Backup drift")
    report=checked(job)
    again=read(job/"rebuild.json")
    require(again["delta"]==digest(job/"delta.json") and again["pck"]==report["pck"] and
            again["textures"]==report["textures"] and again["reimported"]==6,"Rebuild mismatch")
    audit=job/"texture-proof/result.json"
    proof=read(audit)
    require(set(proof)==NAMES.keys() and all(v=={"width":1254,"height":1254,"mipmaps":10,
            "rgba_after_alpha_border_fix":True} for v in proof.values()),"Texture audit drift")
    test=WORK.parent/"tests"/("verified-"+job.name+".json")
    evidence=read(test)
    require(evidence["pck"]==report["pck"] and evidence["rev"]==job.name and
            evidence["baseline"]["pck"]==PIN and set(evidence["shots"])==NAMES.keys(),"Different window test")
    return {"entry":str(ENTRY),"physical":str(DEST),"delta":[PCK],"parent":PLAN,
            "before":old,"after":{**old,PCK:report["pck"]},"bytes":report["bytes"],
            "rollback":read(BACK/"verified.json"),"rebuild":digest(job/"rebuild.json"),
            "textures":digest(audit),"private":digest(test),
            "tools":{k:digest(HERE/k) for k in ("proof.py","deploy.py","check_textures.gd")}}

def idle():
    # Inspect only Wingless process executable paths, never close any process.
    command=("[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false); "
             "Get-Process -Name Wingless -ErrorAction SilentlyContinue | ForEach-Object "
             "{ if (-not $_.Path) { exit 5 }; $_.Path }; exit 0")
    paths=subprocess.check_output(["powershell.exe","-NoProfile","-NonInteractive","-Command",command],
                                 creationflags=subprocess.CREATE_NO_WINDOW,timeout=20).decode("utf-8")
    for path in paths.splitlines():
        require(not Path(path).samefile(DEST/EXE),"Fixed game is still running")

def replace(job,approved,rollback=False):
    manifest=job/"install-plan.json"
    require(digest(manifest)==approved,"Unapproved plan")
    contract=read(manifest)
    require(contract["tools"]["deploy.py"]==digest(HERE/"deploy.py") and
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
    cli.add_argument("revision")
    cli.add_argument("--approved-plan")
    args=cli.parse_args()
    job=revision(args.revision)
    if args.action=="plan":
        data=plan(job)
        save(job/"install-plan.json",data)
        print("Approval digest",digest(job/"install-plan.json"),data["after"][PCK])
    else:
        replace(job,args.approved_plan,args.action=="rollback")
