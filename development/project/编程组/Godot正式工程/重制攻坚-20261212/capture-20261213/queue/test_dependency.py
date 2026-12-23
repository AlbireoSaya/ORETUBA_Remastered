"""Exercise real route planning against synthetic closed receipts; never launch a game."""
from pathlib import Path
import time
from uuid import uuid4

from run import BASE, J, ROOT, Child, Queue, digest, read, save


def record(q, key, version):
    row = q.rows[key]
    assert key in q.ready and row["phase"] == "capture"
    job = read(q.root / "inputs" / (row["sha"] + ".json"))
    row.update(take=key+"-"+version, recorded=True, phase="review", delivery_sha256=version+key)
    take = q.take(row)
    (take / "roaming").mkdir(parents=True)
    seed = take / "roaming" / "quick.a.save"
    seed.write_bytes(key.encode())
    save(take / "job.json", job)
    save(take / "assignment.json", job)
    terminal = dict(code=0, all_ages=True, scenes=job["expected_scenes"], checkpoint_written=True,
                    checkpoint_key="quick", end_reference=job["stop"])
    save(take / "terminal.json", terminal)
    catalog = read(J / "routes/catalog.json")
    package = {"Wingless.pck": job["release_pck_sha256"],
               "Wingless.exe": "d34d36f3be1a6c49c56525ae86469b92e4f417ddf0b43cf00dd80c385c4b0562"}
    save(take / "receipt.json", dict(job_id=key, status="recorded_review_pending", closed=True,
        package=package, release_assets=catalog["inputs"], terminal=terminal,
        checkpoint_files=[dict(path=str(seed), relative=seed.name, sha256=digest(seed))],
        terminal_sha256=digest(take / "terminal.json")))
    q.refresh()
    return take


def decision(q, key, verdict):
    row = q.rows[key]
    save(q.root / "reviews" / (row["take"] + ".json"), dict(take=row["take"], reviewer="fixture",
        verdict=verdict, evidence="synthetic", delivery_sha256=row["delivery_sha256"], allow_cleanup=True))


def smoke():
    root = BASE / "queue-dev" / ("q1-" + uuid4().hex[:10])
    print(root, flush=True)
    root.mkdir()
    def new():
        q = Queue(root, root / "X", root / "E")
        q.schedule = lambda: None  # No game/encoder, even when new independent branches are supplied.
        return q
    q = new()
    q.refresh()
    opening = record(q, "opening", "v1")
    old = [record(q, "common-%03d" % i, "v1") for i in (2, 3, 4)]
    assert "common-005" in q.ready
    decision(q, "common-003", "pass")
    q.reviews()
    assert not q.releasing and not q.rows["common-003"].get("release_error")
    # Exercise a prerequisite-only descendant and in-flight cancellation.
    q.rows["gate"] = dict(phase="review", depends=["common-003"], take="gate-v1")
    q.rows["common-005"].update(take="common-005-v1", running={"start":"fixture"})
    active = q.take(q.rows["common-005"])
    active.mkdir()
    child = Child(["-c", "import sys,pathlib,time\nwhile not pathlib.Path(sys.argv[1]).exists():time.sleep(.02)",
                   active / "STOP"], root / "active.log", ROOT, capture=True)
    q.active["common-005"] = child
    decision(q, "common-002", "rework")
    q.reviews()
    assert q.pending_plan and q.rows["common-005"]["invalidated_by"]
    assert not {"common-003", "common-004", "gate"}.intersection(q.rows)
    q.refresh()
    assert read(root / "successful.json") == [str(opening)]
    assert "common-005" not in q.ready
    deadline = time.monotonic() + 8
    while q.active and time.monotonic() < deadline:
        q.poll()
        time.sleep(.05)
    assert not q.active and "common-005" not in q.rows and (active / "STOP").is_file()
    q.snapshot()
    q = new()
    assert q.loop([]) == 2 and "common-005" not in q.rows
    q = new()
    q.recover(["common-002"])
    q.refresh()
    assert "common-002" in q.ready
    for i in (2, 3, 4):
        key = "common-%03d" % i
        if i > 2:
            job = read(root / "inputs" / (q.rows[key]["sha"] + ".json"))
            assert "-v2" in job["entry"]["seed_files"][0]["path"]
        record(q, key, "v2")
        q.snapshot()
        q = new()
        q.recover([])
        q.refresh()
    assert "common-005" in q.ready and not q.state["runtime_errors"]
    assert all((p / "roaming/quick.a.save").is_file() for p in old)
    assert q.take(q.rows["opening"]) == opening
    assert q.state["frontier"]["received"] == 4
    # A corrupted callback is actionable, separate from unavailable route entries.
    source = q.take(q.rows["common-003"]) / "job.json"
    job = read(source)
    job["entry"]["seed_files"][0]["path"] = "old2"
    save(source, job)
    save(source.parent / "assignment.json", job)
    q.refresh()
    assert "common-003" in q.state["runtime_errors"] and "common-003" not in q.state["unavailable"]
    q.snapshot()
    q = new()
    assert q.loop([]) == 2
    q = new()
    q.recover(["common-003"])
    q.refresh()
    assert "common-003" in q.ready and not q.state["runtime_errors"]
    save(root / "result.json", dict(accepted_chain_before=4, after_retry=4,
        ready_again="common-005", aborted_inflight=True, retained_old=True, rejected_exit=2,
        restart=True, gate_removed=True, opening_untouched=True, separate_runtime_errors=True,
        unavailable=len(q.state["unavailable"]), bad_checkpoint_retry=True))
    print("PASS")


if __name__ == "__main__":
    smoke()
