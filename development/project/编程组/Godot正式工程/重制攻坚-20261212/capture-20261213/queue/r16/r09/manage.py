"""The r07 LANES policy with the recording-only X floor and orderly idle detach."""
import importlib.util
from pathlib import Path
import sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("headroom_guard",HERE.parent/"r07/manage.py")
prior=importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)
guard=prior.guard
PINS={
    "../r07/manage.py":"e9397170cb9ac3ca859522e9feee0ce19b6a111a884dc42d122f7766d19f4cc8",
    "record_e.py":"795e30aa69f39cc75a4716f1a852a15c29d948a25dfd016b940fe83079b7dad4",
    "resume_safe.py":"c42ab387eeee459d6a4814781b2ae6b882ec75103718700d9e8133bbbc792c15",
}
WAIT="等待前驱或资源，保留进度"


def live_space(space):
    return space[0]>=7 and space[1]>=8


def settle(gov,pid,exit_code):
    # No writes and no restart. Only accept a terminal idle snapshot and a
    # matching natural process exit if the monitor sampled during shutdown.
    for _ in range(20):
        gov.unchanged()
        code=exit_code()
        if code is not None:
            break
        guard.time.sleep(.5)
    status=guard.read(guard.PROD/"status.json")
    metrics=guard.read(guard.PROD/"throughput.json")
    events=guard.records(guard.PROD/"events.jsonl")
    start=next(r for r in reversed(events) if r["event"]=="controller-start")
    guard.need(code==2 and status["pid"]==metrics["pid"]==start["pid"]==pid
               and metrics["batch"]==guard.BATCH and not metrics["active"]
               and status["status"]==metrics["status"]==WAIT
               and events[-1]["event"]=="controller-end" and events[-1]["status"]==WAIT,
               "无法确认自然收尾，停止管理")
    gov.record("exit",pid=pid,code=code)
    return code


def install(pid,born,normal,repairs):
    prior.install(pid,born,normal,repairs)
    guard.PINNED.update({(HERE/name).resolve():digest for name,digest in PINS.items()})
    guard.TARGET=HERE/"resume_safe.py"
    guard.COMMAND[4]=str(guard.TARGET)
    guard.INITIAL=guard.COMMAND.copy()
    guard.room_ok=live_space
    class Governor(guard.Governor):
        def monitor(self,pid,exit_code):
            try:
                return super().monitor(pid,exit_code)
            except guard.Hold as exc:
                if str(exc)!="主控已暂停或退出":
                    raise
                return settle(self,pid,exit_code)
    guard.Governor=Governor


if __name__=="__main__":
    prior.prior.prior.main(install)
