"""Check a pinned library overlay against adapter r02. No engine launch or image access."""
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
import argparse
import json
import re
import sys

HERE = Path(__file__).resolve().parent
ADAPTER = HERE.parent
Q = ADAPTER.parent
ROOT = ADAPTER.parents[5]
TEMP = ROOT / "临时/Wingless-Assets-20261219"
R02 = "bb57c6e99e718e34807dd0eb525ea7eaa40690c21f04b0cc521eadf98ab1dd94"
PHASE = "ddffb2c0da286f0209884893f0db4cdc7f77ccec27f648eb9eaf300ee2af7c01"


def check(ok, message):
    if not ok:
        raise ValueError(message)


def digest(b):
    return sha256(b).hexdigest()


def stamp(b):
    return {"sha256": digest(b), "bytes": len(b)}


def checked(file, expected):
    b = file.read_bytes()
    check(digest(b) == expected, f"version mismatch {file}")
    return b


r02 = json.loads(checked(ADAPTER / "r02.json", R02))
for fname, pin in r02["artifacts"].items():
    checked(ADAPTER / fname, pin["sha256"])
sys.dont_write_bytecode = True
sys.path.insert(0, str(ADAPTER))
import replay as r

check(Path(r.__file__).resolve() == ADAPTER / "replay.py", "adapter import")


def favorite_key(row):
    k = r.key_for(row)
    if isinstance(k, str):
        return k
    kind, stem, sources, size, routes = k
    return "group:" + r.compact([kind, stem, sources, list(map(float, size)), routes])


def prepare(lib, expected):
    manifest = (lib / "manifest.json").read_bytes()
    outputs = json.loads(manifest)["outputs"]
    used = {"manifest.json": digest(manifest)}

    def get(filename):
        used[filename] = outputs[filename]
        return checked(lib / filename, outputs[filename])

    payload = get("display.json")
    check(digest(payload) == expected, "wrong display version")
    original = json.loads(checked(r.F / "formal_data/gallery-catalog/index.json", r.CAT))
    items = original["pictures"]
    pics = {p["id"]: p for p in items}
    tags = r.check_map(payload, pics)
    ref = json.loads(get("compat/gallery-catalog/index.json"))
    check(ref == dict(original, pictures=[dict(p, **tags.get(p["id"], {})) for p in items]),
          "compat changes go beyond display tags or omit original entries")
    fkeys = {pid: favorite_key(p) for pid, p in pics.items()}
    key_hash = digest(r.compact(fkeys).encode())
    reference = json.loads(get("consumer-replay.json"))
    check(reference["original_favorite_key_map_sha256"] == key_hash, "favorite keys")
    records = {}
    for line in get("entries.jsonl").splitlines():
        row = json.loads(line)
        if row["key"].startswith("g:"):
            pid = row["key"][2:]
            check(pid in pics and pid not in records, "missing or duplicate gallery id")
            check(row["gallery_group"] == fkeys[pid], "different original group")
            for k in ("image", "gates", "visits", "sources"):
                if k == "image":
                    check(row["sha256"] == pics[pid]["image"]["sha256"], "different image")
                else:
                    check(row[k] == pics[pid][k], "changed access/source")
            check(row["compat_changed"] == (pid in tags), "delta marker")
            if pid in tags:
                check(all(row["compat_" + field] == tags[pid][field] for field in ("kind", "routes")),
                      "table and display disagree")
            records[pid] = row
    check(len(records) == 1159, "real gallery inventory")
    ota_bytes = (Q / "kinds/ota-delta.jsonl").read_bytes()
    ota = [json.loads(s) for s in ota_bytes.splitlines()]
    ota_ids = {row["key"].removeprefix("g:") for row in ota}
    check(len(ota_ids) == len(ota) == 17, "OTA input coverage")
    for row in ota:
        pid = row["key"][2:]
        p = pics[pid]
        check(row["label"] == p["label"] and p["kind"] == "background" and p["sources"] == ["OTA"]
              and p["visits"] == row["visits"] and tags[pid]["kind"] == "cg", "OTA correction")
    # Do not rerun the synthetic variants in Godot. Only the real mapping is staged.
    all_report, all_files = r.build(payload)
    fixture = json.loads(all_files["fixture.json"])
    fixture["runs"] = {"library": fixture["runs"]["library"]}
    fixture["expected"] = sum(len(case["views"]) for case in fixture["runs"]["library"])
    check(fixture["expected"] == 360, "view coverage")
    files = {k: all_files[k] for k in ("project.godot", "gallery/gallery_display.gd", "probe.gd", "library.json")}
    for k in ("project.godot", "gallery/gallery_display.gd", "probe.gd"):
        check(stamp(files[k]) == r02["probe"][k], f"r02 drift: {k}")
    files["fixture.json"] = r.doc(fixture)
    test = all_report["runs"]["library"]
    for mode, case in (("full", "full"), ("all_ages", "safe")):
        for key in r.FILTERS:
            stat = reference["filters"][mode]["tabs"][key]
            check(test["cases"][case]["counts"]["cg/" + key] == [stat["groups"], stat["groups"], stat["rows"]],
                  f"consumer mismatch {mode}/{key}")
    groups = defaultdict(list)
    for i, row in enumerate(items):
        groups[fkeys[row["id"]]].append(i)
    mixed = [ids for ids in groups.values() if len({r.compact([p["kind"], p["routes"]]) for p in
             [tags.get(items[i]["id"], items[i]) for i in ids]}) > 1]
    check(len(mixed) == reference["heterogeneous_display_groups"], "mixed group count")
    kinds = Counter((pics[pid]["kind"] + "->" + tag["kind"]) for pid, tag in tags.items())
    cast = Counter("multiple" if len(t["routes"]) > 1 else "other" if t["routes"] == ["other"] else "individual"
                   for t in tags.values() if t["kind"] == "cg")
    check(cast["multiple"] and cast["individual"], "personal and multi-character cases")
    # A real favorite with mixed categories, independently gated variants and two distinct covers.
    kob = next(ids for ids in groups.values() if items[ids[0]]["label"] == "KOB18")
    check(kob in mixed and kob[0] % 3 == 0 and len(kob) == 4, "expected mixed favorite")
    profiles = {}
    for case in fixture["runs"]["library"]:
        mood = case["key"]
        admitted = [i for i in kob if r.admitted(items[i], case) and (not case["all_ages"]
                    or case["rules"] and items[i]["id"] in fixture["safe"]["picture"])]
        profiles[mood] = {}
        for tab in ("all", "kobato", "cutin"):
            keep = [i for i in admitted if r.matches(tags.get(items[i]["id"], items[i]), tab)]
            cover = (admitted[-1] if admitted[-1] in keep else keep[0]) if keep else None
            profiles[mood][tab] = {"variants": [items[i]["label"] for i in keep],
                                   "cover": items[cover]["label"] if keep else None}
    check([profiles["full"][k]["cover"] for k in ("all", "kobato", "cutin")] == ["KOB18C", "KOB18", "KOB18C"],
          "mixed covers")
    check(not profiles["locked"]["all"]["variants"] and profiles["partial"]["all"]["variants"] == ["KOB18B"],
          "partial unlock")
    report = {
        "task": "WINGS-ART-01/adapter-real", "adapter_r02": R02, "inputs": all_report["catalog_sha256"],
        "library_root": lib.relative_to(ROOT).as_posix(), "library_files": used,
        "ota_source": digest(ota_bytes), "ota_labels": [p["label"] for p in items if p["id"] in ota_ids],
        "tags": dict(kinds), "cast": dict(cast), "mixed_groups": len(mixed), "favorite_keys_sha256": key_hash,
        "unchanged_originals": len(items), "original_recalls": len(ref["recalls"]),
        "mixed_favorite": {"key": fkeys[items[kob[0]]["id"]], "profiles": profiles},
        "views": fixture["expected"], "run": test, "probe": {k: stamp(v) for k, v in files.items()},
    }
    return report, files


def main():
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument("--final", metavar="SHA256", help="use Q/library with an explicit frozen display digest")
    arg.add_argument("--stage", metavar="NAME", help="write to a fresh T/adapter/real/NAME directory")
    opts = arg.parse_args()
    report, files = prepare(Q / "library" if opts.final else TEMP / "library/phase02", opts.final or PHASE)
    report["stage"] = "library" if opts.final else "phase02"
    report["display_equals_phase02"] = report["library_files"]["display.json"] == PHASE
    if opts.stage:
        check(re.fullmatch(r"[a-z][a-z0-9_-]{0,35}", opts.stage), "stage name")
        out = TEMP / "adapter/real" / opts.stage
        check(out.resolve() == out, "unexpected stage root")
        out.mkdir(parents=True, exist_ok=False)
        for name, content in files.items():
            path = out / "probe" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as f:
                f.write(content)
        with (out / "oracle.json").open("xb") as f:
            f.write((json.dumps(report, ensure_ascii=False, indent=2) + "\n").encode())
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
