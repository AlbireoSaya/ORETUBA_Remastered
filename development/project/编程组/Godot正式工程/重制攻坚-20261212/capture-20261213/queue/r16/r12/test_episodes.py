"""Real route and receipts are read-only. All writes use a new queue-dev directory."""
from copy import deepcopy
from contextlib import ExitStack
from pathlib import Path
import json,shutil,sys,unittest
from unittest.mock import Mock,patch
from uuid import uuid4
import manage
manage.install(0,0,True,["common-024","common-026"])
import episodes as e
e.install()
from episodes import run,media,third,p,G,gpu
from rename import open_view
from reserve import MODULES
sys.path.insert(0,str(run.J/"routes"))
import cleared as routes

DEV=run.BASE/"queue-dev"/("episodes-"+uuid4().hex[:10])
DEV.mkdir()
K="common-017"
R="repair-common-024"


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.live=open_view()
        live=cls.live
        live.plan=third.scope()
        paths=[str(live.take(r)) for r in live.rows.values() if r.get("recorded") and r["phase"]!="rejected" and not r.get("invalidated_by")]
        states={k:routes.read(routes.BASE/k/"state.json") for k in routes.ROOTS}
        idx=routes.build(paths,DEV/"plans",states)
        print(DEV,idx["received"],idx["total"],idx["runtime_errors"],flush=True)
        cls.ready={job["id"]:job for f in idx["jobs"] if (job:=routes.read(DEV/"plans"/f))}
        print("Frontier",list(cls.ready),flush=True)
        for k in e.FIX:
            p.check_source(live,k,live.plan["jobs"][k])

    def setUp(self):
        c=self.c=ExitStack()
        self.addCleanup(c.close)
        root=DEV/self._testMethodName
        root.mkdir()
        q=self.q=e.EpisodeQueue(root=root,out=root/"x",spill=root/"e",lanes=3)
        self.addCleanup(q.cleanup.shutdown)
        q.state["batch"]=e.t.BATCH
        q.encoder="gpu"
        q.gpu_slots=2
        q.spill=run.SPILL
        q.normal=True
        q.selected=e.FIX
        q.selected_keys=set(e.RETAKES)
        q.pending_plan=False
        q.vsync="disable"
        for k in e.FIX:
            row=q.rows[k]=deepcopy(self.live.rows[k])
            f=self.live.root/"inputs"/(row["sha"]+".json")
            shutil.copyfile(f,root/"inputs"/f.name)
        check=p.check_source
        c.enter_context(patch.object(p,"check_source",lambda _,k,it:check(self.live,k,it)))
        q.add_repairs()
        q.ready=set(q.selected_keys)
        self.x=int(7.48*G)
        self.e=int(20.6*G)
        for m in MODULES:
            c.enter_context(patch.object(m,"free",side_effect=lambda p:self.x if p.anchor==q.root.anchor else self.e))
        c.enter_context(patch.object(run.psutil,"virtual_memory",return_value=Mock(available=10*G)))
        self.child=c.enter_context(patch.object(run,"Child",return_value=Mock(process=Mock(pid=0),born=0,start=0)))

    def synthetic_codec(self):
        q=self.q
        for k in e.CLOSED:
            row=q.rows[k]=deepcopy(self.live.rows[k])
            take=q.take(row)
            take.mkdir()
            shutil.copyfile(self.live.take(row)/"receipt.json",take/"receipt.json")
        self.c.enter_context(patch.object(media.codec,"preflight",side_effect=lambda t:t.name.rpartition("-")[0]))
        self.c.enter_context(patch.object(p,"verify_clock",return_value={}))
        self.c.enter_context(patch.object(gpu,"scratch",return_value=3*G))

    def test_restore(self):
        from collections import ChainMap
        from copy import copy
        q=self.q
        state=deepcopy(self.live.state)
        q.state=state
        q.rows=ChainMap(state["jobs"],state["r16_repairs"])
        before=deepcopy(state)
        view=copy(q)
        view.root=self.live.root
        view.folders=self.live.folders
        view.take=self.live.take
        def read_only(obj,name):
            original=getattr(obj,name)
            self.c.enter_context(patch.object(obj,name,lambda _,*a:original(view,*a)))
        for obj,name in ((e.s,"original"),(p,"original"),(e.s,"verify_clock"),(e.s,"derive")):
            read_only(obj,name)
        if e.s.CR in q.rows:
            r=q.rows[e.s.CR]
            f=view.root/"inputs"/(r["sha"]+".json")
            shutil.copyfile(f,q.root/"inputs"/f.name)
        self.c.enter_context(patch.object(q,"input_for_hold",view.input_for_hold))
        self.c.enter_context(patch.object(q,"snapshot"))
        self.c.enter_context(patch.object(e.gpu.named_queue,"bound"))
        q.recover([])
        self.assertEqual(q.state["jobs"],before["jobs"])
        self.assertEqual(set(q.state["r16_repairs"])-set(before["r16_repairs"]),e.RETAKES)
        for k,v in before["r16_repairs"].items():
            self.assertEqual(q.rows[k],v)
        q.index=DEV/"plans/index.json"
        self.c.enter_context(patch.object(q,"take",view.take))
        q.refresh()
        self.assertEqual(q.ready,e.RETAKES|{"common-038"})
        self.assertFalse(q.plan_error)
        self.assertEqual(q.rows["common-038"]["episode_origin"],e.TAG)
        self.assertFalse(self.child.called)

    def test_live(self):
        manage.guard.check_version()
        for k in e.CLOSED:
            r=self.live.rows[k]
            self.assertEqual(media.codec.preflight(self.live.take(r)),k)
            print(k,round(2*e.scratch(self.live,k,r)/G,3),flush=True)
        for k,item in self.live.plan["jobs"].items():
            p.original(self.live,k,item)
        for k,r in (self.live.rows|self.live.state["r16_repairs"]).items():
            if r.get("recorded") and r.get("clock_worker") and k not in self.live.plan["jobs"]:
                third.verify(self.live,r)
        self.assertEqual(set(self.ready)&e.SCOPE,{"common-038"})
        job=self.ready["common-038"]
        e.template(self.live,job["id"],job)
        for bad in [dict(job,delivers=["common-061"]),dict(job,expected_first_steps={}),dict(job,title="bad")]:
            with self.assertRaises(RuntimeError):
                e.template(self.live,job["id"],bad)

    def test_scope(self):
        q=self.q
        other=["common-015","common-016","common-060","common-061","common-169-lead-9","common-033",
               "repair-common-033","repair-common-091","common-surge-044-050","common-024"]
        for k in other:
            self.assertFalse(q.permitted(k))
            with self.assertRaises(RuntimeError):
                q.launch(k,dict(phase="capture"))
            with self.assertRaises(RuntimeError):
                e.binding(q,k,{})
            with self.assertRaises(RuntimeError):
                e.approval(run.PROD,media.base.FOLDER,dict(take=k+"-1234567890"),e.t.BATCH)
        self.assertEqual(set(q.state["r16_repairs"]),e.RETAKES)
        with self.assertRaises(RuntimeError):
            q.recover(["common-033"])
        q.register(None,dict(id="common-061"))
        self.assertNotIn("common-061",q.rows)
        for k in ["common-033","common-surge-044-050","common-169-lead-9","common-003"]:
            q.rows[k]=deepcopy(self.live.rows[k])
        before=deepcopy(q.state["jobs"])
        q.issue()
        self.assertEqual(q.state["jobs"],before)
        self.assertEqual(set(q.active),{R},q.hold)
        self.assertEqual(self.child.call_args.args[0][0],third.clock.worker())
        q.active.clear()
        q.finish(R,3)
        q.last_launch=-1e10
        q.issue()
        self.assertEqual(q.rows[R]["phase"],"failed")
        self.assertEqual(set(q.active),{"repair-common-026"},q.hold)

    def test_order(self):
        self.synthetic_codec()
        q=self.q
        q.issue()
        self.assertEqual(set(q.active),{K},q.hold)
        self.assertEqual(self.child.call_args.args[0],[media.R05,q.take(q.rows[K]),"--spill"])
        q.issue()
        self.assertEqual(set(q.active),{K,R},q.hold)
        q.active.pop(K)
        q.finish(K,1)
        self.assertEqual(q.rows[K]["phase"],"failed")
        q.issue()
        self.assertEqual(set(q.active),{R,"common-036"},q.hold)

    def test_holds(self):
        self.synthetic_codec()
        q=self.q
        self.x=7*G+gpu.X_META-1
        q.issue()
        self.assertFalse(self.child.called)
        self.x+=1
        self.e=12*G-1
        q.issue()
        self.assertFalse(self.child.called)
        self.e+=1
        (q.root/"DRAIN").write_text("test")
        q.issue()
        self.assertFalse(self.child.called)

    def test_publish(self):
        self.synthetic_codec()
        q=self.q
        r=q.rows[K]
        enc=q.take(r)/"encode.json"
        enc.write_text("{}")
        r.update(phase="publish",episode_spill=e.TAG,e_spill=media.SHA,size=G,encode_sha256=run.digest(enc))
        q.issue()
        self.assertEqual(set(q.active),{K},q.hold)
        self.assertEqual(self.child.call_args.args[0],[e.HERE/"publisher/deliver.py",q.take(r),q.folders["E"]/r["take"]])

    def test_release_gates(self):
        q=self.q
        prior=deepcopy(self.live.rows["common-016"])
        prior["phase"]="accepted"
        prior.update(allow_cleanup=True)
        q.rows["common-016"]=prior
        q.rows[K]=dict(prior,episode_spill=e.TAG,depends=["common-016"])
        q.cleanup.submit=Mock()
        q.reviews()
        q.cleanup.submit.assert_not_called()
        self.assertNotIn("release_error",prior)
        for key in (K,R):
            row=dict(take=key+"-0123456789",phase="accepted",allow_cleanup=True,volume="E",owner=e.t.BATCH,
                     episode_spill=e.TAG,e_spill=media.SHA,delivery_sha256="a"*64,review_sha256="b"*64)
            report=dict(take=row["take"],verdict="pass",allow_cleanup=True,reviewer="offline",evidence="fixture",
                        delivery_sha256=row["delivery_sha256"])
            with patch.object(e.t,"document",return_value=report):
                self.assertEqual(e.approval(run.PROD,media.base.FOLDER,row,e.t.BATCH),key)
                for mod in ({"running":True},{"episode_spill":"old"},{"allow_cleanup":False},{"phase":"review"},
                            {"review_error":"bad"},{"delivery_sha256":"changed"},{"external":"elsewhere"}):
                    with self.assertRaises(RuntimeError):
                        e.approval(run.PROD,media.base.FOLDER,row|mod,e.t.BATCH)


if __name__=="__main__":
    unittest.main(verbosity=2)
