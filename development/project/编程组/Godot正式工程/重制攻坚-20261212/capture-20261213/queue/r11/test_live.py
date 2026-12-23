"""Offline checks. No production directory creation, ticket write, encoder or process launch."""
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4
import json
import time
import unittest

import controller as c
from controller import LiveQueue, run, t, base, runtime
import manage

DEV = run.BASE/"queue-dev"/("r11-"+uuid4().hex[:10])
DEV.mkdir()


class Offline(unittest.TestCase):
    def setUp(self):
        self.root = DEV/self._testMethodName
        self.root.mkdir()
        self.q = self.queue()
        self.calls = []
        def child(args,*a,**kw):
            self.calls.append(args)
            return SimpleNamespace(process=SimpleNamespace(pid=987654),born=1,start=time.monotonic()-30)
        mock = patch.object(run,"Child",child)
        mock.start()
        self.addCleanup(mock.stop)

    def queue(self):
        q = LiveQueue(root=self.root,out=self.root/"out",spill=self.root/"spill",
                      index=self.root/"plans/index.json")
        q.state["batch"] = t.BATCH
        q.encoder = "gpu"
        q.gpu_slots = 2
        q.pending_plan = False
        self.addCleanup(q.cleanup.shutdown)
        return q

    def test_frozen_versions(self):
        manage.install(100,200)
        guard = manage.guard
        guard.check_version()
        self.assertEqual(guard.START,(100,200))
        self.assertEqual(guard.INITIAL,guard.COMMAND)
        self.assertNotIn("--retry",guard.COMMAND)
        self.assertEqual(guard.TARGET,manage.HERE/"resume_safe.py")
        self.assertIs(guard.Policy,manage.stable.Policy)
        self.assertRaises(RuntimeError,self.q.recover,[t.ROUTE])

    def test_ticket_contract(self):
        key = t.ROUTE
        data = dict(t.draft(key),action="approved_retry",approved_by="/root")
        path = t.inbox(self.q,key)
        path.parent.mkdir()
        path.write_text("{}",encoding="utf8")
        def inspect(d):
            with patch.object(c.Path,"read_bytes",return_value=json.dumps(d).encode()):
                return t.read_ticket(self.q,key)
        self.assertEqual(inspect(data)[0],data)
        for k in data.keys()|{"extra"}:
            self.assertRaises(RuntimeError,inspect,{**data,k:"wrong"})
        self.assertRaises(RuntimeError,t.unique,[("job",key),("job","other")])

    def test_real_bindings_read_only(self):
        q = LiveQueue.__new__(LiveQueue)
        q.root = run.PROD
        q.state = run.read(q.root/"state.json")
        q.rows = q.state["jobs"]
        q.active = {}
        q.encoder = "gpu"
        q.index = run.BASE/"routes-dev/alternate-r01/plans/index.json"
        q.ready = {t.ROUTE}
        q.pending_plan = False
        q.folders = {d:folder/("批次-"+t.BATCH) for d,folder in (("X",run.OUT),("E",run.SPILL))}
        with patch.object(base,"closed_encoder",lambda p:nullcontext()):
            for key in t.KNOWN:
                row = q.rows[key]
                request = t.draft(key)
                if row["phase"]!="failed" or row["take"]!=request["take"]:
                    self.skipTest("Production has moved beyond the original failure fixtures")
                result = t.validate(q,key,row,request,launch=True)
                if key==t.ROUTE:
                    self.assertEqual(result[0].stem,t.PLAN)
                    self.assertEqual(run.dependencies(result[1]),["common-015-seed-174","common-016-alt-175"])
                self.assertRaises(RuntimeError,t.validate,q,key,dict(row,invalidated_by="test"),request)
                self.assertRaises(RuntimeError,t.validate,q,key,row,dict(request,evidence_sha256="0"*64))
        # Changing the predecessor in RAM cannot make an obsolete seed valid.
        q.rows["common-015-seed-174"]["receipt_sha256"]="0"*64
        self.assertRaises(RuntimeError,t.validate,q,t.ROUTE,q.rows[t.ROUTE],t.draft(t.ROUTE))

    def staged(self,key):
        q = self.q
        ticket = t.draft(key)
        stage = ticket["stage"]
        row = dict(phase="failed",failed_stage=stage,encoding_started=True,attempts={stage:2},
                   error="initial error",sha=t.OLD[key],take=ticket["take"],priority=1,
                   owner=t.BATCH,seconds=20,title=key,depends=[])
        q.rows[key] = row
        q.take(row).mkdir()
        q.ready.add(key)
        marker = "offline-only"
        candidate = None
        if key==t.ROUTE:
            path = run.BASE/"routes-dev/alternate-r01/plans"/(t.PLAN+".json")
            candidate = path,run.read(path)
        for mock in (patch.object(t,"validate",return_value=candidate),
                     patch.object(t,"read_ticket",return_value=(ticket,marker))):
            mock.start()
            self.addCleanup(mock.stop)
        q.approve(key,ticket,marker)
        self.assertEqual(q.state["approved_retries"][key]["old"],row)
        return ticket,marker

    def test_capture_restart(self):
        q = self.q
        key = t.ROUTE
        old = self.staged(key)[0]["take"]
        with patch.object(run,"planned_path",lambda p,v:p/"record.ogv"):
            q.launch(key,q.rows[key])
        self.assertNotEqual(old,q.rows[key]["take"])
        self.assertEqual(self.calls[0][2].stem,t.PLAN)
        self.assertEqual(q.rows[key]["attempts"]["capture"],2)
        restarted = self.queue()
        with patch.object(run,"still_alive",return_value=False):
            restarted.recover([])
        self.assertEqual(restarted.rows[key]["phase"],"failed")
        self.assertTrue(restarted.state["approved_retries"][key]["spent"])
        self.assertRaises(RuntimeError,restarted.approve,key,t.draft(key),"new")
        self.assertEqual(len(self.calls),1)

    def test_rate_and_interruption(self):
        key = t.RATE
        q = self.q
        self.staged(key)
        q.launch(key,q.rows[key])
        self.assertEqual(self.calls[0],[t.RATE_SCRIPT,q.take(q.rows[key]),"--retry"])
        self.assertEqual(base.GPU.name,"render-r02.py")
        self.assertTrue(run.read(q.state_file)["approved_retries"][key]["spent"])
        del q.active[key]
        q.finish(key,1,"资源保护")
        self.assertEqual(q.rows[key]["phase"],"failed")
        self.assertRaises(RuntimeError,q.approve,key,t.draft(key),"changed")
        self.assertEqual(len(self.calls),1)

    def test_clearance_same_take_and_stopped(self):
        key = "common-197"
        q = self.q
        ticket,_ = self.staged(key)
        stop = self.root/"STOP"
        stop.touch()
        q.launch(key,q.rows[key])
        self.assertEqual(self.calls,[])
        stop.rename(self.root/"old-marker")
        q.launch(key,q.rows[key])
        self.assertEqual(self.calls[0],[base.GPU,q.take(q.rows[key]),"--retry"])
        self.assertEqual(ticket["take"],q.rows[key]["take"])

    def test_withdraw(self):
        key = "common-232-alt-585"
        q = self.q
        self.staged(key)
        with patch.object(t,"read_ticket",side_effect=FileNotFoundError):
            q.launch(key,q.rows[key])
        self.assertEqual(q.rows[key]["phase"],"failed")
        self.assertNotIn(key,q.state["approved_retries"])
        self.assertEqual(self.calls,[])

    def test_lane_release(self):
        q = self.q
        for i,stage in enumerate(("encode","publish","publish","encode")):
            key = "clip-"+str(i)
            q.rows[key] = dict(phase=stage,take=key,priority=i,seconds=80,attempts={},size=100,
                               title=key,depends=[])
            q.take(q.rows[key]).mkdir()
        q.rows["clip-0"]["running"] = {"pid":123}
        q.active["clip-0"] = SimpleNamespace(start=time.monotonic()-90)
        q.ensure_folder = lambda path:None
        with patch.object(c.psutil,"virtual_memory",return_value=SimpleNamespace(available=12*run.G)), \
                patch.object(run,"free",return_value=40*run.G), \
                patch.object(runtime.resume,"free",return_value=40*run.G):
            with patch.object(run,"free",return_value=5*run.G):
                q.publish_free_lane()
                self.assertFalse(self.calls)
            for key in ("clip-1","clip-2"):
                q.issue()
                q.issue()
                self.assertEqual(set(q.active),{"clip-0",key})
                self.assertEqual(self.calls[-1][0].name,"deliver.py")
                del q.active[key]
                q.rows[key].pop("running")
                q.rows[key]["phase"]="review"
            q.issue()
            self.assertEqual(set(q.active),{"clip-0","clip-3"})
            self.assertEqual(len(self.calls),3)
            self.assertEqual(self.calls[-1][0],base.GPU)

    def test_drain(self):
        key = "common-197"
        self.staged(key)
        (self.root/"DRAIN").touch()
        self.q.launch(key,self.q.rows[key])
        self.assertTrue(self.q.draining)
        self.assertFalse(self.calls)


if __name__=="__main__":
    print(DEV,flush=True)
    runtime.install()
    unittest.main(verbosity=2)

