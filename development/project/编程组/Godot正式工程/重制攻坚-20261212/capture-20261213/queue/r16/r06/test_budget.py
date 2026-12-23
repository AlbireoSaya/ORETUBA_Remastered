"""Admission boundary tests on real frozen inputs. Mock all child launches and disk readings."""
from contextlib import ExitStack
from pathlib import Path
import shutil
import unittest
from unittest.mock import patch,Mock
from uuid import uuid4
import budget as b
import run_fast
from reserve import OLD
from rename import open_view

run,t,G,M=b.run,b.t,b.G,b.METADATA
DEV=run.BASE/"queue-dev"/("r16-E-"+uuid4().hex[:10])
KEY="repair-common-198"


class Ledger(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        b.install()
        cls.source=open_view()
        cls.item=b.s.scope()["jobs"]["common-198"]
        cls.job=b.s.p.check_source(cls.source,"common-198",cls.item)

    def setUp(self):
        home=DEV/self._testMethodName
        home.mkdir(parents=True)
        q=self.q=b.MediaQueue(root=home,out=home/"out",spill=home/"sim",lanes=4)
        self.addCleanup(q.cleanup.shutdown)
        q.spill=run.SPILL
        q.state["batch"]=t.BATCH
        q.pending_plan=False
        q.normal=True
        q.encoder="gpu"
        q.gpu_slots=2
        q.selected=("common-198",)
        q.selected_keys={KEY}
        q.ready={KEY}
        job=self.job
        item=self.item
        shutil.copyfile(item["input"],home/"inputs"/(item["sha"]+".json"))
        self.row=row=dict(phase="capture",title=job["title"],priority=1,sha=item["sha"],
              seconds=job["max_raster_seconds"],wall=job["max_wall_seconds"],cap=job["max_bytes"],
              repair_of="common-198",original_sha256=item["receipt_sha256"],depends=run.dependencies(job),
              attempts={"capture":1})
        q.state["r16_repairs"][KEY]=row
        self.x=8*G+M
        self.e=max(12*G,row["cap"]+6*G)
        self.launched=[]
        stack=ExitStack()
        self.addCleanup(stack.close)
        def free(path):
            return self.x if path.anchor==q.root.anchor else self.e
        for module in (run,run_fast,b.s.p.runtime.resume):
            stack.enter_context(patch.object(module,"free",side_effect=free))
        stack.enter_context(patch.object(run.psutil,"virtual_memory",return_value=Mock(available=20*G)))
        def launch(self_,key,record):
            self.launched.append((key,record.get("capture_volume"),dict(q._room)))
        stack.enter_context(patch.object(b.eligible.EligibleQueue,"launch",launch))

    def test_E_only_at_boundary(self):
        q=self.q
        self.assertTrue(b.verified(q,KEY,self.row))
        self.assertGreater(OLD(self.row),self.x)
        self.x-=1
        q.issue()
        self.assertFalse(self.launched)
        self.x+=1
        self.e-=1
        q.issue()
        self.assertFalse(self.launched)
        self.e+=1
        q.issue()
        self.assertEqual(self.launched,[(KEY,"E",dict(X=8*G,E=self.e-self.row["cap"]))])

    def test_transfer_when_X_was_sufficient(self):
        self.x=40*G
        self.q.issue()
        self.assertEqual(self.launched,[(KEY,"E",dict(X=self.x-M,E=self.e-self.row["cap"]))])

    def test_unknown_and_same_disk(self):
        q=self.q
        for k,bad in (("sha","0"*64),("cap",100),("seconds",12345),("error","retry")):
            with patch.dict(self.row,{k:bad}):
                q.issue()
                self.assertFalse(self.launched)
        q.spill=q.root/"same"
        q.issue()
        self.assertFalse(self.launched)
        q.spill=run.SPILL
        self.e=8*G
        self.x=6*G+OLD(self.row)+self.row["cap"]-1
        q.issue()
        self.assertFalse(self.launched)
        self.x+=1
        q.issue()
        self.assertEqual(self.launched[0][1],"X")

    def test_unfinished_two_encoders_and_E_capture(self):
        q=self.q
        master=q.root/"test.ogv"
        master.write_bytes(b"x"*100)
        q.rows["capture"]=dict(phase="capture",take="active",running=True,capture_volume="E",
                  capture_path=str(master),cap=G+100)
        q.active["capture"]=Mock()
        self.x+=M
        self.e+=G
        for key in ("codec1","codec2"):
            q.rows[key]=dict(phase="encode",running=True,take=key,seconds=1000,priority=1)
            self.x+=OLD(q.rows[key])
            q.active[key]=Mock()
        self.x-=1
        q.issue()
        self.assertFalse(self.launched)
        self.x+=1
        self.e-=1
        q.issue()
        self.assertFalse(self.launched)
        self.e+=1
        q.issue()
        self.assertEqual(self.launched,[(KEY,"E",dict(X=8*G,E=self.e-G-self.row["cap"]))])

    def test_actual_encoding_does_not_get_capture_discount(self):
        q=self.q
        self.row.update(phase="encode",take="fake",recorded=True)
        self.x=5*G+OLD(self.row)-1
        q.issue()
        self.assertFalse(self.launched)
        self.x+=1
        q.issue()
        self.assertEqual(self.launched,[(KEY,None,dict(X=5*G,E=self.e))])


if __name__=="__main__":
    print(DEV,flush=True)
    unittest.main(verbosity=2)

