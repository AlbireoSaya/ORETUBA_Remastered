"""Read-only check of the 212 -> 213 failed seam and offline generation of new plans."""
import json
from copy import deepcopy
from uuid import uuid4

from catalog import DATA, GAME, HERE, digest, read
from inherited_entry import SEALS, contracts
from supply import BASE, make_jobs, plan, output

RUN = BASE / "refill-ab24b7941c64"
FIXTURE = BASE / "routes-dev" / "tail-r01"
OLD = "a5c4a6cb507fc4229100dd5534beb9c76fb575f3a2fc8f08352ecf64b19d2efe"
NEW = "e23340f5738c9afa6721812d63928d8b97a2162416083f782dc0c59bbe5450b6"


def events(folder):
    with (folder / "timeline.jsonl").open(encoding="utf-8-sig") as log:
        return [json.loads(line) for line in log]


def entered(rows):
    return next(row["reference"]["step"] for row in rows if row["event"]=="chapter_card"
                and row["reference"]["scene"]=="s01_10d.sob")


def actual_tail(rows):
    last = next(i for i,r in enumerate(rows) if r["event"]=="line_complete"
                and r["reference"]["step"]=="line-352")
    return [(e["reference"]["step"],e["command"]) for e in rows[last+1:] if e["event"]=="action"
            and e["reference"]["scene"]=="s01_10c.sob"]


def check():
    name = "common-surge-210-213"
    parent = RUN / "common-surge-210-212"
    failed = RUN / name
    old = read(failed / "assignment.json")
    a, b = events(parent), events(failed)
    receipt = read(parent / "receipt.json")
    assert receipt["closed"] and receipt["terminal"]["code"] == 0
    assert receipt["timeline_sha256"] == digest(parent / "timeline.jsonl")
    assert read(failed / "terminal.json")["code"] == 28
    assert receipt["checkpoint_files"] == old["entry"]["seed_files"]
    expected = receipt["terminal"]["end_reference"]["step"]
    assert entered(a) == expected == "ot-approx:s01_10d.sob:576"
    assert entered(b) == "g08:ot_s01_10d:bg[0]"
    assert actual_tail(a) == actual_tail(b) and len(actual_tail(a)) == 10
    row = next(s for s in read(SEALS)["rows"] if s["scene"]=="s01_10d.sob")
    required = row["required_actual_complete_ids"]
    assert [k for k,_ in actual_tail(b) if k in required] == required
    assert len(required) == 5
    assert old == read(FIXTURE / "baseline" / (OLD+".json"))
    out = FIXTURE / ("verified-" + uuid4().hex[:10])
    result = plan(read(FIXTURE/"successful.json"),out)
    assert not result["runtime_errors"] and not result["blocked"] and result["received"] == 14
    assert NEW+".json" in result["jobs"]
    candidate = deepcopy(old)
    candidate["entry"]["replay_confirmed_log_page"] = True
    assert candidate == read(out / (NEW+".json"))
    assert candidate["expected_first_steps"] == {"OT:s01_10d.sob":expected}
    assert len(candidate["required_line_steps"]["OT:s01_10d.sob"]) == 271
    frozen = read(FIXTURE.parent / "verified-lines-r01.json")["first_three"]
    assert all(sha+".json" in result["jobs"] for sha in frozen.values())
    for path in (FIXTURE / "baseline").glob("*.json"):
        if path.name not in ("index.json",OLD+".json"):
            if read(path)["id"] == "common-169-lead-1":
                changed = dict(read(path),checkpoint_at=dict(source="OT",scene="s03_15h.sob",step="line-676"))
                assert any(read(out/f) == changed for f in result["jobs"])
                continue
            assert path.name in result["jobs"] and path.read_bytes() == (out/path.name).read_bytes()

    cat = read(HERE / "catalog.json")
    jobs = make_jobs(cat)
    edges = contracts()
    report = {}
    for k,j in jobs.items():
        if "capture_start" not in j or j["entry"]["kind"]!="slot":
            continue
        witness = jobs[j["prerequisite"]]
        p = witness["capture_start"][1]
        q = j["capture_start"][1]
        if (p,q) not in edges:
            continue
        pc, expected_entry = edges[p,q]
        entry = j["entry"]
        saved = entry["expected_reference"]
        checkpoint = jobs[j["predecessor"]]["checkpoint_at"]
        assert saved == [checkpoint["source"],checkpoint["scene"],checkpoint["step"]]
        if p == "s04_01a.sob":
            assert saved[1] in ("s03c_05a.sob","s03_15h.sob")
            assert not entry.get("replay_confirmed_log_page")
            if saved[1] == "s03c_05a.sob":
                assert j["preroll_witness"] == j["prerequisite"] and j["predecessor"] != j["prerequisite"]
            else:
                assert k == "common-169-lead-2" and saved[2]=="line-676"
        else:
            assert entry["replay_confirmed_log_page"] and saved[1] == p
            doc = read(GAME / cat["nodes"]["OT:"+p]["program"])
            line = next(v for v in doc["steps"] if v["id"] == saved[2])
            assert line["kind"] == "line" and line["origin"]["site"]["source_address"] < pc
            if p == "s01_08d4.sob":
                assert saved[2] == "line-1198"
        if witness["stop"]["scene"] != q:
            assert j["expected_first_steps"] == {"OT:"+q:expected_entry}
        report[k] = dict(previous=p, target=q, first_required_pc=pc, slot=saved, witness=witness["id"])
    assert len(report)==23 and len({(r["previous"],r["target"]) for r in report.values()})==10
    evidence=dict(old=OLD,new=NEW,exit_step=expected,failed_step=entered(b),tail=actual_tail(a),
                  required=required,fixed_hashes=frozen,affected=report,offline=True)
    output(out,evidence,"evidence.json")
    print(out.name, len(report), result["received"], len(result["jobs"]), digest(out/"evidence.json"))


if __name__=="__main__":
    check()
