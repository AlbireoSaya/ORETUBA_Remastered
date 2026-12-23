"""r05 production successor with exact revised plans and optional second GPU worker."""
import argparse
from pathlib import Path
import sys
import time

import psutil

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "r05"))
import run_primary as base
from run import G, current, digest, encode_reserve, free, read, require, save

KEY = "common-215-234-1"
OLD = "cfbc99dd5aa4a1f5de533bea15f6d5c169c83e78200133fb3a1ba5c9df238553"
REVISED = {
    KEY: "e679efcdd59ce214c2560f59d56241065703b7a1fed81a772b597ba03eb94622",
    "common-surge-059-060": "5552a77b63e692021cb454d753ae674621ff6d92d1df77eb041146d185de3fd9",
    "common-surge-153-156": "83297395ff0aa3086e7796d10397c2ba9c247dc0ae832f870dda8843943e058c",
}


def failed_legacy(row):
    return (row and row.get("sha")==OLD and not row.get("running") and not row.get("recorded")
            and not row.get("external") and not row.get("delivery") and not row.get("invalidated_by")
            and (row["phase"]=="capture" or (row["phase"]=="failed" and row["failed_stage"]=="capture")))


class Revised(base.PrimaryQueue):
    gpu_slots = 1
    spacing = 5

    def recover(self, retries):
        if failed_legacy(self.rows.get(KEY)):
            retries = [key for key in retries if key != KEY]
        super().recover(retries)
        # r03 resolves --retry after startup refresh. Re-fetch any changed assignment now.
        self.pending_plan = True

    def refresh(self, allow_repair=True):
        legacy = self.rows.get(KEY)
        if failed_legacy(legacy):
            require(self.state["batch"] == base.BATCH, "Different production batch")
            legacy.update(phase="failed", failed_stage="capture")
        super().refresh(allow_repair)
        if self.draining:
            return
        if self.rows.get(KEY) is legacy and failed_legacy(legacy) and KEY in self.ready:
            index = self.index or self.root/"plans/index.json"
            replacement = next((index.parent/name for name in read(index)["jobs"]
                                if digest(index.parent/name)==REVISED[KEY]), None)
            if replacement:
                job = read(replacement)
                require(replacement.resolve()==replacement and replacement.parent==index.parent
                        and job["job_id"]==job["id"]==KEY and job["min_dialogue"]==51
                        and len(job["required_line_steps"]["OT:s03_23a.sob"])==27
                        and job["required_completed_lines"]["OT:s03_23a.sob"]==27,
                        "Revised chapter mismatch")
                self.archive(KEY, "old dialogue count superseded")
                self.register(replacement, job)
                require(self.rows[KEY]["sha"]==REVISED[KEY], "Replacement changed")
                self.pending_plan = False
                self.ready.add(KEY)
                self.event("revised-215", previous=legacy.get("take"), old_sha=OLD, sha=REVISED[KEY])
                save(self.state_file, self.state)
        for key, expected in REVISED.items():
            row = self.rows.get(key)
            if key in self.ready and row and row["sha"] != expected and not row.get("recorded"):
                self.ready.discard(key)
                self.state.setdefault("runtime_errors", {})[key] = "等待已核实的新台词计数工单 " + expected[:12]
                self.event("hold-unapproved-revision", job=key, actual=row["sha"], expected=expected)

    def launch(self, key, row):
        if row["phase"]=="capture" and key in REVISED:
            require(row["sha"] == REVISED[key], "Refuse outdated line plan")
        super().launch(key,row)

    def issue(self):
        super().issue()
        if (self.gpu_slots==2 and self.encoder=="gpu" and not self.reason and
                not self.draining and not self.meter.cpu_hold and not self.bridge_wait):
            self.extra_gpu()

    def extra_gpu(self):
        # Keep publication serial. A pending publication preempts the extra encoder.
        if (self.drain_requested() or (self.root/"STOP").exists() or
                psutil.virtual_memory().available < 5*G or self.deferred or
                any(current("publish",row) for row in self.rows.values())):
            return
        lanes = [k for k in self.active if self.rows[k]["phase"]!="capture"]
        if len(lanes)!=1 or self.rows[lanes[0]]["phase"]!="encode":
            return
        if time.monotonic()-self.active[lanes[0]].start < self.spacing:
            return
        room = {"X":free(self.root), "E":free(self.spill)}
        self.other_reservations(room)
        occupied = set()
        for key in self.active:
            row = self.rows[key]
            occupied.add(self.take(row))
            if row["phase"]=="capture":
                movie = Path(row["capture_path"])
                room[row["capture_volume"]] -= max(0,row["cap"]-(movie.stat().st_size if movie.exists() else 0))
            else:
                room["X"] -= encode_reserve(row)
        if room["E"] < 5*G:
            return
        candidates = [(row.get("observed_seconds",row["seconds"]),row["priority"],key)
                      for key,row in self.rows.items() if current("encode",row)]
        for _,_,key in sorted(candidates):
            row = self.rows[key]
            if (row.get("seed_blocked") or any(self.rows.get(p,{}).get("seed_blocked") for p in row["depends"])
                    or room["X"] < 7*G+encode_reserve(row)):
                continue
            take = self.take(row)
            if take in occupied or (take/"STOP").exists():
                continue
            if (take/"encode.lock").is_file() and base.locked(take/"encode.lock"):
                continue
            if self.drain_requested() or (self.root/"STOP").exists():
                return
            try:
                self.launch(key,row)
            except (OSError,RuntimeError,ValueError) as exc:
                if key in self.active:
                    raise
                row.pop("running",None)
                row.update(phase="failed",failed_stage="encode",error=str(exc))
                self.event("launch-failure",job=key,stage="encode",error=str(exc))
            return


def main():
    parser = argparse.ArgumentParser(add_help=False,allow_abbrev=False)
    parser.add_argument("--gpu-slots", choices=(1,2), default=1, type=int)
    args, rest = parser.parse_known_args()
    if "--help" in rest or "-h" in rest:
        print("Additional option: --gpu-slots {1,2}, default 1, requires --encoder gpu for 2")
    if args.gpu_slots == 2:
        verify = argparse.ArgumentParser(add_help=False,allow_abbrev=False)
        verify.add_argument("--encoder",default="cpu")
        require(verify.parse_known_args(rest)[0].encoder=="gpu", "Select --encoder gpu for two slots")
    Revised.gpu_slots = args.gpu_slots
    sys.argv[1:] = rest
    base.PrimaryQueue = Revised
    return base.main()


if __name__=="__main__":
    sys.exit(main())

