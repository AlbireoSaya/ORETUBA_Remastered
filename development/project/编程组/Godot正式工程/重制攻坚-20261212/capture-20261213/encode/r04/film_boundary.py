"""Distinguish a delayed disappearance poll from the natural return of a fully rendered film."""
import json
from pathlib import Path
import subprocess

import numpy as np

from qa import FF, decode
from render import need, sha


def confirm(master, film, events, begin, end, report):
    need(report["complete"] and report["end_frame"] == end+1 and report["begin_frame"] == begin["frame"],
         "Film extends beyond retained cut")
    episode = [e for e in events if begin["frame"] <= e["frame"] <= end+1
               and e["event"] in {"movie_begin","movie_return","boundary","movie_gone"}]
    episode = episode[episode.index(begin):]
    need([e["event"] for e in episode]==["movie_begin","movie_return","boundary","movie_gone"],
         "Ambiguous return sequence")
    _, ret, boundary, gone = episode
    need(ret["status"]=="ended" and ret["frame"]==boundary["frame"]==boundary["end_frame_exclusive"]==end
         and gone["frame"]==end+1 and gone["movie_id"]==film.name and gone["reference"]==boundary["reference"]
         and abs(gone["last_position"]-begin["stream_seconds"])<=2/60,
         "No natural return at the precise next-scene boundary")
    return _measure(master,film,begin,end,ret,boundary,gone,report["crop"])


def _measure(master, film, begin, end, ret, boundary, gone, crop):
    info = json.loads(subprocess.check_output([FF.with_name("ffprobe.exe"),"-v","error","-select_streams","v:0",
        "-show_entries","stream=nb_frames,duration","-of","json",film],creationflags=subprocess.CREATE_NO_WINDOW))
    original, = info["streams"]
    frames = int(original["nb_frames"])
    need(frames==ret["frames_submitted"] and abs(float(original["duration"])-(end-begin["frame"])/60)<=2/60,
         "Not all original frames reached the renderer")
    def gray(*args):
        raw = decode(*args,"-an","-fps_mode","passthrough","-threads:v","1","-f","rawvideo")
        return np.frombuffer(raw,dtype=np.uint8).reshape(-1,72,128).astype(float)
    source = gray("-sseof","-0.2","-i",film,"-vf","scale=128:72:flags=area,format=gray")[-1]
    t = max(0,end//60-4)
    vf = (f"fps=60:start_time={t},trim=start_pts={end-1}:end_pts={end+1},setpts=PTS-STARTPTS,"
          f"crop={crop['width']}:{crop['height']}:{crop['x']}:{crop['y']},scale=128:72:flags=area,format=gray")
    last, after = gray("-copyts","-ss",t,"-i",master,"-vf",vf)
    before_delta = float(np.abs(last-source).mean())
    after_delta = float(np.abs(after-source).mean())
    need(before_delta<=2 and after_delta>=12, "Last film picture and new scene not visually separated")
    raw = decode("-i",master,"-map","0:a:0","-af",
        f"atrim=start_sample={(end-1)*800}:end_sample={(end+3)*800},asetpts=N/SR/TB","-ac","2","-f","f32le")
    peaks = np.abs(np.frombuffer(raw,dtype="<f4")).reshape(4,1600).max(axis=1).astype(float).tolist()
    need(peaks[0] < .004, "Last film tick still has material sound")
    return dict(criterion="natural end and immediate next-scene boundary precede the gone poll",
                begin_frame=begin["frame"], end_frame_exclusive=end, poll_frame=gone["frame"],
                next_reference=boundary["reference"], source_video_frames=frames,submitted=ret["frames_submitted"],
                source_duration=float(original["duration"]),last_position=gone["last_position"],
                last_kept_luma_mae=before_delta,first_excluded_luma_mae=after_delta,
                stereo_peak_frames_from_end_minus_one=peaks,checker_sha256=sha(Path(__file__)))


def confirm_story(master, task, terminal, events, part, spec, item):
    """A disappearance poll on the next tick may belong to a different scene.
    Require a real natural return, all original frames, a visible scene change,
    and the exact next visit's first spoken line. Never shift the story start.
    """
    import re
    from anchors import audio, windows
    from qa import MEDIA
    cut = part["start_frame"]
    name = item["id"]
    need(re.fullmatch(r"[0-9a-f]{64}\.mp4",name) and item["end_frame_exclusive"]==cut+1
         and task.get("required_movie",name)==name, "Unexpected predecessor identity or end")
    film = MEDIA/"media"/name[:2]/name
    need(film.resolve()==film and sha(film)==film.stem, "Predecessor source changed")
    start = item["start_frame"]
    begin, = [e for e in events if e["event"]=="movie_begin" and e["frame"]==start and e["movie_id"]==name]
    need(begin.get("resource")==item["resource"] and Path(item["resource"]).name==name
         and begin["stream_seconds"]==item["stream_seconds"], "Predecessor event does not bind this film")
    episode = [e for e in events[events.index(begin):] if e["frame"]<=cut+1 and e["event"] in {
        "movie_begin","movie_return","scene_boundary","boundary","dialogue","movie_gone"}]
    need([e["event"] for e in episode]==["movie_begin","movie_return","scene_boundary","dialogue","movie_gone"],
         "Expected a single terminal film event followed by the first spoken line")
    _, ret, boundary, line, gone = episode
    ref = line["reference"]
    need(ret["status"]=="ended" and ret["frame"]==boundary["frame"]==boundary["start_frame"]==line["frame"]==cut
         and boundary["kept"] is True and gone["frame"]==cut+1 and gone["movie_id"]==name
         and gone["reference"]==ref and ref["source"]+":"+ref["scene"]==spec["scene_key"]
         and all(boundary["reference"][key]==ref[key] for key in ("source","scene","epoch","visit_id"))
         and gone["last_position"]==item["last_position"] and abs(gone["last_position"]-begin["stream_seconds"])<=2/60,
         "Predecessor did not return at the exact retained story visit")
    need(line["voice_active"] and line["voice_path"], "First line lacks a voice identity")
    track, = [v for v in terminal["tracks"] if v["channel"]=="voice" and cut<=v["start"]<=cut+1
              and v["scene"]==ref["scene"] and v["step"]==ref["step"] and v["path"]==line["voice_path"]]
    complete, = [e for e in events if e["event"]=="line_complete" and e["reference"]==ref and e.get("kept")]
    need(track["end"]-1==complete["last_voice_frame"] and track["end"]<=complete["frame"]<part["end_frame_exclusive"]
         and cut<=complete["fully_visible_frame"]<=complete["frame"], "First spoken line not fully retained")
    first = windows(audio(master,cut/60,2),dict(frame=track["start"],voice_path=track["path"]),cut)
    need(first["qualified"], "First story voice does not match captured onset")
    probe = json.loads(subprocess.check_output([FF.with_name("ffprobe.exe"),"-v","error","-select_streams","v:0",
        "-show_entries","stream=width,height","-of","json",film],creationflags=subprocess.CREATE_NO_WINDOW))
    video, = probe["streams"]
    need(video["width"]*9==video["height"]*16, "Unverified film viewport")
    result = _measure(master,film,begin,cut,ret,boundary,gone,dict(width=1280,height=720,x=0,y=120))
    return dict(result,segment=part["id"],film=name,first_line=ref,first_voice=first,complete_frame=complete["frame"])
