"""No real game, GPU, delivery or production state writes. Use authentic old and new plans."""
from pathlib import Path
import os
import sys
import time
from uuid import uuid4
from types import SimpleNamespace

import resume
from resume import Revised, KEY, OLD, REVISED, base
from run import BASE, PROD, G, read, save, digest
import run, run_fast

def capture_trial(root, old, revised, phase):
    room = root/phase
    room.mkdir()
    index=room/"index.json"
    q=Revised(room,room/"X",room/"E",index=index)
    q.state["batch"]=base.BATCH
    q.register(old,read(old))
    row = q.rows[KEY]
    row.update(take="old215",phase=phase,attempts={"capture":2})
    if phase=="failed":
        row.update(failed_stage="capture")
    path=room/"old.json"
    path.write_bytes(old.read_bytes())
    save(index,dict(jobs=["old.json"]))
    q.recover([KEY] if phase=="failed" else [])
    q.refresh()
    assert KEY not in q.ready and q.rows[KEY]["phase"]=="failed"
    changed=dict(read(revised),title="unexpected")
    save(room/"drift.json",changed)
    save(index,dict(jobs=["drift.json"]))
    q.refresh()
    assert KEY not in q.ready and q.rows[KEY]["sha"]==OLD
    for key, expected in REVISED.items():
        source=revised.with_name(key+".json")
        assert digest(source)==expected
        (room/source.name).write_bytes(source.read_bytes())
    save(index,dict(jobs=[key+".json" for key in REVISED]))
    q.refresh()
    assert q.ready==set(REVISED) and all(q.rows[k]["sha"]==v for k,v in REVISED.items())
    assert q.state["history"][0]["row"]["take"]=="old215" and not q.rows[KEY]["attempts"]
    assert not q.rows[KEY].get("take")
    q.recover([])
    q.refresh()
    assert len(q.state["history"])==1
    # A clean successful prior receipt must never be replaced, even if its assignment differs.
    q.rows[KEY].update(sha=OLD,phase="accepted",recorded=True)
    q.refresh()
    assert q.rows[KEY]["sha"]==OLD and q.rows[KEY]["phase"]=="accepted"

def encoder_trial(root):
    root.mkdir()
    q=Revised(root,root/"X",root/"E")
    q.encoder="gpu"
    q.gpu_slots=2
    q.spacing=0
    base.GPU=Path(__file__).resolve()
    base.GPU_SHA=digest(base.GPU)
    run.RENDER=root/"cpu-forbidden.py"
    run_fast.free=resume.free=lambda path:100*G
    resume.psutil.virtual_memory=lambda:SimpleNamespace(available=10*G)
    for i in range(3):
        key="t"+str(i)
        (root/"takes"/key).mkdir()
        q.rows[key]=dict(phase="encode",priority=i,seconds=30,depends=[],attempts={},take=key)
    try:
        q.gpu_slots=1
        q.issue()
        q.issue()
        assert len(q.active)==1
        q.gpu_slots=2
        q.bridge_wait=True
        q.issue()
        assert len(q.active)==1
        q.bridge_wait=False
        resume.free=lambda path:5*G
        q.issue()
        assert len(q.active)==1
        resume.free=lambda path:100*G
        q.rows["t1"]["take"]="t0"
        q.issue()
        q.issue()
        assert set(q.active)=={"t0","t2"}
        for name in ["t0","t2"]:
            assert q.active[name].process.wait(timeout=8)==0
        assert len(list((root/"takes").glob("*/ok")))==2
    finally:
        for child in q.active.values():
            child.close()

def main():
    root=BASE/"queue-dev"/("resume-"+uuid4().hex[:10])
    root.mkdir()
    print(root,flush=True)
    old=PROD/"inputs"/(OLD+".json")
    revised=BASE/"routes-dev/lines-r01"/(KEY+".json")
    for phase in ["failed","capture"]:
        capture_trial(root,old,revised,phase)
    encoder_trial(root/"gpu")
    save(root/"result.json",dict(old_refused=True,drift_refused=True,accepted_unchanged=True,
        phases=["failed","capture"],new_tasks=REVISED,prior_take_retained=True,peak_fake_encoders=2,
        helper_excluded=True,space_gate=True,duplicate_take_excluded=True))
    print("PASS")

if __name__=="__main__":
    if len(sys.argv)>1:
        folder=Path(sys.argv[1])
        assert folder.is_relative_to(BASE/"queue-dev") and not os.getenv("WINGLESS_CAPTURE_MANAGED")
        (folder/"ok").touch(exist_ok=False)
        time.sleep(.2)
    else:
        main()
