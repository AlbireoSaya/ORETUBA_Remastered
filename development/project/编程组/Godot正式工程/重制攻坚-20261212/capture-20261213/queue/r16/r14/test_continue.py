"""Drained production snapshot read-only. Synthetic children, snapshots and status in queue-dev only."""
from collections import ChainMap
from contextlib import ExitStack
from copy import copy,deepcopy
from pathlib import Path
from unittest.mock import Mock,patch
from uuid import uuid4
import json,sys,unittest,shutil
import manage
manage.install(0,0,True,[])
import continuation as c
from continuation import KEY,PARENT,e,t,run
from rename import open_view
from reserve import MODULES
c.install()
sys.path.insert(0,str(run.J/"routes"))
import cleared
DEV=run.BASE/"queue-dev"/("continue-"+uuid4().hex[:10])
DEV.mkdir()


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.live=q=open_view()
        q.input_for_hold=lambda r:t.document(q.root/"inputs"/(r["sha"]+".json"),r["sha"])
        cls.job=q.input_for_hold(q.rows[KEY])
        paths=[str(q.take(r)) for r in q.rows.values() if r.get("recorded") and r["phase"]!="rejected" and not r.get("invalidated_by")]
        states={k:cleared.read(cleared.BASE/k/"state.json") for k in cleared.ROOTS}
        idx=cleared.build(paths,DEV/"plans",states)
        print(DEV,idx["received"],idx["total"],idx["jobs"],idx["runtime_errors"],flush=True)
        run.save(DEV/"snapshot.json",q.state)

    def check(self,r=None):
        q=copy(self.live)
        q.state=deepcopy(self.live.state)
        q.rows=q.state["jobs"]
        if r:
            q.rows[KEY].update(r)
        return q

    def test_previous(self):
        q=self.check()
        with self.assertRaisesRegex(RuntimeError,"Unavailable original-route checkpoint"):
            c.prior(q,KEY,self.job)
        self.assertTrue(c.reopen(q))
        self.assertFalse(c.reopen(q))
        self.assertEqual(q.state[c.MARK],self.live.rows[KEY])
        self.assertEqual(q.rows[PARENT],self.live.rows[PARENT])
        self.assertEqual(q.rows[KEY]["phase"],"capture")
        for mod in (dict(attempts={"capture":1}),dict(take="old"),dict(running=True),dict(sha="b"*64),dict(error="different")):
            with self.assertRaises(RuntimeError):
                c.reopen(self.check(mod))

    def test_bindings(self):
        for mod in (dict(recorded=False),dict(failed_stage="capture"),dict(receipt_sha256="b"*64),
                    dict(invalidated_by="x"),dict(phase="rejected"),dict(seed_blocked=True),
                    dict(episode_spill=None),dict(clock_worker="other")):
            q=self.check()
            q.rows[PARENT].update(mod)
            with self.assertRaises(RuntimeError):
                c.template(q,KEY,self.job)
        for f in ("expected_first_steps","entry"):
            job=deepcopy(self.job)
            if f=="entry":job[f]["seed_files"][0]["sha256"]="1"*64
            else:job[f]={}
            with self.assertRaises(RuntimeError):
                c.template(self.live,KEY,job)

    def test_restore(self):
        manage.guard.check_version()
        self.assertEqual(manage.guard.COMMAND[5:],c.ARGS)
        q=c.Continuation(root=DEV,out=DEV/"out",spill=DEV/"e",lanes=3)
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
        view=copy(q)
        view.root=self.live.root
        view.folders=self.live.folders
        view.take=self.live.take
        for key in [KEY,e.s.CR]:
            if key in q.rows:
                file=view.root/"inputs"/(q.rows[key]["sha"]+".json")
                shutil.copyfile(file,DEV/"inputs"/file.name)
        with ExitStack() as stack:
            def redirect(obj,name):
                fn=getattr(obj,name)
                stack.enter_context(patch.object(obj,name,lambda _,*a:fn(view,*a)))
            for obj,name in ((e.s,"original"),(e.p,"original"),(e.s,"verify_clock"),(e.s,"derive"),(c,"parent")):
                redirect(obj,name)
            stack.enter_context(patch.object(q,"input_for_hold",view.input_for_hold))
            stack.enter_context(patch.object(q,"snapshot"))
            stack.enter_context(patch.object(e.gpu.named_queue,"bound",side_effect=FileNotFoundError("moved movie")))
            for module in MODULES:
                stack.enter_context(patch.object(module,"free",side_effect=lambda p:int((7.48 if p.anchor=="X:\\" else 14.4)*run.G)))
            stack.enter_context(patch.object(run.psutil,"virtual_memory",return_value=Mock(available=11*run.G)))
            child=stack.enter_context(patch.object(run,"Child",return_value=Mock(start=0,process=Mock(pid=0),born=0)))
            q.recover([])
            q.index=DEV/"plans/index.json"
            q.refresh()
            self.assertEqual(q.ready,{KEY})
            self.assertEqual(q.state["r16_repairs"],self.live.state["r16_repairs"])
            self.assertEqual({k:r for k,r in q.rows.items() if k!=KEY},
                              {k:r for k,r in (self.live.rows|self.live.state["r16_repairs"]).items() if k!=KEY})
            self.assertFalse(q.permitted("common-040"))
            for k in ("common-060","repair-common-026","common-017","common-003","common-039","common-040"):
                self.assertFalse(q.permitted(k))
                q.register(None,dict(id=k))
            q.issue()
            self.assertEqual(set(q.active),{KEY},q.hold)
            self.assertEqual(child.call_count,1)
            self.assertEqual(child.call_args.args[0][0],e.p.worker())
            self.assertEqual(q.rows[KEY]["capture_volume"],"E")
            self.assertEqual(q.rows[KEY]["attempts"],{"capture":1})
            self.assertFalse(c.reopen(q))
            q.issue()
            self.assertEqual(child.call_count,1)


if __name__=="__main__":
    unittest.main(verbosity=2)
