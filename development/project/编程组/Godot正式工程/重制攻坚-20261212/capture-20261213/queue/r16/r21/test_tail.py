"""Isolated resource and dispatch replay. No actual subprocess, media or production writes."""
from pathlib import Path
from uuid import uuid4
from unittest.mock import patch,Mock
from contextlib import ExitStack
from copy import deepcopy
import sys,unittest
import manage
manage.install(0,0,True,[])
import tail as t
from tail import x
from local_fifth import f as z
t.install()
from fifth import run,e,c,G,M
from reserve import MODULES
import media_path
sys.path.insert(0,str(run.J/"routes"))
import cleared
CAT=cleared.read(cleared.HERE/"catalog.json")
JOBS=cleared.reduce_jobs(cleared.make_jobs(CAT),CAT)
DEV=run.BASE/"queue-dev"/("tail-"+uuid4().hex[:10])
DEV.mkdir()
K=t.ALT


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
        q=t.Tail(root=root,out=root/"out",spill=root/"e",lanes=2)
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



    def setup_tail(self):
        from rename import open_view
        q=self.case(K)
        src=run.PROD/"inputs"/(t.SOURCE+".json")
        self.assertEqual(run.digest(src),t.SOURCE)
        job=run.read(src)
        live=open_view()
        live.input_for_hold=lambda r:c.t.document(live.root/"inputs"/(r["sha"]+".json"),r["sha"])
        fn=c.template
        fn(live,t.SAMPLE,job)
        self.stack.enter_context(patch.object(c,"template",lambda q,key,job:fn(live if key==t.SAMPLE else q,key,job)))
        (q.root/"inputs"/src.name).write_bytes(src.read_bytes())
        take=q.root/"takes"/t.TAKE
        fixture(take/"assignment.json",job)
        master=take/"record.ogv"
        master.write_bytes(b"test")
        n=60*910
        term=dict(completed_lines={t.SCENE:251},last_completed_by_scene={t.SCENE:"line-781"},captured_lines=251,
                  checkpoint_written=True,scenes=[t.SCENE.split(":")],fps=60,code=0,all_ages=True,
                  start_frame=400,end_frame_exclusive=n-12,closed_frame=n-1,frame=n-1)
        ts=fixture(take/"terminal.json",term)
        file=take/"roaming"/"test"
        seed=fixture(file,{"seed":True})
        rec=dict(terminal_sha256=ts,terminal=term,job_id=t.SAMPLE,frames_per_second=60,closed=True,managed=True,
                 status="recorded_review_pending",capture_volume="X",capture_path=str(master),capture_bytes=4,
                 checkpoint_files=[dict(path=str(file),sha256=seed)],
                 media=dict(video=dict(time_base="1/60",duration_ts=n),audio=dict(time_base="1/48000",duration_ts=800*n)))
        sha=fixture(take/"receipt.json",rec)
        for key in z.WINDOW:
            if key not in (K,t.LAST) and key not in q.rows:
                q.rows[key]=dict(phase="seed",recorded=True)
        q.rows[t.SAMPLE]=dict(phase="review",take=t.TAKE,clock_worker=z.media.codec.WORKER,x_encoder=x.XCODE,
                  owner=c.t.BATCH,recorded=True,episode_origin=z.TAG,episode_spill=z.TAG,sha=t.SOURCE,
                  capture_path=str(master),capture_volume="X",volume="X",receipt_sha256=sha,
                  x_reserved=2*(G+1138*1_200_000)+x.META)
        return q

    def test_exact(self):
        manage.guard.check_version()
        self.assertEqual(manage.guard.COMMAND[5:],z.ARGS)
        q=self.setup_tail()
        r=q.rows[K]
        self.assertEqual(q.ready,{K})
        prior=z.z.scratch(q,K,r)
        self.assertEqual(6*G+r["cap"]+x.CAP_META+prior,20249263680)
        cost=t.capture_scratch(q,K,r)
        self.assertEqual(cost,2*(G+1198*1_200_000)+x.META)
        self.x=6*G+r["cap"]+x.CAP_META+cost-1
        q.issue()
        self.assertFalse(q.active,q.hold)
        self.x+=1
        q.issue()
        self.assertEqual(set(q.active),{K},q.hold)
        self.assertEqual(q.rows[K]["cap"],5367000000)
        self.assertEqual(q.rows[K]["capture_volume"],"X")
        self.assertEqual(self.child.call_count,1)
        self.assertEqual(q.available()["X"],self.x-5367000000-x.CAP_META)
        print("sample=910s threshold",self.x)

    def test_refuse(self):
        q=self.setup_tail()
        r=q.rows[K]
        prior=z.z.scratch(q,K,r)
        for edit in (dict(phase="failed"),dict(take="different"),dict(recorded=False),
                     dict(sha="c"*64),dict(volume="E"),dict(receipt_sha256="c"*64),
                     dict(x_reserved=1),dict(review_error="error"),dict(running=True)):
            with patch.dict(q.rows[t.SAMPLE],edit):
                self.assertEqual(t.capture_scratch(q,K,r),prior)
        with patch.dict(q.rows["common-075"],phase="capture"):
            self.assertEqual(t.capture_scratch(q,K,r),prior)
        with patch.dict(q.active,{"common-075":Mock()}):
            self.assertEqual(t.capture_scratch(q,K,r),prior)
        with patch.dict(r,attempts={"capture":1}):
            self.assertEqual(t.capture_scratch(q,K,r),prior)
        self.x=18*G
        (q.root/"DRAIN").touch()
        q.issue()
        self.child.assert_not_called()

    def test_window(self):
        q=self.case(t.LAST)
        self.assertTrue(q.permitted(t.LAST))
        self.assertFalse(q.permitted("common-075"))
        r=q.rows[t.LAST]
        self.assertEqual(t.capture_scratch(q,t.LAST,r),z.z.scratch(q,t.LAST,r))
        self.assertEqual(x.Local.valid_result,t.Tail.valid_result)
        self.assertEqual(x.Local.available,t.Tail.available)
        self.assertEqual(x.Local.issue,t.Tail.issue)
        q.issue()
        self.assertIn(t.LAST,q.active,q.hold)


if __name__=="__main__":
    print(DEV,flush=True)
    unittest.main(verbosity=2)
