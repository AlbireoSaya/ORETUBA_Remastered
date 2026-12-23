"""Apply only the E5 gallery and reading note scripts to the reviewed HF2 package."""
import argparse, re, subprocess, sys, tempfile
from pathlib import Path
from prepare_hf3 import (HERE, D4, BASE, PARENT, WORK, STAGE, PIN, PLAN, PCK, CONFIG, require,
                         save, digest, verify, stream_copy, baseline, read, pack, sha)
from hf2 import (pins, write_pack, project_files, write, scripts as d4_scripts, PERF, heavy, ENTRIES, TOOLS as PRIOR_TOOLS)

OVERLAY = HERE.parent/"project"
TOOLS = [HERE/"prepare_hf3.py", HERE/"hf3.py", HERE/"check_ui.py", *PRIOR_TOOLS]
from prepare import walk

NOTE = "formal/ui/h12_reading_note.gd"
DROPPED = {"95c24c6c2765c5ebc8dc831a2321dfa7583bd2bc559fc10b5065d30e089c654e",
           "ee254d2f49cfdc14aa4533b3056ddf2af89e23c95ddba1030bffcb126f65867c"}
REQUIRED = {"formal/gallery_catalog.gd","formal/player.gd","formal/ui/title_panel.gd",
            "formal/ui/h12_story_sheet.gd","formal/ui/h12_reader.gd",NOTE}
HELPER = "formal/ot_recall_completion.gd"
GATE = {"formal/session.gd", HELPER}
R05 = REQUIRED | GATE | {"formal/ui/player_ui.gd"}
R05_PCK = "39662d5eaec4d3343c185273ef264efadf9292bea4d60ad8011ff6eef90ae44e"
R05_DELTA = "7d7f6007b2209cae838996968fbb09d77912c3eae23e9b35f7d26b7c5c4bb789"
NEW_UI = {"gallery/gallery.gd","gallery/viewer.gd","formal/ui/interface_audio.gd","formal/ui/audio_sheet.gd",
          "flowchart/flow_ui.gd","formal/ui/ending/paper.gd"}
APPROVED_PATHS = R05 | NEW_UI
R07_PCK = "ef24da0a6325fb26579554f133bb7e6a9624362953aa7222cafd255c10b9489b"
R07_DELTA = "bcbee90827cf876a88e51be2ce5fc8564492d2d98c878a5625ac6ccae168790b"
TITLE = "formal/ui/title_panel.gd"

def scripts(root):
    names={n for n,_ in walk(root)}
    require(names == APPROVED_PATHS, "Unexpected E5 inventory "+str(names ^ APPROVED_PATHS))
    require(digest(WORK/"r05/delta.json")==R05_DELTA, "E5 r05 manifest drift")
    delta={n:(root/n).read_bytes() for n in sorted(names)}
    require(digest(WORK/"r07/delta.json")==R07_DELTA,"E5 r07 manifest drift")
    previous=read(WORK/"r07/delta.json")["after"]
    require({n for n,b in delta.items() if sha(b)!=previous[n]}=={TITLE},"Wrong r07 title-only revision")
    early=read(WORK/"r05/delta.json")["after"]
    require(all(sha(delta[n])==early[n] for n in R05-{TITLE}),
            "Previously approved E5 r05 script changed")
    for n,b in delta.items():
        require(b and b"hud_feather.gd" not in b and b"\x00" not in b, "Unexpected script "+n)
        b.decode("utf-8")
    require(sha(delta[NOTE]) not in DROPPED and not re.search(rb"(?m)^class_name\b",delta[NOTE]),
            "Withdrawn note or unresolved class name")
    return delta

def inputs(source):
    parent=baseline()
    delta=scripts(source)
    added=set(delta)-parent.keys()
    require(added==({NOTE,HELPER} if HELPER in delta else {NOTE}),"Wrong added scripts")
    require(all(not re.search(rb"(?m)^class_name\b",delta[n]) for n in added),"New global script registration")
    require(all(parent.get(n)!=b for n,b in delta.items()), "Redundant E5 delta")
    return parent,delta

def check(job, parent, delta):
    stamp=digest(job/PCK)
    data=pack.recipe()[4].bundle(job/PCK,stamp)
    require(data=={**parent,**delta} and len(data)==853+int(HELPER in delta),"Unapproved content in PCK")
    changed=sorted(n for n in data if data[n]!=parent.get(n))
    require(set(changed)==set(delta) and "dialogue/hud_feather.gd" not in data
            and data["dialogue/dialogue_controls.gd"]==parent["dialogue/dialogue_controls.gd"],
            "E5 scope drift")
    older=pack.recipe()[4].bundle(WORK/"r05"/PCK,R05_PCK)
    require(data.keys()==older.keys() and {n for n,b in data.items() if b!=older[n]}==(NEW_UI|{TITLE}),
            "Unexpected changes since r05")
    prev=pack.recipe()[4].bundle(WORK/"r07"/PCK,R07_PCK)
    require(data.keys()==prev.keys() and {n for n,b in data.items() if b!=prev[n]}=={TITLE},
            "Unexpected changes since r07")
    return {"pck":stamp,"base":PIN,"plan":PLAN,"items":len(data),"added":sorted(data.keys()-parent.keys()),
            "r05":R05_PCK,"since_r05":sorted(NEW_UI|{TITLE}),"r07":R07_PCK,"since_r07":[TITLE],
            "entries":{n:sha(data[n]) for n in ENTRIES},"changed":changed,
            "before":{n:sha(parent[n]) for n in changed if n in parent},"after":{n:sha(data[n]) for n in changed},
            "tools":{p.name:digest(p) for p in TOOLS}}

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
    require(all(row["expected"] == row["actual"] for row in proof.values()) and proof == pins(PARENT/"project"),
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
    report,_=checked(job)
    # Reconstruct from the reviewed C3 pack and frozen D4 + E5 layers.
    from prepare_hf2 import PARENT as c3, PIN as c3_pin
    parent=pack.recipe()[4].bundle(c3/PCK,c3_pin)
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        path=Path(tmp)/PCK
        # Offsets preserve the order of assets already present in the template.
        # Re-create the intermediate directory so the D4 addition precedes E5 additions.
        middle=Path(tmp)/"HF2.pck"
        d4={**parent, **d4_scripts(PARENT/"frozen")}
        write_pack(c3/PCK,d4,middle)
        require(digest(middle)==PIN,"HF2 reconstruction drift")
        write_pack(middle,{**d4, **scripts(job/"frozen")},path)
        require(digest(path)==report["pck"],"Rebuild mismatch")
        save(job/"rebuild.json", {"delta":digest(job/"delta.json"),"pck":report["pck"],"bytes":path.stat().st_size})
    print(report["pck"])

def qualify(job):
    require(read(WORK/"staged.json")["source"] == PLAN, "Missing HF3 stage")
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
