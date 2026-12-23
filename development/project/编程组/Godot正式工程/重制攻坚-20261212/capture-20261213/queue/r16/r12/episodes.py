"""Closed intake for episodes 2–4. The original route remains the checkpoint authority."""
from pathlib import Path
import hashlib, importlib.util, json, os, re, sys
from types import FunctionType,SimpleNamespace
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"r11"))
import third
from third import gpu,run,s,p,t,b,require,G

FIX=("common-024","common-026")
RETAKES={"repair-"+k for k in FIX}
CLOSED={"common-017","common-036","common-037"}
TEMPLATES=t.document(HERE/"templates.json","26986927eb0237cd2692a6b7f4bd6962cf5d60f50dbea7e6bb4ebb45c18259b0")
SEEDS={f"common-{n:03}" for n in range(47,52)}
CAPTURE=set(TEMPLATES)|RETAKES
ENCODE=(CAPTURE|CLOSED)-SEEDS
SCOPE=CAPTURE|CLOSED
TAG="ab24b7941c64-episodes-02-04-r12"
PUB="274b02ceec6ce549093de728f10bf3225f9598843ae88541e38c5c177b50c079"
require(run.digest(HERE/"publisher/deliver.py")==PUB,"Publisher drift")
spec=importlib.util.spec_from_file_location("episode_publisher",HERE/"publisher/deliver.py")
media=importlib.util.module_from_spec(spec)
spec.loader.exec_module(media)
require(t.BATCH=="ab24b7941c64" and ENCODE==set(media.codec.ALLOWED)
        and set(TEMPLATES)=={f"common-{n:03}" for n in range(38,60)}
        and media.codec.TEMPLATES=={k:v["sha"] for k,v in TEMPLATES.items() if k not in SEEDS},
        "Episode whitelist drift")
native_bind=gpu.binding
native_scratch=gpu.scratch
native_checked=gpu.checked
ORDER=tuple(sorted(SCOPE,key=lambda k:int(k[-3:])))


def template(q,key,job):
    require(key in TEMPLATES and key==job["job_id"]==job["id"],"Outside episode plan")
    copy=dict(job,entry=dict(job["entry"]))
    seeds=copy["entry"].pop("seed_files")
    steps=copy.pop("expected_first_steps",None)
    normalized=json.dumps(copy,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
    require(hashlib.sha256(normalized).hexdigest()==TEMPLATES[key]["sha"]
            and job["delivers"]==[item["id"] for item in job["output_segments"]]==([] if key in SEEDS else [key]),
            "Changed episode assignment")
    row=q.rows[job["predecessor"]]
    require(row["recorded"] is True and row["phase"] not in ("rejected","failed") and not row.get("invalidated_by"),
            "Unavailable original-route checkpoint")
    take=q.take(row)
    receipt=t.document(take/"receipt.json",row["receipt_sha256"])
    end=receipt["terminal"]["end_reference"]
    expected={":".join(job["capture_start"]):end["step"]} if [end["source"],end["scene"]]==job["capture_start"] and end.get("step") else None
    require(steps==expected and seeds and seeds==receipt["checkpoint_files"],"Changed checkpoint or first step")
    for seed in seeds:
        path=Path(seed["path"])
        require(path.is_relative_to(take/"roaming") and run.digest(t.plain(path))==seed["sha256"],
                "Checkpoint mismatch")


def binding(q,k,r):
    require(k in ENCODE and q.rows[k] is r and q.permitted(k) and r["phase"] in ("encode","publish")
            and not r.get("external") and not r.get("running") and not r["attempts"].get(r["phase"])
            and (k in CLOSED or r.get("episode_origin")==TAG),"Episode claim rejected")
    fixed,receipt=media.codec.ALLOWED[k]
    if not fixed:
        template(q,k,q.input_for_hold(r))
    checker=FunctionType(native_bind.__code__,dict(vars(gpu),ALLOWED={k:(fixed or r["sha"],receipt)}))
    checker(q,k,r)
    if k in RETAKES:
        third.verify(q,r)
    if r["phase"]=="publish":
        require(r.get("episode_spill")==TAG,"Foreign publication")
    else:
        r["episode_spill"]=TAG


def scratch(q,k,r):
    if k not in RETAKES:
        return native_scratch(q,k,r)
    # Use the original recording id for the r13 frame/metadata checks. Only the
    # name of the take differs. No reservation is reduced before a full binding.
    binding(q,k,r)
    name=r["repair_of"]
    take=q.take(r)
    require(re.fullmatch(re.escape(k)+r"-[a-f0-9]{10}",take.name) and r["take"]==take.name,
            "Unbound repair name")
    check=SimpleNamespace(root=q.root,state=q.state,rows={name:r},take=lambda row:take)
    # Give the verifier the exact source id for metadata checks and the exact
    # registered repair prefix for its single filename comparison.
    class Names:
        fullmatch=staticmethod(re.fullmatch)
        escape=staticmethod(lambda key:re.escape(k) if key==name else re.escape(key))
    verify=FunctionType(native_scratch.__code__,dict(native_scratch.__globals__,re=Names))
    return verify(check,name,r)


def checked(take,*,published=False):
    root=run.read(take/"encode.json")
    if published and root.get("script_sha256")==media.SHA:
        # NamedQueue.bound verifies real movies independently from scratch. Do
        # not require a released copy after the signed cleanup has completed.
        rows=media.named.checked(take,published=True)
        if any(not media.codec.clip_path(take,m,allow_missing=True).exists() for m in rows):
            key=take.name.rpartition("-")[0]
            state=run.read(run.PROD/"state.json")
            row=state["r16_repairs" if key in RETAKES else "jobs"][key]
            approval(run.PROD,media.base.FOLDER,row,state["batch"])
            require("released_bytes" in row and row["take"]==take.name and row["delivery"]==media.named.metadata(take,rows,media.named.filename),
                    "Missing unaudited E clip")
            return rows
    return native_checked(take,published=published)


def approval(root,folder,row,batch):
    key,_,suffix=row["take"].rpartition("-")
    require(key in ENCODE and re.fullmatch("[0-9a-f]{10}",suffix)
            and root==run.PROD and folder==media.base.FOLDER and batch==row["owner"]==t.BATCH
            and row.get("episode_spill")==TAG and row.get("e_spill")==media.SHA
            and row["phase"]=="accepted" and row["volume"]=="E" and row.get("allow_cleanup") is True
            and not any(row.get(f) for f in ("running","external","invalidated_by","error","review_error",
                                               "release_error","failed_stage","seed_blocked")),"Unapproved cleanup")
    report=t.document(root/"reviews"/(row["take"]+".json"),row["review_sha256"])
    require(report["verdict"]=="pass" and report["take"]==row["take"] and report["reviewer"] and report["evidence"]
            and report["allow_cleanup"] is True and report["delivery_sha256"]==row["delivery_sha256"],
            "Unbound review")
    return key


class EpisodeQueue(third.ThirdQueue):
    def permitted(self,key):
        return key in SCOPE and super().permitted(key)

    def recover(self,retries):
        require(not retries and self.normal and tuple(self.selected)==FIX and not self.index
                and all(not row.get("running") or self.permitted(key)
                        and (row.get("episode_origin")==TAG or key in CLOSED and row.get("episode_spill")==TAG)
                        for key,row in self.rows.items()),"Drain all previous claims before starting")
        for k in SCOPE-CLOSED:
            require(k not in self.rows or self.rows[k].get("episode_origin")==TAG,"Previous job collision "+k)
        super().recover([])

    def add_repairs(self):
        require(tuple(self.selected)==FIX,"Select 024 and 026 only")
        prior=set(self.state["r16_repairs"])
        super().add_repairs()
        for k in RETAKES-prior:
            self.rows[k]["episode_origin"]=TAG

    def scan(self):
        # Prior approvals and all pre-existing failures are deliberately inert.
        return

    def repair_seeds(self,allow_repair):
        require(not self.state.get("runtime_errors") and not self.state.get("retry_sources"),
                "Planner reports an error, no automatic retake")
        return False

    def archive(self,*args,**kwargs):
        raise RuntimeError("No retirement in this window")

    def invalidate(self,roots):
        if roots:
            self.plan_error="Review rejected, no automatic retake"
            self.pending_plan=True
            self.ready.clear()

    def register(self,path,job):
        key=job["id"]
        if key not in TEMPLATES:
            return
        require(key not in self.rows and key not in self.state.get("automatic_seed_repairs",{})
                and key not in self.state.get("approved_retries",{}),"No replacement or ticket replay")
        template(self,key,job)
        super().register(path,job)
        self.rows[key]["episode_origin"]=TAG

    def refresh(self,allow_repair=True):
        if any(r["phase"]=="rejected" or r.get("invalidated_by") for r in self.rows.values()):
            self.plan_error="Rejected or revoked parent"
            self.ready.clear()
            self.pending_plan=False
            return
        super().refresh(False)
        self.ready.intersection_update(CAPTURE)

    def estimate(self,row):
        key=(self._budget or {}).get(id(row))
        if row["phase"]!="capture" or key not in SEEDS or not self.low:
            return super().estimate(row)
        # r09 metadata-only X charge for five non-delivering, ordered checkpoints.
        room=self._room
        self.proposed=self.offer=None
        job=self.input_for_hold(row)
        template(self,key,job)
        if (key in self.ready and self.new_capture(key,row) and row["cap"]==job["max_bytes"]==job["scratch_cap_bytes"]>0
                and row["wall"]==job["max_wall_seconds"] and row["seconds"]==job["max_raster_seconds"]
                and run.dependencies(job)==row["depends"] and not self.pending_plan and not self.blocked()
                and not self.foreign and not row.get("capture_path") and not row.get("seed_repair")
                and not row.get("recorded") and job["delivers"]==job["output_segments"]==[]
                and 7*G+third.M<=room["X"]<8*G and room["E"]>=max(12*G,row["cap"]+6*G)):
            self.proposed=(key,row,room,room["X"],room["E"],row["cap"])
            return G+third.M
        return max(room["X"],0)+G

    def new_capture(self,k,r):
        return (k in CAPTURE and r.get("episode_origin")==TAG and r["phase"]=="capture"
                and r["attempts"]==({"capture":run.LIMIT-1} if k in RETAKES else {})
                and not any(r.get(f) for f in ("take","running","recorded","encoding_started","error","failed_stage",
                        "seed_blocked","invalidated_by","approval","external","seed_repair")))

    def launch(self,k,r):
        # r10's only E encoder calls its own parent directly, through binding().
        # All other dispatch paths, including the native X GPU, stop here.
        require(self.permitted(k) and self.new_capture(k,r) and k in self.ready
                and r["capture_volume"]=="E" and not self.blocked(),"Not a fresh E capture")
        if k in TEMPLATES:
            template(self,k,self.input_for_hold(r))
        return super().launch(k,r)

    def issue(self):
        if self.blocked() or self.pending_plan or self.frozen:
            return
        rows=self.rows
        require(all(self.permitted(k) for k in self.active),"Unexpected concurrent task")
        active_codec=any(rows[k]["phase"]!="capture" for k in self.active)
        pending=[k for k in ORDER if k in ENCODE and k in rows and self.permitted(k)
                 and not rows[k].get("error") and not rows[k].get("failed_stage")
                 and (run.current("encode",rows[k]) and not rows[k].get("encoding_started")
                      or run.current("publish",rows[k]) and rows[k].get("episode_spill")==TAG)]
        available=[k for k in ORDER if k in self.ready and k in rows and self.permitted(k) and self.new_capture(k,rows[k])]
        # Reserve the oldest ready encode before admitting another recorder.
        front=set(pending if not active_codec else [])
        if available and (not pending or active_codec):
            front.add(available[0])
        old_keys=self.selected_keys
        try:
            self.selected_keys=old_keys.intersection(front|set(self.active))
            with self.scope(lambda k:k in front or k in self.active):
                gpu.SpillQueue.issue(self)
        finally:
            self.selected_keys=old_keys

    def finish(self,k,code,interruption=None):
        require(self.permitted(k),"Foreign work")
        row=self.rows[k]
        stage=row["phase"]
        super().finish(k,code,interruption)
        if not self.frozen and row.get("error") and row["phase"]==stage:
            row.update(phase="failed",failed_stage=stage)
            run.save(self.state_file,self.state)

    def managed(self,key):
        return key in ENCODE and self.rows[key].get("episode_spill")==TAG

    def read_decisions(self):
        if not self.drain_requested():
            with self.scope(self.managed):
                run.Queue.read_decisions(self)

    def accepted_chain(self,row):
        return False

    def reviews(self,update=True):
        # An independent idle-time adapter owns any future releases. Absolutely
        # no existing or new file is reclaimed by this live controller.
        if update:
            self.read_decisions()


def install():
    third.install()
    gpu.HERE,gpu.PUB,gpu.media=HERE,PUB,media
    gpu.FIRST,gpu.ALLOWED=ORDER,media.codec.ALLOWED
    gpu.binding,gpu.scratch=binding,scratch
    gpu.named_queue.named.checked=checked
    gpu.version()
    s.v.repairs.RepairQueue=EpisodeQueue


def main():
    install()
    args=["--lanes","9","--vsync","disable","--encoder","gpu","--gpu-slots","2",
          "--continue-main","--repair",FIX[0],"--repair",FIX[1]]
    require(sys.argv[1:]==args or sys.argv[1:]==["--status"],"Use the exact episode command")
    if "--status" not in sys.argv:
        require(not any(os.path.lexists(run.PROD/x) for x in ("STOP","DRAIN")),"Stop or drain requested")
        s.clock.worker()
        s.v.clock.worker()
    return s.v.repairs.main()
