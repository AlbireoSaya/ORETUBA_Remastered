"""Use a private synthetic mutex, tiny dummy child processes and J1/queue-dev only."""
import ctypes as C
from ctypes import wintypes as W
from pathlib import Path
import os
import sys
import threading
import time
from uuid import uuid4

import surge
import run
from run import BASE, read, save


def fake():
    out = Path(sys.argv[4])
    assert out.is_relative_to(BASE / "queue-dev")
    out.mkdir()
    assert bool(os.getenv("WINGLESS_CAPTURE_VSYNC_PROBE")) == (out.name == surge.ALLOWED[0])
    assert os.environ["WINGLESS_CAPTURE_MANAGED"] == "1"
    until = time.monotonic()+16
    while not (out.parent / "allow-exit").exists():
        assert time.monotonic()<until and not (out / "STOP").exists()
        time.sleep(.05)
    (out/"done").touch()


def smoke():
    base = BASE / "queue-dev" / ("surge-" + uuid4().hex[:10])
    base.mkdir()
    print(base, flush=True)
    surge.PROD, surge.SURGE = base/"other", base/"supplement"
    surge.SURGE.mkdir()
    surge.parent = lambda: dict(jobs={})
    run.WORKER = Path(__file__).resolve()
    run.RENDER = base/"forbidden.py"
    run_fast = sys.modules["run_fast"]
    run_fast.free = lambda path: 200 * run.G
    name = "Local\\J1-Synthetic-" + uuid4().hex
    kernel = surge.kernel
    kernel.CreateMutexW.argtypes = [C.c_void_p, W.BOOL, W.LPCWSTR]
    kernel.CreateMutexW.restype = W.HANDLE
    ready, release = threading.Event(), threading.Event()
    def owner():
        h = kernel.CreateMutexW(None, True, name)
        assert h
        ready.set()
        release.wait(timeout=18)
        kernel.ReleaseMutex(h)
        kernel.CloseHandle(h)
    old = threading.Thread(target=owner, daemon=True)
    old.start()
    assert ready.wait(2)
    class Trial(surge.Surge):
        launch_gap = .05
        def schedule(self):
            assert time.monotonic()-self.meter.started < 14
            super().schedule()
            if len(self.active) == 2:
                (self.root / "LANES").write_text("4")
            if len(self.active) == 4 and not release.is_set():
                release.set()
                assert self.seat.owned.wait(2)
                (self.root / "allow-exit").touch()
        def valid_result(self, row):
            assert (self.take(row) / "done").is_file()
            row.update(phase="seed", recorded=True)
    with surge.Seat(name) as seat:
        q = Trial(seat, surge.load_jobs(), 2, surge.ALLOWED[0])
        assert q.loop([]) == 2
        assert seat.owned.is_set() and q.reason == "DRAIN"
        assert len(read(q.root / "completed.json")) == 4
        assert all((q.root / name / "done").exists() for name in surge.ALLOWED[:4])
    save(base/"result.json", dict(inherited_mutex=True, additional_slots=[2,4], one_vsync_probe=True,
         finished_in_flight=4, no_new_after_handoff=True, primary_unchanged=True))
    print("PASS")


if __name__ == "__main__":
    fake() if len(sys.argv)>1 else smoke()
