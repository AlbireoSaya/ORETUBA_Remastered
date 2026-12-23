"""Test the real ready pair read-only, never create a live process or queue lock."""
from contextlib import ExitStack
from types import SimpleNamespace
from unittest.mock import Mock,patch
from uuid import uuid4
from copy import deepcopy
import unittest
import manage
manage.install(0,0,True,[])
import sixth as s
from sixth import run,G,c,b,e,x
s.install()
b.install_policy(s.Sixth,s.WINDOW)
from reserve import MODULES
DEV=run.BASE/"queue-dev"/("sixth-"+uuid4().hex[:10])
DEV.mkdir()
K="common-076"
A="common-076-seed-213"
paths={K:"204922e6489139adaf599a929b9d344cf0372b711476932c3d9db47b18b321fa",
       A:"f49380978af331ab3aa50daae1d6e041ab05cb83a718c536bf8c2a05a8d0169c"}
prod=run.PROD
live=run.read(prod/"state.json")
view=SimpleNamespace(root=prod,state=live,rows=live["jobs"],take=lambda r:prod/"takes"/r["take"])


class Tests(unittest.TestCase):
    def setUp(self):
        st=ExitStack()
        self.addCleanup(st.close)
        self.st=st
        self.room=16*G
        self.room_e=16*G
        for mod in MODULES:
            st.enter_context(patch.object(mod,"free",side_effect=lambda p:self.room if p.anchor=="X:\\" else self.room_e))
        st.enter_context(patch.object(run.psutil,"virtual_memory",return_value=Mock(available=10*G)))
        self.child=st.enter_context(patch.object(run,"Child",return_value=Mock(start=0,born=0,process=Mock(pid=0))))
        template=c.template
        st.enter_context(patch.object(c,"template",lambda q,k,j:template(view,k,j)))
        st.enter_context(patch.object(e,"template",c.template))

    def case(self):
        root=DEV/uuid4().hex[:10]
        root.mkdir()
        (root/"LANES").write_text("2")
        q=s.Sixth(root=root,out=root/"out",spill=DEV/"spill",lanes=2)
        self.addCleanup(q.cleanup.shutdown)
        q.normal=True
        q.state["batch"]=c.t.BATCH
        q.encoder="gpu"
        q.gpu_slots=2
        q.spill=run.SPILL
        q.ready={A,K}
        q.pending_plan=False
        for pk in s.PARENTS:
            q.rows[pk]=deepcopy(live["jobs"][pk])
        for k,sha in paths.items():
            src=prod/"plans"/(sha+".json")
            job=c.t.document(src,sha)
            c.template(view,k,job)
            q.register(src,job)
        return q

    def test_identity(self):
        manage.guard.check_version()
        self.assertEqual(manage.guard.COMMAND[5:],s.f.ARGS)
        self.assertEqual(manage.guard.TARGET,s.HERE/"resume_safe.py")
        q=self.case()
        self.assertEqual({k for k in q.rows if q.permitted(k)},{K,A})
        for k in ("common-075","common-086","common-surge-084-090","common-087-seed-222","repair-common-024"):
            self.assertFalse(q.permitted(k))
        self.assertEqual(len(s.SEEDS),7)
        self.assertTrue(manage.guard.room_ok((12,5)))
        p,q2=[q.input_for_hold(q.rows[k]) for k in (K,A)]
        p["entry"]["seed_files"]=q2["entry"]["seed_files"]
        self.assertRaises(RuntimeError,c.template,view,K,p)
        print("guard",len(manage.guard.PINNED),"pins")

    def test_pair(self):
        q=self.case()
        q.issue()
        self.assertEqual(set(q.active),{K},q.hold)
        q.last_launch=0
        cap=q.rows[K]["cap"]+x.CAP_META
        self.room=12*G+cap-1
        q.issue()
        self.assertNotIn(A,q.active)
        self.room+=1
        q.issue()
        self.assertEqual(set(q.active),{K,A},q.hold)
        self.assertEqual(self.child.call_count,2)
        self.assertEqual(q.available()["X"],self.room-2*cap)
        for k in (K,A):
            self.assertEqual(q.rows[k]["clock_worker"],b.WORKER)
            self.assertEqual(q.rows[k]["running"]["script_sha256"],b.WORKER)
            self.assertEqual(q.rows[k]["capture_volume"],"X")
        self.assertTrue(all(call.args[0][0]==b.worker() for call in self.child.call_args_list))
        print("pair threshold",self.room,"bytes",self.room/G,"GiB")

    def test_protection(self):
        for reason in ("stop","drain","x","e","cap","foreign","lanes"):
            q=self.case()
            if reason=="stop":(q.root/"STOP").touch()
            if reason=="drain":(q.root/"DRAIN").touch()
            self.room=12*G-1 if reason=="x" else 16*G
            self.room_e=5*G-1 if reason=="e" else 16*G
            if reason=="cap":
                for k in (A,K):q.rows[k]["cap"]+=1
            if reason=="foreign":q.foreign={"key":True}
            if reason=="lanes":(q.root/"LANES").write_text("1")
            q.issue()
            self.assertFalse(q.active,reason)
        self.child.assert_not_called()

    def test_two_gpu_charges(self):
        q=self.case()
        q.ready.clear()
        for k in (K,"common-077","common-078"):
            r=q.rows[k]=deepcopy(q.rows[K])
            r.update(take=k+"-0123456789",owner=c.t.BATCH,recorded=True,phase="encode",
                     clock_worker=b.WORKER,capture_volume="X",attempts={"capture":1})
        for obj,name in [(b,"ordinary"),(e.p,"verify_clock"),(x,"source"),(e,"binding")]:
            self.st.enter_context(patch.object(obj,name,return_value=True))
        self.st.enter_context(patch.object(s.codec,"preflight",side_effect=lambda t:t.name.rpartition("-")[0]))
        self.st.enter_context(patch.object(e.gpu,"scratch",return_value=G))
        q.issue()
        self.assertEqual(set(q.active),{K},q.hold)
        cost=2*G+x.META
        self.room=7*G+2*cost-1
        q.issue()
        self.assertEqual(set(q.active),{K})
        self.room+=1
        q.issue()
        self.assertEqual(set(q.active),{K,"common-077"},q.hold)
        self.assertEqual(q.available()["X"],7*G)
        self.room=28*G
        q.issue()
        self.assertEqual(self.child.call_count,2)
        self.assertTrue(all(call.args[0][0]==x.checks.GPU for call in self.child.call_args_list))


if __name__=="__main__":
    print(DEV,flush=True)
    unittest.main(verbosity=2)
