"""Verify the preflight10 identity, then inspect the two authorized UI captures in memory."""
import argparse
from io import BytesIO
import json
import statistics

from PIL import Image

from baseline import I, REV, digest, read, require, snapshot, unique

PREFLIGHT = "40f2e00735224dd104361c1aea218a0430449d50af13cabb74940a18c8f8bcf6"
PACKAGE = "db386d00557d5171588968603c8d21cf2b1281a7db18f9db33c74b6512cee693"
V = I/"interface-tests"
SHOT = V/"uiint05/flow-return"
REGION = (572,501,615,534)


def plan():
    data = read(V/"preflight10/inputs.json",PREFLIGHT)
    archive = I/"release/combined02"
    delta = read(archive/"delta.json",data["delta"])
    require("flow-return" in data["cases"] and data["revision"]=="combined02" and
            digest(archive/"Wingless.pck")==data["pck"]==delta["pck"]==PACKAGE, "scope")
    require(digest(archive/"seals/title.json")==REV and "title:r01:"+REV in delta["modules"], "title version")
    return dict(preflight=PREFLIGHT,package=PACKAGE,title=REV,region_exclusive_right_bottom=REGION)


def sample(data):
    """RGB values at the corner in an existing screenshot. No resizing, layout or editing."""
    with Image.open(BytesIO(data)) as original:
        require(original.size==(1920,1080) and original.mode in ("RGB","RGBA"), "capture dimensions")
        pix = original.load()
        x0,y0,x1,y1 = REGION
        values = []
        for y in range(y0,y1):
            for x in range(x0,x1):
                r,g,b = pix[x,y][:3]
                values.append((.2126*r+.7152*g+.0722*b,x,y))
        q = statistics.quantiles([v[0] for v in values],n=10,method="inclusive")
        return dict(pixel_count=len(values), rgb_luma_deciles=[round(q[i],2) for i in (0,4,8)],
                    darkest_pixel_xy=list(min(values)[1:]),decile_distance=round(q[8]-q[0],2))


def collect():
    meta = plan()
    read(SHOT.parent/"inputs.json",PREFLIGHT)
    verification = read(SHOT/"verification.json")
    summary = read(SHOT.parent/"summary.json")
    require(summary["cleanup"] and summary["intact"] and verification in summary["cases"]
            and verification["ok"] and verification["private"], "UI receipt")
    r = read(SHOT/"result.json",verification["report"])
    require(digest(SHOT/"seat.json")==verification["seat"] and r["ok"] and r["complete"]
            and r["case"]=="flow-return" and not r["leaks"], "run")
    boot = snapshot(r,"boot")
    require(boot["title"]["title_id"]==boot["painting"]==boot["bridge"]["title_id"]=="hiy09"
            and boot["all_ages"] and not boot["story"] and boot["bridge"]["mode"]=="high"
            and boot["title"]["hz"]==30 and boot["art_visible"] and not boot["title"]["pending"],
            "HIY09 capture scope")
    require(all(r["checks"][k] for k in ("eyes_before_native","eyes_hidden_native","eyes_back_native",
                                        "ticks_boot","art_alignment_boot","transparent_boot","capture_safe_boot",
                                        "capture_safe_native_view","image_boot","image_native_view")), "capture checks")
    ms,frame,before,after = r["title_changes"][0]
    require(before=="" and after=="hiy09" and ms<=boot["ms"] and frame<=boot["frame"], "first observed title")
    shots={}
    for key in ("boot.png","native_view.png"):
        path = SHOT/key
        require(key in r["screens"] and digest(path)==verification["screens"][key], key)
        shots[key] = dict(sha256=verification["screens"][key],**sample(path.read_bytes()))
    focus = [p[0] for p in r.get("simulated_title_focus",[]) if p[1]=="boot"]
    return dict(**meta, result=verification["report"],summary=digest(SHOT.parent/"summary.json"),
                first_observed_post_ms=ms, post_number=frame, window_has_focus=r["window_has_focus"],
                simulated_focus_ms=focus, focus_signal_to_visible_ms=(ms-unique(focus)) if focus else None,
                snapshot_ms=boot["ms"],snapshot_frame=boot["frame"], clock=boot["title"]["clock"],
                pre_photo_clock=boot["clock_after"]["clock"], decoded=boot["resources"]["decoded"],
                changes=r["title_changes"], shots=shots)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan",action="store_true")
    args = parser.parse_args()
    print(json.dumps(plan() if args.plan else collect(),ensure_ascii=False,indent=2))
