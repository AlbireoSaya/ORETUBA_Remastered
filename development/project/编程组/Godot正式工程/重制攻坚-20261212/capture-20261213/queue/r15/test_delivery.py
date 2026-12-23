"""No production writes. Small isolated fake chapters using unchanged receipt schema."""
import importlib.util
from pathlib import Path
import json
from uuid import uuid4
import sys
import unittest

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("r15_deliver",HERE/"deliver.py")
d = importlib.util.module_from_spec(spec)
spec.loader.exec_module(d)
sys.path.insert(0,str(HERE.parents[1]/"routes"))
from cleared import reduce_jobs, make_jobs, read, HERE as ROUTES, BASE

DEV=BASE/"queue-dev"/("r15-"+uuid4().hex[:10])


def write(path,data):
    with path.open("x",encoding="utf8") as f:
        json.dump(data,f,ensure_ascii=False)
    return d.digest(path)


def fake(root,old=False):
    take=root/"takes/common-a-1234567890"
    take.mkdir(parents=True)
    folder=root/"dest"
    folder.mkdir()
    dest=folder/take.name
    parts=[dict(id="common-001",kind="story",title="共通1 文～我们没有翅膀～"),
           dict(id="main-op-01",kind="op",title="本篇 OP1")]
    rows=[]
    for s in parts:
        sub=take/"segments"/s["id"]
        sub.mkdir(parents=True)
        clip=sub/"clip.mp4"
        clip.write_bytes(s["id"].encode())
        sha=d.digest(clip)
        qa=write(sub/"qa.json",dict(qualified=True,clip_sha256=sha))
        rows.append(dict(id=s["id"],kind=s["kind"],frames=120,path=clip.relative_to(take).as_posix(),
                         bytes=clip.stat().st_size,sha256=sha,qa_sha256=qa,audio_samples=96000))
    job=dict(job_id="test",id="test",release_pck_sha256="b"*64,output_segments=parts,
             delivers=[s["id"] for s in parts])
    write(take/"job.json",job)
    write(take/"assignment.json",job)
    write(take/"receipt.json",dict(capture_sha256="c"*64))
    proof=write(take/"production.json",dict(closed=True))
    write(take/"encode.json",dict(ok=True,segments=rows,pck="b"*64,production_sha256=proof,master_sha256="c"*64))
    if old:
        dest.mkdir()
        meta=d.metadata(take,rows,d.legacy)
        for source,target in zip(rows,meta["segments"]):
            (dest/target["path"]).write_bytes((take/source["path"]).read_bytes())
        write(dest/"delivery.json",meta)
    return take,dest


class Delivery(unittest.TestCase):
    def test_titles(self):
        cat=read(ROUTES/"catalog.json")
        jobs=reduce_jobs(make_jobs(cat),cat)
        parts=[s for j in jobs.values() for s in j["output_segments"]]
        names=[d.filename(s) for s in parts]
        self.assertEqual(len(parts),269)
        self.assertEqual(len({n.casefold() for n in names}),269)
        for name in ("[共通1] 文～我们没有翅膀～.mp4","[共通2] 邂逅～对抗：羽田鹰志～.mp4",
                     "[OP] 本篇1.mp4","[OP] 本篇2.mp4","[共通16] 别扭的早餐（前史分支175）.mp4"):
            self.assertIn(name,names)
        for bad in ("bad","共通1 A/B","共通1 test?","共通1 line\nend"):
            self.assertRaises(RuntimeError,d.filename,dict(kind="story",title=bad))

    def test_fresh(self):
        take,dest=fake(DEV/"fresh")
        d.publish(take,dest)
        receipt=d.digest(dest/"delivery.json")
        self.assertTrue((dest/"[OP] 本篇1.mp4").is_file())
        d.publish(take,dest)
        self.assertEqual(d.digest(dest/"delivery.json"),receipt)
        part=d.read(dest/"delivery.json")["segments"][0]
        (dest/part["path"]).rename(dest/d.legacy(part))
        self.assertRaises(RuntimeError,d.publish,take,dest)

    def test_legacy(self):
        take,dest=fake(DEV/"legacy",True)
        meta=d.read(dest/"delivery.json")
        receipt=d.digest(dest/"delivery.json")
        d.publish(take,dest)
        for part in meta["segments"]:
            (dest/part["path"]).rename(dest/d.filename(part))
            d.publish(take,dest)
        self.assertEqual(receipt,d.digest(dest/"delivery.json"))
        part=meta["segments"][0]
        (take/"segments"/part["id"]/"clip.mp4").rename(take/"held-for-test")
        d.publish(take,dest)
        movie=dest/d.filename(part)
        (dest/part["path"]).write_bytes(movie.read_bytes())
        self.assertRaises(RuntimeError,d.publish,take,dest)
        (dest/part["path"]).rename(dest/"fixture-only")
        movie.write_bytes(b"x"*part["bytes"])
        self.assertRaises(RuntimeError,d.publish,take,dest)


if __name__=="__main__":
    print(DEV,flush=True)
    unittest.main(verbosity=2)

