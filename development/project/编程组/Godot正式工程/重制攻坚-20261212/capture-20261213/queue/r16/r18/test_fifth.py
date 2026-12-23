"""Isolated resource and dispatch replay. No actual subprocess, media or production writes."""
from pathlib import Path
from uuid import uuid4
from unittest.mock import patch,Mock
from contextlib import ExitStack
from copy import deepcopy
import sys,unittest
import manage
manage.install(0,0,True,[])
import fifth as z
z.install()
from fifth import run,e,c,G,M
from reserve import MODULES
import media_path
sys.path.insert(0,str(run.J/"routes"))
import cleared
CAT=cleared.read(cleared.HERE/"catalog.json")
JOBS=cleared.reduce_jobs(cleared.make_jobs(CAT),CAT)
DEV=run.BASE/"queue-dev"/("fifth-"+uuid4().hex[:10])
DEV.mkdir()
K="common-061"


def fixture(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    run.save(path,data)
    return run.digest(path)


class Tests(unittest.TestCase):
    def setUp(self):
        self.stack=ExitStack()
        self.addCleanup(self.stack.close)
        self.x=7*G
        self.space=18*G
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
        (root/"LANES").write_text("2")
        q=z.Fifth(root=root,out=root/"out",spill=root/"e",lanes=2)
        self.addCleanup(q.cleanup.shutdown)
        q.normal=True
        q.state["batch"]=c.t.BATCH
        q.encoder="gpu"
        q.gpu_slots=2
        q.spill=run.SPILL
        q.ready={k}
        q.pending_plan=False
        self.add(q,k)
        return q

    def add(self,q,k):
        q.ready.add(k)
        root=q.root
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



    def test_all_later(self):
        manage.guard.check_version()
        self.assertEqual(manage.guard.COMMAND[5:],z.ARGS)
        policy=manage.guard.Policy()
        for i in range(180):
            self.assertIn(policy.next(i*3,2,0,12,12,True,True),(1,2))
        self.assertFalse(manage.guard.room_ok((6.3,18)))
        self.assertTrue(manage.guard.room_ok((6.4,18)))
        for k in z.WINDOW:
            self.assertEqual(c.digest(JOBS[k]),z.TEMPLATES[k]["sha"])
            if JOBS[k]["predecessor"] in z.PARENTS:continue
            q=self.case(k)
            for outside in ["common-058","common-059","common-076","repair-common-024","common-surge-059-060"]:
                self.assertFalse(q.permitted(outside))
            q.issue()
            self.assertEqual(set(q.active),{k},(k,q.hold,q.rows[k].get("error")))
            self.assertEqual(self.child.call_args.kwargs["volume"],"E")
            self.assertEqual(z.record.X_FLOOR,7*G)
        self.assertEqual(self.child.call_count,27)

    def test_limits(self):
        for k in [K,"common-061-seed-201"]:
            for x,space,ok in [(6*G+M-1,12*G,False),(6*G+M,12*G,True),(7*G,12*G-1,False),
                               (8*G,12*G,True),(16*G,12*G,True),(16*G,12*G-1,False)]:
                q=self.case(k)
                self.x,self.space=x,space
                q.issue()
                self.assertEqual(k in q.active,ok,(k,x,space,q.hold))
                if ok:self.assertEqual(q.rows[k]["capture_volume"],"E")

    def test_overlap(self):
        for x,space,expected in [(6*G+4*M-1,18*G,1),(6*G+4*M,18*G,2),(7*G,16*G-1,1),(7*G,18*G,2),(7*G,19*G,3)]:
            self.x,self.space=x,space
            q=self.coded()
            q.issue()
            self.assertIn(K,q.active)
            self.assertEqual(self.child.call_args.args[0],[z.media.R05,q.take(q.rows[K]),"--spill"])
            self.add(q,"common-062-seed-202")
            self.add(q,"common-065")
            q.issue()
            q.last_launch=0
            q.issue()
            self.assertEqual(len(q.active),expected,(x,space,q.active,q.hold))
            self.assertEqual(sum(r["phase"]=="encode" for r in q.rows.values() if r.get("running")),1)

    def test_held(self):
        for mode in ("foreign","three","stop","drain","stale","x","changed","failed"):
            q=self.case(K)
            if mode=="foreign":q.foreign={"id":{}}
            if mode=="three":q.lanes=3
            if mode=="stop":(q.root/"STOP").touch()
            if mode=="drain":(q.root/"DRAIN").touch()
            if mode=="stale":(q.root/"LANES").write_text("1")
            if mode=="x":q.spill=q.root
            if mode=="changed":q.rows[K]["cap"]+=1
            if mode=="failed":q.rows[K].update(phase="failed",failed_stage="capture")
            q.issue()
            self.assertNotIn(K,q.active,mode)
        self.child.assert_not_called()

    def test_failed_parent(self):
        K="common-062"
        q=self.case(K)
        pk=JOBS[K]["predecessor"]
        r=q.rows[pk]
        r.update(phase="failed",failed_stage="encode",e_spill=z.media.SHA,episode_spill=z.TAG,encoding_started=True)
        job=q.input_for_hold(q.rows[K])
        c.template(q,K,job)
        for change in [dict(failed_stage="capture"),dict(recorded=False),dict(clock_worker="changed"),
                       dict(e_spill="wrong"),dict(episode_spill=None),dict(seed_blocked=True)]:
            with patch.dict(r,change),self.assertRaises(RuntimeError):c.template(q,K,job)
        q.issue()
        self.assertIn(K,q.active)

    def test_publish(self):
        q=self.coded()
        r=q.rows[K]
        sha=fixture(q.take(r)/"encode.json",{})
        r.update(phase="publish",episode_spill=e.TAG,e_spill=z.media.SHA,encode_sha256=sha,size=G)
        q.issue()
        self.assertIn(K,q.active,q.hold)
        self.assertEqual(q.rows[K]["volume"],"E")
        self.assertEqual(self.child.call_args.args[0][0],z.HERE/"publisher/deliver.py")

from rename import open_view
from collections import ChainMap
from copy import copy
import json,time,shutil
class Snapshot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.live=live=open_view()
        live.input_for_hold=lambda r:c.t.document(live.root/"inputs"/(r["sha"]+".json"),r["sha"])
        run.save(DEV/"source-state.json",live.state)
        paths=[str(live.take(r)) for r in live.rows.values() if r.get("recorded") and r["phase"]!="rejected" and not r.get("invalidated_by")]
        states={k:cleared.read(cleared.BASE/k/"state.json") for k in cleared.ROOTS}
        idx=cleared.build(paths,DEV/"plans",states)
        print("ready",idx["jobs"],idx["runtime_errors"],flush=True)
        assert len(idx["jobs"])==2 and not idx["runtime_errors"]

    def setUp(self):
        stack=self.stack=ExitStack()
        self.addCleanup(stack.close)
        root=DEV/self._testMethodName
        root.mkdir()
        (root/"LANES").write_text("2")
        q=self.q=z.Fifth(root=root,out=root/"out",spill=root/"e",lanes=2)
        self.addCleanup(q.cleanup.shutdown)
        q.state=deepcopy(self.live.state)
        q.rows=ChainMap(q.state["jobs"],q.state["r16_repairs"])
        q.normal=True
        q.selected=()
        q.selected_keys=set()
        q.vsync="disable"
        q.encoder="gpu"
        q.gpu_slots=2
        q.spill=run.SPILL
        self.view=view=copy(q)
        view.root=self.live.root
        view.folders=self.live.folders
        view.take=self.live.take
        for k in [e.s.CR]:
            if k in q.rows:
                file=view.root/"inputs"/(q.rows[k]["sha"]+".json")
                shutil.copyfile(file,q.root/"inputs"/file.name)
        self.x=int(6.45*G)
        self.ram=9*G
        self.space=18*G
        for module in MODULES:
            stack.enter_context(patch.object(module,"free",side_effect=lambda p:self.x if p.anchor=="X:\\" else self.space))
        stack.enter_context(patch.object(run.psutil,"virtual_memory",side_effect=lambda:Mock(available=self.ram)))
        self.child=stack.enter_context(patch.object(run,"Child",return_value=Mock(start=time.monotonic(),process=Mock(pid=0),born=0,stopping=None)))



    def test_handoff(self):
        q,view=self.q,self.view
        for path in (DEV/"plans").glob("*.json"):
            if path.name=="index.json":continue
            job=run.read(path)
            k=job["id"]
            c.template(view,k,job)
            for flag in ("receipt_sha256","take","clock_worker","episode_origin"):
                with patch.dict(q.rows[job["predecessor"]],{flag:"wrong"}),self.assertRaises(RuntimeError):
                    c.template(view,k,job)
            wrong=deepcopy(job)
            wrong["entry"]["seed_files"][0]["sha256"]="b"*64
            with self.assertRaises(RuntimeError):c.template(view,k,wrong)
        def redirect(obj,name):
            fn=getattr(obj,name)
            self.stack.enter_context(patch.object(obj,name,lambda _,*args:fn(view,*args)))
        for obj,name in ((e.s,"original"),(e.p,"original"),(e.s,"verify_clock"),(e.s,"derive"),(c,"parent")):
            redirect(obj,name)
        local_input=q.input_for_hold
        self.stack.enter_context(patch.object(q,"input_for_hold",lambda r:(local_input if r.get("episode_origin")==z.TAG else view.input_for_hold)(r)))
        self.stack.enter_context(patch.object(q,"snapshot"))
        self.stack.enter_context(patch.object(e.gpu.named_queue,"bound",side_effect=FileNotFoundError("archived movie")))
        before=deepcopy(q.state)
        q.recover([])
        self.assertEqual(q.state["r16_repairs"],before["r16_repairs"])
        self.assertEqual(before["jobs"],q.state["jobs"])
        q.index=DEV/"plans/index.json"
        q.refresh()
        self.assertEqual(q.ready,{"common-060","common-059-seed-199"})
        for k in q.ready:
            self.assertEqual(q.rows[k]["episode_origin"],z.TAG)
            self.assertFalse(q.input_for_hold(q.rows[k])["delivers"])
        q.issue()
        self.assertEqual(set(q.active),{"common-060"},q.hold)
        q.last_launch=0
        q.issue()
        self.assertEqual(set(q.active),q.ready,q.hold)
        self.assertEqual(self.child.call_count,2)
        for k in q.active:
            self.assertEqual(q.rows[k]["capture_volume"],"E")
            self.assertEqual(q.rows[k]["clock_worker"],z.media.codec.WORKER)


if __name__=="__main__":
    print(DEV,flush=True)
    unittest.main(verbosity=2)

