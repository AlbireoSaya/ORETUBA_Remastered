"""Approved BAN01 and BOK01 chapters. Real line progression, original audio and visible face tracking."""
import argparse
import hashlib
import json
from pathlib import Path
import re

import combined
import isolate
import regress as base
from regress import HERE,USER,DATA,WORK,I,F,need,sha,exact,read

EXTRA=HERE/"speaking.gdpart"
KEYS={
    "ban":("s03_03e.sob",10,415,424,56,18212,30443,"BAN0081",6.20,2.74,4.0,
           "135ee64ddbcf2cee56ad61158cb6f66294baedcb1604c48736699abe07e90b67",
           "db0fca92a6b1e13fbe7e16d27e6b605f4a3f0109dbfd717ec5ad35483cc051e7",
           "fa1a765eba3a31cdc9774e0fbdf02e7b1166f07b2c39e9274f306732b0e4ce63",
           "683051b6851d9bb9710ee52c3b844821477f4c0f8b6bdb497772a20ee05f363a"),
    "bok":("s03_15a.sob",14,148,156,18,7260,41293,"BOK1054",11.2524375,7.66,5.1,
           "c3450713557de71463ca19fb9fd17b9b909b04712c01804991137484cdc46779",
           "7bb8bf7b86b8b5a8f48b0b96ea503d201014545926a6a254b2f3e7f121c433f2",
           "188bcaa1ba34579ac0bb64c71373a49ef3c67ab501233c0e892a90f8ec6cb5f3",
           "81183de003b387df10b4b9b756e68b432b1c6b6b8d46597b398f42ad38f65d80"),
}
BANK="47ab5505141319e90068d30f3a3b466a5c14db399a4731953163e621e33ae367"


def source(case):
    script=isolate.merged(EXTRA,case,"speaker_run",(
        ('var until:=Time.get_ticks_msec()+45000','var until:=Time.get_ticks_msec()+165000'),
        ('if run_mode!="base":prefs["motion_quality"]="off" if run_mode=="off" else "high"',
         'if run_mode!="live":return'),
    ))
    need(script.count(b".save_png(")==1 and b"_speech_request" in script,"local capture")
    return script


def inputs(case):
    scene,first,prev,line,stage,site,uid,voice,length,peak,silent,sp,ip,pix,vp=KEYS[case]
    name="OT:"+scene
    asset="OT:CHR.LPK/"+case+"01.elg"
    age=read(DATA/"age-rating-r01.json")
    bank=exact(DATA/"chapter-entry/chapter-entry-r01.bin")
    need(name not in age["scenes"] and name not in age["chapter_ids"] and asset not in age["gallery_assets"]
         and sha(bank)==BANK,"formal ordinary chapter")
    body=bank.read_bytes()
    pos=body.find(name.encode())
    need(pos>0 and ("line-"+str(first)).encode() in body[pos:pos+112],"bank entry")
    ms=DATA/"执行稿/r07"
    row=next(q for q in read(ms/"manifest.json")["scenes"] if q["source"]+":"+q["scene"]==name)
    chapter=exact(ms/row["file"],ms)
    need(sha(chapter)==row["sha256"]==sp,"chapter")
    script=read(chapter)["steps"]
    idx=next(i for i,s in enumerate(script) if s["id"]=="line-"+str(line))
    need(all(s["kind"]!="choice" for s in script[:idx]) and script[idx-2]["id"]=="line-"+str(prev)
        and script[idx-1]["id"]=="g08:ot_"+scene[:-4]+":stage["+str(stage)+"]"
        and script[idx]["voice_request"]==voice,"original line or transition")
    lib=DATA/"image-library"
    row=next(q for q in read(lib/"index.json")["scenes"] if q["source"]+":"+q["scene"]==name)
    file=exact(lib/row["file"],lib)
    need(sha(file)==row["sha256"]==ip,"image register")
    request={"source":"OT","scene":scene,"asset_key":asset,"role":"portrait_set","site":site,"use_id":uid}
    parts=[q["rendition"]["parts"] for q in read(file)["selections"] if q.get("request")==request]
    need(len(parts)==1 and len(parts[0])==1 and parts[0][0]["sha256"]==pix
        and sha(exact(lib/parts[0][0]["path"],lib))==pix,"portrait")
    # Identity references are in the approved rehearsal drawing's own coordinate system.
    desc=exact(F/("identity/project/motion/identity/profile-"+case+".json"))
    record=read(desc)["portrait:"+case+"01"]
    need(record["eligible"] and record["character_id"]==case and record["asset_key"]==asset
        and record["facial"]["mouth"]["speak"] and record["size"]==([882,1190] if case=="ban" else [762,1170]),"face")
    approved=exact(I/"voice/visible/best.json",I/"voice/visible")
    anchor=read(approved)[case]
    need(anchor["name"]==voice and anchor["scene"]==scene and anchor["request"]==asset and
         anchor["line_dispatch"]=="line-"+str(line) and abs(anchor["curve"]["duration"]-length)<.01 and
         abs(anchor["curve"]["peak_s"]-peak)<.02 and any(a<silent<b for a,b in anchor["curve"]["closed"]),"audio")
    return dict(chapter=sp,selected_images=ip,bank=BANK,request=request,picture=pix,voice=vp,
                recording=voice,frequency_reference=sha(approved),identity=sha(desc),face=record["facial"]["mouth"])


def assess(case,job,r,expected):
    scene,first,prev,line,stage,site,uid,voice,length,peak,silent,sp,ip,pix,vp=KEYS[case]
    target="portrait:"+case+"01"
    path="res://media/"+vp[:2]+"/"+vp+".ogg"
    cards={q["tag"]:q for q in r["cards"]}
    need(set(r["takes"])=={"high","low"} and
         all(cards[k]["position"]==["OT",scene,"line-"+str(prev)] for k in ("anchor","restore")) and
         all(cards[k+"-settled"]["position"]==["OT",scene,"line-"+str(line)] for k in ("high","low")),"location")
    stats={"path":"cleared catalogue, programmatic ordinary chapter selection, real advances, original manual-slot restore",
           "eyes_and_mouth_review":"separate review of the original face crops", "pictures":{}, "tests":{}}
    for quality,t in r["takes"].items():
        rows=t["samples"]
        voiced=[s for s in rows if s["line"] and s["track"].get("playing") and
                not s["track"].get("paused") and s["voice_key"]==path]
        matched=[s for s in voiced if s["own"]==1 and s["can_speak"] and s["mesh"]>=1 and
                 s["driver"].get("active") and s["driver"].get("character_id")==case]
        wrong=[s["frame"] for s in rows if any(a[1]!=target and a[3]>.01 for a in s["actors"])]
        for s in rows:
            if not s.get("frame_file"):continue
            f=s["frame_file"]
            need(re.fullmatch(case+"_"+quality+r"_(strong|soft|middle|rest|after|trough|peak)\.png",f)
                 and s["request"]==expected["request"] and s["own"]==1 and s["mesh"]>0,"capture identity")
            p=exact(job/f,job)
            with p.open("rb") as file:hdr=file.read(24)
            need(hdr[:8]==b"\x89PNG\r\n\x1a\n" and
                 [int.from_bytes(hdr[n:n+4],"big") for n in (16,20)]==s["region"][2:],"window")
            stats["pictures"][f]=sha(p)
        def around(pos):
            if not matched:return None
            s=min(matched,key=lambda x:abs(x["track"]["seconds"]-pos))
            return [s["frame"],s["track"]["seconds"],s["driver"]["level"],s["mouth"]]
        samples=[s["mouth"] for s in matched]
        peak_sample=around(peak)
        silence_sample=around(silent)
        verdict={
            "one_track":t["played"]==1 and len({(s["track"]["stream"],s["track"]["start"]) for s in voiced})==1
               and all(abs(s["track"]["duration"]-length)<.08 and s["track"]["bus"]=="FormalVoice" for s in voiced),
            "same_quality":cards[quality+"-settled"]["bridge_mode"]==quality,
            "other_actors_quiet":not wrong,
            "face_driven":bool(matched) and max(samples)>.7 and min(samples)<.1,
            "pause_resume":t["pause_checked"],"settled":t["settled"],
            "observed_silence":bool(silence_sample and abs(silence_sample[1]-silent)<.15 and silence_sample[-1]<.1),
            "live_crops":len(t["images"])>=3,
        }
        stats["tests"][quality]=dict(verdict=verdict,recorded=len(rows),native=len(voiced),
            driven=len(matched),max=max(samples,default=None),min=min(samples,default=None),
            wrong=wrong,peak=peak_sample,silence=silence_sample,
            max_lag=max((abs(s["track"]["seconds"]-s["driver"]["position"]) for s in matched),default=None),
            max_opening_delta=max((abs(s["mouth"]-s["driver"]["level"]) for s in matched),default=None))
    stats["all_observed"]=all(all(q["verdict"].values()) for q in stats["tests"].values())
    return stats


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label",type=base.leaf)
    cli.add_argument("case",choices=("ban","bok"))
    cli.add_argument("version",type=base.leaf)
    cli.add_argument("sha")
    cli.add_argument("--delta",required=True)
    cli.add_argument("--scheduled",action="store_true")
    a=cli.parse_args()
    a.mode="live"
    combined.authorize(a.delta)
    checks=isolate.configure()
    checks["speaker"]=inputs(a.case)
    script=source(a.case)
    combined.parse_gd(script)
    checks["trial"]={p.name:sha(exact(p)) for p in (Path(__file__),HERE/"combined.py",HERE/"isolate.py",EXTRA)}
    checks["trial"]["generated"]=hashlib.sha256(script).hexdigest()
    base.candidate(a.version,a.sha,a.mode)
    if a.label=="audit":
        print(a.case,checks["trial"])
        return
    job,r=isolate.launch(a,a.case,script,checks,timeout=340)
    stats=assess(a.case,job,r,checks["speaker"])
    isolate.close(job,stats)
    print("OBSERVED",stats["all_observed"],"VISUAL REVIEW SEPARATE")


if __name__=="__main__":
    main()
