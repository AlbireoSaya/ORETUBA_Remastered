"""Exercise real Win32 renaming only on private, newly created test clips."""
from test_delivery import DEV, fake, write
from pathlib import Path
from unittest.mock import patch
import unittest
import json

import rename as m
import named_queue as controller
from binding import run, named as d, t


class Migration(unittest.TestCase):
    def setUp(self):
        root=DEV/self._testMethodName
        self.take,self.dest=fake(root,True)
        (self.take/"encode.lock").touch()
        run.save(self.take/"receipt.json",dict(closed=True,capture_bytes=10,capture_sha256="c"*64))
        q=self.q=controller.NamedQueue(root=root,out=root/"out",spill=root/"spill",
                                      index=root/"plans/index.json")
        self.addCleanup(q.cleanup.shutdown)
        q.state["batch"]=t.BATCH
        q.folders={"X":self.dest.parent,"E":root/"other"}
        for folder in q.folders.values():
            folder.mkdir(exist_ok=True)
            (folder/"batch.id").write_text(t.BATCH)
        f=self.dest/"delivery.json"
        self.meta=d.read(f)
        self.old=f
        self.review=root/"reviews"/(self.take.name+".json")
        review=write(self.review,dict(take=self.take.name,delivery_sha256=d.digest(f),verdict="pass",
                                      reviewer="fixture",evidence="fixture",allow_cleanup=True))
        q.rows["test"]=dict(owner=t.BATCH,volume="X",take=self.take.name,delivery=self.meta,
                            phase="accepted",depends=[],priority=1,title="test",review_sha256=review,
                            delivery_sha256=d.digest(f),receipt_sha256=d.digest(self.take/"receipt.json"),
                            encode_sha256=d.digest(self.take/"encode.json"))
        run.save(q.state_file,q.state)
        self.hashes=[d.digest(path) for path in (self.old,self.review,q.state_file)]
        self.plan=m.scan(q)

    def apply(self):
        return m.migrate(self.q,self.plan["manifest_sha256"])

    def check_indexes(self):
        index=d.read(self.q.root/"delivery-index.json")
        self.assertEqual(len(index),2)
        for folder in self.q.folders.values():
            self.assertEqual(index,d.read(folder/"成片索引.json"))
            playlist=(folder/"分章播放.m3u8").read_text("utf8")
            for movie in index:
                self.assertTrue(Path(movie["path"]).is_file())
                self.assertEqual(Path(movie["path"]).name,d.filename(movie))
                self.assertIn(movie["path"],playlist)

    def test_resume_and_snapshot(self):
        first=self.plan["files"][0]
        m.rename_one(Path(first["source"]),Path(first["target"]),first["sha256"],first["bytes"])
        self.assertEqual(m.scan(self.q)["pending"],1)
        self.assertEqual(self.apply()["renamed"],1)
        self.assertEqual(self.apply()["renamed"],0)
        self.assertEqual(self.hashes,[d.digest(x) for x in (self.old,self.review,self.q.state_file)])
        self.check_indexes()
        self.q.accept_encoded("test",t.BATCH)
        self.q.snapshot()
        self.check_indexes()
        self.assertEqual(d.read(self.q.state_file)["jobs"]["test"]["delivery"],self.meta)
        target=Path(first["target"])
        target.write_bytes(b"x"*first["bytes"])
        self.q.dirty=True
        self.q.snapshot()
        self.assertEqual(d.read(self.q.root/"delivery-index.json"),[])
        self.assertIn("test",self.q.index_errors)

    def test_reclaim_uses_verified_movie(self):
        self.apply()
        row=self.q.rows["test"]
        with patch.object(m.reclaim,"checked_handle",return_value=None) as check:
            released=controller.release(self.q.root,self.dest.parent,row,t.BATCH)
            self.assertEqual(released,0)
            self.assertEqual(check.call_count,3)
            self.assertTrue(all(call.args[1].is_relative_to(self.take) for call in check.call_args_list))
        target=Path(self.plan["files"][0]["target"])
        target.write_bytes(b"bad")
        with patch.object(m.reclaim,"checked_handle",side_effect=AssertionError("unexpected")):
            self.assertRaises(RuntimeError,controller.release,self.q.root,self.dest.parent,row,t.BATCH)

    def test_conflict(self):
        first=self.plan["files"][0]
        target=Path(first["target"])
        target.write_bytes(b"foreign")
        self.assertRaises(RuntimeError,self.apply)
        self.assertEqual(target.read_bytes(),b"foreign")
        self.assertTrue(Path(first["source"]).is_file())

    def test_wrong_hash(self):
        first=self.plan["files"][0]
        self.assertRaises(RuntimeError,m.rename_one,Path(first["source"]),Path(first["target"]),
                          "0"*64,first["bytes"])
        self.assertTrue(Path(first["source"]).is_file())
        self.assertFalse(Path(first["target"]).exists())

    def test_busy(self):
        with m.base.closed_encoder(self.take):
            self.assertRaises(OSError,self.apply)
        self.assertEqual(m.scan(self.q)["pending"],2)

    def test_changed_review(self):
        run.save(self.review,dict(verdict="pass",take=self.take.name))
        self.assertRaises(RuntimeError,self.apply)

    def test_wrong_manifest(self):
        self.assertRaises(RuntimeError,m.migrate,self.q,"0"*64)
        self.assertEqual(m.scan(self.q)["pending"],2)


if __name__=="__main__":
    print(DEV,flush=True)
    controller.install()
    unittest.main(verbosity=2)

