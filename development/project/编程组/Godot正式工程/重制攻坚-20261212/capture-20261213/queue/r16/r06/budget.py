"""Defer the future MP4 estimate only for a verified new E master."""
from pathlib import Path
import re
import sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"r05"))
import eligible
from eligible import s
from policy import run,t,require,checks

G=run.G
METADATA=G//2
# r05 adds a 6 GiB floor to the capture estimate. Require another 2 GiB
# plus this new recorder's metadata in addition to other live reservations.
NEW_E_MARGIN=2*G+METADATA


def verified(q,key,row):
    if (q.state["batch"]!=t.BATCH or not key or key not in q.ready or q.rows.get(key) is not row
            or not q.permitted(key) or q.pending_plan or q.plan_error or q.foreign or q.bridge_wait
            or q.root.anchor.upper()!="X:\\" or q.spill.anchor.upper()!="E:\\"
            or any(row.get(k) for k in ("recorded","take","running","delivery","error","seed_repair",
                     "seed_blocked","invalidated_by","failed_stage","external"))
            or key in q.state.get("blocked",{}) or key in q.state.get("runtime_errors",{})):
        return False
    try:
        require(re.fullmatch("[0-9a-f]{64}",row["sha"]),"Invalid job hash")
        job=q.input_for_hold(row)
        require(job["job_id"]==job["id"]==row.get("repair_of",key)
                and job["scope"]=="common" and job["release_pck_sha256"]==checks.PCK
                and job["max_bytes"]==job["scratch_cap_bytes"]==row["cap"]>0
                and job["max_raster_seconds"]==row["seconds"]>0 and job["max_wall_seconds"]==row["wall"]>0
                and all(type(row[k]) is int for k in ("wall","cap","seconds"))
                and 0<=int(job.get("min_free_bytes",0))<=5*G
                and run.dependencies(job)==row["depends"]
                and job["delivers"] and job["delivers"]==[p["id"] for p in job["output_segments"]]
                and all(p["capture_mbps"]*1_000_000==checks.BITRATE[p["kind"]] for p in job["output_segments"]),
                "Not an eligible deliverable")
        q.check_identity(key,row)
        return True
    except (OSError,ValueError,KeyError,TypeError,RuntimeError,AttributeError,OverflowError):
        return False


class MediaQueue(eligible.EligibleQueue):
    offer=None

    def other_reservations(self,room):
        other=super().other_reservations(room)
        # All three scheduler passes build a new room map and then deduct
        # unfinished native caps and each active encoder's entire X estimate.
        captures=sum(self.rows[k]["phase"]=="capture" for k in self.active)
        room["X"]-=(captures+len(self.foreign))*METADATA
        return other

    def estimate(self,row):
        original=super().estimate(row)
        if row.get("phase")!="capture":
            return original
        self.offer=None
        room=self._room
        if (original<=NEW_E_MARGIN or room is None or room["X"]<8*G+METADATA
                or room["E"]<max(12*G,row["cap"]+6*G)
                or not verified(self,self._budget.get(id(row)),row)):
            return original
        self.offer=(row,room,room["X"],room["E"],row["cap"])
        return NEW_E_MARGIN

    def launch(self,key,row):
        if row["phase"]=="capture" and self.offer and self.offer[0] is row:
            _,room,x,e,cap=self.offer
            self.offer=None
            # r05 has charged one media cap by this point. Transfer it to E if
            # r05 chose X. Never permit an X master with the reduced allowance.
            require(room is self._room and cap==row["cap"] and x>=8*G+METADATA
                    and e>=max(12*G,cap+6*G) and row["capture_volume"] in ("X","E"),
                    "E admission changed")
            on_x=row["capture_volume"]=="X"
            require(room["X"]==x-(cap if on_x else 0) and room["E"]==e-(0 if on_x else cap),
                    "Reservation changed during admission")
            room["E"]=e-cap
            room["X"]=x-METADATA
            row["capture_volume"]="E"
        return super().launch(key,row)


def install():
    eligible.install()
    s.v.repairs.RepairQueue=MediaQueue


def main():
    install()
    if "--status" not in sys.argv:
        s.clock.worker()
        s.v.clock.worker()
    return s.v.repairs.main()

