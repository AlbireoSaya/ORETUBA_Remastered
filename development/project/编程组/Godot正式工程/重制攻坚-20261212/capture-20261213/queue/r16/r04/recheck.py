"""Inspect originals, first repairs and dependent 193 retake, or export a filtered playlist."""
from types import SimpleNamespace
from collections import ChainMap
import importlib.util
import second as s
import legacy024
from rename import open_view

spec=importlib.util.spec_from_file_location("initial_recheck",s.HERE.parent/"r03/recheck.py")
audit=importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def load():
    s.install()
    view=open_view()
    q=s.SecondQueue.__new__(s.SecondQueue)
    q.__dict__.update(view.__dict__)
    q.plan=s.scope()
    q.rows=ChainMap(q.rows,q.state.get("r16_repairs",{}))
    q.deferred_clips=s.list_jobs()
    q.historical=set(q.plan["jobs"])|set(q.deferred_clips)|s.p.EXTRA_HOLD|set(legacy024.HOLDS)
    if not s.usable(q):
        q.historical.add(s.CR)
    return q


audit.load=load
audit.v=SimpleNamespace(VisualQueue=s.SecondQueue,verify_clock=s.verify_clock)
if __name__=="__main__":
    audit.main()

