"""Dedicated release trials, using only the fixed r01 host and seat."""
from __future__ import annotations
import importlib.util
import os
from pathlib import Path
import re
import sys

import regress as base
from regress import HERE, WORK, USER, SEAT, sha, need, exact, emit, read


def configure():
    need(sys.dont_write_bytecode and __debug__ and os.name=="nt","Use python -B on Windows")
    for key in ("TMP","TEMP","TMPDIR"):
        os.environ[key]=str(exact(WORK/"temp",WORK))
    for source,digest in [(base.PROBE,"f84c4a5a92c0bcbd64fca703a7b9cf749947ac6e30d79a9fbc56fa1ab52c3321"),
                          (HERE/"regress.py","555c6c9151b8fc5ceceaa2471b12710032444e0d4a0b554b5fb43aaaafda7422"),
                          (SEAT,"38af6836a85d95f4fe63be8756d1265444a0aed0d1c646bbce2a08360a2829ae")]:
        need(sha(exact(source))==digest,source)
    return base.audit()


def merged(extra,case,method,substitutions=()):
    template=base.PROBE.read_text("utf8")
    tag='\t\t"front":await opening()'
    for old,new in [(tag,tag+f'\n\t\t"{case}":await {method}()'),*substitutions]:
        need(template.count(old)==1,"probe anchor changed")
        template=template.replace(old,new,1)
    return (template.rstrip()+"\n\n"+extra.read_text("utf8")).encode("utf8")


def launch(opts,case,source,checks,seed_extra=None,timeout=360):
    need(opts.scheduled,"private seat not assigned")
    overlay=base.candidate(opts.version,opts.sha,opts.mode)
    out=WORK/base.leaf(opts.label)
    out.mkdir()
    exact(out,WORK)
    script=out/"probe.gd"
    with script.open("xb") as f:
        f.write(source)
    original=base.PROBE
    try:
        base.PROBE=script
        host=base.provision(out,*overlay)
    finally:
        base.PROBE=original
    job=out/case
    job.mkdir()
    env=base.seed(job,case,opts.mode,opts.sha)
    env["STORY_ACTORS_QA"]=""
    if seed_extra is not None:
        seed_extra(job,env)
    user=job/"roaming"/USER
    seeds={x.relative_to(user).as_posix():sha(exact(x,user)) for x in user.rglob("*") if x.is_file()}
    emit(job/"inputs.json",seeds)
    files={x.name:sha(exact(x,host)) for x in host.iterdir() if x.is_file()}
    need(files["story_regression.gd"]==sha(script) and files[base.PACK]==opts.sha,"assembled host identity")
    emit(out/"run.json",dict(label=opts.label,case=case,version=opts.version,mode=opts.mode,pck=opts.sha,
                             checks=checks,probe=sha(script),seed=sha(job/"inputs.json"),files=files))
    emit(job/"launch.json",dict(pin=sha(out/"run.json"),seed=sha(job/"inputs.json"),user=str(user)))
    loader=importlib.util.spec_from_file_location("regression_seat",SEAT)
    seat=importlib.util.module_from_spec(loader)
    loader.loader.exec_module(seat)
    need(sha(SEAT)==checks["scripts"]["seat.py"],"seat changed")
    seat.run([host/"Wingless.exe","--audio-driver","Dummy","--log-file",job/"game.log"],host,env,job,timeout=timeout)
    base.terminal_ok(read(job/"seat.json"))
    need(all(sha(host/name)==pin for name,pin in files.items()),"modified host")
    log=(job/"game.log").read_text("utf8",errors="replace")
    need(log and not re.search(r"SCRIPT ERROR|ERROR:|adaptation|正式剧情停止在|Parse Error",log),"see game.log")
    result=read(exact(job/"result.json",job))
    need(result["ok"] and not result["errors"] and result["case"]==case and result["mode"]==opts.mode
         and result["pin"]==opts.sha and result["all_ages"] and result["profile"]=="cleared"
         and result["checks"] and all(result["checks"].values()),"see result.json")
    cards=result["cards"]
    need(cards and cards[-1]["tag"]=="home" and not cards[-1]["live_nodes"] and
         not cards[-1]["voice"].get("playing") and cards[-1]["actor_count"]==0,"actor or voice lingered")
    need(all(c["age_ok"] and not c["motion_audio"] for c in cards),"rating or duplicate audio")
    return job,result


def close(job,summary):
    evidence={name:sha(exact(job/name,job)) for name in
              ("inputs.json","seed.json","launch.json","result.json","game.log","seat.json")}
    emit(job/"verified.json",dict(run=sha(job.parent/"run.json"),evidence=evidence,summary=summary))
    emit(job.parent/"complete.json",{"run":sha(job.parent/"run.json"),"case":job.name,
                                    "verified":sha(job/"verified.json")})
    need(read(job.parent/"complete.json")["verified"]==sha(job/"verified.json"),"closure")
    print("PASS",job.parent.name,job.name,sha(job.parent/"complete.json"))
