"""Pinned source reconstruction and Windows release helpers. Run with python -B -X utf8."""
from pathlib import Path
from contextlib import contextmanager
from hashlib import sha256
import json, os, shutil, sys, runpy, time

HERE=Path(__file__).resolve().parent
W=HERE.parent
G=W.parent
ROOT=G.parents[3]
T=ROOT/"临时/翼重制攻坚-20261212"
STAGE=T/"release"
LIVE=ROOT/"成品/我们没有翅膀_Godot试玩"
BASE=T/"baseline/project"
TEN=ROOT/"临时/十项改进-20261210/整合"
PATCH=ROOT/"临时/信长之野望称谓修订-20261211/patch-r02"
PIN="c43a1b3f013a681dfee0cd06ff8f7c23fac6f093a1315aaca421bb31a77096be"
PROFILE="Wingless/Candidate-20261212"
sys.path.insert(0,str(TEN))
from export_candidate import pack, SOURCE
digest=pack.digest

def save(path, data):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(data,f,ensure_ascii=False,sort_keys=True,indent=2)
        f.write("\n")

def require(ok, message):
    if not ok:
        raise RuntimeError(message)

@contextmanager
def heavy():
    gate=runpy.run_path(str(pack.recipe()[3]))["heavy_slot"]
    start=time.monotonic()
    while time.monotonic()-start<900:
        with gate() as yes:
            if yes:
                yield
                return
        time.sleep(3)
    raise TimeoutError("Shared Windows seat busy")

def build_base():
    config,builder,_,_,reader=pack.recipe()
    data=reader.bundle(LIVE/"Wingless.pck", PIN)
    layers=[SOURCE,TEN/"overlay-age-playback-r02/project",PATCH/"project"]
    planned={}
    for layer in layers:
        planned.update(pack.overlay_files(layer,builder))
    raw={n:b for n,b in data.items() if Path(n).suffix in pack.TEXT_FILES and n in planned}
    mismatch=[n for n,b in raw.items() if planned[n].read_bytes()!=b]
    require(not mismatch and len(raw)>=495, f"Baseline mismatch {mismatch} {len(raw)}")
    require(all(n in raw for n,f in planned.items() if f.suffix==".gd"), "Missing script")
    files={n:digest(f) for n,f in planned.items()}
    if not BASE.exists():
        tmp=BASE.with_name("_staging")
        tmp.mkdir(parents=True)
        for name,source in planned.items():
            dest=tmp/name
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(source,dest)
        require(all(digest(tmp/n)==h for n,h in files.items()),"Copy error")
        tmp.rename(BASE)
    require(files=={n:digest(p) for n,p in pack.overlay_files(BASE,builder).items()},"Base mutated")
    receipt={"sha256":PIN, "project":files, "packed":{n:sha256(b).hexdigest() for n,b in data.items()},
        "input_layers":[str(x) for x in layers], "matched_text":sorted(raw),
        "non_source_text":sorted(n for n in data if Path(n).suffix in pack.TEXT_FILES and n not in raw)}
    dest=BASE.parent/"baseline.json"
    if dest.exists():
        require(json.loads(dest.read_bytes())==receipt,"Base receipt mismatch")
    else:
        save(dest,receipt)
    print(len(files),len(data),len(raw),receipt["non_source_text"][:5],digest(dest))
if __name__=="__main__":
    build_base()
