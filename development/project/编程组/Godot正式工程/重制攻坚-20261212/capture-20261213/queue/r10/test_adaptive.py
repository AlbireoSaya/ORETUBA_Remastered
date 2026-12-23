"""Replay actual r09 decisions and real occupancy. Never invoke the governor."""
from datetime import datetime
import json
from pathlib import Path
from uuid import uuid4
import adaptive
from adaptive import Policy,previous as r09


def stamp(row):
    return datetime.fromisoformat(row["time"]).timestamp()


def replay():
    raw=r09.records(r09.HOME/"ed5b4aeb9ffe4a97947507179c3c3d3d.jsonl")
    events=[e for e in raw if e["event"]=="lanes" and
            "2026-12-13T21:55:39"<=e["time"]<"2026-12-13T22:00:14"]
    readings=[m for m in r09.records(r09.PROD/"throughput.jsonl")
              if m["pid"]==31632 and "2026-12-13T21:55:20"<=m["time"]<"2026-12-13T22:02:00"]
    older=r09.Policy()
    newer=Policy()
    old=new=9
    rows=[]
    assert len(events)==7
    for event in events:
        near=min(readings,key=lambda m:abs(stamp(m)-stamp(event)))
        assert abs(stamp(near)-stamp(event))<4 and near["recording"]==8
        args=(near["recording"],event["ram"],event["cpu"],near["ready"]>0,True)
        old=older.next(stamp(event),old,*args)
        new=newer.next(stamp(event),new,*args)
        assert old==event["after"] and new==8
        rows.append(dict(time=event["time"],ram=event["ram"],cpu=event["cpu"],active=8,r09=old,r10=new))
    assert old==1
    # Interpolate the observed heartbeat as held samples at the normal 3 s cadence.
    value=9
    lane=Policy()
    for now in range(int(stamp(readings[0]))+1,int(stamp(readings[-1])),3):
        near=next(e for e in reversed(readings) if stamp(e)<=now)
        value=lane.next(now,value,near["recording"],near["ram_gib"],near["cpu_samples"][-1],
                        near["ready"]>0 and not near["cpu_hold"],True)
        assert value>=8
    assert value==8
    return rows


def exercise():
    trial=Policy()
    limit=8
    for t in range(0,610,3):
        limit=trial.next(t,limit,8,6.4,100,True,True)
        assert limit==(8 if t<15 else 7)
    for t in range(612,630,3):
        limit=trial.next(t,limit,7,6.4,100,True,True)
        assert limit==(7 if t<627 else 6)
    assert trial.next(630,6,7,5.8,90,True,True)==1
    limit=1
    for t in range(633,660,3):
        limit=trial.next(t,limit,7,7.3,82,True,True)
    assert limit==7
    inherited=Policy()
    limit=1
    for t in range(0,18,3):
        limit=inherited.next(t,limit,8,7.2,86,True,True)
    assert limit==8
    low=Policy()
    limit=1
    for t in range(0,18,3):
        limit=low.next(t,limit,1,14,40,True,True)
    assert limit==4
    assert low.next(18,4,2,7,45,True,True)==2
    level=4
    grown=Policy()
    for t in range(0,279,3):
        level=grown.next(t,level,level,11,40,True,True)
    assert level==7
    high=Policy()
    level=8
    for t in range(0,306,3):
        level=high.next(t,level,8,12,98,True,True)
        assert level==(8 if t<90 else 7)
    assert high.next(309,level,8,11,10,True,False)==1
    assert Policy().next(0,9,8,8.0,70,True,True)==8


if __name__=="__main__":
    rows=replay()
    exercise()
    adaptive.install()
    r09.check_version()
    assert r09.Policy is Policy and r09.COMMAND==r09.INITIAL[:-2]
    folder=r09.BASE/"queue-dev"/("adaptive10-"+uuid4().hex[:10])
    folder.mkdir()
    (folder/"result.json").write_text(json.dumps(dict(replayed=rows,steady_3s_min=8,
        normal_drop_held=True,emergency_then_recover=True,quick_baseline=True,
        single_governor_lock=str(r09.HOME/"governor.lock"),production_writes=0,spawns=0),indent=2),encoding="utf8")
    print(folder,"PASS")

