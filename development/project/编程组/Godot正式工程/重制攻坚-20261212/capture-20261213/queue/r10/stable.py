"""r10.1: never restore capacity on an unacknowledged or stale occupancy report."""
from datetime import datetime
from pathlib import Path
import sys
import time

sys.dont_write_bytecode=True
import adaptive
from adaptive import previous as guard

PIN="c66c31a8ded709062e0df78c7a5dfa95b2751bb876341a8709a7865a43308260"
original_change=guard.change


class Policy(adaptive.Policy):
    def next(self,t,value,active,ram,cpu,ready,disks):
        before=self.changed
        result=super().next(t,value,active,ram,cpu,ready,disks)
        if result>value:
            # An unconfirmed suggestion must not consume a ramp interval. A real
            # capacity change is observed on the next active-count transition.
            self.changed=before
            if not ready:
                return value
        return result


def fresh(expected,target,metrics,state,now,ram,alive):
    age=datetime.fromisoformat(metrics["time"]).timestamp()
    if (metrics["batch"]!=guard.BATCH or state["batch"]!=guard.BATCH or metrics["status"]!="运行中"
            or metrics["requested"]!=expected.value or age<=expected.mtime/1e9 or not 0<=now-age<=5
            or not metrics["ready"] or metrics["cpu_hold"]):
        return False
    running={k:r["running"] for k,r in state["jobs"].items() if r["phase"]=="capture" and r.get("running")}
    visible={r["job"]:r["pid"] for r in metrics["active"] if r["stage"]=="capture"}
    if (len(running)!=metrics["recording"] or running.keys()!=visible.keys()
            or len(set(visible.values()))!=len(visible)):
        return False
    for key,row in running.items():
        if row.get("pid")!=visible[key] or not row.get("born") or not alive(row["pid"],row["born"]):
            return False
    extra=max(0,target-len(running))
    return ram >= (6+2.5*extra if extra else 6.85)


def alive(pid,born):
    try:
        proc=guard.psutil.Process(pid)
        return abs(proc.create_time()-born)<.001 and proc.is_running()
    except guard.psutil.Error:
        return False


class WaitForSample(Exception):
    pass


def checked_change(path,expected,target,recheck):
    if target<=expected.value:
        return original_change(path,expected,target,recheck)
    def confirm():
        recheck()
        # Re-read after the original PID/command, mutex, lock and marker checks.
        # LANES is still exclusively held against any other writer.
        metrics=guard.read(guard.PROD/"throughput.json")
        state=guard.read(guard.PROD/"state.json")
        status=guard.read(guard.PROD/"status.json")
        if (status["pid"]!=metrics["pid"] or status["status"]!="运行中"
                or not guard.room_ok(guard.disks())
                or not fresh(expected,target,metrics,state,time.time(),
                             guard.psutil.virtual_memory().available/guard.G,alive)):
            raise WaitForSample
        guard.check_markers()
    try:
        return original_change(path,expected,target,confirm)
    except WaitForSample:
        return expected


class Governor(guard.Governor):
    def record(self,event,**fields):
        if event=="lanes" and fields["after"]!=self.token.value:
            return
        super().record(event,**fields)


def install():
    adaptive.install()
    guard.PINNED[Path(adaptive.__file__).resolve()]=PIN
    guard.Policy=Policy
    guard.change=checked_change
    guard.Governor=Governor


if __name__=="__main__":
    install()
    try:
        guard.main()
    except Exception as exc:
        print("停止管理："+str(exc),file=sys.stderr,flush=True)
        sys.exit(2)

