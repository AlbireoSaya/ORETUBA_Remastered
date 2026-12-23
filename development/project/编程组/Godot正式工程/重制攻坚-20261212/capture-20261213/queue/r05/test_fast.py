"""Real Windows child processes, tiny fictional media, no actual engine or production data."""
from pathlib import Path
import json
import os
import sys
import time
from uuid import uuid4

from run_fast import FastQueue, Meter, display
import run_fast
import run
from run import BASE, save, read


def fake_capture():
    out = Path(sys.argv[4])
    assert out.is_relative_to(BASE / "queue-dev")
    out.mkdir()
    assert os.environ["WINGLESS_CAPTURE_MEDIA_VOLUME"] == "X"
    assert os.environ["WINGLESS_CAPTURE_MANAGED"] == "1"
    deadline = time.monotonic() + 60
    i = 0
    with (out / "timeline.jsonl").open("w") as stream:
        while not (out.parents[1] / "close-fixture").exists():
            assert not (out / "STOP").exists() and time.monotonic() < deadline
            i += 1
            stream.write(json.dumps({"event": "heartbeat", "frame": i * 3}) + "\n")
            stream.flush()
            time.sleep(.05)
    save(out / "fixture.json", dict(frames=i*3))


class Trial(FastQueue):
    launch_gap = .05
    steps = 0

    def valid_result(self, row):
        assert read(self.take(row) / "fixture.json")["frames"] > 0
        row["phase"] = "seed"

    def schedule(self):
        assert time.monotonic() - self.meter.started < 50
        super().schedule()
        control = self.root / "LANES"
        if self.steps == 0 and len(self.active) == 4:
            assert self.lanes == 4
            control.write_text("6\n", encoding="utf-8-sig")
            self.steps += 1
        elif self.steps == 1 and len(self.active) == 6:
            assert self.lanes == 6
            control.write_text("7")
            self.steps += 1
        elif self.steps == 2 and len(self.active) == 7:
            assert self.lanes == 7
            self.before = {p.process.pid for p in self.active.values()}
            assert len(self.before) == 7
            control.write_text("17")
            self.steps += 1
        elif self.steps == 3:
            assert self.control_error and self.lanes == 7
            control.write_text("1")
            self.steps += 1
        elif self.steps == 4:
            assert self.lanes == 1 and self.before == {p.process.pid for p in self.active.values()}
            self.snapshot()
            report = read(self.root / "throughput.json")
            assert report["recording"] == 7 and report["requested"] == 1 and report["raw_fps"] > 0
            display(report)
            (self.root / "DRAIN").touch()
            (self.root / "close-fixture").touch()
            self.steps += 1


def smoke():
    root = BASE / "queue-dev" / ("fast-" + uuid4().hex[:10])
    root.mkdir()
    print(root, flush=True)
    run.WORKER = Path(__file__).resolve()
    run.RENDER = root / "never-start-real-renderer.py"
    names = [f"test-{i}" for i in range(9)]
    for i, key in enumerate(names):
        save(root / (key+".json"), dict(id=key, job_id=key, title=key, priority=i, scope="common",
             max_bytes=20000, max_wall_seconds=600, max_raster_seconds=90-i, delivers=[], output_segments=[]))
    index = root / "index.json"
    save(index, dict(jobs=[key+".json" for key in names], complete=False))
    q = Trial(root, root/"X", root/"E", index=index, lanes=4)
    assert q.loop([]) == 2 and q.reason == "DRAIN" and q.steps == 5
    events = [json.loads(line) for line in (root / "events.jsonl").read_text("utf8").splitlines()]
    order = [row["job"] for row in events if row["event"] == "start"]
    assert order == ["test-0","test-8","test-7","test-6","test-1","test-5","test-4"], order
    assert not any(row["event"] == "stop-request" for row in events)
    assert read(root / "throughput.json")["stages"]["capture"]["ok"] == 7
    (root / "LANES").rename(root / "LANES.done")
    q.update_lanes()
    assert q.lanes == 4
    (root / "LANES").write_text("16")
    q.update_lanes()
    assert q.lanes == 16
    probe = run_fast.ScalingProbe()
    def stage_sample(count, t, rate):
        return probe.check({i:i for i in range(count)}, t=t, sampler=lambda _:t*rate)
    assert not stage_sample(7,0,10) and not stage_sample(7,12,10)
    assert stage_sample(7,72,10) and probe.last_result["fps"] == 70
    assert not stage_sample(8,73,8) and not stage_sample(8,85,8)
    assert not stage_sample(8,145,8) and not probe.last_result["allow"]
    assert not stage_sample(8,180,12)
    assert stage_sample(8,265,12)
    m = Meter()
    for n in (95, 95, 98, 99):
        m.sample_cpu(n)
    assert m.cpu_hold
    m.sample_cpu(89)
    m.sample_cpu(88)
    assert not m.cpu_hold
    save(root / "result.json", dict(limits=[4,6,7,1,4,16], throughput_probe=True, peak_children=7, downgrade_no_kill=True,
        invalid_limit_retained=True, no_new_after_drain=True, natural_exits=7,
        order=order, cpu_hold_resume=True, measured_fps=True))
    print("PASS")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        fake_capture()
    else:
        smoke()
