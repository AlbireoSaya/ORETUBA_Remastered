"""Real, nonvisual QA for the original Prelude continuation and reached-choice paths."""
import argparse
import hashlib
from pathlib import Path

import combined
import isolate
import regress as base
from regress import need,sha,exact,read,HERE,SHARED,USER,DATA

EXTRA=HERE/"rewind.gdpart"
SAVES={
 "prelude-chapter-reads.a.save":"c9d314777e60a68c48d230083bd62f4647adcf5e3fb622ede0358c2adbdf55e5",
 "prelude-chapter-reads.b.save":"4107d33864a0cc5c8743af86e2e16f872b1b1b3f16686dbad71cd34483db9925",
 "prelude-flow-picture.a.save":"ab64e00f7e0ca429c08ea026f1c8913ae4224e6c17f42e1398cedfbe96eefdd6",
 "prelude-flow-picture.b.save":"7aeb876f37e5b3ca937c71be7d1beff94a9890acf33fac81515b194064fe359f",
 "prelude-flow-read.a.save":"d26a333aebcff79096046954e51a1d94a8deeed1f52ea556d8b791add05249e5",
 "prelude-flow-read.b.save":"02a75f982cfe069c3c66cced3293149ccc0fd4e6bd2c35ee3b88b5dca89da6a4",
 "prelude-read-log.a.save":"b8896be5b23291bb4627a5ad58a031d0c3dc9cf42fe22b2a7a0d51e1c916a12b",
 "prelude-read-log.b.save":"15db7099a34e01080e30296ccc13d88b258452c014a30ecb4fd01f2445057edf",
 "quick.a.save":"3eb43426000ca6a49ce79278a8bcf28c8cb6df0c65375cc4403b1ce5457f759a",
}
OLDER=SHARED/"post1-prelude"
CASE={"rewind":"restore_prelude","choices":"choice_prelude"}


def audit():
    checks=isolate.configure()
    donor=exact(OLDER/"result.json",OLDER)
    previous=read(donor)
    need(sha(donor)=="f8deffc3a4112490bf033e153912b9d234d84dd5faccf4f9d87776f0a6cd5f5d" and previous["ok"] and
         previous["quick"]=="quick" and previous["anchor"]==58 and previous["restored"]==["pc:940","line",7,58,2,True],"old evidence")
    for name,digest in SAVES.items():need(sha(exact(OLDER/"roaming"/USER/"formal-saves-cleared"/name,OLDER))==digest,name)
    bank=exact(DATA/"chapter-entry/chapter-entry-r01.bin")
    need(sha(bank)=="47ab5505141319e90068d30f3a3b466a5c14db399a4731953163e621e33ae367","bank")
    raw=bank.read_bytes()
    index=raw.find(b"Prelude:02_03b.sob")
    need(index>0 and b"prelude_checkpoint" in raw[index:index+150] and b"pc:320" in raw[index:index+150],"chapter")
    rating=read(DATA/"age-rating-r01.json")
    for key in ("02_01a","02_03b","02_03c","02_03d"):
        name="Prelude:"+key+".sob"
        need(name not in rating["chapter_ids"] and name not in rating["scenes"],name)
    checks["prelude"]={"evidence":sha(donor),"inputs":SAVES,"chapter":sha(bank)}
    return checks


def seed(job,env):
    for name,digest in SAVES.items():
        rel=Path("roaming")/USER/"formal-saves-cleared"/name
        base.copy(OLDER/rel,job/rel,digest)


def assess(case,r):
    def quiet(row):
        return (not row["live"] and not row["stock"] and not row["tracked"] and
            not row["domain"] and row["transition"]=="restore" and
            all(row["snapshot"]["active"].get(k,0)==0 for k in ["actors","events","voice"]))
    phases=("quick","checkpoint","live") if case=="rewind" else ("ordinary","locked")
    receipts={}
    for phase in phases:
        stamps=[row for row in r["mounts"] if row["phase"]==phase]
        after=[row for row in r["signals"] if row["phase"]==phase]
        need(stamps and after and all(quiet(x) for x in stamps) and stamps[-1]["mount"]==after[-1]["stage"]
             and after[-1]["stage"]!=stamps[-1]["stage"] and after[-1]["live"],"stale context "+phase)
        receipts[phase]={"before":stamps[-1]["stage"],"stage":after[-1]["stage"],
                         "count":len(stamps),"where":after[-1]["where"],"operation":after[-1]["operation"]}
    if case=="rewind":
        need([t["status"] for t in r["endings"]]==["failed","loaded"] and
             r["anchor"]["cursor"]==r["anchor"]["saved_cursor"]==58 and r["status"]=="loaded","quick")
        waits={}
        for phase in ("cancel","continue"):
            rows=[x for x in r["pending"] if x["phase"]==phase]
            waits[phase]=len({q["frame"] for q in rows})
            need(waits[phase]>=2 and all(q["owner"] and q["snapshot"]["paused"] and not q["live"] and
                 not q["domain"] and not q["stock"] for q in rows),"pending title "+phase)
        return {"confirmed":receipts,"waiting":waits,"wire_path":r["verify_path"],"cursor":r["anchor"]["cursor"]}
    need(r["diagnostic_only"]["snapshot"]["recovery_blocked"] and
         len({receipts[k]["operation"] for k in phases})==2 and r["ordinary_cursor"]["on_choice"] and
         r["locked_cursor"]["on_choice"],"recovery")
    return {"confirmed":receipts,"first":"genuine reached choice replay",
            "second":"diagnostic recovery lock, followed by genuine reached choice replay",
            "not_exercised":"natural failed rollback","steps":len(r["steps"])}


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label",type=base.leaf)
    cli.add_argument("case",choices=tuple(CASE))
    cli.add_argument("version",type=base.leaf)
    cli.add_argument("sha")
    cli.add_argument("--delta",required=True)
    cli.add_argument("--scheduled",action="store_true")
    a=cli.parse_args()
    a.mode="live"
    combined.authorize(a.delta)
    checks=audit()
    content=isolate.merged(EXTRA,a.case,CASE[a.case])
    combined.parse_gd(content)
    checks["trial"]={p.name:sha(exact(p)) for p in (Path(__file__),EXTRA,HERE/"combined.py",HERE/"isolate.py")}
    checks["trial"]["generated"]=hashlib.sha256(content).hexdigest()
    base.candidate(a.version,a.sha,a.mode)
    if a.label=="audit":
        print(a.case,checks["trial"])
        return
    job,result=isolate.launch(a,a.case,content,checks,seed if a.case=="rewind" else None)
    isolate.close(job,assess(a.case,result))


if __name__=="__main__":
    main()
