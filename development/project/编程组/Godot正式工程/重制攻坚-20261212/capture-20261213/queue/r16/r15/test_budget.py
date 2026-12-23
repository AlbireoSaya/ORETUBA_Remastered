"""No production locks, writes or child processes. Replay the actual closed 041 and ready 042."""
import manage
manage.install(0,0,True,[])
import placement_fix as p
import probe
from probe import A,B,G
p.install()
manage.guard.check_version()
assert manage.guard.COMMAND[5:]==p.c.ARGS
print(probe.DEV,flush=True)
live=probe.open_view()
assert p.c.media.codec.preflight(live.take(live.rows[A]))==A
assert not live.rows[B]["attempts"]
reserve=2*p.e.scratch(live,A,live.rows[A])
assert reserve==5305883648 or 4.94*G<reserve<4.95*G
print("E reserved",reserve,flush=True)
probe.open_view=lambda:live
counter=0


def check(x,space,want,stage="solo"):
    global counter
    counter+=1
    q,child=probe.build(str(counter),x,space,stage,p.ReserveE)
    assert not q.rows[B].get("error") and q.rows[B]["phase"]=="capture",q.rows[B]
    assert not q.rows[B].get("capture_volume") or q.rows[B]["capture_volume"]=="E"
    assert child.call_count==int(want)
    if stage=="pending":
        if want:assert set(q.active)=={A} and child.call_args.args[0]==[p.c.media.R05,q.take(q.rows[A]),"--spill"]
    elif want:
        assert B in q.active and q.rows[B]["capture_volume"]=="E" and q._admitted_e[B]==(q.rows[B],q.rows[B]["take"])
        assert child.call_args.kwargs["volume"]=="E"
        assert q._room is None and not q.low
        now=dict(X=x,E=space)
        q.other_reservations(now)
        assert now["X"]==x-p.M
        if stage=="busy":assert now["E"]==space-reserve
    else:
        assert B not in q.active
    assert not q.permitted("common-040") and not q.permitted("common-060")
    assert not q.permitted("repair-common-024") and q.permitted("common-059")
    return q


for x in (7*G+p.M,8*G-1,8*G,8*G+1,8*G+p.M-1,8*G+p.M,int(8.5*G),13*G,19*G):
    check(x,12*G,True)
check(7*G+p.M-1,13*G,False)
check(19*G,12*G-1,False)
check(int(8.5*G),13*G,True,"pending")
check(7*G+p.e.gpu.X_META-1,13*G,False,"pending")
check(7*G+p.e.gpu.X_META,6*G+reserve-1,False,"pending")
check(7*G+p.e.gpu.X_META,6*G+reserve,True,"pending")
check(8*G,12*G+reserve-1,False,"busy")
check(8*G,12*G+reserve,True,"busy")
print("passed",counter,flush=True)
