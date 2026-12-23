"""python -B -X utf8 encode.py ABSOLUTE_TASK_DIRECTORY
Cut [start,end) on the Movie Maker display clock. No queue or game access.
"""
from pathlib import Path
from fractions import Fraction
import hashlib
import json
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[7]
BIN = ROOT / "临时/全年龄正式分章录制-20261211/发行/工具/ffmpeg-9.1-essentials_build/bin"
FF = BIN / "ffmpeg.exe"
PROBE = BIN / "ffprobe.exe"
BASE = ["-hide_banner", "-nostdin", "-v", "error", "-xerror", "-filter_threads", "1"]
FPS = 60
SPF = 800


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def run(tool, *args):
    result = subprocess.run([tool, *args], capture_output=True, stdin=subprocess.DEVNULL,
                            creationflags=subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    if result.returncode or result.stderr.strip():
        raise RuntimeError(f"{tool.name} exit {result.returncode}: {result.stderr.decode('utf-8','replace')[-2000:]}")
    return result.stdout


def probe(path):
    info = json.loads(run(PROBE, "-v", "error", "-show_streams", "-show_format", "-of", "json", path))
    streams = info["streams"]
    need(len(streams) == 2, "Expected exactly two streams")
    video, = [s for s in streams if s["codec_type"] == "video"]
    sound, = [s for s in streams if s["codec_type"] == "audio"]
    need((video["width"], video["height"], video.get("sample_aspect_ratio", "1:1")) == (1280,960,"1:1"),
         "Unexpected Movie Maker geometry")
    need(int(sound["sample_rate"]) == 48000 and sound["channels"] == 2, "Expected 48 kHz stereo")
    need(int(sound["start_pts"]) == int(video["start_pts"]) == 0, "Nonzero clock origin")
    return info, video, sound


def slots(path, video, output=False):
    rows = run(PROBE, "-v", "error", "-select_streams", "v:0", "-show_entries",
               "packet=pts,size", "-of", "csv=p=0", path)
    packets = [tuple(map(int, row.split(b","))) for row in rows.splitlines()]
    if output:
        packets.sort()  # HEVC decode order may differ from presentation order.
    step = 1 / (FPS * Fraction(video["time_base"]))
    need(packets and packets[0][1] > 0 and step.denominator == 1, "Missing first picture or invalid clock")
    need(all(pts == i * step.numerator for i,(pts,_) in enumerate(packets)), "Non-contiguous 60 Hz video PTS")
    return [size for _,size in packets]


def choose(report):
    attempts = {}
    for name, options in [
        ("hevc_amf", ["-quality","quality","-rc","cqp","-qp_i","19","-qp_p","20"]),
        ("hevc_nvenc", ["-preset","p4","-rc","vbr","-cq","18","-b:v","0"]),
        ("libx265", ["-preset","fast","-crf","18","-x265-params","pools=4:frame-threads=2:log-level=error"]),
    ]:
        profile = ["-c:v",name,*options,"-g","120","-pix_fmt","yuv420p"]
        try:
            run(FF, *BASE, "-f","lavfi","-i","color=s=1280x960:r=60:d=0.1",*profile,"-f","null","-")
        except RuntimeError as error:
            attempts[name] = str(error)
            continue
        report.update(encoder=name, profile=profile, unavailable=attempts)
        return profile
    raise RuntimeError(f"No HEVC encoder passed preflight: {attempts}")


def encode(job, tmp, report):
    take = job/"take.ogv"
    trace = job/"trace.json"
    need(not take.is_symlink() and not trace.is_symlink(), "Unexpected input link")
    source_hash, trace_hash = sha(take), sha(trace)
    data = json.loads(trace.read_bytes())
    start, end = data["start"], data["end"]
    need(type(start) is int and type(end) is int and 0 <= start < end, "Invalid [start,end) frames")
    need(data.get("fps",60) == 60 and data.get("code",0) == 0, "Recorder failure or wrong fps")
    count = end-start
    report.update(start=start,end=end,frames=count,fps=FPS,audio_samples=count*SPF,
                  source_sha256=source_hash,trace_sha256=trace_hash)
    info, video, sound = probe(take)
    report["source_probe"] = info
    need(video["codec_name"] == "theora" and sound["codec_name"] == "vorbis", "Expected Theora/Vorbis")
    sizes = slots(take, video)
    need(end <= len(sizes), "Cut extends beyond recorded display slots")
    report.update(source_frames=len(sizes),held_frames=sizes[start:end].count(0),decoder_threads=1)
    # Empty Theora packets consume timeline slots. Reconstruct BEFORE cutting,
    # including a start inside a hold. Never seek directly to an empty packet.
    vf = ("fps=fps=60:start_time=0:round=near:eof_action=pass,"
          f"trim=start_pts={start}:end_pts={end},setpts=PTS-STARTPTS,"
          "scale=iw:ih:in_range=tv:out_range=tv:in_color_matrix=bt601:out_color_matrix=bt709:"
          "flags=accurate_rnd+full_chroma_int,format=yuv420p,setsar=1,"
          "setparams=range=limited:color_primaries=bt709:color_trc=bt709:colorspace=bt709")
    af = f"atrim=start_sample={start*SPF}:end_sample={end*SPF},asetpts=N/SR/TB"
    profile = choose(report)
    out = tmp/"clip.mp4"
    run(FF,*BASE,"-threads:v","1","-copyts","-i",take,"-map","0:v:0","-map","0:a:0",
        "-vf",vf,"-af",af,*profile,"-fps_mode","passthrough","-tag:v","hvc1",
        "-colorspace","bt709","-color_primaries","bt709","-color_trc","bt709","-color_range","tv",
        "-c:a","aac","-b:a","192k","-ar","48000","-map_metadata","-1",
        "-movflags","+faststart+write_colr","-video_track_timescale","60000","-movie_timescale","60000",out)
    result, v, a = probe(out)
    result["format"]["filename"] = str(job/"clip.mp4")
    report["ffprobe"] = result
    need(v["codec_name"] == "hevc" and v["pix_fmt"] == "yuv420p" and a["codec_name"] == "aac",
         "Unexpected output codecs")
    need(Fraction(v["avg_frame_rate"]) == FPS and int(v["nb_frames"]) == count, "Frame count or rate mismatch")
    need(Fraction(v["time_base"])*int(v["duration_ts"])*FPS == count, "Video duration mismatch")
    samples = Fraction(a["time_base"])*int(a["duration_ts"])*48000
    need(samples == count*SPF, f"Audio samples {samples} vs {count*SPF}")
    encoded = slots(out,v,True)
    need(len(encoded) == count and all(encoded), "Output picture coverage mismatch")
    run(FF,*BASE,"-threads:v","2","-i",out,"-map","0:v:0","-map","0:a:0","-f","null","-")
    need(source_hash == sha(take) and trace_hash == sha(trace), "Input changed during encoding")
    report.update(sha256=sha(out),bytes=out.stat().st_size,duration_seconds=count/FPS)
    out.rename(job/"clip.mp4")


def main():
    need(len(sys.argv) == 2, "Expected one absolute task directory")
    job = Path(sys.argv[1])
    need(job.is_absolute() and job.is_dir() and job.resolve() == job, "Expected absolute local task directory")
    receipt = job/"encode.json"
    need(not receipt.exists() and not (job/"clip.mp4").exists(), "Refusing to replace existing output")
    report = {"ok":False,"script_sha256":sha(Path(__file__))}
    with tempfile.TemporaryDirectory(dir=job,prefix="encode-") as directory:
        tmp = Path(directory)
        try:
            encode(job,tmp,report)
            report["ok"] = True
        except Exception as error:
            report["error"] = str(error)
            raise
        finally:
            path = tmp/"encode.json"
            path.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
            path.rename(receipt)
    print(report["encoder"], report["frames"], report["sha256"])


if __name__ == "__main__":
    main()

