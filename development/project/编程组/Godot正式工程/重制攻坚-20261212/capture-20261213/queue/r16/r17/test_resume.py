"""No production writes or process starts. Load original evidence through read-only views only."""
from collections import ChainMap
from contextlib import ExitStack
from copy import deepcopy,copy
from unittest.mock import Mock,patch
from uuid import uuid4
import sys,time,json,shutil,unittest
import manage
manage.install(0,0,True,[])
import resume049 as a
a.install()
from resume049 import key,take,parent,G,e,c,run
from rename import open_view
from reserve import MODULES
sys.path.insert(0,str(run.J/"routes"))
import cleared
DEV=run.BASE/"queue-dev"/("resume049-"+uuid4().hex[:10])
DEV.mkdir()


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.live=live=open_view()
        live.input_for_hold=lambda r:c.t.document(live.root/"inputs"/(r["sha"]+".json"),r["sha"])
        run.save(DEV/"source-state.json",live.state)
        paths=[str(live.take(r)) for r in live.rows.values() if r.get("recorded") and r["phase"]!="rejected" and not r.get("invalidated_by")]
        states={k:cleared.read(cleared.BASE/k/"state.json") for k in cleared.ROOTS}
        idx=cleared.build(paths,DEV/"plans",states)
        print("ready",idx["jobs"],idx["runtime_errors"],flush=True)
        assert idx["jobs"]==[a.ticket+".json"] and not idx["runtime_errors"]

    def setUp(self):
        stack=self.stack=ExitStack()
        self.addCleanup(stack.close)
        root=DEV/self._testMethodName
        root.mkdir()
        (root/"LANES").write_text("1")
        q=self.q=a.Resume(root=root,out=root/"out",spill=root/"e",lanes=1)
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
        for k in [key,e.s.CR]:
            if k in q.rows:
                file=view.root/"inputs"/(q.rows[k]["sha"]+".json")
                shutil.copyfile(file,q.root/"inputs"/file.name)
        self.x=int(6.45*G)
        self.ram=9*G
        self.space=12*G
        for module in MODULES:
            stack.enter_context(patch.object(module,"free",side_effect=lambda p:self.x if p.anchor=="X:\\" else self.space))
        stack.enter_context(patch.object(run.psutil,"virtual_memory",side_effect=lambda:Mock(available=self.ram)))
        self.child=stack.enter_context(patch.object(run,"Child",return_value=Mock(start=time.monotonic(),process=Mock(pid=0),born=0,stopping=None)))

    def test_evidence(self):
        manage.guard.check_version()
        self.assertEqual(manage.guard.COMMAND[5:],a.z.ARGS)
        self.assertTrue(a.validate(self.view))
        for change in (dict(take="common-049-new"),dict(attempts={"capture":1}),dict(sha="c"*64),
                       dict(error="other"),dict(recorded=True),dict(phase="capture"),dict(running=True)):
            with patch.dict(self.q.rows[key],change),self.assertRaises(RuntimeError):
                a.validate(self.view)
        with patch.dict(self.q.rows[parent],receipt_sha256="c"*64),self.assertRaises(RuntimeError):
            a.validate(self.view)
        with patch.object(a.z,"single",return_value=False),self.assertRaises(RuntimeError):
            a.validate(self.view)
        with patch.object(a,"baseline","0"*64),self.assertRaises(RuntimeError):
            a.validate(self.view)

    def test_handoff(self):
        q=self.q
        view=self.view
        def redirect(obj,name):
            fn=getattr(obj,name)
            self.stack.enter_context(patch.object(obj,name,lambda _,*args:fn(view,*args)))
        for obj,name in ((e.s,"original"),(e.p,"original"),(e.s,"verify_clock"),(e.s,"derive"),(a,"validate"),(c,"template")):
            redirect(obj,name)
        self.stack.enter_context(patch.object(q,"input_for_hold",view.input_for_hold))
        self.stack.enter_context(patch.object(e,"template",side_effect=lambda _,k,j:c.template(view,k,j)))
        self.stack.enter_context(patch.object(q,"snapshot"))
        self.stack.enter_context(patch.object(e.gpu.named_queue,"bound"))
        before=deepcopy(q.state)
        q.recover([])
        self.assertEqual(q.state[a.marker],a.claim)
        self.assertEqual(q.state["history"][-1]["row"],before["jobs"][key])
        self.assertEqual(q.state["r16_repairs"],before["r16_repairs"])
        self.assertEqual({k:v for k,v in before["jobs"].items() if k!=key},
                         {k:v for k,v in q.state["jobs"].items() if k!=key})
        self.assertFalse(a.validate(view))
        q.index=DEV/"plans/index.json"
        q.refresh()
        self.assertEqual(q.ready,{key})
        q.issue()
        self.assertEqual(set(q.active),{key},q.hold)
        self.assertNotEqual(q.rows[key]["take"],take)
        self.assertEqual(q.rows[key]["capture_volume"],"E")
        self.assertEqual(q.rows[key]["attempts"],{"capture":1})
        self.assertEqual(self.child.call_count,1)
        self.assertEqual(self.child.call_args.args[0][0],e.p.worker())
        q.active.clear()
        q.finish(key,3,"资源保护")
        q.issue()
        self.assertEqual(q.rows[key]["phase"],"failed")
        self.assertFalse(a.validate(view))
        self.assertEqual(self.child.call_count,1)
        with self.assertRaises(RuntimeError):a.arm(q)
        self.assertEqual(q.state["history"][-1]["row"],before["jobs"][key])

    def test_protection(self):
        q=self.q
        child=Mock(start=time.monotonic(),stopping=None)
        child.process.poll.return_value=None
        q.active[key]=child
        q.rows[key].update(phase="capture",take="test-only")
        q.take(q.rows[key]).mkdir()
        with patch.object(q.isolation,"poll"),patch.object(q,"event") as event:
            self.x=6*G
            self.ram=G
            q.poll()
            self.assertFalse(q.reason)
            self.assertFalse(child.stopping)
            self.x=5*G
            q.poll()
            self.assertFalse(q.reason)
            self.ram=G-1
            q.poll()
            self.assertEqual(q.reason,"资源保护")
            self.assertTrue(child.stopping)
            event.assert_called_with("resource-sample",reason="资源保护",x_bytes=5*G,ram_bytes=G-1,e_bytes=self.space)
            q.reason=None
            self.ram=5*G
            self.x=5*G-1
            q.poll()
            event.assert_called_with("resource-sample",reason="资源保护",x_bytes=5*G-1,e_bytes=self.space)
            q.reason=None
            self.x=7*G
            self.space=5*G-1
            q.poll()
            event.assert_called_with("resource-sample",reason="E 盘资源保护",x_bytes=7*G,ram_bytes=5*G,e_bytes=5*G-1)


if __name__=="__main__":
    print(DEV,flush=True)
    unittest.main(verbosity=2)
