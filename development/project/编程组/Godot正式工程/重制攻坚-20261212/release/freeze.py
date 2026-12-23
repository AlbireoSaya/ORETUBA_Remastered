"""Reconcile current overlay paths with every reviewed manifest before freezing."""
from common import *
from light import changes,OWNERS
import joint,build,assets,re
def record(job):
    versions={"core":"04","system":"03","flow":"02","runtime":"02","chapters":"02","script":"02","finale":"01","perf":"03"}
    sets={}
    for owner,v in versions.items():
        audit=T/"独审"/f"A1-{owner}-r{v}.md"
        text=audit.read_text("utf-8-sig")
        p,s=changes([owner])
        root=T if owner in ("chapters","runtime","script") else W
        file=root/owner/("差量清单-r02.sha256" if owner=="script" else "manifest-r"+v+".json")
        require(digest(file) in text and "通过" in text, "Unverified review "+owner)
        if owner=="script":
            path=T/"script/交付清单.sha256"
            require(digest(path) in text,"Wrong original script ledger")
            ledger={n:h for h,n in [line.split("  ",1) for line in path.read_text("utf-8-sig").splitlines()]}
            d={k:ledger[f.relative_to(ROOT).as_posix()] for k,f in p.items()}
            a={k:ledger[f.relative_to(ROOT).as_posix()] for k,f in s.items()}
            require(len(d)==1 and len(a)==740,"Wrong script count")
        else:
            m=json.loads(file.read_bytes())
            def select(group,head):
                return {k[len(head):]:(val["sha256"] if isinstance(val,dict) else val) for k,val in group.items() if k.startswith(head)}
            if owner=="runtime":
                d=select(m["source"],"project/")
                a=select(m["sidecars"],"")
            elif owner=="finale":
                d=select(m["files"],"project/")
                a=select({**m["files"],**m["evidence"]},"sidecars/")
            elif owner=="perf":
                d=select(m["W_perf"],"project/")
                a={}
            else:
                d=m["project"]
                a=m.get("sidecars",{})
        for kind,src,expected in [("project",p,d),("sidecars",s,a)]:
            actual={key:digest(f) for key,f in src.items()}
            mismatch=[key for key in actual.keys()|expected.keys() if actual.get(key)!=expected.get(key)]
            require(not mismatch,f"Mismatch {owner} {kind} {mismatch[:6]}")
        print(owner,v,len(p),len(s),digest(file),flush=True)
        sets[owner]={"revision":v,"manifest":digest(file),"audit":digest(audit),"project":d,"sidecars":a}
    require(not job.exists(),f"Existing {job}")
    job.mkdir()
    save(job/"reviewed.json",sets)
    joint.snapshot(job)
    snap=json.loads((job/"inputs.json").read_bytes())
    for info in sets.values():
        for category in ("project","sidecars"):
            require(all(snap[category][n]==h for n,h in info[category].items()),"Frozen input drift")
    print("Reviewed",digest(job/"reviewed.json"),flush=True)
if __name__=="__main__":
    require(re.fullmatch("joint-rc[0-9]+",sys.argv[1]),"Unexpected job")
    record(STAGE/sys.argv[1])
