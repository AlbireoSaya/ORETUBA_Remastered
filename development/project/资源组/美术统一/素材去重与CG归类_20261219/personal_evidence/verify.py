"""Offline consistency and non-promotion tests for the 35-key cohort."""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
Q = HERE.parent
ROOT = Q.parents[4]
COPY = ROOT / "临时/Wingless-Assets-20261219/cast/pre_evidence/cast.jsonl"
HEROES = {"asuka","kyo","hiyoko","naru","ai","kobato","misaki"}


def expect(ok, note):
    if not ok:
        raise ValueError(note)


def records(name):
    with (HERE / name).open(encoding="utf-8-sig") as f:
        return [json.loads(ln) for ln in f if ln.strip()]


def parse(name):
    return json.loads((HERE/name).read_bytes())


def validate(rows, sites, base):
    keyset = {r["key"] for r in rows}
    old = {r["key"]:r for r in base["rows"]}
    expect(len(rows) == len(keyset) == 35 and keyset == old.keys(), "cohort mismatch")
    lookup = {r["site"]:r for r in sites}
    expected = {k for r in base["rows"] for k in r["source_keys"]}
    expect(len(lookup) == len(sites) == 76 and len(expected) == 36, "sites or original keys")
    originals = {r["asset_key"] for r in sites}
    expect(expected == originals, "unmapped original")
    expect(Counter(r["inspection"] for r in sites) == {
        "stage_metadata":65, "rated_index_only":8, "named_scene_index_only":1, "credits_index":2}, "index limits")
    links = {r["key"]:r for r in records("../links/links.jsonl") if r["key"] in old}
    calls = {r["asset_key"]:r for r in records("../links/calls.jsonl") if r["asset_key"] in expected}
    from_file = set()
    for key, rec in calls.items():
        for scene, group in rec["calls"].items():
            for location, role, _, selector in group:
                pc = location["pc"] if isinstance(location, dict) else int(location[4:])
                from_file.add((key, scene, pc, role, selector))
    expect(from_file == {(r["asset_key"],r["scene"],r["pc"],r["role"],r["selection"]) for r in sites}, "original calls")
    seen, anchors = [], []
    candidates = {"ASU54":["渡来明日香"],"ASU55":["渡来明日香"],"MIY54":["山科京","羽田鹰志"]}
    for row in rows:
        key, label = row["key"], row["label"]
        start = old[key]
        expect(start["kind"] == "cg" and key.startswith("g:") and set(start["old_routes"]) & HEROES
               and not start["initial_personal_routes"], ("unrelated row", key))
        expect(all(row[x] == start[x] for x in ("label","sha256","source_keys","old_routes","old_basis","candidates")), key)
        expect(row["action_candidates"] == candidates.get(label, []), ("scope of action",label))
        expect(row["people"] == row["primary"] == row["personal_routes"] == []
               and row["can_identify_screen"] is False and row["can_assign_personal"] is False
               and row["confidence"] == "low" and row["review"] is True, ("promotion",label))
        expect(not set(row) & {"preview_ok","unlock","routes","allow","admit","age_overrides"}, "policy field")
        ref = links[key]
        expect(ref["sha256"] == row["sha256"] and ref["old_routes"] == row["old_routes"], key)
        expect({(x["source"],x["asset_key"],x["original_sha256"]) for x in ref["origins"]} ==
               {(x["source"],x["asset_key"],x["original_sha256"]) for x in row["origins"]}, key)
        for origin in row["origins"]:
            expect(origin["sites"] and not origin["menu"]["personal"], ("menu",label))
            for name in origin["sites"]:
                target = lookup[name]
                expect(target["asset_key"] == origin["asset_key"] and target["key"] == key, ("site",name))
                seen.append(name)
                if start["age_gate"] == "restricted":
                    expect(target["inspection"] == "rated_index_only" and not row["context"] and
                           "stage_ref" not in target and "separate_ops" not in target, ("restricted",name))
        for c in row["context"]:
            site = lookup[c["scene"]+"/"+str(c["call_pc"])]
            expect(site["key"] == key and start["age_gate"] == "all_ages" and site["method"] == "shot_named", label)
            inside = site["pc"] < c["cue_pc"] < site["stop_pc"]
            expect(inside == c["within_command_interval"] and inside == (c["scope"] not in
                   {"after_fade","name_context_only"}), ("bounds",label))
            expect(not {"raw","text","中文","日文","payload"} & c.keys(), "story material")
            anchors.append(c["scope"])
    expect(len(seen) == 76 and len(set(seen)) == 76, "double-counted or absent use")
    expect(len(anchors) == 14 and anchors.count("action") == 4 and anchors.count("after_fade") == 1, "anchors")
    expect(lookup["Prelude:p01_01d.sob/5008"]["stop_pc"] == 5464, "ASU54 fade")
    for name in ("Prelude:p01_01b.sob/14692", "Prelude:p03_01b.sob/7084"):
        z, = [x for x in lookup[name]["separate_ops"] if x["method"] == "background_zoom"]
        expect((z["x"],z["y"],z["scale"]) == (670,150,3.5), "MIS52 crop metadata")
    expect({x.get("asset_key") for x in lookup["Prelude:p02_01b.sob/19836"]["separate_ops"]} ==
           {"Prelude:CHR.LPK/cin007.elg", "Prelude:CHR.LPK/cin064.elg"}, "MIY52 separate inserts")
    expect(sum(x["method"]=="actor_prepare" for x in lookup["Prelude:p04_01c.sob/11092"]["separate_ops"])>=3,
           "MIS55 overlay")


def main():
    rows, sites, base = records("delta.jsonl"), records("sites.jsonl"), parse("baseline.json")
    verify_copy = False
    if COPY.is_file():
        expect(sha256(COPY.read_bytes()).hexdigest() == base["source_sha256"], "historical snapshot")
        subset = {x["key"] for x in records(COPY) if x["key"].startswith("g:") and x["kind"] == "cg" and
                  set(x["old_routes"]) & HEROES and not x["personal_routes"]}
        expect(subset == {r["key"] for r in rows}, "denominator")
        verify_copy = True
    validate(rows, sites, base)
    cases = []
    for label, field, value in [
        ("MIS54", "origins", []), ("AI_62", "preview_ok", True), ("ASU55", "primary", ["渡来明日香"]),
        ("MIY54", "personal_routes", ["kyo"]), ("MIY53", "action_candidates", ["山科京"]),
        ("MIY62", "context", [{"scene":"blocked"}])]:
        changed = deepcopy(rows)
        r, = [r for r in changed if r["label"] == label]
        r[field] = value
        try:
            validate(changed, sites, base)
        except ValueError:
            cases.append(label)
        else:
            raise ValueError(("bad mutation accepted",label))
    for target, digest in parse("summary.json")["input_digests"].items():
        expect(sha256((ROOT/target).read_bytes()).hexdigest() == digest, ("input changed",target))
    if (HERE/"freeze.json").is_file():
        for p, h in parse("freeze.json")["sha256"].items():
            expect(sha256((HERE/p).read_bytes()).hexdigest() == h, ("frozen output",p))
    print(json.dumps(dict(result="PASS",g_keys=len(rows), calls=len(sites), rejected_cases=cases,
                          raw_cast_copy_cross_checked=verify_copy,
                          changed_personal_rows=sum(bool(r["personal_routes"]) for r in rows),
                          action_only_rows=sum(bool(r["action_candidates"]) for r in rows)), sort_keys=True))


if __name__ == "__main__":
    main()
