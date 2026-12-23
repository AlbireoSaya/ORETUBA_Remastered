"""r14 controller with path-aware presentation, publication and reclamation."""
from binding import (HERE, PIN, EQueue, run, runtime, t, options, checks, named,
                     bound, mapped_folder, projected, require)
import sys
import run_next
import reclaim


def release(root,folder,row,batch):
    require(batch==t.BATCH and row["owner"]==batch,"Wrong batch for reclamation")
    # Let the existing implementation re-read all original receipts and approvals,
    # rehash the actual movie and exclusively lock only its original scratch files.
    return reclaim.reclaim(root,mapped_folder(folder,row),row,batch)


class NamedQueue(EQueue):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.movie_cache = {}
        self.index_errors = {}

    def recover(self,retries):
        super().recover(retries)
        # Warm up the digest cache before starting any new child. Each later
        # snapshot rechecks physical names, identity, size and timestamps.
        for key,row in self.rows.items():
            if row.get("delivery") and not row.get("invalidated_by"):
                try:
                    bound(self,key,row,self.movie_cache)
                except (OSError,RuntimeError,ValueError,KeyError,TypeError) as exc:
                    self.event("delivery-index-error",job=key,error=str(exc))

    def snapshot(self,status="运行中"):
        save = run.save
        def presented(path,value):
            if path==self.root/"delivery-index.json":
                view,errors = projected(self,value,self.movie_cache)
                if errors!=self.index_errors:
                    self.index_errors = errors
                    self.event("delivery-index-error" if errors else "delivery-index-restored",errors=errors)
                # r03 uses this same temporary list for both volumes and playlists.
                # None of its entries is a live state row or a historical receipt.
                value[:] = view
            return save(path,value)
        try:
            run.save = presented
            super().snapshot(status)
        finally:
            run.save = save

    def valid_result(self,row):
        if row["phase"]!="publish":
            return super().valid_result(row)
        check = dict(row)
        super().valid_result(check)
        key = named.read(self.take(row)/"job.json")["job_id"]
        bound(self,key,check,self.movie_cache,full=True)
        row.update(check)

    def accept_encoded(self,key,batch,published_only=False):
        row = self.rows[key]
        if row["phase"] in ("review","accepted") and row.get("delivery"):
            require(batch==self.state["batch"]==t.BATCH,"Wrong batch")
            bound(self,key,row,full=True)
            return
        return super().accept_encoded(key,batch,published_only)

    def launch(self,key,row):
        if row["phase"]!="publish":
            return super().launch(key,row)
        require(named.digest(HERE/"deliver.py")==PIN,"Unreviewed publisher")
        previous = run.HERE
        try:
            run.HERE = HERE
            return super().launch(key,row)
        finally:
            run.HERE = previous


def install():
    require(named.digest(HERE/"deliver.py")==PIN,"Publisher changed")
    runtime.install()
    run_next.publish = named.publish
    run.reclaim = release
    runtime.resume.Revised = NamedQueue


def main():
    args = options(sys.argv[1:])
    if not args.status:
        checks.version()
    install()
    return runtime.main()

