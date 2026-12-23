"""Check the measured cheek points against the signed story projection.

--write stores one isolated overlay and receipts in I/actors only. No activation.
Without --write the prior evidence and projected bytes must match exactly.
"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import sys
import zipfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "r07"))
from build import A, D, H, I, FACE, SHADER, GUIDES, content, digest, preserve, transform_face
from prepare68 import coordinate
from verify_views05 import pin, requests, eye_rect, intersection, corners, encloses
from assemble import parse_all

TARGET = D / "r08dev77"
EYES = H / "renderer/eyes"
WIDE = EYES / "wide82"
VERT = H / "inspection/eyes/lines/vertical01"
A07 = "6b6a6647bb978c2c8fd7b251bce84118510dbd5ac24734ef79c79647eefeb7b2"
I03 = "57f0908fd8831b31a82073a40720a6dcc5491cc388dae76c2f28d386ef13e6bb"
R02 = "fe14e2dc917ef516405fdb24d6b6a10fda7478800e273735045ffec6550756f4"
SOURCE = "04340ae2b088eaaaa0b1f6c7a9604e390b44e48bca6734eced6ae99f5427d81f"
CANDIDATE = "76d01fd1a2124df0764686b8f9b47e11834cf75846c389ba66b5185a1e06199f"
BLOCK = "0e8450b4723efd2fd891832622daf96ab4510470a35054c7ee8477aaa6142d00"
PROOF = "7f7c1c47956fdd4ecaf555b545fed02e81c8efb925b41f1fe28d453d94a24a53"
MEASURED = "5650128349f9c414f4e1fa89458f142642ce498d0e74d4715af28e91cd93c702"
ANCHOR = b'\t_paint.set_shader_parameter(&"motion_cheek",mark)\n'
PAIR = re.compile(r'\telif key == "(portrait:[a-z0-9_]+)" and _closed == "(portrait:[a-z0-9_]+)":\n'
                  r'\t\tmark = Vector4\((\d+\.\d{2},\d+\.\d{2},\d+\.\d{2},\d+\.\d{2})\)\n')


def encode(obj):
    return (json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()


def baseline():
    a, actors = pin("actors", "r07")
    i, identities = pin("identity", "r03")
    r, resources = pin("resources", "r02")
    assert (a, i, r) == (A07, I03, R02)
    assert (len(actors), len(identities), len(resources)) == (42, 43, 4)
    archive = A / "history/eyes-r07/trial73.zip"
    content(archive, "52a04556d74d21e8a8f6dbdce8df0e6f8e6891f618f38f86db575f68729907c9")
    with zipfile.ZipFile(archive) as z:
        def grab(tail):
            name, = (n for n in z.namelist() if n.endswith("/" + tail))
            return z.read(name)
        trial = grab("wide78/face.gd")
        scope = json.loads(grab("blinkwide73-scope.json"))
        old_report = json.loads(grab("r07dev73/report.json"))
    assert digest(trial) == "20f9b6812729aee52c13a296ebe1ae4761506cc0cbb47e8efc616a5a5d81fe4b"
    assert transform_face(trial) == actors[FACE]
    assert digest(actors[SHADER]) == "99427e0b5604233ffc950e71f9ba7ec7795035da5973b74a88997fae4f3b4b11"
    assert digest(actors[GUIDES]) == "aa0dc5b54b257f5502f7987e17ec83c12f72438afb01640df762a0a572d59a94"
    same = json.loads(content(EYES/"blinkwide76-formal-same.json",
                              "203144bb10382e943c928fb9478be7eae680955496b031e2467a65671264d7f4"))
    previous = json.loads(content(EYES/"blinkwide76-scope.json", same["scope"]))
    assert same["formal_hits"] == [] and same["roots"] == 1310
    assert previous["candidate"][FACE]["after"] == digest(trial)
    assert same["previous"] == "c4aec4ba11217030f97b0d35ea6978813b19c14f44097e84a718e5417f412619"
    return actors, identities, resources, trial, scope, old_report, previous


def insertion(actors, trial, previous, report, observations):
    new = content(WIDE/"face.gd", SOURCE)
    assert report["ink_source"] == MEASURED
    assert report["predecessor"] == {k:v["after"] for k,v in previous["candidate"].items()}
    assert report["source_sha256"] == dict(report["predecessor"], **{FACE:SOURCE})
    assert trial.count(ANCHOR) == new.count(ANCHOR) == 1
    slot = trial.index(ANCHOR)
    extra = new[slot:new.index(ANCHOR)]
    assert len(extra) == 5752 and digest(extra) == report["block_sha256"] == BLOCK
    assert trial[:slot] + extra + trial[slot:] == new
    start = actors[FACE].index(ANCHOR)
    projected = transform_face(new)
    assert projected == actors[FACE][:start] + extra + actors[FACE][start:]
    assert digest(projected) == CANDIDATE
    old_chain = actors[FACE][:start].decode().split("var mark := Vector4.ZERO\n")[1]
    assert not (set(re.findall(r'"(portrait:[a-z0-9_]+)"',old_chain)) & observations.keys())
    lines = extra.decode().splitlines(keepends=True)
    assert len(lines) == 98 and all(x.startswith("\t# ") for x in lines[:2])
    pairs = {}
    for j in range(2,len(lines),2):
        m = PAIR.fullmatch(lines[j]+lines[j+1])
        assert m, j
        key, donor, raw = m.groups()
        info = report["source_mapping"][key]
        assert key not in pairs and donor == info["donor"] == observations[key]["donor"]
        assert list(map(float,raw.split(","))) == info["mark"]
        assert info["row"] in (0,1) and info["level"] == observations[key]["level"]
        assert info["sampled_min_jacobian"] > 0 and info["sampled_clearance"] > 0
        pairs[key] = donor
    assert list(pairs) == report["affected"] and pairs.keys() == observations.keys()
    parse_all({FACE:projected})
    return projected, pairs


def check():
    actors, official, resources, trial, scope, old_report, previous = baseline()
    profiles = {}
    index = json.loads(official["motion/identity/index.json"])
    offer = json.loads(resources["motion/resources/index.json"])
    views, points = defaultdict(dict), defaultdict(list)
    total = 0
    for path, raw in sorted(official.items()):
        if "/profile-" in path:
            block = json.loads(raw)
            assert not profiles.keys() & block.keys()
            profiles.update(block)
        if "/source-" in path:
            source = Path(path).stem[7:]
            data = json.loads(raw)
            for scene, sites in data["scenes"].items():
                for site, use, role, ix in sites:
                    view = data["views"][ix]
                    total += 1
                    if not view[11]:
                        if view not in views[view[0]].values():
                            views[view[0]][(source,ix)] = view
                        points[view[0]].append([source,scene,site,use,role,ix])
    assert total == 24715 and sum(map(len,points.values())) == 24456
    roots = set(json.loads(content(I/"identity/dependencies-r02.json",
               "4192f3e76d9f5e840555f089b71d704c2ae33f6e686ecb13be7e23d2799c911b"))["roots"])
    active = set(scope["formal"]["applicable"])
    assert len(roots) == 1310 and len(profiles) == 1340 and len(active) == 748
    covers = (profiles.keys() | points.keys() | roots | index["actors"].keys() |
              index["aliases"].keys() | set(index["aliases"].values()) | set(index["art"].values()))
    assert not {"portrait:asu_a11x","portrait:asu_g08x"} & covers
    windows = json.loads(content(I/"resources/r02/windows.json",
               "050d35c48aaeb34079149a9530fad812f20bf9a0b44c3c31d0761169cddc973e"))
    lids = json.loads(actors["motion/faces/lids.json"])
    joins = json.loads(actors[GUIDES])
    baseline_checks = requests(actors,profiles,offer)
    bindings = baseline_checks.pop("binding_pairs")
    assert baseline_checks == old_report["donors"]
    evidence = json.loads(content(WIDE/"preflight.json",PROOF))
    rows = [json.loads(line) for line in content(VERT/"build03-cheek-48.jsonl",MEASURED).splitlines()]
    obs = {r["id"]:r for r in rows}
    strong = content(VERT/"build03-cheek-retained21.jsonl",
                     "861fed308892a4c04bd6e16e75157d640407a14178307c6ff46279fc0c5b05dc")
    assert {json.loads(line)["id"] for line in strong.splitlines()} == {k for k,r in obs.items() if r["level"]=="strong"}
    assert len(rows) == len(obs) == 48
    projected, pairs = insertion(actors,trial,previous,evidence,obs)
    hit = roots & pairs.keys()
    inactive = pairs.keys() - hit
    assert hit == set(evidence["formal_intersections"]["formal_root"]) and len(hit)==36
    assert hit <= active and not inactive & covers
    assert set(k for k,v in pairs.items() if k in covers and k in points and k in active and
               k in lids and lids[k][0]==v and "lid" in bindings[k]) == hit
    assert not hit & (index["aliases"].keys() | set(index["aliases"].values()))
    assert all(lids[k][:4]==[d,1,0,0] and k in joins for k,d in pairs.items())
    # Equality to both literals is mandatory. A missing eye supplier returns
    # before _bind_joins. Other portraits using that same donor do not opt in.
    assert b'if _closed.is_empty() and Companion.requires_lid(story_id):\n\t\t\t_hold_eyes()\n\t\t\treturn' in projected
    assert b'if _closed.is_empty():\n\t\treturn\n\tif not _joins_ready:' in projected
    negatives = {k for k in active - hit if k in lids and lids[k][0] in set(pairs.values())}
    assert negatives and not negatives & pairs.keys()
    # Exercise the exact literal pairs parsed from the appended source.
    guard = set(pairs.items())
    supplied = {lids[k][0] for k in hit}
    assert {(k,d) for k in hit for d in supplied | {""} if (k,d) in guard} == {(k,lids[k][0]) for k in hit}
    assert not {(k,lids[k][0]) for k in negatives} & guard
    summary = {}
    examples = {}
    high = 0.0
    for k in sorted(hit):
        d = pairs[k]
        row = profiles[k]
        source = profiles[d]
        record = obs[k]
        calibrated = evidence["source_mapping"][k]
        assert record["classification"] == "retained-two-peaks" and record["side"] == 1
        eyes = [e for e in row["facial"]["eyes"] if e.get("visible") and not e.get("closed") and e.get("blink")]
        assert len(eyes) == len(joins[k]) and 1 <= len(eyes) <= 2
        assert calibrated["row"] == len(eyes)-1  # Only one eye survives on MIY.
        assert row["actor_id"] == source["actor_id"] and row["eligible"] and source["eligible"]
        assert row["size"][1] == source["size"][1]
        a = eye_rect(row,lids[k],False,d,profiles)
        box = intersection(a,(0,0,*source["size"]))
        outer, = (b for owner,kind,b in windows[d] if owner==k and kind=="lid")
        assert encloses(outer,box) and encloses(corners(offer["regions"][d][2:6]),box)
        left,right = calibrated["sampled_bounds_x"]
        assert box[0]+0.5 < left < right < box[2]-0.5
        worst = 0
        distances = []
        for side,index0 in (("source",0),("native",2)):
            cnt,x0,y0,x1,y1,cx,cy = calibrated[side]
            assert cnt>0 and x0<=cx<=x1+1 and y0<=cy<=y1+1
            mark = calibrated["mark"][index0:index0+2]
            point = record["additional_xy" if side=="source" else "original_xy"]
            for xy in ([x0,y0],[x1+1,y1+1],[cx,cy],mark,point):
                distances.append(min(xy[0]-box[0],xy[1]-box[1],box[2]-xy[0],box[3]-xy[1]))
                for view in views[k].values():
                    worst = max(worst,coordinate(view,row,xy))
        assert min(distances)>0.5
        high = max(high,worst)
        summary[k] = {"donor":d, "open_size":row["size"], "closed_size":source["size"],
                      "mark":calibrated["mark"], "effective_lid_box":box, "reach_x":calibrated["sampled_bounds_x"],
                      "min_point_margin":round(min(distances),6), "max_roundtrip_error":worst,
                      "eyes":len(eyes), "level":record["level"], "calls":len(points[k]),
                      "views":len(views[k]),"by_source":dict(Counter(x[0] for x in points[k]))}
        examples[k] = points[k]
    by_source = Counter(x[0] for calls in examples.values() for x in calls)
    scenes = {(x[0],x[1]) for calls in examples.values() for x in calls}
    modes = Counter(v[6] for k in hit for v in views[k].values())
    assert sum(by_source.values())==925 and len(scenes)==161 and modes=={"direct":79,"vita_atlas":6}
    assert all(v[0]==k for k in hit for v in views[k].values())
    all_files = dict(actors)
    all_files[FACE] = projected
    assert [k for k in actors if actors[k]!=all_files[k]] == [FACE]
    report = {
        "condition":"Offline, provisional. Not an engine, visual, independent, or production sign-off.",
        "pins":{"actors":A07,"identity":I03,"resources":R02,"preflight":PROOF,"observation":MEASURED},
        "source":SOURCE, "insert_sha256":BLOCK, "insert_bytes":len(projected)-len(actors[FACE]),
        "formal_before":digest(actors[FACE]), "formal_after":digest(projected),
        "unchanged":len(actors)-1, "shader":digest(all_files[SHADER]), "donors":baseline_checks,
        "registered":len(hit), "inactive":sorted(inactive), "single_eye":sum(v["eyes"]==1 for v in summary.values()),
        "different_width":sum(v["open_size"]!=v["closed_size"] for v in summary.values()),
        "other_active_with_same_donor":len(negatives), "wrong_or_empty_pairs_excluded":len(hit)*len(supplied), "all_roots":len(roots),
        "legacy_uris":sum(v in hit for v in index["art"].values()), "scenes":len(scenes),
        "calls":dict(by_source), "views":dict(modes), "view_registrations":len({(p[0],p[5]) for entries in examples.values() for p in entries}),
        "max_roundtrip_error":high,
        "min_point_margin":min(v["min_point_margin"] for v in summary.values()),
        "levels":dict(Counter(v["level"] for v in summary.values())),
        "projected":summary, "uses_file_sha256":digest(encode(examples))
    }
    return {"project/"+FACE:projected,"uses.json":encode(examples),"report.json":encode(report)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write",action="store_true")
    args = parser.parse_args()
    for rel, data in check().items():
        if args.write:
            preserve(TARGET/rel,data)
        assert (TARGET/rel).read_bytes() == data
        print(rel,len(data),digest(data))


if __name__=="__main__":
    main()
