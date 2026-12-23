"""Read only original assignments and proofs. Apply synthetic disk and CPU measurements in queue-dev."""
import sys,shutil
from unittest.mock import patch,Mock
from contextlib import ExitStack
from pathlib import Path
from copy import deepcopy
from uuid import uuid4
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"r14"))
import continuation as c
from continuation import e,run
from rename import open_view
from reserve import MODULES
G=run.G
A="common-041"
B="common-042"
DEV=run.BASE/"queue-dev"/("e-probe-"+uuid4().hex[:10])


def build(test,x,space,stage="solo",kind=c.Continuation):
    root=DEV/test
    root.mkdir(parents=True)
    live=open_view()
    live.input_for_hold=lambda r:c.t.document(live.root/"inputs"/(r["sha"]+".json"),r["sha"])
    q=kind(root=root,out=root/"out",spill=root/"sim",lanes=1)
    q.normal=True
    q.pending_plan=False
    q.state["batch"]=c.t.BATCH
    q.encoder="gpu"
    q.gpu_slots=2
    q.vsync="disable"
    q.spill=run.SPILL
    q.ready={B}
    for k in (A,B):
        row=q.rows[k]=deepcopy(live.rows[k])
        f=live.root/"inputs"/(row["sha"]+".json")
        shutil.copyfile(f,root/"inputs"/f.name)
    row=q.rows[A]
    if stage=="solo":
        row["phase"]="review"
    elif stage=="busy":
        row.update(phase="encode",e_spill=c.media.SHA,e_reserved=2*e.scratch(live,A,live.rows[A]),
                   running={"start":run.now()},encoding_started=True)
        q.active[A]=Mock(start=0)
    elif stage=="pending":
        take=q.take(row)
        take.mkdir()
        shutil.copyfile(live.take(row)/"receipt.json",take/"receipt.json")
    with ExitStack() as stack:
        stack.callback(q.cleanup.shutdown)
        child=stack.enter_context(patch.object(run,"Child",return_value=Mock(start=0,born=0,process=Mock(pid=0))))
        stack.enter_context(patch.object(e,"template",side_effect=lambda _,k,j:c.template(live,k,j)))
        stack.enter_context(patch.object(e.p,"verify_clock",side_effect=lambda _,r:c.s.v.ordinary(live,live.rows[A])))
        stack.enter_context(patch.object(c.media.codec,"preflight",return_value=A))
        stack.enter_context(patch.object(e.gpu,"scratch",return_value=e.scratch(live,A,live.rows[A])))
        for mod in MODULES:
            stack.enter_context(patch.object(mod,"free",side_effect=lambda p:x if p.anchor=="X:\\" else space))
        stack.enter_context(patch.object(run.psutil,"virtual_memory",return_value=Mock(available=11*G)))
        q.issue()
        target=q.rows[B]
        print(test,stage,round(x/G,4),round(space/G,4),list(q.active),target.get("capture_volume"),
              target.get("error"),q.hold,flush=True)
        return q,child


if __name__=="__main__":
    c.install()
    print(DEV,flush=True)
    for i,x in enumerate((7.9,8,8.03,8.0625,8.5,13,19)):
        build(str(i),int(x*G),13*G)
    build("initial",int(8.5*G),13*G,"pending")
    build("busy",int(8.5*G),13*G,"busy")
    build("short",int(8.5*G),12*G-1)
    build("large",19*G,12*G-1)
