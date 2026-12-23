"""Signed domain only. Do not manufacture final mark coordinates from projected peaks."""
from collections import Counter,defaultdict
from pathlib import Path
import json
import sys
import prepare as p
from prepare68 import coordinate
from verify_views05 import eye_rect, corners, encloses, intersection

HASH = "2fee252019e8828daa776f9080131aafc641faadfb08bbecfcda4dee9d65b1ad"
ROOT = p.D/"r08dev78"
FORMAL = {"portrait:kob03h":("portrait:kob08c",0),"portrait:kob07h":("portrait:kob03c",-2)}
OTHER = {"portrait:extra_kob_024","portrait:extra_kob_023_v787"}


def audit():
    actors, identity, resources, _, scope, _, _ = p.baseline()
    index = json.loads(identity["motion/identity/index.json"])
    supplies = json.loads(resources["motion/resources/index.json"])["regions"]
    samples = {r["id"]:r for r in map(json.loads,p.content(p.VERT/"build03-cheek-left.jsonl",HASH).splitlines())}
    assert set(samples)==FORMAL.keys()|OTHER
    assert all(s["side"]==0 and s["classification"]=="retained-two-peaks" for s in samples.values())
    roots = set(json.loads(p.content(p.I/"identity/dependencies-r02.json",
                "4192f3e76d9f5e840555f089b71d704c2ae33f6e686ecb13be7e23d2799c911b"))["roots"])
    profiles = {}
    calls, views = defaultdict(list), defaultdict(list)
    for rel,raw in sorted(identity.items()):
        if "/profile-" in rel:
            profiles.update(json.loads(raw))
        if "/source-" in rel:
            data=json.loads(raw)
            source = Path(rel).stem[7:]
            for scene, rows in data["scenes"].items():
                for site,use,role,n in rows:
                    view=data["views"][n]
                    k=view[0]
                    if k in samples:
                        assert k in FORMAL and not view[11]
                        calls[k].append([source,scene,site,use,role,n])
                        if view not in views[k]:
                            views[k].append(view)
    aliases=index["aliases"].keys()|set(index["aliases"].values())
    assert not aliases & samples.keys()
    assert set(calls)==set(FORMAL) and len(roots)==1310
    for domain in (roots, profiles.keys(), index["actors"].keys(), set(index["art"].values()), set(scope["formal"]["applicable"])):
        assert domain & samples.keys() == FORMAL.keys()
    target=json.loads(p.content(ROOT/"uses.json","e238d1542039f1470cb331529bda936ecbb6731393dca3ad05b0487e98d5b5e3"))
    first=json.loads(p.content(p.TARGET/"report.json","e48387dcc3c49ebc3a55f6ba5213ee45500844c46659d625251e09ebcfca6849"))
    assert OTHER <= set(first["inactive"]) and not (target.keys() & samples.keys())
    face = p.content(p.TARGET/"project"/p.FACE,p.CANDIDATE)
    marks = face.split(b"var mark := Vector4.ZERO\n")[1].split(p.ANCHOR)[0]
    assert all((b'"'+k.encode()+b'"' in marks)==(k in OTHER) for k in samples)
    lids = json.loads(actors["motion/faces/lids.json"])
    joins = json.loads(actors[p.GUIDES])
    windows = json.loads(p.content(p.I/"resources/r02/windows.json",
                         "050d35c48aaeb34079149a9530fad812f20bf9a0b44c3c31d0761169cddc973e"))
    details = {}
    for k,(d,dx) in FORMAL.items():
        rec = samples[k]
        proof = rec["single_sources"]
        assert rec["donor"]==d and lids[k][:4]==[d,1.,dx,0.]
        assert len(joins[k])==len(profiles[k]["facial"]["eyes"])==2
        assert all(e["visible"] and e["blink"] and not e["closed"] for e in profiles[k]["facial"]["eyes"])
        assert profiles[k]["actor_id"]==profiles[d]["actor_id"] and profiles[k]["eligible"] and profiles[d]["eligible"]
        assert proof["open_assets"]=={k:profiles[k]["sha256"]}
        assert proof["closed_assets"]=={d:profiles[d]["sha256"]} and supplies[d][0]==profiles[d]["sha256"]
        box = intersection(eye_rect(profiles[k],lids[k],False,d,profiles),(0,0,*profiles[d]["size"]))
        outer, = (b for owner,kind,b in windows[d] if owner==k and kind=="lid")
        assert encloses(outer,box) and encloses(corners(supplies[d][2:6]),box)
        # The table and fragment coordinates are in the original open portrait,
        # while the original closed component centroid is still in donor pixels.
        closed = [proof["closed"][0]-dx,proof["closed"][1]]
        at = [closed,proof["open"][:2],rec["additional_xy"],rec["original_xy"]]
        margin=min(min(x+dx-box[0],box[2]-x-dx,y-box[1],box[3]-y) for x,y in at)
        assert margin>0.5 and abs(closed[0]-rec["additional_xy"][0])<1
        for frame in ("52","56","65"):
            assert all(a[0]>=224 for a in rec["peaks"][frame])
        assert all(rec["peaks"][f][0][0]<224<=rec["peaks"][f][1][0] for f in ("46","75"))
        details[k]={"donor":d,"target_to_donor":lids[k][1:4],"registered_window":box,
                    "minimum_point_margin":margin,"closed_source_centroid":proof["closed"][:2],
                    "closed_in_target":closed,"open_in_target":proof["open"][:2],
                    "max_roundtrip_error":max(coordinate(view,profiles[k],xy) for view in views[k] for xy in at),
                    "by_source":dict(Counter(r[0]for r in calls[k])),"sites":calls[k]}
    assert len(calls["portrait:kob03h"])==49
    assert calls["portrait:kob07h"]==[["OTV","M01_04","Task860:L760",100705,"character_pose",18]]
    target.update(calls)
    totals = {"keys":len(target),"scenes":len({(q[0],q[1]) for ts in target.values() for q in ts}),
              "calls":sum(map(len,target.values())),"uri_count":sum(v in target for v in index["art"].values()),
              "by_source":dict(Counter(q[0] for ts in target.values() for q in ts))}
    assert (totals["keys"],totals["scenes"],totals["calls"],totals["uri_count"])==(48,201,1241,44)
    return p.encode({"input":HASH,"actors":p.A07,"identity":p.I03,"resources":p.R02,
        "category":"Left cheek source-domain check. No release patch or live measurement.",
        "registered":details,"trial_only":sorted(OTHER),"combined_with_cheek_and_pen":totals})


if __name__=="__main__":
    assert sys.argv[1:] in ([],["--write"])
    raw=audit()
    path=ROOT/"left-domain.json"
    if sys.argv[1:]:
        p.preserve(path,raw)
    assert path.read_bytes()==raw
    print(path.name,p.digest(raw))
