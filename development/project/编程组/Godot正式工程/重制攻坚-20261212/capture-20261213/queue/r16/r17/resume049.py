"""Requeue one specific interrupted seed. Preserve all old evidence and stop conditions."""
from pathlib import Path
import hashlib,sys,os,json
from copy import deepcopy
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"r16"))
if hashlib.sha256((HERE.parent/"r16/single.py").read_bytes()).hexdigest()!="579f846f1f04dc360380437f13fdd29f61966a70ca507fa6e791a108e8e3584a":
    raise RuntimeError("Single-lane queue changed")
import single as z
from single import c,e,require,run,G
key="common-049"
parent="common-048"
take="common-049-1188a5ebc7"
ticket="136f15d57cc6ed67021ed3f7d630b6dfe4d011285ac82eff67c48ec343d567c2"
failure="167b5b3c6b47f703b312b735dbc04d2eca535e1ce8c12d04b9318213d1db4ffd"
receipt="806d662a4c197b3668e1bf9c22398da1ddf86c05e3c83e2a27393e3854fc8bbe"
predecessor="364b48a3a2a6a68ce6cf6da58694805cdc8efc0eede8e694cd809518b4b654b4"
marker="r17_recovery_049"
claim=dict(job=key,take=take,input=ticket,previous=failure,receipt=receipt,parent=predecessor)
baseline="6f9ee73ca4aa69e810c5896d70a64d8c8fecb971e47fd1ff229e8545221f6615"


def validate(q):
    state=q.state
    row=q.rows[key]
    require(state["batch"]==c.t.BATCH and row["sha"]==ticket and row.get("episode_origin")==e.TAG
            and not any(os.path.lexists(q.root/m) for m in ("STOP","DRAIN")) and z.single(q.root),
            "Stopped, wrong batch or different assignment")
    if marker in state:
        old=[x for x in state["history"] if x["job"]==key]
        require(state[marker]==claim and len(old)==1 and c.digest(old[0]["row"])==failure
                and row.get("take")!=take,"Unrecognized recovery history")
        return False
    require(c.digest(row)==failure and row["phase"]=="failed" and row["failed_stage"]=="capture"
            and row["take"]==take and not row.get("recorded") and not row.get("running")
            and not any(x["job"]==key for x in state.get("history",[]))
            and not any(k in q.rows for k in z.WINDOW[1:])
            and not any(key in state.get(k,{}) for k in ("approved_retries","automatic_seed_repairs"))
            and not state.get("runtime_errors") and not state.get("retry_sources")
            and not any(r.get("running") for r in q.rows.values()),"Not the specific interrupted 049")
    events=c.t.plain(q.root/"events.jsonl").read_bytes()
    require(hashlib.sha256(events[:806965]).hexdigest()==baseline and all(
            json.loads(line)["event"] in ("delivery-index-error","delivery-index-restored")
            for line in events[806965:].splitlines()),"Changed stop events or another session")
    folder=q.take(row)
    require(folder==q.root/"takes"/take and folder.resolve(strict=True)==folder
            and list((q.root/"takes").glob(key+"-*"))==[folder]
            and not any(os.path.lexists(folder/f) for f in ("encode.json","production.json","segments"))
            and c.t.plain(folder/"STOP").read_bytes()==c.t.BATCH.encode(),"Unexpected previous take")
    r=c.t.document(folder/"receipt.json",receipt)
    term=c.t.document(folder/"terminal.json","f6f78f67a88eb0b77e1d4f15c5ae5385d9ca3e9b54d955ba4607bdac4e8fd87b")
    desktop=c.t.document(folder/"desktop.json","bb367957bcb932d895ba34290a096e8e2ae98c4a403fbe6365e5581e8b79eac3")
    master=run.capture_path(folder,r)
    require(r["job_id"]==key and r["status"]=="retry_or_review" and r["stop_notice"]=="external STOP"
            and r["managed"] and r["closed"] and not r["forced_stop"] and r["terminal"]==term
            and term["code"]==20 and term["reason"]=="coordinator stopped the recording"
            and term["checkpoint_written"] is False and not r["segments"]
            and desktop["launch"]==r["desktop"] and r["desktop"]["desktop_closed"] and r["desktop"]["cleanup_ok"]
            and r["launcher_sha256"]==row["clock_worker"]==e.media.codec.WORKER
            and r["capture_volume"]=="E" and str(master)==row["capture_path"] and master.stat().st_size==59788391,
            "Different failure or incomplete stop evidence")
    job=q.input_for_hold(row)
    require(job==c.t.document(folder/"assignment.json") and job["delivers"]==job["output_segments"]==[]
            and q.rows[parent]["receipt_sha256"]==predecessor and q.rows[parent]["phase"]=="seed",
            "Changed original route")
    c.template(q,key,job)
    return True


def arm(q):
    row=q.rows[key]
    require(c.digest(row)==failure and marker not in q.state and not q.blocked() and z.single(q.root),
            "Interrupted claim already consumed or cancelled")
    clean={k:deepcopy(row[k]) for k in ("priority","title","depends","sha","cap","wall","seconds","episode_origin")}
    q.state.setdefault("history",[]).append(dict(job=key,row=deepcopy(row),time=run.now(),cause="r17 resource interruption"))
    q.state[marker]=dict(claim)
    q.rows[key]=dict(clean,phase="capture",attempts={})
    q.pending_plan=True
    run.save(q.state_file,q.state)
    q.event("rearmed-049",job=key,previous=take,input=ticket)


class Resume(z.Single):
    def recover(self,retries):
        require(not retries and not self.selected and self.normal and not self.index,"No other requests")
        rearm=validate(self)
        super().recover([])
        if rearm:
            arm(self)

    def poll(self):
        # Use the actual, single readings in run.Queue.poll. Do not sample
        # again after workers exit. The native 5 GiB / 1 GiB guards stay intact.
        free,ps=run.free,run.psutil
        sample={}
        def read_disk(path):
            value=free(path)
            if path in (self.root,self.spill):
                sample.setdefault("x_bytes" if path==self.root else "e_bytes",value)
            return value
        class Readings:
            def __getattr__(self,name):
                return getattr(ps,name)
            def virtual_memory(self):
                info=ps.virtual_memory()
                sample.setdefault("ram_bytes",info.available)
                return info
        before=self.reason
        try:
            run.free,run.psutil=read_disk,Readings()
            super().poll()
        finally:
            run.free,run.psutil=free,ps
        if before!=self.reason and self.reason in ("资源保护","E 盘资源保护"):
            self.event("resource-sample",reason=self.reason,**sample)


def install():
    require(run.digest(run.J/"queue/run.py")=="a840278208a5b3b046a9fffe86b76f8025ef481be9c3a62fe7003fb03b7182c0",
            "Unexpected native resource guard")
    z.install()
    c.s.v.repairs.RepairQueue=Resume


def main():
    require(sys.argv[1:]==z.ARGS or sys.argv[1:]==["--status"],"Exact single-lane command required")
    install()
    if "--status" not in sys.argv:
        require(z.single(run.PROD) and not any(os.path.lexists(run.PROD/k) for k in ("STOP","DRAIN")),
                "Require LANES=1 and no stop or drain")
        c.s.clock.worker()
        c.s.v.clock.worker()
    return c.s.v.repairs.main()
