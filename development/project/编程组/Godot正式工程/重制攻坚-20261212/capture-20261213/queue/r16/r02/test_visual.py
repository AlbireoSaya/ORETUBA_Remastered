"""Fake child processes, real assignments and immutable packages. No live writes."""
from copy import deepcopy
from unittest.mock import patch,Mock
import shutil
import time
import unittest
from uuid import uuid4
import manage
import visual as v
import pins
from visual import p,t,run
from rename import open_view
from runtime_host import save

DEV=run.BASE/"queue-dev"/("r16-visual-"+uuid4().hex[:10])
REGULAR="common-033"
SELECTED=[*pins.EXPECTED,REGULAR]


def synthesize(q,k,row,job):
    module=v.clock if k in pins.EXPECTED else p
    take=q.take(row)
    host=take/"host"
    host.mkdir(parents=True)
    for name in ("clock.zip","capture_clock.gd"):
        shutil.copyfile(module.HOST/name,host/name)
    shutil.copyfile(module.worker(),take/"executed.py")
    manifest=t.document(p.HOST/"test-01.json")["clock"]
    visual={}
    if module is v.clock:
        manifest.update(id=pins.CLOCK_ID,autoload_sha256=pins.AUTOLOAD,overlay_sha256=pins.OVERLAY)
        manifest["scripts"][pins.DATA["resource"]]=dict(original_sha256=pins.DATA["original_sha256"],
                                                      patched_sha256=pins.DATA["candidate_sha256"])
        lines=pins.EXPECTED[k]
        (take/"engine.log").write_bytes(("\n".join(lines)+"\n").encode())
        visual["visual_events"]=dict(engine_sha256=run.digest(take/"engine.log"),hits=lines)
    save(host/"clock-manifest.json",manifest)
    assert run.digest(host/"clock-manifest.json")==module.MANIFEST
    save(take/"clock.json",dict(id=module.CLOCK_ID,fps=60,pid=21,overlay_sha256=module.OVERLAY,
        loaded={n:s["patched_sha256"] for n,s in manifest["scripts"].items()}))
    (take/"clock-events.jsonl").write_bytes(b'{"event":"mounted"}\n{"event":"instances"}\n')
    manifest.update(manifest_sha256=module.MANIFEST,proof_sha256=run.digest(take/"clock.json"),
                    events_sha256=run.digest(take/"clock-events.jsonl"))
    save(take/"assignment.json",job)
    (take/"record.ogv").write_bytes(b"synthetic")
    desk=dict(pid=21,returncode=0,desktop_closed=True,cleanup_ok=True,desktop_name="fixture")
    save(take/"desktop.json",dict(launch=desk,managed=True))
    terminal=dict(code=0,all_ages=True,start_frame=0,end_frame_exclusive=600)
    save(take/"terminal.json",terminal)
    receipt=dict(status="recorded_review_pending",closed=True,managed=True,job_id=k,
         launcher_sha256=module.WORKER,package={"Wingless.pck":p.checks.PCK},frames_per_second=60,
         capture_clock=manifest,terminal=terminal,desktop=desk,desktop_sha256=run.digest(take/"desktop.json"),
         capture_bytes=9,capture_volume="X",capture_path=str(take/"record.ogv"),**visual)
    save(take/"receipt.json",receipt)
    return receipt


class Visual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        manage.install(0,0,True,SELECTED)
        manage.guard.check_version()
        assert manage.guard.COMMAND[4]==str(v.HERE/"resume_safe.py")
        cls.live=open_view()

    def setUp(self):
        home=DEV/self._testMethodName
        home.mkdir(parents=True)
        self.q=q=v.VisualQueue(root=home,out=home/"x",spill=home/"e",lanes=9)
        self.addCleanup(q.cleanup.shutdown)
        q.state["batch"]=t.BATCH
        q.normal=True
        q.encoder="gpu"
        q.gpu_slots=2
        q.selected=SELECTED
        q.selected_keys={p.PREFIX+k for k in SELECTED}
        self.jobs={}
        for k in SELECTED:
            item=q.plan["jobs"][k]
            self.jobs[k]=p.check_source(self.live,k,item)
            q.rows[k]=deepcopy(self.live.rows[k])
            shutil.copyfile(item["input"],home/"inputs"/(item["sha"]+".json"))
        source=patch.object(p,"check_source",side_effect=lambda _,key,item:self.jobs[key])
        source.start()
        self.addCleanup(source.stop)
        q.add_repairs()
        q.ready.update(q.selected_keys)
        q.pending_plan=False

    def test_mixed(self):
        q=self.q
        with patch.object(run,"Child") as child:
            child.return_value.process.pid=15
            child.return_value.born=1.25
            child.return_value.start=time.monotonic()
            for k in SELECTED:
                key=p.PREFIX+k
                row=q.rows[key]
                q.launch(key,row)
                self.assertEqual(child.call_args.args[0][0],(v.clock if k in pins.EXPECTED else p).worker())
                self.assertEqual(p.WORKER,p.PINS["worker.py"])
                q.active.clear()
                receipt=synthesize(q,k,row,self.jobs[k])
                q.finish(key,0)
                self.assertEqual(row["phase"],"encode",row.get("error"))
                q.launch(key,row)
                self.assertEqual(child.call_args.args[0][0],p.checks.GPU)
                self.assertEqual(row["attempts"]["encode"],run.LIMIT)
                q.active.clear()
                if k in pins.EXPECTED:
                    take=q.take(row)
                    (take/"engine.log").write_bytes(b"J1_RETAIN unrelated\n")
                    receipt["visual_events"]["engine_sha256"]=run.digest(take/"engine.log")
                    self.assertRaises(RuntimeError,pins.check_log,k,take,receipt)
                    self.assertRaises(RuntimeError,v.verify_clock,q,row)
                q.finish(key,1,"controller-restart")
                self.assertEqual(row["phase"],"failed")
        state=run.read(q.state_file)
        self.assertEqual(set(state["jobs"]),set(SELECTED))
        self.assertEqual(set(state["r16_repairs"]),q.selected_keys)

    def test_prioritize(self):
        q=self.q
        q.rows["ordinary"]=dict(phase="capture",attempts={},depends=[],title="control",priority=-5000,
                                  cap=100,seconds=1,sha="a"*64)
        q.ready.add("ordinary")
        with patch.object(q,"launch") as launch,patch.object(run,"free",return_value=100*run.G),\
             patch.object(run.psutil,"virtual_memory",return_value=Mock(available=25*run.G)):
            q.issue()
            self.assertIn(launch.call_args.args[0],q.selected_keys)
            for k in q.selected_keys:
                q.rows[k]["cap"]=120*run.G
            q.issue()
            self.assertEqual(launch.call_args.args[0],"ordinary")
            for k in SELECTED:
                self.assertFalse(q.permitted(k))


if __name__=="__main__":
    print(DEV)
    unittest.main(verbosity=2)

