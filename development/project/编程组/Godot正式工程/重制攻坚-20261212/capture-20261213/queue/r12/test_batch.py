"""Synthetic, isolated batch. Never starts a subprocess or writes in production."""
from contextlib import redirect_stderr
from copy import deepcopy
from hashlib import sha256
from io import StringIO
import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from uuid import uuid4

import manage
import draft
from dispatch import BatchQueue, checks, options, base, run, t, ticket_file, runtime


DEV = run.BASE/"queue-dev"/("r12-"+uuid4().hex[:10])
KEY = "common-synthetic"
DEV.mkdir()


def save(path,data):
    run.save(path,data)
    return run.digest(path)


class Offline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        runtime.install()

    def setUp(self):
        self.root = DEV/self._testMethodName
        self.root.mkdir()
        self.q = self.queue()
        self.calls = []
        def child(args,*a,**kw):
            row = run.read(self.q.state_file)["jobs"][KEY]
            assert row["running"]["script_sha256"]==checks.SHA
            self.calls.append(args)
            return SimpleNamespace(process=SimpleNamespace(pid=987654),born=1,start=0)
        for mock in (patch.object(run,"Child",child),patch.object(t,"REVIEW",self.root/"独审")):
            mock.start()
            self.addCleanup(mock.stop)
        self.take = self.root/"takes"/(KEY+"-123abc4567")
        self.take.mkdir()
        self.parts = [dict(id=f"part-{i}",kind="story",start_frame=60*i,end_frame_exclusive=60*(i+1))
                      for i in range(3)]
        self.capture()
        self.done = [self.seal(self.parts[0],checks.R02)]
        self.failed = [self.fail(self.parts[1],"rate"),self.fail(self.parts[2],"visual")]
        self.report()
        self.ticket = ticket_file(self.q,self.row)
        self.ticket.parent.mkdir()
        self.unsigned = checks.request(self.q,KEY,self.row,True)
        self.signed = dict(self.unsigned,action="approved_retry",approved_by="/root")

    def queue(self):
        q = BatchQueue(root=self.root,out=self.root/"out",spill=self.root/"spill",
                       index=self.root/"plans/index.json")
        q.state["batch"] = t.BATCH
        q.encoder = "gpu"
        q.gpu_slots = 2
        q.pending_plan = False
        self.addCleanup(q.cleanup.shutdown)
        return q

    def capture(self):
        p = self.take
        (p/"encode.lock").touch()
        (p/"segments").mkdir()
        self.master = p/"record.ogv"
        self.master.write_bytes(b"synthetic")
        self.sha = run.digest(self.master)
        (p/"timeline.jsonl").write_bytes(b"{}\n")
        (p/"engine.log").write_bytes(b"fake")
        job = dict(job_id=KEY,id=KEY,scope="common",release_pck_sha256=checks.PCK,
                   output_segments=[dict(id=s["id"],kind=s["kind"],capture_mbps=4) for s in self.parts],
                   delivers=[s["id"] for s in self.parts])
        assignment = save(p/"assignment.json",job)
        save(self.root/"inputs"/(assignment+".json"),job)
        terminal = dict(code=0,all_ages=True,start_frame=0,end_frame_exclusive=180)
        desk = dict(managed=True,launch=dict(cleanup_ok=True,desktop_closed=True,returncode=0,
                                            desktop_name="fixture",pid=123))
        receipt = dict(job_id=KEY,closed=True,managed=True,status="recorded_review_pending",terminal=terminal,
                       package={"Wingless.pck":checks.PCK},capture_bytes=self.master.stat().st_size,
                       capture_sha256=self.sha,timeline_sha256=run.digest(p/"timeline.jsonl"),
                       terminal_sha256=save(p/"terminal.json",terminal),desktop_sha256=save(p/"desktop.json",desk))
        token = save(p/"receipt.json",receipt)
        self.proof = dict(closed=True,master="record.ogv",capture_sha256=self.sha,runtime_receipt_sha256=token,
                          job_sha256=save(p/"job.json",job),engine_log_sha256=run.digest(p/"engine.log"),
                          timeline_sha256=receipt["timeline_sha256"],segments=self.parts,release_pck_sha256=checks.PCK)
        self.prod = save(p/"production.json",self.proof)
        self.row = dict(phase="failed",failed_stage="encode",attempts={"capture":1,"encode":2},error="Exit 1",
                        priority=1,seconds=100,depends=[],title=KEY,recorded=True,encoding_started=True,
                        take=p.name,owner=t.BATCH,sha=assignment,receipt_sha256=token,capture_path=str(self.master))
        self.q.rows[KEY]=self.row

    def seal(self,part,script,**extra):
        folder = self.take/"segments"/part["id"]
        folder.mkdir()
        clip = folder/"clip.mp4"
        clip.write_bytes(part["id"].encode())
        digest = run.digest(clip)
        qa = save(folder/"qa.json",dict(qualified=True,master_sha256=self.sha,clip_sha256=digest,
                  picture={"qualified":True},mix={"qualified":True},amf_script_sha256=script))
        detail = dict(path=clip.relative_to(self.take).as_posix(),sha256=digest,bytes=clip.stat().st_size,
                      frames=60,audio_samples=48000,qa_sha256=qa,video_avg_bps=4000000,audio_avg_bps=192000)
        save(folder/"encode.json",dict(detail,ok=True,segment=part,master_sha256=self.sha,
             pck=checks.PCK,production_sha256=self.prod,start=part["start_frame"],end=part["end_frame_exclusive"],
             geometry=[1920,1080,320,60,1280,960],fps=60,video_target_bps=4000000,audio_target_bps=192000,
             encoder="h264_amf",passes=1,script_sha256=script,**extra))
        return {**part,**detail}

    def fail(self,part,kind):
        work = self.take/"encode-deadc0de1234"/part["id"]
        work.mkdir(parents=True)
        save(work/"input.json",dict(master=str(self.master),capture_sha256=self.sha,segment=part))
        if kind=="rate":
            save(work/"bitrate-review.json",dict(target=4000000,tolerance=.05,
                 samples=[[4000000,5522325],[2897330,2902697],[3359214,3363848]]))
            error="Actual video rate 3363848 is outside the 4000000 bps delivery tolerance"
        else:
            fields = {k:self.proof[k] for k in ("engine_log_sha256","timeline_sha256","capture_sha256")}
            fields.update(start_frame=part["start_frame"],end_frame_exclusive=part["end_frame_exclusive"],
                          matched_actions=[1],unresolved_same_visit=[])
            scope=sha256(json.dumps(fields,sort_keys=True,separators=(",",":")).encode()).hexdigest()
            save(work/"source-visual-hold.json",dict(fields,status="needs_visual_review",review_scope_sha256=scope))
            t.REVIEW.mkdir(exist_ok=True)
            common=dict(qualified=True,reviewer="/root/review",review_scope_sha256=scope)
            evidence=save(t.REVIEW/"fixture.json",dict(common,take=str(self.take),segment=part,
                                                       release_pck_sha256=checks.PCK))
            save(self.take/(part["id"]+".visual-clearance.json"),
                 dict(common,evidence_path="独审/fixture.json",evidence_sha256=evidence))
            error=checks.WARNING
        return dict(id=part["id"],error=error,work=work.relative_to(self.take).as_posix())

    def report(self,script=checks.R02):
        save(self.take/"encode.json",dict(ok=not self.failed,failures=self.failed,segments=self.done,
             production_sha256=self.prod,master_sha256=self.sha,script_sha256=script,chapter_sha256=checks.CHAPTER,
             capture_path=str(self.master),pck=checks.PCK))

    def start(self):
        save(self.ticket,self.signed)
        q = self.q
        q.scan()
        self.assertEqual(q.rows[KEY]["phase"],"encode")
        q.launch(KEY,q.rows[KEY])
        self.assertEqual(self.calls,[[checks.GPU,self.take,"--retry"]])
        self.assertEqual(base.GPU.name,"render-r02.py")
        self.assertTrue(run.read(q.state_file)["approved_encodes"][self.take.name]["spent"])

    def repaired(self):
        rate=self.signed["repairs"]["part-1"]
        visual=self.signed["repairs"]["part-2"]
        self.done.append(self.seal(self.parts[1],checks.SHA,previous_qmax_overshoot=dict(
            previous_sha256=self.signed["failure_sha256"],prior_script_sha256=checks.R02,
            prior_work=rate["work"],input_sha256=rate["input_sha256"],review_sha256=rate["evidence_sha256"])))
        self.done.append(self.seal(self.parts[2],checks.SHA,source_visual_preflight=dict(
            status="qualified_visual_review",visual_clearance_sha256=visual["fix_sha256"])))
        self.failed=[]
        self.report(checks.SHA)

    def test_complete(self):
        self.start()
        self.repaired()
        del self.q.active[KEY]
        self.q.finish(KEY,0)
        self.assertEqual(self.q.rows[KEY]["phase"],"publish")
        self.assertEqual(self.q.rows[KEY]["attempts"]["encode"],3)

    def test_receipt_recovery(self):
        self.start()
        self.repaired()
        new=self.queue()
        with patch.object(run,"still_alive",return_value=False):
            new.recover([])
        self.assertEqual(new.rows[KEY]["phase"],"publish")
        self.assertEqual(len(self.calls),1)

    def test_no_refund_after_restart(self):
        self.start()
        new=self.queue()
        with patch.object(run,"still_alive",return_value=False):
            new.recover([])
        new.scan()
        self.assertEqual(new.rows[KEY]["phase"],"failed")
        self.assertEqual(len(self.calls),1)

    def test_changed_prior_after_repair(self):
        self.start()
        self.repaired()
        file=self.take/"segments/part-0/encode.json"
        save(file,dict(run.read(file),tampered=True))
        del self.q.active[KEY]
        self.q.finish(KEY,0)
        self.assertEqual(self.q.rows[KEY]["phase"],"failed")

    def test_bad_seal(self):
        save(self.ticket,self.signed)
        self.q.scan()
        (self.take/"segments/part-0/clip.mp4").write_bytes(b"changed")
        self.q.launch(KEY,self.q.rows[KEY])
        self.assertFalse(self.calls)
        self.assertEqual(self.q.rows[KEY]["phase"],"failed")

    def test_changed_master(self):
        save(self.ticket,self.signed)
        self.q.scan()
        self.master.write_bytes(b"damaged!!")
        self.q.launch(KEY,self.q.rows[KEY])
        self.assertFalse(self.calls)

    def test_incomplete_ticket(self):
        for field in self.signed:
            bad=deepcopy(self.signed)
            bad.pop(field)
            self.assertRaises(RuntimeError,checks.same_request,self.unsigned,bad)
        for field in ("repairs","preserve"):
            bad=deepcopy(self.signed)
            bad[field].pop(next(iter(bad[field])))
            self.assertRaises(RuntimeError,checks.same_request,self.unsigned,bad)
        save(self.ticket,self.unsigned)
        self.q.scan()
        self.assertEqual(self.q.rows[KEY]["phase"],"failed")

    def test_changed_visual(self):
        save(self.ticket,self.signed)
        self.q.scan()
        save(t.REVIEW/"fixture.json",{"qualified":False})
        self.q.launch(KEY,self.q.rows[KEY])
        self.assertFalse(self.calls)

    def test_stop_and_drain(self):
        save(self.ticket,self.signed)
        self.q.scan()
        stop=self.root/"STOP"
        stop.touch()
        self.q.launch(KEY,self.q.rows[KEY])
        stop.rename(self.root/"DRAIN")
        self.q.launch(KEY,self.q.rows[KEY])
        self.assertFalse(self.calls)
        self.assertFalse(self.q.state["approved_encodes"][self.take.name]["spent"])

    def test_withdraw(self):
        save(self.ticket,self.signed)
        self.q.scan()
        self.ticket.rename(self.ticket.with_suffix(".held"))
        self.q.launch(KEY,self.q.rows[KEY])
        self.assertEqual(self.q.rows[KEY],self.row)
        self.assertFalse(self.calls)

    def test_no_repeat_r04_rate(self):
        self.report(checks.SHA)
        self.assertRaises(RuntimeError,checks.request,self.q,KEY,self.row,True)

    def test_prevent_first_repeat(self):
        self.row.update(phase="encode",attempts={"capture":1,"encode":1})
        self.q.launch(KEY,self.row)
        self.assertEqual(self.row["phase"],"failed")
        self.start()
        del self.q.active[KEY]
        self.q.finish(KEY,1,"资源保护")
        self.assertEqual(self.q.rows[KEY]["phase"],"failed")

    def test_later_take_not_blocked(self):
        self.start()
        del self.q.active[KEY]
        self.q.finish(KEY,1,"资源保护")
        self.q.rows[KEY] = dict(self.row,take=KEY+"-2222222222",phase="encode",encoding_started=False)
        self.q.take(self.q.rows[KEY]).mkdir()
        self.q.launch(KEY,self.q.rows[KEY])
        self.assertEqual(self.calls[-1],[checks.GPU,self.q.take(self.q.rows[KEY])])

    def test_wrong_encoder_lock(self):
        save(self.ticket,self.signed)
        with base.closed_encoder(self.take):
            self.q.scan()
            self.assertEqual(self.q.rows[KEY]["phase"],"failed")
        self.q.scan_after=0
        self.q.scan()
        self.assertEqual(self.q.rows[KEY]["phase"],"encode")

    def test_default_renderer(self):
        self.row.update(phase="encode",encoding_started=False)
        (self.take/"encode.json").rename(self.take/"mock-old.json")
        self.q.launch(KEY,self.row)
        self.assertEqual(self.calls,[[checks.GPU,self.take]])

    def test_legacy_boundaries(self):
        for key in checks.FIXED:
            self.assertRaises(RuntimeError,checks.eligible,self.q,key,self.row)
        self.assertEqual(t.draft(t.ROUTE)["fix_sha256"],t.PLAN)
        self.assertEqual(t.draft(t.RATE)["fix_sha256"],t.RATE_SHA)
        self.assertEqual(t.draft("common-197")["fix"],"visual")
        self.assertEqual(t.draft("common-232-alt-585")["fix"],"visual")

    def test_versions_cli(self):
        manage.install(123,456)
        manage.guard.check_version()
        self.assertEqual(manage.guard.START,(123,456))
        self.assertEqual(manage.guard.INITIAL[4],str(manage.HERE/"resume_safe.py"))
        good=manage.guard.INITIAL[5:]
        self.assertEqual(options(good).gpu_slots,2)
        with redirect_stderr(StringIO()):
            for argv in (good+["--retry",KEY],good+["--lanes","4"],good[:-1]+["3"],
                         good+["--encoder","cpu"],["--status","--gpu-slots","1"],["--lanes","8"]):
                self.assertRaises(SystemExit,options,argv)

    def test_real_234_read_only(self):
        key="common-215-234-1"
        q=draft.readonly()
        if q.rows[key]["phase"]!="failed" or q.rows[key]["take"] in q.state.get("approved_encodes",{}):
            self.skipTest("The prior failure has already been resolved")
        ticket=checks.request(q,key,q.rows[key],True)
        self.assertEqual(ticket["failure_sha256"],"f52d76b225e1c0e63b62777f1572cfbb6b66e1d6ba3d9466d63e35b1193fb7be")
        self.assertEqual(ticket["repairs"]["common-234"]["samples"][-1][1],3363848)
        self.assertEqual(ticket["preserve"]["common-215"]["clip_sha256"],
                         "27023419d36d59fd5ca0404eec754b6b3bd7bd11c04959fc07632840056a8e26")


if __name__=="__main__":
    print(DEV,flush=True)
    unittest.main(verbosity=2)

