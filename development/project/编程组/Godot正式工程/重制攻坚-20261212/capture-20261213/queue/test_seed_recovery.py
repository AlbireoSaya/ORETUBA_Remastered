"""Q2: use real common-route plans and tiny synthetic adopted/managed captures only."""
from uuid import uuid4
from run import BASE, J, Queue, digest, read, save

PARENT, CHILD = "common-002", "common-003"


def capture(folder, job, fault=None):
    folder.mkdir(parents=True)
    (folder / "record.ogv").write_bytes(b"sample")
    (folder / "timeline.jsonl").write_bytes(b"{}\n")
    save(folder / "assignment.json", job)
    save(folder / "job.json", job)
    save(folder / "desktop.json", dict(managed=True, launch=dict(pid=20, desktop_name="mock",
         cleanup_ok=True, desktop_closed=True, returncode=0)))
    terminal = dict(code=0, all_ages=True, scenes=job["expected_scenes"], checkpoint_written=True,
                    checkpoint_key="quick", end_reference=job["stop"])
    save(folder / "terminal.json", terminal)
    quick = folder / "roaming/quick.a.save"
    quick.parent.mkdir()
    if fault != "missing":
        quick.write_bytes(b"simulated")
    checksum = "0"*64 if fault in ("missing", "changed") else digest(quick)
    receipt = dict(status="recorded_review_pending", closed=True, terminal=terminal, managed=True,
        job_id=job["id"], release_assets=read(J / "routes/catalog.json")["inputs"],
        capture_bytes=6, capture_sha256=digest(folder / "record.ogv"),
        package={"Wingless.pck": job["release_pck_sha256"],
                 "Wingless.exe": "d34d36f3be1a6c49c56525ae86469b92e4f417ddf0b43cf00dd80c385c4b0562"},
        timeline_sha256=digest(folder / "timeline.jsonl"), terminal_sha256=digest(folder / "terminal.json"),
        desktop_sha256=digest(folder / "desktop.json"), checkpoint_files=[
            dict(path=str(quick), relative=quick.name if fault != "path" else "../unsafe", sha256=checksum)])
    save(folder / "receipt.json", receipt)


def replacement(q, suffix, fault):
    row = q.rows[PARENT]
    assert PARENT in q.ready and row["phase"] == "capture"
    row.update(take=PARENT+"-"+suffix, running=dict(start="simulated", log="simulated"), attempts={"capture":1})
    if fault == "crash":
        q.snapshot()
        return
    if fault != "exit":
        capture(q.take(row), read(q.root / "inputs" / (row["sha"] + ".json")), fault)
    q.finish(PARENT, 1 if fault == "exit" else 0)
    q.refresh()
    q.snapshot()


def exercise(root, first, second, retry):
    work = root / "production"
    work.mkdir(parents=True)
    def new():
        q = Queue(work, root / "X", root / "E")
        q.schedule = lambda: None  # No game/encoder launches in this fixture.
        return q
    first_dir = root / "first-r01"
    for key in ("opening", PARENT):
        capture(first_dir / key, read(J / "routes/jobs" / (key + ".json")), first if key == PARENT else None)
    before = {path:digest(path) for path in first_dir.rglob("*") if path.is_file()}
    q = new()
    q.adopt("first-r01")
    q.refresh()
    if first == "path":
        assert q.state["runtime_errors"] and not q.state["retry_sources"]
        assert not q.state["automatic_seed_repairs"] and q.rows[PARENT]["external"]
        return
    assert q.rows[PARENT]["seed_repair"] and not q.rows[PARENT].get("external")
    assert q.state["automatic_seed_repairs"][PARENT]["children"] == [CHILD]
    q.snapshot()
    q = new()
    q.adopt("first-r01")
    q.recover([])
    q.refresh()
    replacement(q, "automatic", second)
    assert q.take(q.rows["opening"]) == first_dir / "opening"
    if second in ("exit", "crash"):
        q = new()
        q.recover([])
        assert q.rows[PARENT]["phase"] == "failed" and q.rows[PARENT]["attempts"]["capture"] == 1
        assert not q.state["automatic_seed_repairs"][PARENT]["pending"]
        q.recover([CHILD])
        q.refresh()
        replacement(q, "manual", None)
    elif second:
        assert q.state["retry_sources"] == {CHILD:PARENT}
        assert q.rows[PARENT]["seed_blocked"] == [CHILD]
        q = new()
        assert q.loop([]) == 2 and q.rows[PARENT]["take"] == PARENT+"-automatic"
        q = new()
        q.recover(retry)
        q.refresh()
        replacement(q, "manual", None)
    assert CHILD in q.ready and not q.state["runtime_errors"]
    job = read(work / "inputs" / (q.rows[CHILD]["sha"] + ".json"))
    assert q.rows[PARENT]["take"] in job["entry"]["seed_files"][0]["path"]
    assert all(digest(path) == sha for path, sha in before.items())
    assert (work / "events.jsonl").read_text("utf8").count('"event": "seed-retake"') == 1


if __name__ == "__main__":
    base = BASE / "queue-dev" / ("q2-" + uuid4().hex[:10])
    print(base, flush=True)
    exercise(base / "recover", "changed", None, [])
    exercise(base / "parent-retry", "missing", "changed", [PARENT])
    exercise(base / "child-retry", "changed", "missing", [CHILD])
    exercise(base / "single-failure", "changed", "exit", [])
    exercise(base / "crashed", "changed", "crash", [])
    exercise(base / "malformed", "path", None, [])
    save(base / "result.json", dict(first_batch_preserved=True, hash_mismatch=True, missing_seed=True,
         automatic_attempts_per_parent=1, parent_retry=True, child_retry=True, failed_exit_held=True,
         invalid_path_auto_retries=0, interrupted_auto_held=True, restart=True, ready_again=CHILD))
    print("PASS")
