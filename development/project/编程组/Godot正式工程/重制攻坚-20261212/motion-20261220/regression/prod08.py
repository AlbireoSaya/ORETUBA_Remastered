"""Pinned production 08 only, no QA packs. Two live profiles and two independent sidecar controls."""
import argparse
import re
import os
import sys
from pathlib import Path
from types import SimpleNamespace
from contextlib import contextmanager
import regress,combined,isolate,readback,cold_case as cc,cold07_pair as pair
from regress import F,I,HERE,WORK,PACK,ASSET,USER,DATA,exact,need,read,copy,sha

VERSION="tools03-motion08"
LOAD="load-motion08"
FIRST="prod08cold01"
NEXT="prod08warm01"
SUPPLY={FIRST:"full",NEXT:"full","prod08none01":"missing","prod08bad01":"damaged"}
TOOLS=F/"release/tools08"
CHANGED=cc.BRIDGE|{"motion/faces/face.gd"}
PROBE=HERE/"cheek08.gdpart"
HISTORY=WORK/"handoff08/handoff"
SLOT=HISTORY/"roaming"/USER/"formal-saves-cleared/slot-16.a.save"
SLOT_SHA="1abfdb00f09a635902415590cfb7f29ed6f205baced2576e3730ce1b1e8d0923"
RECORD=I.parent/"speech/eyes_audit/scope-cheek77/measurement.jsonl"
PLAN=DATA/"执行稿/r07/scenes/OT-db3fe1cec99f3d80f625.json"
REQUESTS=DATA/"image-library/scenes/OT-67fb92f7f1eb81befae3b965.json"
PINS={
    HERE/"cold07_pair.py":"08183121a19d4ee7b72da773d1ac8770f59344be5207fddd7e59a5f47606612f",
    HERE/"cold_case.py":"5b4a39be09106ca7258a6c105cdab3ec35e331cfec0340f6b2faddb04578af75",
    HERE/"story_cutover.py":"063fcd0b614aabbcf407d8806ea3280d77515bc2a97d161d5b2784ee41357a12",
    TOOLS/"motion08.py":"22f3469694ba8e239e29dcab1c1b33ee0cf5194d8ce221f653670dfb2011d46c",
    TOOLS/"pair08.py":"ded328ff6f2a646ca3b2605e79362ea0c68b179eee10a125a2e3c8394b8932c1",
    TOOLS/"context08.py":"06d617536a2e29748c5f5570b40809ff3b3ba69fe8d3e0c2cb4bc2aa1662137f",
    cc.baseline.VERIFIER:"f0b807ac1ece6dfc00ec25a8d65fc122e444f8cc9f2cb95fb3703f8462fa5a89",
    PROBE:"6ade6a6a975f59edd293f7b43c34ddb9a599f4c500447326f89dd927bf7c6abb",
    HISTORY/"reverse.json":"7e41754ad140e26edffef5fe00fb202596b88fe19c5737c1a370080002dec9bb",
    SLOT:SLOT_SHA,
    PLAN:"76a889461af61d9814bd8d195dc5dfbcb86bb8394731dfd67e473e88d62fabdf",
    REQUESTS:"27a5c65184a6a816c8d244b5b3be99d222aec19b66dd7ad5362043e4addd521e",
    RECORD:"c39c7d4ae7c7a4d389f589f7cf59647732c15291899c6c8fd9de29efad30fbab",
}
CONTROLS={
    "missing":("storynone01","75a6bf954c8bd1d02d4387ad1961607d4a4fed5514f58499acdca8576a6a4825"),
    "damaged":("storybad01","31014ecf7e86cd6c0b253b3703ab7af0fc86194418c28ba688df81f187c49cd6")}
BAD="a13f0ef66249c2c1e0d9463db477b4031ffb8634ca0bbeed896a897820ac1c85"
BASE="af95cb1a73f688ff3f7042d25d4a30338208c2a2dc056734c6b36c2768248a3c"
ALT="834870424e6b08e9051d66534f31eb7a71c45c8efd1f4909e0bd4ec5ba1490ed"

def anchor():
    original=read(HISTORY/"reverse.json")["saved"]["settled"]
    need(original["restored"] and original["written"] and original["valid"] and not original["active"]
        and original["slot"]=="slot-16" and original["where"]==["OT","s02_13b.sob","line-83"]
        and cc.baseline.independent(SLOT),"approved ordinary save only")
    steps=read(PLAN)["steps"][32:138]
    ids=[s["id"] for s in steps if s["kind"]=="line"]
    need(ids[0]=="line-83" and ids[-2:]==["line-297","line-301"] and
         all(s["kind"] in {"line","action"} for s in steps),"in-scene path")
    picks={s["request"]["use_id"]:s["request"] for s in read(REQUESTS)["selections"]}
    for pos,site,uid,name in [(135,13280,26263,"hiy03"),(137,13616,26265,"hiy03g")]:
        req=picks[uid]
        need(req["scene"]=="s02_13b.sob" and req["source"]=="OT" and req["site"]==site and
             req["asset_key"]=="OT:CHR.LPK/"+name+".elg" and site<read(PLAN)["steps"][pos]["origin"]["site"]["source_address"],"face request")
    return ids

def source(supply):
    for p,pin in PINS.items():need(sha(exact(p))==pin,p)
    core=isolate.configure()
    if supply=="full":
        ids=anchor()
        base=pair.source()
        need(cc.digest(base)==BASE,"established live selectors")
        trigger=b'\tif not pin.is_empty():await _cold_tail(pin)'
        need(base.count(trigger)==1,"after timed exit")
        raw=base.replace(trigger,trigger+b'\n\tif OS.get_environment("STORY_HIY_POST")=="1":await _hiy_finish()')
        raw+=b"\n"+PROBE.read_bytes()
        need(raw.count(b"get_image()") == base.count(b"get_image()")+1 and b"save_png(" not in raw,"no emitted images")
        combined.parse_gd(raw)
        core["appendix"]={"script":PINS[PROBE],"donor":SLOT_SHA,"route":PINS[PLAN],"requests":PINS[REQUESTS],
                          "reference":PINS[RECORD],"lines":len(ids)}
    else:
        raw,core=cc.baseline.source(supply)
        label,digest=CONTROLS[supply]
        d,r,old,seal=readback.sealed(label,"candidate")
        need(seal==digest and read(d.parent/"run.json")["probe"]==cc.digest(raw)==ALT and
             cc.baseline.inspect(d,r,supply)==old and cc.baseline.altered_digest()==BAD,"06 static control")
        core["control"]=digest
    core.update(generated=cc.digest(raw),runner=sha(Path(__file__).resolve()),fixture=cc.baseline.SLOT,supply=supply)
    return raw,core

def authorize(a):
    for key in ("sha","delta","verdict","bridge","actors"):
        need(re.fullmatch("[a-f0-9]{64}",getattr(a,key) or ""),key)
    sys.path.insert(0,str(TOOLS))
    import motion08
    sys.path.insert(0,str(cc.baseline.VERIFIER.parent))
    import preload_host
    need(Path(motion08.__file__).resolve()==TOOLS/"motion08.py"
        and Path(motion08.pair08.__file__).resolve()==TOOLS/"pair08.py"
        and Path(preload_host.__file__).resolve()==cc.baseline.VERIFIER,"wrong verifier")
    ev,_,_,folder=preload_host.identity(VERSION,a.delta,a.sha)
    where=exact(I/"release"/LOAD,I/"release")
    verdict=preload_host.audit(where,ev)
    need(sha(exact(where/"verdict.json",where))==a.verdict and read(where/"verdict.json")==verdict and verdict["ok"]
        and verdict["scripts"]==81 and verdict["prelude"]==10 and ev["markers"] is False,"template preload")
    meta=read(folder/"delta.json")
    need(meta["format"]=="wingless-motion-candidate/1" and "diagnostic" not in meta and "qa_patch" not in meta
        and len(meta["overlay"])==152 and "bridge:r13:"+a.bridge in meta["modules"]
        and "actors:r08:"+a.actors in meta["modules"],"ordinary production 08 only")
    seals={s.split(":")[0]:exact(folder/"seals"/(s.split(":")[0]+".json"),folder).read_bytes() for s in meta["modules"]}
    motion08.check_seals(meta,seals)
    path,side=regress.candidate(VERSION,a.sha,"live")
    need(side=={ASSET:cc.baseline.ORIGINAL} and sha(side[ASSET])==cc.baseline.SIDE,"same r02 assets")
    need(sha(exact(cc.MOTION/PACK))==cc.CONFIG.sha and sha(exact(cc.MOTION/"delta.json"))==cc.CONFIG.delta,"parent")
    pk=motion08.m.pk
    parts=pk.parse(path.read_bytes())
    old=pk.parse((cc.MOTION/PACK).read_bytes())
    need(parts.keys()==old.keys() and {key for key in old if parts[key]!=old[key]}==CHANGED,"three bridge files and face")
    for key,row in meta["overlay"].items():
        need(len(parts[key])==row["bytes"] and cc.digest(parts[key])==row["sha256"],key)
    return dict(label=VERSION,delta=a.delta,pck=a.sha,preload=LOAD,verdict=a.verdict,
                sidecar=cc.baseline.SIDE,modules=meta["modules"],changed=sorted(CHANGED))

@contextmanager
def cohort():
    # The previous safeguard binds both PIDs and all content to one first completion.
    # Resolve it only against the current pair of profiles.
    before=pair.FIRST
    pair.FIRST=FIRST
    try:yield
    finally:pair.FIRST=before

def seed(job,env,checks):
    pair.seed(job,env,checks)
    # Identical unopened QA donor outside user:// for both processes. It can only be copied
    # into the warm process's disposable profile once the timed sequence has returned home.
    hostfile=job.parent/"host/hiy-qa16.bin"
    copy(SLOT,hostfile,SLOT_SHA)
    target=exact(job/"roaming"/USER/"formal-saves-cleared",job)/SLOT.name
    need(not os.path.lexists(target) and cc.baseline.independent(hostfile) and not SLOT.samefile(hostfile),"fresh donor")
    env["STORY_HIY_POST"]="1" if checks["warm"] else "0"
    env["STORY_HIY_TARGET"]=target.as_posix()

UPPER="portrait:hiy03"
SECOND="portrait:hiy03g"

def check_appendix(job,r):
    saved=job/"roaming"/USER/"formal-saves-cleared"/SLOT.name
    source=job.parent/"host/hiy-qa16.bin"
    need(sha(SLOT)==sha(source)==SLOT_SHA and cc.baseline.independent(source) and not SLOT.samefile(source),"independent donor")
    if job.parent.name==FIRST:
        need(not os.path.lexists(saved) and "cheek" not in r,"no positive control before warm run")
        return {}
    need(job.parent.name==NEXT and cc.baseline.independent(saved) and sha(saved)==SLOT_SHA
         and not saved.samefile(SLOT) and not saved.samefile(source),"unmodified restored save")
    confirm=r["cheek"]
    prior=job/"before-cheek.json"
    need(sha(prior)==confirm["prior"] and r["checks"]["cheek-home"] and r["checks"]["cheek-readings"],"warm postcondition")
    early=read(prior)
    need(not early["errors"] and all(early[k]==r[k] for k in ("cards","ticks","loaded","timeline","snap","boot","pause_good","fast"))
        and early["cards"][-1]["tag"]=="home" and early["checks"]["home"],"timed data unchanged")
    ids=anchor()
    trace=confirm["steps"]
    controls={"actual-line-path":confirm["slot"]==["OT","s02_13b.sob","line-83"] and trace==ids,
              "two-poses":len(confirm["readings"])==2}
    for item,info in zip(confirm["readings"],[
        ("line-297",UPPER,"portrait:hiy03a",[492.18,245.50,490.33,258.56]),
        ("line-301",SECOND,"portrait:hiy04a",[492.18,245.50,489.33,261.56])]):
        step,portrait,donor,expected=info
        name=portrait.split(":")[-1]
        controls[name+"/source"]=(item["goal"]==step and item["target"]==item["last"]==portrait and item["donor"]==donor
            and item["asset"].lower()=="ot:chr.lpk/"+name+".elg" and len(item["xy"])==4
            and all(abs(x-y)<.025 for x,y in zip(item["xy"],expected)) and item["seen"]>=2)
        for phase in ("open","closed"):
            point=item["samples"][phase]
            peak,count,n=point["above"]
            low,remaining,m=point["below"]
            controls[name+"/"+phase]=(n==m==25 and peak<224 and count==0 and low>=224 and remaining>0 and
                 (point["eye"]<=.001 if phase=="open" else point["eye"]>.85))
    return controls

def continuity(job,r):
    user=job/"roaming"/USER
    folder=exact(user/"formal-saves-cleared",job)
    original=folder/cc.baseline.DONOR.name
    own=folder/"slot-31.a.save"
    left,right=(next(v for v in r["cards"] if v["tag"]==tag) for tag in ("page-1","page-2"))
    return {
        "manual-slots":not os.path.lexists(user/"formal-saves") and sha(original)==sha(cc.baseline.DONOR)==cc.baseline.SLOT
             and cc.baseline.independent(own) and all(cc.baseline.independent(p) for p in folder.glob("*.save")),
        "page-voice":left["position"]==right["position"]==["OT","s01_01a.sob","line-17"]
             and left["body"]==right["body"] and left["cursor"]<right["cursor"] and left["voice"]["playing"]
             and right["voice"]["playing"] and all(left["voice"][k]==right["voice"][k] for k in ("stream","start"))
             and right["voice"]["seconds"]>=left["voice"]["seconds"],
        "formal-voice":all(c["voice"]["bus"]=="FormalVoice" and c["voice"]["playing"] and not c["voice"]["paused"] and
             abs(c["voice"]["duration"]-6.2)<.03 for c in r["cards"] if c["tag"]=="spoken"),
        "original-stage":all(set(c["on_canvas"])==set(c["order"]) and all(layer["mesh"] and layer["visible"]
            and layer["size"] and layer["raw"]<.001 and layer["gain"]>0 for layer in c["on_canvas"].values())
             for c in r["cards"] if c["tag"] in ("anchor","spoken","readback","hot")),
    }

def assess(job,r,checks):
    with cohort():
        ret=pair.inspect(job,r,checks)
    ret["observations"].update(continuity(job,r))
    ret["observations"].update(check_appendix(job,r))
    ret["incomplete"]=[k for k,v in ret["observations"].items() if v is not True]
    ret["manual"]=sha(job/"roaming"/USER/"formal-saves-cleared/slot-31.a.save")
    if checks["warm"]:ret["cheek"]=r["cheek"]
    return ret

def main():
    p=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    p.add_argument("label",choices=list(SUPPLY))
    for k in ("delta","sha","verdict","bridge","actors"):p.add_argument(k,nargs="?")
    p.add_argument("--warm",metavar="FIRST_COMPLETE_SHA256")
    p.add_argument("--scheduled",metavar="PROBE_SHA256")
    a=p.parse_args()
    supply=SUPPLY[a.label]
    raw,checks=source(supply)
    checks["warm"]=a.warm
    print("probe",checks["generated"],"script",checks["runner"])
    if not a.delta:
        need(not a.scheduled and not a.warm,"no candidate")
        return
    need((a.label==NEXT)==bool(a.warm),"strict warm mode")
    checks["production"]=authorize(a)
    if a.warm:
        with cohort():
            d,_=pair.previous(a.warm,checks)
            need(not read(d/"verified.json")["summary"]["incomplete"],"first process complete")
    print("approved",a.label,VERSION,LOAD,a.sha)
    if not a.scheduled:return
    need(checks["generated"]==a.scheduled,"probe signature")
    live=supply=="full"
    cfg=SimpleNamespace(label=a.label,version=VERSION,sha=a.sha,mode="live" if live else "missing",scheduled=True)
    if live:
        with cohort():
            job,r=isolate.launch(cfg,"cold",raw,checks,lambda j,e:seed(j,e,checks),timeout=180)
        summary=assess(job,r,checks)
    else:
        job,r=isolate.launch(cfg,"candidate",raw,checks,lambda j,e:cc.baseline.seed(supply,j,e),timeout=120)
        summary=cc.baseline.inspect(job,r,supply)
        need(summary["asset"]==(BAD if supply=="damaged" else None),"physical sidecar")
    isolate.close(job,summary)
    print("incomplete",summary.get("incomplete",[]))
    need(not summary.get("incomplete"),"review incomplete observations")

if __name__=="__main__":main()
