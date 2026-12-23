"""Inhibit eight previously delivered recordings without revising their original state."""
from collections import Counter
from pathlib import Path
import sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"r02"))
import visual as v
from policy import run,t,require,previous
from binding import receipt

LIST=HERE/"deferred.json"
LIST_SHA="4475db9967542f791416a1dd4406a608e98167a20e2b0968f1ca8f2f3f211ffd"


def list_jobs():
    data=t.document(LIST,LIST_SHA)
    require(data["batch"]==t.BATCH and len(data["jobs"])==8,"Wrong deferral list")
    return data["jobs"]


def original(q,key,item):
    row=q.rows[key]
    require(q.state["batch"]==t.BATCH and row["take"]==item["take"] and row["sha"]==item["assignment_sha256"]
        and row["phase"]==item["phase"] and row["receipt_sha256"]==item["receipt_sha256"]
        and row["delivery_sha256"]==item["delivery_sha256"] and row["volume"]==item["volume"]
        and row.get("review_sha256")==item["review_sha256"] and row.get("recorded")
        and not row.get("running") and not row.get("invalidated_by"),"Changed deferred identity: "+key)
    folder=q.folders[row["volume"]]
    q.verify_folder(folder)
    segments=receipt(folder/item["take"],row)["segments"]
    require(len(segments)==1 and segments[0]["id"]==item["id"]
            and segments[0]["sha256"]==item["clip_sha256"],"Wrong deferred media: "+key)
    return row


class DeferredQueue(v.VisualQueue):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.deferred_clips=list_jobs()
        self.historical.update(self.deferred_clips)

    def recover(self,retries):
        for key,item in self.deferred_clips.items():
            original(self,key,item)
        super().recover(retries)

    def snapshot(self,status="运行中"):
        old=run.save
        def present(path,value):
            if path==self.root/"status.json":
                value["deferred_visual"]=self.deferred_clips
                for key in self.deferred_clips:
                    value["jobs"][key]["state"]="旧片暂缓，待画面复核"
                value["counts"]=dict(Counter(r["state"] for r in value["jobs"].values()))
            return old(path,value)
        try:
            run.save=present
            super().snapshot(status)
        finally:
            run.save=old


def main():
    v.install()
    v.repairs.RepairQueue=DeferredQueue
    if "--status" not in sys.argv:
        v.clock.worker()
    return v.repairs.main()

