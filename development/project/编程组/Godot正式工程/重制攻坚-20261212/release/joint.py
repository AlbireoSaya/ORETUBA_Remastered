"""Exploratory integration only. Freeze active overlays before opening the build seat."""
from pathlib import Path
import sys,shutil,re,argparse,json,os
from common import STAGE,require,save,digest,heavy,pack,LIVE,W
from prepare import receipt
from light import external,changes,OWNERS
import build

def snapshot(job,skip_gallery=False):
    proj,side=changes(OWNERS)
    manifest=build.source_hashes(OWNERS)
    if skip_gallery:
        manifest["excluded"]=[n for n in proj if n.startswith("gallery/") or n=="formal/ui/gallery.gd"]
        for n in manifest["excluded"]:
            del proj[n]
            del manifest["project"][n]
    for key,items in (("project",proj),("sidecars",side)):
        for n,path in items.items():
            out=job/"frozen"/key/n
            out.parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(path,out)
            require(digest(out)==manifest[key][n],f"Input changed while copying {n}")
    save(job/"inputs.json",manifest)
    ownership={}
    for name in OWNERS:
        source,external_files=changes([name])
        report={"drift":[]}
        for group,items in (("project",source),("sidecars",external_files)):
            report[group]=sorted(k for k in items if k in manifest[group])
            report["drift"].extend(k for k in report[group] if digest(items[k])!=manifest[group][k])
        require(not report["drift"],f"{name} changed while freezing")
        ownership[name]=report
    save(job/"owner-paths.json",ownership)
    print("Fixed",len(proj),len(side),digest(job/"inputs.json"),flush=True)

def frozen(job,manifest):
    def files(packages):
        require(packages==manifest["packages"],"Different manifest")
        return tuple({n:job/"frozen"/key/n for n in manifest[key]} for key in ("project","sidecars"))
    return files

def host(job,manifest):
    report=json.loads((job/"verified.json").read_bytes())
    require(report["inputs"]==digest(job/"inputs.json") and digest(job/"Wingless.pck")==report["sha256"],"Wrong job")
    base=job/"test-host"
    base.mkdir()
    for n,h in {**receipt()["windows_binaries"],"Wingless.pck":report["sha256"]}.items():
        src=(job if n=="Wingless.pck" else LIVE)/n
        shutil.copyfile(src,base/n)
        require(digest(base/n)==h,"Host copy drift")
    external(base,frozen(job,manifest)(manifest["packages"])[1])
    print("Testing host",base,flush=True)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("revision")
    parser.add_argument("--skip-gallery",action="store_true")
    parser.add_argument("--snapshot-only",action="store_true")
    parser.add_argument("--resume",action="store_true")
    parser.add_argument("--seal",action="store_true")
    parser.add_argument("--host-only",action="store_true")
    parser.add_argument("--without-host",action="store_true")
    a=parser.parse_args()
    require(re.fullmatch("joint-[a-z0-9-]+",a.revision),"Invalid revision")
    job=STAGE/a.revision
    if not a.resume and not a.host_only and not a.seal:
        job.mkdir()
        snapshot(job,a.skip_gallery)
    if a.snapshot_only:
        return
    manifest=json.loads((job/"inputs.json").read_bytes())
    if not a.host_only:
        build.changes=frozen(job,manifest)
        original=build.source_hashes
        def checked(names):
            report=original(names)
            require(set(report["sources"])==set(manifest["sources"]),"Missing sidecar source")
            require(all(Path(n).is_relative_to(job/"frozen/sidecars") for n in report["sources"].values()),"Unfrozen sidecar")
            report["sources"]=manifest["sources"]
            if "excluded" in manifest:
                report["excluded"]=manifest["excluded"]
            return report
        build.source_hashes=checked
        if a.seal:
            require(manifest==checked(manifest["packages"]),"Actual frozen source drift")
            res=build.inspect(job/"project",job/"Wingless.pck",manifest)
            res["inputs"]=digest(job/"inputs.json")
            res["metadata"]=digest(job/"generated.json")
            save(job/"verified.json",res)
        else:
            with heavy():
                build.compile_project(job,manifest)
    if not a.without_host:
        host(job,manifest)
if __name__=="__main__":
    main()

