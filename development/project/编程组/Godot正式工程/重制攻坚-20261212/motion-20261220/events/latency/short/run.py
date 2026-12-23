"""Private QA only. Create a real checkpoint and compare two independent cold processes."""
from pathlib import Path
import argparse
import hashlib
import json
import sys

HERE=Path(__file__).resolve().parent
LAT=HERE.parent
sys.path.insert(0,str(LAT))
import scan
import profile_event as clock
from early import timeline as t
from profile_event import base, exact, need, event, read, sha, combined, isolate, WORK

SYNC="38778341371634fb1df1f22d3a65bb34836c6542556e7463311c52d69fdd5d9b"
LOCK={
    HERE/"scan.py":"6a32fcd23b910252db62d79b9953bf828b59cb18b20f8780b00374065d5005c8",
    HERE/"asu.gdpart":"c8aec3bcb54f62052b77d2c14ec4ab89957008105da406acbe8d0a97de8b7a5a",
    LAT/"profile_event.py":"a642877fecdbde2c5002f99fa4a603ceafa125e4c8b904be21fe2c9ebf38b767",
    LAT/"early/timeline.py":"937d648f6d2a62545608ba257870d23bd4c897538a57c30b1a4ade784a04f3f5",
    LAT/"sync/manifest.json":SYNC,
}

def observer():
    for path,pin in (LOCK|clock.PINS).items():
        need(sha(exact(path))==pin,path)
    data=clock.source()
    need(hashlib.sha256(data).hexdigest()==t.OBS,"original evidence host")
    a,b=data.index(b"func event_pass()"),data.index(b"# Metadata only. The first callback")
    data=data[:a]+(HERE/"asu.gdpart").read_bytes()+b"\n"+data[b:]
    data=data.replace(b"s04_13b.sob",b"s01_07d.sob").replace(b"line-89",b"line-216").replace(b"line-81",b"line-211")
    data=clock.replace(data,b'var _clock_source:="res://motion/events/paper.gdshader"',
                      b'var _clock_source:="res://motion/events/basic.gdshader"')
    data=clock.replace(data,b'if state.motion and state.step=="line-216":_clock_count+=1',
                      b'if state.step=="line-216" and state.message and state.letters!=0:_clock_count+=1')
    data=data[:data.index(b"func _clock_quad()")]+data[data.index(b"func _clock_prepare()"):]
    data=data[:data.index(b'\tif trial=="cold":return true')]+b'\treturn trial=="cold"\n'
    need(b"s04_13b" not in data and b"ai_07" not in data and b"blank=" not in data,"old witness")
    combined.parse_gd(data)
    return data


def active_case(label):
    root=exact(WORK/base.leaf(label),WORK)
    job=exact(root/"event",root)
    complete=read(exact(root/"complete.json",root))
    run=read(exact(root/"run.json",root))
    verified=read(exact(job/"verified.json",job))
    need(complete["run"]==verified["run"]==sha(root/"run.json") and
         complete["verified"]==sha(job/"verified.json") and
         all(sha(exact(job/name,job))==pin for name,pin in verified["evidence"].items()),"invalid evidence")
    need(sha(exact(root/"probe.gd",root))==run["probe"]==hashlib.sha256(observer()).hexdigest()
         and run["seed"]==sha(job/"inputs.json"),"different observer or input archive")
    seat=read(job/"seat.json")
    base.terminal_ok(seat)
    need(not seat["faults"] and seat["terminal"]["desktop_mode"]=="private" and seat["terminal"]["cleanup_ok"],"seat")
    return job,run,verified["summary"],read(job/"result.json")


def original_slot(label):
    job,run,summary,r=active_case(label)
    need(run["pck"]==base.BASE_SHA and run["mode"]=="base" and run["checks"]["scenario"]=="seed","baseline required")
    need(r["ok"] and r["all_ages"] and not r["errors"] and r["checks"]["store-check"]
         and summary["step"]=="line-211" and r["saved"]["position"]==["OT",scan.SCENE,"line-211"],"slot identity")
    user=job/"roaming"/base.USER
    files=summary["archive"]
    need(set(files)==event.PASS and all(sha(exact(user/name,user))==pin for name,pin in files.items()),"five donor files")
    return user,files


def copy_existing(label,job):
    donor,approved=original_slot(label)
    user=job/"roaming"/base.USER
    for name,pin in approved.items():
        target=user/name
        if name.startswith("formal-saves-cleared/"):
            base.copy(donor/name,target,pin)
        else:
            need(sha(exact(target,user))==pin,"rating or progress selector differs")


def measure(result):
    series,trail=result["clock_trace"],result["trail"]
    exp=result["experiment"]
    need(exp["adapter"]=="AMD Radeon RX 5600 XT" and exp["trial"]=="cold" and exp["renderer"]=="gl_compatibility"
         and exp["window"]=="(1920, 1080)" and not exp["cached"],"not a fresh common program")
    voice,done=[t.single([row for row in t.by_hook(trail,hook) if row["item"]["bus"]=="FormalVoice"],hook)
                for hook in ("audio_added","finished")]
    playing=[x for x in trail if x["voice"].get("playing")]
    need(voice["item"]==done["item"] and abs(voice["item"]["duration"]-.3505)<.002 and playing and
         all(not x["voice"]["paused"] and x["voice"]["stream"]==voice["item"]["stream"] and
             x["voice"]["start"]==voice["item"]["start"] and x["sound"].get("voice")==scan.STREAM for x in playing),"speech")
    posts=t.by_hook(series,"post")
    text=next(x for x in posts if x["extra"]["step"]=="line-216" and x["extra"]["message"] and x["extra"]["letters"]!=0)
    anchor=t.frame(trail,"draw",text["process"])
    need(anchor["step"]=="line-216" and anchor["voice"].get("playing")==text["extra"]["voice"].get("playing"),"text frame")
    firstbg=next(x for x in posts if x["extra"]["asset"]==scan.KEY and x["extra"]["visible"] and x["extra"]["alpha"]>0)
    seen=next(x for x in posts if x["extra"]["asset"]==scan.KEY and x["extra"]["visible"] and x["extra"]["alpha"]==1)
    need(seen["extra"]["tag"]=="sha256:"+scan.PHOTO,"wrong drawing")
    drawing=t.by_hook(trail,"draw")
    longgap=max(t.duration(x,y) for x,y in zip(drawing,drawing[1:]))
    overlap=sum(x["step"]=="line-216" and x["us"]>=anchor["us"] and x["voice"].get("playing",False) for x in drawing)
    stages=dict(asset=firstbg,opaque=seen,added=voice,started=playing[0],text=text,finished=done)
    live=result["mode"]=="live"
    ms=None
    if live:
        mesh=t.single(t.by_hook(series,"mesh_draw"),"mesh draw")
        pre=t.frame(series,"pre",mesh["process"])
        post=t.frame(series,"post",mesh["process"])
        on=t.single(t.by_hook(series,"mesh_on"),"mesh installed")
        need(on["extra"]["tex"]==post["extra"]["tex"] and on["extra"]["surface"]==1 and post["extra"]["motion"]
             and post["extra"]["tag"]=="sha256:"+scan.PHOTO,"mesh texture")
        ms=t.duration(pre,post)
        stages.update(mesh_pre=pre,mesh_post=post)
    else:
        need(not t.by_hook(series,"mesh_draw") and not any(r["extra"]["motion"] for r in posts),"baseline is animated")
    started=round((result["trace_start"]+text["us"])/1000,3)
    return dict(engine_to_text_ms=started,from211_ms=round(started-result["static_reference"]["ms"],3),
         voice_ms=voice["item"]["duration"]*1000,voice_to_text_ms=t.duration(voice,text),
         playing_at_text=bool(anchor["voice"].get("playing")),remaining_to_finished_ms=t.duration(text,done),
         overlap_frames=overlap,longest_ms=longgap,first_mesh_ms=ms,
         audio_cursor_s=anchor["voice"].get("seconds"),sequence={k:[v["process"],v["us"]/1000] for k,v in stages.items()})


def inspect(job,r,kind):
    need(r["ok"] and not r["errors"] and r["all_ages"] and all(c["age_ok"] and not c["motion_audio"] for c in r["cards"]),
         "age or motion audio")
    cards={c["tag"]:c for c in r["cards"]}
    need(not cards["home"]["voice"].get("playing") and not cards["home"]["policy"].get("active",{}).get("events",0),"title leak")
    if kind=="seed":
        user=job/"roaming"/base.USER
        records={name:sha(exact(user/name,user)) for name in sorted(event.PASS) if (user/name).is_file()}
        need(cards["saved211"]["position"]==["OT",scan.SCENE,"line-211"] and r["saved"]["active"]==0 and
             set(records)==event.PASS and r["checks"]["store-check"],"original saved position")
        return dict(step="line-211",archive=records,scene=scan.SCENE,previous_asset=r["saved"]["background"])
    live=kind=="live"
    need(cards["before211"]["position"]==["OT",scan.SCENE,"line-211"] and r["static_reference"]["active"]==0 and
         cards["target216"]["position"]==["OT",scan.SCENE,"line-216"] and not cards["target216"]["actor_count"],
         "wrong page")
    frames=r["event_frames"]
    need(frames[-1]["ms"]-frames[0]["ms"]>=850 and all(x["background"]==scan.KEY and x["visible"]
         and x["raster"]==[1600,1200] and x["request"]==scan.REQUEST and x["raster_hash"]=="sha256:"+scan.PHOTO
         and x["active"]==int(live) for x in frames),"native stage or request mismatch")
    if live:
        plan=read(LAT/"sync/manifest.json")["files"]
        need(r["program"]=="res://motion/events/basic.gdshader" and r["shader_sha"]==plan["motion/events/basic.gdshader"]
             and r["service_sha"]==plan["motion/events.gd"],"not the signed candidate")
        need(all(len(x["events"])==1 and x["events"][0]["id"]=="cg:cg_asu07b" and x["events"][0]["same_parent"]
                 and x["events"][0]["active"] for x in frames),"wrong live layer")
    return dict(slot=sha(job/"inputs.json"),voice=scan.VOICE,request=scan.REQUEST,transition=measure(r),
        body=cards["target216"]["body"],samples=len(frames),hashes=len({x["hash"] for x in frames}))


def compare(before,after):
    ref={}
    for kind,label in (("base",before),("live",after)):
        job,run,summary,r=active_case(label)
        need(run["mode"]==kind and run["checks"]["scenario"]==kind and inspect(job,r,kind)==summary,"replay")
        ref[kind]=summary
    need(all(ref["base"][k]==ref["live"][k] for k in ("slot","voice","request","body")),"not a matched test")
    for k in ("base","live"):
        print(k,ref[k]["transition"])
    a,b=[ref[k]["transition"] for k in ("base","live")]
    print("LOST_OVERLAP",a["playing_at_text"] and not b["playing_at_text"],
          "change_ms",round(b["voice_to_text_ms"]-a["voice_to_text_ms"],3))


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label",type=base.leaf)
    cli.add_argument("kind",choices=["seed","base","live","compare"])
    cli.add_argument("--from-slot",type=base.leaf,default="short01")
    cli.add_argument("--package",nargs=3,metavar=("VERSION","DELTA","PCK"))
    cli.add_argument("--scheduled",metavar="OBSERVER_SHA")
    cli.add_argument("--reference",type=base.leaf,default="short02")
    a=cli.parse_args()
    if a.kind=="compare":
        need(not a.scheduled and not a.package,"replay only")
        return compare(a.reference,a.label)
    need(a.label.startswith("short") and (a.kind=="live")==bool(a.package),"expected QA label and version")
    base.WORK=isolate.WORK=WORK
    if a.package:
        a.version,delta,a.sha=a.package
        need(base.leaf(a.version).startswith("combined"),"require diagnostic")
        sheet=exact(base.I/"release"/a.version/"delta.json",base.I/"release")
        need(sha(sheet)==delta and read(sheet)["pck"]==a.sha and read(sheet)["diagnostic"] and not read(sheet)["publishable"],"delta")
        combined.authorize(delta)
        a.mode="live"
    else:
        a.version,a.sha,a.mode="settings02",base.BASE_SHA,"base"
    checked=isolate.configure()
    checked["asu"]=scan.check()
    body=observer()
    pin=hashlib.sha256(body).hexdigest()
    checked.update(scenario=a.kind,saved=a.from_slot if a.kind!="seed" else "",observer=pin,runner=sha(exact(Path(__file__).resolve())))
    base.candidate(a.version,a.sha,a.mode)
    print("AUDIT",a.version,a.sha,checked["runner"],pin)
    if not a.scheduled:return
    need(a.scheduled==pin,"wrong harness")
    def prepare(job,env):
        env["SHORT_CREATE"]="1" if a.kind=="seed" else "0"
        env["EVENT_LATENCY"]="cold"
        if a.kind!="seed":copy_existing(a.from_slot,job)
    job,r=isolate.launch(a,"event",body,checked,prepare,timeout=210)
    report=inspect(job,r,a.kind)
    isolate.close(job,report)
    print("CASE",a.kind,report.get("transition",report.get("step")))


if __name__=="__main__":
    main()
