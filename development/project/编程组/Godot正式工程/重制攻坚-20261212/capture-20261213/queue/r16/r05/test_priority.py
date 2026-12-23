"""Run the real scheduling pass with its launch boundary mocked."""
from unittest.mock import patch,Mock
import unittest
from uuid import uuid4
import eligible as e
from second import run,t,PR,CR,legacy024
from rename import open_view

DEV=run.BASE/"queue-dev"/("r16-r05-"+uuid4().hex[:10])


class Priority(unittest.TestCase):
    def setUp(self):
        e.install()
        home=DEV/self._testMethodName
        home.mkdir(parents=True)
        self.q=q=e.EligibleQueue(root=home,out=home/"X",spill=home/"E",lanes=3)
        self.addCleanup(q.cleanup.shutdown)
        q.state["batch"]=t.BATCH
        q.normal=True
        q.pending_plan=False
        q.encoder="gpu"
        q.gpu_slots=2
        q.selected_keys={CR}
        q.ready={CR,"ordinary"}
        cap=dict(phase="capture",depends=[],seconds=1,priority=1,cap=100,attempts={},sha="a"*64)
        q.rows["ordinary"]=cap
        q.state["r16_repairs"][CR]=dict(cap,priority=100)
        q.state["r16_repairs"][PR]=dict(phase="failed",recorded=True)

    def test_blocked_sibling(self):
        q=self.q
        with patch.object(run,"free",return_value=90*run.G),patch.object(run.psutil,"virtual_memory",
               return_value=Mock(available=20*run.G)),patch.object(q,"launch") as launch:
            for phase in ("failed","rejected","accepted","review","failed"):
                q.rows[PR]["phase"]=phase
                q.issue()
                self.assertEqual(launch.call_args.args[0],"ordinary" if phase in ("failed","rejected") else CR)
                self.assertEqual(q.selected_keys,{CR})
                launch.reset_mock()

    def test_nine(self):
        q=self.q
        live=open_view()
        live.input_for_hold=q.input_for_hold.__func__.__get__(live)
        for k in legacy024.HOLDS:
            live.rows[k].pop("running",None)  # simulate drained prior controller, in memory only
        legacy024.check(live)
        self.assertEqual(len(legacy024.HOLDS),9)
        for key in legacy024.HOLDS:
            self.assertFalse(q.permitted(key))
            self.assertIn(key,q.historical)


if __name__=="__main__":
    print(DEV,flush=True)
    unittest.main(verbosity=2)

