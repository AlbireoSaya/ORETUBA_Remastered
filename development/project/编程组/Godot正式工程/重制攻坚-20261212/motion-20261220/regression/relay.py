"""Read-only signed runtime and isolated profile. Observe an actual transition, its saved clock and replay via skip."""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import re
from pathlib import Path

import combined
import isolate
import regress as base
from regress import HERE,WORK,DATA,SEAT,USER,need,sha,read,emit,exact

EXTRA=HERE/"relay.gdpart"
CASES={
 "duet":("OT:s01_02a.sob",938,942,41348,300,(5265,5267,5269),
         "88bc936089fdb569d8d879c5c78b49f1cbd99ca7bc688a138955f6cc15b17a68",
         "a5bea015197754cd6f7c1870f1fec416ce11ccd0a401a0a431b2bff1b80e43a3"),
 "mixed":("OT:s01_10c.sob",181,194,9148,200,(12272,12273,12274,12275),
          "265ccbe8a2bb17520668490d16c380bf0ed44a979ff4553677968046777df798",
          "ede30324c36e5454baaa3ae84b17272696b54a63cb6f314a98361630ec181cb9"),
 "filter":("OT:s02_13b.sob",65,79,3668,500,(26184,26197,26200,26201,26202),
           "76a889461af61d9814bd8d195dc5dfbcb86bb8394731dfd67e473e88d62fabdf",
           "27a5c65184a6a816c8d244b5b3be99d222aec19b66dd7ad5362043e4addd521e"),
 "otr":("OTR:s03c_06a.tob",75,76,10972,300,(699840,699781,699783),
        "a154741aac0e3207940d3a0d984cfa87a2ef247dffe62dc1c5fe745619467bc2",
        "742ec641f2fd42dacc77562ec8af43198900e39d44facf8e6bf75b9219279ec5"),
}
CASES["reverse"]=(CASES["filter"][0],79,83,3864,*CASES["filter"][4:])
BANK="47ab5505141319e90068d30f3a3b466a5c14db399a4731953163e621e33ae367"


def source():
    old=base.PROBE.read_text("utf8")
    for before,after in [
        ('\t\t"duet":await duet()','\t\t"duet","mixed","filter","reverse","otr":await run_relay()'),
        ('var until:=Time.get_ticks_msec()+45000','var until:=Time.get_ticks_msec()+140000'),
        ('if run_mode!="base":prefs["motion_quality"]="off" if run_mode=="off" else "high"',
         'if run_mode not in ["live","off"]:return'),
    ]:
        need(old.count(before)==1,"r01 changed")
        old=old.replace(before,after)
    content=old.encode("utf8")+b"\n"+EXTRA.read_bytes()
    need(content.count(b".save_png(")==1 and b"row.bg not in _route.bg" in content,"scope")
    return content


def inputs(case):
    chapter,prev,following,site,ms,uses,script_sha,image_sha=CASES[case]
    age=read(DATA/"age-rating-r01.json")
    need(chapter not in age["chapter_ids"] and chapter not in age["scenes"],"age")
    bank=exact(DATA/"chapter-entry/chapter-entry-r01.bin")
    need(sha(bank)==BANK and chapter.encode() in bank.read_bytes(),"direct entry")
    scripts=DATA/"执行稿/r07"
    entry=next(s for s in read(scripts/"manifest.json")["scenes"] if s["source"]+":"+s["scene"]==chapter)
    path=exact(scripts/entry["file"],scripts)
    need(sha(path)==entry["sha256"]==script_sha,"formal scene")
    seq=read(path)["steps"]
    ids=[r["id"] for r in seq]
    start=ids.index("line-"+str(prev))
    end=ids.index("line-"+str(following))
    need(start<end and all(q["kind"]=="action" for q in seq[start+1:end]) and
         all(q["kind"]!="choice" for q in seq[(start if case=="duet" else 0):end]),"story route")
    library=DATA/"image-library"
    ix=next(s for s in read(library/"index.json")["scenes"] if s["source"]+":"+s["scene"]==chapter)
    src=exact(library/ix["file"],library)
    need(sha(src)==ix["sha256"]==image_sha,"formal requests")
    selected=[]
    for rec in read(src)["selections"]:
        request=rec["request"]
        if request.get("use_id") not in uses:continue
        need(rec["status"]=="admitted_rendition" and request["asset_key"] not in age["gallery_assets"],"asset")
        for part in rec["rendition"]["parts"]:
            need(sha(exact(library/part["path"],library))==part["sha256"],"texture")
        selected.append(request)
    need(len(selected)==len(uses) and {s["use_id"] for s in selected}==set(uses),"use set")
    return dict(chapter=chapter,first=prev,last=following,site=site,duration=ms,script=script_sha,
                selections=image_sha,requests=selected)


def launch(opts,content,checks,pack,side):
    need(opts.scheduled,"private seat not assigned")
    out=WORK/opts.label
    out.mkdir()
    exact(out,WORK)
    script=out/"probe.gd"
    with script.open("xb") as f:f.write(content)
    original=base.PROBE
    try:
        base.PROBE=script
        host=base.provision(out,pack,side)
    finally:
        base.PROBE=original
    job=out/opts.case
    job.mkdir()
    env=base.seed(job,opts.case,opts.mode,opts.sha)
    env["STORY_ACTORS_QA"]=""
    emit(job/"inputs.json",read(job/"seed.json"))
    files={x.name:sha(exact(x,host)) for x in host.iterdir() if x.is_file()}
    need(files[base.PACK]==opts.sha and files["story_regression.gd"]==sha(script),"host")
    emit(out/"run.json",dict(label=opts.label,case=opts.case,version=opts.version,probe=sha(script),pck=opts.sha,
                             delta=opts.delta,checks=checks,mode=opts.mode,files=files))
    emit(job/"launch.json",dict(run=sha(out/"run.json"),seed=sha(job/"seed.json"),user=str(job/"roaming"/USER)))
    loader=importlib.util.spec_from_file_location("relay_seat",SEAT)
    seat=importlib.util.module_from_spec(loader)
    loader.loader.exec_module(seat)
    need(sha(SEAT)==checks["scripts"]["seat.py"],"seat")
    seat.run([host/"Wingless.exe","--audio-driver","Dummy","--log-file",job/"game.log"],host,env,job,timeout=320)
    base.terminal_ok(read(job/"seat.json"))
    need(all(sha(host/name)==digest for name,digest in files.items()),"host changed")
    log=(job/"game.log").read_text("utf8",errors="replace")
    need(log and not re.search(r"SCRIPT ERROR|ERROR:|adaptation|正式剧情停止在|Parse Error",log),"see game.log")
    v=read(job/"result.json")
    need(v["pin"]==opts.sha and v["mode"]==opts.mode and v["case"]==opts.case and v["all_ages"] and
         v["profile"]==("personal" if opts.case=="duet" else "cleared") and v["ok"] and not v["errors"] and
         v["cards"][-1]["tag"]=="home" and not v["cards"][-1]["voice"].get("playing") and
         all(c["age_ok"] and not c["motion_audio"] for c in v["cards"]),"identity, route or release")
    return job,v


def inspect(job,v):
    case=v["case"]
    chapter,prev,following,site,duration,*_=CASES[case]
    pictures={}
    segments={}
    for name,data in v["runs"].items():
        frames=data["frames"]
        chosen=[r for r in frames if r["clock"].get("on") and r["clock"].get("site")==site]
        seen=[r["clock"] for r in chosen]
        for r in frames:
            if "file" not in r:continue
            fn=r["file"]
            need(re.fullmatch(r"frame_[0-9]{3}\.png",fn) and fn not in pictures and
                 ":".join(r["where"][:2])==chapter and r["bg"] and r["keys"],"image scope")
            p=exact(job/fn,job)
            with p.open("rb") as file:hdr=file.read(24)
            need(hdr[:8]==b"\x89PNG\r\n\x1a\n" and [int.from_bytes(hdr[k:k+4],"big") for k in (16,20)]==r["crop"][2:],"region")
            pictures[fn]=sha(p)
        def sample(c):
            return [c.get("elapsed",-1),c.get("age",-1),c.get("draw"),c.get("use_new"),c.get("slots",[])]
        def clean(c):
            if c["duration"]!=duration:return False
            if case=="duet":return c["pose"]==c["index"] and c["draw"]==int(c["elapsed"]>=150)
            if case in ("mixed","otr"):
                return bool(c["dual"] and all(p["match"] for p in c["dual"]) and c["use_new"]==(c["elapsed"]>=150))
            return (c["threshold"]==250 and c["use_new"]==(c["elapsed"]>=250) and
                    [p["visible"] for p in c["filter_pages"]]==[not c["use_new"],c["use_new"]])
        segments[name]={"sampled":[sample(c) for c in seen],"internally_consistent":bool(seen and all(map(clean,seen))),
            "first_frame":frames[0]["frame"],"last_frame":frames[-1]["frame"],"frames":len(frames),
            "terminal":frames[-1]["keys"],"idle":not frames[-1]["clock"].get("on",False),
            "no_deferred_pose":all(not a["pending"] and a["wait"]<=0 for a in frames[-1]["actors"])}
    saved={name:{k:d.get(k) for k in ("written","elapsed","restored","active","site","after_wire")} for name,d in v["saved"].items()}
    return dict(scope="Captured formal route and time points, assessment and visual inspection separate.",
                fast_accepted=v.get("fast_accepted"),images=pictures,runs=segments,slots=saved)


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label",type=base.leaf)
    cli.add_argument("case",choices=tuple(CASES))
    cli.add_argument("version",type=base.leaf)
    cli.add_argument("sha")
    cli.add_argument("--delta",required=True)
    cli.add_argument("--mode",choices=("live","off"),default="live")
    cli.add_argument("--scheduled",action="store_true")
    a=cli.parse_args()
    checks=isolate.configure()
    checks["scene"]=inputs(a.case)
    content=source()
    combined.parse_gd(content)
    checks["trial"]={p.name:sha(exact(p)) for p in (Path(__file__),HERE/"isolate.py",HERE/"combined.py",EXTRA)}
    checks["trial"]["generated"]=hashlib.sha256(content).hexdigest()
    pack,side=combined.candidate(a.version,a.sha,a.mode,a.delta)
    if a.label=="audit":
        print(a.case,checks["trial"])
        return
    job,r=launch(a,content,checks,pack,side)
    result=inspect(job,r)
    isolate.close(job,result)
    print("CAPTURED",a.case,len(result["images"]),result["runs"]["direct"]["internally_consistent"],list(result["slots"]))


if __name__=="__main__":
    main()
