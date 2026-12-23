"""No live queue, game or delivery. Exercise r06 boundaries and real five-job selection."""
from pathlib import Path
import unittest
from unittest.mock import patch,Mock
import headroom as h
h.install()
from test_budget import Ledger,KEY,DEV,run,G,M,b
from collections import ChainMap
from copy import deepcopy
from reserve import OLD
import shutil

# Reuse the four boundary tests with the new concrete class; replace its
# synthetic unknown recorder test with one that expects the old allowance.
class TestHeadroom(Ledger):
    def setUp(self):
        super().setUp()
        self.q.__class__=h.HeadroomQueue

    def test_unfinished_two_encoders_and_E_capture(self):
        self.x+=h.PREVIOUS-M
        super().test_unfinished_two_encoders_and_E_capture()

    def test_five(self):
        q=self.q
        q.lanes=5
        self.x=int(8.46*G)
        self.e=int(35.84*G)
        keys=["common-022","common-surge-210-225","common-193","common-198","common-198-alt-555"]
        q.selected=tuple(keys)
        q.ready=q.selected_keys={"repair-"+k for k in keys}
        source=h.HeadroomQueue.__new__(h.HeadroomQueue)
        source.__dict__.update(self.source.__dict__)
        source.rows=ChainMap(source.state["jobs"],source.state["r16_repairs"])
        source.plan=b.s.scope()
        q.state["r16_repairs"]["repair-common-191"]=deepcopy(source.rows["repair-common-191"])
        for key in keys:
            k="repair-"+key
            original=source.rows[k]
            source.check_identity(k,original)
            row={a:deepcopy(original[a]) for a in ("sha","wall","seconds","cap","depends","priority",
                "original_sha256","repair_of","repaired_parent") if a in original}
            row.update(phase="capture",attempts={"capture":1})
            q.state["r16_repairs"][k]=row
            inp=source.root/"inputs"/(row["sha"]+".json")
            if k!=KEY:
                shutil.copyfile(inp,q.root/"inputs"/inp.name)
        # Use original, read-only 191 save evidence from the registered take.
        q.check_identity=source.check_identity
        def fake_launch(_self,key,row):
            self.assertEqual(row["capture_volume"],"E")
            self.assertGreaterEqual(q._room["X"],8*G)
            self.assertGreaterEqual(q._room["E"],6*G)
            row.update(take=key+"-0123456789",running={"pid":0})
            q.active[key]=Mock()
            self.launched.append((key,round(q._room["X"]/G,4),round(q._room["E"]/G,4)))
        with patch.object(b.eligible.EligibleQueue,"launch",fake_launch):
            for i in range(5):
                q.last_launch=-1e9
                q.issue()
                self.assertEqual(len(q.active),i+1,q.hold)
                self.x-=17<<20
        print("five verified captures, remaining X/E GiB",self.launched,flush=True)
        self.assertEqual(set(q.active),q.ready)
        room=dict(X=self.x,E=self.e)
        q.other_reservations(room)
        self.assertEqual(room["X"],self.x-5*M)
        q.rows[KEY]["take"]="other"
        room=dict(X=self.x,E=self.e)
        q.other_reservations(room)
        self.assertEqual(room["X"],self.x-4*M-h.PREVIOUS)


if __name__=="__main__":
    print(DEV,flush=True)
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(TestHeadroom)
    raise SystemExit(not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful())
