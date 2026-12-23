"""Normal r05 launch after the r03 controller, index helper and supplementary captures."""
from contextlib import contextmanager, ExitStack
from pathlib import Path
import argparse
import msvcrt
import os
import sys
import time

import psutil

from run_fast import FastQueue, display
from overlap import Overlap
import run
from encode_surge import BRIDGE, busy as gpu_busy
from handoff import Custody, refill_locked
from refill import REFILL, successor
from recover_encoded import closed_encoder, verify_complete
from run import J, PROD, ident, digest, read, require, save
from surge import PID, BIRTH, BATCH, SURGE, ALLOWED, Seat, locked

GPU = J / "encode/gpu/render-r02.py"
GPU_SHA = "1ce8cc79d804ffcfd1693f6ac53fc91bc3c6fb859dc0f45c058bb77af9c66df7"


def verify_gpu():
    require(GPU.is_file() and GPU.resolve() == GPU and digest(GPU) == GPU_SHA,
            "GPU r02 renderer absent or changed")


INDEX_HELPER = 17208, 1797160438551
SUPERVISOR = 8460, 1797161196379


def alive(pid, birth):
    try:
        return round(psutil.Process(pid).create_time()*1000) == birth
    except psutil.NoSuchProcess:
        return False


def wait_handoff(root, supplement):
    last = None
    while True:
        if (root / "STOP").exists() or (root / "DRAIN").exists():
            return False
        waiting = []
        if alive(PID, BIRTH):
            waiting.append("原控制器")
        if alive(*INDEX_HELPER):
            waiting.append("补片索引合并")
        if not waiting:
            return True
        if last != waiting:
            print("等待" + "、".join(waiting) + "自然结束", flush=True)
            last = waiting
        time.sleep(3)


@contextmanager
def exclusive(path):
    from runtime_host import workspace_path
    with workspace_path(path).open("a+b") as handle:
        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        yield


def adopt_supplement(queue, folder, live=False, refill=False):
    """Trust closed receipts only, including ones whose controller died after worker success."""
    if not (folder / "state.json").is_file():
        return
    require(queue.state["batch"] == BATCH and folder.resolve() == folder and folder.parent == queue.root.parent,
            "Supplement belongs to another production batch")
    state = read(folder / "state.json")
    for key, original in state["jobs"].items():
        require((key in ALLOWED) if not refill else (key.startswith("common-surge-") and key not in ALLOWED),
                "Unexpected supplemental job")
        take = folder / key
        if any(record["row"].get("external") == str(take) for record in queue.state.get("history", [])):
            continue
        old = queue.rows.get(key)
        if old and old.get("external") == str(take):
            continue
        if original.get("running"):
            if live:
                continue
            run = original["running"]
            require(not run.get("pid") or not alive(run["pid"], round(run["born"] * 1000)),
                    f"Supplement still running: {key}")
        receipt = take / "receipt.json"
        if not receipt.is_file() or (take / "STOP").exists():
            continue
        require(take.resolve() == take and receipt.resolve() == receipt, "Redirected supplementary take")
        info = read(receipt)
        if info.get("status") != "recorded_review_pending":
            continue
        require(not old or (old["phase"] == "capture" and not old.get("take")), "Duplicate production job")
        assignment = take / "assignment.json"
        source = folder / "inputs" / (original["sha"]+".json")
        job = read(assignment)
        if refill:
            prior = {k for k,r in queue.rows.items() if r.get("recorded") and
                     not r.get("invalidated_by") and r["phase"] != "rejected"}
            if job.get("predecessor") not in prior:
                continue
            require(successor(job,prior), "Changed refill parent")
            ancestor = queue.rows[job["predecessor"]]
            require(ancestor.get("external") in (str(SURGE/job["predecessor"]), str(REFILL/job["predecessor"]))
                    and job["entry"]["seed_files"] == read(queue.take(ancestor)/"receipt.json")["checkpoint_files"],
                    "Refill is bound to a different parent checkpoint")
        else:
            require(job["surge_entry"] is True and job["prerequisite"]=="common-002",
                    "Wrong supplemental predecessor")
        require(assignment.resolve() == assignment and source.resolve() == source
                and digest(source) == original["sha"] and job == read(source)
                and job["id"] == job["job_id"] == key and job["scope"] == "common"
                and not job.get("defer_handoff"), "Supplemental assignment changed")
        require(queue.rows["common-002"].get("recorded")
                and queue.rows["common-002"]["phase"] != "rejected", "Revoked primary prerequisite")
        if (take/"encode.lock").exists() and locked(take/"encode.lock"):
            queue.deferred.add(take/"encode.lock")
            continue
        from media_path import capture_path
        master = capture_path(take, info)
        require(digest(master) == info["capture_sha256"]
                and str(master) == original["capture_path"]
                and (not original.get("receipt_sha256") or original["receipt_sha256"] == digest(receipt)),
                "Changed supplemental master or receipt")
        for leaf, field in (("timeline.jsonl","timeline_sha256"), ("desktop.json","desktop_sha256"),
                            ("terminal.json","terminal_sha256")):
            require((take / leaf).resolve() == take / leaf and digest(take / leaf) == info[field],
                    "Changed supplemental evidence: " + leaf)
        queue.register(assignment, job)
        row = queue.rows[key]
        row.update(external=str(take), take=key, capture_volume=info.get("capture_volume", "X"),
                   capture_path=str(master))
        queue.valid_result(row)
        if row["phase"] == "encode":
            report = take / "encode.json"
            if report.exists() and read(report).get("ok"):
                with closed_encoder(take):
                    verify_complete(take, read(report))
                    queue.valid_result(row)
            elif report.exists() or (take/"segments").exists() or (take/"encode.lock").exists():
                row["encoding_started"] = True
        queue.event("adopt-supplement", job=key, take=str(take), next=row["phase"])
        save(queue.state_file, queue.state)


def supplement_locked():
    path = SURGE / "surge.lock"
    return path.is_file() and locked(path)


def verify_supervisor():
    require(alive(*SUPERVISOR) and supplement_locked(), "Supplement controller identity changed")
    command = psutil.Process(SUPERVISOR[0]).cmdline()
    require(Path(command[4]) == Path(__file__).resolve().with_name("surge.py")
            and read(SURGE / "status.json")["pid"] == SUPERVISOR[0], "Different supplement controller")
    require(not alive(PID, BIRTH), "Legacy controller still running")


@contextmanager
def primary_seat(queue):
    from common import heavy
    if supplement_locked() or refill_locked():
        require(queue.state["batch"] == BATCH and SURGE.resolve() == SURGE, "Wrong supplemental run")
        with ExitStack() as stack:
            queue.loan = Custody(stack)
            queue.loan.ready()
            queue.observe_supplement()
            require(not queue.reason, "Supplementary seat lost")
            yield
        return
    with heavy():
        yield


class PrimaryQueue(FastQueue):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.isolation = Overlap(self.root)
        self.vsync = "disable"
        self.encoder = "cpu"
        self.deferred = set()
        self.bridge_wait = False
        self.claimed = set(ALLOWED)
        self.external_paths = {}
        self.loan = None
        self.foreign = {}
        self.last_handoff = None

    def import_closed(self):
        self.deferred.clear()
        if self.root == PROD and gpu_busy():
            self.bridge_wait = True
            return
        self.bridge_wait = False
        adopt_supplement(self, SURGE, live=self.loan is not None)
        if self.root == PROD:
            adopt_supplement(self, REFILL, live=self.loan is not None, refill=True)
        self.pending_plan = True

    def observe_supplement(self):
        if (self.bridge_wait and not gpu_busy()) or any(not p.exists() or not locked(p) for p in self.deferred):
            self.import_closed()
        if self.loan is None:
            return
        if isinstance(self.loan, Custody):
            self.loan.refresh()
        elif not self.loan.owned.is_set():
            verify_supervisor()
        if self.loan.failed.is_set():
            self.reason = "交接守卫失效"
            return
        if self.loan.owned.is_set():
            self.loan = None
            self.foreign = {}
            self.external_paths = {}
            self.import_closed()
            self.event("primary-seat-acquired")
            return
        jobs = {}
        self.external_paths = {}
        for folder in ([SURGE,REFILL] if self.root==PROD else [SURGE]):
            if not (folder/"state.json").is_file():
                continue
            state = read(folder/"state.json")
            for k,r in state["jobs"].items():
                require(k not in jobs and (k in ALLOWED if folder==SURGE else
                        k.startswith("common-surge-") and k not in ALLOWED), "Unknown concurrent job")
                jobs[k] = r
                self.claimed.add(k)
                if r.get("running"):
                    self.external_paths[k] = folder/k
        self.foreign = {k:r for k,r in jobs.items() if r.get("running")}
        signature = tuple((k,r["phase"],r.get("recorded")) for k,r in jobs.items())
        if self.last_handoff != signature:
            self.import_closed()
            self.last_handoff = signature
            self.event("primary-share", remaining=sorted(self.foreign))

    def other_reservations(self, room):
        for row in self.foreign.values():
            movie = Path(row["capture_path"])
            room[row.get("capture_volume", "X")] -= max(0, row["cap"] - (movie.stat().st_size if movie.exists() else 0))
        if self.bridge_wait and (BRIDGE/"status.json").exists():
            claim = read(BRIDGE/"status.json")
            if claim.get("current"):
                room["X"] -= run.encode_reserve(claim)
        return self.external_paths

    def issue(self):
        target = self.lanes
        self.lanes = target-len(self.foreign)
        if self.loan is not None:
            self.ready.difference_update(self.claimed)
        if self.bridge_wait or self.deferred:
            self.ready.difference_update(k for k in list(self.ready) if k.startswith("common-surge-"))
        try:
            super().issue()
        finally:
            self.lanes = target

    def schedule(self):
        super().schedule()
        while (self.loan is not None or self.bridge_wait or self.deferred) and not self.active and not self.reason and not self.draining:
            if self.dirty or time.monotonic()-self.last > 15:
                self.snapshot("等待补位空槽")
            time.sleep(.5)
            self.poll()
            if self.reason:
                break
            if self.pending_plan and not self.drain_requested():
                self.refresh()
            super().schedule()

    def launch(self, key, row):
        if self.loan is not None and self.loan.failed.is_set():
            self.reason = "交接守卫失效"
            return
        if self.loan is not None and key in self.claimed and row["phase"] == "capture":
            return
        if row["phase"]=="encode" and self.bridge_wait:
            self.hold[key]="等待 GPU 辅助编码收尾"
            return
        previous = run.RENDER
        if row["phase"]=="encode" and self.encoder=="gpu":
            verify_gpu()
            run.RENDER = GPU
        flag = "WINGLESS_CAPTURE_VSYNC_PROBE"
        os.environ.pop(flag, None)
        if row["phase"] == "capture" and self.vsync == "disable":
            os.environ[flag] = "disable"
        try:
            super().launch(key, row)
        finally:
            run.RENDER = previous
            os.environ.pop(flag, None)

    def poll(self):
        self.observe_supplement()
        super().poll()
        try:
            self.isolation.poll(self)
        except Exception as exc:
            message = str(exc)
            if self.isolation.error != message:
                self.isolation.error = message
                self.event("overlap-unavailable", error=message)

    def loop(self, retries):
        try:
            return super().loop(retries)
        finally:
            if self.isolation.process:
                self.isolation.close()
                self.event("overlap-unfinished", report=str(self.isolation.output))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lanes", type=int, choices=range(1,17), default=4)
    parser.add_argument("--retry", action="append", default=[], metavar="JOB")
    parser.add_argument("--accept-encoded", action="append", default=[], metavar="JOB")
    parser.add_argument("--batch")
    parser.add_argument("--status", action="store_true")
    parser.add_argument("--vsync", choices=("disable","default"), default="disable")
    parser.add_argument("--encoder",choices=("cpu","gpu"),default="cpu")
    args = parser.parse_args()
    if args.status:
        any_report = False
        roots = ([SURGE] if supplement_locked() else []) + ([REFILL] if refill_locked() else [])
        for root in roots+[PROD]:
            path = root / "throughput.json"
            if path.is_file():
                print(root.name)
                display(read(path))
                any_report = True
        if not any_report:
            print("尚无 r05 吞吐快照")
        return 0
    if args.encoder=="gpu":
        verify_gpu()
    require(not os.getenv("WINGLESS_CAPTURE_MANAGED"), "Do not launch from a managed worker")
    require(not args.accept_encoded or args.batch, "Specify --batch when accepting manual repairs")
    if not wait_handoff(PROD, SURGE):
        return 2
    from runtime_host import workspace_path, prepare_seed
    sys.path.insert(0, str(J.parent / "release"))
    require(workspace_path(PROD / "state.json", file=True), "Existing production state required")
    with exclusive(PROD / "controller.lock"):
        for name in ("inputs", "takes", "logs", "plans", "reviews", "state.json", "status.json",
                     "events.jsonl", "delivery-index.json", "LANES", "throughput.json", "throughput.jsonl"):
            workspace_path(PROD / name)
        queue = PrimaryQueue(lanes=args.lanes)
        queue.vsync = args.vsync
        queue.encoder = args.encoder
        if any((PROD / marker).exists() for marker in ("STOP", "DRAIN")):
            return 2
        for key in args.accept_encoded:
            queue.accept_encoded(ident(key), ident(args.batch))
        if queue.state["batch"] == BATCH:
            repaired = queue.rows["common-002"]
            if repaired["phase"] == "failed" and repaired["failed_stage"] == "encode":
                queue.accept_encoded("common-002", BATCH, published_only=True)
        with primary_seat(queue):
            if any((PROD / marker).exists() for marker in ("STOP", "DRAIN")):
                return 2
            prepare_seed()
            if queue.loan is None:
                queue.import_closed()
            return queue.loop(args.retry)


if __name__ == "__main__":
    sys.exit(main())
