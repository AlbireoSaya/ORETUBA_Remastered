"""r10.1 supplemental tests. Replay the real r09 decisions without writing production."""
from datetime import datetime, timezone
import json
from uuid import uuid4
from types import SimpleNamespace

import stable
import test_adaptive as prior
from stable import Policy,guard as g

def main():
    prior.Policy=Policy
    real=prior.replay()
    prior.exercise()
    base=g.BASE/"queue-dev"/("stable10-"+uuid4().hex[:10])
    base.mkdir()
    print(base,flush=True)
    initial=g.Claim(0,0,99*10**9,1)
    jobs={str(i):dict(phase="capture",running=dict(pid=i+10,born=i+30)) for i in range(8)}
    jobs["enc"]=dict(phase="encode",running=dict(pid=103,born=123))
    state=dict(batch=g.BATCH,jobs=jobs)
    metrics=dict(time=datetime.fromtimestamp(100,timezone.utc).isoformat(),pid=1,status="运行中",
                 recording=8,ready=4,requested=1,cpu_hold=False,batch=g.BATCH,
                 active=[dict(job=k,stage=r["phase"],pid=r["running"]["pid"]) for k,r in jobs.items()])
    def validate(token=initial,m=metrics,now=101,ram=7.2,s=state,live=lambda pid,born:pid+20==born):
        return stable.fresh(token,8,m,s,now,ram,live)
    assert validate()
    assert not validate(now=106)
    assert not validate(token=g.Claim(0,0,100*10**9,1))
    assert not validate(m=dict(metrics,requested=7))
    assert not validate(m=dict(metrics,ready=0))
    assert not validate(m=dict(metrics,cpu_hold=True))
    assert not validate(m=dict(metrics,recording=7))
    assert not validate(live=lambda pid,born:pid!=16)
    assert not validate(s=dict(state,jobs=dict(jobs,**{"1":dict(phase="capture",running=dict(pid=11,born=50))})))
    assert not validate(ram=6.3)
    assert not validate(s=dict(state,jobs={}))
    no=Policy()
    for t in range(0,75,3):
        assert no.next(t,1,8,7.2,40,False,True)==1
    assert no.next(75,1,8,7.2,40,True,True)==8
    # Exercise the real single-byte write guard with synthetic state and process probes.
    stable.install()
    g.check_version()
    g.PROD=base
    g.HOME=base/"home"
    p=base/"LANES"
    p.write_bytes(b"1")
    token=g.claim(p)
    g.disks=lambda:(50,50)
    g.psutil=SimpleNamespace(virtual_memory=lambda:SimpleNamespace(available=8*g.G))
    stable.alive=lambda pid,born:pid+20==born
    stable.time=SimpleNamespace(time=lambda:token.mtime/1e9+2)
    (base/"state.json").write_text(json.dumps(state))
    (base/"status.json").write_text(json.dumps(dict(pid=1,status="运行中")))
    (base/"throughput.json").write_text(json.dumps(metrics))
    assert g.change(p,token,8,lambda:None)==token and p.read_bytes()==b"1"
    metrics.update(time=datetime.fromtimestamp(token.mtime/1e9+1).astimezone().isoformat())
    (base/"throughput.json").write_text(json.dumps(metrics))
    assert g.change(p,token,8,lambda:None).value==8 and p.read_bytes()==b"8"
    (base/"result.json").write_text(json.dumps(dict(real=real,stale_held=True,fresh_restored=True,
        not_ready_held=True,dead_or_reused_pid_held=True,capture_only=True,production_writes=0),indent=2))
    print("PASS")

if __name__=="__main__":
    main()
