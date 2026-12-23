"""Local fixtures only. Never write current production, launch the game or run the encoder."""
from pathlib import Path
import shutil
import sys
import time
from uuid import uuid4

from recover_encoded import recover, closed_encoder
from run_next import NextQueue
from run import BASE, ROOT, J, Child, digest, read, save


def staged_fixture(base):
    # The codec's two short synthetic segments are the only media copied.
    original = BASE / "codec-dev/chapter01"
    take = base / "first-r01/test-002"
    take.mkdir(parents=True)
    for name in ("record.ogv", "timeline.jsonl", "terminal.json", "engine.log"):
        shutil.copyfile(original / name, take / name)
    (take / "encode.lock").touch()
    job = dict(read(original / "job.json"), job_id=take.name, id=take.name, synthetic=True)
    save(take / "assignment.json", job)
    save(take / "job.json", job)
    save(take / "receipt.json", dict(read(original / "receipt.json"), job_id=take.name, synthetic=True))
    sys.path.insert(0, str(J / "encode/r04"))
    from chapter import import_take
    import_take(take)
    proof = digest(take / "production.json")
    report = read(original / "encode.json")
    for part in report["segments"]:
        source = original / "segments" / part["id"]
        target = take / "segments" / part["id"]
        target.mkdir(parents=True)
        for name in ("clip.mp4", "qa.json"):
            shutil.copyfile(source / name, target / name)
        save(target / "encode.json", dict(read(source / "encode.json"), production_sha256=proof, synthetic=True))
    save(take / "encode.json", dict(report, production_sha256=proof, synthetic=True))
    return take


def check(base):
    root = base / "production"
    root.mkdir()
    take = staged_fixture(base)
    key = take.name
    q = NextQueue(root, base / "X", base / "E")
    sha = digest(take / "assignment.json")
    shutil.copyfile(take / "assignment.json", root / "inputs" / (sha+".json"))
    q.rows[key] = dict(phase="failed", failed_stage="encode", recorded=True, title="Synthetic",
                       priority=1, depends=[], take=key, external=str(take), sha=sha,
                       receipt_sha256=digest(take / "receipt.json"))
    q.rows["inflight"] = dict(phase="capture", running=dict(pid=123), cap=1234, priority=2,
                                depends=[], title="untouched")
    q.ensure_folder(q.folders["X"])
    batch = q.state["batch"]
    q.event("fixture-ready")
    q.snapshot()
    baseline = {p:digest(p) for p in [root / "state.json", root / "events.jsonl", root / "status.json",
                      root / "delivery-index.json", q.folders["X"] / "分章播放.m3u8", q.folders["X"] / "成片索引.json"]}
    with closed_encoder(take):
        try:
            recover(root, q.folders, key, batch, True)
            raise AssertionError("Concurrent encoder accepted")
        except OSError:
            pass
    assert not recover(root, q.folders, key, batch, False)["published"]
    first = recover(root, q.folders, key, batch, True)
    assert first["published"] and not first["already_present"]
    stamp = (q.folders["X"] / key / "delivery.json").stat().st_mtime_ns
    assert recover(root, q.folders, key, batch, True)["already_present"]
    assert all(digest(path) == sha for path, sha in baseline.items())
    q.rows.pop("inflight")
    q.accept_encoded(key, batch, True)
    q.snapshot()
    assert q.rows[key]["phase"] == "review" and len(read(root / "delivery-index.json")) == 2
    q.accept_encoded(key, batch, True)
    assert (q.folders["X"] / key / "delivery.json").stat().st_mtime_ns == stamp
    dest = q.folders["X"] / key / "sample-0 test.mp4"
    with dest.open("ab") as stream:
        stream.write(b"synthetic corruption test")
    try:
        q.accept_encoded(key, batch, True)
        raise AssertionError("Corrupt delivery accepted")
    except RuntimeError:
        pass

    # A real managed Python child finishes naturally. No STOP or request to end it.
    drain = base / "drain"
    drain.mkdir()
    q = NextQueue(drain, base / "X", base / "E")
    q.rows["waiting"] = dict(phase="capture", title="no dispatch", priority=1, depends=[], attempts={})
    q.rows["active"] = dict(phase="capture", title="active", take="synthetic", priority=2, depends=[],
                             running=dict(log="mock"), attempts={"capture":1}, wall=60, seconds=10)
    (drain / "takes/synthetic").mkdir()
    child = Child(["-c", "import pathlib,sys,time;time.sleep(.5);pathlib.Path(sys.argv[1]).touch()",
                   drain / "natural-exit"], drain / "mock.log", ROOT)
    q.active["active"] = child
    (drain / "DRAIN").touch()
    q.valid_result = lambda row: row.update(phase="seed")
    q.recover = lambda args: None  # Simulates arrival of DRAIN after startup.
    assert q.loop([]) == 2 and q.reason == "DRAIN"
    assert (drain / "natural-exit").exists() and not (drain / "takes/synthetic/STOP").exists()
    assert not q.rows["waiting"]["attempts"] and child.process.returncode == 0
    save(base / "result.json", dict(two_segments=True, concurrent_writer_blocked=True,
         idempotent=True, state_and_indexes_untouched=True, imported_once=True,
         tamper_rejected=True, drain_preserved_active=True, next_not_launched=True))
    print("PASS")


if __name__ == "__main__":
    base = BASE / "queue-dev" / ("next-" + uuid4().hex[:10])
    base.mkdir()
    print(base, flush=True)
    check(base)
