"""Episode 05: two natural histories, one E encoder, no retries or reclamation."""
import hashlib,importlib.util,os,sys
from pathlib import Path
from types import FunctionType,SimpleNamespace
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"r17"))
if hashlib.sha256((HERE.parent/"r17/resume049.py").read_bytes()).hexdigest()!="300fa07aa6bc6df76d7572ef805b3d2ee2f78efe3a282e60d72f8fda05f608e9":
    raise RuntimeError("Controller base changed")
import resume049 as a
from resume049 import z,c,e,require,run,G
from single import M,record

TAG="ab24b7941c64-episode-05-r18"
ARGS=["--lanes","2",*c.ARGS[2:]]
TEMPLATES=c.t.document(HERE/"templates.json","30b79b169ddc925b2d41dfc296c8d40068d8d1cbd103bd5d5b109d8360fa511d")
WINDOW=tuple(TEMPLATES)
SEEDS={k for k,v in TEMPLATES.items() if not v["delivers"]}
ENCODE=set(WINDOW)-SEEDS
HISTORY={k for k in WINDOW if "-seed-" in k or "-alt-" in k or k=="common-074"}
PARENTS={
    "common-058":("common-058-b2bb5361f7","f0ff88c505845f1cf61025ef85f0eb0316553eb7403a6b3979aeb3abc5581aca"),
    "common-059":("common-059-ee9fce478d","55536223b7efaed97f67015811f4f7d21b1cfb7a54d12517b3f36c5bc9ab13a6"),
}
PUB="feb037a154217002445ebf6a6609aab377de274490d739f4bc34a271f68b4f23"
require(run.digest(HERE/"publisher/deliver.py")==PUB,"Episode publisher changed")
spec=importlib.util.spec_from_file_location("fifth_publisher",HERE/"publisher/deliver.py")
media=importlib.util.module_from_spec(spec)
spec.loader.exec_module(media)
require(len(WINDOW)==29 and len(SEEDS)==11 and set(media.codec.ALLOWED)==ENCODE
        and media.codec.TEMPLATES=={k:TEMPLATES[k]["sha"] for k in ENCODE}
        and ENCODE=={f"common-{n:03}" for n in range(61,76)}|{
            "common-065-alt-205","common-070-alt-209","common-073-alt-211"},"Wrong fifth episode")
legacy=c.media
old_parent=FunctionType(c.parent.__code__,dict(vars(c),OPEN=(*WINDOW,*PARENTS),e=SimpleNamespace(TAG=e.TAG)))
new_parent=c.parent


def parent(q,key,job):
    pk=job["predecessor"]
    require(pk==TEMPLATES[key]["parent"],"Wrong natural history")
    if pk not in PARENTS:
        return new_parent(q,key,job)
    r=q.rows[pk]
    require((r["take"],r["receipt_sha256"])==PARENTS[pk],"Changed fourth episode source")
    return old_parent(q,key,job)


def controlled(q):
    f=q.root/"LANES"
    return (q.lanes in (1,2) and f.resolve()==f and f.is_file() and f.stat().st_size<=32
            and f.read_bytes().decode("utf-8-sig").strip()==str(q.lanes))


def binding(q,k,r):
    require(k in ENCODE and r.get("episode_origin")==TAG and controlled(q)
            and r["capture_volume"]=="E" and r.get("volume","E")=="E"
            and all(q.rows[i]["phase"]=="capture" for i in q.active),"Foreign E claim")
    take=q.take(r)
    receipt=c.t.document(take/"receipt.json",r["receipt_sha256"])
    master=run.capture_path(take,receipt)
    require(receipt["capture_volume"]=="E" and str(master)==r["capture_path"]
            and master==media.codec.E.parent/"临时母带"/take.name/"record.ogv","Wrong E master")
    e.binding(q,k,r)


class Fifth(a.Resume):
    def recover(self,retries):
        require(not self.selected and not self.selected_keys,"No repairs")
        # Neither 041 restoration nor the one-time interrupted 049 ticket is eligible.
        e.EpisodeQueue.recover(self,retries)

    def launch(self,key,row):
        require(key in WINDOW and controlled(self) and row["phase"]=="capture"
                and sum(self.rows[i]["phase"]=="capture" for i in self.active)<self.lanes,
                "Unexpected stage or lane")
        return z.p.ReserveE.launch(self,key,row)

    def issue(self):
        if self.blocked() or self.pending_plan or self.frozen:
            return
        if (self.foreign or self.loan or self.bridge_wait or self.deferred or self.control_error
                or not controlled(self) or self.encoder!="gpu" or self.root.anchor.upper()!="X:\\"
                or self.spill!=run.SPILL or self.state["batch"]!=c.t.BATCH
                or any(r.get("running") and k not in self.active for k,r in self.rows.items())):
            self.hold={"fifth":"仅限本批 E 盘任务和 LANES 1 或 2"}
            return
        rows=self.rows
        live=set(self.active)
        require(all(self.permitted(k) and rows[k].get("episode_origin")==TAG
                    and rows[k].get("capture_volume")=="E"
                    and (rows[k]["phase"]=="capture" or rows[k].get("e_spill")==media.SHA)
                    for k in live),"Unexpected active work")
        captures={k for k in live if rows[k]["phase"]=="capture"}
        pending={k for k in ENCODE if k in rows and self.permitted(k)
                 and not rows[k].get("error") and not rows[k].get("failed_stage")
                 and (run.current("encode",rows[k]) and not rows[k].get("encoding_started")
                     or run.current("publish",rows[k]) and rows[k].get("episode_spill")==TAG)}
        ready=[k for k in WINDOW if k in self.ready and k in rows and self.permitted(k) and self.new_capture(k,rows[k])]
        # Give one lane to each history whenever both are ready. Keep the
        # complete set of active reservations visible, even under lane reduction.
        ready.sort(key=lambda k:any((k in HISTORY)==(i in HISTORY) for i in captures))
        require(record.X_FLOOR==7*G,"Unknown X policy")
        try:
            record.X_FLOOR=z.FLOOR
            # One admission at a time. If the E encoder cannot fit now, still
            # allow a smaller verified recorder, retaining every active debit.
            if pending and live==captures:
                with self.scope(lambda k:k in live or k in pending):
                    e.gpu.SpillQueue.issue(self)
                if set(self.active)!=live or self.blocked() or self.frozen:
                    return
            if ready and len(captures)<self.lanes:
                with self.scope(lambda k:k in live or k==ready[0]):
                    e.gpu.SpillQueue.issue(self)
            elif not pending:
                with self.scope(lambda k:k in live):
                    e.gpu.SpillQueue.issue(self)
        finally:
            record.X_FLOOR=7*G


def install():
    a.install()
    e.TAG=TAG
    e.TEMPLATES=TEMPLATES
    e.SCOPE=e.CAPTURE=set(WINDOW)
    e.SEEDS,e.ENCODE=SEEDS,ENCODE
    e.RETAKES,e.CLOSED=set(),set()
    c.OPEN=z.WINDOW=e.ORDER=e.gpu.FIRST=WINDOW
    c.parent=parent
    c.media=e.media=e.gpu.media=media
    e.gpu.HERE,e.gpu.PUB,e.gpu.ALLOWED=HERE,PUB,media.codec.ALLOWED
    e.gpu.binding=binding
    e.gpu.version()
    c.s.v.repairs.RepairQueue=Fifth


def main():
    require(sys.argv[1:]==ARGS or sys.argv[1:]==["--status"],"Exact fifth episode arguments required")
    install()
    if "--status" not in sys.argv:
        require(controlled(SimpleNamespace(root=run.PROD,lanes=2))
                and not any(os.path.lexists(run.PROD/f) for f in ("STOP","DRAIN")),
                "Require LANES=2 and no stop or drain")
        c.s.clock.worker()
        c.s.v.clock.worker()
    return c.s.v.repairs.main()
