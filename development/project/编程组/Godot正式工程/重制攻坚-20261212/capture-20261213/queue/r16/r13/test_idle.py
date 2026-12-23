"""Offline metadata and Windows lock tests. No disposition or production writes."""
from contextlib import ExitStack
from copy import deepcopy
from unittest.mock import patch
from uuid import uuid4
import json
import unittest
import idle as m
from idle import e,old,run,media
import media_path

DEV=run.BASE/"queue-dev"/("idle-"+uuid4().hex[:10])
K="common-038"
TAKE=K+"-0123456789"


def save(f,data):
    f.parent.mkdir(parents=True,exist_ok=True)
    with f.open("xb") as fp:
        fp.write(data if isinstance(data,bytes) else json.dumps(data).encode())
    return run.digest(f)


class Tests(unittest.TestCase):
    def test_chain(self):
        s=old.verified_state(m.ROOT)
        for k in sorted(e.CLOSED|set(e.FIX)):
            print(k,m.lineage(s,k,s["jobs"][k],None))
        s["jobs"]["common-024"]["failed_stage"]="capture"
        with self.assertRaises(RuntimeError):
            m.lineage(s,"common-036",s["jobs"]["common-036"],None)

    def fixture(self):
        stack=ExitStack()
        self.addCleanup(stack.close)
        temp=DEV/self._testMethodName
        root=temp/"production"
        clip_dir=temp/"encoder"
        dest=temp/"published"
        take=root/"takes"/TAKE
        master=temp/"masters"/TAKE/"record.ogv"
        clip=clip_dir/TAKE/"segments"/K/"clip.mp4"
        segment=take/"segments"/K
        stack.enter_context(patch.multiple(m,ROOT=root,DEST=dest,lineage=lambda *args:4))
        stack.enter_context(patch.object(media.base,"FOLDER",dest))
        stack.enter_context(patch.object(run,"PROD",root))
        stack.enter_context(patch.object(media_path,"SPILL",temp/"masters"))
        stack.enter_context(patch.object(media.codec,"E",clip_dir))
        stack.enter_context(patch.dict(media.codec.clip_path.__globals__,E=clip_dir))
        stack.enter_context(patch.object(e.s.v,"ordinary",return_value={}))
        stack.enter_context(patch.object(e,"template",return_value=None))
        msha=save(master,b'isolated dummy master')
        csha=save(clip,b'isolated dummy clip')
        t_sha=save(take/"timeline.jsonl",b'{}')
        src=dict(job_id=K,release_pck_sha256=e.b.checks.PCK,delivers=[K],output_segments=[dict(id=K,kind="story",title="共通38 样本")])
        job_sha=save(take/"job.json",src)
        save(take/"assignment.json",src)
        rsha=save(take/"receipt.json",dict(job_id=K,capture_sha256=msha,capture_volume="E",capture_path=str(master),
                  capture_bytes=master.stat().st_size,timeline_sha256=t_sha))
        psha=save(take/"production.json",{})
        qa=save(segment/"qa.json",dict(qualified=True,clip_sha256=csha,picture=dict(qualified=True),
                                       mix=dict(qualified=True),amf_script_sha256=media.SHA))
        cut=dict(id=K,kind="story",start_frame=0,end_frame_exclusive=60)
        part=dict(path=f"segments/{K}/clip.mp4",clip_volume="E",clip_path=str(clip),frames=60,bytes=clip.stat().st_size,
                  sha256=csha,audio_samples=48000,video_avg_bps=4_000_000,audio_avg_bps=192000,qa_sha256=qa)
        common=dict(ok=True,script_sha256=media.SHA,production_sha256=psha,master_sha256=msha)
        save(segment/"encode.json",dict(common,segment=cut,encoder="h264_amf",video_target_bps=4_000_000,
              audio_target_bps=192000,fps=60,geometry=[1920,1080,320,60,1280,960],**part))
        esha=save(take/"encode.json",dict(common,pck=e.b.checks.PCK,failures=[],segments=[part|cut]))
        save(clip_dir/TAKE/"owner.json",media.codec.owner(take))
        dest.mkdir()
        media.base.publish(take,dest/TAKE)
        doc=run.read(dest/TAKE/"delivery.json")
        dr=run.digest(dest/TAKE/"delivery.json")
        ticket=dict(take=TAKE,verdict="pass",reviewer="offline test",evidence="synthetic",delivery_sha256=dr,allow_cleanup=True)
        sha=save(root/"reviews"/(TAKE+".json"),ticket)
        row=dict(phase="review",episode_origin=e.TAG,episode_spill=e.TAG,e_spill=media.SHA,owner=e.t.BATCH,
                 recorded=True,sha=job_sha,clock_worker=media.codec.WORKER,take=TAKE,capture_volume="E",capture_path=str(master),
                 receipt_sha256=rsha,volume="E",encode_sha256=esha,delivery=doc,delivery_sha256=dr)
        state=dict(batch=e.t.BATCH,jobs={K:row},r16_repairs={})
        return state,sha,clip,master,dest/TAKE/doc["segments"][0]["path"]

    def test_evidence(self):
        state,digest,clip,master,movie=self.fixture()
        before=deepcopy(state)
        with ExitStack() as evidence:
            files,approved,_=m.plan(state,K,digest,evidence)
            self.assertEqual([f[0] for f in files],[master,clip])
            self.assertEqual(approved["phase"],"accepted")
            with ExitStack() as scratch:
                self.assertEqual(len(m.handle_all(scratch,files)),2)
            with movie.open("rb"):
                self.assertTrue(movie.exists())
            with self.assertRaises(PermissionError):
                with movie.open("r+b"): pass
        self.assertEqual(before,state)
        self.assertTrue(all(p.is_file() for p in (movie,master,clip)))
        with clip.open("rb"),ExitStack() as stack,self.assertRaises(OSError):
            m.handle_all(stack,files)
        with self.assertRaises(RuntimeError):
            m.plan(state,K,"1"*64,None)
        with movie.open("ab") as f:
            f.write(b'changed')
        with self.assertRaises(RuntimeError):
            m.plan(state,K,digest,None)

    def test_denials(self):
        state,digest,*_=self.fixture()
        for change in ({"phase":"failed"},{"phase":"rejected"},{"running":True},{"episode_spill":"foreign"},
                       {"episode_origin":"legacy"},{"review_error":"bad"},{"volume":"X"},{"take":"../common-038"},
                       {"e_spill":"r05"},{"released_bytes":1},{"clock_worker":"legacy"}):
            s=deepcopy(state)
            s["jobs"][K].update(change)
            with self.assertRaises(RuntimeError):
                m.row_for(s,K)
        for bad in ["common-002","common-015","common-024","common-033","common-049","common-060","common-061","repair-common-033"]:
            with self.assertRaises(RuntimeError):
                m.row_for(state,bad)
        state["r16_repairs"]["repair-common-024"]=dict(running=True)
        with self.assertRaises(RuntimeError):
            m.row_for(state,K)

    def test_old_master(self):
        state,digest,clip,master,movie=self.fixture()
        row=state["jobs"].pop(K)
        row.pop("episode_origin")
        k="common-017"
        row.update(take=k+"-1234567890")
        state["jobs"][k]=row
        with self.assertRaises(RuntimeError):
            m.row_for(state,k)
        row["sha"],row["receipt_sha256"]=media.codec.ALLOWED[k]
        self.assertIs(m.row_for(state,k),row)
        self.assertIn(k,m.CLOSED)


if __name__=="__main__":
    print(DEV)
    unittest.main(verbosity=2)
