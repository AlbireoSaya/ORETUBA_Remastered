"""Separate capture claims for corrected cuts, never feed them to the original route."""
import argparse
from collections import Counter,ChainMap
from collections.abc import MutableMapping
from contextlib import contextmanager
import sys

import policy as p
from policy import run, previous, t, require, runtime, PREFIX


class View(MutableMapping):
    """Select rows for a synchronous controller pass. Writes go to the original map."""
    def __init__(self,rows,include):
        self.rows,self.include=rows,include
    def __iter__(self):
        return (k for k in self.rows if self.include(k))
    def __len__(self):
        return sum(1 for _ in self)
    def __getitem__(self,key):
        # Direct lookups still see dependency health and inflight reservations.
        return self.rows[key]
    def __setitem__(self,key,value):
        require(self.include(key),"Excluded queue write")
        self.rows[key]=value
    def __delitem__(self,key):
        require(self.include(key),"Excluded queue removal")
        del self.rows[key]


class RepairQueue(previous.NamedQueue):
    normal=False
    selected=()

    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.plan=p.catalogue()
        repairs=self.state.setdefault("r16_repairs",{})
        require(not any(k.startswith(PREFIX) for k in self.rows)
                and all(k.startswith(PREFIX) for k in repairs),"Mixed route and correction registries")
        self.rows=ChainMap(self.rows,repairs)
        self.historical=set(self.plan["jobs"])|p.EXTRA_HOLD
        self.required=set(self.plan["hold_ids"])|set(self.plan["age_seed_only"])
        self.selected_keys={PREFIX+k for k in self.selected}

    @contextmanager
    def scope(self,include):
        original=self.rows
        self.rows=View(original,include)
        try:
            yield
        finally:
            self.rows=original

    def permitted(self,k):
        if k.startswith(PREFIX):
            return k in self.selected_keys
        return self.normal and k not in self.historical

    def accept_encoded(self,*args,**kwargs):
        raise RuntimeError("Direct imports are disabled for the isolated batch")

    def import_closed(self):
        # All authorized early supplements are already in the drained r14 batch.
        require(self.loan is None and not self.bridge_wait and not self.deferred,"Earlier intake still active")

    def add_repairs(self):
        for k in self.selected:
            item=self.plan["jobs"][k]
            p.correction(item)
            job=p.check_source(self,k,item)
            key=PREFIX+k
            if key not in self.rows:
                self.state["r16_repairs"][key]=dict(phase="capture",priority=self.rows[k]["priority"],
                    title="补录 "+job["title"],depends=run.dependencies(job),sha=item["sha"],
                    cap=job["max_bytes"],wall=job["max_wall_seconds"],seconds=job["max_raster_seconds"],
                    attempts={"capture":run.LIMIT-1},repair_of=k,original_sha256=item["receipt_sha256"])
                self.event("repair-planned",job=key,original=k,take=self.rows[k]["take"])

    def check_identity(self,key,row):
        if key.startswith(PREFIX):
            name=key[len(PREFIX):]
            item=self.plan["jobs"][name]
            p.correction(item)
            require(row.get("repair_of")==name and row["sha"]==item["sha"]
                    and row["original_sha256"]==item["receipt_sha256"] and not row.get("external")
                    and (not row.get("take") or (row.get("owner")==t.BATCH and
                    p.re.fullmatch(p.re.escape(key)+r"-[0-9a-f]{10}",row["take"]))),"Unbound retake")
        else:
            require(not row.get("repair_of"),"Unexpected replacement")

    def recover(self,retries):
        require(self.state["batch"]==t.BATCH and not retries,"Wrong queue or retry mode")
        for k,item in self.plan["jobs"].items():
            p.original(self,k,item)
        for k,row in self.rows.items():
            self.check_identity(k,row)
            if row.get("running"):
                require(self.permitted(k) and (row["phase"]!="capture" or
                        row["running"]["script_sha256"]==p.WORKER),"Drain prior controller before switching")
            if row.get("recorded") and k not in self.historical and (
                    k.startswith(PREFIX) or k in self.required or row.get("clock_worker")):
                # Legacy non-delivering checkpoints do not need replacement.
                if k not in self.plan["age_seed_only"] or row.get("clock_worker") or row["phase"]!="seed":
                    p.verify_clock(self,row)
        p.archive_indices(self)
        self.add_repairs()
        super().recover([])
        self.snapshot()

    def refresh(self,allow_repair=True):
        if self.drain_requested():
            return
        if self.normal:
            with self.scope(lambda k:not k.startswith(PREFIX)):
                super().refresh(allow_repair)
        else:
            self.ready=set()
            self.pending_plan=False
            self.plan_error=None
        self.ready.update(self.selected_keys)

    def invalidate(self,roots):
        affected=set(roots)
        while affected:
            dependents={k for k,r in self.state["jobs"].items() if affected.intersection(r["depends"])}
            if dependents<=affected:
                break
            affected.update(dependents)
        require(not affected.intersection(self.historical),"Pinned original chain needs independent review")
        super().invalidate(roots)

    def read_decisions(self):
        with self.scope(lambda k:k.startswith(PREFIX) or self.permitted(k)):
            super().read_decisions()

    def reviews(self,update=True):
        if update:
            self.read_decisions()
        with self.scope(lambda k:self.normal and not k.startswith(PREFIX) and k not in self.historical):
            super().reviews(False)

    def quarantine(self,key):
        if key not in self.historical and self.permitted(key):
            super().quarantine(key)

    def scan(self):
        if self.normal:
            with self.scope(lambda k:not k.startswith(PREFIX)):
                super().scan()

    def issue(self):
        with self.scope(self.permitted):
            super().issue()

    def launch(self,key,row):
        require(self.permitted(key) and self.rows[key] is row,"Original or unrequested recording blocked")
        self.check_identity(key,row)
        if row["phase"]=="capture":
            if key.startswith(PREFIX):
                k=row["repair_of"]
                p.check_source(self,k,self.plan["jobs"][k])
            source=t.document(self.root/"inputs"/(row["sha"]+".json"),row["sha"])
            require(source["id"]==source["job_id"]==row.get("repair_of",key),"Wrong source identity")
            old=run.WORKER
            try:
                run.WORKER=p.worker()
                row["clock_worker"]=p.WORKER
                return super().launch(key,row)
            finally:
                run.WORKER=old
        if key in self.required or key.startswith(PREFIX) or row.get("clock_worker"):
            p.verify_clock(self,row)
        return super().launch(key,row)

    def valid_result(self,row):
        if row["phase"]=="capture":
            require(row.get("clock_worker")==p.WORKER,"Legacy capture refused")
            p.verify_clock(self,row)
        super().valid_result(row)

    def snapshot(self,status="运行中"):
        saved=run.save
        def present(path,value):
            if path==self.root/"status.json":
                rows=value["jobs"]
                value["corrections"]=p.pending(self)
                for key,item in value["corrections"].items():
                    rows[key]["state"]="旧片保留，补录已验" if item["phase"]=="accepted" else "旧片隔离，待替换"
                value["counts"]=dict(Counter(r["state"] for r in rows.values()))
            elif path==self.root/"delivery-index.json":
                # r15 has already resolved aliases and verified real media.
                view=[]
                for movie in value:
                    key=movie["job"]
                    if key in self.historical:
                        continue
                    if key.startswith(PREFIX):
                        r=self.rows[key]
                        if r["phase"]!="accepted":
                            continue
                        try:
                            k=r["repair_of"]
                            self.check_identity(key,r)
                            previous.bound(self,k,r,self.movie_cache,full=True)
                            p.verify_clock(self,r)
                            require(movie["id"] in self.plan["jobs"][k]["delivers"],"Wrong replacement segment")
                        except (OSError,RuntimeError,ValueError,KeyError,TypeError) as exc:
                            self.event("replacement-held",job=key,error=str(exc))
                            continue
                        movie=dict(movie,job=k,repair=key)
                    view.append(movie)
                value[:]=view
            return saved(path,value)
        try:
            run.save=present
            super().snapshot(status)
        finally:
            run.save=saved


def parse(argv):
    parser=argparse.ArgumentParser(add_help=False,allow_abbrev=False)
    parser.add_argument("--repair",action="append",default=[])
    parser.add_argument("--continue-main",action="store_true")
    scope,rest=parser.parse_known_args(argv)
    args=p.options(rest)
    require(not args.accept_encoded and len(scope.repair)==len(set(scope.repair))
            and (scope.repair or scope.continue_main or args.status),"Specify unique repair jobs or --continue-main")
    if not args.status:
        plan=p.catalogue()
        for name in scope.repair:
            require(name in plan["jobs"],"Unknown repair")
            p.correction(plan["jobs"][name])
        p.checks.version()
        p.worker()
    return scope,rest


def main():
    flags,sys.argv[1:]=parse(sys.argv[1:])
    RepairQueue.normal=flags.continue_main
    RepairQueue.selected=tuple(flags.repair)
    previous.install()
    runtime.resume.Revised=RepairQueue
    return runtime.main()

