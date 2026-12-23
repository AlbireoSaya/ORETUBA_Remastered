"""Dedicated supplementary captures under the already-running J1 controller's Windows seat."""
from contextlib import contextmanager
import ctypes as C
from ctypes import wintypes as W
import errno
import msvcrt
import os
import threading
import argparse
from pathlib import Path
import sys
import time

import psutil

from run_fast import FastQueue
import run
from run import BASE, PROD, J, G, digest, encode_reserve, ident, read, require, save

PID, BIRTH, BATCH = 26044, 1797158904322, "ab24b7941c64"
MUTEX = r"Local\Galgame-DevPipeline-Heavy-v2"
SURGE = BASE / ("surge-" + BATCH)
INDEX = BASE / "routes-dev/surge-r01/index.json"
ORDER = ("044-047", "084-086", "175-176", "139-140", "059-060", "153-156", "210-211")
ALLOWED = tuple("common-surge-" + name for name in ORDER)
kernel = C.WinDLL("kernel32", use_last_error=True)
kernel.OpenMutexW.argtypes = [W.DWORD, W.BOOL, W.LPCWSTR]
kernel.OpenMutexW.restype = W.HANDLE
kernel.WaitForSingleObject.argtypes = [W.HANDLE, W.DWORD]
kernel.ReleaseMutex.argtypes = [W.HANDLE]
kernel.CloseHandle.argtypes = [W.HANDLE]


def locked(path):
    with path.open("rb") as stream:
        try:
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as exc:
            if exc.errno in (errno.EACCES, errno.EDEADLK, errno.EAGAIN):
                return True
            raise
        msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
        return False


def parent():
    process = psutil.Process(PID)
    require(round(process.create_time()*1000) == BIRTH, "Stale controller PID")
    args = process.cmdline()
    require(len(args) == 7 and args[1:4] == ["-B", "-X", "utf8"]
            and Path(args[4]) == J / "queue/run.py" and args[5:] == ["--adopt", "first-r01"],
            "Unexpected controller")
    state = read(PROD / "state.json")
    require(state["batch"] == BATCH and read(PROD / "status.json")["pid"] == PID
            and locked(PROD / "controller.lock"), "Controller lock/batch mismatch")
    require(state["jobs"]["common-002"].get("recorded") and state["jobs"]["common-002"]["phase"] != "rejected",
            "Common 2 prerequisite unavailable")
    return state


def validate(state, jobs):
    names = set(state["jobs"])
    used = set()
    for row in state["jobs"].values():
        path = PROD / "inputs" / (row["sha"] + ".json")
        require(path.resolve() == path and digest(path) == row["sha"], "Primary input changed")
        used.update(read(path)["delivers"])
    for key, job in jobs.items():
        require(key in ALLOWED and job["job_id"] == job["id"] == key and key not in names
                and job["scope"] == "common" and job.get("surge_entry") is True
                and job["entry"]["kind"] == "chapter" and job.get("prerequisite") == "common-002"
                and not job.get("predecessor"), "Not an exclusive supplement: " + key)
        outputs = {s["id"] for s in job["output_segments"]}
        require(outputs and outputs == set(job["delivers"]) and not outputs & used,
                "Conflicting output for " + key)
        used.update(outputs)


def load_jobs():
    require(INDEX.resolve() == INDEX, "Redirected manifest")
    jobs = {}
    for item in read(INDEX)["jobs"]:
        path = INDEX.parent / item
        require(path.resolve() == path and path.parent == INDEX.parent, "Unexpected job path")
        job = read(path)
        require(job["id"] not in jobs, "Duplicate supplement")
        jobs[job["id"]] = job
    require(set(jobs) == set(ALLOWED), "Incomplete or changed supplement list")
    return jobs


class Seat:
    """Wait in one thread for the existing mutex. Ownership never crosses threads."""
    def __init__(self, name=MUTEX):
        self.name = name
        self.owned = threading.Event()
        self.stop = threading.Event()
        self.failed = threading.Event()
        self.thread = threading.Thread(target=self.wait, name="surge-seat", daemon=True)

    def __enter__(self):
        self.mutex = kernel.OpenMutexW(0x100001, False, self.name)
        if not self.mutex:
            raise C.WinError(C.get_last_error())
        code = kernel.WaitForSingleObject(self.mutex, 0)
        if code != 258:
            if code in (0, 128):
                kernel.ReleaseMutex(self.mutex)
            kernel.CloseHandle(self.mutex)
            raise RuntimeError("Expected a held Windows seat")
        self.thread.start()
        return self

    def wait(self):
        while not self.stop.is_set():
            code = kernel.WaitForSingleObject(self.mutex, 100)
            if code in (0, 128):
                self.owned.set()
                self.stop.wait()
                kernel.ReleaseMutex(self.mutex)
                return
            if code != 258:
                self.failed.set()
                return

    def __exit__(self, *args):
        self.stop.set()
        self.thread.join()
        kernel.CloseHandle(self.mutex)


class Surge(FastQueue):
    def __init__(self, seat, jobs, lanes, probe=None):
        self.vsync_probe = probe
        self.seat, self.jobs = seat, jobs
        self.primary = parent()
        super().__init__(SURGE, index=INDEX, lanes=lanes)

    def issue(self):
        # One supplemental lane is admitted per pass. Keep the agreed route sampling order.
        self.started_captures = 0
        super().issue()

    def register(self, path, job):
        require(self.jobs.get(job["id"]) == job, "Plan changed after validation")
        super().register(path, job)
        self.rows[job["id"]]["job_key"] = job["id"]
        self.rows[job["id"]]["priority"] = ALLOWED.index(job["id"])

    def take(self, row):
        # The standard queue can adopt J1/<batch>/<job_id> without changing the save path.
        row["take"] = ident(row["job_key"])
        return self.root / row["take"]

    def other_reservations(self, room):
        other = {}
        for key, row in self.primary["jobs"].items():
            if not row.get("running"):
                continue
            if row["phase"] == "capture":
                movie = Path(row["capture_path"])
                room[row.get("capture_volume", "X")] -= max(0, row["cap"] - (movie.stat().st_size if movie.exists() else 0))
                other[key] = PROD / "takes" / row["take"]
            elif row["phase"] == "encode":
                room["X"] -= encode_reserve(row)
            elif row["phase"] == "publish":
                room[row["volume"]] -= row["size"]
        # Leave room for the primary's next encode even when its serial lane is currently idle.
        room["X"] -= max((encode_reserve(r) for r in self.primary["jobs"].values()
                          if r["phase"] == "capture" and r.get("running")), default=0)
        return other

    def check_parent(self):
        if self.seat.owned.is_set():
            if not self.draining:
                self.event("inherited-seat", parent=PID)
            self.draining = True
            return False
        if self.seat.failed.is_set():
            self.reason = "守卫失效"
            return False
        try:
            self.primary = parent()
            validate(self.primary, self.jobs)
        except (OSError, RuntimeError, ValueError, KeyError, psutil.Error) as exc:
            self.draining = True
            if not self.seat.owned.wait(.35):
                self.reason = "未接持守卫"
            self.event("parent-ended", reason=str(exc), inherited=self.seat.owned.is_set())
            return False
        return not self.seat.owned.is_set()

    def poll(self):
        if (PROD / "STOP").exists():
            self.reason = "主队列 STOP"
        if (PROD / "DRAIN").exists():
            self.draining = True
        if not self.reason:
            self.check_parent()
        super().poll()

    def launch(self, key, row):
        require(row["phase"] == "capture", "Supplement is capture-only")
        if not self.check_parent() or self.draining or self.reason:
            return
        require(key in self.jobs and not (self.root / key).exists(), "Supplement already claimed")
        flag = "WINGLESS_CAPTURE_VSYNC_PROBE"
        os.environ.pop(flag, None)
        if key == self.vsync_probe:
            os.environ[flag] = "disable"
            self.event("vsync-probe", job=key)
        try:
            super().launch(key, row)
        finally:
            os.environ.pop(flag, None)

    def valid_result(self, row):
        super().valid_result(row)
        row["phase"] = "seed"

    def finish(self, key, code, interruption=None):
        super().finish(key, code, interruption)
        row = self.rows[key]
        if row["phase"] != "seed":
            row.update(phase="failed", failed_stage="capture")
        save(self.state_file, self.state)

    def snapshot(self, status="运行中"):
        super().snapshot(status)
        save(self.root / "completed.json", [str(self.take(r)) for r in self.rows.values()
                                           if r.get("recorded") and r["phase"] == "seed"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lanes", type=int, choices=range(1, 8), default=2)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--vsync-probe", choices=ALLOWED)
    args = parser.parse_args()
    jobs = load_jobs()
    validate(parent(), jobs)
    if args.check:
        with Seat():
            print("Validated parent, locked seat, controller and seven separate assignments")
        return 0
    from runtime_host import workspace_path
    workspace_path(SURGE).mkdir(exist_ok=True)
    with workspace_path(SURGE / "surge.lock").open("a+b") as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        require(not (SURGE / "state.json").exists(), "One-shot supplement already claimed")
        require(not any((root / marker).exists() for root in (SURGE, PROD) for marker in ("DRAIN", "STOP")),
                "Drain/stop requested")
        with Seat() as seat:
            run.PHASE["seed"] = "补位录制完成，待接管"
            q = Surge(seat, jobs, args.lanes, args.vsync_probe)
            print(SURGE, flush=True)
            return q.loop([])


if __name__ == "__main__":
    sys.exit(main())
