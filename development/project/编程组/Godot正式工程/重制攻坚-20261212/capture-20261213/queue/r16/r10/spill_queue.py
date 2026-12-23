"""One E codec/publication lane, behind live native recording reservations."""
from contextlib import contextmanager
from pathlib import Path
import os
import sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"r09"))
import record_e as previous
from record_e import G,b
from reserve import scratch
from publisher import deliver as media

run=b.run
require=b.require
named_queue=b.s.previous
checks=b.checks
PUB="48b7f518a9175eb44494ec8e08cdde5498b25d70ff8a9b69450fc704d298b4ff"
BASE="795e30aa69f39cc75a4716f1a852a15c29d948a25dfd016b940fe83079b7dad4"
X_META=192<<20
FIRST=("common-surge-139-141","common-surge-084-090")
ALLOWED=media.codec.ALLOWED
ORIGINAL=named_queue.named.checked


def version():
    require(run.digest(HERE/"publisher/deliver.py")==PUB and run.digest(media.R05)==media.SHA
            and media.codec.SELF==media.SHA and run.digest(Path(previous.__file__))==BASE,
            "Changed E tools")
    checks.version()


def binding(q,key,row):
    sha,receipt=ALLOWED[key]
    require(q.state["batch"]==b.t.BATCH and row["sha"]==sha and row.get("recorded") is True
            and (not receipt or receipt==row["receipt_sha256"]) and q.take(row).name==row["take"]
            and q.permitted(key) and not any(row.get(k) for k in ("seed_blocked","invalidated_by",
                "error","failed_stage","review_error","release_error","encode_approval"))
            and not any(q.rows.get(p,{}).get("seed_blocked") for p in row["depends"])
            and row["take"] not in q.state.get("approved_encodes",{})
            and run.digest(b.t.plain(q.take(row)/"receipt.json"))==row["receipt_sha256"]
            and not os.path.lexists(q.take(row)/"STOP"),"E claim not eligible")
    q.check_identity(key,row)


def checked(take,*,published=False):
    doc=media.named.read(take/"encode.json")
    if doc.get("script_sha256")==media.SHA:
        return media.checked(take,published=published)
    require(not any("clip_volume" in s or "clip_path" in s for s in doc["segments"]),
            "E paths on a legacy encode")
    return ORIGINAL(take,published=published)


@contextmanager
def launch_target(stage,take):
    version()
    if stage=="publish":
        folder,pin=named_queue.HERE,named_queue.PIN
        try:
            named_queue.HERE,named_queue.PIN=HERE/"publisher",PUB
            yield
        finally:
            named_queue.HERE,named_queue.PIN=folder,pin
        return
    gpu,sha,child=checks.GPU,checks.SHA,run.Child
    def encode(args,*rest,**kw):
        require(args==[media.R05,take] and not kw.get("capture"),"Unexpected spill command")
        return child([*args,"--spill"],*rest,**kw)
    try:
        checks.GPU,checks.SHA,run.Child=media.R05,media.SHA,encode
        yield
    finally:
        checks.GPU,checks.SHA,run.Child=gpu,sha,child


class SpillQueue(previous.RecordE):
    def accepted_chain(self,row):
        # This candidate grants no reclamation rights over E clips or their masters.
        return (not row.get("e_spill")
                and not any("clip_volume" in p or "clip_path" in p for p in row.get("delivery",{}).get("segments",[]))
                and super().accepted_chain(row))

    def estimate(self,row):
        if row["phase"]=="encode" and row.get("e_spill"):
            require(row.get("running") and row["e_spill"]==media.SHA,"Unbound E encoder")
            return X_META
        return super().estimate(row)

    def other_reservations(self,room):
        result=super().other_reservations(room)
        for k in self.active:
            row=self.rows[k]
            if row.get("e_spill"):
                if row["phase"]=="encode":
                    # Publishing needs a second independent copy on E.
                    room["E"]-=row["e_reserved"]
                else:
                    # The old scheduler charges row.size on its chosen volume.
                    room["X"]-=X_META
        return result

    def spare(self):
        room={"X":run.free(self.root),"E":run.free(self.spill)}
        super().other_reservations(room)
        for key in self.active:
            r=self.rows[key]
            require(r["phase"]=="capture","Codec already busy")
            master=Path(r["capture_path"])
            room[r["capture_volume"]]-=max(0,r["cap"]-(master.stat().st_size if master.exists() else 0))
        return room

    def issue(self):
        rows=self.rows
        pending={k for k,r in rows.items() if k in ALLOWED and self.permitted(k)
                 and (run.current("encode",r) or r.get("e_spill") and run.current("publish",r))}
        # New E work never races either native GPU slot or the extra publisher.
        busy=any(rows[k].get("e_spill") for k in self.active)
        if not pending and not busy:
            return super().issue()
        def visible(k):
            return k in self.active or k not in pending and (not busy or rows[k]["phase"] not in ("encode","publish"))
        with self.scope(visible):
            super().issue()
        for k in pending:
            self.hold[k]="等待 E 盘编码或发布预算"
        if (not pending or self.encoder!="gpu" or self.blocked() or self.foreign or self.frozen or self.meter.cpu_hold
                or any(rows[k]["phase"]!="capture" for k in self.active)
                or run.psutil.virtual_memory().available<5*G):
            return
        room=self.spare()
        if room["X"]<previous.X_FLOOR+X_META:
            return
        def order(k):
            return (rows[k]["phase"]!="publish",FIRST.index(k) if k in FIRST else 2,rows[k]["seconds"],k)
        for k in sorted(pending,key=order):
            r=rows[k]
            stage=r["phase"]
            try:
                binding(self,k,r)
                if stage=="encode":
                    charge=2*scratch(self,k,r)
                    if room["E"]<max(8*G,charge+6*G):
                        continue
                    require(not r.get("e_spill") and not r.get("encoding_started")
                            and not r["attempts"].get(stage) and media.codec.preflight(self.take(r))==k,
                            "Only a fresh r05 encode is allowed")
                else:
                    require(r["e_spill"]==media.SHA and r.get("volume","E")=="E" and r["size"]>0
                            and run.digest(self.take(r)/"encode.json")==r["encode_sha256"],"Publish binding changed")
                    charge=r["size"]
                if room["E"]<max(8*G,charge+6*G):
                    continue
                if self.blocked():
                    return
                if stage=="encode":
                    r.update(e_spill=media.SHA,e_reserved=charge)
                else:
                    r["volume"]="E"
                with launch_target(stage,self.take(r)):
                    super().launch(k,r)
                if k in self.active:
                    self.hold.pop(k,None)
                    return
            except b.s.p.runtime.StateBusy:
                raise
            except (OSError,ValueError,KeyError,RuntimeError,TypeError) as exc:
                if k in self.active:
                    raise
                self.hold[k]="E 盘任务待核 "+str(exc)[:160]
                if r.get("running"):
                    r.pop("running")
                    r.update(phase="failed",failed_stage=stage,error=self.hold[k])
                    self.event("launch-failure",job=k,stage=stage,error=r["error"])
                    run.save(self.state_file,self.state)

    def valid_result(self,row):
        if not row.get("e_spill"):
            return super().valid_result(row)
        version()
        phase=row["phase"]
        take=self.take(row)
        require(row["e_spill"]==media.SHA and phase in ("encode","publish")
                and run.digest(take/"receipt.json")==row["receipt_sha256"]
                and media.named.read(take/"encode.json")["script_sha256"]==media.SHA,
                "Changed E receipt")
        old=run.checked
        try:
            run.checked=media.checked
            return super().valid_result(row)
        finally:
            run.checked=old

    def finish(self,key,code,interruption=None):
        if self.frozen:
            return
        row=self.rows[key]
        if not row.get("e_spill"):
            return super().finish(key,code,interruption)
        stage=row["phase"]
        super().finish(key,code,None)
        if row.get("error") and row["phase"]==stage:
            row.update(phase="failed",failed_stage=stage)
            self.event("spill-held",job=key,stage=stage,error=row["error"])
            run.save(self.state_file,self.state)


def install():
    version()
    previous.install()
    named_queue.named.checked=checked
    b.s.v.repairs.RepairQueue=SpillQueue


def main():
    install()
    if "--status" not in sys.argv:
        b.s.clock.worker()
        b.s.v.clock.worker()
    return b.s.v.repairs.main()
