"""Approved OT source-dialogue overlays for the all-ages common route."""
from collections import defaultdict
import json

from catalog import DATA, GAME, read, digest


OVERLAYS = {
    "presentation-ot-source-dialogue-v1.json":"7ae00ba880296a9d686e5b0f00feb761c191e1e88e9e7b54669a73f5840fee6b",
    "manuscript-r01/supplement.json":"5934f62cdd1e7c52a0189db8eccf203081256ede673eefc73ed7837f7b20e2e2",
}
TAIL_SAVE = ["OT", "s01_11a.sob", "line-246"]
TAIL_EXTRA = "ot.source.line:s01_11a.sob:11380"
TAIL_NEXT = "OT:s01_11b2.sob"


def check(ok, detail):
    if not ok:
        raise ValueError("源补行合同不符 " + str(detail))


def check_tail(path, job, receipt):
    """A restored common-218 checkpoint still owes its final source line."""
    if job["entry"].get("expected_reference") != TAIL_SAVE:
        return
    timeline = path / "timeline.jsonl"
    check(digest(timeline) == receipt["timeline_sha256"], "219 时间轴变化")
    expected = [(TAIL_SAVE[:2], TAIL_SAVE[-1], False),
                (TAIL_SAVE[:2], TAIL_EXTRA, False),
                (TAIL_NEXT.split(":"), job["required_line_steps"][TAIL_NEXT][0], True)]
    seen = []
    with timeline.open(encoding="utf-8-sig") as log:
        for line in log:
            event = json.loads(line)
            if event["event"] != "line_complete":
                continue
            ref = event["reference"]
            seen.append(([ref["source"], ref["scene"]], ref["step"], event["kept"]))
            if len(seen) == len(expected):
                break
    check(seen == expected, "219 未正确恢复 218 的两个前卷句子")


def dialogue(cat):
    by_scene = defaultdict(list)
    for rel, expected in OVERLAYS.items():
        path = DATA / rel
        check(digest(path) == expected, rel)
        rows = read(path)["scenes"]
        for patch in rows.values() if isinstance(rows, dict) else rows:
            node = patch["source"] + ":" + patch["scene"]
            if cat["nodes"].get(node, {}).get("route") == "common":
                by_scene[node].append(patch)
    result = {}
    for node, patches in by_scene.items():
        meta = cat["nodes"][node]
        name = node.split(":", 1)[1]
        file = GAME / meta["program"]
        check(meta["age"] == "normal" and digest(file) == meta["sha256"], node)
        scene = read(file)
        insert = defaultdict(list)
        for patch in patches:
            check(patch["scene_sha256"] == meta["sha256"], node)
            for group in patch["before"]:
                for action in group["actions"]:
                    if action.get("kind") != "line":
                        continue
                    pin = action["source_dialogue"]
                    check(action["command"] == "ot.source_dialogue" and pin["line_id"] == action["id"]
                          and pin["entry_step"] == scene["entry"] and pin["source_scene"] == name
                          and pin["following_anchor"] == group["anchor"]
                          and pin["line_id"] == f"ot.source.line:{name}:{pin['source_h462_pc']}", node)
                    insert[group["anchor"]].append(pin)
        seq, extra, base_previous = [], [], ""
        for step in scene["steps"]:
            for pin in sorted(insert.pop(step["id"], []), key=lambda p: p["source_h462_pc"]):
                check(pin["previous_line"] == (seq[-1] if seq else "")
                      and pin["base_previous_line"] == base_previous, pin["line_id"])
                seq.append(pin["line_id"])
                extra.append(pin["line_id"])
            if step["kind"] == "line":
                base_previous = step["id"]
                seq.append(base_previous)
        check(not insert and len(seq) == len(set(seq))
              and len(seq) - len(extra) == meta["static_safe_lines"], node)
        check({x["origin"]["site"]["source_address"] + 4 for x in scene["native_lines"]} ==
              {int(x.rsplit(":", 1)[1]) for x in extra}, node)
        result[node] = dict(steps=seq, extra=extra)
    check(len(result) == 32 and sum(len(v["extra"]) for v in result.values()) == 58, "共通章清单")
    return result


def amend(jobs, cat):
    table = dialogue(cat)
    for name, task in jobs.items():
        seqs = {node:table[node]["steps"] for node in task.get("required_completed_lines", {}) if node in table}
        if not seqs:
            continue
        counts = dict(task["required_completed_lines"])
        lasts = dict(task["required_last_lines"])
        minimum = task["min_dialogue"]
        for node, seq in seqs.items():
            minimum += len(seq) - counts[node]
            counts[node] = len(seq)
            lasts[node] = seq[-1]
        jobs[name] = dict(task, required_line_steps=seqs, required_completed_lines=counts,
                          required_last_lines=lasts, min_dialogue=minimum)
    return jobs
