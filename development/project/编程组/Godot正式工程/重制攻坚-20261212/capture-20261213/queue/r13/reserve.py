"""r12 with narrowly scoped admission estimates. No persistent changes to job limits."""
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"r12"))
from dispatch import BatchQueue, checks, options, runtime, run, t
from run import require, G
import run_fast

OLD = run.encode_reserve
MODULES = run, run_fast, runtime.resume


def scratch(q,key,row):
    """Unrecognized, ambiguous and abnormal cases retain the full old allowance."""
    original = OLD(row)
    try:
        if (q.state["batch"]!=t.BATCH or q.rows.get(key) is not row or row["phase"] not in ("capture","encode")
                or any(row.get(k) for k in ("invalidated_by","seed_blocked","seed_repair","error",
                                            "review_error","release_error","delivery","failed_stage"))
                or key in q.state.get("runtime_errors",{}) or key in q.state.get("blocked",{})
                or not re.fullmatch("[0-9a-f]{64}",row["sha"])):
            return original
        job = t.document(q.root/"inputs"/(row["sha"]+".json"),row["sha"])
        require(job["id"]==job["job_id"]==key and job["scope"]=="common"
                and job["release_pck_sha256"]==checks.PCK
                and type(row["seconds"]) is int and row["seconds"]==job["max_raster_seconds"]>0
                and job["max_bytes"]==job["scratch_cap_bytes"]==row["cap"]>0
                and run.dependencies(job)==row["depends"],"Plan mismatch")
        if row["phase"]=="capture":
            if (job["delivers"]==[] and job["output_segments"]==[] and key in q.ready
                    and not q.plan_error and not q.pending_plan and not row.get("recorded")
                    and not row.get("running") and not row.get("take") and not row.get("external") and not row["attempts"]):
                return 0
            return original
        take = q.take(row)
        if row.get("external"):
            require(take.name==row["take"]==key==run.ident(key) and key.startswith("common-surge-")
                    and take.parent in (q.root.parent/("refill-"+t.BATCH),q.root.parent/("surge-"+t.BATCH))
                    and t.document(take/"assignment.json",row["sha"])==job,"Unknown external take")
        else:
            require(row["owner"]==t.BATCH and re.fullmatch(re.escape(key)+r"-[0-9a-f]{10}",row["take"])
                    and job==t.document(take/"assignment.json"),"Unknown take")
        require(row.get("recorded") is True and re.fullmatch("[0-9a-f]{64}",row["receipt_sha256"])
                and job["delivers"] and job["delivers"]==[item["id"] for item in job["output_segments"]]
                and all(item["capture_mbps"]*1_000_000==checks.BITRATE[item["kind"]]
                        for item in job["output_segments"]),"Not a batch-owned encode")
        require(str(take) not in q.state.get("runtime_errors",{}) and not (take/"STOP").exists(),
                "Take unavailable")
        receipt = t.document(take/"receipt.json",row["receipt_sha256"])
        terminal = receipt["terminal"]
        master = run.capture_path(take,receipt)
        require(receipt["job_id"]==key and receipt["package"]["Wingless.pck"]==checks.PCK
                and receipt["closed"] is True and receipt["managed"] is True
                and receipt["status"]=="recorded_review_pending"
                and not any(receipt.get(f) for f in ("forced_stop","stop_notice","storage_notice"))
                and re.fullmatch("[0-9a-f]{64}",receipt["capture_sha256"])
                and re.fullmatch("[0-9a-f]{64}",receipt["terminal_sha256"])
                and terminal==t.document(take/"terminal.json",receipt["terminal_sha256"])
                and terminal["code"]==0 and terminal["all_ages"] is True
                and master==Path(row["capture_path"]) and receipt["capture_volume"]==row["capture_volume"]
                and receipt["capture_bytes"]==master.stat().st_size>0,"Unsealed or changed take")
        video,audio,container = (receipt["media"][k] for k in ("video","audio","format"))
        n = video["duration_ts"]
        first,end = terminal["start_frame"],terminal["end_frame_exclusive"]
        require(type(n) is int and type(first) is int and type(end) is int and 0<=first<end<=n
                and n==terminal["closed_frame"]+1==terminal["frame"]+1
                and first==receipt["start_frame"] and end==receipt["end_frame_exclusive"]
                and terminal["fps"]==receipt["frames_per_second"]==60
                and video["time_base"]=="1/60" and video["r_frame_rate"]=="60/1"
                and (video["width"],video["height"])==(1280,960) and video["codec_name"]=="theora"
                and audio["time_base"]=="1/48000" and audio["sample_rate"]=="48000"
                and audio["channels"]==2 and audio["duration_ts"]==n*800
                and video["start_pts"]==audio["start_pts"]==0
                and container["filename"]==str(master) and int(container["size"])==receipt["capture_bytes"]
                and all(abs(float(s["duration"])*60-n)<.001 for s in (video,audio,container)),
                "Capture clocks disagree")
        # Include preroll and tail. Round 125% of the whole stream up to full seconds.
        return G + ((n*5+239)//240)*1_200_000
    except (OSError,ValueError,RuntimeError,TypeError,KeyError,AttributeError,OverflowError):
        # Estimation cannot approve, reject or alter a ticket. All ordinary preflight checks remain.
        return original


class SpaceQueue(BatchQueue):
    _budget = None

    def issue(self):
        # The main lane, extra GPU and free-lane publisher import the same r03
        # function through three names. Scope the bindings to this single synchronous turn.
        require(all(m.encode_reserve is OLD for m in MODULES),"Reservation interface changed")
        self._budget = {id(r):k for k,r in self.rows.items() if r["phase"] in ("encode","capture")}
        self._fresh = {k for k,r in self.rows.items() if run.current("publish",r) and not r.get("volume")}
        self._room = None
        try:
            for module in MODULES:
                module.encode_reserve = self.estimate
            super().issue()
        finally:
            for module in MODULES:
                module.encode_reserve = OLD
            self._budget = self._room = None

    def estimate(self,row):
        key = self._budget.get(id(row))
        return scratch(self,key,row) if key else OLD(row)

    def other_reservations(self,room):
        other = super().other_reservations(room)
        if self._budget is not None:
            self._room = room
        return other

    def launch(self,key,row):
        if (self._budget is not None and key in self._fresh and row["phase"]=="publish"
                and row.get("volume")=="X" and self._room is not None
                and self.root.anchor!=self.spill.anchor
                and self._room["E"]-row["size"]>=max(24*G,self._room["X"]+8*G)
                and not any((folder/row["take"]).exists() for folder in self.folders.values())):
            # Both r05 and r11 already subtracted live captures and encodes in this map.
            # Charge E before a possible capture later this tick. Leave the first lane's
            # provisional X charge alone (pessimistic for this one turn).
            self._room["E"] -= row["size"]
            row["volume"] = "E"
        return super().launch(key,row)


def main():
    args = options(sys.argv[1:])
    if not args.status:
        checks.version()
    runtime.install()
    runtime.resume.Revised = SpaceQueue
    return runtime.main()

