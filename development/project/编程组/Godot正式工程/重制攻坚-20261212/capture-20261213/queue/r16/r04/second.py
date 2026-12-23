"""A second set of isolated retakes. Only repaired 193 uses a derived assignment."""
from contextlib import contextmanager
from copy import deepcopy
from collections import Counter
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import re
import sys

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"r03"))
from deferred import list_jobs, original, v, t, run, require, previous
from policy import PREFIX
from visual import p
import legacy024
import b02

PARENT="common-191"
CHILD="common-193"
PR=PREFIX+PARENT
CR=PREFIX+CHILD
RELATIVES=["formal-saves-cleared/quick-02.a.save","formal-save-mode/active.a.dat"]
spec=importlib.util.spec_from_file_location("second_clock",p.__file__)
clock=importlib.util.module_from_spec(spec)
spec.loader.exec_module(clock)
clock.HOST,clock.WORKER,clock.MANIFEST=b02.HOST,b02.WORKER,b02.MANIFEST
clock.OVERLAY,clock.AUTOLOAD,clock.CLOCK_ID=b02.OVERLAY,b02.AUTOLOAD,b02.CLOCK_ID
clock.PINS={"worker.py":clock.WORKER,"capture_clock.gd":clock.AUTOLOAD,"clock.zip":clock.OVERLAY}


def scope():
    plan=v.scope()
    for k,old in list_jobs().items():
        path=run.PROD/"inputs"/(old["assignment_sha256"]+".json")
        take=run.PROD/"takes"/old["take"]
        plan["jobs"][k]=dict(id=k,sha=old["assignment_sha256"],input=str(path),take=str(take),
            entry=t.document(path,old["assignment_sha256"])["entry"],old_phase=old["phase"],
            group="residual_layer",delivers=[old["id"]],receipt_sha256=old["receipt_sha256"],
            timeline_sha256=t.document(take/"receipt.json",old["receipt_sha256"])["timeline_sha256"])
    return plan


def correction(item):
    if item.get("group")!="residual_layer":
        return v.correction(item)
    key=item["id"]
    require(key in b02.EXPECTED and item["sha"]==list_jobs()[key]["assignment_sha256"],"Unknown second repair")


def verify_clock(q,row):
    k=row.get("repair_of")
    if k not in b02.EXPECTED:
        return v.verify_clock(q,row)
    require(row["clock_worker"]==clock.WORKER and row["owner"]==t.BATCH
            and q.plan["jobs"][k]["receipt_sha256"]==row["original_sha256"],"Wrong second batch")
    receipt=clock.verify_clock(q,row)
    require(receipt["job_id"]==k and t.document(q.take(row)/"assignment.json")==
            t.document(q.root/"inputs"/(row["sha"]+".json"),row["sha"]),"Different retake input")
    b02.check_log(k,q.take(row),receipt)
    return receipt


def derive(q):
    """Bind the complete 191 seal and both exact quick-save files. No global plan edits."""
    parent=q.state["r16_repairs"][PR]
    original191=q.plan["jobs"][PARENT]
    require(parent["recorded"] is True and parent["repair_of"]==PARENT and parent["owner"]==t.BATCH
        and parent["sha"]==original191["sha"] and parent["original_sha256"]==original191["receipt_sha256"]
        and re.fullmatch(r"repair-common-191-[a-f0-9]{10}",parent["take"])
        and not any(parent.get(k) for k in ("external","invalidated_by","seed_blocked"))
        and parent["phase"] in ("encode","publish","review","accepted","failed","rejected"),
        "Unbound 191 correction")
    take=q.take(parent)
    require(take.resolve(strict=True)==take and not (take/"STOP").exists(),"191 unavailable")
    receipt=verify_clock(q,parent)
    term=t.document(take/"terminal.json",receipt["terminal_sha256"])
    require(receipt["status"]=="recorded_review_pending" and receipt["closed"] and receipt["managed"]
        and term==receipt["terminal"] and term["all_ages"] is True and term["code"]==0
        and term["checkpoint_written"] is True and term["checkpoint_key"]=="quick-02",
        "191 checkpoint not closed")
    end=term["end_reference"]
    require((end["source"],end["scene"],end["step"])==("OT","s01_08c4.sob","ot-approx:s01_08c4.sob:740"),
            "Wrong 191 end reference")
    seeds=receipt["checkpoint_files"]
    original193=q.plan["jobs"][CHILD]
    job=t.document(Path(original193["input"]),original193["sha"])
    entry=job["entry"]
    require(job["predecessor"]==job["prerequisite"]==PARENT and entry["kind"]=="slot"
            and job["expected_first_steps"]=={"OT:s01_08c4.sob":end["step"]}
            and job["required_completed_lines"]=={"OT:s01_08c4.sob":173}
            and job["required_last_lines"]=={"OT:s01_08c4.sob":"line-545"}
            and entry["expected_reference"]==["OT","s01_08c2.sob","line-40"]
            and [s["relative"] for s in entry["seed_files"]]==RELATIVES==[s["relative"] for s in seeds],
            "Unexpected 191 checkpoint slots or 193 entry")
    profile=take/"roaming/Wingless/Candidate-20261212-RC02"
    for spec in seeds:
        path=profile/spec["relative"]
        require(spec==dict(relative=spec["relative"],path=str(path),sha256=run.digest(t.plain(path))),
                "Missing or changed repaired 191 save")
    entry["seed_files"]=deepcopy(seeds)
    data=(json.dumps(job,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode()
    digest=sha256(data).hexdigest()
    require(digest!=original193["sha"],"Original 191 checkpoint may not be reused")
    return data,digest,dict(take=parent["take"],receipt=parent["receipt_sha256"],seeds=seeds)


def usable(q):
    parent=q.state["r16_repairs"].get(PR,{})
    return (parent.get("recorded") and parent.get("phase") in ("encode","publish","review","accepted")
            and not parent.get("invalidated_by") and not parent.get("seed_blocked"))


@contextmanager
def selected_host(row):
    if row.get("repair_of") not in b02.EXPECTED or row["phase"]!="capture":
        yield
        return
    worker,digest=p.worker,p.WORKER
    try:
        p.worker,p.WORKER=clock.worker,clock.WORKER
        yield
    finally:
        p.worker,p.WORKER=worker,digest


class SecondQueue(v.VisualQueue):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.historical.update(legacy024.HOLDS)

    def input_for_hold(self,row):
        return t.document(self.root/"inputs"/(row["sha"]+".json"),row["sha"])

    def snapshot(self,status="运行中"):
        old=run.save
        def presented(path,value):
            if path==self.root/"status.json":
                value["visual_hold"]=legacy024.HOLDS
                for key in legacy024.HOLDS:
                    if key in value["jobs"]:
                        value["jobs"][key]["state"]="暂缓，待画面复核"
                value["counts"]=dict(Counter(r["state"] for r in value["jobs"].values()))
            elif path==self.root/"delivery-index.json" and not usable(self):
                value[:]=[m for m in value if m.get("repair")!=CR]
            return old(path,value)
        try:
            run.save=presented
            super().snapshot(status)
        finally:
            run.save=old

    def add_repairs(self):
        requested=self.selected
        try:
            self.selected=tuple(k for k in requested if k!=CHILD)
            super().add_repairs()
        finally:
            self.selected=requested
        if CHILD in requested:
            require(PARENT in requested or usable(self) or CR in self.rows,"Select repair 191 before repair 193")
            self.arm_child()

    def arm_child(self):
        if CR in self.rows or CHILD not in self.selected:
            return
        self.selected_keys.discard(CR)
        try:
            self.register_child()
        except (RuntimeError,ValueError,KeyError,OSError,TypeError) as exc:
            if CR in self.rows:
                raise
            self.event("repair-193-held",error=str(exc)[:320])

    def register_child(self):
        if not usable(self):
            return
        data,digest,binding=derive(self)
        path=self.root/"inputs"/(digest+".json")
        require(path.resolve()==path,"Derived path redirected")
        if not path.exists():
            with path.open("xb") as stream:
                stream.write(data)
        require(t.plain(path).read_bytes()==data,"Derived 193 input changed")
        job=json.loads(data)
        self.state["r16_repairs"][CR]=dict(phase="capture",priority=self.rows[CHILD]["priority"],
            title="补录 "+job["title"],depends=run.dependencies(job),sha=digest,
            cap=job["max_bytes"],wall=job["max_wall_seconds"],seconds=job["max_raster_seconds"],
            attempts={"capture":run.LIMIT-1},repair_of=CHILD,
            original_sha256=self.plan["jobs"][CHILD]["receipt_sha256"],repaired_parent=binding)
        self.selected_keys.add(CR)
        self.event("repair-193-bound",job=CR,sha=digest,parent=binding["take"])
        run.save(self.state_file,self.state)

    def refresh(self,allow_repair=True):
        if not self.drain_requested():
            self.arm_child()
        super().refresh(allow_repair)

    def permitted(self,key):
        return super().permitted(key) and (key!=CR or usable(self))

    def check_identity(self,key,row):
        if key!=CR:
            return super().check_identity(key,row)
        data,digest,binding=derive(self)
        require(row["repair_of"]==CHILD and row["sha"]==digest and row["repaired_parent"]==binding
                and t.plain(self.root/"inputs"/(digest+".json")).read_bytes()==data
                and row["original_sha256"]==self.plan["jobs"][CHILD]["receipt_sha256"]
                and not row.get("external") and (not row.get("take") or
                    (row["owner"]==t.BATCH and re.fullmatch(r"repair-common-193-[a-f0-9]{10}",row["take"]))),
                "Unbound 193 retake")

    def launch(self,key,row):
        with selected_host(row):
            return super().launch(key,row)

    def valid_result(self,row):
        with selected_host(row):
            super().valid_result(row)

    def recover(self,retries):
        require(self.state["batch"]==t.BATCH and not retries,"Wrong queue or retry mode")
        legacy024.check(self)
        for key,item in list_jobs().items():
            original(self,key,item)
        for k,item in self.plan["jobs"].items():
            p.original(self,k,item)
        for k,row in self.rows.items():
            self.check_identity(k,row)
            if row.get("running"):
                name=row.get("repair_of")
                expected=clock.WORKER if name in b02.EXPECTED else v.WORKER if name in v.EXPECTED else p.WORKER
                require((self.permitted(k) or k==CR and k in self.selected_keys) and (row["phase"]!="capture" or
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
    v.install()
    p.catalogue,p.correction,p.verify_clock=scope,correction,verify_clock
    v.repairs.RepairQueue=SecondQueue


def main():
    install()
    if "--status" not in sys.argv:
        clock.worker()
        v.clock.worker()
    return v.repairs.main()

