"""Sole r08.1 entry. Validate the current session's whole ledger before any disk wait."""
from pathlib import Path
import sys

sys.dont_write_bytecode=True
import resume_once as a

g=a.g
need=g.need
BASE="64ac24d5930e4d2bc62c3e224aa050d44fb074d8edd337084bc5baf0036e60d5"
SESSION=a.session
THRESHOLDS=a.thresholds
OK={"capture":{"seed","encode"},"encode":{"publish"},"publish":{"review"}}
ALLOWED={"start","end","planned","reviewed","released","lane-limit","overlap-start","overlap-result"}


def combined(state):
    # r16/manage already merges both maps. Also support a plain on-disk snapshot.
    rows=state["jobs"].copy()
    for k,r in state.get("r16_repairs",{}).items():
        need(k.startswith("repair-") and rows.get(k,r)==r,"补录登记冲突")
        rows[k]=r
    return dict(state,jobs=rows)


def clean(events):
    anchor=max(i for i,r in enumerate(events) if r["event"]=="controller-start")
    tail=events[anchor+1:]
    report=None
    stages=set()
    for i,r in enumerate(tail):
        name=r["event"]
        need(not r.get("error") and not r.get("interruption"),"本轮存在未核异常")
        if name=="controller-end":
            need(not stages,"录次未闭合")
            if report is None:
                need(i==len(tail)-1,"主控退出后记录异常")
            else:
                # run_primary.loop finally closes the last outstanding sampling process.
                last=tail[-1]
                need(i==len(tail)-2 and last["event"]=="overlap-unfinished"
                     and last["report"]==report and last["time"]>=r["time"] and
                     not last.get("error") and not last.get("interruption"),"旁路退出记录异常")
            return events[:anchor+i+2]
        need(name in ALLOWED,"未知或中止记录 "+name)
        if name in ("start","end"):
            identity=(r["job"],r["take"],r["stage"],r["pid"],r["born"])
            if name=="start":
                need(identity not in stages and r["stage"] in OK,"重复或异常启动")
                stages.add(identity)
            else:
                need(r["code"]==0 and r["next"] in OK[r["stage"]] and identity in stages,
                     "本轮有失败或异常退役")
                stages.remove(identity)
        elif name=="reviewed":
            need(r["result"]=="accepted","本轮新拒收")
        elif name=="overlap-start":
            need(report is None and r["report"],"旁路记录不连续")
            report=r["report"]
        elif name=="overlap-result":
            need(report and r["report"]==report and r["exists"] is True and r["code"] in (0,3),
                 "旁路返回冲突或异常")
            report=None
    raise g.Hold("没有本轮结束记录")


def session(code,guard_code,events,governor,status,metric,state,lanes):
    SESSION(code,guard_code,clean(events),governor,status,metric,combined(state),lanes)


def thresholds(state,status):
    return THRESHOLDS(combined(state),status)


g.PINNED[Path(a.__file__).resolve()]=BASE
a.session=session
a.thresholds=thresholds


if __name__=="__main__":
    try:
        a.main(sys.argv[1:])
    except Exception as exc:
        a.log("stopped",reason=str(exc))
        raise SystemExit(2)
