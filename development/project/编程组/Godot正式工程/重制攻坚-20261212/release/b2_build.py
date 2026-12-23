"""B2 integration. Freeze all producers, then compile and inspect the result.
Use b2_install.py only after the integration build has been released for delivery.
"""
import argparse, json, re, shutil, subprocess, sys
from pathlib import Path
from common import W, HERE, BASE, STAGE, pack, digest, require, save, heavy, PROFILE
from prepare import TARGET as RC01
import light, build, joint, assets
from b2_light import changes, B2

OUTPUT = B2/"release"
NEW = Path("E:/Wingless-20261212-RC02")
PROFILE2 = PROFILE+"-RC02"
PREVIOUS = STAGE/"joint-rc01"
A1 = "1a1ee48b40a4359ff8ab9ca1a0beace95237731236c8438392850b8c855481b7"
PIN1 = "0bdc96d1ec1cc731e1c3321a25fb5467477dc4420244033062a142b9d1816938"
OWNERS = [*light.OWNERS, "audio"]
SCRIPT = "formal/personal_progress_import.gd"
INDEX = "formal_data/manuscript-r01/index.json"
def read(path):
    return json.loads(path.read_bytes())

def job_for(key):
    require(re.fullmatch(r"[a-z0-9-]+", key) and key not in ("light", "tests"),"Bad revision")
    return OUTPUT/key

def previous(name):
    delivery = pack.pinned_json(PREVIOUS/"delivery.json", A1)
    return pack.pinned_json(PREVIOUS/name,delivery["evidence"][name])

def rewrite(text,a,b):
    require(text.count(a)==1,"Unexpected source anchor "+a)
    return text.replace(a,b)

def profile_files(job,proj):
    # These are the only two package-dependent settings in A1.
    require(digest(proj[SCRIPT])=="bd5f7b48b3938c7c23d24aae89c92700df19a91bdc209b93db140f3b5b339eef"
            and digest(proj["project.godot"])=="8b8b5d4dd3ec13826bb09bfbb23125f1be6aa2f5d557737516af6e614aceb520",
            "Review new settings/importer before applying B2")
    for key in ("project.godot", SCRIPT):
        path = job/"profile"/key
        path.parent.mkdir(exist_ok=True,parents=True)
        s = rewrite(proj[key].read_text("utf-8"), PROFILE, PROFILE2)
        if key == SCRIPT:
            s = rewrite(s, 'const IMPORT_OPTION :=', 'const RC01_OPTION := "--import-rc01-progress"\nconst RC01_DIRECTORY := "Candidate-20261212"\nconst IMPORT_OPTION :=')
            s = rewrite(s, 'if IMPORT_OPTION not in OS.get_cmdline_user_args():',
                'var args := OS.get_cmdline_user_args()\n\tif (IMPORT_OPTION in args) == (RC01_OPTION in args):')
            s = rewrite(s, 'for name: String in LEGACY_DIRECTORIES:',
                'var origins := [RC01_DIRECTORY] if RC01_OPTION in OS.get_cmdline_user_args() else LEGACY_DIRECTORIES\n\tfor name: String in origins:')
            # A retry may seal an already published receipt. Never stage files
            # from any origin except the set selected above.
            require(s.count(' not in LEGACY_DIRECTORIES')==2,"Unexpected receipt guard")
            s=s.replace(' not in LEGACY_DIRECTORIES', ' not in (LEGACY_DIRECTORIES + [RC01_DIRECTORY])')
        with path.open("x",encoding="utf-8",newline="\n") as f:
            f.write(s)
        proj[key]=path

def snapshot(job):
    before=previous("inputs.json")
    require(digest(RC01/"Wingless.pck")==PIN1,"Wrong RC01")
    job.mkdir(parents=True)
    parts=changes(OWNERS)
    diff={}
    for group, data in zip(["project","sidecars"],parts):
        require(before[group].keys() <= data.keys(),f"Missing A1 {group}: {before[group].keys()-data.keys()}")
        diff[group]={n:digest(f) for n,f in data.items() if before[group].get(n)!=digest(f)}
    require(digest(parts[1][INDEX])=="69f0603ae3d045b3ddcd9b6f0faad9a3dc446175ac94570cf19d4caf53fae080"
            and digest(parts[0]["formal/manuscript_pin.gd"])=="cdffb03e0483ea74cdd7821ef79045dcd371a1c9e1102143a5f13160d478027c",
            "Missing B2 manuscript and pin")
    require({k for k in diff["sidecars"] if k.startswith("formal_data/manuscript-r01/")}==
            {INDEX, INDEX.replace("index","readings"), INDEX.replace("index","scenes/ot/s01_01a")},"Unexpected new script data")
    save(job/"delta.json",{"rc01":PIN1,"parent_receipt":A1,"producer_delta":diff,"profile_inputs":{k:digest(parts[0][k]) for k in ("project.godot",SCRIPT)}})
    profile_files(job,parts[0])
    def selected(names):
        if list(names)==OWNERS:
            return parts
        p,s=changes(names)
        for k in ("project.godot", SCRIPT):
            if k in p:
                p[k]=parts[0][k]
        return p,s
    joint.OWNERS=OWNERS
    joint.changes=build.changes=selected
    joint.snapshot(job)
    manifest=read(job/"inputs.json")
    require(all(manifest[group][n]==h for group,table in diff.items() for n,h in table.items()),"Source changed during freeze")

def compile_snapshot(job):
    manifest=read(job/"inputs.json")
    require(manifest["packages"]==OWNERS,"Bad scope")
    build.changes=joint.frozen(job,manifest)
    build.PROFILE=PROFILE2
    initial=build.source_hashes
    def checked(names):
        report=initial(names)
        require(all(Path(n).is_relative_to(job/"frozen/sidecars") for n in report["sources"].values()),"Unfrozen data")
        report["sources"]=manifest["sources"]
        return report
    build.source_hashes=checked
    require(checked(OWNERS)==manifest,"Input hashes changed")
    with heavy():
        build.compile_project(job,manifest)
    assets.audit(job)
    base=pack.pinned_json(BASE.parent/"baseline.json",build.BASE_RECEIPT)["project"]
    source={**{k:v for k,v in base.items() if not k.startswith(".godot/")},**manifest["project"],**read(job/"generated.json")}
    require(all(digest(job/"project"/k)==h for k,h in source.items()),"Source drift")
    save(job/"actual-sources.json",source)
    a=previous("verified.json")["packed"]
    b=read(job/"verified.json")["packed"]
    save(job/"pck-delta.json",{k:b.get(k) for k in a.keys()|b.keys() if a.get(k)!=b.get(k)})
    print("PCK delta",len(read(job/"pck-delta.json")),"frozen sources",len(source))

def host(job):
    joint.host(job,read(job/"inputs.json"))

def qualify(job,game):
    with heavy():
        subprocess.run([sys.executable,"-B","-X","utf8",str(W/"perf/qualify.py"),"--project",str(job/"project"),
                        "--data",str(game/"formal_data"),"--evidence",str(job/"qualification")],
                       creationflags=subprocess.CREATE_NO_WINDOW,timeout=360,check=True)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("revision")
    parser.add_argument("action",choices=["trial","snapshot","export","host","qualify"])
    a=parser.parse_args()
    job=job_for(a.revision)
    if a.action in ("trial","snapshot"):
        snapshot(job)
    if a.action in ("trial","export"):
        compile_snapshot(job)
    if a.action in ("trial","host"):
        host(job)
    if a.action=="qualify":
        qualify(job,job/"test-host")
if __name__=="__main__":
    main()
