"""Two single-variable cold replay probes; no engine process unless given an assigned label and signature."""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace
import combined
import isolate
import story_cutover as baseline
from story_cutover_review import CONFIG
from regress import HERE,I,F,WORK,PACK,ASSET,USER,read,need,sha,copy,exact,leaf

PART=HERE/"cold_observe.gdpart"
QA=F/"bridge/staging/r11/qa.gd"
SHADER="motion/faces/portrait.gdshader"
BRIDGE={"formal/player.gd","formal/presentation.gd","motion/bridge.gd"}
MOTION=I/"release"/CONFIG.version
OLD=WORK/"storyprod01/candidate/result.json"
CUE="res://media/20/208b345cd195c49f6b76f099f589ebe45bdd06cab23e59db03cbc514713d19ed.ogg"

def source():
    need(sha(PART)=="42852c6065ddbff3ac8d9d94e2a8412cc294b9859344a3af3331d0f7e076ba8b" and
         sha(HERE/"story_cutover.py")=="063fcd0b614aabbcf407d8806ea3280d77515bc2a97d161d5b2784ee41357a12"
         and sha(OLD)=="f7e9f8e9e396c3c51cbbb48c1112e0bc7ab86fa1ad823cbb070122cbcce39ede","probe sources")
    for p,s in baseline.FROZEN.items():need(sha(exact(p))==s,p)
    prefix=baseline.PART.read_bytes().split(b'func final_story()')[0]
    raw=isolate.merged(PART,"cold","_cold_trace")+b"\n"+prefix
    need(raw.count(b"func _cf_fresh()")==1 and raw.count(b"save_png(")==0 and
         b"await _cf_card(tag)" in raw and b"await _cf_fresh()" in raw,"cold first path")
    combined.parse_gd(raw)
    return raw

def digest(b):return hashlib.sha256(b).hexdigest()

def verify(version,patch,delta,pack,parent,allowed):
    # Parse both archives, not only the signed modules list. No new file except the QA marker.
    sys.path.insert(0,str(F/"release"))
    from motion_pack import pk
    home=exact(I/"release"/leaf(version),I/"release")
    need(sha(exact(home/"delta.json",home))==delta,"diagnostic metadata")
    meta=read(home/"delta.json")
    mark="__diagnostic__/not_for_release.json"
    need(meta["diagnostic_marker"]==mark and meta["parent_pck"]==CONFIG.sha and
         meta["parent_delta"]==CONFIG.delta and meta["qa_patch"].keys()==allowed,"wrong variable")
    base=pk.parse((MOTION/PACK).read_bytes())
    p,s=combined.candidate(version,pack,"live",delta)
    content=pk.parse(p.read_bytes())
    need(set(content)==set(base)|{mark} and mark not in base and digest(content[mark])==meta["qa_marker_sha256"]
         and {k for k in base if base[k]!=content[k]}==allowed,"unexpected changed member")
    for key in allowed:
        item=meta["qa_patch"][key]
        need(item["sha256"]==digest(content[key])==meta["overlay"][key]["sha256"] and
             item["bytes"]==len(content[key]) and item["before"]==digest(base[key]),key)
    need(s=={ASSET:baseline.ORIGINAL} and sha(s[ASSET])==parent["sidecar"],"same graphics")
    if patch=="shader":
        need(meta["qa_patch"][SHADER]["sha256"]=="39230243fcdfe12776cc85800add546093ce5743251bc781fae3b873ebb3130b","shader trial")
    if patch=="bridge":
        need(b"_portrait_drawn" in content["motion/bridge.gd"] and b"_portrait_voice" in content["formal/presentation.gd"],
             "bridge public evidence")
    return dict(parent=CONFIG.sha,delta=delta,pack=pack,marker=meta["qa_marker_sha256"],patch=meta["qa_patch"])

def seed(job,env,variant,aux):
    baseline.seed("full",job,env)
    need(not list((job/"roaming"/USER).rglob("shader_cache")),"non-empty cache")
    env["STORY_COLD_CASE"]=variant
    env["STORY_COLD_QA"]=aux
    if aux:copy(QA,job.parent/"host/coldqa.gd",aux)

def caches(job):
    paths=sorted((job/"roaming"/USER/"shader_cache").rglob("*"))
    files=[exact(p,job) for p in paths if p.is_file()]
    return dict(count=len(files),bytes=sum(p.stat().st_size for p in files),
                members={p.relative_to(job).as_posix():[p.stat().st_size,sha(p),p.stat().st_mtime_ns] for p in files})

def inspect(job,r,variant,aux):
    prior={c["tag"]:c for c in read(OLD)["cards"]}
    cards={c["tag"]:c for c in r["cards"]}
    events=r["ticks"]
    traces={k:[s for s in events if s["op"]==k] for k in sorted({s["op"] for s in events})}
    need(all(k in cards for k in ("intro","page-1","page-2","anchor","spoken","readback","hot","home")),"cards")
    controls={}
    for k in ("intro","page-1","page-2","anchor","spoken","readback","hot"):
        original=prior["anchor" if k=="hot" else k]
        c=cards[k]
        controls[k]=all(original[key]==c[key] for key in ("body","background","layers","order","position"))
    for k in ("anchor","readback","hot"):
        controls[k+"/mesh"]=cards[k]["active_mesh"]==2 and cards[k]["live_nodes"]==2
    controls["spoken/mesh"]=cards["spoken"]["active_mesh"]==cards["spoken"]["live_nodes"]==3
    controls["spoken/voice"]=cards["spoken"]["voice"].get("playing") and cards["spoken"]["audio_keys"]["voice"].endswith(baseline.BAN+".ogg")
    controls["title"]=cards["home"]["policy"]["scope"]=="title" and not cards["home"]["policy"]["active"]["voice"]
    def cue(v):
        return v.get("path")==CUE and abs(v.get("position",-1)-.745941)<.0001
    controls["snapshot"]=cue(r["snap"])
    controls["restored_offsets"]=all(cue(s["cue"]) for s in r["loaded"])
    controls["no_old_player"]=not any(x["shadow"] or len(x["active_ids"])>1 for x in events)
    controls["assets"]=r["initialized_asset"]
    clocks={}
    for tag in ("anchor","readback","hot"):
        rows=traces[tag]
        by={s["label"]:s for s in rows}
        points=("begin","slot-read","accepted","pre-0","post-0","deferred-0","post-1","before-card")
        need(all(k in by for k in points),tag)
        same=[s for s in rows if s["time"]>=by["accepted"]["time"]]
        controls[tag+"/one_player"]=bool(same) and all(s["path"]==CUE and s["voice"].get("bus")=="FormalVoice" and
          s["voice"].get("player")==by["accepted"]["voice"].get("player") and
          s["voice"].get("stream")==by["accepted"]["voice"].get("stream") for s in same)
        controls[tag+"/resumed"]=by["before-card"]["voice"].get("playing",False)
        def item(label):
            x=by[label];v=x.get("voice",{})
            return [x["time"]-by["begin"]["time"],x["frame"],v.get("playing"),v.get("seconds"),v.get("offset"),x["mesh"],x["bridge"]]
        clocks[tag]={k:item(k) for k in points}
    if variant=="bridge":
        cold={x["label"]:x for x in traces["anchor"]}
        controls["held_before_draw"]=all(cold[k]["bridge"]["held"] and not cold[k]["voice"]["playing"]
            and abs(cold[k]["bridge"]["offset"]-.745941)<.0001 for k in ("accepted","pre-0"))
        controls["gate_complete"]=not cold["before-card"]["bridge"]["held"] and cold["before-card"]["bridge"]["mask"]==3
        controls["menu_pause"]=r["pause_good"]
        controls["consecutive_reads"]=sum(t["op"]=="twice" for t in r["loaded"])==2 and cards["twice"]["active_mesh"]==2
        controls["fast"]=r["fast"].get("mode_at_new")=="快进" and r["fast"].get("ended_mode")=="" and not r["fast"].get("timeout")
    if aux:
        controls["isolated_qa"]=r["fixture"]["test"]["ok"] and r["fixture"]["script"]==aux and sha(job/"cold-prior.json")==r["fixture"]["prior"]
    return dict(variant=variant,process="exited",first_save_cost_us=r["snap_cost"],timeline=baseline.timings(r),
                observations=controls,incomplete=[k for k,v in controls.items() if v is not True],
                cache=caches(job),points=clocks,observed_cost_max_us=max(row["cost"] for row in events))

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("variant",choices=["reference","shader","bridge"])
    for n in ("label","version","delta","pck"):ap.add_argument(n)
    ap.add_argument("--qa",default="")
    ap.add_argument("--scheduled",metavar="PROBE_SHA256")
    opts=ap.parse_args()
    need(not opts.qa or (opts.variant=="bridge" and sha(exact(QA))==opts.qa),"bridge fixtures")
    raw=source()
    checks=isolate.configure()
    checks["original"]=baseline.candidate(CONFIG)
    checks["generated"]=digest(raw)
    checks["runner"]=sha(Path(__file__).resolve())
    checks["aux"]=opts.qa
    checks["variant"]=opts.variant
    checks["fixture"]=baseline.SLOT
    if opts.variant=="reference":
        need((opts.version,opts.delta,opts.pck)==(CONFIG.version,CONFIG.delta,CONFIG.sha),"formal baseline")
    else:
        checks["diagnostic"]=verify(opts.version,opts.variant,opts.delta,opts.pck,checks["original"],
                                    {SHADER} if opts.variant=="shader" else BRIDGE)
        combined.authorize(opts.delta)
    print("source",checks["generated"],"runner",checks["runner"],"new trial",opts.label,opts.variant)
    if not opts.scheduled:return
    need(opts.scheduled==checks["generated"],"probe hash")
    setup=SimpleNamespace(scheduled=True,label=opts.label,version=opts.version,mode="live",sha=opts.pck)
    job,r=isolate.launch(setup,"cold",raw,checks,lambda job,env:seed(job,env,opts.variant,opts.qa),timeout=160)
    evidence=inspect(job,r,opts.variant,opts.qa)
    isolate.close(job,evidence)
    print("incomplete",evidence["incomplete"])
    need(not evidence["incomplete"],"review observations; process exit alone is insufficient")

if __name__=="__main__":main()
