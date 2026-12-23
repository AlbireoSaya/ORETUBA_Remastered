"""Tiny, in-memory policy probes. Does not form, sign, write or install a candidate."""
import io,sys,zipfile
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import motion06 as gate
from context06 import (f,a,require,PREV_RULE,RULE,PAIR_SHA,PROOF_SHA,PREV_SHA,HOST,STAGE,
                       EXTRA,EYES,EXACT,ADAPTER,BRIDGE,CUSTOM,actors05,images,stage_sites)
import selftest05

FIXTURE="231d55b3085379c0d680ad9bdf80dde1a30b1460f32b26ee6cab43d904accce5"


def run():
    checks=selftest05.run()
    require(f.sha(f.canonical(checks))=="8a8bb91f1a519e90e32958d5910e72a0873a206eabc27417769ffe19fac8e777","05 regression")
    negative={}
    def deny(name,call,reason):
        try:
            call()
        except ValueError as e:
            require(name not in negative and str(e).startswith(reason),"unexpected rejection "+name+": "+str(e))
            negative[name]=str(e)
            return
        raise ValueError("unexpected acceptance "+name)
    with zipfile.ZipFile(io.BytesIO(f.pinned(f.RUNS/"tools05/source05.zip",selftest05.SAMPLE))) as z:
        parts={k:z.read(k) for k in (STAGE,BRIDGE,actors05.AYA,ADAPTER,"formal/player.gd")}
        base={HOST:z.read("base/"+HOST)}
    with zipfile.ZipFile(io.BytesIO(f.pinned(f.RUNS/"tools06/inputs06.zip",FIXTURE))) as z:
        require(set(z.namelist())=={HOST}|EXTRA,"wrong 05c samples")
        parts.update({k:z.read(k) for k in z.namelist()})
    require(all(f.sha(v)==RULE["fixed"][k] for k,v in parts.items()),"reference sample")
    stage_sites(parts,base)
    actors05.direct_calls(parts,RULE["functions"])
    for n in (602,628,2269,2322):
        rows=parts[HOST].splitlines(keepends=True)
        rows[n-1]=rows[n-1].replace(b"_catalog is Catalog",b"true")
        deny("preflight"+str(n),lambda:stage_sites(parts|{HOST:b"".join(rows)},base),"unexpected preflight binding")
    for name in sorted(EXTRA):
        deny("cache "+name,lambda:stage_sites(parts|{name:b"old"},base),"measured 05c member drift")
    # Only shape checks use these artificial placeholder strings. No synthetic seal is created.
    def names(mods):
        return sorted(mods.values())
    candidate=RULE["modules"]|{"actors":"actors:r07:"+"7"*64}
    gate.modules(names(candidate))
    for owner,old in [("bridge",PREV_RULE["modules"]["bridge"]),
                      ("performance",PREV_RULE["modules"]["performance"]),
                      ("events","events:r03:"+"c"*64),("resources","resources:r01:"+"9"*64)]:
        deny("wrong "+owner,lambda:gate.modules(names(candidate|{owner:old})),"unreviewed module")
    deny("old pair",lambda:gate.modules(names(candidate|{k:PREV_RULE["modules"][k] for k in ("bridge","performance")})),"unreviewed module")
    deny("actor still r06",lambda:gate.modules(names(candidate|{"actors":PREV_RULE["modules"]["actors"]})),"full revised actor seal")
    deny("sync overlay",lambda:gate.modules(names(candidate)+["events-sync:r01:"+"8"*64]),"ten sorted")
    rows={k:{"owner":owner,"sha256":RULE["fixed"].get(k,PREV_RULE["fixed"].get(k))}
          for k,owner in RULE["owners"].items()}
    deny("empty actor revision",lambda:gate.roster(rows),"stale eye inputs")
    for k in sorted(EYES):
        gate.roster(rows|{k:{"owner":"actors","sha256":"9"*64}})
        rows[k]={"owner":"actors","sha256":"9"*64}
    gate.roster(rows)
    for key in [STAGE,BRIDGE,HOST,ADAPTER,CUSTOM,"motion/faces/lids.json","motion/faces/eyes.gdshaderinc",
                "motion/faces/companion.gd","motion/resources/index.json",*sorted(EXTRA)]:
        deny("immutable "+key,lambda:gate.roster(rows|{key:rows[key]|{"sha256":"0"*64}}),"unapproved static input")
    for k in ["formal/session.gd","motion/faces/other.json","__diagnostic__/not_for_release.json"]:
        deny("added "+k,lambda:gate.roster(rows|{k:{"owner":"actors"}}),"foreign owner or name")
    deny("missing custom",lambda:gate.roster({k:v for k,v in rows.items() if k!=CUSTOM}),"foreign owner or name")
    current=RULE["sidecars"][images.SIDE]
    old={"bytes":79992215,"sha256":"3a9cf73482dd035925eefa1fb6504c29e032d9e210d6709dc141e5a263b1f493",
         "source":"临时/Wingless-FullMotion-20261219/formal/resources/WinglessMotion.assets"}
    def wrong_sidecars(sides):
        # Verify rejection before any blob is read; the dictionary is deliberately empty per owner.
        gate.check_seals({"overlay":rows,"sidecars":sides},dict.fromkeys(f.MODULES,b""))
    for k in sorted(old):
        deny("old companion "+k,lambda:wrong_sidecars({images.SIDE:current|{k:old[k]}}),"unapproved sidecar")
    deny("whole old sidecar",lambda:wrong_sidecars({images.SIDE:old}),"unapproved sidecar")
    deny("no sidecar",lambda:wrong_sidecars({}),"unapproved sidecar")
    deny("extra sidecar",lambda:wrong_sidecars({images.SIDE:current,"other":old}),"unapproved sidecar")
    return {"previous":PREV_SHA,"pair":PAIR_SHA,"measured":PROOF_SHA,"fixture":FIXTURE,
            "retained_tests":[len(checks["passed"]),len(checks["rejected"])],
            "pinned":len(RULE["fixed"]),"eye_scope":sorted(EYES),"rejected":negative,
            "signed_plan":False,"candidate_built":False}


if __name__=="__main__":
    print(f.canonical(run()).decode("utf8"),end="")
