"""Check both trial boundaries and the narrow stock-preserving release gate. No PCK assembly."""
import sys,json
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from context07 import (f,a,require,DOC06,A07,EXACT,BRFILES,PLAYER,HOST,BRIDGE,ADAPTER,SHADER,STAGE,
                       read_parent,policy,route04,legacy,old,actors05,events05,RULE06)
import cold07 as trial
import motion07 as release
import pair07
from context07 import m,STORE
def recorded(tag,pin,keys):
    body=m.pk.parse(f.pinned(STORE/tag/f.PACK,pin,shared=True))
    return {k:body[k] for k in keys}

CASE="coldbridge01"
INPUT="F/bridge/staging/r11/project"
SHADER_CASE="coldshader01"
SINGLE="I/actors/cold01/project"


def evaluate():
    denied={}
    def reject(tag,method,reason):
        try:
            method()
        except ValueError as exc:
            require(reason in str(exc) and tag not in denied,"wrong rejection "+tag+": "+str(exc))
            denied[tag]=str(exc)
            return
        raise ValueError("accepted "+tag)
    prior=read_parent()[1]
    base={HOST:(f.BASE/"project"/HOST).read_bytes()}
    patch=recorded(CASE,"bd65d38cc5acd6d74cc9b6c8be68f9a3952b29b8b55bc9c661dd715d683a8644",BRFILES)
    eye=recorded(SHADER_CASE,"9b639b153e729afec1d1b8aea9754d8096def5961b49a3c13acf889032243cbc",{SHADER})
    req=trial.request(CASE,INPUT,patch)
    require(f.sha(f.canonical(req))=="23bd640362137ad3fa719e16f4d7903e67c913190863a756f20d8d4d059fcb50","wrong bridge experiment")
    actor=trial.request(SHADER_CASE,SINGLE,eye)
    require(f.sha(f.canonical(actor))=="1114a2e86988d0001eba0286e4546b6aadbc2efd6bd625ba2701925e4e876b94",
            "wrong single actor experiment")
    parts={k:prior[k] for k in DOC06["overlay"]}|patch
    changed=pair07.conditions(parts,base)
    rows=DOC06["overlay"]|{k:{**DOC06["overlay"][k],"sha256":f.sha(b),"bytes":len(b)} for k,b in patch.items()}
    pair07.roster(rows)
    require(events05.event_checks(parts)==12,"wrong event version")
    # The following module token is only a tag fixture, never a complete seal or a plan.
    specs=sorted([*pair07.FIXED.values(),"bridge:r11:"+"0"*64])
    release.modules(specs)
    reject("prior module list",lambda:release.modules(DOC06["modules"]),"revised bridge seal")
    for k in pair07.FIXED:
        transformed=sorted([s if not s.startswith(k+":") else k+":r01:"+"2"*64 for s in specs])
        reject("changed "+k,lambda:release.modules(transformed),"unreviewed module")
    reject("extra diagnostic",lambda:release.modules(specs+["events-sync:r01:"+"1"*64]),"ten sorted")
    reject("foreign label",lambda:trial.request(CASE,"F/bridge/project",patch),"isolated bridge")
    reject("wrong shader root",lambda:trial.request(SHADER_CASE,"F/actors/project",eye),"isolated actor")
    reject("combined cold tests",lambda:trial.request(CASE,INPUT,patch|eye),"wrong keys")
    reject("diagnostic marker",lambda:trial.request(SHADER_CASE,SINGLE,eye|{"__diagnostic__/x":b"x"}),"wrong keys")
    reject("empty change",lambda:trial.request(SHADER_CASE,SINGLE,{SHADER:prior[SHADER]}),"unchanged")
    for k in sorted(BRFILES):
        reject("partial "+k,lambda:trial.request(CASE,INPUT,{n:b for n,b in patch.items() if k!=n}),"wrong keys")
        reject("old "+k,lambda:pair07.roster(rows|{k:DOC06["overlay"][k]}),"three bridge-owned")
    for k in [SHADER,ADAPTER,"formal/unified_picture_store.gd","formal/presentation_catalog.gd","motion/resources/index.json"]:
        reject("extra change "+k,lambda:pair07.roster(rows|{k:rows[k]|{"sha256":"0"*64}}),"outside the bridge")
    reject("wrong domain",lambda:pair07.roster(rows|{"extra.gd":{}}),"member set")
    for n in (602,628,1207,1222,2269,2322):
        operand=prior[HOST].splitlines()[n-1]
        wrong=parts|{HOST:parts[HOST].replace(operand,b"pass",1)}
        reject("moved guard "+str(n),lambda:pair07.boundary(wrong,base,prior),"lost 05c or explicit OT")
    for name in sorted(pair07.STABLE):
        raw=parts[BRIDGE].replace(b"func "+name.encode()+b"(",b"func other_"+name.encode()+b"(",1)
        reject("stock change "+name,lambda:pair07.boundary(parts|{BRIDGE:raw},base,prior),"changed stock")
    reject("altered slot guard",lambda:pair07.voice_sites(parts|{PLAYER:parts[PLAYER].replace(
        b"from_slot and not protected_save",b"from_slot or not protected_save")},prior,changed),"non-replay")
    reject("extra state",lambda:pair07.voice_sites(parts|{BRIDGE:parts[BRIDGE]+b"\nvar alternate := 1\n"},prior,changed),"unexpected declaration")
    reject("noise in signed player",lambda:policy.guard_member("bridge",PLAYER,parts[PLAYER]+b"\nvar _qa_count = 1"),"diagnostic injection")
    side_stub={"overlay":rows,"sidecars":{}}
    reject("dropped companion",lambda:release.check_seals(side_stub,dict.fromkeys(f.MODULES,b"")),"unapproved sidecar")
    return {"tested":changed,"rejected":denied,"candidate_made":False,"reference_only":DOC06["pck"],
            "trial_request":f.sha(f.canonical(req)),"individual":f.sha(f.canonical(actor))}


if __name__=="__main__":
    print(f.canonical(evaluate()).decode("utf8"),end="")
