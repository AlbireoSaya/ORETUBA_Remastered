"""E-only intake. Choose by uncommitted bytes, not the raw X volume threshold."""
import hashlib,os,sys
from pathlib import Path
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"r14"))
if hashlib.sha256((HERE.parent/"r14/continuation.py").read_bytes()).hexdigest()!="cc38e68b4036835a612fcbfe9d72fbd88ac0c923f34c8743e3459ae5e3e29b3f":
    raise RuntimeError("Changed continuation")
import continuation as c
from continuation import e,require,run
from reserve import scratch
G=run.G
M=e.third.M


class ReserveE(c.Continuation):
    offered=None

    def estimate(self,row):
        if row["phase"]!="capture" or self.low:
            return super().estimate(row)
        # r05 has already debited running reservations. r09 uses X free space
        # before those debits, so do not switch to an X codec budget at 8 GiB.
        room=self._room
        k=self._budget.get(id(row))
        x,space=room["X"],room["E"]
        self.offered=self.offer=self.proposed=None
        denied=max(0,x)+G
        if (k not in c.OPEN or not self.permitted(k) or not self.new_capture(k,row) or k not in self.ready
                or self.pending_plan or self.blocked() or self.foreign or row.get("capture_path")
                or k in self.state.get("approved_retries",{}) or k in self.state.get("runtime_errors",{})
                or k in self.state.get("blocked",{}) or x<7*G+M or space<max(12*G,row["cap"]+6*G)):
            return denied
        if k in e.SEEDS:
            job=self.input_for_hold(row)
            c.template(self,k,job)
            if (scratch(self,k,row)!=0 or row["wall"]!=job["max_wall_seconds"]
                    or not row["wall"]>0 or job["delivers"] or job["output_segments"]):
                return denied
        elif not e.b.verified(self,k,row):
            return denied
        # Keep the r09 floor even for a tight residual X budget. If the full
        # normal r07 reservation fits, retain its higher admission threshold.
        self.offered=(k,row,room,x,space,row["cap"])
        return (2 if x>=8*G+M else 1)*G+M

    def launch(self,key,row):
        if row["phase"]!="capture" or self.low:
            return super().launch(key,row)
        require(self.offered,"Missing E budget")
        k,r,room,x,space,cap=self.offered
        self.offered=None
        require(k==key and row is r and self._room is room and row["cap"]==cap>0 and x>=7*G+M
                and space>=max(12*G,cap+6*G) and row["capture_volume"] in ("X","E"),
                "Changed recording budget")
        # Undo only r05's provisional master debit if it picked X. The verified
        # r09 launch below checks the exact E debit and charges X metadata once.
        if row["capture_volume"]=="X":
            require(room==dict(X=x-cap,E=space),"Unexpected X charge")
            room.update(X=x,E=space-cap)
            row["capture_volume"]="E"
        require(room==dict(X=x,E=space-cap),"Unexpected E charge")
        self.proposed=(k,row,room,x,space,cap)
        self.low=True
        try:
            return super().launch(key,row)
        finally:
            self.low=False
            self.proposed=None


def install():
    c.install()
    require(M==64<<20 and e.gpu.previous.X_FLOOR==7*G and e.gpu.X_META==192<<20,"Changed fixed costs")
    c.s.v.repairs.RepairQueue=ReserveE


def main():
    require(sys.argv[1:]==c.ARGS or sys.argv[1:]==["--status"],"Exact resume arguments required")
    install()
    if "--status" not in sys.argv:
        require(not any(os.path.lexists(run.PROD/k) for k in ("STOP","DRAIN")),"STOP/DRAIN active")
        c.s.clock.worker()
        c.s.v.clock.worker()
    return c.s.v.repairs.main()
