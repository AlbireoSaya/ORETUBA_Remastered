"""Freeze verified RC02 proofs, hashes and changed source ownership."""
import argparse,re,zipfile,json,wave
from b2_build import NEW, RC01, PROFILE2, W, HERE, job_for, OUTPUT, read, require, save, digest, changes, OWNERS, SCRIPT, INDEX, PIN1
from b2_suite import CASES
from common import ROOT
from b2_install import CMD, DOC

def audit_assets(job):
    manifest=read(job/"inputs.json")
    audit=read(job/"asset-audit.json")
    sounds=W.parents[2]/"UI组/六套界面体验稿-r01/十二月来信-r08/sound"
    table={}
    for key,item in audit["imports"].items():
        if not key.startswith("assets/h12_audio/"):
            continue
        src=sounds/key.split("/")[-1]
        require(digest(src)==manifest["project"][key]==digest(job/"project"/key),"Not the UI group WAV "+key)
        with wave.open(str(src),"rb") as f:
            table[key]={"source":str(src.relative_to(ROOT)),"sha256":digest(src),"packed":item["packed_sha256"],
                        "sample_rate":f.getframerate(),"samples":f.getnframes(),"channels":f.getnchannels()}
    require(len(table)==14,"Missing UI audio")
    return table

def compare(job):
    manifest=read(job/"inputs.json")
    raw=read(job/"delta.json")["profile_inputs"]
    producer={**manifest["project"],**raw}
    p,s=changes(OWNERS)
    require(set(p)==set(producer) and set(s)==set(manifest["sidecars"]),"Package inventory movement")
    for paths,hashes in [(p,producer),(s,manifest["sidecars"])]:
        stale=[n for n,f in paths.items() if digest(f)!=hashes[n]]
        require(not stale,"Producer changed after freeze "+str(stale))
    return {"producer_files":len(p),"external_files":len(s),"derived_profile":{k:manifest["project"][k] for k in raw},
        "sounds":audit_assets(job),"templates":{str(x.relative_to(HERE)):digest(x) for x in (HERE/"成品说明-RC02.md",HERE/CMD)}}

def seal(job):
    require(digest(RC01/"Wingless.pck")==PIN1,"Changed RC01")
    pin=digest(NEW/"Wingless.pck")
    manifest=read(job/"inputs.json")
    full=read(job/"verified.json")
    report=read(job/"installed.json")
    cases=read(job/"private-runs.json")
    require(report["plan"]==digest(job/"install-plan.json") and pin==full["sha256"],"Changed package")
    require(set(cases)==set(CASES),"Missing cases")
    require(all(r.get("package",pin)==pin for r in cases.values()),"Wrong PCK in suite")
    proof=read(job/"source-proof.json")
    archive=HERE/"Wingless-source-RC02.pyz"
    require(proof["sha256"]==digest(archive) and proof["install"]==digest(job/"installed.json"),"Wrong archive")
    with zipfile.ZipFile(archive) as f:
        index=json.loads(f.read("index.json"))
    require(index["pck"]==pin and index["scope"]=="release","Archive has a different delivery")
    require(read(job/"actual-sources.json")=={k[8:]:v for k,v in index["files"].items() if k.startswith("project/")},"Archive project drift")
    side=read(job/"install-plan.json")["sha256"]
    require(index["sidecars"]=={k:v for k,v in side.items() if "/" in k},"Archive data changed")
    require(digest(NEW/INDEX)==manifest["sidecars"][INDEX],"Script index changed")
    migration=list(job.glob("migration-test-*/accepted.json"))
    require(len(migration)==1 and read(migration[0])["candidate"]==pin,"Missing migration proof")
    evidence={path.name:digest(path) for path in job.glob("*.json") if path.name!="delivery.json"}
    evidence.update({str(path.relative_to(job)):digest(path) for path in [*job.glob("*.png"),*migration]})
    extra={f.name:digest(f) for f in HERE.iterdir() if f.is_file() and f.suffix in {".gd",".py",".md",".ps1",".cmd"}}
    data={"pck":pin,"parent":PIN1,"game":str(NEW),"profile":PROFILE2,"sources":str(archive),"archive":digest(archive),
        "rc01_preserved":True,"inputs":digest(job/"inputs.json"),"files":report["inventory"],"delta_bytes":report["delta_bytes"],
        "runs":len(cases),"checks":sum(r["checks"] for r in cases.values()),"frames":sum(len(r["frames"]) for r in cases.values()),
        "evidence":evidence,"tools":extra,"source_checks":compare(job)}
    save(job/"delivery.json",data)
    print("Sealed",digest(job/"delivery.json"),pin,data["runs"],data["checks"],data["frames"])

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("revision")
    ap.add_argument("action",choices=["audit","seal"])
    args=ap.parse_args()
    job=job_for(args.revision)
    if args.action=="audit":
        summary=compare(job)
        save(job/"source-verification.json",summary)
        print("Producer paths and UI sounds verified",summary["producer_files"],summary["external_files"],len(summary["sounds"]))
    else:
        seal(job)
