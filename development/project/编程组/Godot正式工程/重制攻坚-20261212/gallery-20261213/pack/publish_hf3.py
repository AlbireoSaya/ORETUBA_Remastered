"""Check qualified E5 revisions and publish only the explicitly approved PCK and instructions."""
import argparse
from pathlib import Path
from prepare_hf3 import (HERE, RELEASE, PCK, DOC, EXE, CMD, WORK, STAGE, FINAL, PLAN, DONOR,
                         parent_plan, initial, verify, require, stream_copy, plain, digest, save)
from hf3 import read, checked, revision, scripts, OVERLAY, pins, APPROVED_PATHS

def preflight(job):
    require(not FINAL.exists(), "HF3 already exists")
    receipt,_ = checked(job)
    require(set(receipt["changed"])==APPROVED_PATHS, "Incomplete gallery, unlock, or note layer")
    require(scripts(OVERLAY) == scripts(job/"frozen"), "Active sources differ from the candidate")
    delta = digest(job/"delta.json")
    again = read(job/"rebuild.json")
    require(again == {"pck":receipt["pck"], "bytes":(job/PCK).stat().st_size, "delta":delta}, "Rebuild drift")
    record = read(job/"qualified.json")
    proof = Path(record["proof"])
    require(proof.parent.parent == job/"qualification" and proof.name == "accepted.json" and
            proof.resolve() == proof and digest(proof) == record["sha256"] and record["delta"] == delta,
            "Qualification drift")
    accepted = read(proof)
    require(accepted["project"] == str(job/"project") and accepted["data"] == str(STAGE/"formal_data")
            and not accepted["overlays"] and digest(proof.parent/"pins.json") == accepted["pins"]
            and read(proof.parent/"pins.json") == pins(job/"project")
            and digest(proof.parent/"qualified.json") == accepted["qualified"]
            and not read(proof.parent/"qualified.json")["errors"], "Incorrect eligibility receipt")
    require(accepted["scripts"] == {k:receipt["tools"][k] for k in ("qualify.py", "qualify.gd")},
            "Changed validators")
    stage = read(WORK/"staged.json")
    require(stage["source"] == PLAN and stage["script"] == digest(HERE/"prepare_hf3.py") and verify(STAGE,initial(),False) == stage["inventory"],
            "Stage drift")
    files = parent_plan()
    changes = {PCK:receipt["pck"], DOC:digest(HERE/DOC)}
    require(all(files[n]!=h for n,h in changes.items()), "Expected HF3 instructions and payload")
    return {"parent":PLAN, "proof":record, "sha256":{**files,**changes}, "target":str(FINAL),
            "delta":[PCK,DOC], "script":digest(HERE/"publish_hf3.py"),"rebuild":digest(job/"rebuild.json")}

def verify_release(job):
    plan = read(job/"install-plan.json")
    files = plan["sha256"]
    before = parent_plan()
    require(files.keys()==before.keys() and sorted(n for n,h in files.items() if h!=before[n])==sorted([PCK,DOC])
            and files[PCK]==read(job/"delta.json")["pck"] and files[DOC]==digest(HERE/DOC)
            and plan["parent"]==PLAN and plan["target"]==str(FINAL),"Unapproved file changes")
    inventory = verify(FINAL,files)
    require(read(job/"installed.json")["inventory"] == inventory,"Final inventory drift")
    report = {"inventory":inventory,"plan":digest(job/"install-plan.json"),"delta":[PCK,DOC],
              "critical":{n:digest(FINAL/n) for n in (PCK,DOC,EXE,CMD)},"unchanged":len(files)-2}
    save(job/"postcheck.json",report)
    print(report)

def publish(job,approved):
    require(digest(job/"install-plan.json")==approved, "Unapproved plan")
    manifest = preflight(job)
    require(manifest == read(job/"install-plan.json"), "Plan drift")
    files = manifest["sha256"]
    for n,src in [(CMD,DONOR/CMD),(DOC,HERE/DOC),(PCK,job/PCK),(EXE,DONOR/EXE)]:
        plain(src)
        require(src.resolve()==src and stream_copy(src,STAGE/n)==files[n], "Unexpected source " + n)
    inventory = verify(STAGE,files)
    STAGE.rename(FINAL)
    require(verify(FINAL,files,False) == inventory,"Rename drift")
    save(job/"installed.json",{"inventory":inventory,"plan":approved,"pck":files[PCK],
                               "exe":files[EXE],"unique_files":True})
    verify_release(job)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("plan","publish","postcheck"))
    parser.add_argument("revision")
    parser.add_argument("--approved-plan")
    args = parser.parse_args()
    job = revision(args.revision)
    if args.action == "plan":
        manifest = preflight(job)
        save(job/"install-plan.json",manifest)
        print("Plan",digest(job/"install-plan.json"),"PCK",manifest["sha256"][PCK],"DOC",manifest["sha256"][DOC])
    elif args.action == "postcheck":
        verify_release(job)
    else:
        publish(job,args.approved_plan)


