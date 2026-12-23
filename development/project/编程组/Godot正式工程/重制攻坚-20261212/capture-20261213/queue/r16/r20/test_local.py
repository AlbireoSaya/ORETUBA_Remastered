"""Isolated resource and dispatch replay. No actual subprocess, media or production writes."""
from pathlib import Path
from uuid import uuid4
from unittest.mock import patch,Mock
from contextlib import ExitStack
from copy import deepcopy
import sys,unittest
import manage
manage.install(0,0,True,[])
import local_fifth as x
from local_fifth import f as z
x.install()
from fifth import run,e,c,G,M
from reserve import MODULES
import media_path
sys.path.insert(0,str(run.J/"routes"))
import cleared
CAT=cleared.read(cleared.HERE/"catalog.json")
JOBS=cleared.reduce_jobs(cleared.make_jobs(CAT),CAT)
DEV=run.BASE/"queue-dev"/("local-fifth-"+uuid4().hex[:10])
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
        self.x=26*G
        self.space=11*G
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
        q=x.Local(root=root,out=root/"out",spill=root/"e",lanes=2)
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
        rs=fixture(q.root/"takes"/name/"receipt.json",dict(capture_volume="E",capture_path=str(master),capture_bytes=4,job_id=K))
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
        self.assertTrue(manage.guard.room_ok((16,9)))
        for k in z.WINDOW:
            self.assertEqual(c.digest(JOBS[k]),z.TEMPLATES[k]["sha"])
            if JOBS[k]["predecessor"] in z.PARENTS:continue
            q=self.case(k)
            for outside in ["common-058","common-059","common-076","repair-common-024","common-surge-059-060"]:
                self.assertFalse(q.permitted(outside))
            q.issue()
            self.assertEqual(set(q.active),{k},(k,q.hold,q.rows[k].get("error")))
            self.assertEqual(self.child.call_args.kwargs["volume"],"X")
            self.assertEqual(z.record.X_FLOOR,7*G)
        self.assertEqual(self.child.call_count,27)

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

    def test_old_publish(self):
        q=self.coded()
        r=q.rows[K]
        sha=fixture(q.take(r)/"encode.json",{})
        r.update(phase="publish",episode_spill=e.TAG,e_spill=z.media.SHA,encode_sha256=sha,size=G)
        q.issue()
        self.assertIn(K,q.active,q.hold)
        self.assertEqual(q.rows[K]["volume"],"E")
        self.assertEqual(self.child.call_args.args[0][0],z.HERE/"publisher/deliver.py")



    def test_limits(self):
        for k in [K,"common-061-seed-201","common-073"]:
            for delta in (-1,0):
                q=self.case(k)
                r=q.rows[k]
                self.x=max(12*G,6*G+r["cap"]+x.CAP_META+z.z.scratch(q,k,r))+delta
                q.issue()
                self.assertEqual(k in q.active,delta==0,(k,q.hold))
        for delta in (-1,0):
            self.x=10*G+x.META+delta
            q=self.coded()
            q.issue()
            self.assertEqual(K in q.active,delta==0,q.hold)
        self.x=26*G
        self.space=5*G-1
        q=self.case(K)
        q.issue()
        self.assertFalse(q.active)

    def test_codec_overlap(self):
        for volume in ("X","E"):
            q=self.coded()
            r=q.rows[K]
            take=q.take(r)
            if volume=="X":
                master=take/"record.ogv"
                master.write_bytes(b"fake")
                r.update(capture_volume="X",capture_path=str(master))
                r["receipt_sha256"]=fixture(take/"receipt.json",dict(capture_volume="X",capture_path=str(master),capture_bytes=4,job_id=K))
            q.issue()
            self.assertIn(K,q.active,q.hold)
            self.assertEqual(self.child.call_args.args[0],[x.checks.GPU,take])
            self.assertEqual(x.XCODE,r["x_encoder"])
            self.assertNotIn("e_spill",r)
            self.add(q,"common-062-seed-202")
            self.add(q,"common-065")
            q.issue()
            q.last_launch=0
            q.issue()
            self.assertEqual(len(q.active),3,q.hold)
            room=q.available()
            self.assertEqual(room["E"],self.space)
            self.assertEqual(room["X"],self.x-4*G-x.META-sum(q.rows[k]["cap"]+x.CAP_META for k in q.active if k!=K))
            self.assertTrue(all(q.rows[k]["capture_volume"]=="X" for k in q.active if k!=K))

    def test_x_failure(self):
        k="common-062"
        q=self.case(k)
        r=q.rows[K]
        r.update(phase="failed",failed_stage="encode",episode_spill=z.TAG,encoding_started=True,
                 x_encoder=x.XCODE,error="warning",attempts=dict(encode=1,capture=1))
        job=q.input_for_hold(q.rows[k])
        c.template(q,k,job)
        for change in [dict(recorded=False),dict(x_encoder="changed"),dict(e_spill=z.media.SHA),dict(attempts={"encode":2})]:
            with patch.dict(r,change),self.assertRaises(RuntimeError):
                c.template(q,k,job)
        q.issue()
        self.assertEqual(set(q.active),{k})

    def test_r04_seal(self):
        q=self.coded()
        r=q.rows[K]
        take=q.take(r)
        clip=take/"segments"/K/"clip.mp4"
        clip.parent.mkdir(parents=True)
        clip.write_bytes(b"test clip")
        h=run.digest(clip)
        master=Path(r["capture_path"])
        msha=run.digest(master)
        pck=x.checks.PCK
        seg=dict(id=K,kind="story",start_frame=0,end_frame_exclusive=60)
        prod=fixture(take/"production.json",dict(master=str(master),capture_sha256=msha,closed=True,
                     release_pck_sha256=pck,segments=[seg]))
        qa=fixture(clip.parent/"qa.json",dict(qualified=True,clip_sha256=h,master_sha256=msha,
                   amf_script_sha256=x.XCODE,mix=dict(qualified=True),picture=dict(qualified=True)))
        part=dict(path=clip.relative_to(take).as_posix(),sha256=h,bytes=clip.stat().st_size,frames=60,
                  qa_sha256=qa,video_avg_bps=4_000_000,audio_avg_bps=192000,audio_samples=48000)
        common=dict(ok=True,script_sha256=x.XCODE,production_sha256=prod,master_sha256=msha,pck=pck)
        fixture(clip.parent/"encode.json",dict(common,**part,segment=seg,start=0,end=60,
                encoder="h264_amf",passes=1,video_target_bps=4_000_000,audio_target_bps=192000,
                fps=60,geometry=[1920,1080,320,60,1280,960]))
        sha=fixture(take/"encode.json",dict(common,capture_path=str(master),segments=[part|seg],failures=[]))
        r.update(episode_spill=z.TAG,x_encoder=x.XCODE,encoding_started=True)
        x.sealed(q,K,r)
        r.update(phase="publish",size=part["bytes"],encode_sha256=sha)
        q.issue()
        self.assertIn(K,q.active,q.hold)
        self.assertEqual(r["volume"],"X")
        self.assertEqual(self.child.call_args.args[0][0],e.gpu.named_queue.HERE/"deliver.py")
        clip.write_bytes(b"bad clip")
        with self.assertRaises((RuntimeError,ValueError)):
            x.sealed(q,K,r)

from rename import open_view
from collections import ChainMap
from copy import copy
import json,time,shutil
class Snapshot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.live=live=open_view()
        live.input_for_hold=lambda r:c.t.document(live.root/"inputs"/(r["sha"]+".json"),r["sha"])
        # Replay a prefix of the actual new batch. Exclude later r18 captures
        # in memory only. Never alter a real claim or simulate it as available.
        prior=deepcopy(live.state)
        cls.prior=prior
        live.state=deepcopy(prior)
        live.rows=live.state["jobs"]={k:r for k,r in live.state["jobs"].items()
                       if k not in z.WINDOW or k=="common-059-seed-199"}
        assert live.rows["common-059-seed-199"]["recorded"] is True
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
        q=self.q=x.Local(root=root,out=root/"out",spill=root/"e",lanes=2)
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
        self.x=26*G
        self.ram=9*G
        self.space=11*G
        for module in MODULES:
            stack.enter_context(patch.object(module,"free",side_effect=lambda p:self.x if p.anchor=="X:\\" else self.space))
        stack.enter_context(patch.object(run.psutil,"virtual_memory",side_effect=lambda:Mock(available=self.ram)))
        self.child=stack.enter_context(patch.object(run,"Child",return_value=Mock(start=time.monotonic(),process=Mock(pid=0),born=0,stopping=None)))



    def test_handoff(self):
        q,view=self.q,self.view
        def redirect(obj,name):
            fn=getattr(obj,name)
            self.stack.enter_context(patch.object(obj,name,lambda _,*args:fn(view,*args)))
        for obj,name in ((e.s,"original"),(e.p,"original"),(e.s,"verify_clock"),(e.s,"derive"),(c,"parent"),(c,"prior")):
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
        self.assertEqual(q.ready,{"common-060","common-060-seed-200"})
        self.assertEqual(q.rows["common-059-seed-199"],before["jobs"]["common-059-seed-199"])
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
            self.assertEqual(q.rows[k]["capture_volume"],"X")
            self.assertEqual(q.rows[k]["clock_worker"],z.media.codec.WORKER)

    def test_live_rejected(self):
        q=self.q
        q.state=deepcopy(self.prior)
        q.rows=ChainMap(q.state["jobs"],q.state["r16_repairs"])
        if not any(r.get("running") for r in q.rows.values()):
            q.rows["common-059-seed-199"]["running"]=dict(pid=-1)
        with self.assertRaisesRegex(RuntimeError,"drained handoff"):
            q.recover([])
        self.child.assert_not_called()


if __name__=="__main__":
    print(DEV,flush=True)
    unittest.main(verbosity=2)

