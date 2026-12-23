"""Queue/host contract test; real assignment and worker checks, no game or production writes."""
from copy import deepcopy
from pathlib import Path
import runpy
import shutil
import time
import unittest
from unittest.mock import patch
from uuid import uuid4
import second as s
from second import run,t,p,b02,PR,CR,PARENT,CHILD
from runtime_host import save
from rename import open_view

HOME=run.BASE/"queue-dev"/("r16-b02-"+uuid4().hex[:10])
DEV=HOME/"production"


def seal(q,worker,row,job):
    take=q.take(row)
    host=take/"host"
    host.mkdir(parents=True)
    for name in ("clock.zip","capture_clock.gd"):
        shutil.copyfile(b02.HOST/name,host/name)
    shutil.copyfile(s.clock.worker(),take/"executed.py")
    (host/"override.cfg").write_bytes(b"dummy config")
    save(host/"clock-manifest.json",worker["CLOCK"])
    proof=dict(id=b02.CLOCK_ID,fps=60,pid=21,overlay_sha256=b02.OVERLAY,
               loaded={n:v["patched_sha256"] for n,v in worker["CLOCK"]["scripts"].items()})
    save(take/"clock.json",proof)
    (take/"clock-events.jsonl").write_bytes(b'{"event":"mounted"}\n{"event":"instances"}\n')
    (take/"engine.log").write_bytes(("\n".join(b02.EXPECTED[PARENT])+"\n").encode())
    save(take/"assignment.json",job)
    (take/"record.ogv").write_bytes(b"synthetic")
    desk=dict(pid=21,returncode=0,desktop_closed=True,cleanup_ok=True,desktop_name="fixture")
    save(take/"desktop.json",dict(launch=desk,managed=True))
    terminal=dict(code=0,all_ages=True,start_frame=0,end_frame_exclusive=600,
                  checkpoint_written=True,checkpoint_key="quick-02",
                  end_reference=dict(source="OT",scene="s01_08c4.sob",step="ot-approx:s01_08c4.sob:740"))
    save(take/"terminal.json",terminal)
    profile=take/"roaming"/worker["PROFILE"]
    for rel in s.RELATIVES:
        path=profile/rel
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(("synthetic "+rel).encode())
    identity=b"formal-save-mode/1\ncleared\n1"
    path.write_bytes(identity+b"\n"+s.sha256(identity).hexdigest().encode())
    receipt=dict(status="recorded_review_pending",closed=True,managed=True,job_id=PARENT,
        launcher_sha256=b02.WORKER,package=worker["IDENTITY"],frames_per_second=60,
        terminal=terminal,terminal_sha256=run.digest(take/"terminal.json"),
        desktop=desk,desktop_sha256=run.digest(take/"desktop.json"),
        capture_bytes=9,capture_volume="X",capture_path=str(take/"record.ogv"),
        override_sha256=run.digest(host/"override.cfg"),checkpoint_files=worker["checkpoint_files"](profile,"quick-02"))
    worker["verify_clock"](host,receipt,b02.MANIFEST)
    save(take/"receipt.json",receipt)
    return receipt


class Second(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        s.install()
        cls.live=open_view()
        cls.worker=runpy.run_path(str(s.clock.worker()))
        cls.worker["require_visual"].__globals__["JOBS"]=HOME

    def test_live(self):
        view=s.SecondQueue.__new__(s.SecondQueue)
        view.__dict__.update(self.live.__dict__)
        s.legacy024.check(view)
        for key,item in s.list_jobs().items():
            s.original(view,key,item)
        for key,item in s.scope()["jobs"].items():
            p.correction(item)
            job=p.check_source(view,key,item)
            if key in b02.EXPECTED and key!=CHILD:
                self.worker["require_visual"](job)

    def test_derived(self):
        DEV.mkdir(parents=True)
        q=s.SecondQueue(root=DEV,out=HOME/"x",spill=HOME/"e",lanes=4)
        q.state["batch"]=t.BATCH
        q.selected=(PARENT,CHILD)
        q.selected_keys={PR,CR}
        self.addCleanup(q.cleanup.shutdown)
        jobs={}
        for k in (PARENT,CHILD):
            item=q.plan["jobs"][k]
            jobs[k]=p.check_source(self.live,k,item)
            q.rows[k]=deepcopy(self.live.rows[k])
            shutil.copyfile(item["input"],DEV/"inputs"/(item["sha"]+".json"))
        old=deepcopy(q.state["jobs"])
        for k in s.legacy024.HOLDS:
            self.assertFalse(q.permitted(k))
        with patch.object(p,"check_source",side_effect=lambda _q,key,item:jobs[key]),patch.object(run,"Child") as child:
            child.return_value.process.pid=15
            child.return_value.born=1.25
            child.return_value.start=time.monotonic()
            q.add_repairs()
            q.refresh()
            self.assertEqual(q.ready,{PR})
            self.assertNotIn(CR,q.rows)
            row=q.rows[PR]
            q.launch(PR,row)
            self.assertEqual(child.call_args.args[0][0],s.clock.worker())
            receipt=seal(q,self.worker,row,jobs[PARENT])
            q.active.clear()
            q.finish(PR,0)
            self.assertEqual(row["phase"],"encode",row.get("error"))
            q.refresh()
            self.assertIn(CR,q.ready)
            derived=q.rows[CR]
            new=t.document(DEV/"inputs"/(derived["sha"]+".json"),derived["sha"])
            self.assertNotEqual(jobs[CHILD]["entry"]["seed_files"],new["entry"]["seed_files"])
            changed=deepcopy(jobs[CHILD])
            changed["entry"]["seed_files"]=receipt["checkpoint_files"]
            self.assertEqual(new,changed)
            self.worker["require_visual"](new)
            self.assertRaises((RuntimeError,ValueError),self.worker["require_visual"],jobs[CHILD])
            q.launch(CR,derived)
            self.assertEqual(child.call_args.args[0][0],s.clock.worker())
            self.assertEqual(child.call_args.args[0][2].name,derived["sha"]+".json")
            self.assertEqual(q.state["jobs"],old)
            self.assertEqual(set(q.state["r16_repairs"]),{PR,CR})
            q.active.clear()
            q.finish(CR,1,"controller-restart")
            self.assertEqual(derived["phase"],"failed")
            row["phase"]="rejected"
            self.assertFalse(q.permitted(CR))
            row["phase"]="encode"
            Path(receipt["checkpoint_files"][1]["path"]).write_bytes(b"changed")
            self.assertRaises(RuntimeError,q.check_identity,CR,derived)
            self.assertRaises((RuntimeError,ValueError),self.worker["require_visual"],new)
            self.assertEqual(p.worker(),p.HOST/"worker.py")


if __name__=="__main__":
    print(HOME,flush=True)
    unittest.main(verbosity=2)

