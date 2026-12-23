"""Prepare an immutable hash manifest from the owner delta and actual light-run logs."""
from pathlib import Path
import sys,json,hashlib
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[5]
T=ROOT/"临时/翼重制攻坚-20261212/runtime"
def digest(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()
def info(file):
    return {"bytes":file.stat().st_size,"sha256":digest(file)}
def evidence(test_id):
    d=T/"light"/test_id
    if test_id.startswith("chapters/"):
        d=T.parent/"chapters"/"light"/test_id.split("/",1)[1]
    log=(d/"test.log").read_text("utf-8")
    rows=json.loads((d/"inputs.json").read_text("utf8"))
    current={f.relative_to(HERE/"project").as_posix():digest(f) for f in (HERE/"project").rglob("*.gd")}
    side={f.relative_to(T/"sidecars").as_posix():digest(f) for f in (T/"sidecars").rglob("*") if f.is_file()}
    return {"owner_sidecars_changed_since_run":[k for k in side if rows["sidecars"].get(k)!=side[k]],"log":info(d/"test.log"),"input":info(d/"inputs.json"),"packages":rows.get("packages"),"owner_changed_since_run":[k for k in current if rows["project"].get(k)!=current[k]],
            "warnings":log.count("WARNING:"),"errors":log.count("ERROR:"),
            "items":[json.loads(row[7:]) for row in log.splitlines() if row.startswith("RESULT ")],
            "summary":[json.loads(row) for row in log.splitlines() if row.startswith("{") and '"event":"summary"' in row]}
def main():
    tag,*tests=sys.argv[1:]
    assert tag.startswith("r") and tag[1:].isdigit() and tests
    target=T/("manifest-"+tag+".json")
    assert not target.exists(), "do not overwrite historical evidence"
    sources={f.relative_to(HERE).as_posix():info(f) for f in sorted(HERE.rglob("*")) if f.is_file() and f.suffix in (".gd",".py",".md")}
    overlay={f.relative_to(T/"sidecars").as_posix():info(f) for f in sorted((T/"sidecars").rglob("*")) if f.is_file()}
    pins=HERE.parent/"script/project/formal/manuscript_pin.gd"
    index=T.parent/"script/sidecars/formal_data/manuscript-r01/index.json"
    assert digest(index) in pins.read_text("utf8")
    values={"version":tag,"source_index":digest(index),"script_pins":info(pins),
        "source":sources,"sidecars":overlay,"tests":{k:evidence(k) for k in tests},
        "external_code":{str(p.relative_to(HERE.parent)).replace("\\","/"):info(p) for p in [HERE.parent/"perf/project/formal/presentation_catalog.gd",HERE.parent/"perf/project/formal/session_cue_catalog.gd"]},
        "proofs":{k:info(T/k) for k in ["legacy-ot-portrait-check.json","poem-check.json","缺件首轮.tsv","legacy-03b-black.json","route-legacy-raster.json"]}}
    release=T.parent/"release"
    observed=release/"ui-r07c-common/runtime-1280x960"
    assert json.loads((observed/"result.json").read_text("utf8"))["ok"]
    values["release_checks"]={f.relative_to(release).as_posix():info(f) for f in [
        release/"joint-r07c/verified.json",observed/"result.json",observed/"game.log",observed/"executed.gd",*sorted(observed.glob("ot03*.png"))]}
    values["runtime_routes"]=info(T/"routes-r01/routes.json")
    if tag=="r02":
        prior=T/"manifest-r01.json"
        assert digest(prior)=="aa60a51805b1ba4888c67656c2bb83f721b15f95a30af71513ad6424bc66b762"
        first=json.loads(prior.read_text("utf8"))
        assert all(info(T/"frozen-r01"/name)==receipt for name,receipt in first["source"].items())
        assert values["sidecars"]==first["sidecars"]
        assert all(r["warnings"]==0 and r["errors"]==0 and not r["owner_changed_since_run"] and not r["owner_sidecars_changed_since_run"] for r in values["tests"].values())
        values["previous"]={"manifest":info(prior),"source_root":"frozen-r01","unchanged_sidecars":True,
            "superseded_files":[name for name,r in sources.items() if first["source"].get(name)!=r]}
        values["scope"]="Runtime save validation revision. The visual release evidence and routes retain the r01 build identity."
    target.write_text(json.dumps(values,ensure_ascii=False,indent=2)+"\n",encoding="utf-8",newline="\n")
    print(digest(target),"files",len(sources),"gd",sum(k.endswith(".gd") and k.startswith("project/") for k in sources),"sidecars",len(overlay),"sidebytes",sum(x["bytes"] for x in overlay.values()))
if __name__=="__main__":
    main()
