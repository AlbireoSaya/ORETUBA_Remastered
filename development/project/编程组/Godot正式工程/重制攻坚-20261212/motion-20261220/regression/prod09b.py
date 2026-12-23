"""Story smoke for tools03-motion09 only. Offline unless the assigned private-seat operator provides the probe digest."""
import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import re
import sys
from types import SimpleNamespace
import zipfile

import bridge_confirm as dialog13
import prod08 as prev
from regress import I,F,HERE,WORK,ASSET,PACK,exact,read,need,sha
from prod08 import cc,combined,regress,isolate,pair

VERSION="tools03-motion09"
LOAD="load-motion09"
TOOLS=F/"release/tools09b"
RUN=I/"release"
ARCHIVE=RUN/"tools09b.zip"
FIRST,NEXT="prod09cold01","prod09warm01"
SUPPLY={FIRST:"full",NEXT:"full","prod09none01":"missing","prod09bad01":"damaged"}
CHANGED=cc.BRIDGE|{"motion/faces/face.gd","motion/faces/portrait.gdshader"}
BRIDGE="bridge:r13:b6a51a0b403b602d0e8d188a38ff9c7d67f21f75ac5ea69a948b8b50c5c349e4"
WITNESS="4ee52b28cd51337d1752f05d7583cd65db19efae9d460d2b9c9aaaf9318a8444"
CORE="ad48f223dd92b84e751b4260bd5876f8cddbe3962de7555c48e6b4b7bd89c087"
CORE_PINS={
    HERE/"prod08.py":"9fee4570616461813333fc2bdf2ba7064563440c337f000dcad8d1381fc0e204",
    HERE/"bridge_confirm.py":"354aae2644af5c75b437d5118212fd5a242414042f531d75a17c235250e0a4f9",
    HERE/"cold12.py":"ea9313b3042598c06cd772333b0e7fc834410ddfaf45a66fb839ed9cee28961d"}
REQUIRED={"motion09.py","pair09.py","context09.py","lock09.py","calibration09.json","bind09.py","domain09.py"}

def source(supply):
    for file,digest in CORE_PINS.items():
        need(sha(exact(file))==digest,"retained story tests")
    raw,checks=prev.source(supply)
    if supply=="full":
        need(cc.digest(raw)==CORE,"retained live probe")
        # Copy the successful r13 operation only. The timing window is closed by _cold_load before this line.
        key=b'\tif not check(await _cold_load("slot-02","hot"),"same-restore"):return'
        after=key+b'\n\tcheck(await _confirm13_story(),"real-dialog")'
        old,story,frozen,stamp=prev.readback.sealed("coldbridge03","cold")
        actual=exact(old.parent/"host/story_regression.gd",WORK).read_bytes()
        need(stamp==WITNESS and not frozen["incomplete"] and dialog13.dialog(story)
            and cc.digest(actual)==read(old.parent/"run.json")["probe"] and actual.count(after)==1
            and actual.endswith(dialog13.DIALOG.encode("utf8")),"real-dialog provenance")
        need(raw.count(key)==1 and raw.count(b'func _confirm13_story()')==0,"reuse hot operation")
        raw=raw.replace(key,after)+b"\n"+dialog13.DIALOG.encode("utf8")
        need(cc.digest(raw.replace(after,key).removesuffix(b"\n"+dialog13.DIALOG.encode()))==CORE
             and b"save_png(" not in raw,"only one diagnostic addition")
        combined.parse_gd(raw)
        checks["dialog_source"]=stamp
    else:
        need(cc.digest(raw)==prev.ALT,"unchanged sidecar controls")
    checks.update(runner=sha(Path(__file__).resolve()),generated=cc.digest(raw))
    return raw,checks

def signed(value,label):
    need(type(value) is str and re.fullmatch("[a-f0-9]{64}",value),label)
    return value

def load_tools(pin):
    signed(pin,"tools09 SHA256")
    need(sha(exact(ARCHIVE,RUN))==pin,"wrong signed tools")
    with zipfile.ZipFile(ARCHIVE) as z:
        names=z.namelist()
        need(len(names)==len(set(names)) and "manifest.json" in names,"ambiguous tool archive")
        inventory=json.loads(z.read("manifest.json"))
        files=inventory["files"]
        need(REQUIRED<=files.keys(),"incomplete 09 tools")
        tracked={k for k in files if "/" not in k and k.endswith((".py",".json"))}
        for name in sorted(tracked):
            need(Path(name).name==name and name in names,"tool membership")
            leaf=exact(TOOLS/name,TOOLS)
            need(sha(leaf)==files[name]==cc.digest(z.read(name)),name)
    sys.path.insert(0,str(TOOLS))
    import motion09
    for name in tracked:
        if name.endswith(".py") and name[:-3] in sys.modules:
            need(Path(sys.modules[name[:-3]].__file__).resolve()==TOOLS/name,name)
    need(motion09.pair09.CHANGED==CHANGED and len(motion09.pair09.UNCHANGED)==147,"five-file scope")
    return motion09,files["calibration09.json"]

def authorize(tools,plan_pin,verdict_pin):
    signed(plan_pin,"reviewed plan")
    signed(verdict_pin,"preload receipt")
    m,calibration=load_tools(tools)
    where=exact(RUN/LOAD,RUN)
    path=exact(where/"verdict.json",where)
    need(sha(path)==verdict_pin,"preload receipt drift")
    receipt=read(path)
    need(receipt["label"]==VERSION and receipt["ok"] is True,"wrong preload")
    delta=signed(receipt["delta"],"preload manifest")
    pck=signed(receipt["pck"],"preload candidate")
    with m.route04.extension():
        plan=m.legacy.load_plan(VERSION,plan_pin)
        m.authorize(plan,plan_pin)
    need(Path(sys.modules["lock09"].__file__).resolve()==TOOLS/"lock09.py","final calibration lock")
    sys.path.insert(0,str(cc.baseline.VERIFIER.parent))
    import preload_host
    need(Path(preload_host.__file__).resolve()==cc.baseline.VERIFIER and
         sha(exact(cc.baseline.VERIFIER))==prev.PINS[cc.baseline.VERIFIER],"preload verifier")
    proof,_,_,folder=preload_host.identity(VERSION,delta,pck)
    need(folder==exact(RUN/VERSION,RUN) and preload_host.audit(where,proof)==receipt
        and receipt["scripts"]==81 and receipt["prelude"]==10 and proof["markers"] is False,"preload binding")
    doc=read(exact(folder/"delta.json",folder))
    need(doc["format"]=="wingless-motion-candidate/1" and doc["label"]==VERSION==plan["label"]
        and doc["base"]==plan["base"] and doc["guide"]==plan["guide"] and doc["modules"]==plan["modules"]
        and not {"diagnostic","qa_patch","diagnostic_marker","qa_marker_sha256"}.intersection(doc)
        and len(doc["overlay"])==152 and len(doc["modules"])==10 and BRIDGE in doc["modules"]
        and cc.digest(m.f.canonical(doc))==delta,"bounded ordinary release")
    seals={s.split(":")[0]:exact(folder/"seals"/(s.split(":")[0]+".json"),folder).read_bytes() for s in doc["modules"]}
    m.check_seals(doc,seals)
    for name,version in (("bridge","r13"),("actors","r09")):
        approved=exact(F/name/"seals"/(version+".json"),F/name)
        blob=seals[name]
        need(approved.read_bytes()==blob and f"{name}:{version}:{cc.digest(blob)}" in plan["modules"],name+" signed owner")
    candidate,side=regress.candidate(VERSION,pck,"live")
    need(side=={ASSET:cc.baseline.ORIGINAL} and sha(side[ASSET])==cc.baseline.SIDE,"r02 assets")
    need(sha(exact(cc.MOTION/PACK))==cc.CONFIG.sha and sha(exact(cc.MOTION/"delta.json"))==cc.CONFIG.delta,"06 reference")
    raw=candidate.read_bytes()
    with m.route04.extension():
        official=m.legacy.proof(plan,doc,raw,plan_pin)
    approval=exact(RUN/"tools03"/(VERSION+".qualification.json"),RUN)
    need(approval.read_bytes()==m.f.canonical(official) and official["plan_sha256"]==plan_pin
        and official["delta_sha256"]==delta and official["pck"]==pck and official["diagnostic"] is False
        and official["ordered"]==m.RULE["fast"],"complete plan and qualification")
    members=m.m.pk.parse(raw)
    original=m.m.pk.parse((cc.MOTION/PACK).read_bytes())
    need(members.keys()==original.keys() and {k for k in members if members[k]!=original[k]}==CHANGED,
         "exact bridge and actor delta")
    return dict(label=VERSION,tools=tools,calibration=calibration,plan=plan_pin,qualified=sha(approval),
                delta=delta,pck=pck,preload=LOAD,verdict=verdict_pin,modules=doc["modules"],
                sidecar=cc.baseline.SIDE,changed=sorted(CHANGED))

@contextmanager
def cohort():
    # Select 09 labels only for these calls. Keep the 08 on-disk runner and all completed receipts immutable.
    frozen=prev.FIRST,prev.NEXT
    prev.FIRST,prev.NEXT=FIRST,NEXT
    try:
        with prev.cohort():yield
    finally:
        prev.FIRST,prev.NEXT=frozen

def assess(job,r,checks):
    with cohort():
        result=prev.assess(job,r,checks)
    timeline=r["real_confirm"]
    anchor=next(v for v in r["ticks"] if v["op"]=="hot" and v["label"]=="before-card")
    nxt=next(v for v in r["ticks"] if v["op"]=="pause" and v["label"]=="begin")
    result["observations"]["real_dialog"]=dialog13.dialog(r)
    result["observations"]["standalone_confirmation"]=(
        anchor["time"]<=timeline[0]["ts"]<=timeline[-1]["ts"]<=nxt["time"])
    result["actual_dialog"]=timeline
    result["incomplete"]=[k for k,v in result["observations"].items() if v is not True]
    return result

def main():
    ap=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    ap.add_argument("label",choices=list(SUPPLY))
    for key in ("tools","plan","verdict"):ap.add_argument(key,nargs="?")
    ap.add_argument("--warm",metavar="FIRST_COMPLETE_SHA256")
    ap.add_argument("--scheduled",metavar="PROBE_SHA256")
    args=ap.parse_args()
    supply=SUPPLY[args.label]
    live=supply=="full"
    raw,checks=source(supply)
    print("probe",checks["generated"],"script",checks["runner"])
    if not args.tools:
        need(not any((args.scheduled,args.warm,args.plan,args.verdict)),"all approvals required")
        return
    need((args.label==NEXT)==bool(args.warm),"warm requires first completion")
    checks["warm"]=args.warm
    checks["production"]=authorize(args.tools,args.plan,args.verdict)
    if args.warm:
        with cohort():
            d,_=pair.previous(args.warm,checks)
        need(not read(d/"verified.json")["summary"]["incomplete"],"first process needs complete observations")
    print("approved",args.label,VERSION,LOAD,checks["production"]["pck"])
    if not args.scheduled:return
    need(checks["generated"]==args.scheduled,"probe pin")
    cfg=SimpleNamespace(label=args.label,version=VERSION,sha=checks["production"]["pck"],
                        mode="live" if live else "missing",scheduled=True)
    if live:
        with cohort():
            job,r=isolate.launch(cfg,"cold",raw,checks,lambda j,e:prev.seed(j,e,checks),timeout=180)
        summary=assess(job,r,checks)
    else:
        job,r=isolate.launch(cfg,"candidate",raw,checks,lambda j,e:cc.baseline.seed(supply,j,e),timeout=120)
        summary=cc.baseline.inspect(job,r,supply)
        need(summary["asset"]==(prev.BAD if supply=="damaged" else None),"physical sidecar")
    isolate.close(job,summary)
    print("incomplete",summary.get("incomplete",[]))
    need(not summary.get("incomplete"),"incomplete evidence")

if __name__=="__main__":main()
