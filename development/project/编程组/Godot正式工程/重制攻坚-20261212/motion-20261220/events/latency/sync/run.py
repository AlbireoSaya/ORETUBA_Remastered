"""One disposable combined QA process. Default: generate and parse only, with no launch."""
from pathlib import Path
import argparse
import hashlib
import json
import sys

HERE=Path(__file__).resolve().parent
LAT=HERE.parent
sys.path.insert(0,str(LAT))
import history
import build
import compare
import profile_event as clock
import read_trace
from early import cancel, timeline as t
from profile_event import exact, sha, need, base, event, track, combined, isolate, read

LOCK={
    HERE/"repeat.gdpart":"db09ad326f2d17ab5a19c3a7b41db58bf2c0694c1ba32950c8a2878aa9e15366",
    HERE/"history.py":"020a059b826f3da17a675b80a0a15cea2179afafbfd7ef8372a0ad1fb1513369",
    HERE/"build.py":"cf5cbf3f276beea3799c77d798c34019098509867c5622b54880fd9bbcc9493d",
    LAT/"profile_event.py":"a642877fecdbde2c5002f99fa4a603ceafa125e4c8b904be21fe2c9ebf38b767",
    LAT/"read_trace.py":"43c8108137713570a3473fc4f19fb4dfc796353c7b303a58cd680f38a496c08c",
    LAT/"compare.py":"a17b909e48506aa410cbe65915cb24f2821d57a98822659e36180193de41ce4f",
    LAT/"lab.gdpart":"1e31132f08848253e4ee8e0c6096453951637bcee299bed8feb8cd32627bd7b5",
    LAT/"early/cancel.py":"fe42977d797c73c26cf69af6960a1e65a3dd17b0abd09fbc761a9b3b0a2de5db",
    LAT/"early/cancel.gdpart":"1d840972bf0dc13fc5060dc9803716edf603e417091bb28d0993af95296f7fb5",
    LAT/"early/timeline.py":"937d648f6d2a62545608ba257870d23bd4c897538a57c30b1a4ade784a04f3f5",
}

def source():
    for path,pin in LOCK.items():
        need(sha(exact(path))==pin,path)
    body=cancel.source()
    need(hashlib.sha256(body).hexdigest()==t.CANCEL,"original C observer")
    body=clock.replace(body,b'"lifecycle"):return\n\tawait home()',
        b'"lifecycle"):return\n\tif not check(await _sync_repeat(chapter),"second-pass"):return\n'
        b'\tif not check(await _sync_pixels(),"matched-frames"):return\n'
        b'\tif not check(await _sync_revoke(),"withdrawal"):return')
    body=clock.replace(body,b'var _clock_source:="res://motion/events/paper.gdshader"',
                       b'var _clock_source:="res://motion/events/basic.gdshader"')
    lab=(LAT/"lab.gdpart").read_bytes()
    approved=lab[lab.index(b"func _lab_active("):lab.index(b"func _lab_lookup(")]
    hashing=lab[lab.index(b"func _lab_hash("):lab.index(b"func _lab_measure(")]
    body=b"\n".join([body,approved,hashing,(HERE/"repeat.gdpart").read_bytes()])
    combined.parse_gd(body)
    return body


def program(pin):
    path=exact(HERE/"manifest.json",HERE)
    need(sha(path)==pin,"renderer plan")
    plan=read(path)
    parts,doc=build.derive(plan["source"],plan["variant"])
    need(doc==path.read_bytes(),"different generator result")
    need(all(exact(HERE/"project"/k,HERE).read_bytes()==v.encode("utf8") for k,v in parts.items()),"renderer files")
    prior=read(LAT.parent/"seals/r03.json")["files"]
    return {k:v["sha256"] for k,v in prior.items()}|plan["files"]


def compare_live(r,kind):
    # Re-evaluate causal order from process/draw, not the tree-visible notification.
    trail,clocked=r["trail"],r["clock_trace"]
    base_state=r["static_reference"]
    setup=r["experiment"]
    need(setup["trial"]=="cold" and setup["adapter"]=="AMD Radeon RX 5600 XT" and setup["window"]=="(1920, 1080)"
         and setup["renderer"]=="gl_compatibility","display context")
    need(base_state["active"]==0 and base_state["background"]=="OT:PIC.LPK/bg04.elg","starting picture")
    stats=track.summarize(r)
    for tag in ("before81","target89"):
        ticket=t.single([p for p in r["cards"] if p["tag"]==tag],tag)
        need(ticket["age_ok"] and not ticket["layers"] and not ticket["motion_audio"] and ticket["actor_count"]==0,
             "rating, sprite or voice interference")
    mount=t.single(t.by_hook(clocked,"layer_enter"),"mounted")
    displayed=t.single(t.by_hook(clocked,"mesh_on"),"mesh")
    draw=t.single(t.by_hook(clocked,"mesh_draw"),"draw")
    pre,post=[t.frame(clocked,x,draw["process"]) for x in ("pre","post")]
    first=next(a for a in t.by_hook(clocked,"post") if a["extra"]["step"]=="line-89" and
               a["extra"]["message"] and a["extra"]["letters"]!=0)
    textpre=t.frame(clocked,"pre",first["process"])
    referee=t.frame(trail,"draw",first["process"])
    added,ended=[t.single([p for p in t.by_hook(trail,op) if p["item"]["bus"]=="FormalVoice"],op)
                 for op in ("audio_added","finished")]
    playing=next(p for p in trail if p["sound"].get("voice")==track.VOICE and p["voice"].get("playing"))
    need(added["item"]==ended["item"] and abs(added["item"]["duration"]-2.42449)<.001 and
         added["us"]<=playing["us"]<ended["us"] and playing["step"]=="line-89","original AI_1713")
    need(mount["us"]<=displayed["us"]<=draw["us"]<=pre["us"]<=post["us"] and displayed["extra"]["surface"]==1,
         "mesh order")
    for row in (post,first):
        m=row["extra"]
        need(m["visible"] and m["alpha"]==1 and m["motion"] and m["asset"]==event.KEY and m["tag"]=="sha256:"+event.IMAGE
             and m["tex"]==displayed["extra"]["tex"],"texture not presented")
    v=first["extra"]["voice"]
    need(referee["step"]=="line-89" and referee["bg"]==event.KEY and referee["voice"].get("playing")==v.get("playing"),
         "inconsistent first text frame")
    for p in trail:
        voice=p["voice"]
        if voice.get("playing"):
            need(p["sound"].get("voice")==track.VOICE and voice["start"]==added["item"]["start"] and
                 voice["stream"]==added["item"]["stream"] and not voice["paused"],"voice replaced")
    draws=[x for x in t.by_hook(trail,"draw") if x["us"]<=first["us"]]
    longest=max(t.duration(x,y) for x,y in zip(draws,draws[1:]))
    at=(r["trace_start"]+first["us"])/1000
    return dict(attempt=kind,program_cached=setup["cached"],engine_to_first_ms=round(at,3),
        line81_to_first_ms=round(at-base_state["ms"],3),first_mesh_ms=t.duration(pre,post),
        voice_to_first_ms=t.duration(added,first),text_draw_ms=t.duration(textpre,first),max_gap_ms=longest,
        frames=[k["process"] for k in (mount,draw,post,added,playing,first,ended)],
        mesh_to_first_ms=t.duration(post,first),voice_draws=stats["voice_draws"],seconds_at_text=v.get("seconds"),
        aligned=bool(post["us"]<added["us"]<=playing["us"]<=first["us"] and mount["process"]==draw["process"] and
                     v.get("playing") and stats["voice_continuity_observed"]))


def verify(job,result,pin):
    need(result["sources"]==program(pin),"assembled package does not match events sync")
    original=event.inspect(job,result)
    first=compare_live(result,"cold")
    next_cards=[dict(x,tag={"repeat81":"before81","repeat89":"target89"}.get(x["tag"],x["tag"]))
                for x in result["cards"] if x["tag"] in ("repeat81","repeat89","home")]
    second=result|result["repeated"]|{"cards":next_cards}
    again=event.inspect(job,second)
    later=compare_live(second,"same process re-entry")
    need(second["trace_start"]>result["trace_start"]+result["trail"][-1]["us"],"overlapping experiments")
    actions=t.cancellations(result)
    extra=result["revoked"]
    need([x["label"] for x in extra]==["paused","wrong-image","title"] and
         not any(x["retained"] or x["live"] or x["arrivals"] for x in extra),"obsolete layer reached the canvas")
    pair=result["paired"]
    need(pair["program"]==result["sources"]["motion/events/basic.gdshader"] and pair["input"]==event.IMAGE,"wrong GPU path")
    lab=compare.verify(["lab05"])["lab05"]
    reference=lab["data"]["hashes"]
    need(lab["receipt"]=="27145372a176f5d196064644d150a02cbfe879e665a3766dbca530f1c905395e"
         and reference[:5]==history.reference(),"validated baseline")
    need(len(reference)==len(pair["samples"])==17,"incomplete same-plate test")
    for j,(a,c) in enumerate(compare.PHASES+compare.MORE):
        trial=pair["samples"][j]
        need(abs(trial["t"]-a)<1e-6 and abs(trial["close"]-c)<1e-6,"phase mismatch")
    diff=[n for n,p in enumerate(pair["samples"]) if p["sha"]!=reference[n]]
    return dict(original,repeat=again,attempts=[first,later],plan=pin,invalidated=actions,withdrawals=extra,
        matched=len(reference)-len(diff),unequal=diff,accepted=first["aligned"] and later["aligned"] and not diff,
        scope="Native slot, native advance twice. Synthetic seek/pause/reset/identity cases. Native restore and title. Dummy voice.")


def replay(label):
    receipt,meta,seat,r=read_trace.open_case(label)
    need(meta["probe"]==hashlib.sha256(source()).hexdigest() and meta["seed"]==read_trace.FIXTURE,"wrong observer or slot")
    folder=clock.WORK/label/"event"
    report=verify(folder,r,meta["checks"]["plan"])
    need(read(folder/"verified.json")["summary"]==report,"signed summary mismatch")
    print(receipt,meta["pck"],report["accepted"],report["attempts"],report["unequal"])


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label",type=base.leaf)
    cli.add_argument("--package",nargs=4,metavar=("VERSION","DELTA","PCK","PLAN"))
    cli.add_argument("--scheduled",metavar="OBSERVER_SHA")
    cli.add_argument("--replay",action="store_true")
    a=cli.parse_args()
    if a.replay:
        need(not a.package and not a.scheduled,"offline only")
        replay(a.label)
        return
    need(a.label.startswith("sync") and (not a.scheduled or a.package),"case name or missing package inputs")
    if a.package:
        a.version,clock.DELTA,a.sha,plan=a.package
        a.mode="live"
        need(base.leaf(a.version).startswith("combined"),"isolated combined only")
        program(plan)
        delta=exact(base.I/"release"/a.version/"delta.json",base.I/"release")
        need(sha(delta)==clock.DELTA and read(delta)["pck"]==a.sha and read(delta).get("diagnostic")
             and not read(delta).get("publishable"),"wrong package")
    checks=clock.authorize()
    body=source()
    pin=hashlib.sha256(body).hexdigest()
    runner=sha(exact(Path(__file__).resolve()))
    print("AUDIT",runner,pin)
    if not a.package:
        return
    checks.update(plan=plan,delta=clock.DELTA,generated=pin,runner=runner,trial="cold + service + re-entry + same plate")
    base.candidate(a.version,a.sha,a.mode)
    if not a.scheduled:
        return
    need(a.scheduled==pin,"unsigned observer")
    def seed(job,env):
        event.seed(job,env,"event01")
        env["EVENT_LATENCY"]="cold"
    job,result=isolate.launch(a,"event",body,checks,seed,timeout=180)
    summary=verify(job,result,plan)
    isolate.close(job,summary)
    print("SYNC",summary["accepted"],summary["attempts"],summary["unequal"])


if __name__=="__main__":
    main()
