"""Build and validate a one-script RC02 hotfix, or publish a reviewed build."""
import argparse, re, subprocess
from hashlib import sha256
from stage import (HERE, RELEASE, BASE, WORK, STAGE, FINAL, RC01, PLAN, PIN,
                   PCK, EXE, DOC, CMD, sys, json, require, save, digest, verify,
                   plan, initial, plain, stream_copy)
from common import heavy, pack
from pck import write_pack

PERF = RELEASE.parent/"perf"
sys.path.insert(0, str(PERF))
from qualify import pins

SCRIPT = "formal/ot_opening_movie.gd"
OVERLAY = HERE.parent/"project"
CONFIG = "6ef977fde40af6dd2a79ed4241060c40546b8a79e1ce638a4de11819c03f75db"
TOOLS = [HERE/"stage.py", HERE/"hf1.py", RELEASE/"pck.py", PERF/"qualify.py", PERF/"qualify.gd"]

def sha(b):
    return sha256(b).hexdigest()

def inputs():
    plan()
    reader = pack.recipe()[4]
    base = reader.bundle(BASE/PCK, PIN)
    require(len(base) == 851 and b"Wingless/Candidate-20261212-RC02" in base["project.binary"], "Wrong profile")
    require({n for n,_ in walk_plain(OVERLAY)} == {SCRIPT}, "Unexpected overlay")
    raw = (OVERLAY/SCRIPT).read_bytes()
    require(raw != base[SCRIPT] and raw.decode("utf-8").startswith("extends "), "Invalid patch")
    for name, data in base.items():
        if name.endswith(".gd"):
            require((BASE/"project"/name).read_bytes() == data, "Baseline drift " + name)
    return base, raw

def walk_plain(root):
    from prepare import walk
    return walk(root)

def check(job, base, raw):
    file = job/PCK
    fingerprint = digest(file)
    data = pack.recipe()[4].bundle(file, fingerprint)
    require(base.keys() == data.keys() and [n for n in base if base[n] != data[n]] == [SCRIPT]
            and data[SCRIPT] == raw, "Unapproved PCK delta")
    return {"pck":fingerprint, "base":PIN, "plan":PLAN, "items":len(data), "changed":SCRIPT,
            "before":sha(base[SCRIPT]), "after":sha(raw), "config":sha(data["project.binary"]),
            "tools":{f.name:digest(f) for f in TOOLS}}

def build(job):
    base, raw = inputs()
    job.mkdir(parents=True)
    data = {**base, SCRIPT:raw}
    write_pack(BASE/PCK, data, job/PCK)
    receipt = check(job, base, raw)
    project = job/"project"
    for n, content in data.items():
        if n.endswith((".gd",".gdshader",".json")) or n == ".godot/global_script_class_cache.cfg":
            dest = project/n
            dest.parent.mkdir(parents=True,exist_ok=True)
            with dest.open("xb") as f:
                f.write(content)
    require(stream_copy(BASE/"project/project.godot", project/"project.godot") == CONFIG, "Project config drift")
    before = pins(project)
    require(all(v["actual"] == v["expected"] and SCRIPT not in v["files"] for v in before.values()), "Pin drift")
    require(before == pins(BASE/"project"), "Validator set changed")
    save(job/"delta.json", receipt)
    print(receipt,flush=True)

def qualify(job):
    require((WORK/"staged.json").exists(), "Stage data first")
    require(check(job, *inputs()) == read(job/"delta.json"), "Build drift")
    candidate = pack.recipe()[4].bundle(job/PCK, read(job/"delta.json")["pck"])
    expected = {n:sha(b) for n,b in candidate.items() if n.endswith((".gd",".gdshader",".json")) or n == ".godot/global_script_class_cache.cfg"}
    expected["project.godot"] = CONFIG
    verify(job/"project", expected)
    with heavy():
        subprocess.run([sys.executable,"-B","-X","utf8",str(PERF/"qualify.py"),
                        "--project",str(job/"project"),"--data",str(STAGE/"formal_data"),
                        "--evidence",str(job/"qualification")], check=True, timeout=330,
                       creationflags=subprocess.CREATE_NO_WINDOW)
    verify(job/"project", expected)
    proof, = (job/"qualification").glob("*/accepted.json")
    require(read(proof)["qualified"] and not read(proof)["overlays"], "No full proof")
    save(job/"qualified.json", {"proof":str(proof),"sha256":digest(proof),"delta":digest(job/"delta.json")})

def read(path):
    return json.loads(path.read_bytes())

if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("action", choices=["build","qualify"])
    a.add_argument("revision")
    args = a.parse_args()
    require(re.fullmatch(r"r[0-9]{2,3}", args.revision), "Bad revision")
    {"build":build, "qualify":qualify}[args.action](WORK/args.revision)

