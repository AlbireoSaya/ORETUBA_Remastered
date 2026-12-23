"""J1 chapter import, fixed-clock media gates, and per-segment retries."""
from collections import Counter
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys

import numpy as np

from render import PCK, OLD, DIST, HERE, chapter_master, local, need, read, sha, save, stopped, encode
from qa import MEDIA, decode, correlation_at_zero
from anchors import audio, windows

FILMS = OLD / "动画音画"
HANDOFF = OLD / "录制/make_handoff.py"
need(sha(HANDOFF) == "a274fae7f3e6517d39419865e6bec08423fb434e5074776999664441ad2f281c",
     "Legacy event matching changed")
MATCH = runpy.run_path(str(HANDOFF))
KEYS = ("id", "kind", "start_frame", "end_frame_exclusive")


def select_frame(events, selector):
    # The callback can observe an earlier chapter-card handoff. Use the
    # recorded physical edge, not the tick that noticed it.
    field = {"boundary": "end_frame_exclusive", "scene_boundary": "start_frame"}.get(selector["event"])
    if field:
        events = [dict(row, frame=row[field]) if row["event"] == selector["event"] and field in row else row
                  for row in events]
    return MATCH["single"](events, selector)


def import_take(job):
    jobfile, receipt, terminal, timeline, log = (
        local(job / name) for name in ("job.json", "receipt.json", "terminal.json",
                                       "timeline.jsonl", "engine.log"))
    task, r, t = map(read, (jobfile, receipt, terminal))
    master = chapter_master(job,r)
    need(r["status"] == "recorded_review_pending" and r["closed"] is True and r["terminal"] == t
         and t["code"] == 0 and t["all_ages"] is True and t.get("fps",60) == 60
         and r["package"]["Wingless.pck"].lower() == task.get("release_pck_sha256",PCK) == PCK,
         "Unclosed take, rating, terminal or PCK mismatch")
    d = r["desktop"]
    need(d["returncode"] == 0 and d["desktop_owned"] and d["desktop_closed"] and d.get("cleanup_ok", True)
         and not any(r.get(k) for k in ("stop_notice","storage_notice","forced_stop")), "Interrupted take")
    need(r["capture_bytes"] == master.stat().st_size and r["capture_sha256"] == sha(master)
         and r["timeline_sha256"] == sha(timeline), "Sealed master/timeline mismatch")
    if "terminal_sha256" in r:
        need(sha(terminal) == r["terminal_sha256"] and sha(local(job / "desktop.json")) == r["desktop_sha256"],
             "Terminal or desktop receipt changed")
    if (job / "assignment.json").exists():
        a = read(local(job / "assignment.json"))
        def fixed_fields(data):
            return {k:v for k,v in data.items() if k not in ("max_wall_seconds","max_bytes")}
        need(fixed_fields(a) == fixed_fields(task), "Capture job and assignment differ")
    with timeline.open(encoding="utf-8-sig") as f:
        events = [json.loads(line) for line in f if line.strip()]
    need(events and all(type(e.get("frame")) is int and not e["event"].startswith("unexpected") for e in events),
         "Invalid timeline event")
    need(all(a["frame"] <= b["frame"] for a,b in zip(events,events[1:])), "Timeline went backwards")
    if "expected_scenes" in task:
        need(task["expected_scenes"] == t["scenes"], "Observed scene order differs")
    if "required_poem_cues" in task:
        need(task["required_poem_cues"] == t["opening_poem_cues"] ==
             sum(e["event"] == "opening_poem_cue" for e in events), "Opening cue count differs")
    if task.get("required_movie"):
        need(any(m["id"] == task["required_movie"] and m["last_position"] >= m["stream_seconds"] - .15
                 for m in t["movies"]), "Required movie did not finish")
    kept = [e for e in events if e["event"] == "line_complete" and e.get("kept",True)]
    def scene(e):
        ref = e["reference"]
        return ref["source"] + ":" + ref["scene"]
    lines = Counter(map(scene,kept))
    for key, count in task.get("required_completed_lines",{}).items():
        need(t["completed_lines"].get(key,0) == lines[key] == count, "Line count: " + key)
    for key, step in task.get("required_last_lines",{}).items():
        final = [row for row in kept if scene(row) == key]
        need(final and final[-1]["reference"]["step"] == step, "Last line: " + key)
    for key, choice in task.get("choices",{}).items():
        found = [e for e in events if e["event"] == "choice_confirm" and e["reference"]["step"] == key]
        need(len(found)==1 and found[0]["option_id"] == choice["option_id"]
             and found[0]["reference"]["scene"] == choice["scene"], "Choice differs: " + key)
    parts = []
    specs = task["output_segments"]
    ids = [s["id"] for s in specs]
    need(ids and len(ids) == len(set(ids)) and sorted(ids) == sorted(task["delivers"]), "Wrong segment set")
    for spec in specs:
        key = spec["id"]
        need(re.fullmatch(r"[a-z0-9][a-z0-9_-]{1,100}",key) and not os.path.isreserved(key), "Invalid chapter ID")
        need(spec["kind"] in ("story","op","ed"), "Unknown segment kind")
        target = 4 if spec["kind"] == "story" else 6
        need(spec.get("capture_mbps", target) == target, "Unapproved rate")
        candidates = [s for s in t["segments"] if s["id"] == spec.get("scene_key")]
        def edge(which, field):
            if which in spec:
                return select_frame(events,spec[which])
            need(len(candidates) == 1, "Scene edge missing or ambiguous: " + key)
            return candidates[0][field]
        start, end = edge("start","start_frame"), edge("end","end_frame_exclusive")
        need(type(start) is type(end) is int and t["start_frame"] <= start < end <= t["end_frame_exclusive"]
             <= t["closed_frame"], "Invalid interval: " + key)
        parts.append(dict(id=key, kind=spec["kind"], start_frame=start, end_frame_exclusive=end))
    handoffs = []
    for part in parts:
        if part["kind"] != "story":
            continue
        for item in t.get("native_credits_observed",[]) + t.get("movies",[]):
            if item.get("kind")=="movie" and item.get("stream_seconds",0)<=65:
                continue
            if item["start_frame"]>=part["end_frame_exclusive"] or item["end_frame_exclusive"]<=part["start_frame"]:
                continue
            need(item.get("kind")=="movie" and item["end_frame_exclusive"]==part["start_frame"]+1
                 and item["start_frame"]<part["start_frame"],
                 "Explicit 6 Mbps OP/ED boundaries required: " + part["id"])
            from film_boundary import confirm_story
            spec, = [spec for spec in specs if spec["id"] == part["id"]]
            handoffs.append(confirm_story(master,task,t,events,part,spec,item))
    parts.sort(key=lambda s:s["start_frame"])
    skipped = MATCH["unassigned_intervals"](parts,t["segments"])
    proof = dict(schema="wingless-section-capture/1", closed=True, release_pck_sha256=PCK,
                 master=master.name if master.parent==job else str(master), capture_sha256=r["capture_sha256"], timeline=timeline.name,
                 timeline_sha256=r["timeline_sha256"], runtime_receipt_sha256=sha(receipt),
                 job_sha256=sha(jobfile), engine_log_sha256=sha(log), segments=parts, cleanup_owned_media=False,
                 unpublished_intervening_source_segments=skipped)
    if handoffs:
        proof["observed_film_handoffs"] = handoffs
    path = local(job / "production.json")
    if path.exists():
        need(read(path) == proof, "Capture or assignment changed since first render")
    else:
        save(path, proof)
    return proof, events, t, {s["id"]:s for s in specs}


def external(work, program, args, output):
    script = FILMS / program
    env = dict(os.environ, PATH=str(DIST/"工具/ffmpeg-9.1-essentials_build/bin") + os.pathsep + os.environ["PATH"])
    with (work / (output+".log")).open("xb") as log:
        subprocess.run([sys.executable, "-B", "-X", "utf8", str(script), *map(str,args)], stdout=log,
                       stderr=subprocess.STDOUT, check=True, env=env, timeout=1800,
                       creationflags=subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    return read(work / output)


def alignment(job, part, spec, events, work, clip=None):
    start, end = part["start_frame"], part["end_frame_exclusive"]
    master = chapter_master(job)
    timeline = job / "timeline.jsonl"
    if spec.get("native_identity"):
        need(part["kind"] == "ed", "Native staff must be an ED")
        review = local(job / (part["id"]+".native-review.json"))
        need(review.is_file(), "Missing independent native-credits visual review: " + str(review))
        catalog = work / "native-catalog.json"
        data = external(work,"build_native_credits_catalog.py",[MEDIA,catalog],catalog.name)
        need(data["pck_sha256"] == PCK, "Native credit catalogue PCK mismatch")
        row, = [entry for entry in data["entries"] if entry["identity"]==spec["native_identity"]]
        result = external(work,"check_native_credit_alignment.py",[
            "--catalog",catalog,"--identity",row["identity"],"--master",master,"--timeline",timeline,
            "--production",job/"production.json","--segment",part["id"],"--visual-review",review,
            "--source",row["music"]["file"],"--output",work/"native.json"],"native.json")
        return result["audio_alignment"]
    cuts = [e for e in events if e["event"]=="movie_begin" and start<=e["frame"]<end
            and re.fullmatch(r"[0-9a-f]{64}\.mp4",e["movie_id"])]
    need(len(cuts)==1, "Expected one physical film in cut")
    begin = cuts[0]
    name = begin["movie_id"]
    source = MEDIA / "media" / name[:2] / name
    occurrence = sum(e["event"]=="movie_begin" and e["movie_id"]==name and e["frame"]<=begin["frame"] for e in events)
    out = "clip-movie.json" if clip else "master-movie.json"
    args = ["--master",clip or master,"--source",source,"--timeline",timeline,
            "--catalog",MEDIA/"presentation-movies.json","--occurrence",occurrence,"--output",work/out]
    if clip:
        args += ["--start-frame",start,"--game-aspect",4/3]
        # Fit within the actual padded 1280x960 game viewport, never a 1440x1080 projection.
        box = read(work/"master-movie.json")["crop"]
        args += ["--crop",box["width"],box["height"],box["x"]+320,box["y"]+60]
    report = external(work,"check_movie_alignment.py",args,out)
    a = report["audio_alignment"]
    need(a["qualified"] is True and report["begin_frame"] == begin["frame"]
         and start <= report["begin_frame"] < end and report["end_frame"] > report["begin_frame"],
         "Film does not fit retained bounds")
    boundary = None
    if report["end_frame"] > end:
        from film_boundary import confirm
        evidence = work/"film-boundary.json"
        if not clip:
            save(evidence,confirm(master,source,events,begin,end,report))
        checked = read(evidence)
        need(checked["begin_frame"]==begin["frame"] and checked["poll_frame"]==report["end_frame"]
             and checked["end_frame_exclusive"]==end, "Boundary evidence differs")
        boundary = sha(evidence)
    return dict(qualified=True, master_sha256=sha(clip or master), start_frame=start, end_frame_exclusive=end,
                boundary_evidence_sha256=boundary, alignment_sha256=sha(work/out), source_sha256=source.stem, classification=a["classification"],
                correlated_windows=a["correlated_windows"], offset_range_ms=a["offset_range_ms"],
                video_minus_audio_ms=[pair["video_minus_audio_ms"] for pair in a["paired_landmarks"]])


def compare_mix(master, clip, start, count):
    # Bounded RAM, no timestamp-based seek for source Vorbis. Compare every
    # second of the final audio against the corresponding captured samples.
    from qa import FF
    import contextlib
    with contextlib.ExitStack() as stack:
        def pipe(path, origin):
            af = f"atrim=start_sample={origin*800}:end_sample={(origin+count)*800},asetpts=N/SR/TB"
            return stack.enter_context(subprocess.Popen([str(FF), "-nostdin", "-v", "error", "-xerror",
                "-filter_threads", "1", "-i", str(path), "-map", "0:a:0", "-af", af,
                "-ac", "1", "-ar", "12000", "-f", "f32le", "-"], stdout=subprocess.PIPE,
                creationflags=subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS))
        processes = [pipe(master,start),pipe(clip,0)]
        active, poor = [], []
        for frame in range(0,count,60):
            n = min(count-frame,60)*200
            a,b = [np.frombuffer(p.stdout.read(n*4),dtype="<f4") for p in processes]
            need(len(a) == len(b) == n, "Missing decoded audio at frame " + str(frame))
            if np.std(a) >= .001:
                rho = correlation_at_zero(a,b)
                active.append(rho)
                if rho < .9:
                    poor.append([frame, round(rho,5)])
            elif np.std(b) >= .01:
                poor.append([frame, "unexpected audio"])
        for proc in processes:
            need(not proc.stdout.read(1) and proc.wait() == 0, "Cannot confirm full mix")
    return dict(active_seconds_sampled=len(active), weak_frames=poor,
                min_correlation=round(min(active),5) if active else None,
                qualified=not poor, silence_only=not active)


def picture(job, clip, summary, dialogue):
    n = summary["frames"]
    start = summary["start"]
    points = {0,n//2,n-1}
    if dialogue:
        points.update(dialogue[i] for i in (0,len(dialogue)//2,len(dialogue)-1))
    points = sorted(points)
    selection = "select=" + "+".join(f"eq(n\\,{i})" for i in points)
    def frames(path, filters, options):
        vf = filters+","+selection+",scale=320:240:flags=area,format=gray"
        raw = decode(*options, "-i",path,"-an","-vf",vf,"-frames:v",len(points),"-fps_mode","passthrough",
                     "-threads:v","1","-f","rawvideo")
        need(len(raw)==len(points)*320*240, "Missing picture anchor")
        return np.frombuffer(raw,dtype=np.uint8).reshape(-1,240,320).astype(np.float32)
    seek = summary.get("video_pre_roll_readback",{})
    offset = f"{seek['seek_frame']/60:.9f}" if seek.get("status") == "same absolute frames" else ""
    opts = ["-copyts"] + (["-ss",offset] if offset else [])
    tail = summary["source_final_hold_slots"]
    vf = f"fps=fps=60:start_time={offset or 0}:round=near:eof_action=pass"
    if tail:
        vf += f",tpad=stop_mode=clone:stop={tail}"
    vf += (f",trim=start_pts={start}:end_pts={start+n},setpts=PTS-STARTPTS,"
           "scale=iw:ih:in_range=tv:out_range=tv:out_color_matrix=bt709:in_color_matrix=bt601:"
           "flags=accurate_rnd+full_chroma_int,format=yuv420p")
    reference = frames(chapter_master(job), vf, opts)
    final = frames(clip, "crop=1280:960:320:60", [])
    rows = [{"frame":i,"luma_mae":round(float(np.abs(a-b).mean()),3),
             "luma_stddev":round(float(b.std()),3),"dialogue":i in dialogue}
            for i,a,b in zip(points,reference,final)]
    return dict(samples=rows,qualified=all(r["luma_mae"] <= 5 for r in rows)
                and (not dialogue or any(r["dialogue"] and r["luma_stddev"]>=8 for r in rows)))


def inspect(job, summary, part, spec, events, terminal, clip, work, lib):
    start,end = summary["start"],summary["end"]
    kept = [e for e in events if start <= e["frame"] < end]
    dialogue = [e["frame"]-start for e in kept if e["event"]=="dialogue_fully_visible"]
    picture_check = picture(job,clip,summary,dialogue)
    mix_check = compare_mix(chapter_master(job),clip,start,end-start)
    stopped(job)
    report = dict(clip_sha256=summary["sha256"], master_sha256=summary["master_sha256"],
                  picture=picture_check, mix=mix_check, dialogue_pages=len(dialogue),
                  script_sha256=sha(Path(__file__)), manual_review_pending=True)
    ok = picture_check["qualified"] and mix_check["qualified"]
    if part["kind"] != "story":
        if not spec.get("native_identity"):
            report["film"] = alignment(job,part,spec,events,work,clip)
        ok &= not mix_check["silence_only"]
    else:
        voice = [dict(voice_path=row["path"],frame=row["start"]) for row in terminal.get("tracks",[])
                 if row["channel"]=="voice" and start <= row["start"] < end and row.get("path")]
        if not voice:
            voice = [e for e in kept if e["event"]=="dialogue" and e.get("voice_active") and e.get("voice_path")]
        sampled = []
        if voice:
            mix = audio(clip,0,summary["duration_seconds"])
            for idx in np.linspace(0,len(voice)-1,min(7,len(voice)),dtype=int):
                try:
                    sampled.append(windows(mix,voice[idx],start))
                except (ValueError, FileNotFoundError) as err:
                    sampled.append({"qualified":False,"frame":voice[idx]["frame"],"error":str(err)})
            ok &= any(row["qualified"] for row in sampled)
        for handoff in read(job/"production.json").get("observed_film_handoffs",[]):
            if handoff["segment"] == part["id"]:
                need(sampled and sampled[0]["qualified"]
                     and sampled[0]["frame"] == handoff["first_voice"]["frame"]
                     and sampled[0]["source_sha256"] == handoff["first_voice"]["source_sha256"],
                     "First spoken line at the film return was not confirmed in final clip")
                report["film_to_story"] = handoff
        report.update(voice_candidates=len(voice),voice_windows=sampled,
                      no_voice_anchor=not voice,unsampled_voices=len(voice)-len(sampled))
    report["qualified"] = bool(ok)
    save(work / "qa.json",report)
    need(ok, "Automatic comparison needs review: " + str(work / "qa.json"))
    return report


def verify_complete(job, report):
    proof, _, _, _ = import_take(job)
    need(report["pck"] == PCK and report["master_sha256"]==proof["capture_sha256"]
         and report["production_sha256"]==sha(job/"production.json")
         and len(report["segments"]) == len(proof["segments"]), "Completed take mismatch")
    for row, part in zip(report["segments"],proof["segments"]):
        folder = local(job / "segments" / part["id"])
        enc = read(local(folder/"encode.json"))
        need(enc["ok"] is True and all(row[k] == part[k] == enc["segment"][k] for k in KEYS)
             and enc["production_sha256"] == report["production_sha256"]
             and row["frames"] == enc["frames"] == part["end_frame_exclusive"] - part["start_frame"]
             and row["path"] == enc["path"] == (folder/"clip.mp4").relative_to(job).as_posix()
             and row["sha256"]==enc["sha256"]==sha(local(folder/"clip.mp4"))
             and row["qa_sha256"]==enc["qa_sha256"]==sha(local(folder/"qa.json"))
             and read(folder/"qa.json")["qualified"] is True, "Completed segment mismatch: " + part["id"])


def render_all(job, args, lib, work):
    source = sha(Path(__file__))
    proof, events, terminal, specs = import_take(job)
    need(not args.only or args.only in specs, "Invalid --only segment")
    dest = local(job/"segments")
    dest.mkdir(exist_ok=True)
    done, failures = [], []
    for part in proof["segments"]:
        stopped(job)
        key = part["id"]
        spec = specs[key]
        folder = local(dest/key)
        receipt = local(folder/"encode.json")
        clip = local(folder/"clip.mp4")
        item = work / key
        item.mkdir()
        try:
            if receipt.exists():
                need(args.retry, "Use --retry to verify and reuse existing segments")
                summary = read(receipt)
                need(summary["ok"] is True and summary["master_sha256"]==proof["capture_sha256"]
                     and all(summary["segment"][k]==part[k] for k in KEYS)
                     and summary["path"]==clip.relative_to(job).as_posix()
                     and sha(clip)==summary["sha256"] and summary["pck"]==PCK
                     and summary["production_sha256"] == sha(job/"production.json")
                     and sha(local(folder/"qa.json"))==summary["qa_sha256"]
                     and read(folder/"qa.json")["qualified"] is True, "Reused clip or evidence changed")
            else:
                need(not args.only or args.only==key,"Other segment still pending")
                need(not folder.exists(), "Unsealed destination folder")
                segment = dict(part)
                if part["kind"]!="story":
                    segment["audio_alignment"] = alignment(job,part,spec,events,item)
                summary = encode(job,proof,segment,folder,lib,args.threads,item)
                staged = item/"sealed.mp4"
                inspect(job,summary,part,spec,events,terminal,staged,item,lib)
                stopped(job)
                need(sha(staged)==summary["sha256"], "Staged clip changed during QA")
                summary.update(qa_sha256=sha(item/"qa.json"),production_sha256=sha(job/"production.json"))
                ready = item/"ready"
                ready.mkdir()
                save(ready/"encode.json",summary)
                (item/"qa.json").rename(ready/"qa.json")
                staged.rename(ready/"clip.mp4")
                ready.rename(folder)
            done.append({**part,**{k:summary[k] for k in ("path","sha256","bytes","frames","qa_sha256",
                                                           "video_avg_bps","audio_avg_bps","audio_samples")}})
            print(key,summary["frames"],summary["sha256"],flush=True)
        except Exception as error:
            failures.append(dict(id=key,error=str(error),work=item.relative_to(job).as_posix()))
            print(key,"held",error,flush=True)
    stopped(job)
    need(sha(job/"receipt.json")==proof["runtime_receipt_sha256"] and sha(job/"job.json")==proof["job_sha256"]
         and sha(job/"engine.log")==proof["engine_log_sha256"] and sha(job/"timeline.jsonl")==proof["timeline_sha256"]
         and sha(chapter_master(job))==proof["capture_sha256"], "Sealed chapter inputs changed")
    need(source==sha(Path(__file__)) and lib.SOURCE_SHA==sha(HERE), "Code changed during rendering")
    save(job/"encode.json",dict(capture_path=str(lib.SOURCE),ok=not failures,segments=done,failures=failures,pck=PCK,
         master_sha256=proof["capture_sha256"],production_sha256=sha(job/"production.json"),
         script_sha256=sha(HERE),chapter_sha256=sha(Path(__file__)),manual_review_pending=True))
    need(not failures, f"{len(failures)} segment(s) held, see encode.json")
