"""Replace only the fixed PCK by same-directory rename. No open file is edited in place."""
from verify_title import *
from deploy import idle
import argparse,os,tempfile

def plan():
    original=baseline()
    require(fixed(PIN)==original,"Installed H8 baseline drift")
    require("来自个人汉化者AlbireoSaya 模型&工具:Deepseek v4.1 flash+ZCode" in (ENTRY/DOC).read_text("utf-8"),
            "Missing credit in unchanged manual")
    report=verify()
    require(read(JOB/"rebuild.json")==report,"Independent check drift")
    return {"entry":str(ENTRY),"physical":str(DEST),"parent":PLAN,"before":original,
            "after":{**original,PCK:report["pck"]},"title":TITLE,"profile":PROFILE,
            "delta":[PCK],"bytes":(JOB/PCK).stat().st_size,"rollback":report["rollback"],
            "rebuild":digest(JOB/"rebuild.json"),"tools":{p.name:digest(p) for p in
              [HERE/"title_patch.py",HERE/"verify_title.py",HERE/"install_title.py",H8/"fixed.py",H8/"deploy.py"]}}

def apply(approved,rollback,allow_open):
    path=JOB/"install-plan.json"
    require(digest(path)==approved,"Unapproved title plan")
    c=read(path)
    require(c["entry"]==str(ENTRY) and c["physical"]==str(DEST) and c["before"]==baseline() and
            c["rollback"]==fallback() and c["tools"]["install_title.py"]==digest(HERE/"install_title.py"),
            "Contract drift")
    if rollback:
        require(read(JOB/"postcheck.json")["plan"]==approved and not allow_open,"Close the game before rollback")
        src=PARENT/PCK
        old,new=c["after"],c["before"]
        out=JOB/"rollback.json"
    else:
        require(plan()==c,"Plan no longer applies")
        src=JOB/PCK
        old,new=c["before"],c["after"]
        out=JOB/"postcheck.json"
    require(not out.exists() and fixed(old[PCK])==old and digest(src)==new[PCK],"Unexpected current package")
    if not allow_open:
        idle()
    # On Windows os.replace uses ordinary rename semantics. A sharing violation
    # leaves the running package in place. Never close handles or force access.
    fd,name=tempfile.mkstemp(dir=DEST,prefix=".wingless-i9-",suffix=".tmp")
    tmp=Path(name)
    try:
        with os.fdopen(fd,"wb") as fp,src.open("rb") as rp:
            shutil.copyfileobj(rp,fp,1048576)
            fp.flush()
            os.fsync(fp.fileno())
        plain(tmp,unique=True)
        require(tmp.resolve(strict=True)==tmp and digest(tmp)==new[PCK] and fixed(old[PCK])==old,
                "Changed while staging")
        if not allow_open:
            idle()
        os.replace(tmp,DEST/PCK)
    finally:
        if tmp.exists() and tmp.parent==DEST and tmp.resolve(strict=True)==tmp:
            plain(tmp,unique=True)
            tmp.unlink()
    actual=fixed(new[PCK])
    require(actual==new and digest(DEST/PCK)==new[PCK] and fallback()==c["rollback"],"Readback failure")
    rec={"plan":approved,"critical":actual,"entry":str(ENTRY),"physical":str(DEST),"delta":[PCK],
         "previous":old[PCK],"rollback":c["rollback"],"bytes":(DEST/PCK).stat().st_size,
         "atomic_rename":True,"permitted_while_open":allow_open,"profile":PROFILE,"title":OLD if rollback else TITLE}
    save(out,rec)
    print(rec)

if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action",choices=["plan","publish","rollback"])
    cli.add_argument("--approved-plan")
    cli.add_argument("--allow-open",action="store_true",
                     help="Only for the approved offset-preserving title change, with explicit launch-time permission.")
    args=cli.parse_args()
    if args.action=="plan":
        data=plan()
        save(JOB/"install-plan.json",data)
        print(digest(JOB/"install-plan.json"),data["after"][PCK])
    else:
        apply(args.approved_plan,args.action=="rollback",args.allow_open)
