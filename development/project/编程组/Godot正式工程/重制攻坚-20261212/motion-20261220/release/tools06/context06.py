"""Exact paired production signatures on the unchanged v05 audit stack."""
from pathlib import Path
import copy,hashlib,json,re,sys,zipfile
sys.dont_write_bytecode=True
HERE06=Path(__file__).resolve().parent
PREV=HERE06.parent/"tools05"
ROOT06=next(p for p in HERE06.parents if (p/"Galgame.md").is_file())
ARCHIVE=ROOT06/"临时/Wingless-FullMotion-20261219/formal/release/tools05.zip"
PREV_SHA="7df8aa7c740ff46d0850ac73bfd8a242c4609702afb48a9fbcb4c43881e16001"
if not __debug__ or ROOT06.drive.upper()!="X:" or hashlib.sha256(ARCHIVE.read_bytes()).hexdigest()!=PREV_SHA:
    raise SystemExit("tools05 or runtime drift")
with zipfile.ZipFile(ARCHIVE) as z:
    for key,v in json.loads(z.read("manifest.json"))["files"].items():
        if "/" not in key and hashlib.sha256((PREV/key).read_bytes()).hexdigest()!=v:
            raise SystemExit("previous source drift: "+key)
sys.path.insert(0,str(PREV))
from context05 import (f,require,m,a,route04,legacy,policy,images,RULE as PREV_RULE,
                       ADAPTER,STAGE,HOST,BRIDGE,CUSTOM)
import motion05 as old
import actors05
import events05
require(all(Path(mod.__file__).resolve().parent==PREV for mod in
            (old,actors05,events05,sys.modules["context05"])),"wrong tools05 imports")
PAIR_SHA="f188996b701d20ce5c8b533ca9fc2e4e0c468000a59df7ed3be18d863579dcc9"
PROOF_SHA="a51376b51296e7fb3b3445b1e112c67534d069e8ebef60e295a3f9b6d905f5ac"
PAIR=json.loads(f.pinned(HERE06/"pair06.json",PAIR_SHA))
PROOF=json.loads(f.pinned(f.I/"performance/roll05c-sign01.json",PROOF_SHA))
EXACT={
 "performance":"performance:roll05c:d7aaa49ee04ac350100730a4cceff6e71a83f2d1db52e4a07a16764ed4bbe010",
 "bridge":"bridge:r10:010ef0accb91832baacba05ab0732a4f11cfa5cafb0a6ed7a62c433f56e8afc7",
 "events":"events:r04:33e5a01594552c8d57dc750adb9f549b99ee045dc002372e7482433d60217041"}
EXTRA={"formal/presentation_catalog.gd","formal/unified_picture_store.gd"}
EYES={"motion/faces/"+n for n in ("face.gd","portrait.gdshader","joins.json")}
def new_scope():
    rule=copy.deepcopy(PREV_RULE)
    require(PROOF["prior_mix07"]==rule["modules"]["performance"].split(":")[2]
            and PROOF["sidecar"]==rule["sidecars"][images.SIDE]["sha256"] and
            set(PROOF["changed_exactly"])==EXTRA|{HOST},"changed measured pair")
    targets=rule["owners"]|{k:"performance" for k in EXTRA}|{CUSTOM:"events"}
    for name,spec in EXACT.items():
        obj=PAIR[name]
        tag,pin=a.signature(spec)[1:]
        require(obj["module"]==name and obj["version"]==tag and f.sha(f.canonical(obj))==pin and
                obj["files"].keys()=={k for k,v in targets.items() if v==name},"wrong complete release seal")
        if name in ("bridge","performance"):
            require(PROOF[name]==obj and PROOF[name+"_sha256"]==pin,"05c receipt drift")
        rule["modules"][name]=spec
        for key,item in obj["files"].items():
            if key in rule["fixed"] and key!=HOST:
                require(item["sha256"]==rule["fixed"][key],"unexpected old member drift")
            rule["fixed"][key]=item["sha256"]
    rule["owners"]=targets
    del rule["modules"]["actors"]
    for k in EYES:
        del rule["fixed"][k]
    require(len(targets)==152 and len(rule["fixed"])==149 and
            set(targets)-rule["fixed"].keys()==EYES,"unexpected mutable scope")
    return rule
RULE=new_scope()


def stage_sites(parts,base):
    # Reverse the four exact measured call rewrites in a verification buffer only.
    # The sole source of the host in the PCK remains the full bridge:r10 seal.
    raw=parts[HOST].splitlines(keepends=True)
    for n,expr in [(602,b"_opening_program"),(628,b"_inherited_program"),(2269,b"program"),(2322,b"program")]:
        old_args,new_args=((b"marker.scene,pin,flags,_catalog",b"marker.scene,pin,flags") if n<1000
                          else (b"line.scene, route.pin, flags, _catalog",b"line.scene,route.pin,flags"))
        prior=expr+b".preflight_inherited("+old_args+b")"
        amended=b"(_catalog.preflight_inherited("+expr+b", "+new_args+b") if _catalog is Catalog else "+prior+b")"
        require(raw[n-1].count(amended)==1,"unexpected preflight binding "+str(n))
        raw[n-1]=raw[n-1].replace(amended,prior)
    require(f.sha(parts[HOST])==RULE["fixed"][HOST] and
            all(f.sha(parts[k])==RULE["fixed"][k] for k in EXTRA),"measured 05c member drift")
    actors05.sites(parts|{HOST:b"".join(raw)},base)
