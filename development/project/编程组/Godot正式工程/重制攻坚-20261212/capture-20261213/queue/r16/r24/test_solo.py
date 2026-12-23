"""Reuse the exact r23 fixtures. All workers are replaced with test doubles."""
from pathlib import Path
from unittest.mock import patch
import sys,unittest
import manage
import solo
import test_sixth as test
from test_sixth import K,A,G
s=solo.s
solo.Sixth.music_window=frozenset(s.WINDOW)


class Tests(test.Tests):
    def case(self):
        with patch.object(s,"Sixth",solo.Sixth):
            return super().case()

    def test_identity(self):
        self.assertEqual(manage.guard.TARGET,solo.HERE/"resume_safe.py")
        with patch.object(s,"HERE",solo.HERE):
            super().test_identity()

    def test_protection(self):
        # The 12 GiB check from r23 still holds while another stage is active.
        # Idle single-lane claims now enforce their concrete byte requirement.
        for key in (K,A):
            q=self.case()
            q.ready={key}
            r=q.rows[key]
            limit=max(8*G,6*G+r["cap"]+s.CAP_META)
            self.room=limit-1
            q.issue()
            self.assertFalse(q.active)
            self.room=limit
            self.room_e=5*G-1
            q.issue()
            self.assertFalse(q.active)
            self.room_e=5*G
            q.issue()
            self.assertEqual(set(q.active),{key},q.hold)
            self.assertEqual(q.available()["X"],6*G)
            self.assertEqual(r["running"]["script_sha256"],s.b.WORKER)
            self.room=40*G
            q.ready={K,A}
            q.last_launch=0
            q.issue()
            self.assertEqual(set(q.active),{key})
            print("solo",key,limit)
        self.assertEqual(self.child.call_count,2)

    def test_dirty_or_cancelled(self):
        for reason in ("DRAIN","STOP","foreign","cap","running","cpu","lane","control"):
            q=self.case()
            q.ready={K}
            self.room=11*G
            if reason in ("DRAIN","STOP"):(q.root/reason).touch()
            if reason=="foreign":q.foreign={"job":True}
            if reason=="cap":q.rows[K]["cap"]-=1
            if reason=="running":q.rows[A]["running"]={"pid":333}
            if reason=="cpu":q.meter.cpu_hold=True
            if reason=="lane":(q.root/"LANES").write_text("1")
            if reason=="control":q.control_error="test"
            q.issue()
            self.assertFalse(q.active,reason)
        self.child.assert_not_called()

    def test_guard_threshold(self):
        self.assertFalse(manage.guard.room_ok((11.99,16)))
        self.assertTrue(manage.guard.room_ok((12,5)))
        self.assertEqual(manage.guard.COMMAND[5:],s.f.ARGS)


if __name__=="__main__":
    print(test.DEV,flush=True)
    unittest.main(verbosity=2)
