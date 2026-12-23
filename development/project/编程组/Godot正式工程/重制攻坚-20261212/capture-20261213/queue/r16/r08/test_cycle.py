"""Real Windows process launch in a disposable isolated root after two virtual minutes.
No real control script, media process, queue lock or production directory is used.
"""
from unittest.mock import patch
import unittest
import guarded
from test_relay import Tests as Base,DEV,a,g

CHILD="""
from pathlib import Path
import json,os,sys,time
home=Path(sys.argv[1])
with (home/"child-started").open("x",encoding="ascii") as f:
    f.write(str(os.getpid()))
for name in ("status","throughput"):
    p=home/(name+".json")
    val=json.loads(p.read_bytes())
    val.update(pid=os.getpid(),status="running")
    tmp=p.with_suffix(".new")
    tmp.write_text(json.dumps(val),encoding="utf8")
    tmp.replace(p)
time.sleep(3)
"""


class Cycle(Base):
    def test_real_resume(self):
        root=self.p.resolve()
        self.assertTrue(root.is_relative_to(DEV.resolve()))
        self.assertEqual(root,g.PROD.resolve())
        self.assertEqual(self.home.resolve(),g.HOME.resolve())
        called=[]
        def verify(pid):
            self.assertNotIn(pid,(a.PID,a.GOV))
            self.assertEqual(pid,int((root/"child-started").read_text("ascii")))
            called.append(pid)
        def sample(required):
            return set(required)
        def wait(required,validate):
            now=[0]
            def tick(n):
                now[0]+=n
            return a.wait_for_room(required,validate,sample,tick,lambda:now[0])
        cmd=[str(g.PY),"-B","-X","utf8","-c",CHILD,str(root)]
        with patch.object(g,"ROOT",root),patch.object(g,"COMMAND",cmd),patch.object(a,"active",verify),\
                patch.object(g,"Governor") as governor,patch.object(a,"capacity",sample):
            a.after(2,0,wait=wait)
            governor.assert_called_once_with(4)
            governor.return_value.run.assert_called_once_with(True)
            self.assertEqual(len(called),1)
            self.assertEqual(g.psutil.Process(called[0]).wait(timeout=10),0)
            self.assertEqual((self.home/(a.TAG+".err")).read_bytes(),b"")
            with self.assertRaises((g.Hold,FileExistsError)):
                a.after(2,0,wait=wait)
            self.assertEqual(len(called),1)


if __name__=="__main__":
    print(DEV,flush=True)
    suite=unittest.TestSuite([Cycle("test_real_resume")])
    raise SystemExit(not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful())
