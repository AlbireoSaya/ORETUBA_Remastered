"""Offline audit of common-route source additions, checkpoints and recorded prefixes."""
from collections import Counter, defaultdict
from copy import deepcopy
import json
from uuid import uuid4

from catalog import DATA, HERE, read, digest
from line_plan import OVERLAYS, TAIL_EXTRA, TAIL_NEXT, TAIL_SAVE, check_tail, dialogue
from supply import BASE, load_take, make_jobs, plan, output
from test_supplement import readmark, recorded


def events(path):
    # A still-running recorder may be midway through writing its final event.
    with path.open("rb") as log:
        for line in log:
            if line.endswith(b"\n") and b'"line_complete"' in line:
                row = json.loads(line)
                if row["event"] == "line_complete":
                    yield row


def read_prefix(folder, jobs, table):
    task = read(folder / "assignment.json")
    job = jobs[task["id"]]
    target = job.get("required_line_steps", {})
    counts = Counter()
    actual = defaultdict(list)
    extra = []
    for line in events(folder / "timeline.jsonl"):
        ref = line["reference"]
        node = ref["source"] + ":" + ref["scene"]
        counts[("body " if line["kept"] else "lead ") + node] += 1
        if line["kept"]:
            actual[node].append(ref["step"])
        if ref["step"].startswith("ot.source.line:"):
            extra.append(dict(step=ref["step"], frame=line["frame"], kept=line["kept"]))
    result = dict(task=job["id"], affected=list(target), observed=counts, additions=extra,
                  recorded_assignment=digest(folder / "assignment.json"))
    if (folder / "terminal.json").is_file():
        terminal = read(folder / "terminal.json")
        result.update(terminal_code=terminal["code"], terminal_sha256=digest(folder/"terminal.json"))
    for node, required in target.items():
        subset = actual[node]
        verdict = ("divergent" if subset != required[:len(subset)] else
                   "sequence_complete" if len(subset) == len(required) else "open_prefix")
        result.setdefault("review", {})[node] = dict(verdict=verdict, observed=len(subset),
                expected=len(required), mandatory_extras=table[node]["extra"])
    return result


def test_tail(root, jobs):
    job = jobs["common-219"]
    records = []
    for node, step, kept in (("s01_11a.sob", "line-246",False), ("s01_11a.sob",TAIL_EXTRA,False),
                             ("s01_11b2.sob",job["required_line_steps"][TAIL_NEXT][0],True)):
        records.append(dict(event="line_complete",kept=kept,reference=dict(source="OT",scene=node,step=step)))
    variants = {"ok":records, "missing":records[::2], "reversed":[records[1],records[0],records[2]],
                "leaked":[records[0],dict(records[1],kept=True),records[2]], "duplicate":[records[0]]+records}
    for name, rows in variants.items():
        case = root / ("tail-" + name)
        case.mkdir()
        path = case / "timeline.jsonl"
        with path.open("x",encoding="utf8") as f:
            for row in rows:
                f.write(json.dumps(row) + "\n")
        try:
            check_tail(case,job,dict(timeline_sha256=digest(path)))
        except ValueError:
            assert name != "ok"
        else:
            assert name == "ok"
    return list(variants)


def test_rejections(root, jobs, cat):
    key, node = "common-surge-059-060", "OT:s02_05h.sob"
    original = jobs[key]
    outcomes = {}
    for reason in ("ok", "same-count-swap", "removed-line", "no-step-plan", "no-attestation", "short"):
        folder = root / reason
        task = deepcopy(original)
        steps = task["required_line_steps"][node]
        if reason == "same-count-swap":
            steps[24], steps[25] = steps[25], steps[24]
        elif reason == "removed-line":
            steps[24] = steps[23]
        elif reason == "no-step-plan":
            task.pop("required_line_steps")
        recorded(folder,task,cat,0)
        if reason in ("no-attestation", "short"):
            terminal = read(folder / "terminal.json")
            if reason == "no-attestation":
                terminal.pop("line_order_verified")
            else:
                terminal["matched_line_counts"][node] -= 1
            output(folder,terminal,"terminal.json")
            receipt = read(folder / "receipt.json")
            receipt.update(terminal=terminal,terminal_sha256=digest(folder/"terminal.json"))
            output(folder,receipt,"receipt.json")
        try:
            load_take(folder,jobs,cat)
        except ValueError as exc:
            outcomes[reason] = str(exc)
            assert reason != "ok"
        else:
            outcomes[reason] = "matched"
            assert reason == "ok"
    return outcomes


def check():
    cat = read(HERE / "catalog.json")
    jobs = make_jobs(cat)
    table = dialogue(cat)
    root = BASE / "routes-dev" / ("lines-review-" + uuid4().hex[:10])
    root.mkdir()
    cards = (DATA / "chapter-entry/chapter-entry-r01.bin").read_bytes()
    groups = {}
    for node, item in table.items():
        meta = cat["nodes"][node]
        card = readmark(cards,node)
        assert card["normal_source_history_v1"] and card["approx_visit_v1"]["normal_G892_zero"] is True
        assert all(card["state"]["ot"]["flags"][name] == 0 for name in ("892","905"))
        groups[node] = dict(id=meta["id"], base=meta["static_safe_lines"], required=len(item["steps"]),
            last=item["steps"][-1], extras=item["extra"], first_is_extra=item["steps"][0] in item["extra"],
            normal_card=True, bodies=[], pre_rolls=[])
    changed = set()
    for name, job in jobs.items():
        for node in job.get("required_completed_lines", {}):
            if node not in table:
                continue
            expected = table[node]["steps"]
            assert job["required_line_steps"][node] == expected
            assert job["required_completed_lines"][node] == len(expected)
            assert job["required_last_lines"][node] == expected[-1]
            groups[node]["bodies"].append(name)
            changed.add(name)
        ref = job["entry"].get("expected_reference")
        if not ref:
            continue
        node = ":".join(ref[:2])
        if node not in table:
            continue
        expected = table[node]["steps"]
        remainder = expected[expected.index(ref[2])+1:]
        if remainder:
            assert ref == TAIL_SAVE and remainder == [TAIL_EXTRA]
            assert ":".join(job["capture_start"]) == TAIL_NEXT
        groups[node]["pre_rolls"].append(dict(job=name,from_save=ref[2],remaining=remainder))
    assert len(changed) == 93 and all(x["bodies"] for x in groups.values())
    assert sum(bool(r["remaining"]) for x in groups.values() for r in x["pre_rolls"]) == 3
    historical = {}
    masters = []
    for domain in ("first-r01","production/takes","surge-ab24b7941c64","refill-ab24b7941c64"):
        for path in (BASE / domain).glob("*/assignment.json"):
            folder = path.parent
            if not (folder / "timeline.jsonl").exists():
                continue
            historical[folder.relative_to(BASE).as_posix()] = read_prefix(folder,jobs,table)
            if (folder / "receipt.json").exists():
                receipt = read(folder / "receipt.json")
                if receipt.get("closed") and receipt.get("status") == "recorded_review_pending":
                    load_take(folder,jobs,cat)
                    masters.append(str(folder))
    sixty = historical["surge-ab24b7941c64/common-surge-059-060"]
    assert sixty["terminal_code"] == 25
    assert sixty["review"]["OT:s02_05h.sob"]["verdict"] == "sequence_complete"
    assert [x["step"] for x in sixty["additions"]] == table["OT:s02_05h.sob"]["extra"]
    index = plan(masters,root/"plan")
    assert not index["runtime_errors"]
    report = dict(overlays=OVERLAYS, body_jobs=len(changed), groups=groups, historical=historical,
                  rejections=test_rejections(root,jobs,cat),
                  tail_cases=test_tail(root,jobs), accepted=index["received"],ready=len(index["jobs"]),
                  blocked=index["blocked"])
    output(root, report, "audit.json")
    print(root.name, len(groups), len(changed),len(masters),len(index["jobs"]),len(index["blocked"]))
    for label, row in historical.items():
        if row["affected"]:
            print(label, {key:(r["observed"],r["expected"],r["verdict"]) for key,r in row["review"].items()})


if __name__ == "__main__":
    check()
