"""Synthetic live handoff, no real game, production access or shared mutex."""
import ctypes as C
from ctypes import wintypes as W
import os
from pathlib import Path
import sys
import threading
import time
from uuid import uuid4

import run_primary as primary
import run_fast
import run
import surge
from run import BASE, read, save


def child():
    out = Path(sys.argv[4])
    assert out.is_relative_to(BASE / "queue-dev")
    out.mkdir()
    assert os.getenv("WINGLESS_CAPTURE_MANAGED") == "1"
    mode = os.getenv("WINGLESS_CAPTURE_VSYNC_PROBE", "default")
    save(out / "mode.json", dict(mode=mode))
    deadline = time.monotonic() + 12
    while not (out.parents[1] / "done").exists():
        assert time.monotonic() < deadline and not (out / "STOP").exists()
        time.sleep(.04)


def smoke():
    base = BASE / "queue-dev" / ("transfer-" + uuid4().hex[:10])
    base.mkdir()
    print(base, flush=True)
    primary.SURGE = base / "surge-test"
    primary.SURGE.mkdir()
    primary.verify_supervisor = lambda: None
    run_fast.free = lambda path: 200*run.G
    run.WORKER = Path(__file__).resolve()
    run.RENDER = base / "forbidden.py"
    def supplement(active):
        jobs = {k: dict(phase="capture", running={"pid":4444}, capture_volume="X",
                        capture_path=str(primary.SURGE/k/"record.ogv"), cap=1000)
                if active else dict(phase="failed") for k in primary.ALLOWED[:2]}
        save(primary.SURGE / "state.json", dict(jobs=jobs))
    supplement(True)
    name = "Local\\J1-Test-Transfer-" + uuid4().hex
    kernel = surge.kernel
    kernel.CreateMutexW.argtypes = [C.c_void_p, W.BOOL, W.LPCWSTR]
    kernel.CreateMutexW.restype = W.HANDLE
    ready, release = threading.Event(), threading.Event()
    def owner():
        h = kernel.CreateMutexW(None, True, name)
        assert h
        ready.set()
        release.wait(timeout=18)
        supplement(False)
        kernel.ReleaseMutex(h)
        kernel.CloseHandle(h)
    old = threading.Thread(target=owner, daemon=True)
    old.start()
    assert ready.wait(2)
    class Trial(primary.PrimaryQueue):
        launch_gap = .05
        pass_count = 0
        def schedule(self):
            assert time.monotonic() - self.meter.started < 14
            super().schedule()
            self.pass_count += 1
            if self.pass_count == 2:
                assert len(self.foreign)==2 and len(self.active)==1 and self.lanes==3
                assert set(self.active).isdisjoint(primary.ALLOWED)
                self.vsync = "default"
                release.set()
                assert self.loan.owned.wait(2)
            if len(self.active) == 3:
                assert not self.foreign and self.loan is None
                (self.root / "DRAIN").touch()
                (self.root / "done").touch()
        def valid_result(self, row):
            assert (self.take(row)/"mode.json").is_file()
            row.update(phase="seed")
    root = base / "primary"
    root.mkdir()
    keys = [primary.ALLOWED[0], "normal1", "normal2", "normal3"]
    for i, key in enumerate(keys):
        save(base / (key+".json"), dict(id=key, job_id=key, scope="common", title=key, priority=i,
             max_bytes=1000, max_wall_seconds=100, max_raster_seconds=50))
    save(base / "index.json", dict(jobs=[k+".json" for k in keys]))
    with surge.Seat(name) as seat:
        q = Trial(root, base/"X", base/"E", index=base/"index.json", lanes=3)
        q.state["batch"] = primary.BATCH
        q.isolation.script = base / "no-isolation.py"
        q.loan = seat
        assert q.loop([]) == 2 and q.reason == "DRAIN"
    modes = [read(p)["mode"] for p in root.glob("takes/*/mode.json")]
    assert modes.count("disable")==1 and modes.count("default")==2, modes
    save(base / "result.json", dict(overlap_foreign=2, overlap_primary=1, after_inherit=3,
         no_duplicate=True, vsync_modes=modes, drain=True))
    print("PASS")


if __name__ == "__main__":
    child() if len(sys.argv)>1 else smoke()
