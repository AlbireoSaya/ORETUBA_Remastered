"""Offline scheduling with synthetic media and simulated X/E reservations only."""
import manage
from pathlib import Path
from types import SimpleNamespace
import time
import unittest
from unittest.mock import patch
from uuid import uuid4

from reserve import OLD, MODULES, G, SpaceQueue, checks, run, runtime, run_fast, scratch, t

DEV = run.BASE/"queue-dev"/("r13-"+uuid4().hex[:10])


class Space(unittest.TestCase):
    def setUp(self):
        root = DEV/self._testMethodName
        root.mkdir(parents=True)
        self.q = q = SpaceQueue(root=root,out=root/"output",spill=root/"spill",lanes=4,index=root/"index.json")
        self.addCleanup(q.cleanup.shutdown)
        q.state["batch"] = t.BATCH
        q.spill = Path("E:/")
        q.encoder,q.gpu_slots,q.pending_plan = "gpu",2,False
        q.ensure_folder = lambda folder:None
        self.x,self.e = 16*G,32*G
        def free(path):
            return self.e if path==q.spill else self.x
        def child(*args,**kwargs):
            return SimpleNamespace(process=SimpleNamespace(pid=987654),born=1,start=time.monotonic()-10)
        for mock in [patch.object(m,"free",free) for m in MODULES] + [
            patch.object(run,"Child",child),patch.object(run_fast.psutil,"virtual_memory",
                                                       return_value=SimpleNamespace(available=12*G))]:
            mock.start()
            self.addCleanup(mock.stop)

    def row(self,k,stage,cap=7*G):
        q=self.q
        job=dict(id=k,job_id=k,scope="common",release_pck_sha256=checks.PCK,
                 max_raster_seconds=9450,max_bytes=cap,scratch_cap_bytes=cap,
                 delivers=[],output_segments=[])
        row=dict(phase=stage,priority=10,title=k,depends=[],cap=cap,seconds=9450,attempts={},wall=10000)
        if stage!="capture":
            job.update(delivers=[k],output_segments=[dict(id=k,kind="story",capture_mbps=4)])
            row.update(take=k+"-abc1234567",owner=t.BATCH,recorded=True,capture_volume="X",size=4*G)
            take=q.take(row)
            take.mkdir()
            master=take/"record.ogv"
            master.write_bytes(b"synthetic")
            run.save(take/"assignment.json",job)
            terminal=dict(frame=3599,closed_frame=3599,fps=60,code=0,all_ages=True,start_frame=400,
                          end_frame_exclusive=3500)
            run.save(take/"terminal.json",terminal)
            media=dict(video=dict(duration_ts=3600,time_base="1/60",r_frame_rate="60/1",width=1280,height=960,
                                  codec_name="theora",start_pts=0,duration="60"),
                       audio=dict(duration_ts=2880000,time_base="1/48000",sample_rate="48000",channels=2,
                                  start_pts=0,duration="60"),format=dict(filename=str(master),duration="60",size="9"))
            receipt=dict(job_id=k,package={"Wingless.pck":checks.PCK},closed=True,managed=True,
                         status="recorded_review_pending",capture_sha256=run.digest(master),
                         terminal=terminal,terminal_sha256=run.digest(take/"terminal.json"),media=media,
                         capture_volume="X",capture_path=str(master),capture_bytes=9,frames_per_second=60,
                         start_frame=400,end_frame_exclusive=3500)
            run.save(take/"receipt.json",receipt)
            row.update(capture_path=str(master),receipt_sha256=run.digest(take/"receipt.json"))
        path=q.root/(k+".json")
        run.save(path,job)
        row["sha"]=run.digest(path)
        path.rename(q.root/"inputs"/(row["sha"]+".json"))
        q.rows[k]=row
        q.ready.add(k)
        return row

    def test_validation(self):
        q=self.q
        seed=self.row("pre","capture")
        self.assertEqual(scratch(q,"pre",seed),0)
        path=q.root/"inputs"/(seed["sha"]+".json")
        run.save(path,dict(run.read(path),delivers=["pre"]))
        self.assertEqual(scratch(q,"pre",seed),OLD(seed))
        seed["sha"]=run.digest(path)
        path.rename(q.root/"inputs"/(seed["sha"]+".json"))
        self.assertEqual(scratch(q,"pre",seed),OLD(seed))
        row=self.row("full","encode")
        self.assertEqual(scratch(q,"full",row),G+75*1_200_000)
        for field,value in (("error","Exit 3"),("external","bad"),("receipt_sha256","f"*64),
                            ("owner","wrong"),("recorded",False),("seed_blocked",True)):
            previous=row.get(field)
            row[field]=value
            self.assertEqual(scratch(q,"full",row),OLD(row))
            row[field]=previous
        path=q.take(row)/"receipt.json"
        receipt=run.read(path)
        receipt["media"]["audio"]["duration_ts"]-=800
        run.save(path,receipt)
        row["receipt_sha256"]=run.digest(path)
        self.assertEqual(scratch(q,"full",row),OLD(row))

    def test_seed_floors(self):
        row=self.row("pre","capture")
        self.x,self.e=6*G-1,13*G
        self.q.issue()
        self.assertFalse(self.q.active)
        self.x,self.e=6*G,13*G-1
        self.q.issue()
        self.assertFalse(self.q.active)
        self.e+=1
        self.q.issue()
        self.assertEqual(row["capture_volume"],"E")
        self.assertIn("pre",self.q.active)

    def test_dual(self):
        self.row("a","encode")
        self.row("b","encode")
        cost=G+75*1_200_000
        self.x=5*G+cost-1
        self.q.issue()
        self.assertFalse(self.q.active)
        self.x=7*G+cost*2-1
        self.q.issue()
        self.assertEqual(len(self.q.active),1)
        self.x+=1
        self.q.issue()
        self.assertEqual(len(self.q.active),2)

    def test_publish_and_capture(self):
        pub=self.row("pub","publish")
        self.row("pre","capture",22*G)
        self.x,self.e=20*G,32*G-1
        self.q.issue()
        self.assertEqual(pub["volume"],"E")
        self.assertEqual(set(self.q.active),{"pub"})
        self.e+=1
        self.q.issue()
        self.assertEqual(set(self.q.active),{"pub","pre"})

    def test_pinned(self):
        pub=self.row("pub","publish")
        pub["volume"]="X"
        self.x,self.e=25*G,80*G
        self.q.issue()
        self.assertEqual(pub["volume"],"X")

    def test_active_master(self):
        self.x,self.e=6*G,22*G
        row=self.row("pre","capture",9*G)
        self.q.issue()
        self.assertEqual(row["capture_volume"],"E")
        pub=self.row("pub","publish")
        self.x,self.e=23*G,35*G
        self.q.issue()
        self.assertEqual(pub["volume"],"X")

    def test_second_lane_publish(self):
        enc=self.row("enc","encode")
        self.x,self.e=20*G,40*G
        self.q.issue()
        pub=self.row("pub","publish")
        self.x=5*G+scratch(self.q,"enc",enc)-1
        self.q.issue()
        self.assertNotIn("pub",self.q.active)
        self.x=30*G
        self.e=60*G
        self.q.issue()
        self.assertEqual(pub["volume"],"E")
        self.assertEqual(set(self.q.active),{"enc","pub"})

    def test_guards(self):
        manage.install(123,456)
        manage.guard.check_version()
        self.assertEqual(manage.guard.COMMAND[4],str(manage.HERE/"resume_safe.py"))
        self.row("pre","capture")
        with patch.object(self.q,"scan",side_effect=RuntimeError("fixture")):
            self.assertRaises(RuntimeError,self.q.issue)
        self.assertTrue(all(m.encode_reserve is OLD for m in MODULES))
        (self.q.root/"DRAIN").touch()
        self.q.issue()
        self.assertFalse(self.q.active)


if __name__=="__main__":
    print(DEV,flush=True)
    runtime.install()
    unittest.main(verbosity=2)

