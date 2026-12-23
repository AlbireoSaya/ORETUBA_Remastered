"""Use production metadata read-only and a sealed QA sample. No production child process."""
from pathlib import Path
from contextlib import ExitStack
from copy import deepcopy
import unittest
from unittest.mock import Mock,patch
from uuid import uuid4
import spill_queue as s
s.install()
from spill_queue import G,b,run,media as d
from rename import open_view
from reserve import MODULES
DEV=run.BASE/"queue-dev"/("spill-"+uuid4().hex[:10])
SAMPLE=run.BASE/"codec-dev/encode-spill-r02/j1-codec-spill-99f18ba0873b"
SRC=SAMPLE/"production/takes/common-sample-0123456789"
K=s.FIRST[0]


class Tests(unittest.TestCase):
    def setUp(self):
        root=DEV/self._testMethodName
        root.mkdir(parents=True)
        q=self.q=s.SpillQueue(root=root,out=root/"out",spill=root/"e",lanes=4)
        self.addCleanup(q.cleanup.shutdown)
        self.live=open_view()
        q.state["batch"]=b.t.BATCH
        q.normal=True
        q.pending_plan=False
        q.encoder="gpu"
        q.gpu_slots=2
        q.spill=run.SPILL
        self.x=int(7.49*G)
        self.e=int(31.78*G)
        self.c=ExitStack()
        self.addCleanup(self.c.close)
        for module in MODULES:
            self.c.enter_context(patch.object(module,"free",side_effect=lambda p:self.x if p.anchor==q.root.anchor else self.e))
        self.c.enter_context(patch.object(run.psutil,"virtual_memory",return_value=Mock(available=12*G)))
        self.created=[]
        def child(args,*rest,**kw):
            self.created.append(args)
            return Mock(start=1,born=1234.5,process=Mock(pid=0))
        self.c.enter_context(patch.object(run,"Child",child))

    def test_read_only_real(self):
        q=self.live
        q.rows.update(q.state["r16_repairs"])
        for k in s.ALLOWED:
            r=q.rows[k]
            if r["phase"]!="encode" or r.get("encoding_started"):
                continue
            take=q.take(r)
            self.assertEqual(d.codec.preflight(take),k)
            print(k,take.name,"GiB on E incl delivery",round(2*s.scratch(q,k,r)/G,3),flush=True)
        with self.assertRaises(ValueError):
            d.codec.preflight(q.take(q.rows["common-003"]))

    def setup_codec(self):
        q=self.q
        for key in s.FIRST:
            row=deepcopy(self.live.rows[key])
            self.assertEqual(row["phase"],"encode")
            # Use an independent, empty X test take and a substituted preflight.
            row.pop("external",None)
            q.rows[key]=row
            take=q.take(row)
            take.mkdir()
            (take/"receipt.json").write_text("{}",encoding="utf8")
            row["receipt_sha256"]=run.digest(take/"receipt.json")
            self.c.enter_context(patch.dict(s.ALLOWED,{key:(row["sha"],row["receipt_sha256"])}))
        self.c.enter_context(patch.object(d.codec,"preflight",side_effect=lambda p:next(k for k in s.FIRST if q.rows[k]["take"]==p.name)))
        self.c.enter_context(patch.object(s,"scratch",return_value=4*G))

    def test_primary_and_one_slot(self):
        self.setup_codec()
        q=self.q
        self.x=7*G+s.X_META
        self.e=14*G
        self.x-=1
        q.issue()
        self.assertFalse(self.created)
        self.x+=1
        self.e-=1
        q.issue()
        self.assertFalse(self.created)
        self.e+=1
        q.issue()
        self.assertEqual(self.created,[[d.R05,q.take(q.rows[K]),"--spill"]],q.hold)
        row=q.rows[K]
        self.assertEqual(row["running"]["script_sha256"],d.SHA)
        self.assertEqual(row["e_reserved"],8*G)
        q.issue()
        self.assertEqual(len(self.created),1)
        room=dict(X=self.x,E=self.e)
        q.other_reservations(room)
        self.assertEqual(room["E"],6*G)
        self.assertEqual(q.estimate(row),s.X_META)
        self.assertFalse(q.accepted_chain(row))
        q.finish(K,1)
        self.assertEqual(row["phase"],"failed")

    def test_publish_dispatch(self):
        self.setup_codec()
        q=self.q
        row=q.rows[K]
        file=q.take(row)/"encode.json"
        file.write_bytes(b"{}")
        row.update(phase="publish",size=G,e_spill=d.SHA,encode_sha256=run.digest(file))
        q.issue()
        self.assertEqual(self.created,[[s.HERE/"publisher/deliver.py",q.take(row),q.folders["E"]/row["take"]]],q.hold)
        self.assertEqual(row["running"]["script_sha256"],s.PUB)

    def test_concurrent_capture(self):
        self.setup_codec()
        q=self.q
        self.e=14*G
        q.rows["live"]=dict(phase="capture",running=True,take="live",cap=G,capture_volume="E",
                           capture_path=str(q.root/"empty.ogv"),priority=1,depends=[])
        q.active["live"]=Mock(start=1)
        self.x=8*G-1
        q.issue()
        self.assertFalse(self.created)
        self.e+=G
        q.issue()
        self.assertEqual(len(self.created),1,q.hold)

    def test_duplicate_and_stop(self):
        self.setup_codec()
        q=self.q
        q.rows[K]["encoding_started"]=True
        (q.take(q.rows[s.FIRST[1]])/"STOP").touch()
        q.issue()
        self.assertFalse(self.created)
        (q.root/"DRAIN").touch()
        q.issue()
        self.assertFalse(self.created)

    def test_physical_sample(self):
        # The codec owner's 80-frame test MP4 remains read-only on E. Publish a
        # single new sample into the test home, using an isolated display title.
        self.c.enter_context(patch.dict(d.codec.clip_path.__globals__,JOBS=SAMPLE,E=d.codec.E/SAMPLE.name))
        q=self.q
        dest=q.root/SRC.name
        rows=d.checked(SRC)
        self.assertEqual(rows[0]["frames"],80)
        with patch.object(d,"FOLDER",q.root),patch.object(d.named,"filename",return_value="[共通1] 样片.mp4"),\
                patch.dict(d.named.metadata.__globals__,filename=lambda row:"[共通1] 样片.mp4"):
            d.publish(SRC,dest)
            p=dest/"[共通1] 样片.mp4"
            self.assertEqual(d.named.digest(p),rows[0]["sha256"])
            before=d.named.token(p)
            d.publish(SRC,dest)
            self.assertEqual(before,d.named.token(p))
        bad=dict(rows[0],clip_path=str(p))
        with self.assertRaises(ValueError):
            d.codec.clip_path(SRC,bad)


if __name__=="__main__":
    print(DEV,flush=True)
    unittest.main(verbosity=2)
