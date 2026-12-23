"""Offline scalar and pixel review of immutable handoff08. No game, display or new images."""
from pathlib import Path
import hashlib
import json
import numpy as np
from PIL import Image

import handoff_turns as runner
import handoff_delta as delta
import relay
from regress import F,I,WORK,USER,leaf,exact,read,sha,need,emit

PCK="20ba6bc8f34294987f291fc57b6e70a42f79a160c421a2b8ec8135da3abe9ba5"
DIFF="ce018fa110ebfb05d1ed6aa8c096a777e2c7e90120b4d23b491f3b3ebabc14ce"
FIXED={
    "run.json":"102444c139956ffb295cb58e89c8c507f82d69c33b145ddaf6acf91ba832943b",
    "handoff/partial.json":"e0a1dac3427797f88daf11ced3ff3cfade5cf2eaa37003d169e5f4f53c95f3be",
    "handoff/result.json":"c4f6931eac5584c7c8fec8e61b6401021bad2aee45cf78da407ad8d332a16fb9",
    "handoff/actors-qa.json":"a47f783071e103438e35c16f7b236ac4b2be221152a264be338ed9add5c08040",
    "handoff/seat.json":"84c83d4d239397b5bca2a77313bd3b512593953ddd5b07230a872b6266c571c0",
    "handoff/game.log":"025ac3791a7abc6c9626b6d27c2b71a11e02de2a68844ec6846f272d339e9ff1",
    "handoff/inputs.json":"eb285272a7b8d3f536944b6224fb7cfb8e64f50a4ac4bcca66e39c60173cafa5",
    "handoff/launch.json":"b4f7b3c45e1a4f1dfc48df721f6539714f1238e72053bd7a1259035ca7a5d02d",
}
D=WORK/"handoff08/handoff"
OLD=WORK/"handoff07/handoff"
SLOTS=D/"roaming"/USER/"formal-saves-cleared"
EXPECTED={"otr":({"0:0":"asu02"},{"0:0":"asu02j"}),"filter":({"0":"hiy05h"},{"0":"hiy01m","1":"ten02c"})}
EXPECTED["reverse"]=EXPECTED["filter"][::-1]


def picture(root,file,pins):
    p=exact(root/file,root)
    need(sha(p)==pins[file],"captured image")
    with Image.open(p) as im:
        return np.array(im)[:,:,:3].astype(np.int16)


def projection(mask,a,b,actual):
    ref=a[mask].astype("float64")
    line=b[mask].astype("float64")-ref
    delta=actual[mask].astype("float64")-ref
    coef=float(np.sum(delta*line)/np.sum(line*line))
    residual=np.abs(delta-line*coef)
    return {"new":round(coef,7),"mean_absolute_residual":round(float(residual.mean()),6)}


def references(takes):
    old=read(delta.SUMMARY)["segment"]["otr"]["images"]
    a,b=(picture(OLD,"frame_%03d.png"%q,old) for q in (1,3))
    need(all(sha(D/name)==old[name] for name in ("frame_001.png","frame_003.png")),"OTR reference from 07")
    mask=np.max(np.abs(a-b),axis=2)>80
    body=mask.copy()
    body[840:]=False
    need(mask.sum()==30824 and body.sum()>25000,"contrast")
    ref={"otr":(a,b,mask,body)}
    old1,old2,new1,new2=(picture(D,"frame_%03d.png"%n,takes["filter"]["images"]) for n in (39,41,45,47))
    stable=(np.max(np.abs(old1-old2),axis=2)==0)&(np.max(np.abs(new1-new2),axis=2)==0)
    contrast=np.max(np.abs(old1-new1),axis=2)>80
    shared=stable&contrast
    shared[:180]=False
    shared[750:]=False
    shared[:,:325]=False
    shared[:,980:]=False
    need(shared.sum()==22635,"filter reference")
    ref["filter"]=(old1,new1,shared,None)
    ref["reverse"]=(new1,old1,shared,None)
    return ref


def live_assets(row):
    return {k:v["art"] for k,v in row["layers"].items()}


def valid_shape(view,physical):
    return all(abs(s*1.6-v)<.001 for s,v in zip(view["rect"],physical["rect"],strict=True)) and view["texture"]==physical["texture"]


def check_clock(name,c,origin,target):
    half=150 if name=="otr" else 250
    elapsed=c["elapsed"]
    need(c["on"] and c["overlay"] and c["site"]=={"otr":10972,"filter":3668,"reverse":3864}[name]
         and c["duration"]==2*half and c["threshold"]==half and -1<=elapsed<2*half and
         c["use_new"]==(elapsed>=half),"site and cut clock")
    if name=="otr":
        need(c["from"]==21 and c["to"]==22 and c["slots"]==["0:0"] and not c["fault"] and len(c["dual"])==1,"native 21 to 22")
        pair=c["dual"][0]
        now=(target if elapsed>=half else origin)["layers"]["0:0"]
        need(pair["a"]["viewport"]!=pair["b"]["viewport"] and not pair["match"],"old criteria regression retained")
        for node in (pair["a"],pair["b"]):
            need(node["visible"] and node["own"]==node["alpha"]==1 and not node["echo"] and
                 node["display"]==node["texture"]==now["texture"] and node["rect"]==[172,59,473,541]
                 and valid_shape(node,now),"both independent OTR viewports display selected original")
    else:
        pages=c["filter_pages"]
        need(c["recipe"]=="filter" and c["slots"]==["0"] and c["pose"]==c["index"] and c["index"]>0 and
             c["pages"]==len(pages)==2 and c["backgrounds"]==[2,2],"filter isolation")
        for index,source in enumerate((origin,target)):
            page=pages[index]
            wanted=index==int(elapsed>=half)
            need(page["visible"]==wanted and [k["slot"] for k in page["children"]]==list(EXPECTED[name][index]),"page selection")
            for child in page["children"]:
                surface=child["surface"]
                need(surface["visible"]==wanted and surface["alpha"]==surface["own"]==1 and
                     valid_shape(surface,source["layers"][child["slot"]]),"texture/size/order")
        if elapsed==-1:
            need(c["first"] is None and c["phase"] is None and c["age"]==0 and c["draw"]==0,"pre-clock setup")
        else:
            need(c["first"] is not None and c["age"]==elapsed and c["clock"]-c["first"]==elapsed and
                 abs(c["phase"]-elapsed/500)<.0001 and abs(c["draw"]-c["phase"])<.0001,"filter progress independent of posture")


def segment(case,tag,frames,pictures,reference):
    before,after=EXPECTED[case]
    half=150 if case=="otr" else 250
    active=[f for f in frames if f["clock"].get("on")]
    need(active and [s["frame"] for s in active]==list(range(active[0]["frame"],active[-1]["frame"]+1)),"capture continuity")
    need(live_assets(frames[0])==before and live_assets(frames[-1])==after,"endpoints")
    a,b,mask,body=reference
    weights=[]
    sampled=[]
    for f in active:
        c=f["clock"]
        check_clock(case,c,frames[0],frames[-1])
        sampled.append([f["frame"],c["elapsed"],c["use_new"],c.get("first"),c.get("draw")])
        if not f.get("file"):continue
        pixels=picture(D,f["file"],pictures)
        measure=projection(mask,a,b,pixels)
        need(abs(measure["new"]-int(c["use_new"]))<.025,"high-contrast pixel endpoint")
        measure.update(frame=f["frame"],elapsed=c["elapsed"],file=f["file"])
        if body is not None:
            measure["upper"]=projection(body,a,b,pixels)
            need(measure["upper"]["new"]==int(c["use_new"]) and not measure["upper"]["mean_absolute_residual"],"sleeve area")
        weights.append(measure)
    before_sample=max(w["elapsed"] for w in weights if 0<=w["elapsed"]<half)
    after_sample=min(w["elapsed"] for w in weights if w["elapsed"]>=half)
    first=next(f for f in frames if f["where"]==frames[-1]["where"] and not f["clock"].get("on"))
    tail=[f for f in frames if f["frame"]>=first["frame"]]
    need(all(live_assets(f)==after and not f["clock"].get("on") and
         all(n["visible"] and n["alpha"]==1 for n in f["layers"].values()) and
         all(v["id"]==v["target"] and v["wait"]==0 and not v["pending"] for v in f["actors"])
         and (f["actors"] or f["fast"] and all(n["own"]==1 for n in f["layers"].values())) for f in tail),"no wait, swap back or blank")
    need(tail[-1]["ms"]-first["ms"]>=500,"stable hold")
    setup=[f for f in active if f["clock"]["elapsed"]==-1]
    if setup:
        need(case=="filter" and tag=="fast" and len(setup)==1 and active[0]==setup[0] and
             active[1]["clock"]["elapsed"]==0 and pictures[active[0]["file"]]==pictures[active[1]["file"]],"unstarted frame")
    return {"sampled_frame_ms_new_first_draw":sampled,"weights":weights,"last_old_first_new":[before_sample,after_sample],
            "setup":[f["frame"] for f in setup],"commit_frame":first["frame"],"tail_ms":round(tail[-1]["ms"]-first["ms"],3),
            "fast_original_only":[f["frame"] for f in tail if not f["actors"]],"actors":[v["id"] for v in tail[-1]["actors"]]}


def storage(name,q):
    expected=EXPECTED[name]
    times={f["ticket"]:[f["frame"],f["clock"].get("elapsed")] for f in q["runs"]["direct"]["frames"] if "ticket" in f}
    slots={}
    for mark,record in q["saved"].items():
        fn=exact(SLOTS/(record["slot"]+".a.save"),SLOTS)
        active=record["after_wire"]
        wire=record["read"]
        need(record["restored"] and record["written"] and record["valid"] and
             all(record.get(k)==v for k,v in wire.items()) and wire["where"]==active["where"] and
             wire["background"]==active["background"],"manual save and read")
        resume=name=="otr" and mark in ("early","late")
        need(active["layers"]==expected[int(mark!="anchor")] and wire["layers"]==expected[int(mark!="anchor" and not resume)],"restore target")
        if resume:
            need(all(not f["clock"].get("on") and live_assets(f)==expected[1] for f in q["runs"]["restore-"+mark]["frames"]),"line checkpoint")
        else:
            need(active==wire,"snapshot equality")
        slots[mark]={"slot":record["slot"],"sha":sha(fn),"sample_frame_elapsed":times.get(mark),
                     "written_and_read":wire,"after_restore":active,"same_snapshot":wire==active,
                     "native_line_install":resume}
    return slots


def main():
    need(all(sha(exact(D.parent/k,D.parent))==s for k,s in FIXED.items()),"run inputs")
    job=read(D.parent/"run.json")
    partial=read(D/"partial.json")
    raw=read(D/"result.json")
    launcher=runner.post(D)
    need(job["pck"]==PCK and job["version"]=="combined08" and sha(I/"release/combined08/delta.json")==DIFF and
         sha(D.parent/"probe.gd")==hashlib.sha256(runner.source()).hexdigest() and
         not raw["errors"] and not raw["aborted"] and len(raw["checks"])==55 and all(raw["checks"].values()),"story")
    need(launcher["exit"]==19 and launcher["post_errors"]==["strict-view/coverage"] and
         all(partial[k]==v for k,v in launcher.items()),"independent post")
    old=delta.inspect(D,raw,runner.PIN)
    need(old==partial["assertions"] and [k for k,v in old["checks"].items() if not v]==["otr.pose","filter.pose","post"],"old requirements")
    refs=references(old["takes"])
    evidence={"tool":sha(Path(__file__)),"fixed":FIXED,"version":job["version"],"pck":PCK,"delta":DIFF,
              "process":launcher,"published_checks":old["checks"],"old_all_ok":old["assertions_pass"],
              "entries":raw["entries"],"trial":job["checks"]["trial"],"route_checks":len(raw["checks"]),"story":{}}
    for name in ("otr","filter","reverse"):
        source=relay.inputs(name)
        need(source==job["checks"]["scenes"][name],"actual scene and selection")
        q=read(D/(name+".json"))
        takes=old["takes"][name]
        need(q["released"] and q["fast_accepted"] and all(c["age_ok"] for c in q["cards"]),"release")
        details={"program_and_uses":source,"capture_sha":sha(D/(name+".json")),"frames":q["intervals"],
                 "endpoint_files":takes["images"],"save_read":storage(name,q),"records":{}}
        for tag in ("direct","fast"):
            details["records"][tag]=segment(name,tag,q["runs"][tag]["frames"],takes["images"],refs[name])
        evidence["story"][name]=details
    legacy={}
    original=read(D/"inputs.json")
    for key,baseline in (("slot-09","anchor"),("slot-12","settled")):
        item=raw["prior"][key]
        checkpoint=evidence["story"]["filter"]["save_read"][baseline]
        p=exact(SLOTS/(key+".a.save"),SLOTS)
        need(sha(p)==original["formal-saves-cleared/"+p.name]==job["checks"]["legacy"][p.name],"old bytes")
        need("0.0" in item["wire"]["layers"] and item["new_wire"]["where"]==item["wire"]["where"] and
             item["new_wire"]["layers"]==checkpoint["after_restore"]["layers"] and
             all(live_assets(item[k])==item["new_wire"]["layers"] for k in ("instant","held")),"old aliases")
        legacy[key]={"original":sha(p),"wire":item["wire"],"after_restore":item["new_wire"],
                     "instant":item["instant"]["layers"],"stable":item["held"]["layers"]}
    evidence.update(legacy=legacy,actual_scene_handoffs=True,process_or_post_pass=False,
        measurement={"otr":{"reference":"handoff07 #640 / #642","points":30824,"upper_y_lt_840":26576},
         "filter":{"reference_files":[39,41,45,47],"box_half_open":[325,180,980,750],"points":22635},
         "max_channel_delta_gt":80,"phase_source":"original native clock, not the sentinel first observation",
         "timing_coverage":"all active observations; image measurements only on retained approved regions"})
    out=WORK/"handoff08-review-v1.json"
    if not out.exists():emit(out,evidence)
    need(read(out)==evidence,"sealed receipt")
    print(out.name,sha(out))
    for name,row in evidence["story"].items():
        print(name,row["frames"],[v["last_old_first_new"] for v in row["records"].values()])


if __name__=="__main__":
    main()
