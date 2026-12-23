"""Full, absent or separate same-length invalid header sidecar. Requires authorized candidate and template preload."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys

import combined
import isolate
import regress
import speaking
from regress import ASSET,PACK,I,F,HERE,WORK,USER,sha,read,need,exact,copy

PART=HERE/"story_cutover.gdpart"
CASE="candidate"
OLD=WORK/"talk07/talk"
DONOR=OLD/"roaming"/USER/"formal-saves-cleared/slot-02.a.save"
SLOT="9a22632c1dd15f4f53250cc760609e5c305d0fd98766b88418fcb54a6e4bc9b0"
BAN="683051b6851d9bb9710ee52c3b844821477f4c0f8b6bdb497772a20ee05f363a"
SIDE="be9773230dd7cf4c7793a2a893de18d3e3d90daccc5f090e9bb1c73673c24e57"
ORIGINAL=I/"resources/r02"/ASSET
TOOLS=F/"release/tools06"
VERIFIER=F/"release/diagnostic/preload_host.py"
H=F/"voice/visible"
FROZEN={
    HERE/"combined.py":"712e476bc0df1a2bda8c8215b09faf52bff8a9488a7eecfab889e827d2d4b1fe",
    HERE/"isolate.py":"a341a65b869fec2ca3d7fc3e2f7517521b841ac1b8f164250369f8493661ea44",
    HERE/"speaking.py":"8c08a7fd81adc02a3d2a8a21f05160ef2dae810cd8ec3337c6a06865f73b6182",
    PART:"93b9a065cc3268bd8e221d3c9c4a99d780f6f4bcffa9de37f12eaa87e68ebd4d",
    VERIFIER:"f0b807ac1ece6dfc00ec25a8d65fc122e444f8cc9f2cb95fb3703f8462fa5a89",
    H/"hiy_window.py":"8cb444e2da17b7219ef92521629f28f2f0d92377289a087ee16d70a955e4d42b",
    H/"hiy_window.gdpart":"ec0ed33b4f201f244ea32f16591c1fe69f516b9621cb5d6b112f94de959bca46",
    TOOLS/"context06.py":"8951fdeb722323b2a13f6ab095d95d0c253ad5eae9f0990c950b80ab970040da",
    OLD/"ban.json":"c7a98655b9d0aa9ea87154169e8dcd6810133c58884acb5dfa7ad914ba13c176",
    OLD.parent/"complete.json":"6365e423b92b388656ee1d85a6ce13c09dea8685be8da67d8dc670f6eb6deba9",
    DONOR:SLOT,ORIGINAL:SIDE,
}
sys.path.insert(0,str(H))
import hiy_window


def source(supply):
    checks=isolate.configure()
    for k,val in FROZEN.items():
        need(sha(exact(k))==val,k)
    checks.update(supply=supply,fixture=SLOT,route=speaking.inputs("ban"),
                  scripts_final={q.name:sha(exact(q)) for q in
                    [Path(__file__).resolve(),PART,HERE/"combined.py",HERE/"isolate.py",HERE/"speaking.py"]})
    tail='\tvar extra:=OS.get_environment("STORY_ACTORS_QA")'
    hook='\tif scenario=="candidate" and data.errors.is_empty():\n\t\tcheck(await _storage_tail(),"store-failure-protection")\n'
    # hiy_window inserts directly after home-not-reached, before the isolated storage fixture.
    substitutions=[(tail,hook+tail)] if supply=="full" else []
    raw=isolate.merged(PART,CASE,"final_story",substitutions)
    if supply=="full":
        raw=hiy_window.attach(raw,case=CASE)
        checks["hiy_window"]=hiy_window.inputs(raw)
    need(raw.count(b"save_png(")==int(supply=="full"),"unauthorized capture")
    combined.parse_gd(raw)
    checks["generated"]=hashlib.sha256(raw).hexdigest()
    return raw,checks


def candidate(opts):
    for pin in [opts.delta,opts.sha,opts.verdict,opts.actors]:
        need(re.fullmatch("[0-9a-f]{64}",pin),"full approved SHA required")
    need(regress.leaf(opts.preload).startswith("load-"),"preload id")
    sys.path.insert(0,str(TOOLS))
    import context06
    sys.path.insert(0,str(VERIFIER.parent))
    import preload_host
    need(Path(preload_host.__file__).resolve()==VERIFIER and
         Path(context06.__file__).resolve()==TOOLS/"context06.py","verifier selection")
    proof,_,_,folder=preload_host.identity(regress.leaf(opts.version),opts.delta,opts.sha)
    where=exact(I/"release"/opts.preload,I/"release")
    checked=preload_host.audit(where,proof)
    need(sha(exact(where/"verdict.json",where))==opts.verdict and read(where/"verdict.json")==checked
         and checked["ok"] and checked["scripts"]==81 and checked["prelude"]==10
         and proof["markers"] is False,"template preload identity")
    delta=read(folder/"delta.json")
    need(delta["format"]=="wingless-motion-candidate/1" and not delta.get("diagnostic")
         and len(delta["modules"])==10 and len(delta["overlay"])==152,"production composition")
    actor=next((s for s in delta["modules"] if s.startswith("actors:")),"")
    need(re.fullmatch(r"actors:r([0-9]+):"+opts.actors,actor) and int(actor.split(":")[1][1:])>=7
         and set(delta["modules"])==set(context06.RULE["modules"].values())|{actor},"module seals")
    need(all(delta["overlay"][key]["sha256"]==pin for key,pin in context06.RULE["fixed"].items()),
         "unchanged signed members")
    _,sides=regress.candidate(opts.version,opts.sha,"live")
    need(sides=={ASSET:ORIGINAL} and ORIGINAL.stat().st_size==80541297,"sidecar")
    return dict(delta=opts.delta,pck=opts.sha,verdict=opts.verdict,preload=opts.preload,
                modules=delta["modules"],sidecar=SIDE)


def independent(p):
    return exact(p,WORK).stat().st_nlink==1 and not p.is_symlink()


def altered_digest(dest=None):
    h=hashlib.sha256()
    need(sha(exact(ORIGINAL))==SIDE,"source")
    with ORIGINAL.open("rb") as f:
        header=f.read(9)
        need(header[:8]==b"WMOTION1","header")
        head=header[:8]+bytes([header[8]^1])
        h.update(head)
        if dest is not None:dest.write(head)
        for part in iter(lambda:f.read(1048576),b""):
            h.update(part)
            if dest is not None:dest.write(part)
    return h.hexdigest()


def seed(supply,job,env):
    saves=exact(job/"roaming"/USER/"formal-saves-cleared",job)
    need(not list(saves.iterdir()),"only an empty fresh domain")
    copy(DONOR,saves/DONOR.name,SLOT)
    need(independent(saves/DONOR.name) and not DONOR.samefile(saves/DONOR.name),"independent save")
    host=exact(job.parent/"host",WORK)
    sample=host/ASSET
    if supply=="full":
        need(sha(exact(sample,host))==SIDE,"complete")
    else:
        need(not os.path.lexists(sample),"empty sidecar path required")
        if supply=="damaged":
            # Never open the existing asset in write mode. Build a different file in one exclusive pass.
            with sample.open("xb") as stream:
                need(os.fstat(stream.fileno()).st_nlink==1 and independent(sample)
                     and not ORIGINAL.samefile(sample),"physical separation")
                pin=altered_digest(stream)
            need(pin!=SIDE and sha(sample)==pin and sample.stat().st_size==80541297 and independent(sample)
                 and sha(ORIGINAL)==SIDE,"separate malformed index")


def timings(r):
    out=[]
    for item in r["timeline"]:
        start=item["start"]
        need(item["draws"] and item["end"]>=start,"draw trace")
        stamps=[]
        for t,frame,kind,key in item["states"]:
            if kind!="line":continue
            after=next((draw for draw in item["draws"] if draw[0]>=t and draw[2]==key),None)
            stamps.append([key,frame,after[0]-t if after else None])
        page=next((d[0]-start for d in item["draws"] if d[3]!=item["draws"][0][3]),None)
        out.append(dict(op=item["op"],first_post_draw_us=item["draws"][0][0]-start,cursor_change_post_draw_us=page,
                        accepted_us=item.get("accepted",start)-start if "accepted" in item else None,
                        line_state_to_draw_us=stamps,frames=len(item["draws"])))
    return out


def inspect(job,r,supply):
    user=exact(job/"roaming"/USER,job)
    saves=exact(user/"formal-saves-cleared",user)
    need(not (user/"formal-saves").exists() and sha(DONOR)==SLOT and sha(ORIGINAL)==SIDE,"unexpected domain")
    need(all(independent(s) for s in saves.rglob("*") if s.is_file()),"shared slot")
    f=saves/"slot-31.a.save"
    need(sha(saves/DONOR.name)==SLOT and independent(f),"seed or new slot")
    active=supply=="full"
    host=job.parent/"host"/ASSET
    need((sha(host)==SIDE if active else (independent(host) and sha(host)==altered_digest()
           if supply=="damaged" else not os.path.lexists(host))),"runtime asset identity")
    need(r["initialized_asset"]==active,"asset availability")
    prior={c["tag"]:c for c in read(OLD/"ban.json")["cards"]}
    cards={c["tag"]:c for c in r["cards"]}
    fields=["position","body","layers","background","order"]
    comparison={}
    for tag in ("anchor","spoken","readback"):
        card=cards[tag]
        control=prior["high-settled" if tag=="spoken" else "anchor"]
        need(all(card[k]==control[k] for k in fields),("stage or text",tag))
        canv=card["on_canvas"]
        need(set(canv)==set(card["order"]) and all(row["visible"] and row["gain"]>0 and row["size"]
             for row in canv.values()),("invisible",tag))
        if active:
            need(card["active_mesh"]==card["live_nodes"]==len(canv)
                 and all(row["mesh"] and row["raw"]<.001 for row in canv.values()),("live",tag))
        else:
            need(not card["live_nodes"] and not card["active_mesh"] and
                 all(not row["mesh"] and row["raw"]>.99 for row in canv.values()),("static",tag))
        comparison[tag]={k:card[k] for k in fields}
    sound=cards["spoken"]
    voice=sound["voice"]
    need(voice["playing"] and not voice["paused"] and voice["bus"]=="FormalVoice" and
         abs(voice["duration"]-6.2)<.03 and sound["audio_keys"]["voice"].endswith(BAN+".ogg"),"voice")
    report=dict(supply=supply,manual=sha(f),voice=BAN,cast=comparison,frames=timings(r),asset=sha(host) if host.exists() else None)
    if active:
        l,m=cards["page-1"],cards["page-2"]
        need(l["position"]==m["position"]==["OT","s01_01a.sob","line-17"] and l["body"]==m["body"]
             and m["cursor"]>l["cursor"] and all(c["voice"]["playing"] for c in (l,m))
             and all(l["voice"][k]==m["voice"][k] for k in ["stream","start"])
             and m["voice"]["seconds"]>=l["voice"]["seconds"],"page and voice continuity")
        report["hiy_window"]=hiy_window.assess(job,r)
        storage=r["protected"]
        need(storage["slot_sha"]==sha(f) and storage["bad_over_good"]==[False,1,False,1] and
             storage["ok"] and not storage["empty"] and storage["preserved"] and
             [w[1:] for w in storage["writes"]]==[["blocked",False],["ready",True],["choice",False],["choice",True]],
             "generation or retry")
        report["storage"]=storage
    return report


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("supply",choices=["full","missing","damaged"])
    for key in ("label","version","delta","sha","preload","verdict","actors","probe"):
        ap.add_argument(key,nargs="?")
    ap.add_argument("--scheduled",action="store_true")
    opts=ap.parse_args()
    raw,checks=source(opts.supply)
    print("source",checks["generated"],"script",sha(Path(__file__).resolve()),"bad_header",altered_digest())
    if not opts.label:
        need(not opts.scheduled,"candidate admission required")
        return
    need(opts.probe==checks["generated"],"generated probe identity")
    opts.mode="live" if opts.supply=="full" else "missing"
    checks["production"]=candidate(opts)
    print("approved",opts.version,opts.preload,opts.label,opts.supply)
    if not opts.scheduled:return
    job,r=isolate.launch(opts,CASE,raw,checks,lambda job,env:seed(opts.supply,job,env),timeout=185)
    isolate.close(job,inspect(job,r,opts.supply))

if __name__=="__main__":main()
