"""Production AMF dispatcher with r03 rate isolation and verified multi-cut reuse."""
from pathlib import Path
import hashlib
import runpy
import sys
import re

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve()
R03=HERE.with_name("render-r03.py")
EXPECTED="8e2ab7781f8956cb216d5678b3c74acf057f45bf826a8470e58180ab3918d96a"
SCOPE=("id","kind","start_frame","end_frame_exclusive")
SUMMARY=("path","sha256","bytes","frames","qa_sha256","video_avg_bps","audio_avg_bps","audio_samples")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(value,message):
    if not value:
        raise ValueError(message)


SELF=digest(HERE)
check(digest(R03)==EXPECTED,"Unreviewed AMF retry dependency")
baseline=runpy.run_path(str(R03))


def verified_segments(core,job,report):
    """Check all existing cuts before any encoder invocation under the take lock."""
    local,read,sha=core.local,core.read,core.sha
    proof_file=local(job/"production.json")
    proof=read(proof_file)
    master=core.chapter_master(job)
    check(report["production_sha256"]==sha(proof_file) and proof["closed"] is True
          and report["master_sha256"]==proof["capture_sha256"]
          and report["pck"]==proof["release_pck_sha256"]==core.PCK
          and report["capture_path"]==str(master)
          and master==job/proof["master"],"Capture binding differs on retry")
    commands={p["id"]:p for p in proof["segments"]}
    rows=report["segments"]
    completed={r["id"] for r in rows}
    pending=[r["id"] for r in report["failures"]]
    check(len(commands)==len(proof["segments"]) and len(rows)==len(completed)
          and len(pending)==len(set(pending)) and not completed.intersection(pending)
          and completed.union(pending)==set(commands)
          and report["ok"] is (not pending),"Ambiguous completed/failed segment set")
    root=local(job/"segments")
    check(root.is_dir() and {p.name for p in root.iterdir() if p.is_dir()}==completed,
          "Existing sealed folders differ from the previous receipt")
    seals={}
    for row in rows:
        key=row["id"]
        check(re.fullmatch("[a-z0-9][a-z0-9_-]{1,100}",key),"Unsupported prior cut identifier")
        part=commands[key]
        folder=local(root/key)
        clip,encfile,qa=(local(folder/name) for name in ("clip.mp4","encode.json","qa.json"))
        enc,quality=read(encfile),read(qa)
        check(all(row[k]==part[k]==enc["segment"][k] for k in SCOPE)
              and all(row[k]==enc[k] for k in SUMMARY)
              and enc["ok"] is True and quality["qualified"] is True
              and enc["start"]==part["start_frame"] and enc["end"]==part["end_frame_exclusive"]
              and enc["frames"]==enc["end"]-enc["start"] and enc["audio_samples"]==800*enc["frames"]
              and enc["master_sha256"]==quality["master_sha256"]==report["master_sha256"]
              and enc["production_sha256"]==report["production_sha256"] and enc["pck"]==core.PCK
              and enc["path"]==clip.relative_to(job).as_posix() and enc["bytes"]==clip.stat().st_size
              and quality["clip_sha256"]==enc["sha256"]==sha(clip)
              and enc["qa_sha256"]==sha(qa),"Cannot reuse changed cut "+key)
        seals[key]=(enc["sha256"],sha(encfile),enc["qa_sha256"])
    return seals


def setup():
    # r03 binds its own approved r02 engine and, transitively, r04 CPU gates.
    # Only the entry hash changes. The rate policy and media checks do not.
    context=baseline["setup"].__globals__
    context.update(HERE=HERE,SELF=SELF)
    core=baseline["setup"]()
    chapter=sys.modules["chapter"]
    render,save=core.render,chapter.save
    def dispatch(job,args):
        core.stopped(job)
        receipt=core.local(job/"encode.json")
        sealed={}
        check(digest(R03)==EXPECTED and digest(HERE)==SELF,"AMF entry changed")
        if args.retry and (job/"receipt.json").is_file() and receipt.is_file():
            prev=core.read(receipt)
            if "segments" in prev:
                sealed=verified_segments(core,job,prev)
            elif (job/"segments").is_dir():
                check(not any((job/"segments").iterdir()),"Incomplete receipt with sealed cuts")
        def checked_save(path,report):
            if path==receipt:
                check(digest(R03)==EXPECTED and digest(HERE)==SELF,
                      "AMF retry code changed during encoding")
                if sealed:
                    now=verified_segments(core,job,report)
                    check(all(now.get(key)==token for key,token in sealed.items()),
                          "A previously successful segment changed during retry")
            save(path,report)
        chapter.save=checked_save
        try:
            return render(job,args)
        finally:
            chapter.save=save
    core.render=dispatch
    return core


if __name__=="__main__":
    setup().main()
