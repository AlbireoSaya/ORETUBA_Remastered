"""Publish only after independent acceptance of the exact candidate hash."""
from pathlib import Path
import argparse, re
from stage import (HERE, RELEASE, WORK, STAGE, FINAL, RC01, PLAN, PCK, EXE,
                   DOC, CMD, require, save, digest, verify, plan, initial, plain, stream_copy)
from hf1 import check, inputs, read

def approved(job, expected):
    receipt = check(job, *inputs())
    require(receipt == read(job/"delta.json") and receipt["pck"] == expected, "Unapproved build")
    record = read(job/"qualified.json")
    repeated = read(job/"rebuild.json")
    require(repeated["delta"] == digest(job/"delta.json") and repeated["pck"] == expected, "Rebuild drift")
    proof = Path(record["proof"])
    require(proof.parent.parent == job/"qualification" and proof.name == "accepted.json"
            and digest(proof) == record["sha256"] and digest(job/"delta.json") == record["delta"],
            "Evidence changed")
    accepted = read(proof)
    require(accepted["project"] == str(job/"project") and accepted["data"] == str(STAGE/"formal_data")
            and not accepted["overlays"] and digest(proof.parent/"pins.json") == accepted["pins"]
            and digest(proof.parent/"qualified.json") == accepted["qualified"], "Qualification drift")
    require(accepted["scripts"] == {k:receipt["tools"][k] for k in ("qualify.py", "qualify.gd")},
            "Validator tool drift")
    return record

def publish(job, expected):
    require(not FINAL.exists(), "Existing destination")
    proof = approved(job, expected)
    files = plan()
    doc = HERE/DOC
    files.update({PCK:expected, DOC:digest(doc)})
    require(verify(STAGE,initial(),False) == read(WORK/"staged.json")["inventory"], "Inventory drift")
    for n, src in [(CMD, RELEASE/CMD), (PCK, job/PCK), (DOC, doc), (EXE,RC01/EXE)]:
        plain(src)
        require(src.resolve() == src and stream_copy(src,STAGE/n) == files[n], "Unexpected source " + n)
    inventory = verify(STAGE, files)
    manifest = {"parent":PLAN, "proof":proof, "sha256":files, "target":str(FINAL),
                "delta":[PCK,DOC], "script":digest(HERE/"publish.py")}
    save(job/"install-plan.json", manifest)
    STAGE.rename(FINAL)
    require(verify(FINAL, files,False) == inventory, "Rename drift")
    save(job/"installed.json", {"inventory":inventory,"plan":digest(job/"install-plan.json"),
                               "pck":expected,"exe":files[EXE],"unique_files":True})
    print(inventory)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("revision")
    parser.add_argument("--approved-pck", required=True)
    args = parser.parse_args()
    require(re.fullmatch(r"r[0-9]{2,3}",args.revision), "Bad revision")
    publish(WORK/args.revision, args.approved_pck)

