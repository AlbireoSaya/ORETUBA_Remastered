"""Run the r13 isolated scheduling tests under r14, plus E-first and guard boundaries."""
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from uuid import uuid4

import manage
from placement import EQueue, G, run, runtime
import test_space as old

old.SpaceQueue = EQueue
old.DEV = run.BASE/"queue-dev"/("r14-"+uuid4().hex[:10])


class Placement(old.Space):
    def test_active_master(self):
        self.x,self.e=30*G,40*G
        capture=self.row("pre","capture",9*G)
        self.q.issue()
        self.assertEqual(capture["capture_volume"],"E")
        pub=self.row("pub","publish")
        self.e=19*G-1  # 9 active + 4 publish + 6 preferred floor
        self.q.issue()
        self.assertEqual(pub["volume"],"X")
        self.assertEqual(capture["capture_volume"],"E")

    def test_e_priority_and_fallback(self):
        pub=self.row("pub","publish")
        pre=self.row("pre","capture",7*G)
        self.x,self.e=32*G,17*G-1
        self.q.issue()
        self.assertEqual(pub["volume"],"E")
        self.assertEqual(pre["capture_volume"],"X")
        self.assertEqual(set(self.q.active),{"pub","pre"})

    def test_debit_exact(self):
        pub=self.row("pub","publish")
        pre=self.row("pre","capture",7*G)
        self.x,self.e=32*G,17*G
        self.q.issue()
        self.assertEqual(pub["volume"],"E")
        self.assertEqual(pre["capture_volume"],"E")

    def test_x_encoder_budget_preserved(self):
        self.row("encode","encode")
        self.row("pre","capture")
        self.x,self.e=7*G,80*G
        self.q.issue()
        self.assertEqual(set(self.q.active),{"encode"})

    def test_free_lane_does_not_refund_x(self):
        self.row("encode","encode")
        self.x,self.e=31*G,40*G
        self.q.issue()
        pub=self.row("pub","publish")
        balance=[]
        original=self.q.launch
        def observed(key,row):
            before=self.q._room.copy()
            original(key,row)
            balance.append((before,self.q._room.copy()))
        self.q.launch=observed
        self.q.issue()
        self.assertEqual(pub["volume"],"E")
        before,after=balance[0]
        self.assertEqual(before["X"],after["X"])
        self.assertEqual(before["E"]-after["E"],pub["size"])

    def test_guard_pressure_and_compatibility(self):
        manage.install(23608,123,"r12")
        g=manage.guard
        g.check_version()
        self.assertEqual(Path(g.COMMAND[4]).parent.name,"r12")
        self.assertEqual(g.INITIAL,g.COMMAND)
        self.assertFalse(manage.restart_room((20.46,72.03)))
        self.assertTrue(g.room_ok((20.46,72.03)))
        self.assertEqual(g.Policy().next(0,7,7,15,20,True,g.room_ok((20.46,72.03))),7)
        for x,e,ram in ((7.99,72,15),(21,7.99,15),(21,72,5.99)):
            self.assertEqual(g.Policy().next(0,7,7,ram,20,True,g.room_ok((x,e))),1)
        events=[]
        with patch.object(g.subprocess,"Popen",side_effect=AssertionError("no restart")):
            g.Governor.recover(SimpleNamespace(record=lambda tag,**kw:events.append(tag)),2)
        self.assertEqual(events,["r12-detached"])


if __name__=="__main__":
    print(old.DEV,flush=True)
    runtime.install()
    unittest.main(verbosity=2)

