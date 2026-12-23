"""Single authorised gallery item and independent F1 evidence checks."""
import hashlib
import json
from pathlib import Path

INDEX = "77484ca44f915f04b88344ae6f26a97e0101bcba3e8d18267245e08e7e3f3059"
ITEM = "picture:800x600:edcd2d9f67370abbeba81f0b71ce86ff4d7b9b90b6bc589f8fd63df3422f2f35"
IMAGE = "1bd3a6951c40dad9bedcd257d7e0ba03acdb65e051727ad5d418e420d54378e1"
SEED = {"ot_flags":{"249":1}}
EVENT_PIN = "events:r02:a05ae439e5e369de4919f078a1416e4f0f3d633da5ef10e188ffc348cc9993de"
IDENTITY = ("events","viewer_id","picture","texture","epoch","generation","layer")


def insist(ok, message):
    if not ok:
        raise RuntimeError("gallery/F1 "+message)


def authorized_candidate(game: Path):
    root = game/"formal_data"
    index = root/"gallery-catalog/index.json"
    insist(index.resolve(strict=True)==index and index.drive.upper()=="X:", "catalog location")
    raw = index.read_bytes()
    insist(hashlib.sha256(raw).hexdigest()==INDEX, "catalog identity")
    rows=json.loads(raw)["pictures"]
    allowed=[r for r in rows if any(a=="ot_flags" and str(b)=="249" for a,b in r["gates"])]
    insist(len(allowed)==1 and len(rows)==1159 and allowed[0]["id"]==ITEM, "one flag, one picture")
    row=allowed[0]
    path=f"gallery-catalog/objects/1b/{IMAGE}.png"
    insist(row["image"]=={"size":[800,600],"file":path,"sha256":IMAGE} and row["label"]=="AI_07"
            and row["routes"]==["ai"] and row["gates"]==[["ot_flags",249]], "precise original")
    original=root/path
    insist(original.resolve(strict=True)==original and hashlib.sha256(original.read_bytes()).hexdigest()==IMAGE,
            "asset identity")
    return {"index":INDEX,"id":ITEM,"sha256":IMAGE,"scope":"personal"}


def state(row, start, running):
    insist(row["viewer"] and row["matches"] and not row["busy"] and row["title"]==0 and
            row["scope"]=="gallery" and row["id"]=="cg:ai_07" and row["eyes"]==2 and row["live"]==1 and
            row["panel"] is not running and row["paused"] is not running and row["visible"] is running and
            row["active"]==row["bridge_active"]==int(running) and 0<=row["closure"]<=1 and
            all(row[k]==start[k] for k in IDENTITY), "identity, active count, clock owners or scope")


def audit(help_data):
    insist(help_data["picture"]==ITEM and help_data["sha256"]==IMAGE and help_data["single_variant"] is True,
            "actual picture")
    start,fresh=help_data["starts"]
    state(start,start,True)
    state(fresh,fresh,True)
    previous=help_data["before_close"]
    state(previous,start,True)
    insist(previous["time"]>start["time"] and 0<=fresh["time"]<=.101 and fresh["time"]<previous["time"] and
            start["frame"]<previous["frame"]<fresh["frame"], "fresh clock after closing")
    insist(all(fresh[k]!=start[k] for k in ("layer","viewer_id","picture")), "stale event layer")
    insist(len(help_data["gone"])==2 and all(r["active"]==r["bridge_active"]==r["live"]==0 and
            not r["panel"] and not r["viewer"] and r["scope"]=="gallery" for r in help_data["gone"]),
            "retired viewer")
    trace=help_data["trace"]
    insist(trace and all(a["frame"]<b["frame"] for a,b in zip(trace,trace[1:])), "frame order")
    pairs=help_data["cycles"]
    insist([c["method"] for c in pairs]==["escape","click"], "both keyboard and pointer")
    for cycle in pairs:
        method=cycle["method"]
        pre,first,held,back,later=[cycle[k] for k in ("before","first","held","back","later")]
        for row in (pre,back,later):
            state(row,start,True)
        hold_rows=[r for r in trace if r["phase"]=="paused_"+method]
        insist(len(hold_rows)>=8 and held["frame"]>=first["frame"]+8, "missing protected frames")
        for row in [first,held,*hold_rows]:
            state(row,start,False)
            insist(row["time"]==first["time"] and row["closure"]==first["closure"], "clock under help")
        after=[r for r in trace if r["phase"]=="after_"+method]
        for row in after:
            state(row,start,True)
        # Godot JSON stores rounded timestamps. When the recorded sample lands
        # exactly on 100 ms, require its immediate next draw to pass the same bound.
        limit=held["time"]+.1
        progressed=later["time"]>limit
        if later["time"]==limit:
            progressed=any(a["frame"]==later["frame"] and a["time"]==later["time"] and
                           b["frame"]==a["frame"]+1 and b["time"]>limit
                           for a,b in zip(after,after[1:]))
        insist(0<=first["time"]-pre["time"]<=.101 and 0<=back["time"]-held["time"]<=.201 and
                progressed, "resume advances normally")
        insist(any(r["closure"]>.74 for r in after) and after[-1]["closure"]<.05 and
                all(0<=b["time"]-a["time"]<=.101 for a,b in zip(after,after[1:])), "post-resume blink")
    return len(trace)
