"""Windows smoke, writes only new tiny synthetic data under J1/queue-dev. No real game."""
from pathlib import Path
import json
import os
import sys
import time
from uuid import uuid4

import run
import media_path
from deliver import digest, read
from run import Queue, save


def fixture():
    if sys.argv[1] == "--job":
        out = Path(sys.argv[4])
        out.mkdir()
        assert os.getenv("WINGLESS_CAPTURE_MANAGED") == "1"
        job = read(Path(sys.argv[2]))
        save(out / "job.json", job)
        save(out / "assignment.json", job)
        time.sleep(.25)
        if job["id"] == "broken" or (out / "STOP").exists():
            return 4
        desktop = dict(managed=True, launch=dict(cleanup_ok=True, desktop_closed=True, returncode=0,
                                                pid=os.getpid(), desktop_name=out.name))
        terminal = dict(code=0, all_ages=True)
        save(out / "terminal.json", terminal)
        save(out / "desktop.json", desktop)
        volume = os.environ["WINGLESS_CAPTURE_MEDIA_VOLUME"]
        master = out / "record.ogv"
        fields = {}
        if volume == "E":
            assert out.is_relative_to(run.BASE / "queue-dev")
            master = out.parents[1] / "mock-OGV" / out.name / "record.ogv"
            master.parent.mkdir(parents=True)
            fields = dict(capture_volume=volume, capture_path=str(master))
        master.write_bytes(b"fake")
        (out / "timeline.jsonl").write_bytes(b"{}\n")
        save(out / "receipt.json", dict(status="recorded_review_pending", job_id=job["id"], managed=True,
                                        closed=True, package={"Wingless.pck": "fake"}, terminal=terminal,
                                        capture_sha256=digest(master), capture_bytes=4, **fields,
                                        timeline_sha256=digest(out / "timeline.jsonl"),
                                        terminal_sha256=digest(out / "terminal.json"),
                                        desktop_sha256=digest(out / "desktop.json")))
    else:
        assert not os.getenv("WINGLESS_CAPTURE_MANAGED") and not os.getenv("WINGLESS_CAPTURE_MEDIA_VOLUME")
        out = Path(sys.argv[1])
        job = read(out / "job.json")
        time.sleep(.4)
        rows = []
        for segment in job["output_segments"]:
            clip = out / "segments" / segment["id"] / "clip.mp4"
            clip.parent.mkdir(parents=True)
            clip.write_bytes(b"mp4")
            qa = clip.parent / "qa.json"
            save(qa, dict(qualified=True, clip_sha256=digest(clip)))
            rows.append(dict(qa_sha256=digest(qa), audio_samples=48000, id=segment["id"], kind="story", path=clip.relative_to(out).as_posix(),
                             sha256=digest(clip), bytes=3, frames=60))
        save(out / "production.json", {"synthetic": True})
        save(out / "encode.json", dict(ok=True, segments=rows, pck="fake",
                                       master_sha256=read(out / "receipt.json")["capture_sha256"],
                                       production_sha256=digest(out / "production.json")))
    return 0


def smoke():
    run.WORKER = run.RENDER = Path(__file__).resolve()
    base = run.BASE / "queue-dev" / uuid4().hex[:10]
    print(base, flush=True)
    base.mkdir(parents=True)
    names = ("one", "two", "three", "broken")
    for name in names:
        job = dict(id=name, job_id=name, title=name, priority=1, scope="common", release_pck_sha256="fake",
                   max_bytes=12345, max_wall_seconds=600, max_raster_seconds=60,
                   delivers=[name], output_segments=[dict(id=name, title=name, kind="story")])
        save(base / (name + ".json"), job)
    index = base / "index.json"
    save(index, dict(jobs=[name + ".json" for name in names], complete=True))
    root = base / "work"
    root.mkdir()
    def new():
        return Queue(root, base / "X", base / "E", index)
    q = new()
    assert q.loop([]) == 2
    events = [json.loads(s) for s in (root / "events.jsonl").read_text("utf8").splitlines()]
    running = dict(capture=0, encode=0, publish=0)
    peak, overlap = 0, False
    for event in events:
        if event["event"] in ("start", "end"):
            running[event["stage"]] += 1 if event["event"] == "start" else -1
            peak = max(peak, running["capture"])
            overlap |= bool(running["capture"] and running["encode"])
            assert running["publish"] + running["encode"] <= 1
    assert overlap and peak == 2
    assert q.rows["broken"]["phase"] == "failed" and q.rows["broken"]["attempts"]["capture"] == 2
    assert [q.rows[n]["phase"] for n in names[:3]] == ["review"] * 3
    assert len(read(root / "delivery-index.json")) == 3
    first = q.rows["one"]
    review = dict(take=first["take"], reviewer="fake", verdict="pass", allow_cleanup=True,
                  evidence="synthetic", delivery_sha256=first["delivery_sha256"])
    save(root / "reviews" / (first["take"] + ".json"), review)
    before = list((root / "takes").iterdir())
    q = new()
    assert q.loop([]) == 2 and before == list((root / "takes").iterdir())
    assert q.rows["one"].get("released_bytes") == 7, q.rows["one"]
    assert (q.take(q.rows["two"]) / "record.ogv").exists()
    assert (q.take(q.rows["one"]) / "receipt.json").exists()
    (root / "STOP").touch()
    assert new().loop([]) == 2 and read(root / "status.json")["status"] == "STOP"

    single = base / "one-index.json"
    save(single, dict(jobs=["one.json"], complete=True))
    source = base / "first-r01" / "one"
    source.parent.mkdir()
    child = run.Child([run.WORKER, "--job", base / "one.json", "--out", source],
                      base / "adopt.log", run.ROOT, capture=True)
    assert child.process.wait(5) == 0
    child.close()
    # A successful r01-style local receipt may already have a closed MP4 when adopted.
    prior = run.Child([run.RENDER, source], base / "prior-encode.log", run.ROOT)
    assert prior.process.wait(5) == 0
    prior.close()
    adoption = base / "destination"
    adoption.mkdir()
    q = Queue(adoption, base / "X", base / "E", single)
    q.adopt("first-r01")
    assert q.rows["one"]["phase"] == "publish"
    assert q.loop([]) == 0 and not list((adoption / "takes").iterdir())
    assert q.rows["one"]["phase"] == "review" and q.rows["one"]["external"] == str(source)

    hold = base / "hold"
    hold.mkdir()
    q = Queue(hold, base / "X", base / "E", single)
    run.free = lambda path: 8 * run.G
    assert q.loop([]) == 2 and not list((hold / "takes").iterdir())
    # The Job Object also closes the restricted descendant tree on controller loss.
    pid_file = base / "grandchild.pid"
    command = ("import sys,time,subprocess,pathlib;"
               "p=subprocess.Popen([sys.executable,'-B','-c','import time;time.sleep(20)']);"
               "pathlib.Path(sys.argv[1]).write_text(str(p.pid));time.sleep(20)")
    tree = run.Child(["-c", command, pid_file], base / "tree.log", run.ROOT)
    deadline = time.monotonic() + 6
    while (not pid_file.exists() or not pid_file.stat().st_size) and time.monotonic() < deadline:
        time.sleep(.05)
    grandchild = run.psutil.Process(int(pid_file.read_text()))
    tree.close()
    grandchild.wait(timeout=5)
    assert not grandchild.is_running()

    # Simulate a full X partition with spare space on another volume.
    run.free = lambda path: (13 if path != base / "E" else 80) * run.G
    retry = base / "retry"
    retry.mkdir()
    q = Queue(retry, base / "X", base / "E", single)
    q.refresh()
    q.launch("one", q.rows["one"])
    running = q.active["one"]
    try:
        Queue(retry, base / "X", base / "E", single).recover([])
        raise AssertionError("Prior worker PID not detected")
    except RuntimeError as exc:
        assert "alive" in str(exc)
    assert running.process.wait(5) == 0
    running.close()
    q = Queue(retry, base / "X", base / "E", single)
    assert q.loop([]) == 0 and len(list((retry / "takes").iterdir())) == 1
    assert q.rows["one"]["volume"] == "E"
    r = q.rows["one"]
    report = dict(review, take=r["take"], delivery_sha256=r["delivery_sha256"])
    save(retry / "reviews" / (r["take"] + ".json"), report)
    # Occupied master: no collateral deletion of any approved clip.
    movie = q.take(r) / "record.ogv"
    with movie.open("rb"):
        q = Queue(retry, base / "X", base / "E", single)
        assert q.loop([]) == 0 and q.rows["one"]["release_error"]
    assert movie.is_file() and (q.take(r) / "segments/one/clip.mp4").is_file()
    # User interruption while the capture process is active.
    interrupted = base / "stop"
    interrupted.mkdir()
    q = Queue(interrupted, base / "X", base / "E", single)
    q.refresh()
    q.launch("one", q.rows["one"])
    (interrupted / "STOP").touch()
    while q.active:
        q.poll()
        time.sleep(.05)
    assert q.reason == "STOP" and q.rows["one"]["phase"] == "capture"
    (interrupted / "STOP").rename(interrupted / "STOP-handled")
    q = Queue(interrupted, base / "X", base / "E", single)
    assert q.loop([]) == 0 and len(list((interrupted / "takes").iterdir())) == 2

    # Force one borrowed master without touching the real E drive.
    borrowed = base / "borrowed"
    borrowed.mkdir()
    media_path.SPILL = borrowed / "mock-OGV"
    run.free = lambda path: (9 if path != base / "E" else 80) * run.G
    q = Queue(borrowed, base / "X", base / "E", single)
    assert q.loop([]) == 0
    r = q.rows["one"]
    master = media_path.SPILL / r["take"] / "record.ogv"
    assert r["capture_volume"] == "E" and master.is_file() and not (q.take(r) / "record.ogv").exists()
    assert r["capture_path"] == str(master) and r["volume"] == "E"
    save(borrowed / "reviews" / (r["take"] + ".json"),
         dict(review, take=r["take"], delivery_sha256=r["delivery_sha256"]))
    q = Queue(borrowed, base / "X", base / "E", single)
    assert q.loop([]) == 0 and not master.exists() and q.rows["one"]["released_bytes"] == 7
    assert (q.take(r) / "receipt.json").exists()

    run.save(base / "result.json", dict(peak=peak, overlap=overlap, one_encoder=True, retries=2,
                                        accepted_released_bytes=7, adopted=True, disk_hold=True, stop=True, live_pid=True, interrupted_resume=True,
                                        occupied_retained=True, fallback_volume=True, recovered_receipt=True, tree_closed=True,
                                        single_borrowed_master=True, borrowed_release_bytes=7, preencoded_adopted=True))
    print("PASS")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        sys.exit(fixture())
    smoke()
