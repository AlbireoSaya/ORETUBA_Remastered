"""Nine frozen retakes. Native route work wins the next recording slot."""
from contextlib import contextmanager
from hashlib import sha256
import importlib.util
from pathlib import Path
import sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"r10"))
import spill_queue as gpu
from spill_queue import b,G,require,run

s,t,p=b.s,b.t,b.s.p
M=gpu.previous.M
PREFIX=p.PREFIX
HOST=run.BASE/"host-dev/clock-visual-b03-r01"
STORY=run.BASE/"story-dev/portrait-r04/candidate-r03b/manifest.json"
DATA=t.document(STORY,"3a522339daf386a4698e8030ed866aa522760d6a83c3538bb8a5411b63a29f0c")
EXPECTED=DATA["expected_engine_log_lines"]
FROZEN=t.document(HERE/"frozen.json","ad149f54b620ce0bdf18ba8b66701ef429cb9c4f8f360438f88f4d3f6de81743")
require(EXPECTED.keys()==FROZEN.keys()==b.eligible.data["holds"].keys() and len(FROZEN)==9
        and sum(map(len,EXPECTED.values()))==22 and DATA["pck_sha256"]==b.checks.PCK
        and DATA["resource"]=="formal/presentation.gd"
        and DATA["candidate_sha256"]=="7449b458d88a9d99a721f2a7d0f3de94af8e272f0cb717b2e95dc87c568c6390",
        "Wrong third-wave scope")

spec=importlib.util.spec_from_file_location("third_clock",p.__file__)
clock=importlib.util.module_from_spec(spec)
spec.loader.exec_module(clock)
clock.HOST=HOST
clock.WORKER="af072c24ff88af9743b071558a290728989c606fdadbc3b6e309f0fcd22fca12"
clock.MANIFEST="23bdfbbb292e1244c420d9e198d4f05ab3aa9327213a134a1818e44d50ec5aae"
clock.OVERLAY="19f2ff15672aa32afa69492abc547661fa58e584e3910553dd93d8e1d88f919f"
clock.AUTOLOAD="80fb71b4e7bf37d3becdd8e1dde95432d1294309e39edde27af6a839f0592c56"
clock.CLOCK_ID="j1-frame60-visual-b03-r01"
clock.PINS={"worker.py":clock.WORKER,"capture_clock.gd":clock.AUTOLOAD,"clock.zip":clock.OVERLAY}
second_verify=s.verify_clock


def item(key):
    fixed=FROZEN[key]
    path=run.PROD/"inputs"/(fixed["sha"]+".json")
    job=t.document(path,fixed["sha"])
    require(key==fixed["id"]==job["id"]==job["job_id"] and
            job["delivers"]==fixed["delivers"]==b.eligible.data["holds"][key]["segments"],
            "Wrong original segments")
    return dict(fixed,input=str(path),entry=job["entry"],group="third_visual")


def scope():
    plan=s.scope()
    require(not FROZEN.keys() & plan["jobs"].keys(),"Overlapping repair scopes")
    plan["jobs"].update({k:item(k) for k in FROZEN})
    return plan


def correction(value):
    if value.get("group")!="third_visual":
        return s.correction(value)
    require(value==item(value["id"]),"Changed third-wave source")


@contextmanager
def host(row):
    if row.get("repair_of") not in FROZEN or row["phase"]!="capture":
        yield
        return
    old=p.worker,p.WORKER
    try:
        p.worker,p.WORKER=clock.worker,clock.WORKER
        yield
    finally:
        p.worker,p.WORKER=old


def verify(q,row):
    key=row.get("repair_of")
    if key not in FROZEN:
        return second_verify(q,row)
    take=q.take(row)
    require(row["clock_worker"]==clock.WORKER and row["owner"]==t.BATCH
            and row["original_sha256"]==FROZEN[key]["receipt_sha256"] and row["sha"]==FROZEN[key]["sha"]
            and t.document(take/"assignment.json")==t.document(q.root/"inputs"/(row["sha"]+".json"),row["sha"]),
            "Changed third-wave recording")
    receipt=clock.verify_clock(q,row)
    log=t.plain(take/"engine.log").read_bytes()
    hits=[line for line in log.decode("utf-8-sig",errors="replace").splitlines() if "J1_RETAIN" in line]
    require(receipt["job_id"]==key and receipt["capture_clock"]["scripts"][DATA["resource"]]==
            dict(original_sha256=DATA["original_sha256"],patched_sha256=DATA["candidate_sha256"])
            and hits==EXPECTED[key] and receipt["visual_events"]==dict(engine_sha256=sha256(log).hexdigest(),hits=hits),
            "Wrong visual patch or event sequence")
    return receipt


class ThirdQueue(gpu.SpillQueue):
    def recover(self,retries):
        require(not retries and self.normal and self.state["batch"]==t.BATCH,"Requires the common route batch")
        for key in FROZEN:
            p.original(self,key,self.plan["jobs"][key])
        for k,r in list(self.rows.items()):
            live=r.get("running")
            if live and r["phase"]=="capture" and r.get("repair_of") in FROZEN:
                self.check_identity(k,r)
                require(self.permitted(k) and live["script_sha256"]==clock.WORKER and
                        (not live.get("pid") or not run.still_alive(live["pid"],live["born"])),
                        "Unverified or live retake")
                self.finish(k,None,"controller-restart")
        super().recover(retries)

    def launch(self,key,row):
        with host(row):
            return super().launch(key,row)

    def valid_result(self,row):
        with host(row):
            return super().valid_result(row)

    def issue(self):
        # Temporarily hide only queued repair captures. Running tasks remain charged.
        selected=self.selected_keys
        native=any(not k.startswith(PREFIX) and k in self.rows and self.permitted(k)
                   and run.current("capture",self.rows[k]) for k in self.ready)
        active=sum(k.startswith(PREFIX) and self.rows[k]["phase"]=="capture" for k in self.active)
        if native or active>=max(0,self.lanes-1):
            self.selected_keys={k for k in selected if k in self.active or
                                k in self.rows and self.rows[k]["phase"]!="capture"}
        try:
            return super().issue()
        finally:
            self.selected_keys=selected

    def estimate(self,row):
        if row["phase"]!="capture" or row.get("repair_of") not in FROZEN:
            return super().estimate(row)
        self.proposed=self.offer=None
        key=self._budget.get(id(row))
        room=self._room
        denied=max(room["X"],0)+G
        if (row.get("attempts")!={"capture":run.LIMIT-1} or row.get("capture_path")
                or not b.verified(self,key,row)):
            return denied
        # Keep the imminent priority E encode and its delivery funded. Active
        # work is already charged by r10. No speculative future queue is reserved.
        free_x,free_e=room["X"],room["E"]
        if not any(self.rows[k].get("e_spill") for k in self.active):
            for k in gpu.FIRST:
                future=self.state["jobs"].get(k)
                if future and run.current("encode",future) and not future.get("encoding_started"):
                    free_e-=2*gpu.scratch(self,k,future)
                    free_x-=gpu.X_META
                    break
                if future and run.current("publish",future) and future.get("e_spill"):
                    free_e-=future["size"]
                    free_x-=gpu.X_META
                    break
        if free_e<max(12*G,row["cap"]+6*G) or free_x<(7 if self.low else 8)*G+M:
            return denied
        if not self.low:
            return super().estimate(row)
        if room["X"]>=8*G:
            return denied
        self.proposed=(key,row,room,room["X"],room["E"],row["cap"])
        return G+M


def install():
    gpu.install()
    clock.worker()
    p.catalogue,p.correction,p.verify_clock=scope,correction,verify
    s.verify_clock=verify
    s.v.repairs.RepairQueue=ThirdQueue


def main():
    install()
    if "--status" not in sys.argv:
        require("--continue-main" in sys.argv,"Keep the common route active")
        s.clock.worker()
        s.v.clock.worker()
    return s.v.repairs.main()
