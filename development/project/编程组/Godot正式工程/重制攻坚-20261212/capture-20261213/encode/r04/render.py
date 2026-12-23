"""Render a closed J1 take. All new files live under this take, never in old release jobs."""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import sys
import types
import uuid

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve()
CODE = HERE.parent.parent if HERE.parent.name == "r04" else HERE.parent
ROOT = CODE.parents[6]
sys.path.insert(1,str(CODE))
sys.path.insert(2,str(CODE.parent / "take"))
from media_path import capture_path
JOBS = ROOT / "临时/翼重制攻坚-20261212/J1"
OLD = ROOT / "临时/全年龄正式分章录制-20261211"
DIST = OLD / "发行"
PCK = "d672a5c286a76c03b1ed06f9b0f2664348140b9da8bd6283218303b84a0c8814"
ENGINE = "a66792add151d7de73b1299c4a934d52f074c47180e0de04bc2f42298070b904"
WARNINGS = "71c94f444e930fb37e505de64f0586f5d865c80233e1546069a3d77d9a66f2a2"


def need(value, reason):
    if not value:
        raise ValueError(reason)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def local(path):
    need(path.is_absolute() and path.resolve() == path and path.is_relative_to(JOBS) and path != JOBS,
         f"Expected a direct J1 path: {path}")
    return path


def save(path, obj):
    temp = path.with_name(uuid.uuid4().hex + ".tmp")
    temp.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    temp.rename(path)  # On Windows this fails closed if the receipt already exists.


def stopped(job):
    need(not (job / "STOP").exists(), "STOP requested")


def chapter_master(job, receipt=None):
    record = local(job / "receipt.json")
    r = read(record) if receipt is None else receipt
    source = capture_path(job, r)
    if source.parent != job:
        need(not (job/"record.ogv").exists(), "Duplicate X/E masters")
    return source


def engine(job):
    # This take owns its X scratch. A recorded E file is read-only and
    # must equal the unique path already verified by the capture host.
    # Timeline, visual clearance, logs and alternate WAVs remain on X.
    worker = DIST / "encode.py"
    code = worker.read_bytes()
    need(hashlib.sha256(code).hexdigest() == ENGINE and sha(DIST / "scan_visual_warnings.py") == WARNINGS,
         "Legacy encoder or visual preflight changed")
    line = b'(ROOT/"' + "缓冲".encode() + b'").resolve(strict=True)'
    need(code.count(line) == 1, "Unrecognised worker scratch binding")
    lib = types.ModuleType("j1_release_worker")
    lib.__file__ = str(worker)
    lib.JOB = job
    lib.SOURCE = chapter_master(job) if (job/"receipt.json").exists() else local(job/"take.ogv")
    for old, new in ((line,b"JOB"),
                     (b"master.is_relative_to(scratch)",b"master == SOURCE"),
                     (b"validate_visual(master.parent,data,",b"validate_visual(JOB,data,"),
                     (b"validate_audio(master.parent,master,",b"validate_audio(JOB,master,")):
        need(code.count(old)==1, "Unrecognised release worker binding")
        code = code.replace(old,new)
    lib.SOURCE_SHA = sha(HERE)
    sys.path.insert(0, str(DIST))
    try:
        exec(compile(code, str(worker), "exec"), vars(lib))
    finally:
        sys.path.pop(0)
    # Theora's trailing empty packets have original PTS but no decoded
    # successor. fps reconstructs interior holds, not the trailing ones.
    # Only extend through verified, consecutive empty source packets.
    original_slots, clock = lib.slots, lib.display_clock
    lib.tail = 0

    def slots(path, video):
        rows = original_slots(path, video)
        if video["codec_name"] == "theora":
            lib.tail = next(i for i, packet in enumerate(reversed(rows)) if int(packet["size"]) > 0)
        return rows

    def display_clock(seek=""):
        return clock(seek) + (f",tpad=stop_mode=clone:stop={lib.tail}" if lib.tail else "")

    lib.slots = slots
    lib.display_clock = display_clock
    run = lib.pipe_log

    def checked(args, path):
        stopped(job)
        run(args, path)
        stopped(job)
    lib.pipe_log = checked
    return lib


def diagnostic(job):
    path = local(job / "trace.json")
    t = read(path)
    need(t["take"] in ("A", "B") and t["pck"] == PCK and t["code"] == 0
         and t["fps"] == 60 and t["all_ages"] is True, "Invalid diagnostic capture")
    start, end = t["start"], t["end"]
    need(type(start) is type(end) is int and 0 <= start < end <= t["closed_frame"], "Bad cut")
    need(sha(local(job / "take.ogv")) == t["movie_sha256"]
         and sha(local(job / "timeline.jsonl")) == t["timeline_sha256"]
         and sha(local(job / "desktop.json")) == t["desktop_sha256"], "Diagnostic input changed")
    return {"closed": True, "release_pck_sha256": PCK, "master": "take.ogv",
            "capture_sha256": t["movie_sha256"], "timeline_sha256": t["timeline_sha256"],
            "trace_sha256": sha(path), "diagnostic_only": True,
            "segments": [{"id": "diag-" + t["take"].lower(), "kind": "story",
                          "start_frame": start, "end_frame_exclusive": end}]}


def encode(job, proof, segment, dest, lib, threads, work):
    master = local(job / proof["master"]) if proof.get("diagnostic_only") else chapter_master(job)
    need(master == lib.SOURCE and job / proof["master"] == master, "Conflicting master path")
    spec = {"master": str(master), "capture_sha256": proof["capture_sha256"], "segment": segment}
    save(work / "input.json", spec)
    orig = sys.argv
    try:
        sys.argv = [lib.__file__, str(work / "input.json"), str(work), "--threads", str(threads)]
        lib.main()
    finally:
        sys.argv = orig
    clip = work / "sealed.mp4"
    summary = read(work / "encoded.json")
    info = lib.probe(clip)
    v, a = (lib.stream(info, key) for key in ("video", "audio"))
    count = summary["frames"]
    need(len(info["streams"]) == 2 and int(v["start_pts"]) == int(a["start_pts"]) == 0
         and int(v["nb_frames"]) == count and int(v["duration_ts"]) * Fraction(v["time_base"]) * 60 == count,
         "Output clocks disagree")
    lib.pipe_log(["-xerror", "-v", "error", "-threads:v", "2", "-i", clip, "-map", "0:v:0",
                  "-map", "0:a:0", "-f", "null", "NUL"], work / "decode.log")
    need(sha(job / "timeline.jsonl") == proof["timeline_sha256"] and read(job / "production.json") == proof,
         "Timeline or cut changed while encoding")
    if proof.get("diagnostic_only"):
        need(sha(job / "trace.json") == proof["trace_sha256"], "Trace changed")
    else:
        need(sha(job/"receipt.json") == proof["runtime_receipt_sha256"] and chapter_master(job)==master,
             "Capture location changed")
    final = dest / "clip.mp4"
    info["format"]["filename"] = str(final)
    summary.update(capture_path=str(master), source_final_hold_slots=lib.tail, ok=True, encoder="libx264", passes=2, fps=60, start=segment["start_frame"],
                   end=segment["end_frame_exclusive"], bytes=summary["size_bytes"], source_sha256=proof["capture_sha256"],
                   held_frames=summary["native_hold_packets"], decoder_threads=1, script_sha256=lib.SOURCE_SHA,
                   trace_sha256=proof.get("trace_sha256"), pck=PCK, ffprobe=info,
                   path=final.relative_to(job).as_posix(), work=work.relative_to(job).as_posix())
    stopped(job)
    need(sha(HERE)==lib.SOURCE_SHA,"Renderer source changed during encoding")
    if proof.get("diagnostic_only"):
        clip.rename(final)
        save(dest / "encode.json", summary)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("take", type=Path)
    parser.add_argument("--threads", type=int, choices=range(1,7), default=3)
    parser.add_argument("--retry", action="store_true")
    parser.add_argument("--only", help="Retry this chapter ID and verify other successes")
    args = parser.parse_args()
    job = local(args.take)
    need(job.is_dir(), "Need a closed recording directory")
    stopped(job)
    import msvcrt
    with local(job/"encode.lock").open("a+b") as lock:
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        render(job,args)


def render(job, args):
    lib = engine(job)
    receipt = local(job/"encode.json")
    if args.retry and receipt.exists() and read(receipt).get("ok") is True:
        report = read(receipt)
        if (job/"receipt.json").exists():
            from chapter import verify_complete
            verify_complete(job,report)
        else:
            proof = diagnostic(job)
            need(proof == read(local(job/"production.json")) and report["trace_sha256"] == proof["trace_sha256"]
                 and sha(local(job/"clip.mp4")) == report["sha256"], "Diagnostic inputs or result changed")
        print("Existing complete output verified",flush=True)
        return
    need(not (job/"clip.mp4").exists(), "Existing clip lacks a reusable receipt")
    work = job / ("encode-" + uuid.uuid4().hex[:12])
    work.mkdir()
    if args.retry and receipt.is_file() and read(receipt).get("ok") is False:
        local(receipt).rename(work / "previous-failure.json")
    need(not receipt.exists() and not (job / "clip.mp4").exists(), "Refusing to replace previous result")
    try:
        if (job / "receipt.json").exists():
            from chapter import render_all
            return render_all(job, args, lib, work)
        need(not args.only, "--only requires chapter output")
        proof = diagnostic(job)
        fixed = local(job / "production.json")
        if fixed.exists():
            need(read(fixed) == proof, "Sealed inputs changed")
        else:
            save(fixed, proof)
        report = encode(job, proof, proof["segments"][0], job, lib, args.threads, work)
    except Exception as err:
        if not receipt.exists():
            save(receipt, {"ok": False, "error": str(err), "work": work.name})
        raise
    print(report["encoder"], report["frames"], report["sha256"], flush=True)


if __name__ == "__main__":
    main()
