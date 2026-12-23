"""Offline handoff: reuse the actual job assignment but only tiny fictional captures."""
from pathlib import Path
from itertools import combinations
import sys
from uuid import uuid4

from run_primary import PrimaryQueue, adopt_supplement, BATCH, ALLOWED
from overlap import Overlap
from run import BASE, read, save, digest
from surge import load_jobs
from test_seed_recovery import capture


def main():
    root = BASE / "queue-dev" / ("primary-" + uuid4().hex[:10])
    root.mkdir()
    print(root, flush=True)
    supplement = root / ("surge-" + BATCH)
    (supplement / "inputs").mkdir(parents=True)
    production = root / "production"
    production.mkdir()
    job = load_jobs()[ALLOWED[0]]
    completed = supplement / job["id"]
    capture(completed, job)
    assignment = completed / "assignment.json"
    frozen = digest(assignment)
    (supplement / "inputs" / (frozen+".json")).write_bytes(assignment.read_bytes())
    save(supplement / "state.json", dict(jobs={
        job["id"]:dict(phase="seed", sha=frozen, recorded=True,
                       capture_path=str(completed / "record.ogv"), receipt_sha256=digest(completed/"receipt.json")),
        ALLOWED[1]:dict(phase="failed"),
        ALLOWED[2]:dict(phase="capture"),
    }))
    (supplement / ALLOWED[1]).mkdir()
    save(supplement / ALLOWED[1] / "receipt.json", dict(status="retry_or_review"))
    q = PrimaryQueue(production, root/"X", root/"E", lanes=4)
    q.state["batch"] = BATCH
    q.rows["common-002"] = dict(phase="accepted", recorded=True, depends=[])
    adopt_supplement(q, supplement)
    assert q.rows[job["id"]]["phase"]=="encode"
    assert q.take(q.rows[job["id"]])==completed
    assert ALLOWED[1] not in q.rows and ALLOWED[2] not in q.rows
    initial = digest(production / "state.json")
    adopt_supplement(q, supplement)
    assert initial == digest(production / "state.json")
    audit = Overlap(production)
    paths = [Path("fake%02d"%i) for i in range(16)]
    audit.observe({p:0 for p in paths},set(),179)
    assert not audit.next_group()
    audit.observe({p:0 for p in paths},set(),181)
    pairs = set()
    while audit.pending:
        stage, group = audit.next_group()
        assert stage == "live" and len(group)<=7
        pairs.update(combinations(group,2))
    assert len(pairs)==120
    audit.observe({p:0 for p in paths},set(),390)
    assert not audit.next_group()
    audit.observe({},set(paths),420)
    assert audit.next_group()[0]=="closed"
    save(root / "result.json", dict(import_only_successful=True, old_take_path_preserved=True, no_duplicate=True,
                                    live_pairs=len(pairs), max_group=7, close_recheck=True))
    print("PASS")


if __name__=="__main__":
    main()
