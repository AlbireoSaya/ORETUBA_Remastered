"""OT numeric keys. Static input counts and scalar evidence from handoff07."""
import argparse, collections, json, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
import report as r
pins={}
def fixed(p,sha):
    assert r.sha(p)==sha,p
    pins[p.name]=sha
    return r.read(p)

def run():
    root=r.I/"metrics/base01-pair/host/formal_data"
    folder=root/"执行稿/r07"
    manifest=fixed(folder/"manifest.json","7471d9d09bde0336a5f4d36472a1c8caad5728f05de3de4a237e951b1fd98f69")
    trace=fixed(r.I/"regression/handoff07/handoff/filter.json","dca237f1d7be6ffc0064a536fc28c4261869a197686fcf2f7f0684b6dbd90db3")
    cues=fixed(root/"presentation-ot-approx-cues-v1.json","918e9901f856c9762a7ecebb8a9933e36818e47ee813bac7b6cd51c2c9a3c9e7")
    approx={x["scene"]:{row["id"]:row["span_id"] for row in x.get("approx_suppress",[])} for x in cues["scenes"]}
    ops={"stage.sprite_show","stage.sprite_move","stage.sprite_place","stage.sprite_z","stage.sprite_remove",
         "stage.layer_show","stage.layer_remove","stage.cutin"}
    commands=collections.defaultdict(collections.Counter)
    buckets=collections.defaultdict(collections.Counter)
    names=collections.defaultdict(set)
    example={}
    legacy={}
    for m in manifest["scenes"]:
        p=folder/m["file"]
        assert r.sha(p)==m["sha256"]
        src=m["source"]
        scene=m["scene"]
        for i,s in enumerate(r.read(p)["steps"]):
            cmd=s.get("command")
            if cmd not in ops: continue
            args=s["args"]
            key=args.get("slot")
            assert type(key) is int
            assert (key==-1)==(cmd=="stage.sprite_remove" and args.get("all",False))
            names[src].add(scene)
            commands[src][cmd]+=1
            if src!="OT": continue
            scope="clear_all" if key==-1 else "extra" if key>5 else "native"
            assert -1<=key<=18
            buckets[scope][cmd]+=1
            names[scope].add(scene)
            if s["id"] in approx.get(scene,{}):
                buckets["conditionally_omitted_"+scope][cmd]+=1
                names["conditionally_omitted_"+scope].add(scene)
            if scope!="native":
                example.setdefault(scope+" "+cmd,dict(scene=scene,step=s["id"],slot=key))
            if scene=="s02_13b.sob" and i==10:
                assert args["slot"]==0 and s["media"]["product_asset"].endswith("chr__hiy05i.png")
                assert args["z"]==11 and args["canvas"]==[1920,1080]
                legacy=dict(step=s["id"],position=i,rect=args["rect"],slot=key,pose="portrait:hiy05i",
                    z=args["z"],conditional=approx[scene][s["id"]])
    assert sum(map(lambda c:sum(c.values()),commands.values()))==26442
    assert sum(buckets["native"].values())==16650 and sum(buckets["extra"].values())==310
    assert legacy["conditional"].endswith(":1596")
    assert any(item[0][2]==legacy["step"] for item in trace["path"])
    samples=[]
    texture=trace["runs"]["direct"]["frames"][0]["layers"]["0.0"]["texture"]
    for kind,run in trace["runs"].items():
        for frame in run["frames"]:
            if frame["frame"] not in (1113,1114,1123,1137,1169): continue
            assert {"0.0","0"}<=frame["layers"].keys()
            if kind=="direct":
                assert "0.0" in {x["key"] for x in frame["actors"] if x["id"]==legacy["pose"]}
            extra=frame["layers"]["0.0"]
            assert extra["texture"]==texture
            assert extra["z"]==11 and extra["visible"] and extra["alpha"]==1.0
            # Current 4:3 stage centres the 1920x1080 logical canvas.
            x,y,w,h=legacy["rect"]
            assert max(abs(a-b) for a,b in zip(extra["rect"],[x*2/3,120+y*2/3,w*2/3,h*2/3]))<0.01
            samples.append(dict(frame=frame["frame"],run=kind,keys={x["key"]:x["id"] for x in frame["actors"]},
                site=frame["clock"]["site"],pose=frame["clock"]["pose"],legacy_rect=extra["rect"],legacy_texture=texture))
    assert len(samples)==5
    dep=r.read(r.TMP/"settled-r01.json")["dependencies"]
    pins["formal/presentation_stage.gd"]=dep["formal/presentation_stage.gd"]
    for file,line in [("ot_approx_stage_host.gd","if not str(key).is_valid_int():continue"),("session.gd","_approx_completed.get(span_id) == _visit_id"),("session_cues.gd","span_step[SPAN_SKIP] = span_suppressed[id]")]:
        p=r.I/"base/project/formal"/file
        assert line in p.read_text("utf8")
        pins[file]=r.sha(p)
    return dict(inputs=pins,manifest_scenes=len(manifest["scenes"]),scene_counts={k:len(v) for k,v in names.items()},
        all_commands=commands,OT=buckets,negative_controls=example,matched=legacy,samples=samples,
        scope="Commands in r07 JSON, including conditional replacements. Not counts of reached actions or faults. Stored names such as '0.0' are not evidence of a new numeric slot request.")
if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--save",action="store_true")
    args=ap.parse_args()
    doc=run()
    dest=r.TMP/"slot-alias-r01.json"
    raw=(json.dumps(doc,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode("utf8")
    if args.save:
        with dest.open("xb") as f: f.write(raw)
    if dest.exists():
        assert dest.read_bytes()==raw
        print(dest.name,r.sha(dest))
    print(doc["scene_counts"],dict(doc["OT"]))
