"""Select the reviewed visual overlay for exactly seven frozen repair claims."""
from contextlib import contextmanager
import importlib.util
from pathlib import Path
import sys

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"r01"))
from holds import reviewed_scope, repairs, p, t, run
from policy import PREFIX, previous, require
from pins import HOST, WORKER, MANIFEST, OVERLAY, AUTOLOAD, CLOCK_ID, EXPECTED, check_log

# Separate globals for the two pinned versions of the same clock verifier.
spec=importlib.util.spec_from_file_location("visual_clock",p.__file__)
clock=importlib.util.module_from_spec(spec)
spec.loader.exec_module(clock)
clock.HOST,clock.WORKER,clock.MANIFEST=HOST,WORKER,MANIFEST
clock.OVERLAY,clock.AUTOLOAD,clock.CLOCK_ID=OVERLAY,AUTOLOAD,CLOCK_ID
clock.PINS={"worker.py":WORKER,"capture_clock.gd":AUTOLOAD,"clock.zip":OVERLAY}
ordinary=p.verify_clock
authorize=p.correction


def scope():
    plan=reviewed_scope()
    for k in EXPECTED:
        plan["jobs"][k]["visual_job"]=k
    return plan


def correction(item):
    key=item.get("visual_job")
    if key is None:
        return authorize(item)
    require(key in EXPECTED and scope()["jobs"][key]==item,"Unrecognized visual repair")


def verify_clock(q,row):
    key=row.get("repair_of")
    if key not in EXPECTED:
        return ordinary(q,row)
    item=q.plan["jobs"][key]
    require(row["sha"]==item["sha"] and row["clock_worker"]==WORKER
            and item["visual_job"]==key,"Visual assignment differs")
    result=clock.verify_clock(q,row)
    require(result["job_id"]==key and "formal/presentation.gd" in result["capture_clock"]["scripts"],
            "Wrong scope or presentation script")
    check_log(key,q.take(row),result)
    return result


@contextmanager
def selected_host(row):
    if row.get("repair_of") not in EXPECTED or row["phase"]!="capture":
        yield
        return
    # Controller methods are synchronous. Child arguments and SHA are durable
    # before launch. No mutation of a worker file or another process's environment.
    ordinary_worker,ordinary_pin=p.worker,p.WORKER
    try:
        p.worker,p.WORKER=clock.worker,WORKER
        yield
    finally:
        p.worker,p.WORKER=ordinary_worker,ordinary_pin


BaseQueue=repairs.RepairQueue


class VisualQueue(BaseQueue):
    def issue(self):
        # Keep every running capture and both encoding lanes visible for resource
        # accounting. Prefer a pending retake at each new admission, but do not
        # idle smaller ordinary jobs behind an oversized or blocked repair.
        front={k for k in self.selected_keys if k in self.ready and run.current("capture",self.rows[k])}
        if not (self.normal and front):
            return super().issue()
        original=self.rows
        with self.scope(lambda k:k in front or k not in original or not run.current("capture",original[k])):
            super().issue()
        if not front.intersection(self.active) and front.intersection(self.hold) and not self.blocked():
            super().issue()

    def launch(self,key,row):
        if row.get("repair_of"):
            # One real attempt per stage. An interrupted stage can only recover
            # by verifying its already sealed result on the next startup.
            require(self.permitted(key) and not row.get("running"),"Unselected repair")
            row["attempts"].setdefault(row["phase"],run.LIMIT-1)
        with selected_host(row):
            return super().launch(key,row)

    def finish(self,key,code,interruption=None):
        if not self.frozen and self.rows[key].get("repair_of") and interruption:
            self.event("repair-interrupted",job=key,reason=interruption)
            interruption=None
        super().finish(key,code,interruption)

    def valid_result(self,row):
        with selected_host(row):
            super().valid_result(row)

    def recover(self,retries):
        # r16 checks the ordinary launcher at restart. Authenticate each
        # interrupted claim against its own exact version before handing off.
        require(self.state["batch"]==t.BATCH and not retries,"Wrong queue or retry mode")
        for k,item in self.plan["jobs"].items():
            p.original(self,k,item)
        for k,row in self.rows.items():
            self.check_identity(k,row)
            if row.get("running"):
                expected=WORKER if row.get("repair_of") in EXPECTED else p.WORKER
                require(self.permitted(k) and (row["phase"]!="capture" or
                        row["running"]["script_sha256"]==expected),"Drain prior controller before switching")
            if row.get("recorded") and k not in self.historical and (
                    k.startswith(PREFIX) or k in self.required or row.get("clock_worker")):
                if k not in self.plan["age_seed_only"] or row.get("clock_worker") or row["phase"]!="seed":
                    verify_clock(self,row)
        p.archive_indices(self)
        self.add_repairs()
        previous.NamedQueue.recover(self,[])
        self.snapshot()


def install():
    p.catalogue,p.correction,p.verify_clock=scope,correction,verify_clock
    repairs.RepairQueue=VisualQueue


def main():
    install()
    if "--status" not in sys.argv:
        clock.worker()
    return repairs.main()

