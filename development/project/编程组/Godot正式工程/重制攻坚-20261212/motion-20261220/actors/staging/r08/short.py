"""Extend the isolated #77 projection by the ten story-reachable #78 eye rows."""
from collections import Counter, defaultdict
from pathlib import Path
import argparse
import json
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import prepare as p
from prepare64 import f, projected
from prepare68 import coordinate
from build import A, D, H, I, FACE, GUIDES, SHADER, digest, content, preserve
from assemble import parse_all
from verify_views05 import requests

FIX = "37445c19edb7b76736d17e3783c7f8c3e93ec2c1075184aa7545f49ba059f140"
SHORT = "41750f267183483f45e704fa5fba4583336b17c8983e30689b820abe01df28fc"
EXPECTED = {"portrait:"+x for x in ("kin02","kin02g","kin02i","kin02n","kin03","kin03f",
                                    "kin03g","kin03i","kin03n","kob04d")}
ASU = {"portrait:asu_a11x","portrait:asu_g08x"}
KEEP = {"portrait:ari01f","portrait:min01i"}
ANCHOR = b"const OPEN_PEN_DATA := {\n"
END = b"\n}\nvar _pen_live := false\n"
OUTPUT = D/"r08dev78"


def opened(raw):
    assert raw.count(ANCHOR) == raw.count(END) == 1
    body = raw.split(ANCHOR,1)[1].split(END,1)[0]
    pairs = {}
    for line in body.splitlines():
        if not line.strip() or line.lstrip().startswith(b"#"):
            continue
        key, value = next(iter(json.loads(b"{" + line.strip().removesuffix(b",") + b"}").items()))
        assert key not in pairs
        pairs[key] = value
    return pairs


def check_inputs():
    fix = json.loads(content(H/"eye_natural_sight/fix/short03.json",FIX))
    assert fix["confirmed"] and fix["report"] == "scope-short03"
    content(H/"eyes_audit/scope-short03/manifest.json",fix["pin"])
    assert {x["id"] for page in fix["pages"] for x in page["findings"] if x["severity"]=="fix"}==EXPECTED
    assert {x["id"] for page in fix["pages"] for x in page["findings"] if x["severity"]=="check"}==KEEP
    assert {i for page in fix["pages"] for i in page["seen"]}==set(range(1,25))
    samples = {o["id"]:o for o in map(json.loads,content(p.VERT/"build03-short12.jsonl",SHORT).splitlines())}
    assert set(samples)==EXPECTED|KEEP
    actors, identity, res, _, scope, baseline, _ = p.baseline()
    previous = content(p.TARGET/"project"/FACE,p.CANDIDATE)
    proposals = p.check()
    assert proposals["project/"+FACE]==previous
    proof = json.loads(content(p.TARGET/"report.json",digest(proposals["report.json"])))
    shared = json.loads(content(p.TARGET/"uses.json",proof["uses_file_sha256"]))
    assert set(shared).isdisjoint(EXPECTED|ASU|KEEP)
    assert opened(previous)==opened(actors[FACE]) and set(opened(previous)).isdisjoint(EXPECTED)
    assert EXPECTED<=set(scope["formal"]["applicable"])
    index = json.loads(identity["motion/identity/index.json"])
    assert not ASU & (index["actors"].keys()|index["aliases"].keys()|set(index["aliases"].values())|set(index["art"].values()))
    owners = {}
    uses = defaultdict(list)
    views = defaultdict(list)
    for key, raw in sorted(identity.items()):
        if "/profile-" in key:
            owners.update(json.loads(raw))
        if "/source-" in key:
            src = Path(key).stem[7:]
            data = json.loads(raw)
            for scene, steps in data["scenes"].items():
                for site, use, role, n in steps:
                    view = data["views"][n]
                    name = view[0]
                    assert name not in ASU
                    if not view[11] and name in EXPECTED:
                        uses[name].append([src,scene,site,use,role,n])
                        if view not in views[name]:
                            views[name].append(view)
    assert not ASU & owners.keys() and set(uses)==EXPECTED
    assert not (EXPECTED & (index["aliases"].keys()|set(index["aliases"].values())))
    assert sum(x in EXPECTED for x in index["art"].values())==10
    lids = json.loads(actors["motion/faces/lids.json"])
    joins = json.loads(actors[GUIDES])
    check = requests(actors,owners,json.loads(res["motion/resources/index.json"]))
    suppliers = check.pop("binding_pairs")
    assert check==proof["donors"]==baseline["donors"]
    annotated = {}
    for k in sorted(EXPECTED):
        sample = samples[k]
        donor = sample["donor"]
        row = owners[k]
        assert k in joins and "lid" in suppliers[k] and lids[k][:4]==[donor,1,0,0]
        if isinstance(joins[k],dict):
            assert "cover" in suppliers[k] and joins[k]["cover"][3]==donor
        for key in [k,donor]:
            assert sample["source_check"][key]["assets"][key]==owners[key]["sha256"]
            assert owners[key]["actor_id"]==row["actor_id"] and owners[key]["eligible"]
        eyes = row["facial"]["eyes"]
        assert len(eyes)==2 and all(s["visible"] and s["blink"] and not s["closed"] and s["side"]==i for i,s in enumerate(eyes))
        x,y0,y1 = sample["source"]
        drift = max(coordinate(view,row,[cx,y]) for view in views[k]
                    for cx in (x,sample["source_px_float"]) for y in (y0,y1))
        annotated[k] = {"size":row["size"],"side":sample["side"],"observed":sample["source"],"donor":donor,
                        "source_px":sample["source_px_float"],"max_site_error":drift,
                        "cover":joins[k]["cover"][0] if isinstance(joins[k],dict) else "",
                        "views":len(views[k]),"uses":len(uses[k])}
    assert {k for k,r in annotated.items() if r["cover"]}=={"portrait:kin02n","portrait:kin03n","portrait:kob04d"}
    all_uses = dict(shared,**uses)
    by_source = Counter(u[0] for items in uses.values() for u in items)
    scenes = {(u[0],u[1]) for items in all_uses.values() for u in items}
    assert sum(by_source.values())==266 and sum(map(len,all_uses.values()))==1191 and len(scenes)==183
    assert sum(map(len,views.values()))==27
    return actors, previous, owners, views, all_uses, annotated, by_source



def validate_rows(rows,owners,views,details):
    assert set(rows)==EXPECTED
    highest = 0.0
    for key, pack in sorted(rows.items()):
        donor,w,h,first,width,table = pack
        rec = details[key]
        owner = owners[key]
        assert donor == rec["donor"] and [w,h] == rec["size"] == owner["body"]["size"]
        assert len(table)==2 and not table[1-rec["side"]] and table[rec["side"]]
        assert all(type(x) is int for x in (w,h,first,width))
        assert 0<=first<=w-width and 2<width<=640
        # None of the calibrated sockets of older shapes can be entered by an alias.
        assert first not in (994,1389) and width != 198
        assert (first,width) not in {(299,189),(265,211),(508,36),(356,193)}
        columns = []
        for side, lane in enumerate(table):
            assert len(lane)%5 == 0 and all(type(x) is int for x in lane)
            prev=first
            for off in range(0,len(lane),5):
                x,top,bottom,weight,hold = lane[off:off+5]
                assert prev < x < first+width-1 and 0<top<bottom<10*h
                assert 0<=weight<=255 and 0<=hold<h
                prev=x
                if not weight:
                    continue
                columns.append((side,x,top/10,bottom/10,hold))
                amount = f(weight/255)
                for y in (top/10,bottom/10,hold):
                    for share in (1.,.375,.0625):
                        mix = f(amount*share)
                        if mix > .001:
                            seen = f(f(f(y*amount)*share)/mix)
                            highest = max(highest,abs(seen-y))
        assert columns
        checks = [projected(view,pack,owner,columns) for view in views[key]]
        rec.update(first=first,width=width,columns=len(columns),upload_bytes=width*2*16,
                   max_ink_error=max(a for a,_ in checks), max_column_error=max(b for _,b in checks))
    assert highest < .001
    return highest


def summarize():
    actors, previous, owners, views, uses, details, counts = check_inputs()
    output = {"short03":FIX,"sheet":SHORT,"actors":p.A07,"identity":p.I03,"resources":p.R02,
              "cheeks":p.CANDIDATE,"scripted_calls":sum(map(len,uses.values())),
              "scenes":len({(x[0],x[1]) for seq in uses.values() for x in seq}),
              "new_views":sum(map(len,views.values())), "new_uses":dict(counts), "items":details,
              "resting":sorted(KEEP), "trial_only":sorted(ASU), "shader":digest(actors[SHADER]),
              "formal_uses_sha256":digest(p.encode(uses))}
    return actors,previous,owners,views,uses,output


def trial_evidence(uses):
    folder = H/"eyes_audit/scope-cheek77"
    receipt = "db6a82976901cfef91415c4106d0d418874d9a28758125fd2a2c797fff466233"
    package = json.loads(content(folder/"manifest.json",receipt))
    stats = json.loads(content(folder/"summary.json", package["outputs"]["summary.json"]))
    assert stats["control_changed"] == 0
    rows = [json.loads(rec) for rec in content(folder/"measurement.jsonl",
            package["outputs"]["measurement.jsonl"]).splitlines()]
    assert len(rows)==48 and not any(r["signal"] for r in rows)
    assert {x["id"] for x in rows} & uses.keys()==uses.keys()-EXPECTED
    checks = []
    for item in rows:
        if item["id"] not in uses:
            continue
        for frame in ("52","56","65"):
            above, below = item["new"][frame]
            assert above[0]<224<=below[0]
            checks.append((above[0],below[0]))
    assert len(checks)==108
    return {"manifest":receipt, "trial_only_point_pairs":len(checks),
            "control_changed":stats["control_changed"],
            "top_peak_max":max(x[0] for x in checks), "bottom_peak_min":min(x[1] for x in checks)}


def project(folder,sha,actors,previous,owners,views,report):
    assert re.fullmatch(r"wide[0-9]+",folder) and re.fullmatch(r"[a-f0-9]{64}",sha)
    path = p.EYES / folder / "face.gd"
    assert path.resolve().is_relative_to(p.EYES.resolve())
    raw = content(path,sha)
    old = opened(previous)
    source = opened(raw)
    assert all(source[k]==v for k,v in old.items())
    assert set(source)-old.keys() in (EXPECTED,EXPECTED|ASU)
    assert not set(old) & EXPECTED
    selected = {k:source[k] for k in sorted(EXPECTED)}
    error = validate_rows(selected,owners,views,report["items"])
    insert = "".join('\t"'+k+'": '+json.dumps(row,separators=(",",":"))+',\n'
                     for k,row in selected.items()).encode()
    offset = previous.index(ANCHOR)+len(ANCHOR)
    candidate = previous[:offset] + insert + previous[offset:]
    assert opened(candidate)==old|selected
    assert candidate.replace(insert,b"")==previous and len(insert)>0
    assert candidate.count(ANCHOR)==1 and candidate.count(p.ANCHOR)==1
    assert not any(('"' + k + '"').encode() in insert for k in KEEP|ASU)
    assert b'if _eyes != 2 or _closed.is_empty() or _fringe_status == "held" or not OPEN_PEN_DATA.has(key):' in candidate
    assert b'if pack[0] != _closed or size != Vector2(pack[1],pack[2]):' in candidate
    assert b'var image := Image.create(width,2,false,Image.FORMAT_RGBAF)' in candidate
    assert all(k not in opened(actors[FACE]) for k in EXPECTED)
    parse_all({FACE:candidate})
    report.update(sha256=digest(candidate), trial=sha, folder=folder, insert_sha256=digest(insert),
                  insert_bytes=len(insert), prior_tables=len(old), selected_tables=len(selected),
                  same_bytes_other_members=len(actors)-1, max_weight_error=error,
                  largest_new_pen=max(o["upload_bytes"] for o in report["items"].values()),
                  highest_prior_pen=max(2*v[4]*16 for v in old.values()))
    return candidate


def check(folder=None,sha=None):
    actors,previous,owners,views,uses,report = summarize()
    report["test_only"] = "Offline alignment and trial evidence. No formal run or approval."
    report["cheek_measurements"] = trial_evidence(uses)
    output = {"domain.json":p.encode(report),"uses.json":p.encode(uses)}
    if folder:
        output["project/"+FACE] = project(folder,sha,actors,previous,owners,views,report)
        output["report.json"] = p.encode(report)
    return output


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write",action="store_true")
    cli.add_argument("--source",nargs=2,metavar=("FOLDER","SHA256"))
    args = cli.parse_args()
    for key,raw in check(*(args.source or [])).items():
        if args.write:
            preserve(OUTPUT/key,raw)
        assert (OUTPUT/key).read_bytes()==raw
        print(key,len(raw),digest(raw))


if __name__=="__main__":
    main()
