"""One E stage at a time, confined to common 049–059. No media staging on X."""
import hashlib,os,sys
from pathlib import Path
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"r15"))
if hashlib.sha256((HERE.parent/"r15/placement_fix.py").read_bytes()).hexdigest()!="79f140ed62e4380d984adb6cded749051b4c70d48b38998fe1d4bc675257162a":
    raise RuntimeError("Changed E placement policy")
import placement_fix as p
from placement_fix import G,M,e,c,require,run,scratch

WINDOW=tuple(f"common-{n:03}" for n in range(49,60))
ARGS=["--lanes","1",*c.ARGS[2:]]
FLOOR=6*G
record=e.gpu.previous


def single(root):
    path=root/"LANES"
    return path.resolve()==path and path.is_file() and path.stat().st_size<=32 and path.read_bytes().decode("utf-8-sig").strip()=="1"


def binding(q,k,row):
    require(k in WINDOW and k in e.ENCODE and row.get("episode_origin")==e.TAG
            and row.get("capture_volume")=="E" and row.get("volume","E")=="E"
            and not q.active and q.lanes==1 and single(q.root),"Not a single E stage")
    take=q.take(row)
    receipt=c.t.document(take/"receipt.json",row["receipt_sha256"])
    master=run.capture_path(take,receipt)
    require(receipt["capture_volume"]=="E" and str(master)==row["capture_path"]
            and master==e.media.codec.E.parent/"临时母带"/take.name/"record.ogv","Not the bound E master")
    e.binding(q,k,row)


class Single(p.ReserveE):
    def managed(self,key):
        return key in WINDOW and super().managed(key)

    def register(self,path,job):
        if job["id"] in WINDOW:
            super().register(path,job)

    def estimate(self,row):
        # r12's pure-preroll path has a literal 7 GiB allowance. Apply r13's
        # full no-output test before using the E-only metadata allowance here.
        key=(self._budget or {}).get(id(row))
        if row["phase"]!="capture" or key not in e.SEEDS or not self.low:
            return super().estimate(row)
        room=self._room
        self.proposed=self.offer=None
        job=self.input_for_hold(row)
        c.template(self,key,job)
        if (key in WINDOW and self.permitted(key) and self.new_capture(key,row) and key in self.ready
                and not self.pending_plan and not self.blocked() and not self.foreign and not row.get("capture_path")
                and key not in self.state.get("approved_retries",{}) and scratch(self,key,row)==0
                and row["wall"]==job["max_wall_seconds"]>0 and job["delivers"]==job["output_segments"]==[]
                and 0<=job.get("min_free_bytes",0)<=5*G and FLOOR+M<=room["X"]<8*G
                and room["E"]>=max(12*G,row["cap"]+6*G)):
            self.proposed=(key,row,room,room["X"],room["E"],row["cap"])
            return M
        return max(0,room["X"])+G

    def issue(self):
        if self.active:
            return
        if (self.foreign or self.loan or self.bridge_wait or self.deferred or self.lanes!=1
                or self.control_error or not single(self.root) or self.encoder!="gpu"
                or self.root.anchor.upper()!="X:\\" or self.spill!=run.SPILL
                or self.state["batch"]!=c.t.BATCH or any(r.get("running") for r in self.rows.values())):
            self.hold={"single":"仅限本批 LANES=1、无其他在途的 E 盘任务"}
            return
        # Dispatch is synchronous and the original in-flight/OS guards remain
        # unchanged. The previous allowance is restored before poll or snapshot.
        require(record.X_FLOOR==7*G,"Unexpected original X admission floor")
        try:
            record.X_FLOOR=FLOOR
            super().issue()
        finally:
            record.X_FLOOR=7*G

    def launch(self,key,row):
        require(not self.active and self.lanes==1 and key in WINDOW and single(self.root)
                and row["phase"]=="capture" and row.get("capture_volume") in ("E","X"),
                "Unexpected stage or controller limit")
        # r15 transfers any provisional X cap to E before the r12 E-only check.
        return super().launch(key,row)


def install():
    p.install()
    e.CAPTURE=e.SCOPE=set(WINDOW)
    e.ORDER=e.gpu.FIRST=WINDOW
    e.gpu.binding=binding
    c.s.v.repairs.RepairQueue=Single


def main():
    require(sys.argv[1:]==ARGS or sys.argv[1:]==["--status"],"Exact single-lane command required")
    install()
    if "--status" not in sys.argv:
        require(single(run.PROD) and not any(os.path.lexists(run.PROD/k) for k in ("STOP","DRAIN")),
                "Require LANES=1 and no stop or drain")
        c.s.clock.worker()
        c.s.v.clock.worker()
    return c.s.v.repairs.main()
