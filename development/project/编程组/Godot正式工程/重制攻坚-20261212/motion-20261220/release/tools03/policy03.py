"""Local revision 03 policy. Reuse the fixed revision 02 reader, seal and native packer."""
import hashlib
import json
import re
import sys
import zipfile
from contextlib import contextmanager
from pathlib import Path

if not __debug__:
    raise SystemExit("Do not use Python -O")
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
LEGACY = HERE.parent
ROOT = next(p for p in LEGACY.parents if (p/"Galgame.md").is_file())
if ROOT.drive.upper() != "X:":
    raise SystemExit("X: workspace only")
SNAPSHOT = ROOT/"临时/Wingless-FullMotion-20261219/formal/release/tools02.zip"
SNAPSHOT_PIN = "499a03556172357184a06f3b6653300fc97336c7a1e2a1c889f9e78d81e776bd"
if hashlib.sha256(SNAPSHOT.read_bytes()).hexdigest() != SNAPSHOT_PIN:
    raise SystemExit("tools02 snapshot drift")
with zipfile.ZipFile(SNAPSHOT) as z:
    for k,pin in json.loads(z.read("manifest.json"))["files"].items():
        if k.endswith(".py") and hashlib.sha256((LEGACY/k).read_bytes()).hexdigest() != pin:
            raise SystemExit("tools02 source drift: "+k)
sys.path.insert(0,str(LEGACY))
import foundation as f
import assembly as a
import motion_pack as m
from foundation import require

for mod in (f,a,m):
    require(Path(mod.__file__).resolve().parent == LEGACY,"wrong import")
OUT = f.RUNS/"tools03"
PARENTS = {
    "02":"02_next", "03":"_03", "03fill":"_03_fill", "buru01":"_r03",
    "buru234":"_buru234_paper", "p01":"_p01", "p020304":"_chapters_wide",
    "p04trans69":"_trans69","p04zoom":"_zoom","staff":"_staff",
}
CANDIDATES = {"candidate_stage_"+k+".gd":"prelude_stage"+v+".gd" for k,v in PARENTS.items()}
EXPERIMENTS = ("system/hub.gd","formal/main_opening_preparation.gd","formal/ot_approx_transition_adapter.gd")
ORIGINAL = {k:list(v) for k,v in f.OWNERS.items()}
OWNERS = {k:list(v) for k,v in ORIGINAL.items()}
OWNERS["actors"] = [k for k in ORIGINAL["actors"] if k not in CANDIDATES.values()]
OWNERS["actors"] += [*CANDIDATES,"formal/chapter01_visual.gd"]
OWNERS["performance"] += list(EXPERIMENTS)
AUTHORITY = {path:name for name,keys in OWNERS.items() for path in keys}
require(len(AUTHORITY)==sum(map(len,OWNERS.values()))==32,"duplicate owner")
require(AUTHORITY.keys() <= f.index().keys() and not AUTHORITY.keys() & set(CANDIDATES.values()),"not in F0")
require("formal/ot_approx_program.gd" not in AUTHORITY,"pinned fast path")


@contextmanager
def candidate_scope():
    """Change only the private process owner map for the duration of a candidate command."""
    previous=f.OWNERS
    require(previous==ORIGINAL,"unexpected owner table")
    f.OWNERS={name:list(paths) for name,paths in OWNERS.items()}
    try:
        yield
    finally:
        f.OWNERS=previous


BAD_PATH = re.compile(r"(?i)(?:^|[./_-])(?:diagnostic(?:s)?|qa|diag|autotest|autoload|harness|demo|probe|test(?:s)?|instrument(?:ation)?|smoke|fixture|metrics|debug|trace)(?=$|[./_-]|\d)")
BAD_CODE = re.compile(rb"(?i)(?:__diagnostic__/|\bSTARTUP[0-9]+\b|\bqa_\w*|not_for_release\.json|\b_qa_\w*|\bStreamDiag\b|streaming_diagnostic_only|_startup_diag|_profiler_begin|_metrics_inject|_qa_meter|\bWinglessProbe\b)")


def guard_member(name,key,data):
    f.relative(key)
    require(not BAD_PATH.search(key), "diagnostic name: "+key)
    if Path(key).suffix in f.TEXT:
        require(not BAD_CODE.search(data), "diagnostic injection: "+key)
    if key in CANDIDATES:
        require(name=="actors",key)
        baseline=f.index()[key]["sha256"]
        orig=f.pinned(f.BASE/"project"/key,baseline)
        require(data.startswith(orig) and data[len(orig):].strip(), "Prelude subclass must append: "+key)
        declaration = re.findall(rb'(?m)^[ \t]*extends[ \t]+"([^"]+)"[ \t]*\r?$',data)
        require(declaration == [("res://"+CANDIDATES[key]).encode()], "wrong Prelude parent: "+key)
    require(key not in CANDIDATES.values(),"pinned Prelude parent: "+key)


def validate_seal(obj):
    name=obj["module"]
    base=f.index()
    for k,row in obj["files"].items():
        data=f.member(name,k,base)
        require(row["sha256"]==f.sha(data) and row["bytes"]==len(data),"input drift: "+k)
        guard_member(name,k,data)


def seal_command(args):
    name,tag=args.module,f.version(args.label)
    if args.action=="seal":
        def listed(names):
            for leaf in names:
                path=f.plain(f.F/name/f.relative(leaf))
                yield from (s for s in path.read_text(encoding="utf-8-sig").splitlines() if s.strip())
        obj=f.create(name,tag,args.file+list(listed(args.list)),args.sidecar+list(listed(args.sidecars)))
        validate_seal(obj)
        f.emit(f.subdirectory(f.F/name,"seals")/(tag+".json"),f.canonical(obj))
    obj,pin=f.verify(name,tag,getattr(args,"sha256",None))
    validate_seal(obj)
    print(f"{name}:{tag}:{pin}")
