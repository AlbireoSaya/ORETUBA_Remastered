"""Assemble plain Godot scripts into the pinned HF1 pack without re-exporting assets."""
import argparse, re, subprocess, sys, tempfile
from pathlib import Path
from prepare_hf2 import (HERE, HF1, PARENT, BASE, WORK, STAGE, RELEASE, PIN, PLAN, PCK,
                         require, save, digest, verify, parent_plan, stream_copy)
import hf1
from hf1 import sha, pack, read, pins, write_pack, CONFIG, PERF, heavy
from prepare import walk

OVERLAY = HERE.parent/"project"
TOOLS = [HERE/"prepare_hf2.py", HERE/"hf2.py", *hf1.TOOLS]
RETAIN = {"dialogue/dialogue_controls.gd", "formal/ui/h12_reader.gd"}
EXCLUDE = {"dialogue/hud_feather.gd", "formal/ui/h12_reading_note.gd"}
APPROVED_PATHS = {
    "flowchart/flow_sheets.gd", "formal/navigation.gd", "formal/ota_notice_view.gd",
    "formal/player.gd", "formal/title_startup.gd", "formal/ui/h12.gd", "formal/ui/h12_confirm.gd",
    "formal/ui/h12_story_sheet.gd", "formal/ui/interface_audio.gd", "formal/ui/player_ui.gd",
    "formal/ui/title_panel.gd", "system/settings.gd", "system/system_ui.gd",
}
ENTRIES = [*sorted(RETAIN), "formal/player.gd", "formal/title_startup.gd", "formal/ui/title_panel.gd",
           "formal/ot_opening_movie.gd", "project.binary"]

def scripts(root):
    delta = {}
    for key,info in walk(root):
        require(re.fullmatch(r"(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_-]+\.gd",key) and
                0 < info.st_size < 2**21, "Unexpected D4 entry " + key)
        data = (root/key).read_bytes()
        data.decode("utf-8")
        delta[key] = data
    require(delta and hf1.SCRIPT not in delta, "Missing UI changes or opening movie replacement")
    require(not (delta.keys() & (RETAIN | EXCLUDE)), "Suspended HUD or annotation layer detected")
    require(not any(token in b for b in delta.values() for token in
                    (b"hud_feather.gd", b"h12_reading_note.gd", b"clear_reading_note(")),
            "Stale reference to a withdrawn UI script")
    return delta

def inputs(source):
    parent_plan()
    baseline, patch = hf1.inputs()
    baseline[hf1.SCRIPT] = patch
    parent = pack.recipe()[4].bundle(PARENT/PCK, PIN)
    require(parent == baseline, "HF1 does not match B2 and opening patch")
    delta = scripts(source)
    require(len({n.casefold() for n in parent.keys()|delta.keys()}) == len(parent.keys()|delta.keys()),
            "Ambiguous paths")
    for n,b in delta.items():
        if n not in parent:
            require(not re.search(rb"(?m)^class_name\b", b) and n+"c" not in parent and n+".remap" not in parent,
                    "New script requires editor metadata " + n)
    return parent, delta

def check(job, parent, delta):
    stamp = digest(job/PCK)
    data = pack.recipe()[4].bundle(job/PCK, stamp)
    require(data == {**parent, **delta}, "Unexpected resource changes")
    require(all(data[n] == parent[n] for n in RETAIN) and not EXCLUDE.intersection(data),
            "HF1 dialogue or annotation mismatch")
    changed = sorted(n for n in delta if parent.get(n) != delta[n])
    require(set(changed) == set(delta) == APPROVED_PATHS, "Review D4 script inventory before export")
    return {"pck":stamp, "base":PIN, "plan":PLAN, "items":len(data),
            "entries":{n:sha(data[n]) for n in ENTRIES}, "changed":changed,
            "added":sorted(delta.keys()-parent.keys()),
            "before":{n:sha(parent[n]) for n in delta if n in parent},
            "after":{n:sha(b) for n,b in delta.items()},
            "tools":{p.name:digest(p) for p in TOOLS}}

def write(root, files):
    for key,data in files.items():
        p = root/key
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("xb") as f:
            f.write(data)

def project_files(data):
    return {n:b for n,b in data.items() if n.endswith((".gd",".gdshader",".json"))
            or n == ".godot/global_script_class_cache.cfg"}

def build(job):
    parent, delta = inputs(OVERLAY)
    job.mkdir(parents=True)
    write(job/"frozen",delta)
    data = {**parent, **delta}
    write_pack(PARENT/PCK, data, job/PCK)
    report = check(job,parent,delta)
    project = job/"project"
    write(project,project_files(data))
    require(stream_copy(BASE/"project/project.godot",project/"project.godot") == CONFIG,"Project changed")
    proof = pins(project)
    require(all(row["expected"] == row["actual"] for row in proof.values()) and proof == pins(BASE/"project"),
            "Performance inputs changed")
    require(scripts(job/"frozen") == delta == scripts(OVERLAY),"Overlay changed during build")
    save(job/"delta.json", report)
    print(job,report["pck"],report["changed"])

def checked(job):
    parent, delta = inputs(job/"frozen")
    report = check(job,parent,delta)
    require(report == read(job/"delta.json"),"Package receipt mismatch")
    expected = {k:sha(b) for k,b in project_files({**parent,**delta}).items()}
    expected["project.godot"] = CONFIG
    verify(job/"project",expected)
    return report,expected

def rebuild(job):
    report,_ = checked(job)
    # Regenerate directly from B2 and both layers, skipping the C3 PCK as prototype.
    base,patch = hf1.inputs()
    base[hf1.SCRIPT] = patch
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        path = Path(tmp)/PCK
        write_pack(BASE/PCK, {**base, **scripts(job/"frozen")},path)
        require(digest(path) == report["pck"], "B2 rebuild mismatch")
        save(job/"rebuild.json", {"delta":digest(job/"delta.json"),"pck":report["pck"],"bytes":path.stat().st_size})
    print(report["pck"])

def qualify(job):
    require(read(WORK/"staged.json")["source"] == PLAN, "Missing HF2 stage")
    report,expected = checked(job)
    require(not (job/"qualification").exists(), "Existing qualification")
    with heavy():
        subprocess.run([sys.executable,"-B","-X","utf8",str(PERF/"qualify.py"),
                        "--project",str(job/"project"),"--data",str(STAGE/"formal_data"),
                        "--evidence",str(job/"qualification")], check=True, timeout=330,
                        creationflags=subprocess.CREATE_NO_WINDOW)
    verify(job/"project",expected)
    proof, = (job/"qualification").glob("*/accepted.json")
    require(read(proof)["qualified"] and not read(proof)["overlays"], "Missing full proof")
    save(job/"qualified.json", {"proof":str(proof),"sha256":digest(proof),"delta":digest(job/"delta.json")})

def revision(name):
    require(re.fullmatch(r"r[0-9]{2,3}",name), "Invalid revision")
    return WORK/name

if __name__ == "__main__":
    verbs = {"build":build,"rebuild":rebuild,"qualify":qualify}
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=verbs)
    cli.add_argument("revision")
    args = cli.parse_args()
    verbs[args.action](revision(args.revision))


