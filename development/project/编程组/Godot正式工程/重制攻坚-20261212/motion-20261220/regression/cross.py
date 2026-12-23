"""Clock-only official route comparison, including a genuine offscreen entry and NP's held instruction."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path

import combined
import isolate
import relay
import regress as base
from regress import HERE,DATA,I,leaf,sha,read,need,exact

PART=HERE/"cross.gdpart"
SCENES={
"OT:s02_15c.sob":("6ec9e1f897fe4782aded441d7755217993d8c0bb178f78661d9592b52ba3c336",
    "3275fec4828a81fec863e7785c595bdb325fb7abeadd84c928c7c0d2eceede3e",(28368,28370,28372,28374,28376)),
"OTA:11_3b1":("d7b9c1876c569544217069c2e26504ef2b5b66e973f4dc7948ee9729eb5146b1",
    "3fb537359681bc416742cf774d6ab449c2e7c6652aff91ac953979067df29f42",(61893,61895,61896,61897,61898,61922,61923)),
"NP:np-v101-bgi1539:data01100.arc:a03_a0":("fae2d9c310598715b5859fb1753611ad2f84d571933b893e95ad332266271845",
    "db19b57629329e19cdded58e37b14abe591156733e4994c3d75bf92b00c7d38d",(717321,717515)),
}
NP_SEGMENT="1a5681bfb1eacdd9ad854e5b518a978c308a615a74e04d8411f0702861d7449b"


def actual_np():
    key="formal/np_r10_data/a03_a0.json"
    row=next(line for line in map(json.loads,(I/"base/members.jsonl").read_text("utf8").splitlines()) if line["path"]==key)
    pack=exact(I/"base/backup/Wingless.pck",I/"base")
    need(sha(pack)==base.BASE_SHA,"master")
    with pack.open("rb") as src:
        src.seek(row["offset"])
        raw=src.read(row["bytes"])
    need(row["sha256"]==hashlib.sha256(raw).hexdigest()==NP_SEGMENT,"NP graph")
    steps=json.loads(raw)["steps"]
    where=[q["id"] for q in steps]
    at=where.index("a03_a0/CODE/47264")
    need([t["id"] for t in steps if t["kind"]=="line"][0]=="a03_a0/CODE/352" and
         where[at-2:at+3]==["a03_a0/CODE/"+str(x) for x in (47064,47128,47264,47400,47472)] and
         all(t["kind"] in ("jump","line","dispatch") for t in steps[:at+3]),"NP anchors")
    return {"member":key,"sha":NP_SEGMENT,"anchor":where[at-2:at+3],"before":sum(t["kind"]=="line" for t in steps[:at])}


def inputs(case):
    age=read(DATA/"age-rating-r01.json")
    bank=exact(DATA/"chapter-entry/chapter-entry-r01.bin")
    need(sha(bank)==relay.BANK,"formal bank")
    result={}
    for target,(script,pick,uses) in SCENES.items():
        if case!="full" and (case=="edge")!=target.startswith("OT:"):continue
        need(target.encode() in bank.read_bytes() and target not in age["chapter_ids"] and
             target not in age["scenes"],"no permitted chapter entry")
        paths=[]
        for root,ix,digest in ((DATA/"执行稿/r07","manifest.json",script),(DATA/"image-library","index.json",pick)):
            line=next(q for q in read(root/ix)["scenes"] if q["source"]+":"+q["scene"]==target)
            path=exact(root/line["file"],root)
            need(sha(path)==line["sha256"]==digest,"source changed")
            paths.append(path)
        need(not any(q["kind"]=="choice" for q in read(paths[0])["steps"]),"unmarked choice")
        images=[]
        replacements=[]
        for selection in read(paths[1])["selections"]:
            r=selection["request"]
            if r["use_id"] not in uses:continue
            need(selection["status"]=="admitted_rendition" and r["asset_key"] not in age["gallery_assets"],"not admitted")
            for part in selection["rendition"]["parts"]:
                lib=DATA/"image-library"
                if not (lib/part["path"]).is_file():
                    catalog=exact(lib/"pc-native-portraits-r16.json",lib)
                    need(r["use_id"]==61898 and sha(catalog)=="07962911179862b1f39583550d58e3b304501bffe147a3a213dd843f34f05659","unsupported fallback")
                    listing=read(catalog)
                    matched=[x for x in listing["rows"] if x["request"]==r and x["original_sha256"]==part["sha256"]]
                    need(len(matched)==1 and matched[0]["recipe"]=="ban01a","r16 binding")
                    registered=listing["views"][matched[0]["recipe"]]
                    verified=registered["parts"]+registered["fragments"][part["sha256"]]
                    for source in verified:
                        need(sha(exact(lib/source["path"],lib))==source["sha256"],"r16 component")
                    replacements.append({"catalog":sha(catalog),"parts":verified,"binding":matched[0]})
                else:
                    need(sha(exact(lib/part["path"],lib))==part["sha256"],"texture")
            images.append(r)
        need({r["use_id"] for r in images}==set(uses),"wrong actors")
        result[target]={"requests":images,"scene":script,"selections":pick,"r16":replacements}
    if case!="edge":result["np_graph"]=actual_np()
    return result


def source(case):
    return isolate.merged(PART,case,"run_cross",[
        ('if run_mode!="base":prefs["motion_quality"]="off" if run_mode=="off" else "high"','if run_mode not in ["live","off"]:return'),
        ('var until:=Time.get_ticks_msec()+45000','var until:=Time.get_ticks_msec()+230000')])


def pairs(q):
    result={}
    for slot,pair in q.get("pairs",{}).items():
        if len(pair)!=2:
            result[slot]=dict(verified=False)
            continue
        old,new=(r["surface"] for r in pair)
        visible,retained=(new,old) if q["changed"] else (old,new)
        result[slot]=dict(verified=bool(visible and retained and retained.get("donor")==visible.get("node")
                     and retained.get("target")==retained.get("node") and retained.get("donor_visible")
                     and retained.get("own",1)<.01 and not visible.get("donor")),
                names=[r["actor"]["asset"] for r in pair],uses=[r["actor"]["id"] for r in pair])
    return result


def inspect(r):
    result={}
    for tag,group in r["frames"].items():
        if tag in ("entrance","same"):
            target=30600 if tag=="entrance" else 31052
            active=[z["clock"] for z in group if z["clock"]["site"]==target]
            result[tag]={"frames":len(group),"count":len(active),
                "observed":[[f["elapsed"],f["phase"],f["draw"],f["entries"],f["slots"]] for f in active],
                "native":bool(active and all(not a["slots"] and a["entries"]==(["0"] if tag=="entrance" else [])
                        and a["phase"] is not None and a["draw"] is not None and abs(a["draw"]-a["phase"])<.0001 for a in active)),
                "tail_delays":[[x["frame"],t.get("id"),t.get("pose_wait")] for x in group if not x["clock"].get("active")
                               for t in x["tokens"] if t.get("pose_wait",0)>0]}
            continue
        is_np=tag=="np-return"
        active=[z["clock"] for z in group if (z["clock"].get("old") if is_np else z["clock"].get("duration"))]
        expected=[] if tag=="ota-return" else ["5" if is_np else "1"]
        phase=lambda q: 1-q["fader"] if is_np else q["blend"]
        actual=[(phase(q),pairs(q),q["changed"]) for q in active]
        evidence=[(p,list(details),flag,all(d["verified"] for d in details.values())) for p,details,flag in actual]
        result[tag]={"frames":len(group),"native_frames":len(active),"pages":evidence,
            "first_active":actual[0][1] if actual else {},"expected":expected,
            "correct_sides":bool(active and all(list(d)==expected and (not expected or f==(p>=.5)) for p,d,f in actual)),
            "dual_consistency":bool(expected and active and all(s[3] and s[1]==expected for s in evidence)) if expected else None,
            "both_sides":bool(active and min(p for p,_,_ in actual)<.5<=max(p for p,_,_ in actual)),
            "settled":not group[-1]["clock"].get("pairs") and not group[-1]["stock"]}
    return {"cases":result,"route_steps":len(r["advanced"]),"actions":len(r["actions"]),"pixels_read":False}


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label",type=leaf)
    cli.add_argument("case",choices=("full","edge","side"))
    cli.add_argument("version",type=leaf)
    cli.add_argument("sha")
    cli.add_argument("--delta",required=True)
    cli.add_argument("--mode",choices=("live","off"),default="live")
    cli.add_argument("--scheduled",action="store_true")
    a=cli.parse_args()
    checks=isolate.configure()
    checks["scene"]=inputs(a.case)
    raw=source(a.case)
    combined.parse_gd(raw)
    combined.authorize(a.delta)
    base.candidate(a.version,a.sha,a.mode)
    records=read(exact(I/"release"/a.version/"delta.json",I/"release"))["modules"]
    checks["trial"]={p.name:sha(exact(p)) for p in (Path(__file__),HERE/"isolate.py",HERE/"combined.py",HERE/"relay.py",PART)}
    checks["trial"]["generated"]=hashlib.sha256(raw).hexdigest()
    if a.case!="edge":need(any(s.startswith("actors:r04:") for s in records),"require actors r04")
    if a.case!="side":need(any(s.startswith("performance:mix05:") for s in records),"require mix05")
    if a.label=="audit":
        print(checks["trial"])
        return
    job,r=isolate.launch(a,a.case,raw,checks,timeout=360)
    result=inspect(r)
    isolate.close(job,result)
    print("CAPTURE",[(tag,v.get("native",v.get("correct_sides"))) for tag,v in result["cases"].items()])


if __name__=="__main__":
    main()
