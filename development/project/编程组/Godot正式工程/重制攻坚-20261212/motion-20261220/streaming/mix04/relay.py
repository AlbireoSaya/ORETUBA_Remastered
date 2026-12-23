"""Load the regression owner's scalar clock observations, never screenshots."""
import argparse
import json
from pathlib import Path
import re
import sys

HOME=Path(__file__).resolve().parent
sys.path.insert(0,str(HOME))
from prepare import ADAPTER, DEST, make, r

TAGS = {"relay01":"combined03","guard06":"combined06"}
PINS = {
    "combined03":"59dcd4cbdac38c1de404040b7582e76f5fc8842eabba068d9221b9ea64d5ea97",
    "combined05":"20e6edbbb970b74e60f5fdf34c23008c4d426b724d9bd3a1a0bdf3ce9014a954",
    "combined06":"4b84f64cb8d2d924f2602aa5750fdac2a164332723049b625e2328a1ad2d3fb1",
}


def validate():
    assert make()==DEST.read_bytes()
    seals={}
    for label,pin in PINS.items():
        folder = r.I/"release"/label
        delta=r.read(folder/"delta.json")
        assert delta["pck"]==pin==r.sha(folder/"Wingless.pck")
        assert delta["diagnostic"] and not delta["publishable"]
        seals[label]={x.stem:r.sha(x) for x in (folder/"seals").glob("*.json")}
    assert seals["combined06"].keys()==seals["combined05"].keys()
    assert {k for k,v in seals["combined06"].items()if v!=seals["combined05"][k]}=={"bridge","performance"}
    assert seals["combined06"]["bridge"]=="d8c4146fa1b99b0d63c3a4fbd0cb1d4e2a7cf37a9f29a86846a44d40c5e6cb85"
    assert seals["combined06"]["performance"]=="1aa04c6a31c807b0fec4745448e8fb1676789c2540565331531d2f0c0eee1de3"
    folder=r.I/"release/combined06/seals"
    assert r.read(folder/"performance.json")["files"][ADAPTER]["sha256"]==r.sha(DEST)
    root=r.HERE.parent/"bridge"
    pins=r.read(folder/"bridge.json")["files"]
    digest=pins["motion/bridge.gd"]["sha256"]
    paths=[root/"project/motion/bridge.gd",*root.glob("history/r05/**/bridge.gd")]
    match=next(p for p in paths if r.sha(p)==digest)
    bridge=match.read_text("utf8")
    lookup=bridge[bridge.index("static func cut_context"):bridge.index("static func watch_stock")]
    assert all(token in lookup for token in [
        'if cut and not _fresh_cut:', "not _accepted", "_accepted_epoch != _host._progress_epoch",
        'not is_same(_accepted_state, _host._state)', 'not _host._age_rating.protected_interval(ref).is_empty()',
        '_host._ui.mode == "快进"', 'not _host._restoring','not _host._applying_route',
        "_host._force_skip_keys.is_empty()", "_host._quick_load_owner == 0", "_paused or _story_paused",
        'ref.source != "OT"', 'state.get("kind") != "action"', 'state.action.get("command") != "ot.stage_approx"',
    ])
    body=DEST.read_text("utf8")
    assert body.count("MotionBridge.cut_context(")==1
    gate=body[body.index("func _pose_context("):body.index("func _bound_pose(")]
    assert gate.index("if restoring:") < gate.index("return context") < gate.index("MotionBridge.cut_context(stage)")
    assert 'for field: String in ["source","scene","step"]:' in gate
    assert 'for field: String in ["epoch","visit_id"]:' in gate
    return {"release":PINS,"bridge":digest,"adapter":r.sha(DEST),"seals":seals}


def evidence(label):
    result=r.I/"regression"/label/"duet/result.json"
    raw=r.read(result)
    assert raw["pin"]==PINS[TAGS[label]] and raw["all_ages"] and raw["case"]=="duet"
    obs={"pin":raw["pin"],"sample":r.sha(result),"source_checks":raw.get("checks",{}),
         "host_ok":raw["ok"],"fast_input":raw.get("fast_accepted"),"saves":{},"runs":{}}
    for slot in ("anchor","early","late","settled"):
        record=raw["saved"].get(slot,{})
        wire=record.get("after_wire",{})
        after=record.get("after",{}).get("clock",{})
        equal=all(wire.get(k)==record.get(k)==record.get("read",{}).get(k)
                  for k in ("active","background","duration","elapsed","layers","owner","site","where"))
        elapsed=record.get("elapsed")
        check=equal and record.get("valid") and record.get("restored") and record.get("written")
        if slot in ("early","late"):
            check=check and record.get("active") and record["duration"]==300 and record["site"]==41348
            check=check and (0<=elapsed<150 if slot=="early" else 150<=elapsed<300)
            check=check and after["elapsed"]==elapsed and after["age"]==elapsed and after["pose"]==record["owner"]
            check=check and after["overlay"] and after["slots"]==["1"] and after["draw"]==int(slot=="late")
        else:
            check=check and not record.get("active") and not after.get("on")
        obs["saves"][slot]={"ok":bool(check),"elapsed":elapsed,"after_elapsed":after.get("elapsed"),
                           "after_phase":after.get("draw"),"after_owner":after.get("pose"),
                           "same_native_fields":equal}
    for key,run in raw["runs"].items():
        if not isinstance(run,dict) or not run.get("frames"):
            continue
        views=run["frames"]
        slots=[]
        failures=[]
        for frame in views:
            c=frame.get("clock",{})
            if c.get("site")!=41348 or not c.get("on"):
                continue
            expected=int(c["elapsed"]>=150)
            identity=c["pose"]==c["index"] and c["slots"]==["1"] and c["age"]==c["elapsed"]
            actual=(c["draw"]==expected and identity and c["duration"]==300 and c["threshold"]==150)
            if not actual:
                failures.append(frame["frame"])
            slots.append([frame["frame"],c["elapsed"],c["draw"],c["pose"],c["physical"]])
        obs["runs"][key]={"n_frames":len(views),"samples":slots,"missed_cut_frames":failures,
                          "close_physical":views[-1].get("clock",{}).get("physical"),"close_keys":views[-1].get("keys"),
                          "seen_before":any(x[1]<150 for x in slots),"seen_after":any(x[1]>=150 for x in slots),
                          "arrived":run.get("target"),"stable":run.get("stable")}
    if label=="relay01":
        assert obs["host_ok"] and all(k["ok"]for k in obs["saves"].values())
        assert obs["runs"]["fast"]["missed_cut_frames"]==[413,414,415,416]
        assert not obs["runs"]["direct"]["missed_cut_frames"]
        assert obs["runs"]["fast"]["samples"][1]==[414,137,137/300,-1,79]
    return obs


def run():
    ap=argparse.ArgumentParser()
    ap.add_argument("label",choices=TAGS.keys())
    mode=ap.add_mutually_exclusive_group()
    mode.add_argument("--save",action="store_true")
    mode.add_argument("--dry",action="store_true")
    ns=ap.parse_args()
    result={"scope":"Physical ownership and shader clocks. No images, audio, control or pixel claims.",
            "pins":validate(),"case":evidence(ns.label)}
    data=(json.dumps(result,sort_keys=True,ensure_ascii=False,separators=(",",":"))+"\n").encode("utf8")
    out=r.TMP/("clock-"+ns.label+".json")
    if ns.save:
        with out.open("xb")as f:
            f.write(data)
    if not ns.dry:
        assert data==out.read_bytes()
        print(ns.label,r.sha(out))
    case=result["case"]
    print("saved",[(k,v["ok"],v["elapsed"])for k,v in case["saves"].items()])
    for name,run in case["runs"].items():
        print(name,len(run["samples"]),run["seen_before"],run["seen_after"],run["missed_cut_frames"],run["close_physical"])


if __name__=="__main__":
    run()
