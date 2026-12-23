"""Synthetic contention and restart checks. No game, encoder or production write."""
from pathlib import Path
import sys
import time
from types import SimpleNamespace
from uuid import uuid4
import resume_safe as s
s.install()
import run,run_primary,handoff,resume
from run import BASE,PROD,save,read
from test_seed_recovery import capture


def smoke():
    test=BASE/"queue-dev"/("retry-io-"+uuid4().hex[:10])
    test.mkdir()
    print(test,flush=True)
    s.DELAYS=(.005,.01)
    assert run_primary.read is run.read is handoff.read and run_primary.save is run.save
    class Temp:
        attempts=0
        def read_bytes(self):
            self.attempts+=1
            if self.attempts<3:
                raise PermissionError(13,"test")
            return b'{"ok":true}'
    assert run_primary.read(Temp())["ok"]
    base=test/"production"
    base.mkdir()
    q=s.SafeQueue(base,test/"X",test/"E")
    state=read(PROD/"state.json")
    stale={k:r for k,r in state["jobs"].items() if r.get("running")}
    assert len(stale)==8
    for k,r in stale.items():
        if r.get("external"):
            r["external"]=str(test/"refill"/r["take"])
        q.rows[k]=r
    q.state["batch"]=state["batch"]
    q.recover([])
    assert all(not r.get("running") for r in stale.values())
    assert len([r for r in stale.values() if r["phase"]=="capture"])==6
    assert sum(r["phase"]=="encode" and r.get("recorded") and r["encoding_started"] for r in stale.values())==2
    assert stale[resume.KEY]["sha"]==resume.REVISED[resume.KEY]
    # Reconciliation must reuse a closed native success even when no controller receipt was persisted.
    job=read(PROD/"inputs"/(stale[resume.KEY]["sha"]+".json"))
    (base/"inputs"/(stale[resume.KEY]["sha"]+".json")).write_bytes(
        (PROD/"inputs"/(stale[resume.KEY]["sha"]+".json")).read_bytes())
    r=stale[resume.KEY]
    r.update(take="fake-closed",running=dict(log="sample"),capture_volume="X",attempts={"capture":1})
    r["capture_path"]=str(q.take(r)/"record.ogv")
    capture(q.take(r),job)
    q.recover([])
    assert r["recorded"] and r["phase"]=="encode"
    q.cleanup.shutdown()
    # A genuine Job Object child writes proof only after a persistent read failure.
    class Trial(s.SafeQueue):
        def observe_supplement(self):
            run_primary.read(type("Busy",(),{"read_bytes":lambda self:(_ for _ in ()).throw(PermissionError(13,"busy"))})())
    b=test/"child"
    b.mkdir()
    c=Trial(b,test/"X",test/"E")
    c.rows["test"]=dict(phase="encode",running=dict(log="test"),take="dummy",seconds=30,wall=30,depends=[])
    ch=run.Child([Path(__file__).resolve(),test/"natural"],b/"child.log",run.ROOT)
    c.active["test"]=ch
    save(c.state_file,c.state)
    before=c.state_file.read_bytes()
    try:
        c.poll()
        assert False
    except s.StateBusy:
        pass
    assert c.frozen and not c.active and (test/"natural").exists() and ch.process.returncode==0
    assert before==c.state_file.read_bytes()
    c.cleanup.shutdown()
    save(test/"result.json",dict(retry=True,persistent_busy_drained=True,old_captures=6,old_encodes=2,
                                 updated_215=True,reused_closed_capture=True,production_changed=False))
    print("PASS")


if __name__=="__main__":
    if len(sys.argv)>1:
        path=Path(sys.argv[1])
        assert path.is_relative_to(BASE/"queue-dev")
        time.sleep(.3)
        path.touch()
    else:
        smoke()
