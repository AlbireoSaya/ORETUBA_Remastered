"""Isolated native process observation and waiting. Never launch a production controller."""
from copy import deepcopy
from pathlib import Path
import json
import subprocess
import sys
import time
import unittest
from unittest.mock import patch,Mock
from uuid import uuid4
import resume_once as a

g=a.g
CMD=a.configure()
DEV=g.BASE/"queue-dev"/("wait-"+uuid4().hex[:10])
DEV.mkdir()
ENC="common-surge-084-089"
END="2026-12-14T16:00:00.000+08:00"
EVENTS=[dict(event="controller-start",time=a.START,pid=a.PID,lanes=5),
        dict(event="controller-end",time=END,status=a.WAIT)]
LOG=[dict(event="attached",pid=a.PID,lanes=5),dict(event="lanes",before=5,after=4),
     dict(event="exit",pid=a.PID,code=2),dict(event="r16-detached",code=2)]
STATUS=dict(pid=a.PID,status=a.WAIT,time=END,free_gib=dict(X=8.36,E=32,ram=12),holds={ENC:"等待编码空间或内存"})
METRIC=dict(pid=a.PID,status=a.WAIT,time=END,batch=g.BATCH,requested=4,recording=0,active=[],
            cpu_hold=False,ram_gib=12)
STATE=dict(batch=g.BATCH,jobs={ENC:dict(phase="encode",seconds=8904,recorded=True,take="test")},
           r16_repairs={},blocked={},runtime_errors={},retry_sources={})


def save(path,data):
    path.write_text(json.dumps(data,ensure_ascii=False),encoding="utf8")


class Tests(unittest.TestCase):
    def setUp(self):
        base=DEV/self._testMethodName
        self.directory=base
        self.p,self.home=base/"prod",base/"adaptive"
        self.p.mkdir(parents=True)
        self.home.mkdir()
        for name,data in (("status",STATUS),("state",STATE),("throughput",METRIC)):
            save(self.p/(name+".json"),data)
        for path,data in ((self.p/"events.jsonl",EVENTS),(self.home/a.GL,LOG)):
            path.write_text("".join(json.dumps(r,ensure_ascii=False)+"\n" for r in data),encoding="utf8")
        (self.p/"LANES").write_bytes(b"4")
        for path in (self.p/"controller.lock",self.home/"governor.lock"):
            path.write_bytes(b"x")
        for name,value in (("PROD",self.p),("HOME",self.home)):
            self.enterContext(patch.object(g,name,value))
        self.enterContext(patch.object(g,"unique"))
        self.enterContext(patch.object(g,"seat_free",return_value=True))
        a.STOP.clear()

    def test_exit_boundary(self):
        ok=[2,0,EVENTS,LOG,STATUS,METRIC,STATE,4]
        a.session(*ok)
        for pos,bad in ((0,1),(1,2),(0,0xC000013A),(2,EVENTS[:-1]),(2,EVENTS+[dict(event="controller-start",pid=1)]),
                         (2,[dict(EVENTS[0],pid=1),EVENTS[-1]]),(3,LOG[:-1]),(3,LOG+[dict(event="stopped")]),
                         (4,dict(STATUS,pid=2)),(5,dict(METRIC,active=[{}])),(5,dict(METRIC,ram_gib=3)),
                         (4,dict(STATUS,status="STOP")),(6,dict(STATE,blocked={"x":"y"})),(7,2)):
            args=deepcopy(ok)
            args[pos]=bad
            with self.assertRaises((g.Hold,KeyError,ValueError)):
                a.session(*args)
        for name in ("drain-requested","stop-request","controller-error","launch-failure"):
            args=deepcopy(ok)
            args[2].insert(1,dict(event=name))
            with self.assertRaises(g.Hold):
                a.session(*args)

    def test_windows_process(self):
        def observe(exitcode,bad_birth=False,kill=False):
            cmd=[str(g.PY),"-B","-c",f"import time;time.sleep({4 if kill else .4});raise SystemExit({exitcode})"]
            with subprocess.Popen(cmd,creationflags=subprocess.CREATE_NO_WINDOW,cwd=self.directory) as pr:
                birth=round(g.psutil.Process(pr.pid).create_time()*1000)
                with g.observe(pr.pid,birth+int(bad_birth),cmd) as code:
                    self.assertIsNone(code())
                    if kill:
                        pr.terminate()
                    result=pr.wait(timeout=5)
                    self.assertEqual(code(),result)
                    return a.await_exit(code,lambda:0)
        self.assertEqual(observe(2),(2,0))
        with self.assertRaises(g.Hold):
            observe(2,bad_birth=True)
        with self.assertRaises(g.Hold):
            observe(0,kill=True)

    def test_offline_safety(self):
        token=g.claim(self.p/"LANES")
        fp=a.fingerprint()
        a.offline(token,fp,True)
        with patch.object(g,"seat_free",return_value=False),self.assertRaises(g.Hold):
            a.offline(token,fp,True)
        with patch.object(g,"locked",return_value=True),self.assertRaises(g.Hold):
            a.offline(token,fp,True)
        (self.p/"LANES").write_bytes(b"3")
        with self.assertRaises(g.Hold):
            a.offline(token,fp)
        (self.p/"state.json").write_bytes(b"{}")
        with self.assertRaises(g.Hold):
            a.offline(g.claim(self.p/"LANES"),fp)

    def test_room_wait(self):
        elapsed=[0]
        def step(delta):
            self.assertEqual(delta,60)
            elapsed[0]+=delta
        sample=Mock(side_effect=[set(),{ENC},set(),{ENC},{ENC}])
        self.assertEqual(a.wait_for_room({},lambda:None,sample,step,lambda:elapsed[0]),ENC)
        self.assertEqual(elapsed[0],300)
        always=Mock(return_value=set())
        with self.assertRaises(g.Hold):
            a.wait_for_room({},lambda:None,always,step,lambda:elapsed[0])
        self.assertEqual(always.call_count,1439)

    def test_resume_only_once(self):
        attempted=[]
        def fake_launch(token,check):
            check()
            attempted.append(token.value)
        with patch.object(a,"capacity",return_value={ENC}):
            a.after(2,0,launch=fake_launch,wait=lambda required,validate:next(iter(required)))
        self.assertEqual(attempted,[4])
        with patch.object(a,"capacity",return_value=set()),self.assertRaises(g.Hold):
            a.after(2,0,launch=fake_launch,wait=lambda required,validate:ENC)
        self.assertEqual(attempted,[4])

    def test_windows_transient_controls(self):
        a.arm()
        time.sleep(.1)
        (self.p/"DRAIN").touch()
        (self.p/"DRAIN").rename(self.p/"retired")
        self.assertTrue(a.STOP.wait(2))
        with self.assertRaises(g.Hold):
            a.clear()

    def test_windows_cancel(self):
        a.arm()
        time.sleep(.1)
        (self.home/a.CANCEL).touch()
        self.assertTrue(a.STOP.wait(2))
        with self.assertRaises(g.Hold):
            a.clear()


if __name__=="__main__":
    print(DEV,flush=True)
    unittest.main(verbosity=2)
