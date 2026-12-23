"""Create/reopen one isolated ordinary save just before the OT AI_07 event."""
import argparse
import hashlib
import json
from pathlib import Path

import isolate
import regress as base
from regress import I,HERE,ROOT,WORK,USER,DATA,need,sha,exact,read

EXTRA=HERE/"event.gdpart"
LIB=ROOT/"工程/我们没有翅膀——格雷塔迦露德与柳木原/资源组/美术统一/素材去重与CG归类_20261219/library/entries.jsonl"
LINKS=I/"events/candidate03/project/motion/events/links.json"
PICTURES=DATA/"image-library/scenes/OT-7ef8621736807b7386f5cfde.json"
ID="OT:s04_13b.sob"
KEY="OT:PIC.LPK/ai_07.elg"
IMAGE="434c879cd48e0483dfcb6a471c2fda4ef858d23b2ab3b7ec18723e837900daf9"
REQUEST=dict(asset_key=KEY,role="named_cg_or_overlay",scene="s04_13b.sob",site=4324,source="OT",use_id=53467)
MANUAL="formal-saves-cleared/slot-01.a.save"
PASS={"content-rating.cfg","formal-save-mode/active.a.dat",MANUAL,
      "formal-saves-cleared/profile.a.save","formal-saves-cleared/profile.b.save"}


def check_source():
    audit=isolate.configure()
    for path,pin in ((LINKS,"95de82d480ab507a2e67c5511bed3d3255c58f926617b0a4e3aa5295377b9bc0"),
                     (PICTURES,"4565693eddc5ec26996c382d761556b6bff8d3cc8e96ca5c269e9823064f262b"),
                     (LIB,"1434045deee6f1ccad2db516058043ea3a08ea0132bc15dd2af705e8c3375fb9")):
        need(sha(exact(path))==pin,path)
        audit["pins"][str(path.relative_to(ROOT))]=pin
    age=read(DATA/"age-rating-r01.json")
    cat=DATA/"gallery-catalog/index.json"
    need(sha(exact(cat))==age["gallery_catalog_sha256"] and ID not in age["chapter_ids"] and
         ID not in age["scenes"] and KEY not in age["gallery_assets"],"chapter or gallery permission")
    gallery=[p for p in read(cat)["pictures"] if p.get("label")=="AI_07" and ID in p["visits"]]
    need(len(gallery)==1 and gallery[0]["id"] in age["all_ages_gallery_entries"],"ordinary gallery ID")
    keys={"h:bg04","h:bg_white","h:ai_07","g:"+gallery[0]["id"]}
    library={r["key"]:r for r in map(json.loads,LIB.read_bytes().splitlines()) if r["key"] in keys}
    need(keys==library.keys() and all(r["preview_ok"] for r in library.values()) and
         library["h:ai_07"]["trial_cg_admitted"] and library["h:ai_07"]["sha256"]==IMAGE,"approved asset")
    entry=read(LINKS)["story"]["53467"]
    need(entry["id"]=="cg:ai_07" and entry["request"]==REQUEST and entry["mode"]=="motion"
         and entry["sha"]==IMAGE,"event admission")
    entries=[r for r in read(PICTURES)["selections"] if r["request"]==REQUEST]
    need(len(entries)==1 and entries[0]["status"]=="admitted_rendition","image request")
    part=entries[0]["rendition"]["parts"][0]
    need(part["sha256"]==IMAGE==sha(exact(DATA/"image-library"/part["path"]))
         and part["raster_size"]==[1600,1200],"raster identity")
    ms=DATA/"执行稿/r07"
    script=next(r for r in read(ms/"manifest.json")["scenes"] if r["source"]+":"+r["scene"]==ID)
    file=exact(ms/script["file"],ms)
    need(script["sha256"]==sha(file)=="473aedecf95591c2d0524ac9a117dcbb01bdfc01445d9af24c0e109712c2ab59","chapter")
    steps=read(file)["steps"]
    need([s["id"] for s in steps[31:34]]==["line-81","g08:ot_s04_13b:stage[9]","line-89"]
         and steps[33]["voice_request"]=="AI_1713" and all(s["kind"]!="choice" for s in steps[:34]),"transition")
    audit["event"]={"chapter":sha(file),"request":REQUEST,"asset":IMAGE,"ordinary":sorted(keys)}
    return audit


def donor(label):
    folder=exact(WORK/base.leaf(label),WORK)
    final=read(folder/"complete.json")
    job=exact(folder/"event",folder)
    need(final["case"]=="event" and final["run"]==sha(folder/"run.json") and
         final["verified"]==sha(job/"verified.json"),"verified donor only")
    receipt=read(job/"verified.json")
    need(receipt["summary"]["event"]==REQUEST and receipt["summary"]["held_ms"]>=6000 and
         all(sha(exact(job/name,job))==pin for name,pin in receipt["evidence"].items()),"donor evidence")
    user=job/"roaming"/USER
    records=receipt["summary"]["archive"]
    need(set(records)<=PASS and MANUAL in records and all(sha(exact(user/name,user))==value for name,value in records.items()),"archive changed")
    return user,records


def seed(job,env,label):
    env["STORY_REOPEN"]="1" if label else "0"
    if not label:
        return
    src,records=donor(label)
    user=job/"roaming"/USER
    for name,pin in records.items():
        if name.startswith("formal-saves-cleared/"):
            base.copy(src/name,user/name,pin)
        else:
            need(sha(user/name)==pin,name)


def inspect(job,r):
    tags={c["tag"]:c for c in r["cards"]}
    need(tags["before81"]["position"]==["OT","s04_13b.sob","line-81"] and
         tags["target89"]["position"]==["OT","s04_13b.sob","line-89"],"real story transition")
    if "saved81" in tags:
        for a,b in [("saved81","before81"),("direct89","target89")]:
            need(base.contract(tags[a])==base.contract(tags[b]),"reopen contract "+a)
    frames=r["event_frames"]
    held=frames[-1]["ms"]-frames[0]["ms"]
    need(held>=6000 and all(t["background"]==KEY and t["visible"] and t["raster"]==[1600,1200] and
                             t["hash"] for t in frames),"held for six seconds")
    need(r["static_reference"]["active"]==0 and not tags["home"]["policy"].get("active",{}).get("events",0),"event leak")
    if r["mode"]=="live":
        times=[]
        for t in frames:
            rows=[a for a in t["events"] if a["active"] and a["same_parent"] and a["id"]=="cg:ai_07" and
                  a["request"]==REQUEST and a["details"].get("mode")=="dynamic"]
            need(t["active"]==1 and len(rows)==1 and t["raster_hash"]=="sha256:"+IMAGE,"event not shown")
            times.append(rows[0]["seconds"])
        need(times[-1]>times[0] and len({t["hash"] for t in frames})>1,"no event motion")
    else:
        need(all(t["active"]==0 for t in frames),"unexpected activity")
    user=job/"roaming"/USER
    archive={name:sha(exact(user/name,user)) for name in sorted(PASS) if (user/name).is_file()}
    need(MANUAL in archive and len(archive)>=4,"missing manual save or progress")
    return dict(event=REQUEST,held_ms=held,frames=len(frames),archive=archive,
                pixels=len({t["hash"] for t in frames}),mode=r["mode"])


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label",type=base.leaf)
    cli.add_argument("version",type=base.leaf,nargs="?",default="settings02")
    cli.add_argument("sha",nargs="?",default=base.BASE_SHA)
    cli.add_argument("--mode",choices=["base","live","off","missing"],default="base")
    cli.add_argument("--donor",type=base.leaf)
    cli.add_argument("--scheduled",action="store_true")
    a=cli.parse_args()
    checks=check_source()
    source=isolate.merged(EXTRA,"event","event_pass")
    checks["trial"]={p.name:sha(p) for p in (Path(__file__),HERE/"isolate.py",EXTRA)}
    checks["trial"]["generated"]=hashlib.sha256(source).hexdigest()
    if a.label=="audit":
        print(json.dumps({"offline":True,"scripts":checks["trial"],"event":checks["event"]}))
        return
    need(a.mode=="base" or a.donor,"candidate only from verified save")
    checks["donor"]=a.donor
    job,result=isolate.launch(a,"event",source,checks,lambda p,e:seed(p,e,a.donor))
    isolate.close(job,inspect(job,result))


if __name__=="__main__":
    main()
