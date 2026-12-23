"""Filter likely deployment sites, pin the ordinary stage, and check the event model offline."""
from pathlib import Path
from collections import Counter
from hashlib import sha256
import json
import argparse
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import prepare as plan
from prepare import r

BASE = "4c4e573d5f5da0a7bb807315208943ed677175373d726f727a6f4e387b5b304a"
LIVE = "59dcd4cbdac38c1de404040b7582e76f5fc8842eabba068d9221b9ea64d5ea97"
OPS = "554013dee7075447bf35c214ac345f980628531f0927fd687b5fcb88bac0dab1"
L = r.I/"release/combined04"
INPUT = r.TMP/"ot-ops-r01.json"
FULL = r.I/"regression/cutlive01/duet/result.json"
STAGE = r.HERE.parent/"actors/project"
CODE = HERE/"project"/plan.ADAPTER


def metadata():
    assert r.sha(INPUT)==OPS
    doc = r.read(INPUT)
    cases = [q for q in doc["rows"] if q["category"]=="single_assignment" and q["kind"]=="cross"]
    assert all(q["helper"]==115772 for q in cases)
    eligible = [q for q in cases if q["new_bound_here"] and q["forward_old_to_new"] and q["same_camera"] and
                q["same_outfit"] and q["new_page_ops"]==["actor"] and q["programs"]]
    assert all(q["changed_slots"]==[q["slot"]] for q in eligible)
    assert len({(q["scene"],q["site"]) for q in eligible})==len(eligible)
    target, = [q for q in eligible if q["scene"]==r.SCENE and q["site"]==41348]
    assert target["old"]["site"]==40940 and target["new"]["site"]==41348
    return {"all_single":len(cases),"narrow_screen":len(eligible),
            "solo":sum(not q["other_slots"] for q in eligible),
            "actors":dict(Counter(q["actor"] for q in eligible)),
            "scenes":dict(Counter(q["scene"] for q in eligible)),
            "note":"Static candidate sites only. Actual current nodes, order and rendition admission are runtime gates."}


def observations():
    sample = r.read(FULL)
    assert sample["pin"]==LIVE and sample["all_ages"] and sample["ok"]
    before = next(c for c in sample["cards"] if len(c["layers"])==2)
    assert before["background"]=="OT:PIC.LPK/bg41e.elg"
    assert [l["z"] for l in sorted(before["layers"],key=lambda x:x["slot"])]==[19,20]
    raw=[]
    for point in sample["timeline"]:
        if not point["overlay"]:
            continue
        assert point["recipe"]=="cross" and point["duration"]==300
        assert point["displayed"]==(0 if point["phase_ms"]<150 else 1)
        actor,=[a for a in point["actors"] if a["character_id"]=="kaz"]
        assert actor["id"]=="portrait:kaz01b" and actor["ready"] and not actor["pose_wait"]
        raw.append([point["phase_ms"],point["displayed"],actor["mouth"],actor["breath"]])
    assert len({x[2]for x in raw})>1 and {x[1] for x in raw}=={0,1}
    assert sample["timeline"][-1]["physical_swap"]==sample["timeline"][0]["physical_swap"]+1
    phases = r.read(r.TMP/"comparison-r01.json")["cases"]["stream04-pair"]["rows"]
    pixels = []
    for trial in phases:
        calls, _, area=trial["click"]["page.viewport"]
        assert calls==2
        pixels.append(area)
    return {"underlay":[l["key"] for l in before["layers"]],"observed_clock_mouth_breath":raw,
            "r04_target_pixels":pixels,"rgba8_equivalent_B":[4*v for v in pixels],
            "note":"Estimated two RGBA8 color buffers only. Runtime video-memory counters are measured separately."}


def invariants():
    base = plan.SOURCE.read_text("utf8")
    direct = CODE.read_text("utf8")
    assert plan.make()==CODE.read_bytes()
    assert r.sha(L/"Wingless.pck")==BASE
    assert r.read(L/"seals/performance.json")["files"][plan.ADAPTER]["sha256"]==r.sha(plan.SOURCE)
    pins = r.read(L/"seals/actors.json")["files"]
    for name in ["motion/actors/hooks.gd","motion/actors.gd","motion/actors/pages.gd","motion/actors/slot.gd",
                 "motion/actors/poses.gd","formal/presentation_stage.gd","formal/chapter01_visual.gd"]:
        assert pins[name]["sha256"]==r.sha(STAGE/name)
    for token in ["func begin_source(", "func _prepare_page(", "func restore(", "func _apply_event(",
                  "func _make_effect_page(", "func _verify_scope(", "func _swap_pose(", "func _filter_bodies("]:
        def body(src):
            return src[src.index(token):].split("\nfunc ",1)[0].strip()
        assert body(base)==body(direct),token
    assert direct.count("port.clock.submit(")==base.count("port.clock.submit(")==1
    assert direct.count("port.clock.after_draw(")==base.count("port.clock.after_draw(")==1
    assert "if _retain_slot(plan,old_page,new_page,recipe)" in direct and '"direct":pure and not restoring' in direct
    assert direct.index("_release_direct(true)") < direct.index("var times: Dictionary")
    assert direct.index("PortraitHooks.drop(old,true)") < direct.index("PortraitHooks.publish_rows(")
    assert direct.index("func _clear_render()->void:\n\t_release_direct(false)")>0
    assert "stage._sprite_data[" not in plan.DIRECT and "stage._sprite_nodes[" not in plan.DIRECT
    assert all(op not in plan.DIRECT for op in ["await ",".load(","get_image(","SubViewport.new()", "create_from_image("])
    return {"base":r.sha(plan.SOURCE),"candidate":r.sha(CODE),"actors":r.sha(L/"seals/actors.json"),
            "release":BASE,"program_scan":OPS,"live03":r.sha(FULL),"r04_metrics":r.sha(r.TMP/"comparison-r01.json")}


def sample_model():
    # Explicit truth table for the expected first sample on each side, not a runtime claim.
    tested=0
    for duration in (151,200,300,500,800,1000):
        for step in (1,8,16,24,32,33,34,40,50,100,147,149,150,151,300,500):
            events=[]
            for elapsed in range(0,duration+step,step):
                draws="physical" if elapsed>=duration else "retained" if elapsed<150 else "temporary"
                events.append((elapsed,draws))
            assert events[-1][1]=="physical"
            assert len([e for e in events if e[1]=="physical"])==1
            assert all(t<150 for t,k in events if k=="retained")
            assert all(t>=150 for t,k in events if k=="temporary")
            assert [("retained","temporary","physical").index(k) for t,k in events] == sorted(("retained","temporary","physical").index(k)for t,k in events)
            tested+=1
    return tested


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--save",action="store_true")
    ns=ap.parse_args()
    out={"metadata":metadata(),"live":observations(),"pins":invariants(),"model_timelines":sample_model()}
    raw=(json.dumps(out,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n").encode("utf8")
    path = r.TMP/"slot-offline-r01.json"
    if ns.save:
        with path.open("xb") as f:
            f.write(raw)
    assert raw==path.read_bytes()
    print(sha256(raw).hexdigest(),out["metadata"]["narrow_screen"],out["model_timelines"])


if __name__=="__main__":
    main()
