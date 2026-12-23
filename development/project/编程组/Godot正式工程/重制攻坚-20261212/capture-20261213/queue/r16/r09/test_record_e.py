"""Isolated replay. No real child launches, lock or LANES writes."""
from contextlib import ExitStack
from copy import deepcopy
import shutil
import unittest
from unittest.mock import Mock,patch
from uuid import uuid4

import manage
manage.install(0,0,True,[])
import record_e as r
r.install()
from rename import open_view
from reserve import OLD,MODULES
from record_e import G,M,b
g=manage.guard
DEV=b.run.BASE/"queue-dev"/("e-only-"+uuid4().hex[:10])
KEYS=["common-036","common-surge-210-231","common-017","common-169-lead-9"]


class Tests(unittest.TestCase):
    def setUp(self):
        source=open_view()
        home=DEV/self._testMethodName
        home.mkdir(parents=True)
        q=self.q=r.RecordE(root=home,out=home/"out",spill=home/"sim",lanes=4)
        self.addCleanup(q.cleanup.shutdown)
        q.spill=b.run.SPILL
        q.normal=True
        q.pending_plan=False
        q.encoder="gpu"
        q.gpu_slots=2
        q.ready=set(KEYS)
        q.state["batch"]=b.t.BATCH
        q.state["approved_retries"]=deepcopy(source.state["approved_retries"])
        q.state["approved_retries"]["common-017"]["spent"]=False
        for key in KEYS:
            src=source.rows[key]
            sha=src["sha"]
            shutil.copyfile(source.root/"inputs"/(sha+".json"),home/"inputs"/(sha+".json"))
            row={k:deepcopy(src[k]) for k in ("sha","cap","seconds","wall","priority","depends")}
            row.update(phase="capture",attempts={})
            if key=="common-017":
                row.update(attempts={"capture":1},approval=q.state["approved_retries"][key]["digest"])
            q.rows[key]=row
        self.x=int(7.49*G)
        self.e=int(31.78*G)
        self.started=[]
        stack=ExitStack()
        self.addCleanup(stack.close)
        for module in MODULES:
            stack.enter_context(patch.object(module,"free",side_effect=lambda p:self.x if p.anchor=="X:\\" else self.e))
        stack.enter_context(patch.object(b.run.psutil,"virtual_memory",return_value=Mock(available=12*G)))
        def launch(_q,k,row):
            self.started.append((k,row["phase"],row.get("capture_volume"),dict(q._room)))
            row.update(take=k+"-0123456789",running={"pid":0})
            q.active[k]=Mock(start=1)
            if row["phase"]=="capture":
                row["capture_path"]=str(home/f"{k}.ogv")
                q.started_captures+=1
        stack.enter_context(patch.object(b.eligible.EligibleQueue,"launch",launch))

    def test_four(self):
        q=self.q
        q.rows["small"]=dict(phase="encode",take="old",seconds=1,priority=1,attempts={},depends=[])
        q.rows["copy"]=dict(phase="publish",take="prior",size=1024,seconds=1,priority=1,attempts={},depends=[])
        for n in range(4):
            q.issue()
            self.assertEqual(len(self.started),n+1,q.hold)
            key,stage,where,room=self.started[-1]
            self.assertEqual((stage,where),("capture","E"))
            self.assertGreaterEqual(room["X"],7*G)
            self.assertGreaterEqual(room["E"],6*G)
            self.x-=17<<20
        self.assertEqual([k for k,*_ in self.started],KEYS)
        self.assertEqual(room["E"],self.e-sum(q.rows[k]["cap"] for k in KEYS))
        self.assertEqual(room["X"],int(7.49*G)-4*M-3*(17<<20))
        print("four",self.started,flush=True)

    def test_dual_encode(self):
        q=self.q
        for k in ("a","b"):
            q.rows[k]=dict(phase="encode",running=True,take=k,seconds=100,priority=1)
            q.active[k]=Mock(start=1)
        q.issue()
        self.assertFalse(self.started)
        self.assertEqual(q.rows["a"]["phase"],"encode")

    def test_edges(self):
        q=self.q
        k=KEYS[-1]
        q.ready={k}
        self.x=7*G+M-1
        self.e=q.rows[k]["cap"]+6*G
        q.issue()
        self.assertFalse(self.started)
        self.x+=1
        self.e-=1
        q.issue()
        self.assertFalse(self.started)
        self.e+=1
        for field,value in (("sha","f"*64),("error","failed"),("attempts",{"capture":1}),("take","old")):
            with patch.dict(q.rows[k],{field:value}):
                q.issue()
                self.assertFalse(self.started)
        q.issue()
        self.assertEqual(self.started[0][-1],dict(X=7*G,E=6*G))

    def test_017_ticket(self):
        q=self.q
        k=b.t.ROUTE
        q.ready={k}
        with patch.dict(q.state["approved_retries"][k],spent=True):
            q.issue()
            self.assertFalse(self.started)
        with patch.dict(q.rows[k],approval="bad"):
            q.issue()
            self.assertFalse(self.started)

    def test_guard(self):
        g.check_version()
        self.assertEqual(g.TARGET,r.HERE/"resume_safe.py")
        self.assertEqual(g.COMMAND[4],str(g.TARGET))
        for space,ram,expected in [((7.49,31.78),12,4),((6.99,31.78),12,1),((7.49,7.99),12,1),((7.49,31.78),5,1)]:
            self.assertEqual(g.Policy().next(0,4,4,ram,10,True,g.room_ok(space)),expected)
        status,m=g.read(g.PROD/"status.json"),g.read(g.PROD/"throughput.json")
        if status["pid"]==23664:
            gov=Mock()
            with patch.object(g.time,"sleep"):
                self.assertEqual(manage.settle(gov,23664,Mock(side_effect=[None,2])),2)
                with self.assertRaises(g.Hold):
                    manage.settle(gov,23664,lambda:1)
                with self.assertRaises(g.Hold):
                    manage.settle(gov,1,lambda:2)


if __name__=="__main__":
    print(DEV,flush=True)
    unittest.main(verbosity=2)
