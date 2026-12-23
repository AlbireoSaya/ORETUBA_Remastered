"""Synthetic GPU helper, lock, successful artifact import and successor adoption."""
from contextlib import ExitStack
from pathlib import Path
import sys, time
from uuid import uuid4

import run_primary as p
import encode_surge as gpu
import handoff
import run
from test_seed_recovery import capture
from surge import ALLOWED, BATCH, load_jobs
from run import BASE, read, save, digest


def fake(take):
    assert take.is_relative_to(BASE/"queue-dev")
    if len(sys.argv)==3:
        assert sys.argv[2]=="--retry"
        (take/"retried").touch()
        return
    (take/"encode.lock").touch()
    (take/"production.json").write_text("{}")
    job=read(take/"job.json")
    spec=job["output_segments"][0]
    cut=take/"segments"/spec["id"]
    cut.mkdir(parents=True)
    clip=cut/"clip.mp4"
    clip.write_bytes(b"fake")
    save(cut/"qa.json",dict(qualified=True,clip_sha256=digest(clip)))
    row=dict(id=spec["id"],kind=spec["kind"],path=clip.relative_to(take).as_posix(),
             sha256=digest(clip),qa_sha256=digest(cut/"qa.json"),frames=60,bytes=4,audio_samples=48000)
    save(take/"encode.json",dict(ok=True,segments=[row],pck=job["release_pck_sha256"],
        master_sha256=digest(take/"record.ogv"),production_sha256=digest(take/"production.json")))


def fixture(folder,job):
    (folder/"inputs").mkdir(parents=True)
    take=folder/job["id"]
    capture(take,job)
    assignment=take/"assignment.json"
    sha=digest(assignment)
    (folder/"inputs"/(sha+".json")).write_bytes(assignment.read_bytes())
    receipt=read(take/"receipt.json")
    receipt["terminal"].update(start_frame=0,end_frame_exclusive=60)
    save(take/"terminal.json",receipt["terminal"])
    receipt["terminal_sha256"]=digest(take/"terminal.json")
    save(take/"receipt.json",receipt)
    save(folder/"state.json",dict(jobs={job["id"]:dict(phase="seed",take=job["id"],sha=sha,
        seconds=60, recorded=True,capture_path=str(take/"record.ogv"),receipt_sha256=digest(take/"receipt.json"))}))
    return take


def smoke():
    base=BASE/"queue-dev"/("gpu-bridge-"+uuid4().hex[:10])
    base.mkdir()
    print(base,flush=True)
    p.PROD=gpu.PROD=base/"production"
    p.PROD.mkdir()
    p.SURGE=gpu.SURGE=base/"surge"
    p.REFILL=base/"refill"
    p.BRIDGE=gpu.BRIDGE=base/"bridge"
    p.BRIDGE.mkdir()
    p.verify_gpu()
    assert p.GPU.name=="render-r02.py" and gpu.GPU.name=="render.py"
    p.GPU=gpu.GPU=Path(__file__).resolve()
    try:
        p.verify_gpu()
        raise AssertionError("Unpinned GPU renderer accepted")
    except RuntimeError:
        pass
    p.GPU_SHA=digest(p.GPU)
    p.gpu_busy=lambda:gpu.busy(p.BRIDGE)
    gpu.parent=lambda:dict(jobs={})
    gpu.safe_to_start=lambda *args:True
    source=load_jobs()[ALLOWED[0]]
    take=fixture(p.SURGE,source)
    child=dict(source,id="common-surge-044-048",job_id="common-surge-044-048",surge_entry=False,
               prerequisite=source["id"],predecessor=source["id"],delivers=["common-048"],
               output_segments=[dict(source["output_segments"][0],id="common-048")],
               entry=dict(seed_files=read(take/"receipt.json")["checkpoint_files"]))
    following=fixture(p.REFILL,child)
    save(following/"encode.json",{"ok":False})
    q=p.PrimaryQueue(p.PROD,base/"X",base/"E",lanes=6)
    q.state["batch"]=BATCH
    q.rows["common-002"]=dict(phase="accepted",recorded=True,depends=[])
    calls=[]
    p.verify_complete=lambda folder,report:calls.append(folder)
    with p.exclusive(p.BRIDGE/"bridge.lock"):
        q.import_closed()
        assert q.bridge_wait and source["id"] not in q.rows
        gpu.controller(False)
        assert not gpu.candidates(p.SURGE,gpu.parent(),set())
    with p.exclusive(take/"encode.lock"):
        q.observe_supplement()
        assert not q.bridge_wait and q.deferred and source["id"] not in q.rows
    q.observe_supplement()
    assert calls==[take] and q.rows[source["id"]]["phase"]=="publish"
    assert q.rows[child["id"]]["phase"]=="encode" and q.rows[child["id"]]["encoding_started"]
    q.import_closed()
    assert calls==[take]
    cpu=run.RENDER
    q.encoder="gpu"
    q.launch(child["id"],q.rows[child["id"]])
    worker=q.active.pop(child["id"])
    assert worker.process.wait(timeout=12)==0
    worker.close()
    assert (following/"retried").exists() and run.RENDER==cpu
    save(base/"result.json",dict(controller_lock=True,encoder_lock=True,reuse=True,
         child_retry=True,same_chain=True,synthetic_media=True,gpu_r02_pinned=True))
    print("PASS")


if __name__=="__main__":
    fake(Path(sys.argv[1])) if len(sys.argv)>1 else smoke()
