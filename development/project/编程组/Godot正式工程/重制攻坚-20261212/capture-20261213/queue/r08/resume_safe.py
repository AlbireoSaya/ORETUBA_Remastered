"""Same CLI and recovery as r06. Contention never invalidates a healthy recorder."""
import errno
from functools import wraps
import json
from pathlib import Path
import sys
import time

sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"r06"))
import resume
import run
import handoff

DELAYS = (.04,.08,.16,.32,.64,1.0,1.5)
installed = False


class StateBusy(Exception):
    # Do not inherit OSError or RuntimeError: the seat code interprets those as lost ownership.
    pass


def protected_io(fn):
    @wraps(fn)
    def attempt(*args,**kwargs):
        for delay in (*DELAYS,None):
            try:
                return fn(*args,**kwargs)
            except (OSError,json.JSONDecodeError) as exc:
                if isinstance(exc,OSError) and not (
                        exc.errno in (errno.EACCES,errno.EPERM,errno.EBUSY,errno.EAGAIN)
                        or getattr(exc,"winerror",None) in (5,32,33)):
                    raise
                if delay is None:
                    raise StateBusy(f"{fn.__name__}: {exc}") from exc
                time.sleep(delay)
    return attempt


def install():
    global installed
    if installed:
        return
    # Replace only the exact in-memory aliases imported by this controller. Never touch its children.
    for fn in (run.read,run.save,run.digest,handoff.refill_locked,handoff.live_supervisor):
        wrapper = protected_io(fn)
        for name in ("run","run_fast","run_primary","run_next","resume","handoff","refill",
                     "surge","live","overlap","deliver","recover_encoded","encode_surge","reclaim"):
            module = sys.modules.get(name)
            if module and getattr(module,fn.__name__,None) is fn:
                setattr(module,fn.__name__,wrapper)
    resume.Revised = SafeQueue
    installed = True


def watch(fn):
    @wraps(fn)
    def step(self,*args,**kwargs):
        if self.frozen:
            return
        try:
            return fn(self,*args,**kwargs)
        except (StateBusy,PermissionError,json.JSONDecodeError) as exc:
            if not self.frozen:
                self.drain_for_io(exc)
            raise StateBusy(str(exc)) from exc
    return step


class SafeQueue(resume.Revised):
    frozen = False

    def drain_for_io(self,exc):
        # Never snapshot a partial mutation. The last durable running claim and native
        # receipts are reconciled via r06's controller-restart path on the next launch.
        self.frozen = True
        self.draining = True
        print("共享文件暂不可用，停止派单，等待在途任务自然结束。",str(exc),
              sorted(self.active),file=sys.stderr,flush=True)
        while self.active:
            if self.loan is not None:
                try:
                    self.loan.refresh()
                    if self.loan.failed.is_set():
                        self.reason = "交接守卫失效"
                except StateBusy:
                    # An established Seat is owned or already waiting in its own thread.
                    # A busy status file alone is not evidence that the mutex was lost.
                    if self.loan.seat and self.loan.seat.failed.is_set():
                        self.reason = "交接守卫失效"
            # Retain normal STOP, disk/RAM, worker timeout and job-object protections.
            # event() and finish() are intentionally silent until offline recovery.
            run.Queue.poll(self)
            if self.active:
                time.sleep(.5)
        print("在途已收尾。保留原状态与原生回执，用同一命令续接。",file=sys.stderr,flush=True)

    def event(self,*args,**kwargs):
        if not self.frozen:
            return protected_io(super().event)(*args,**kwargs)

    def finish(self,*args,**kwargs):
        if not self.frozen:
            return super().finish(*args,**kwargs)

    # Catch before r03's top-level finally can close the owned Windows job objects.
    poll = watch(resume.Revised.poll)
    read_decisions = watch(resume.Revised.read_decisions)
    refresh = watch(resume.Revised.refresh)
    reviews = watch(resume.Revised.reviews)
    schedule = watch(resume.Revised.schedule)
    snapshot = watch(resume.Revised.snapshot)


def main():
    install()
    try:
        return resume.main()
    except StateBusy as exc:
        print("状态访问失败，须重新启动并核对回执。",str(exc),file=sys.stderr,flush=True)
        return 3


if __name__=="__main__":
    sys.exit(main())

