"""r16.9. Keep fresh E captures separate from new X encodes while X is tight."""
from pathlib import Path
import sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"r07"))
import headroom as h
from headroom import b

G=b.G
M=h.PER_CAPTURE
X_FLOOR=7*G
NORMAL=8*G
BASE="46b86c43e5fed9c2d2edadaec24b9947150ea7330c3e98a0f54656b5cf6572ad"


class RecordE(h.HeadroomQueue):
    low=False
    proposed=None

    def issue(self):
        # Active stages remain visible to every reservation pass. No new encoding,
        # publication or approval claims during this window, including the second GPU.
        self.low=b.run.free(self.root)<NORMAL
        if not self.low:
            return super().issue()
        rows=self.rows
        def visible(k):
            return k in self.active or rows[k]["phase"] not in ("encode","publish")
        try:
            with self.scope(visible):
                super().issue()
            for k,r in rows.items():
                if not visible(k) and self.permitted(k) and b.run.current(r["phase"],r):
                    self.hold[k]="低余量阶段仅录制 E 盘，暂缓新编码及发布"
        finally:
            self.proposed=None
            self.low=False

    def scan(self):
        if not self.low:
            return super().scan()

    def estimate(self,row):
        if not self.low or row["phase"]!="capture":
            return super().estimate(row)
        self.proposed=self.offer=None
        room=self._room
        key=self._budget.get(id(row))
        claim=self.state.get("approved_retries",{}).get(key,{})
        fresh=not row.get("attempts") and not row.get("approval") and not claim
        # 017 is a never-launched replacement job. The inherited r11 launch
        # still authenticates the ticket, all evidence and the new route.
        if key==b.t.ROUTE:
            fresh=(row.get("sha")==b.t.PLAN and row.get("attempts")=={"capture":b.run.LIMIT-1}
                   and claim.get("spent") is False and claim.get("digest")==row.get("approval")==
                   "0c1543626b3943368dcf4cc3cf4ed06abd18e3581ac6f2ae1fcfa74351497d04")
        if (X_FLOOR+M<=room["X"]<NORMAL and room["E"]>=max(12*G,row["cap"]+6*G)
                and fresh and not row.get("repair_of") and not row.get("capture_path")
                and b.verified(self,key,row)):
            self.proposed=(key,row,room,room["X"],room["E"],row["cap"])
            return X_FLOOR-6*G+M
        return max(0,room["X"])+G

    def launch(self,key,row):
        if not self.low:
            return super().launch(key,row)
        b.require(row["phase"]=="capture" and self.proposed,"Only verified E capture is allowed")
        k,r,room,x,e,cap=self.proposed
        self.proposed=None
        b.require(k==key and row is r and self._room is room and x>=X_FLOOR+M and cap==row["cap"]
                  and e>=max(12*G,cap+6*G) and row["capture_volume"]=="E"
                  and room==dict(X=x,E=e-cap),"E reservation changed")
        room["X"]-=M
        result=super().launch(key,row)
        if key in self.active:
            self.__dict__.setdefault("_admitted_e",{})[key]=(row,row["take"])
        return result


def install():
    b.require(b.run.digest(Path(h.__file__))==BASE,"Changed r07 metadata policy")
    h.install()
    b.s.v.repairs.RepairQueue=RecordE


def main():
    install()
    if "--status" not in sys.argv:
        b.s.clock.worker()
        b.s.v.clock.worker()
    return b.s.v.repairs.main()
