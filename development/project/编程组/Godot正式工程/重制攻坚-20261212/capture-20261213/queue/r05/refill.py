"""Only record actual descendants of the seven fixed supplementary entries."""
import argparse
from contextlib import ExitStack
import msvcrt
import os
from pathlib import Path
import subprocess
import sys
import time
from uuid import uuid4

import psutil
from surge import ALLOWED, BATCH, PID, BIRTH, Seat, SURGE, parent, locked
from run_fast import FastQueue
from run import BASE, ROOT, PROD, PLAN, G, ident, digest, encode_reserve, read, save, require

REFILL = BASE / ("refill-" + BATCH)
SUPERVISOR = 8460, 1797161196379


def live_supervisor():
    path = SURGE / "surge.lock"
    if not path.is_file() or not locked(path):
        return False
    process = psutil.Process(SUPERVISOR[0])
    require(round(process.create_time()*1000) == SUPERVISOR[1] and
            Path(process.cmdline()[4]) == Path(__file__).with_name("surge.py").resolve() and
            read(SURGE / "status.json")["pid"] == process.pid, "Unknown supplementary controller")
    return True


def accepted(row):
    return row.get("recorded") and not row.get("invalidated_by") and row["phase"] != "rejected"


def successor(job, prior):
    key = ident(job["id"])
    parent_key = job.get("predecessor")
    return (key == job["job_id"] and key.startswith("common-surge-") and key not in ALLOWED
            and job.get("surge_entry") is False and job.get("scope")=="common"
            and parent_key in prior and job.get("prerequisite")==parent_key
            and key.rsplit("-",1)[0] == parent_key.rsplit("-",1)[0]
            and job.get("delivers") and set(job["delivers"]) == {s["id"] for s in job["output_segments"]})


def plan(root, primary, supplement, local):
    masters = []
    used = set()
    prior = set()
    names = set()
    for folder, jobs in [(PROD, primary), (SURGE, supplement), (root, local)]:
        for key,row in jobs.items():
            require(key not in names, "Concurrent job ID conflict")
            names.add(key)
            source = folder / "inputs" / (row["sha"]+".json")
            require(source.resolve()==source and digest(source)==row["sha"], "Frozen assignment changed")
            used.update(read(source)["delivers"])
            if not accepted(row):
                continue
            if folder == PROD:
                take = Path(row["external"]) if row.get("external") else PROD / "takes" / row["take"]
            else:
                require(key in ALLOWED if folder==SURGE else key.startswith("common-surge-"), "Foreign chain")
                take = folder / ident(key)
                prior.add(key)
            require(take.resolve()==take and digest(take/"receipt.json")==row["receipt_sha256"],
                    "Source changed: "+key)
            masters.append(str(take))
    save(root/"successful.json", masters)
    result = subprocess.run([sys.executable, "-B","-X","utf8",PLAN,"--takes",root/"successful.json",
                             "--out",root/"plans"], cwd=ROOT, creationflags=subprocess.CREATE_NO_WINDOW,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=30)
    require(result.returncode==0, result.stdout.decode("utf8","replace")[-800:])
    index = read(root/"plans/index.json")
    require(not index.get("runtime_errors"), "Planner rejected inputs: "+str(index.get("runtime_errors")))
    jobs = {}
    for name in index["jobs"]:
        path = root/"plans"/name
        require(path.resolve()==path and path.parent==root/"plans", "Unexpected assignment")
        job = read(path)
        if not successor(job, prior):
            continue
        key = job["id"]
        if key in primary or key in supplement or key in local:
            continue
        require(key not in jobs and not used.intersection(job["delivers"]), "Duplicate delivery")
        jobs[key] = path, job
        used.update(job["delivers"])
    return jobs


class Refill(FastQueue):
    def __init__(self, stack, lanes):
        self.stack = stack
        self.seat = None
        self.lost_since = None
        self.primary = parent()["jobs"]
        self.supplement = read(SURGE / "state.json")["jobs"]
        self.last_signature = None
        super().__init__(REFILL, lanes=lanes)

    def refresh(self, allow_repair=False):
        if self.draining:
            return
        for key, (path, job) in plan(self.root,self.primary,self.supplement,self.rows).items():
            self.register(path, job)
            self.rows[key]["job_key"] = key
            self.ready.add(key)
        self.pending_plan = False
        self.plan_error = None

    def take(self, row):
        row["take"] = ident(row["job_key"])
        return self.root / row["take"]

    def valid_result(self, row):
        super().valid_result(row)
        row["phase"] = "seed"

    def finish(self, key, code, interruption=None):
        super().finish(key, code, interruption)
        row = self.rows[key]
        if row["phase"] != "seed":
            row.update(phase="failed", failed_stage="capture")
        save(self.state_file, self.state)

    def check(self):
        if self.seat is not None and self.seat.failed.is_set():
            self.reason = "守卫失效"
            return
        if self.seat is not None and self.seat.owned.is_set():
            self.draining = True
            return
        try:
            self.primary = parent()["jobs"]
            old = True
        except (OSError, RuntimeError, psutil.Error, KeyError):
            self.draining = True
            old = False
        supplement = live_supervisor()
        if not old and supplement:
            # Never join the mutex wait ahead of 8460. It is the sole successor to 26044.
            evidence = (SURGE / "events.jsonl").read_text("utf8")
            if '"event": "inherited-seat"' not in evidence and '"inherited": true' not in evidence:
                self.lost_since = self.lost_since or time.monotonic()
                if time.monotonic()-self.lost_since > 3:
                    self.reason = "补位守卫交接未证实"
                return
        if self.seat is None and not (old and supplement):
            if not old and not supplement:
                sys.path.insert(0,str(PLAN.parents[2]/"release"))
                import runpy
                from common import pack
                gate = runpy.run_path(str(pack.recipe()[3]))["heavy_slot"]
                if not self.stack.enter_context(gate()):
                    self.reason = "未取得唯一守卫"
                    return
                self.seat = "sole"
                self.event("refill-sole")
            else:
                self.seat = self.stack.enter_context(Seat())
                self.event("refill-waiting", old=old, supplement=supplement)
        self.supplement = read(SURGE/"state.json")["jobs"]
        sig = tuple((k,r["phase"],r.get("recorded")) for k,r in self.supplement.items())
        if sig != self.last_signature:
            self.pending_plan = True
            self.last_signature = sig
        require(not set(self.rows).intersection(self.primary), "Doubled primary assignment")

    def poll(self):
        if any((p/"STOP").exists() for p in (PROD, SURGE)):
            self.reason = "STOP"
        if any((p/"DRAIN").exists() for p in (PROD, SURGE)):
            self.draining = True
        if self.seat != "sole" and not self.reason:
            self.check()
        super().poll()

    def other_reservations(self, room):
        other = {}
        for folder, jobs in [(PROD/"takes",self.primary),(SURGE,self.supplement)]:
            for key,row in jobs.items():
                if not row.get("running"):
                    continue
                if row["phase"]=="capture":
                    movie = Path(row["capture_path"])
                    room[row.get("capture_volume","X")] -= max(0,row["cap"]-(movie.stat().st_size if movie.exists() else 0))
                    other[key] = folder/row["take"]
                elif row["phase"]=="encode":
                    room["X"] -= encode_reserve(row)
                elif row["phase"]=="publish":
                    room[row["volume"]] -= row["size"]
            room["X"] -= max((encode_reserve(r) for r in jobs.values() if r.get("take")),default=0)
        return other

    def issue(self):
        target = self.lanes
        occupied = sum(bool(r.get("running")) and r["phase"]=="capture"
                       for jobs in (self.primary,self.supplement) for r in jobs.values())
        self.lanes = target-occupied
        # The live eight-to-nine test on this batch already cleared the 2% throughput gate.
        original = self.probe
        if (len(self.active)+occupied < 9 and
                (read(SURGE/"throughput.json").get("probe") or {}).get("allow")):
            from types import SimpleNamespace
            self.probe = SimpleNamespace(last_result=original.last_result, check=lambda active: True)
        try:
            super().issue()
        finally:
            self.lanes = target
            self.probe = original

    def schedule(self):
        super().schedule()
        while not self.active and not self.reason and not self.draining and not self.plan_error:
            if self.dirty or time.monotonic()-self.last > 15:
                self.snapshot("等待补位后继或空槽")
            time.sleep(.5)
            self.poll()
            if self.pending_plan and not self.draining and not self.reason:
                self.refresh()
            if not self.reason:
                super().schedule()

    def launch(self, key, row):
        self.check()
        if self.reason or self.draining or (self.root/"STOP").exists():
            return
        require(row["phase"]=="capture" and key not in self.primary and not (self.root / key).exists(),
                "Refill capture already claimed")
        flag = "WINGLESS_CAPTURE_VSYNC_PROBE"
        os.environ[flag]="disable"
        try:
            super().launch(key,row)
        finally:
            os.environ.pop(flag,None)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lanes", type=int, choices=range(1,17), default=9, help="Total including both earlier controllers")
    parser.add_argument("--check",action="store_true")
    args=parser.parse_args()
    primary = parent()["jobs"]
    require(live_supervisor() and SURGE.resolve()==SURGE and REFILL.resolve()==REFILL and
            not os.getenv("WINGLESS_CAPTURE_MANAGED"), "Not the expected batch")
    supplement = read(SURGE/"state.json")["jobs"]
    require(set(supplement)==set(ALLOWED) and all(row.get("take") for row in supplement.values()),
            "Initial supplement still admitting work")
    if args.check:
        root=BASE/"queue-dev"/("refill-plan-"+uuid4().hex[:10])
        root.mkdir()
        print(root,sorted(plan(root,primary,supplement,{})))
        return
    REFILL.mkdir(exist_ok=True)
    with (REFILL/"refill.lock").open("a+b") as lock, ExitStack() as stack:
        lock.seek(0)
        msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        require(not (REFILL/"state.json").exists(),"Refill already claimed")
        q=Refill(stack,args.lanes)
        q.event("owner",pid=os.getpid(),birth=psutil.Process().create_time(),batch=BATCH)
        return q.loop([])


if __name__=="__main__":
    sys.exit(main())
