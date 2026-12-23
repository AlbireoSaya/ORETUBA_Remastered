"""No engine, media encoder, production locks or writes. Tiny fixtures only."""
from pathlib import Path
from uuid import uuid4
from unittest.mock import patch,Mock
from types import SimpleNamespace
from copy import deepcopy
from contextlib import ExitStack
import json,unittest
import manage
manage.install(0,0,True,[])
import bgm70 as b
from bgm70 import run,e,c,x,f
from reserve import MODULES
b.base.install()
b.install_policy(b.Default,b.WINDOW)
DEV=run.BASE/"queue-dev"/("music-"+uuid4().hex[:10])
DEV.mkdir()
K=b.base.LAST
SAMPLE=b.HOST/"mix01"
EX=(ValueError,RuntimeError,KeyError,TypeError,AssertionError)
live=run.read(run.PROD/"state.json")
view=SimpleNamespace(root=run.PROD,state=live,plan=e.p.catalogue(),rows=live["jobs"]|live["r16_repairs"],take=lambda r:run.PROD/"takes"/r["take"])


def doc(path,data):
    run.save(path,data)
    return run.digest(path)


class Test(unittest.TestCase):
    def test_history(self):
        self.assertEqual(b.check()["pending"],[])
        self.assertEqual(len(b.LEGACY),101)
        old=live["jobs"][K]
        self.assertNotIn("capture_bgm",e.p.verify_clock(view,old))
        self.assertRaises(EX,b.ordinary,view,dict(old,clock_worker=b.WORKER))
        self.assertRaises(EX,b.ordinary,view,dict(old,receipt_sha256="c"*64))
        self.assertRaises(EX,b.ordinary,view,dict(old,sha="d"*64))
        self.assertRaises(EX,b.ordinary,view,dict(old,take=K+"-0123456789"))
        self.assertRaises(EX,c.media.codec.preflight,view.take(old))
        for row in live["r16_repairs"].values():
            e.p.verify_clock(view,row)
        job=run.read(view.take(old)/"assignment.json")
        c.template(view,K,job)
        self.assertEqual(c.media.codec.WORKER,b.legacy.WORKER)
        with patch.object(b,"LEGACY",{}):
            self.assertRaises(EX,b.ordinary,view,old)
            self.assertRaises(EX,b.ordinary,view,dict(old,clock_worker=b.WORKER))

    def test_empty_host(self):
        folder=b.HOST/"mount01"
        fixture=run.read(folder/"fixture-only.json")
        self.assertEqual(b.host.verify_bgm(folder,fixture)["routes"],0)

    def test_guard(self):
        g=manage.guard
        g.check_version()
        self.assertEqual(g.COMMAND[5:],f.ARGS)
        self.assertEqual(g.TARGET,b.HERE/"resume_safe.py")
        self.assertEqual(g.PINNED[b.worker()],b.WORKER)
        self.assertTrue(g.room_ok((12,5)))
        self.assertFalse(g.room_ok((11,5)))
        self.assertFalse(g.room_ok((12,4)))
        with patch.dict(b.PINS,{"clock.zip":"0"*64}):
            self.assertRaises(EX,e.p.worker)
        print("guard files",len(g.PINNED))

    def test_simulated_new(self):
        # Reuse a real plan only inside the synthetic root. Treat this one key
        # as a future job. No workers ever start, even if the assertion fails.
        root=DEV/"production"
        root.mkdir()
        (root/"LANES").write_text("2")
        q=b.Default(root=root,out=DEV/"out",spill=DEV/"spill",lanes=2)
        self.addCleanup(q.cleanup.shutdown)
        q.normal=True
        q.state["batch"]=c.t.BATCH
        q.encoder="gpu"
        q.gpu_slots=2
        q.spill=run.SPILL
        q.ready={K}
        q.pending_plan=False
        src=view.take(live["jobs"][K])/"assignment.json"
        job=run.read(src)
        self.assertFalse(q.permitted(K))
        q.register(src,job)
        self.assertNotIn(K,q.rows)
        prev=c.template
        with ExitStack() as stack:
            stack.enter_context(patch.object(b,"LEGACY",{k:v for k,v in b.LEGACY.items() if k!=K}))
            stack.enter_context(patch.object(c,"template",lambda q,k,j:prev(view,k,j)))
            stack.enter_context(patch.object(e,"template",c.template))
            for mod in MODULES:
                stack.enter_context(patch.object(mod,"free",return_value=48*x.G))
            stack.enter_context(patch.object(run.psutil,"virtual_memory",return_value=Mock(available=12*x.G)))
            child=stack.enter_context(patch.object(run,"Child",return_value=Mock(start=0,born=0,process=Mock(pid=0))))
            q.rows[b.base.ALT]=deepcopy(live["jobs"][b.base.ALT])
            q.register(src,job)
            self.assertTrue(q.permitted(K))
            self.assertFalse(q.permitted("common-076"))
            self.assertFalse(q.permitted("repair-"+K))
            (root/"STOP").touch()
            q.issue()
            child.assert_not_called()
            (root/"STOP").rename(root/"was-stopped")
            q.issue()
            self.assertIn(K,q.active,q.hold)
            r=q.rows[K]
            take=q.take(r)
            self.assertEqual(child.call_args.args[0],[b.worker(),"--job",root/"inputs"/(r["sha"]+".json"),"--out",take])
            self.assertEqual(r["running"]["script_sha256"],b.WORKER)
            self.assertEqual(r["clock_worker"],b.WORKER)
            self.assertEqual(r["capture_volume"],"X")
            self.assertEqual(child.call_count,1)
            self.fake_take(q,r,take,job)
            with patch.dict(r,{"clock_worker":b.legacy.WORKER}):
                self.assertRaises(EX,q.valid_result,r)
            q.valid_result(r)
            self.assertEqual(r["phase"],"encode")
            q.active.clear()
            r.pop("running")
            doc(root/"state.json",q.state)
            codec=c.media.codec
            stack.enter_context(patch.object(codec,"JOBS",DEV))
            stack.enter_context(patch.dict(codec.admission.__globals__,JOBS=DEV,E=DEV/"fake-E"))
            stack.enter_context(patch.object(codec,'preflight',codec.admission.__globals__['preflight']))
            stack.enter_context(patch.object(codec,'preflight',b.checked_preflight(codec)))
            self.assertEqual(codec.preflight(take),K)
            self.assertEqual(x.source(q,K,r),take/"record.ogv")
            self.assertEqual(codec.WORKER,b.legacy.WORKER)
            self.check_rejections(q,r,take,codec)
            print("synthetic capture + GPU dispatch",K,child.call_count)

    def fake_take(self,q,r,take,job):
        (take/"host").mkdir(parents=True)
        for name in ("clock.json","clock-events.jsonl","host/clock-manifest.json","host/override.cfg","host/clock.zip","host/capture_clock.gd"):
            (take/name).write_bytes((SAMPLE/name).read_bytes())
        (take/"executed.py").write_bytes(b.worker().read_bytes())
        doc(take/"job.json",job)
        doc(take/"assignment.json",job)
        (take/"engine.log").write_text("fixture")
        (take/"record.ogv").write_bytes(b"test")
        receipt=run.read(SAMPLE/"synthetic-receipt.json")
        receipt["terminal"].update(all_ages=True,code=0)
        launch=receipt["desktop"]
        launch.update(cleanup_ok=True,desktop_closed=True,returncode=0,desktop_name="synthetic")
        receipt.update(job_id=K,launcher_sha256=b.WORKER,frames_per_second=60,
            package={"Wingless.pck":x.checks.PCK},managed=True,closed=True,status="recorded_review_pending",
            terminal_sha256=doc(take/"terminal.json",receipt["terminal"]),
            desktop_sha256=doc(take/"desktop.json",dict(launch=launch,managed=True)),
            timeline_sha256=doc(take/"timeline.jsonl",{}),capture_volume="X",capture_bytes=4,
            capture_path=str(take/"record.ogv"))
        doc(take/"receipt.json",receipt)

    def check_rejections(self,q,r,take,codec):
        orig=run.read(take/"receipt.json")
        def reject(rec):
            # Even with the new receipt SHA registered, underlying evidence must agree.
            r["receipt_sha256"]=doc(take/"receipt.json",rec)
            doc(q.state_file,q.state)
            self.assertRaises(EX,b.ordinary,q,r)
            self.assertRaises(EX,codec.preflight,take)
        bad=deepcopy(orig)
        del bad["capture_bgm"]
        reject(bad)
        for edit in (dict(linear=1.0),dict(routes=0),dict(id="old"),dict(events_sha256="1"*64)):
            reject(dict(orig,capture_bgm=dict(orig["capture_bgm"],**edit)))
        reject(dict(orig,launcher_sha256=b.legacy.WORKER))
        reject(dict(orig,override_sha256="7"*64))
        reject(dict(orig,capture_clock=dict(orig["capture_clock"],id=b.legacy.CLOCK_ID)))
        logs=take/"clock-events.jsonl"
        lines=[json.loads(l) for l in logs.read_bytes().splitlines()]
        np_index=next(i for i,line in enumerate(lines) if line.get("channel")=="np:bgm:0")
        self.assertTrue(any(line.get("channel")=="np:bgm:1" for line in lines))
        for index,edit in ((np_index,dict(bus="J1Music70")),(np_index,dict(channel="np:voice:24")),
                           (np_index,dict(channel="np:se:4")),(2,dict(pid=42)),(3,dict(channel="voice")),(3,dict(bus="Master")),(-1,dict(event="lost"))):
            modified=deepcopy(lines)
            modified[index].update(edit)
            logs.write_bytes(b"".join(json.dumps(v).encode()+b"\n" for v in modified))
            rec=deepcopy(orig)
            rec["capture_clock"]["events_sha256"]=rec["capture_bgm"]["events_sha256"]=run.digest(logs)
            reject(rec)
        logs.write_bytes((SAMPLE/"clock-events.jsonl").read_bytes())
        r["receipt_sha256"]=doc(take/"receipt.json",orig)
        with patch.dict(r,episode_origin="unapproved"):
            doc(q.state_file,q.state)
            self.assertRaises(EX,codec.preflight,take)
        doc(q.state_file,q.state)
        self.assertEqual(codec.preflight(take),K)
        q.pending_plan=False
        q.ready.clear()
        q.issue()
        self.assertIn(K,q.active,q.hold)
        self.assertEqual(r["x_encoder"],x.XCODE)
        self.assertEqual(r["running"]["script_sha256"],x.XCODE)
        self.assertEqual(run.Child.call_args.args[0][0],x.checks.GPU)
        self.assertEqual(run.Child.call_count,2)
        (q.root/"DRAIN").touch()
        q.issue()
        self.assertTrue(q.blocked())
        (take/"STOP").touch()
        self.assertRaises(EX,codec.preflight,take)


if __name__=="__main__":
    print(DEV,flush=True)
    unittest.main(verbosity=2)
