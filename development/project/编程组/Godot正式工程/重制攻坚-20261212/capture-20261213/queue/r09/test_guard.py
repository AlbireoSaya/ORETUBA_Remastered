"""No controller launch. Private byte, lock and cooldown tests with an inert spawn stub."""
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4
import json
import msvcrt
import os
import sys

import guard as g


def refused(fn):
    try:
        fn()
    except (g.Hold,OSError):
        return
    raise AssertionError("Unsafe action accepted")


def main():
    base=g.BASE/"queue-dev"/("adaptive-"+uuid4().hex[:10])
    base.mkdir()
    print(base,flush=True)
    g.HOME=base/"adaptive"
    g.PROD=base/"production"
    g.HOME.mkdir()
    g.PROD.mkdir()
    p=g.PROD/"LANES"
    p.write_bytes(b"7")
    first=g.claim(p)
    second=g.change(p,first,9,lambda:None)
    assert second.value==9 and g.claim(p)==second
    refused(lambda:g.change(p,first,6,lambda:None))
    os.utime(p,ns=(second.mtime,second.mtime+1000000))
    refused(lambda:g.change(p,second,4,lambda:None))
    refused(lambda:g.Governor(7))
    control=g.Governor(9)
    assert p.read_bytes()==b"9"
    def simulate(ram,cpu,value=7,until=366):
        policy=g.Policy()
        steps=[]
        for t in range(0,until,3):
            new=policy.next(t,value,value,ram(t),cpu(t),True,True)
            if new!=value:
                steps.append((t,new))
            value=new
        return steps
    assert simulate(lambda t:11,lambda t:100 if 162<=t<=180 else 44)==[(180,8),(360,9)]
    assert simulate(lambda t:11,lambda t:100,9,270)==[(90,8),(180,7)]
    assert simulate(lambda t:5.9,lambda t:18,9,21)==[(0,1)]
    assert not simulate(lambda t:8.4,lambda t:10)
    assert not simulate(lambda t:11,lambda t:10,9)
    assert g.Policy().next(0,7,7,14,23,False,False)==1
    calm=g.Stable()
    assert not calm.ready(0,11,20)
    assert not calm.ready(181,11,20)
    lock=g.PROD/"controller.lock"
    lock.touch()
    with lock.open("r+b") as stream:
        msvcrt.locking(stream.fileno(),msvcrt.LK_NBLCK,1)
        assert g.locked(lock)
    assert not g.locked(lock)
    pid=g.START[0]
    state=dict(batch=g.BATCH,jobs={})
    status=dict(pid=pid,status="资源保护")
    events=[dict(event="controller-start",time="10",pid=pid),dict(event="stop-request",reason="资源保护"),
            dict(event="controller-end",status="资源保护")]
    metrics=[dict(status="资源保护",time="11",pid=pid,batch=g.BATCH,ram_gib=.87,x_gib=50,e_gib=50)]
    def verify(code=2,s=status,q=state,e=events,m=metrics):
        g.confirmed_memory_exit(pid,code,s,q,e,m)
    verify()
    refused(lambda:verify(3))
    refused(lambda:verify(s=dict(status,pid=123)))
    refused(lambda:verify(s=dict(status,status="STOP")))
    refused(lambda:verify(e=events[:-1]+[dict(event="controller-end",status="DRAIN")]))
    refused(lambda:verify(m=[dict(metrics[0],ram_gib=2)]))
    refused(lambda:verify(m=[dict(metrics[0],x_gib=4)]))
    refused(lambda:verify(q=dict(state,jobs={"x":dict(phase="failed")})))
    refused(lambda:verify(q=dict(state,batch="different")))
    refused(lambda:verify(e=events[:1]+[dict(event="controller-error")]+events[1:]))
    refused(lambda:verify(e=events[:1]+[dict(event="drain-requested")]+events[1:]))
    take=g.PROD/"takes"/"common-003-e4d342b8c1"
    old=dict(owner=g.BATCH,take=take.name,recorded=True,error="Local STOP active: "+str(take),
             receipt_sha256="b236adfc8023fb429185e70593b934c7ae746c89d0240016645d47f0ddd87440",phase="encode")
    history=[dict(event="launch-failure",job="common-003",stage="encode",error=old["error"]),
             dict(event="retry",job="common-003",stage="encode")]
    assert g.historical_retry("common-003",old,history)
    assert not g.historical_retry("common-003",old,history[:-1])
    take.mkdir(parents=True)
    (take/"STOP").touch()
    assert not g.historical_retry("common-003",old,history)
    refused(lambda:verify(e=events[:1]+[dict(event="stop-request",reason="timeout")]+events[2:]))
    for name,data in [("events.jsonl",events),("throughput.jsonl",metrics),("state.json",[state]),("status.json",[status])]:
        (g.PROD/name).write_text("\n".join(json.dumps(x) for x in data),encoding="utf8")
    clock=[0]
    calls=[]
    def sleep(n):
        clock[0]+=n
    g.time=SimpleNamespace(sleep=sleep,monotonic=lambda:clock[0],time_ns=lambda:os.stat(base).st_mtime_ns+8000000)
    g.seat_free=lambda:True
    g.unique=lambda:None
    g.check_version=lambda:None
    g.disks=lambda:(50,60)
    g.psutil=SimpleNamespace(virtual_memory=lambda:SimpleNamespace(available=11*g.G),
        cpu_percent=lambda *_:40,Process=lambda _:SimpleNamespace(create_time=lambda:1000))
    @contextmanager
    def observe(*args):
        yield lambda:0
    g.observe=observe
    def stub(command,**kwargs):
        calls.append(list(command))
        return SimpleNamespace(pid=111)
    g.subprocess=SimpleNamespace(Popen=stub,CREATE_NO_WINDOW=1,DEVNULL=0)
    g.disks=lambda:(20,60)
    refused(lambda:control.recover(2))
    g.disks=lambda:(50,60)
    g.seat_free=lambda:False
    refused(lambda:control.recover(2))
    g.seat_free=lambda:True
    g.psutil.virtual_memory=lambda:SimpleNamespace(available=7*g.G)
    refused(lambda:control.recover(2))
    assert not calls and clock[0]>=900
    g.psutil.virtual_memory=lambda:SimpleNamespace(available=11*g.G)
    start=clock[0]
    refused(lambda:control.recover(2)) # Fake child exits instantly, no second automatic attempt.
    assert calls==[g.INITIAL[:-2]] and "--retry" not in calls[0] and clock[0]-start>=180
    assert g.claim(p).value==1 and control.once.exists()
    refused(lambda:control.recover(2))
    assert len(calls)==1
    for name in ("DRAIN","STOP"):
        g.PROD=base/name
        g.PROD.mkdir()
        (g.PROD/name).touch()
        refused(g.check_markers)
    result=dict(controls=[7,9,1],stale_same_value_rejected=True,rolling_cpu=True,short_spike=True,
                cooldown=True,pressured_900s_no_launch=True,synthetic_spawns=len(calls),real_spawns=0,
                no_retry=True,no_stop_drain_bypass=True,low_disk_block=True,single_restart=True)
    (base/"result.json").write_text(json.dumps(result,indent=2),encoding="utf8")
    print("PASS")

if __name__=="__main__":
    main()
