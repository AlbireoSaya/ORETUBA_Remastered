"""Offline relay tests for the approved entry candidate, in addition to test_relay.Tests."""
import unittest
import guarded as v
from test_relay import Tests,DEV,STATUS,LOG,STATE,METRIC,EVENTS,END,ENC,g,a


class Audit(unittest.TestCase):
    def test_ledger(self):
        take=dict(job="demo",stage="encode",take="demo-0123456789",pid=123,born=1.25)
        start=dict(take,event="start")
        end=dict(take,event="end",code=0,next="publish")
        def check(*steps):
            events=[EVENTS[0],*steps,EVENTS[-1]]
            return a.session(2,0,events,LOG,STATUS,METRIC,STATE,4)
        check(start,end)
        for failed in (dict(end,code=1),dict(end,error="Exit 1"),dict(end,next="failed"),
                       dict(end,interruption="STOP"),dict(end,pid=124),dict(end,event="retired-end")):
            with self.assertRaises(g.Hold):
                check(start,failed)
        for bad in (start,end,dict(event="reviewed",result="rejected"),dict(event="retained",error="disk"),
                    dict(event="released",error="bad"),dict(event="unknown")):
            with self.assertRaises(g.Hold):
                check(bad)

    def test_overlap(self):
        sampling=dict(event="overlap-start",report="closed-123")
        result=dict(event="overlap-result",report="closed-123",code=3,exists=True)
        closed=dict(event="overlap-unfinished",report="closed-123",time=END)
        events=[EVENTS[0],sampling,result,EVENTS[-1]]
        self.assertEqual(v.clean(events),events)
        self.assertEqual(v.clean([EVENTS[0],sampling,EVENTS[-1],closed]),[EVENTS[0],sampling,EVENTS[-1]])
        for bad in (EVENTS+[closed],[*events,closed],[EVENTS[0],sampling,EVENTS[-1],dict(closed,report="other")],
                    [EVENTS[0],sampling,dict(result,code=4),EVENTS[-1]],
                    [EVENTS[0],sampling,dict(result,exists=False),EVENTS[-1]]):
            with self.assertRaises(g.Hold):
                v.clean(bad)

    def test_repairs(self):
        key="repair-common-198"
        state=dict(STATE,r16_repairs={key:dict(phase="encode")})
        holds=dict(STATUS,holds={key:"等待编码空间或内存"})
        a.session(2,0,EVENTS,LOG,holds,METRIC,state,4)
        self.assertNotIn(key,state["jobs"])
        self.assertEqual(v.combined(state)["jobs"][key],dict(phase="encode"))
        with self.assertRaises(g.Hold):
            a.session(2,0,EVENTS,LOG,holds,METRIC,dict(state,r16_repairs={key:dict(phase="encode",running=True)}),4)
        with self.assertRaises(g.Hold):
            v.combined(dict(state,jobs={key:dict(phase="failed")}))


if __name__=="__main__":
    print(DEV,flush=True)
    unittest.main(verbosity=2)
