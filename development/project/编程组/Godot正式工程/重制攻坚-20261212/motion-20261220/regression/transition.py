"""Ordinary OT 938 -> 942 only. Native frames, fixed settings02 and two authorized diagnostics."""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
from pathlib import Path
import re

import combined
import isolate
import regress as base
from regress import sha,read,emit,exact,need,SEAT,WORK,HERE,USER,I,PACK

STREAM={
    "r03":("625878641428aed53966382c2794a9dc46ede45625d6deb3b554e9fb3f0d5069",
           "72dd7937f34c1ae70fbe01b8ae387cc4d876424d21d7fed235d99dc25b976bd8"),
    "r04":("23b24e5d1fbe7e90650fd44c0673f30b562e667063335ae287965ab7dfd0de54",
           "38ad72e157ced3052f9a4bf4d30690a305d3c79e3a0820650a8f398678dc1a52"),
}
EXTRA=HERE/"transition.gdpart"
VOICE="res://media/75/7515be082d9b32dab99929821cd0f4d71fdcf41ec605d24a854b7dfff255d353.ogg"


def select(args):
    name=args.version
    if name in STREAM:
        folder=exact(I/"streaming"/name/"diagnostic",I/"streaming")
        pack=exact(folder/PACK,folder)
        receipt=exact(folder/"delta.json",folder)
        d=read(receipt)
        ref,pin=STREAM[name]
        need(not args.delta and not args.pck and sha(receipt)==ref and d["base"]==base.BASE_SHA and
             d["module"]=="streaming" and d["label"]==name and d["diagnostic"] and
             not d["publishable"] and d["bytes"]==pack.stat().st_size and sha(pack)==d["pck"]==pin,name)
        return pack,{},"base",ref
    if name=="settings02":
        need(not args.delta and not args.pck,"no delta on baseline")
        return base.candidate(name,base.BASE_SHA,"base")+("base",None)
    need(args.delta and args.pck,"candidate requires both digests")
    return combined.candidate(name,args.pck,"live",args.delta)+("live",args.delta)


def source():
    text=base.PROBE.read_text("utf8")
    need(text.count('"duet":await duet()')==1,"unexpected driver")
    text=text.replace('"duet":await duet()','"duet":await capture_cut()')+"\n"+EXTRA.read_text("utf8")
    need(text.count(".save_png(")==1 and 'stage[98]' in text and 'ot-approx:s01_02a.sob:41348' in text,"capture scope")
    encoded=text.encode("utf8")
    need(hashlib.sha256(encoded).hexdigest()=="0ee48aa39429421e36f118f12d3f06911a6399cc32bde0dd75dcc54898e20b5a","capture changed")
    return encoded


def validate(job,v):
    seq=v["timeline"]
    need(v["checks"].get("reached942") and v["ok"] and not v["errors"] and v["profile"]=="personal"
         and v["all_ages"] and v["case"]=="duet" and v["cards"][-1]["tag"]=="home" and
         not v["cards"][-1]["actor_count"] and not v["cards"][-1]["voice"].get("playing"),"probe")
    active=[x for x in seq if x["transition"] and "file" in x]
    need(active and any(x["phase_ms"]<150 for x in active) and any(x["phase_ms"]>=150 for x in active)
         and all(x["recipe"]=="cross" and x["duration"]==300 for x in active),"transition sample coverage")
    need(seq[0]["layers"]["1"]["key"]=="OT:CHR.LPK/kaz01b.elg" and seq[-1]["layers"]["1"]["key"]=="OT:CHR.LPK/kaz01a.elg"
         and seq[0]["place"][2]=="line-938" and seq[-1]["place"][2]=="line-942" and not seq[-1]["transition"]
         and seq[-1]["physical_swap"]==seq[0]["physical_swap"]+1 and "file" in seq[-1],"stable endpoints")
    voiced=[x for x in seq if x["voice_key"]==VOICE]
    need(voiced and voiced[-1] is seq[-1] and len({x["voice"].get("stream") for x in voiced})==1 and
         len({x["voice"].get("start") for x in voiced})==1 and
         all(x["voice"]["playing"] and not x["voice"]["paused"] for x in voiced),"voice identity")
    evidence={}
    for frame in seq:
        if "file" not in frame:
            continue
        filename=frame["file"]
        need(re.fullmatch(r"native_[0-9]{4}\.png",filename),filename)
        file=exact(job/filename,job)
        with file.open("rb") as image:
            header=image.read(24)
        need(header[:8]==b"\x89PNG\r\n\x1a\n" and
             [int.from_bytes(header[16:20],"big"),int.from_bytes(header[20:24],"big")]==frame["region"][2:],"region")
        evidence[filename]=sha(file)
    return {"frames":evidence,"active_phases":[[x["frame"],x["phase_ms"],x["displayed"]] for x in active],
            "clock_source":"native first_draw_ms","requires_visual_review":True}


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label",type=base.leaf)
    cli.add_argument("version",type=base.leaf)
    cli.add_argument("--pck")
    cli.add_argument("--delta")
    cli.add_argument("--scheduled",action="store_true")
    args=cli.parse_args()
    checked=isolate.configure()
    content=source()
    combined.parse_gd(content)
    pack,side,mode,delta=select(args)
    dependencies={p.name:sha(exact(p)) for p in (EXTRA,HERE/"isolate.py",HERE/"combined.py",Path(__file__))}
    pin=sha(pack)
    if args.label=="audit":
        print(dependencies,pin,delta)
        return
    need(args.scheduled,"scheduled private trial only")
    out=WORK/args.label
    out.mkdir()
    exact(out,WORK)
    script=out/"probe.gd"
    with script.open("xb") as f:
        f.write(content)
    original=base.PROBE
    try:
        base.PROBE=script
        host=base.provision(out,pack,side)
    finally:
        base.PROBE=original
    job=out/"duet"
    job.mkdir()
    env=base.seed(job,"duet",mode,pin)
    env["STORY_ACTORS_QA"]=""
    inputs=read(job/"seed.json")
    emit(job/"inputs.json",inputs)
    files={x.name:sha(exact(x,host)) for x in host.iterdir() if x.is_file()}
    need(files[PACK]==pin and files["story_regression.gd"]==sha(script),"host")
    emit(out/"run.json",dict(label=args.label,version=args.version,probe=sha(script),trial=dependencies,
                             pck=pin,delta=delta,checks=checked,mode=mode,files=files))
    emit(job/"launch.json",dict(run=sha(out/"run.json"),seed=sha(job/"seed.json"),user=str(job/"roaming"/USER)))
    loader=importlib.util.spec_from_file_location("regression_seat",SEAT)
    seat=importlib.util.module_from_spec(loader)
    loader.loader.exec_module(seat)
    need(sha(SEAT)==checked["scripts"]["seat.py"],"seat")
    seat.run([host/"Wingless.exe","--audio-driver","Dummy","--log-file",job/"game.log"],host,env,job,timeout=150)
    base.terminal_ok(read(job/"seat.json"))
    need(all(sha(host/name)==digest for name,digest in files.items()),"host changed")
    log=(job/"game.log").read_text("utf8",errors="replace")
    need(log and not re.search(r"SCRIPT ERROR|ERROR:|adaptation|正式剧情停止在|Parse Error",log),"see game.log")
    v=read(job/"result.json")
    need(v["pin"]==pin and v["mode"]==mode,"identity")
    isolate.close(job,validate(job,v))


if __name__=="__main__":
    main()
