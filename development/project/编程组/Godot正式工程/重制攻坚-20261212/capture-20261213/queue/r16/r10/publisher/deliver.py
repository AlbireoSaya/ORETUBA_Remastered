"""Verify the two physical copies separately, leaving the r15 filename contract intact."""
from pathlib import Path
from types import SimpleNamespace
import os
import runpy
import sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve()
QUEUE=HERE.parents[3]
R15=QUEUE/"r15/deliver.py"
R05=QUEUE.parent/"encode/gpu/render-r05.py"
SHA="e69aaf69dc4af694a476bd343add249071bda27e9761b02fabf7d8c498c043d3"
import hashlib


def pinned(file,expected):
    if file.resolve(strict=True)!=file or hashlib.sha256(file.read_bytes()).hexdigest()!=expected:
        raise RuntimeError("Changed media dependency "+file.name)
    return SimpleNamespace(**runpy.run_path(str(file)))


named=pinned(R15,"b25ece338d8f358f8fa3a3c97776be8d8520e62aae25bf82885fd7d8c568d6d4")
codec=pinned(R05,SHA)
require=named.require
FOLDER=codec.E.parent/("批次-"+codec.BATCH)


def checked(take,*,published=False):
    # r15 verifies all X metadata, logical filenames, QA, frame and sample counts.
    # The X clip is absent. r05 must prove sole ownership of each actual E clip.
    rows=named.checked(take,published=True)
    root=named.read(take/"encode.json")
    require(root["script_sha256"]==SHA and not root["failures"] and codec.SELF==SHA,
            "Unrecognized E encoder")
    for s in rows:
        folder=take/"segments"/s["id"]
        enc=named.read(folder/"encode.json")
        qa=named.read(folder/"qa.json")
        require(s["kind"]=="story" and s["clip_volume"]=="E" and enc["ok"] is True
                and enc["script_sha256"]==SHA and enc["encoder"]=="h264_amf"
                and enc["video_target_bps"]==4_000_000 and abs(enc["video_avg_bps"]-4_000_000)<=200_000
                and enc["audio_target_bps"]==192000 and enc["fps"]==60
                and enc["geometry"]==[1920,1080,320,60,1280,960]
                and enc["production_sha256"]==root["production_sha256"] and enc["master_sha256"]==root["master_sha256"]
                and qa["amf_script_sha256"]==SHA and qa["picture"]["qualified"] and qa["mix"]["qualified"]
                and all(s[k]==enc[k] for k in ("path","clip_path","clip_volume","sha256","bytes",
                    "frames","audio_samples","video_avg_bps","audio_avg_bps","qa_sha256"))
                and all(s[k]==enc["segment"][k] for k in ("id","kind","start_frame","end_frame_exclusive")),
                "Mixed or changed E encode evidence")
        path=codec.clip_path(take,s)
        require(codec.clip_path(take,enc)==path and named.digest(path)==s["sha256"],"Changed E clip")
    return rows


def publish(take,dest):
    require(dest==FOLDER/take.name and dest.resolve()==dest and codec.tree(FOLDER),
            "Use the registered E batch only")
    rows=checked(take)
    if os.path.lexists(dest):
        named.verify_existing(take,dest,rows)
        return
    meta=named.metadata(take,rows,named.filename)
    stage=FOLDER/(".writing-"+named.uuid4().hex)
    stage.mkdir()
    for source,target in zip(rows,meta["segments"],strict=True):
        path=stage/target["path"]
        require(named.shutil.disk_usage(stage).free>=target["bytes"]+(6<<30),"E delivery headroom")
        with codec.clip_path(take,source).open("rb") as src,path.open("xb") as dst:
            named.shutil.copyfileobj(src,dst,2<<20)
        require(named.plain(path).st_size==target["bytes"] and named.digest(path)==target["sha256"],
                "E copy drift")
    with (stage/"delivery.json").open("x",encoding="utf8") as f:
        named.json.dump(meta,f,ensure_ascii=False,indent=2)
        f.write("\n")
    require(not os.path.lexists(dest) and named.digest(take/"encode.json")==meta["encode_sha256"],
            "Destination or inputs changed")
    stage.rename(dest)


if __name__=="__main__":
    require(len(sys.argv)==3,"Expected E take and destination")
    publish(Path(sys.argv[1]),Path(sys.argv[2]))
