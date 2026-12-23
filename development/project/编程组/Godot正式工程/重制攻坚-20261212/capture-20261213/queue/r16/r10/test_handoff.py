"""Recover the sample at each stage and bind r15's index to an isolated published byte copy."""
from test_spill import Tests as Base,DEV,d,s,run,b,SAMPLE,SRC
import unittest
from unittest.mock import patch


class TestRoundTrip(Base):
    def test_recovery(self):
        self.c.enter_context(patch.dict(d.codec.clip_path.__globals__,JOBS=SAMPLE,E=d.codec.E/SAMPLE.name))
        q=self.q
        q.take=lambda row:SRC
        folder=q.folders["E"]
        self.assertTrue(folder.is_relative_to(DEV))
        q.ensure_folder(folder)
        self.c.enter_context(patch.object(d,"FOLDER",folder))
        def title(part):
            return "[共通1] QA.mp4"
        self.c.enter_context(patch.object(d.named,"filename",title))
        self.c.enter_context(patch.dict(d.named.metadata.__globals__,filename=title))
        self.c.enter_context(patch.object(s.named_queue.named,"filename",title))
        k="common-sample"
        row=q.rows[k]=dict(phase="encode",take=SRC.name,owner=b.t.BATCH,recorded=True,
            receipt_sha256=run.digest(SRC/"receipt.json"),e_spill=d.SHA,depends=[],running=dict(start=run.now(),log='isolated.log'),
            attempts={"encode":1})
        q.finish(k,None,"controller-restart")
        self.assertEqual(row["phase"],"publish",row.get("error"))
        row["volume"]="E"
        d.publish(SRC,folder/SRC.name)
        row["running"]=dict(start=run.now(),log='isolated.log')
        row["attempts"]["publish"]=1
        q.finish(k,None,"controller-restart")
        self.assertEqual(row["phase"],"review",row.get("error"))
        expected=folder/SRC.name/"[共通1] QA.mp4"
        self.assertEqual(s.named_queue.bound(q,k,row,full=True),{"sample-1":expected})
        self.assertFalse(q.accepted_chain(row))
        raw=dict(row["delivery"]["segments"][0],job=k,take=SRC.name)
        movies,errors=s.named_queue.projected(q,[raw],{})
        self.assertFalse(errors)
        self.assertEqual(movies[0]["path"],str(expected))
        expected.rename(folder/SRC.name/"moved-by-test.mp4")
        movies,errors=s.named_queue.projected(q,[raw],{})
        self.assertTrue(errors)
        self.assertFalse(movies)


if __name__=="__main__":
    print(DEV,flush=True)
    suite=unittest.TestSuite([TestRoundTrip("test_recovery")])
    raise SystemExit(not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful())
