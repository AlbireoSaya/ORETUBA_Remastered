"""Drained r23 handoff only. Below 12 GiB admit one fully budgeted X recording."""
from pathlib import Path
import hashlib,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
if hashlib.sha256((HERE.parent/"r23/sixth.py").read_bytes()).hexdigest()!="2011d451f659d5ac1a3b98dbd17252bc76f53a88e5895bf2d62ad3a3dfc06b16":
    raise RuntimeError("Unexpected sixth episode controller")
sys.path.insert(0,str(HERE.parent/"r23"))
import sixth as s
from sixth import G,CAP_META,run,require,controlled,c,e,f,b,checks


class Local(s.Local):
    solo_key=None

    def start_local(self,k,r):
        if self.solo_key in self.active:
            return False
        self.solo_key=None
        if r["phase"]!="capture" or self.active or run.free(self.root)>=12*G:
            return super().start_local(k,r)
        # A settled controller can dispatch one fresh recording; it cannot
        # overlap any other claim until that worker has completely closed.
        require(self.permitted(k) and k in s.WINDOW and self.rows[k] is r and controlled(self)
                and not self._budget and not self.low and not self.frozen and not self.pending_plan
                and not self.foreign and not self.loan and not self.bridge_wait and not self.deferred
                and not self.control_error and not any(row.get("running") for row in self.rows.values())
                and not any(self.rows[p].get("seed_blocked") for p in r["depends"])
                and k not in self.state.get("approved_retries",{}) and self.new_capture(k,r)
                and k in self.ready and not r.get("capture_path") and r["episode_origin"]==s.TAG,
                "Not a single fresh episode claim")
        job=self.input_for_hold(r)
        c.template(self,k,job)
        require(r["cap"]==job["max_bytes"]==job["scratch_cap_bytes"]>0
                and r["seconds"]==job["max_raster_seconds"]>0 and r["wall"]==job["max_wall_seconds"]>0
                and run.dependencies(job)==r["depends"] and 0<=job.get("min_free_bytes",0)<=5*G
                and job["release_pck_sha256"]==checks.PCK and (k in s.SEEDS)==(f.z.scratch(self,k,r)==0),
                "Different budget or output plan")
        room=self.available()
        if (room["X"]<max(8*G,6*G+r["cap"]+CAP_META) or room["E"]<5*G
                or run.psutil.virtual_memory().available<4*G or self.meter.cpu_hold
                or self.active or self.blocked() or not controlled(self)):
            return False
        r["capture_volume"]="X"
        self.solo_key=k
        super(e.EpisodeQueue,self).launch(k,r)
        return k in self.active


class Sixth(b.MusicOnly,Local):
    pass


def main():
    return b.episode_main(s.install,Sixth,s.WINDOW)
