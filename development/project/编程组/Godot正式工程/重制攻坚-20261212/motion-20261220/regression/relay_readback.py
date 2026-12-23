"""Recalculate clock, body, framing, ownership and sample-based sleeve displacements from immutable formal trials."""
from __future__ import annotations
import argparse
from pathlib import Path
import numpy as np
from PIL import Image
from regress import WORK, HERE, exact, read, sha, need, leaf, emit
import readback
import relay

COORDS=(817,493,1018,744)
PIN="b5fad963db1af36b6b034b6e18ed79d7b4de914015322019d1293d20b2c9ae8b"


def pixels(job,filename,images,origin):
    image=exact(job/filename,job)
    need(images[filename]==sha(image),"altered source")
    x,y,w,h=origin
    left,top,right,bot=COORDS
    need(x<=left<=right<=x+w and y<=top<=bot<=y+h,"sleeve ROI")
    with Image.open(image) as f:
        need(f.size==(w,h),"raw frame")
        return np.asarray(f)[top-y:bot-y,left-x:right-x,:3].astype(np.float64)


def sleeve():
    root,report,proof,digest=readback.sealed("cutbase01","duet")
    regions={r["file"]:r["region"] for r in report["timeline"] if r.get("file")}
    first,last=[pixels(root,fn,proof["frames"],regions[fn]) for fn in ("native_0001.png","native_0009.png")]
    offset=last-first
    mask=np.max(np.abs(offset),axis=2)>80
    norm=np.sum((offset**2)[mask])
    need(int(mask.sum())==10055 and norm>0,"sealed reference")
    def coefficient(sample):
        return round(float(np.sum(((sample-first)*offset)[mask])/norm),6)
    return coefficient


def assessment(label,measure):
    parent=exact(WORK/leaf(label),WORK)
    run=read(parent/"run.json")
    case=run["case"]
    need(case in relay.CASES,"supported sample only")
    job,data,proof,digest=readback.sealed(label,case)
    if label=="relay01":need(digest==PIN,"prior failure")
    need(sha(exact(parent/"probe.gd",parent))==run["probe"]==run["checks"]["trial"]["generated"],"probe")
    chapter,start,target,site,duration,*_=relay.CASES[case]
    sample=relay.inputs(case)
    need(run["checks"]["scene"]==sample,"inputs changed")
    for fn,checksum in proof["images"].items():
        need(sha(exact(job/fn,job))==checksum,"retained frame changed")
    need(set(proof["images"])=={r["file"] for g in data["runs"].values() for r in g["frames"] if "file" in r},"frame inventory")
    saved={}
    for key,ticket in data["saved"].items():
        contents={k:ticket.get(k) for k in ("active","site","duration","elapsed","where","background","layers")}
        saved[key]={"ms":contents["elapsed"],"active":contents["active"],"written":ticket.get("written",False),
                    "restored":ticket.get("restored",False),"same_on_disk":all(ticket.get("read",{}).get(k)==v for k,v in contents.items()),
                    "same_after_restore":all(ticket.get("after_wire",{}).get(k)==v for k,v in contents.items())}
    motion={}
    def appearance(row):
        return [row["bg"],sorted([k,n["art"],n["rect"],n["z"],n["order"],n["visible"],n["alpha"]] for k,n in row["layers"].items())]
    direct=data["runs"]["direct"]["frames"]
    anchor,after=appearance(direct[0]),appearance(direct[-1])
    old_voice=next((r["path"].get("voice","") for r in direct if r["where"][-1]==f"line-{target}"),"")
    reported=[c for c in data["cards"] if c["position"][-1]==f"line-{target}" and c["position"][1]==chapter.split(":",1)[1]]
    for segment,take in data["runs"].items():
        frames=take["frames"]
        active=[r for r in frames if r["clock"].get("on") and r["clock"].get("site")==site]
        done=[r for r in frames if not r["clock"].get("on") and r["where"][-1]==f"line-{target}"]
        target_line=[r for r in frames if r["where"][-1]==f"line-{target}"]
        tail=round(done[-1]["ms"]-done[0]["ms"],3) if done else None
        notes=proof["runs"][segment]
        phase=notes.get("clock_and_pages",notes.get("internally_consistent",notes.get("composite_check_when_used"))) if active else None
        positions=[]
        for r in frames:
            if case!="duet" or "file" not in r:continue
            estimate=measure(pixels(job,r["file"],proof["images"],r["crop"]))
            ms=r["clock"]["elapsed"]
            expected=bool(ms>=150 if ms>=0 else r["where"][-1]==f"line-{target}")
            positions.append({"file":r["file"],"frame":r["frame"],"ms":ms,"expected_new":expected,
                              "coordinate":estimate,"at_endpoint":estimate>.95 if expected else estimate<.05})
        desired=250 if case in ("filter","reverse") else 150
        paired=[(r["voice"].get("stream"),r["voice"].get("start")) for r in target_line if r["voice"].get("playing")]
        motion[segment]={"frames":len(frames),"active_frames":len(active),"native_ms":[r["clock"]["elapsed"] for r in active],
              "cut_samples_valid":phase,"both_sides":bool(active and active[0]["clock"]["elapsed"]<desired<=active[-1]["clock"]["elapsed"]),
              "native_duration":all(r["clock"]["duration"]==duration for r in active) if active else None,
              "active_images":[r.get("file") for r in active if "file" in r],
              "tail_ms":tail,"stable_500ms":bool(tail is not None and tail>=500),
              "stable_appearance":bool(done and all(appearance(r)==after for r in done)),
              "no_pending":bool(done and all(not a["pending"] and a["wait"]<=0 for r in done for a in r["actors"])),
              "delayed":[[r["frame"],a["id"],a["target"],round(a["wait"]*1000,3)] for r in done for a in r["actors"]
                         if a["pending"] or a["wait"]>0],
              "after_physical_images":[f["file"] for f in done if "file" in f],
              "new_voice_installs":len(set(paired)),"same_source_if_played":all(r["path"].get("voice")==old_voice for r in target_line if r["voice"].get("playing")),
              "sleeve":positions,"sleeve_endpoints":all(p["at_endpoint"] for p in positions) if positions else None}
    return {"receipt":digest,"candidate":run["version"],"pck":run["pck"],"probe":run["probe"],"case":case,"mode":run["mode"],
            "start":anchor,"end":after,"initial_new_voice":old_voice,"line_cards":len(reported),
            "line_preserved":bool(reported and len({str(x["body"]) for x in reported})==1),
            "saved":saved,"runs":motion,"frames":len(proof["images"]),
            "physical_input":proof.get("physical_input"),"navigation":proof.get("navigation")}


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("out",type=leaf)
    cli.add_argument("labels",nargs="+",type=leaf)
    args=cli.parse_args()
    measure=sleeve()
    rows={k:assessment(k,measure) for k in args.labels}
    data={"roi_xyxy":list(COORDS),"threshold":80,"sleeve_pixels":10055,
          "interpretation":"Old to new RGB projection, excluding low-contrast pixels. No inference of physical blend from a coefficient alone.",
          "references":["cutbase01/duet/native_0001.png","cutbase01/duet/native_0009.png"],"runs":rows,
          "scripts":{p.name:sha(exact(p)) for p in (Path(__file__),HERE/"readback.py",HERE/"relay.py")}}
    output=WORK/(args.out+".json")
    emit(output,data)
    need(read(output)==data,"receipt")
    print(output.name,sha(output))
    for name,row in rows.items():
        print(name,[(tag,v["cut_samples_valid"],v["sleeve_endpoints"],v["stable_500ms"]) for tag,v in row["runs"].items()])


if __name__=="__main__":
    main()
