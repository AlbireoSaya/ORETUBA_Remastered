"""Nine frozen sources and real host checks, scheduler and only synthetic capture proofs."""
from contextlib import ExitStack
from copy import deepcopy
from pathlib import Path
import json
import runpy
import shutil
import unittest
from unittest.mock import patch,Mock
from uuid import uuid4
import manage
KEYS=list(json.loads((Path(__file__).parent/"frozen.json").read_bytes()))
manage.install(0,0,True,["common-193",*KEYS])
from third import ThirdQueue,run,t,p,s,gpu,HOST,FROZEN,EXPECTED,clock,G,verify
from rename import open_view
from runtime_host import save
from reserve import MODULES
ROOT=run.BASE/"queue-dev"/("wave3-"+uuid4().hex[:10])
NEW="repair-common-024"


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.live=open_view()
        cls.worker=runpy.run_path(str(clock.worker()))

    def setUp(self):
        self.c=ExitStack()
        self.addCleanup(self.c.close)
        path=ROOT/self._testMethodName
        path.mkdir(parents=True)
        q=self.q=ThirdQueue(root=path,out=path/"out",spill=path/"sim",lanes=3)
        self.addCleanup(q.cleanup.shutdown)
        q.state["batch"]=t.BATCH
        q.normal=True
        q.selected=tuple(KEYS)
        q.selected_keys={"repair-"+k for k in KEYS}
        q.pending_plan=False
        q.encoder="gpu"
        q.gpu_slots=2
        q.vsync="disable"
        q.spill=run.SPILL
        for k in KEYS:
            src=q.plan["jobs"][k]
            q.rows[k]=deepcopy(self.live.rows[k])
            shutil.copyfile(src["input"],path/"inputs"/(src["sha"]+".json"))
        original=p.check_source
        self.c.enter_context(patch.object(p,"check_source",lambda _,k,it:original(self.live,k,it)))
        self.before=deepcopy(q.state["jobs"])
        q.add_repairs()
        q.ready=set(q.selected_keys)
        self.x=int(7.61*G)
        self.e=int(29.87*G)
        for module in MODULES:
            self.c.enter_context(patch.object(module,"free",side_effect=lambda p:self.x if p.anchor=="X:\\" else self.e))
        self.c.enter_context(patch.object(run.psutil,"virtual_memory",return_value=Mock(available=12*G)))
        self.child=self.c.enter_context(patch.object(run,"Child",return_value=Mock(process=Mock(pid=0),born=0,start=0)))
        self.c.enter_context(patch.object(q,"scan"))

    def test_frozen(self):
        q=self.q
        manage.guard.check_version()
        self.assertEqual(len(q.state["r16_repairs"]),9)
        self.assertEqual(self.before,q.state["jobs"])
        self.assertEqual(self.worker["VISUAL_MARKS"],EXPECTED)
        for k in KEYS:
            job=p.check_source(q,k,q.plan["jobs"][k])
            self.worker["require_visual"](job)
            with self.assertRaises((ValueError,RuntimeError)):
                self.worker["require_visual"](dict(job,title="different"))
            self.assertFalse(q.permitted(k))
            self.assertTrue(q.permitted("repair-"+k))
        self.assertEqual(len(EXPECTED["common-026"]),4)

    def test_main_first_and_reserved_lane(self):
        q=self.q
        key="common-037"
        src=self.live.rows[key]
        row={k:deepcopy(src[k]) for k in ("sha","priority","seconds","wall","cap","depends")}
        row.update(phase="capture",attempts={})
        q.rows[key]=row
        inp=self.live.root/"inputs"/(row["sha"]+".json")
        shutil.copyfile(inp,q.root/"inputs"/inp.name)
        q.ready.add(key)
        q.issue()
        self.assertEqual(set(q.active),{key},q.hold)
        self.assertEqual(self.child.call_args.args[0][0],p.worker())
        q.last_launch=-1e10
        q.issue()
        self.assertEqual(len(q.active),2,q.hold)
        self.assertEqual(self.child.call_args.args[0][0],clock.worker())
        q.active.pop(key)
        q.rows[key]["phase"]="seed"
        q.rows[key].pop("running")
        for _ in range(2):
            q.last_launch=-1e10
            q.issue()
        self.assertEqual(len(q.active),2)
        self.assertTrue(all(k.startswith("repair-") and q.rows[k]["capture_volume"]=="E" for k in q.active))
        self.assertEqual(self.child.call_count,3)

    def test_protect_codec(self):
        q=self.q
        q.ready={NEW}
        q.rows[gpu.FIRST[0]]=deepcopy(self.live.rows[gpu.FIRST[0]])
        self.c.enter_context(patch.object(gpu,"scratch",return_value=4*G))
        self.e=20*G-1
        q.issue()
        self.assertFalse(q.active)
        self.e+=1
        q.issue()
        self.assertIn(NEW,q.active,q.hold)

    def test_hold_and_no_repeat(self):
        q=self.q
        q.lanes=1
        q.issue()
        self.assertFalse(q.active)
        q.lanes=3
        q.ready={NEW}
        q.issue()
        self.assertIn(NEW,q.active,q.hold)
        q.active.clear()
        q.finish(NEW,3)
        q.issue()
        self.assertEqual(q.rows[NEW]["phase"],"failed")
        self.assertEqual(self.child.call_count,1)
        self.assertEqual(self.before,q.state["jobs"])

    def test_clock(self):
        q=self.q
        key="common-026"
        row=q.rows["repair-"+key]
        row.update(owner=t.BATCH,take="repair-common-026-0123456789",clock_worker=clock.WORKER)
        take=q.take(row)
        host=take/"host"
        host.mkdir(parents=True)
        for name in ("clock.zip","capture_clock.gd"):
            shutil.copyfile(HOST/name,host/name)
        shutil.copyfile(clock.worker(),take/"executed.py")
        (host/"override.cfg").write_bytes(b"isolated")
        manifest=self.worker["CLOCK"]
        save(host/"clock-manifest.json",manifest)
        self.assertEqual(run.digest(host/"clock-manifest.json"),clock.MANIFEST)
        save(take/"clock.json",dict(id=clock.CLOCK_ID,fps=60,pid=21,overlay_sha256=clock.OVERLAY,
                    loaded={n:v["patched_sha256"] for n,v in manifest["scripts"].items()}))
        (take/"clock-events.jsonl").write_bytes(b'{"event":"mounted"}\n{"event":"instances"}\n')
        (take/"engine.log").write_text("\n".join(EXPECTED[key])+"\n",encoding="utf8")
        job=p.check_source(q,key,q.plan["jobs"][key])
        save(take/"assignment.json",job)
        save(take/"job.json",job)
        desk=dict(pid=21)
        save(take/"desktop.json",dict(launch=desk,managed=True))
        receipt=dict(job_id=key,launcher_sha256=clock.WORKER,package=self.worker["IDENTITY"],
               frames_per_second=60,desktop=desk,desktop_sha256=run.digest(take/"desktop.json"),
               override_sha256=run.digest(host/"override.cfg"))
        self.worker["verify_clock"](host,receipt,clock.MANIFEST)
        save(take/"receipt.json",receipt)
        row["receipt_sha256"]=run.digest(take/"receipt.json")
        verify(q,row)
        (take/"engine.log").write_text("\n".join(EXPECTED[key][1:]),encoding="utf8")
        with self.assertRaises(RuntimeError):
            verify(q,row)


if __name__=="__main__":
    print(ROOT,flush=True)
    unittest.main(verbosity=2)
