"""Bind the skin delta to integrated files and count each actual QA sample once."""
import csv
import json
from pathlib import Path
import re
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import ROOT, SHA, LIGHT, STORY, EVENTS, VERSIONS, build, digest, write_json
from measure import NEW, OLD, frames, align, result, compare

I = ROOT.parent / "integration"


def read(path, sha=None):
    raw = path.read_bytes()
    if sha:
        assert digest(raw) == sha, path
    return json.loads(raw)


def owner(version):
    src = read(I/version/"manifest.json")["sources"]
    name, = [p for p in src if p.startswith("skin/") and p.endswith("/edits.json")]
    return name.split("/")[1]


def integration(version):
    skin = owner(version)
    build(skin)
    m = read(I/version/"manifest.json")
    assert m["base_manifest"] == SHA
    folder = I/version/"project/motion/events"
    delta = read(I/version/"delta.json", m["delta_sha256"])
    slots = {int(s) for s, v in delta["owners"].items() if "skin" in v}
    assert slots == set(VERSIONS[skin]) | {547, 550}
    for name, sha in m["sources"].items():
        if name.startswith("skin/"):
            assert digest((ROOT.parent/name).read_bytes()) == sha
    for edit in read(ROOT/skin/"edits.json"):
        for name in edit["files"]:
            shader = (folder/name).read_bytes()
            assert digest(shader) == m["files"]["motion/events/"+name]
            assert shader.decode().count(edit["after"]) == 1
    old = read(EVENTS/"index.json")["items"]
    index = read(folder/"index.json", m["files"]["motion/events/index.json"])["items"]
    atlas = (ROOT/skin/"project/motion/events/iris.bin").read_bytes()
    with (folder/"iris.bin").open("rb") as f:
        for name, piece in read(ROOT/skin/"patch.json").items():
            entry = index[name]["iris_patch"]
            assert entry == dict(old[name]["iris_patch"], digest=piece["digest"])
            assert entry == dict(piece, offset=entry["offset"])
            f.seek(entry["offset"])
            block = f.read(entry["bytes"])
            assert block == atlas[piece["offset"]:piece["offset"]+piece["bytes"]]
            assert digest(block) == entry["digest"] == delta["signatures"]["atlas"][name]
    return skin, slots, delta


def summarize(rows, samples):
    all_eyes = [e for key in sorted({(r["实拍目录"], r["实拍标签"]) for r in rows}) for e in samples[key]]
    pairs = [e for e in all_eyes if e["reference"]]
    scored = [e for e in pairs if e["columns"]]
    stats = dict(entries=len(rows), slots=len({r["槽位"] for r in rows}),
                 observations=len({(r["实拍目录"], r["实拍标签"]) for r in rows}),
                 eyes=len(all_eyes), pairs=len(pairs), measured=len(scored),
                 columns=sum(e["columns"] for e in scored))
    for p, pose in enumerate(("half", "closed")):
        if not scored:
            continue
        x = np.array([[e[key][p][0] for key in ("before", "after")] for e in scored])
        sign = np.sign(x[:, 1] - x[:, 0])
        stats[pose] = dict(medians=np.median(x, axis=0).round(5).tolist(),
                           improved=int((sign < 0).sum()), unchanged=int((sign == 0).sum()),
                           higher=[[e["tag"], e["eye"]] for e, s in zip(scored, sign) if s > 0])
    lit = [e["lighting"] for e in pairs if "lighting" in e]
    if lit:
        for key in ("stable", "detail"):
            stats[key] = [sum(e[key][0] for e in lit), max(e[key][1] for e in lit)]
        stats["max_mean_rgb_7x7"] = max(e["max_mean_rgb_7x7"] for e in lit)
    return stats


def guard(job, shot, e):
    """Track two regressions found on the pilot, using their original coordinates."""
    slot, eye, tag = e["slot"], e["eye"]-1, e["tag"]
    old = OLD/e["reference"]
    before = result(old)[0]["samples"][e["original"]]
    assert all(shot[k] == before[k] for k in ("open", "id", "geometry", "group", "shader", "source", "name", "owners"))
    if (slot, eye) not in {(550, 0), (1079, 1)}:
        return None
    a, b, box = align(frames(old, e["original"], eye), frames(NEW/job, tag, eye))
    if slot == 550:
        g = shot["geometry"]
        x = (np.arange(box[2])+.5+box[0]-g[0])*g[4]/g[2]
        assert (x >= 554).any() and np.array_equal(a[:, :, x >= 554], b[:, :, x >= 554])
        return dict(outer_columns=int((x >= 554).sum()), frames=len(a), max_rgb=0)
    if job.startswith("gallery"):
        for t, y, x in ((7, 39, 127), (3, 76, 104)):
            assert np.array_equal(a[t, y, x], b[t, y, x])
        return dict(tip_89=b[7, 39, 127].tolist(), tip_32=b[3, 76, 104].tolist())


def verify(version):
    assert re.fullmatch("r[0-9]{2}", version)
    skin, slots, delta = integration(version)
    meta = read(I/"coverage"/(version+"-定相核对.json"))
    assert meta["version"] == version and meta["manifest"] == digest((I/version/"manifest.json").read_bytes())
    table = I/"coverage"/(version+"-定相核对.tsv")
    assert digest(table.read_bytes()) == meta["table_sha256"]
    with table.open(encoding="utf-8-sig") as f:
        rows = [r for r in csv.DictReader(f, delimiter="\t") if int(r["槽位"]) in slots]
    assert slots == {int(r["槽位"]) for r in rows}
    samples, reports, checks = {}, {}, {}
    gallery = {int(r["槽位"]) for r in rows if r["类型"] == "鉴赏"}
    assert gallery == slots-set(STORY)
    for r in rows:
        job, tag, rev = r["实拍目录"], r["实拍标签"], r["证据版本"]
        if job not in reports:
            revskin = owner(rev)
            path = ROOT/"evidence"/(revskin+"-"+job+".json")
            data = read(path)
            assert compare(job, revskin) == data
            assert meta["jobs"][job]["pack"] == data["pck"]
            assert meta["jobs"][job]["complete"] == data["complete"]
            reports[job] = dict(skin=revskin, integrated=rev, pack=data["pck"], report=digest(path.read_bytes()))
            for e in data["records"]:
                samples.setdefault((job, e["tag"]), []).append(e)
        sample = samples[job, tag]
        assert len(sample) == int(r["眼数"]) and reports[job]["integrated"] == rev
        shot = result(NEW/job)[0]["samples"][tag]
        assert shot["open"] == r["睁眼及回睁整帧摘要"]
        for e in sample:
            assert e["slot"] == int(r["槽位"]) and e["program"] == r["实际着色器"]+".gdshader"
            assert bool(e["reference"]) == (r["睁眼与07"] == "一致")
            if e["reference"]:
                g = guard(job, shot, e)
                if g:
                    checks[job+"/"+tag] = g
    summary = dict(version=version, skin=skin, slots=len(slots), manifest=meta["manifest"],
                   table=meta["table_sha256"], jobs=reports, guards=checks)
    for label, mode in (("gallery", "鉴赏"), ("story", "剧情")):
        chosen = [r for r in rows if r["类型"] == mode]
        summary[label] = summarize(chosen, samples)
        summary[label+"_light"] = summarize([r for r in chosen if int(r["槽位"]) in LIGHT], samples)
        only = [r for r in chosen if delta["owners"][r["槽位"]] == ["skin"] and int(r["槽位"]) not in {547, 550, 1080}]
        summary[label]["shader_only_rgb_max"] = max(max(e["max_rgb"]) for r in only
            for e in samples[r["实拍目录"], r["实拍标签"]] if e["reference"])
    return summary


if __name__ == "__main__":
    if not (__debug__ and sys.dont_write_bytecode):
        raise SystemExit("Use python -B -I -X utf8")
    report = verify(sys.argv[1])
    write_json(ROOT/"evidence"/("verified-"+sys.argv[1]+".json"), report)
    print(json.dumps(report, ensure_ascii=False))
