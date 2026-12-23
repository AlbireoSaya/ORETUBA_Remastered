"""Offline join by original package member SHA and clean-host tick phase. Preserve failed observations."""
from pathlib import Path
from regress import F,HERE,I,WORK,PACK,read,sha,need,emit,terminal_ok
from readback import sealed
import cold_case as cc
import cold_edge
import json

SERIES={
    "shader":("a55e844e26fc829274a18544422d52b04fc95f9a818ac8869c85e071b194f5f1",
              "7595ac8c037d677e9467a08abef1b9aad5d3e4516fd8cd00f6f1f905a51cb5ea",
              "9b639b153e729afec1d1b8aea9754d8096def5961b49a3c13acf889032243cbc",""),
    "bridge":(cold_edge.PREFIX,cold_edge.DELTA,cold_edge.PCK,
              "7551372714ad09fd777872c496356ac5891c7a920f423835eb2237d8ffa145cf")
}

def collect(k,parent):
    label="cold"+k+"01"
    seal,meta,pack,aux=SERIES[k]
    d,r,s,h=sealed(label,"cold")
    terminal_ok(read(d/"seat.json"))
    cfg=read(d.parent/"run.json")
    need(h==seal and cfg["pck"]==pack and cfg["files"][PACK]==pack and cfg["probe"]==
         "c04f60d529bfb4ed83799c650f215a96af9dcd8a2f41f7f11e26d0e025ea1901" and
         cfg["checks"]["diagnostic"]==cc.verify(label,k,meta,pack,parent,{cc.SHADER} if k=="shader" else cc.BRIDGE)
         and cfg["checks"]["fixture"]==cc.baseline.SLOT and cfg["checks"]["aux"]==aux,"inputs")
    need(cc.inspect(d,r,k,aux)==s and all(r["checks"].values()),"inspection")
    ticks=[t for t in r["ticks"] if t["op"]=="anchor"]
    u={t["label"]:t for t in ticks}
    active=[t for t in ticks if t["time"]>=u["accepted"]["time"]]
    first=next(t for t in active if t["voice"]["playing"])
    need(len({(t["voice"]["player"],t["voice"]["stream"],t["path"],t["voice"]["offset"])
              for t in active})==1 and all(t["mesh"]==2 for t in active),"same active pair")
    cue=r["loaded"][0]["cue"]
    need(cue["path"]==cc.CUE and cue["position"]==.7459410429000854 and
         u["post-0"]["time"]>u["pre-0"]["time"],"timebase")
    if k=="shader":
        need(s["incomplete"]==["snapshot","restored_offsets"] and first["label"]=="accepted"
             and r["snap"]["position"]==r["loaded"][1]["cue"]["position"]==first["voice"]["seconds"]
             and u["post-0"]["voice"]["seconds"]>4,"shader counterexample")
    else:
        test=r["fixture"]["test"]
        need(not s["incomplete"] and test["ok"] and not test["errors"] and len(test["checked"])==32
             and first["label"]=="deferred-0" and first["bridge"]["mask"]==3 and
             all(t["cue"]["position"]==cue["position"] for t in r["loaded"]) and
             r["snap"]["position"]==cue["position"] and r["fast"]["end"][-1]=="line-424","gated voice")
    frame=lambda key:u[key]["time"]
    return dict(label=label,full_hash=seal,result_hash=sha(d/"result.json"),summary_hash=sha(d/"verified.json"),
                process_exit=0,accepted_to_post_us=frame("post-0")-frame("accepted"),
                cold_pre_to_post_us=frame("post-0")-frame("pre-0"),publish_to_post_us=frame("post-0")-frame("publish"),
                voice_original=cue["position"],first_observed_playing=first["label"],
                first_sampled_position=first["voice"]["seconds"],post_position=u["post-0"]["voice"]["seconds"],
                frame_to_first_positive_sample_us=first["time"]-frame("post-0"),snap_position=r["snap"]["position"],
                rereads=[s0["cue"]["position"] for s0 in r["loaded"]],checks=r["checks"],incomplete=s["incomplete"],
                hot_us=s["points"]["hot"]["post-0"][0],cache_bytes=s["cache"]["bytes"],
                cache_count=s["cache"]["count"],fixture_count=len(r.get("fixture",{}).get("test",{}).get("checked",[])))

def main():
    parent=cc.baseline.candidate(cc.CONFIG)
    need(sha(HERE/"cold_case.py")=="5b4a39be09106ca7258a6c105cdab3ec35e331cfec0340f6b2faddb04578af75"
         and sha(HERE/"cold_edge.py")=="ddfa94eadb6b1a3ef09b54410c072f958283382458b88003410fbc5219ad97b7","observer")
    report=dict(parent=parent,verifier=sha(Path(__file__).resolve()),experiments={k:collect(k,parent) for k in SERIES},
                conditions="two different interventions against the formal 06 parent, not two release trials")
    dest=WORK/"cold-isolation-r01.json"
    if not dest.exists():emit(dest,report)
    need(read(dest)==report,"changed prior")
    print(sha(dest))

if __name__=="__main__":main()
