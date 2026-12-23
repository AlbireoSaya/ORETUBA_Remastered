"""Admission math for the shortest repair after four other recorders have started."""
import unittest
from unittest.mock import Mock
from copy import deepcopy
from test_headroom import TestHeadroom,KEY,G,M,OLD,run,DEV


class Parallel(TestHeadroom):
    def test_one_closed(self):
        q=self.q
        q.lanes=5
        self.x=int(8.46*G)-5*(17<<20)
        self.e=int(35.84*G)
        keys=["repair-common-"+key for key in ("198","198-alt-555","193","surge-210-225","022")]
        q.selected_keys=set(keys)
        q.ready=set()
        q._admitted_e={}
        for key in keys:
            src=self.source.state["r16_repairs"][key]
            row=deepcopy(src)
            q.state["r16_repairs"][key]=row
            row.update(take=key+"-0123456789",capture_volume="E",attempts={"capture":1})
            if key==keys[-1]:
                row.update(phase="encode",recorded=True)
                row.pop("running",None)
            else:
                row.update(phase="capture",running={"pid":0})
                q._admitted_e[key]=(row,row["take"])
                q.active[key]=Mock()
        available=self.x
        self.x=5*G+4*M+OLD(row)-1
        q.issue()
        self.assertFalse(self.launched)
        self.x=available
        q.issue()
        self.assertEqual(len(self.launched),1)
        name,_,room=self.launched[0]
        self.assertEqual(name,keys[-1])
        self.assertEqual(room["X"],available-4*M-OLD(row))
        self.assertGreaterEqual(room["X"],5*G)
        print("Four live + 022 encode X after reservation",round(room["X"]/G,3),flush=True)


if __name__=="__main__":
    print(DEV,flush=True)
    suite=unittest.TestSuite([Parallel("test_one_closed")])
    raise SystemExit(not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful())
