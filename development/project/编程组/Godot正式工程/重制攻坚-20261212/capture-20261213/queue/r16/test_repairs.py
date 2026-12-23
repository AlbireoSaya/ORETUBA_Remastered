"""Isolated tests. No controller/encoder/game is launched. No production writes."""
from copy import deepcopy
from pathlib import Path
import json
import unittest
from unittest.mock import patch,Mock
from uuid import uuid4
import repairs as r
from repairs import p, run, t, RepairQueue
from rename import open_view
from test_delivery import fake

DEV=run.BASE/"queue-dev"/("r16-"+uuid4().hex[:10])
ARGS="--lanes 9 --vsync disable --encoder gpu --gpu-slots 2".split()


class Tests(unittest.TestCase):
    def test_live_binding_read_only(self):
        q=open_view()
        for k,item in p.catalogue()["jobs"].items():
            p.check_source(q,k,item)
        self.assertRaises(RuntimeError,p.original,q,k,dict(item,receipt_sha256="1"*64))
        allowed=["common-033","common-002","common-010","common-032","common-surge-175-176"]
        args=[x for k in allowed for x in ["--repair",k]]
        self.assertEqual(r.parse(ARGS+args)[0].repair,allowed)
        self.assertTrue(r.parse(ARGS+["--continue-main"]+args)[0].continue_main)
        for bad in ([],args+args,["--repair","common-205"],["--repair","common-surge-153-163"],
                    ["--repair","common-999"]):
            self.assertRaises(RuntimeError,r.parse,ARGS+bad)

    def setUp(self):
        root=DEV/self._testMethodName
        root.mkdir(parents=True)
        self.q=q=RepairQueue(root=root,out=root/"x",spill=root/"e",lanes=2)
        self.addCleanup(q.cleanup.shutdown)
        q.state["batch"]=t.BATCH
        q.encoder="gpu"
        q.gpu_slots=2

    def test_originals_and_scheduling(self):
        q=self.q
        source=open_view()
        q.rows.update(deepcopy(source.rows))
        for k in list(q.rows):
            if q.rows[k].get("running"):
                del q.rows[k]
        old=deepcopy(q.rows)
        q.selected=("common-033",)
        key="repair-common-033"
        q.selected_keys={key}
        job=p.check_source(source,"common-033",q.plan["jobs"]["common-033"])
        with patch.object(p,"check_source",return_value=job):
            q.add_repairs()
            q.add_repairs()
            q.refresh()
            self.assertEqual(q.ready,{key})
            self.assertEqual(set(q.rows)-set(old),{key})
            self.assertEqual(set(q.state["jobs"]),set(old))
            self.assertEqual(set(q.state["r16_repairs"]),{key})
            with patch.object(run,"free",return_value=100*run.G),patch.object(run.psutil,"virtual_memory",
                    return_value=Mock(available=25*run.G)),patch.object(q,"launch") as launch:
                q.issue()
                self.assertEqual([c.args[0] for c in launch.call_args_list],[key])
            for k in q.historical:
                self.assertRaises(RuntimeError,q.launch,k,q.rows[k])
            self.assertRaises(RuntimeError,q.invalidate,["common-002"])
            q.reviews()
            self.assertFalse(q.releasing)
            self.assertTrue(all(q.rows[k]==v for k,v in old.items()))
            q.normal=True
            q.rows[key]["recorded"]=True
            # The real r03 refresh must see only native takes.
            for k,v in q.rows.items():
                if v.get("external"):
                    v["external"]=str(q.root.parent/"first-r01"/v["take"])
            run.save(q.root/"plans/index.json",{"jobs":[]})
            with patch.object(run.subprocess,"run",return_value=Mock(returncode=0)):
                q.refresh()
            successful=run.read(q.root/"successful.json")
            self.assertEqual(len(successful),sum(bool(v.get("recorded")) for v in old.values()))
            self.assertIn(str(q.take(q.rows["common-033"])),successful)
            with patch.object(run,"free",return_value=100*run.G),patch.object(run.psutil,"virtual_memory",
                    return_value=Mock(available=25*run.G)),patch.object(q,"launch") as launch:
                q.issue()
                keys={c.args[0] for c in launch.call_args_list}
                self.assertTrue(keys and not keys.intersection(q.historical))
        (q.root/"DRAIN").touch()
        with patch.object(q,"launch") as launch:
            q.schedule()
            self.assertFalse(launch.called)

    def test_output_filter(self):
        q=self.q
        q.plan={"jobs":{"test":dict(delivers=["common-001","main-op-01"],group="annotation",
                                     receipt_sha256="a"*64)}}
        q.historical={"test"}
        take,dest=fake(q.root/"fixture",True)
        q.folders={"X":dest.parent,"E":q.root/"other"}
        (dest.parent/"batch.id").write_text(t.BATCH)
        meta=run.read(dest/"delivery.json")
        q.rows["test"]=dict(phase="accepted",volume="X",delivery=meta,take=take.name,title="old",priority=1,
                    depends=[],delivery_sha256=run.digest(dest/"delivery.json"),encode_sha256=meta["encode_sha256"])
        q.rows["repair-test"]=dict(q.rows["test"],phase="review",title="retake",repair_of="test")
        prior=deepcopy(q.rows)
        q.snapshot()
        self.assertEqual(q.rows,prior)
        self.assertEqual(run.read(q.root/"delivery-index.json"),[])
        self.assertEqual(run.read(dest.parent/"成片索引.json"),[])
        self.assertEqual((dest.parent/"分章播放.m3u8").read_text().strip(),"#EXTM3U")
        p.archive_indices(q)
        self.assertEqual(len(q.state["r16_indices"]),3)
        q.rows["repair-test"]["phase"]="accepted"
        with patch.object(q,"check_identity"),patch.object(p,"verify_clock"),patch.object(r.previous,"bound"):
            q.dirty=True
            q.snapshot()
        self.assertEqual([i["job"] for i in run.read(q.root/"delivery-index.json")],["test","test"])
        q.dirty=True
        q.snapshot()
        self.assertEqual(run.read(q.root/"delivery-index.json"),[])

    def test_wrong_clock(self):
        q=open_view()
        self.assertRaises((RuntimeError,KeyError),p.verify_clock,q,q.rows["common-033"])


if __name__=="__main__":
    print(DEV,flush=True)
    unittest.main(verbosity=2)

