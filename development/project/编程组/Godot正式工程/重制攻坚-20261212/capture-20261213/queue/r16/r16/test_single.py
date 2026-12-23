"""Isolated resource and dispatch replay. No actual subprocess, media or production writes."""
from pathlib import Path
from uuid import uuid4
from unittest.mock import patch,Mock
from contextlib import ExitStack
from copy import deepcopy
import sys,unittest
import manage
manage.install(0,0,True,[])
import single as z
z.install()
from single import run,e,c,G,M
from reserve import MODULES
import media_path
sys.path.insert(0,str(run.J/"routes"))
import cleared
CAT=cleared.read(cleared.HERE/"catalog.json")
JOBS=cleared.reduce_jobs(cleared.make_jobs(CAT),CAT)
DEV=run.BASE/"queue-dev"/("one-e-"+uuid4().hex[:10])
DEV.mkdir()
K="common-052"


def fixture(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    run.save(path,data)
    return run.digest(path)


class Tests(unittest.TestCase):
    def setUp(self):
        self.stack=ExitStack()
        self.addCleanup(self.stack.close)
        self.x=6*G+M
        self.space=12*G
        for module in MODULES:
            self.stack.enter_context(patch.object(module,"free",side_effect=lambda p:self.x if p.anchor=="X:\\" else self.space))
        self.stack.enter_context(patch.object(run.psutil,"virtual_memory",return_value=Mock(available=10*G)))
        self.child=self.stack.enter_context(patch.object(run,"Child",return_value=Mock(start=0,born=0,process=Mock(pid=0))))
        self.stack.enter_context(patch.object(c.s.v,"ordinary",side_effect=lambda q,r:c.t.document(q.take(r)/"receipt.json",r["receipt_sha256"])))
        self.stack.enter_context(patch.object(e.p,"verify_clock",return_value={}))
        self.stack.enter_context(patch.object(e.media.codec,"preflight",return_value=K))
        self.stack.enter_context(patch.object(e.media.codec,"E",DEV/"临时编码"))
        self.stack.enter_context(patch.object(media_path,"SPILL",DEV/"临时母带"))

    def case(self,k):
        root=DEV/uuid4().hex[:10]
        root.mkdir()
        (root/"LANES").write_text("1")
        q=z.Single(root=root,out=root/"out",spill=root/"e",lanes=1)
        self.addCleanup(q.cleanup.shutdown)
        q.normal=True
        q.state["batch"]=c.t.BATCH
        q.encoder="gpu"
        q.gpu_slots=2
        q.spill=run.SPILL
        q.ready={k}
        q.pending_plan=False
        job=deepcopy(JOBS[k])
        pk=job["predecessor"]
        name=pk+"-0123456789"
        take=root/"takes"/name
        src=deepcopy(JOBS[pk])
        sha=fixture(take/"assignment.json",src)
        run.save(root/"inputs"/(sha+".json"),src)
        seed=take/"roaming"/"save"
        proof=fixture(seed,{"test":True})
        files=[dict(path=str(seed),relative="save",sha256=proof)]
        term=dict(checkpoint_written=True,code=0,all_ages=True,
                  end_reference=dict(source=job["capture_start"][0],scene=job["capture_start"][1],step="test"))
        ts=fixture(take/"terminal.json",term)
        rec=fixture(take/"receipt.json",dict(terminal=term,terminal_sha256=ts,managed=True,closed=True,job_id=pk,
                                             status="recorded_review_pending",checkpoint_files=files))
        q.rows[pk]=dict(phase="seed",take=name,sha=sha,owner=c.t.BATCH,recorded=True,episode_origin=e.TAG,
                        clock_worker=e.media.codec.WORKER,receipt_sha256=rec,depends=[],attempts={"capture":1})
        job["entry"]["seed_files"]=files
        job["expected_first_steps"]={":".join(job["capture_start"]):"test"}
        path=root/"source.json"
        run.save(path,job)
        q.register(path,job)
        return q

    def coded(self):
        q=self.case(K)
        r=q.rows[K]
        name=K+"-"+uuid4().hex[:10]
        master=media_path.SPILL/name/"record.ogv"
        master.parent.mkdir(parents=True)
        master.write_bytes(b"fake")
        rs=fixture(q.root/"takes"/name/"receipt.json",dict(capture_volume="E",capture_path=str(master)))
        r.update(phase="encode",take=name,owner=c.t.BATCH,recorded=True,receipt_sha256=rs,capture_volume="E",
                 capture_path=str(master),clock_worker=e.media.codec.WORKER,attempts={"capture":1})
        self.stack.enter_context(patch.object(e.gpu,"scratch",return_value=2*G))
        return q

    def test_full_scope(self):
        manage.guard.check_version()
        self.assertEqual(manage.guard.COMMAND[5:],z.ARGS)
        policy=manage.guard.Policy()
        for i in range(180):
            self.assertEqual(policy.next(3*i,1,0,14,10,True,True),1)
        for k in z.WINDOW:
            q=self.case(k)
            self.assertFalse(q.permitted("common-048") or q.permitted("common-060") or q.permitted("repair-common-024"))
            q.issue()
            self.assertEqual(set(q.active),{k},(k,q.hold,q.rows[k].get("error")))
            self.assertEqual(self.child.call_args.kwargs["volume"],"E")
            self.assertEqual(z.record.X_FLOOR,7*G)
            calls=self.child.call_count
            q.issue()
            self.assertEqual(calls,self.child.call_count)
        self.assertEqual(self.child.call_count,11)

    def test_capture_boundaries(self):
        for k in ("common-049",K):
            for x,space,ok in [(6*G+M-1,12*G,False),(7*G,12*G-1,False),(7*G,12*G,True),
                               (8*G,12*G,True),(16*G,12*G,True),(16*G,12*G-1,False)]:
                q=self.case(k)
                self.x,self.space=x,space
                q.issue()
                self.assertEqual(k in q.active,ok,(k,x,space,q.hold))
                if ok:self.assertEqual(q.rows[k]["capture_volume"],"E")

    def test_held(self):
        for mode in ("foreign","busy","two","stop","drain","stale","x","changed"):
            q=self.case(K)
            if mode=="foreign":q.foreign={"id":{}}
            if mode=="busy":q.active["another"]=Mock()
            if mode=="two":q.lanes=2
            if mode=="stop":(q.root/"STOP").touch()
            if mode=="drain":(q.root/"DRAIN").touch()
            if mode=="stale":(q.root/"LANES").write_text("2")
            if mode=="x":q.spill=q.root
            if mode=="changed":q.rows[K]["cap"]+=1
            q.issue()
            self.assertNotIn(K,q.active,mode)
        self.child.assert_not_called()

    def test_encoder(self):
        meta=e.gpu.X_META
        for x,space,ok in [(6*G+meta-1,10*G,False),(6*G+meta,10*G-1,False),(6*G+meta,10*G,True)]:
            self.x,self.space=x,space
            q=self.coded()
            q.issue()
            self.assertEqual(K in q.active,ok,q.hold)
            if ok:self.assertEqual(self.child.call_args.args[0], [e.media.R05,q.take(q.rows[K]),"--spill"])
        self.assertEqual(self.child.call_count,1)
        for flag in ("capture_volume","volume"):
            q=self.coded()
            q.rows[K][flag]="X"
            q.issue()
            self.assertFalse(q.active)
        self.assertEqual(self.child.call_count,1)

    def test_publish(self):
        self.x=6*G+e.gpu.X_META
        self.space=8*G
        q=self.coded()
        r=q.rows[K]
        sha=fixture(q.take(r)/"encode.json",{})
        r.update(phase="publish",episode_spill=e.TAG,e_spill=e.media.SHA,encode_sha256=sha,size=G)
        q.issue()
        self.assertIn(K,q.active,q.hold)
        self.assertEqual(q.rows[K]["volume"],"E")
        self.assertEqual(self.child.call_args.args[0][0],e.HERE/"publisher/deliver.py")


if __name__=="__main__":
    print(DEV,flush=True)
    unittest.main(verbosity=2)
