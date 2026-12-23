"""Read-only, fail-closed audit of RC02 r03 count-only failures. Prints evidence, never a worker receipt."""
import argparse
from collections import Counter, defaultdict
from hashlib import file_digest
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[7]
JOBS = ROOT / "临时/翼重制攻坚-20261212/J1"
GAME = ROOT / "成品/我们没有翅膀 重制版"
DATA = GAME / "formal_data"
PACKAGE = {"Wingless.exe": "d34d36f3be1a6c49c56525ae86469b92e4f417ddf0b43cf00dd80c385c4b0562",
           "Wingless.pck": "d672a5c286a76c03b1ed06f9b0f2664348140b9da8bd6283218303b84a0c8814"}
R03 = "0ca253093c1a98dd549067a4f41f9e8be53633b4262da6d93bcbb27b063575ec"
SUPPLEMENT = "5934f62cdd1e7c52a0189db8eccf203081256ede673eefc73ed7837f7b20e2e2"
MANIFEST = "7471d9d09bde0336a5f4d36472a1c8caad5728f05de3de4a237e951b1fd98f69"
# Other tasks can have branch-dependent native pages or age substitutions.
SCOPES = {"common-215-234-1": ["OT:s03_23a.sob", "OT:s03_24.sob"],
          "common-surge-153-156": ["OT:s04_03g.sob"],
          "common-surge-059-060": ["OT:s02_05h.sob"]}


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def scene(ref):
    return ref["source"] + ":" + ref["scene"]


def plan(old, revised):
    ident = old["job_id"]
    names = SCOPES[ident]
    need(old["release_pck_sha256"] == PACKAGE["Wingless.pck"] and old["entry"]["kind"] == "chapter"
         and old["expected_scenes"] == [n.split(":", 1) for n in names], "wrong build, entry or scope")
    need(not any(old.get(k) for k in ("choices", "age_replacements", "inline_scenes", "required_movie",
                                      "required_poem_cues", "required_line_steps")), "outside simple chapter scope")
    allowed = {"min_dialogue", "required_completed_lines", "required_line_steps"}
    need({k for k in old.keys() | revised.keys() if old.get(k) != revised.get(k)} == allowed,
         "only an increased dialogue count and ordered ID list may differ")
    source = DATA / "执行稿/r07"
    manifest = source / "manifest.json"
    supplement = DATA / "manuscript-r01/supplement.json"
    need(sha(manifest) == MANIFEST and sha(supplement) == SUPPLEMENT, "script manifest or supplement drift")
    rows = {scene(r): r for r in read(manifest)["scenes"]}
    additions = read(supplement)["scenes"]
    base, order, missing = {}, {}, {}
    for name in names:
        info = rows[name]
        program = source / info["file"]
        need(sha(program) == info["sha256"], "program drift " + name)
        doc = read(program)
        extra = additions.get(info["scene"], {})
        before = {}
        if extra:
            need(extra["scene_sha256"] == info["sha256"] and scene(extra) == name, "supplement scope")
            for g in extra["before"]:
                anchor = g["anchor"]
                need(anchor not in before, "duplicate anchor")
                before[anchor] = []
                for action in g["actions"]:
                    if action["kind"] != "line":
                        continue
                    pin = action["source_dialogue"]
                    step = "ot.source.line:{}:{}".format(info["scene"], pin["source_h462_pc"])
                    need(pin["following_anchor"] == anchor and step == pin["line_id"] == action["id"],
                         "supplement ID or anchor mismatch")
                    before[anchor].append(step)
        ids = []
        plain = []
        for row in doc["steps"]:
            ids.extend(before.pop(row["id"], []))
            if row["kind"] == "line":
                plain.append(row["id"])
                ids.append(row["id"])
        need(not before and len(ids) == len(set(ids)), "missing anchor or duplicate ID")
        base[name] = len(plain)
        order[name] = ids
        if plain != ids:
            missing[name] = [x for x in ids if x not in plain]
    counts = {n: len(v) for n, v in order.items()}
    need(revised["required_line_steps"] == {n: order[n] for n in missing}, "revised steps differ from release")
    need(old["required_completed_lines"] == base and old["min_dialogue"] == sum(base.values()), "original counts")
    need(revised["required_completed_lines"] == counts and revised["min_dialogue"] == sum(counts.values())
         and revised["required_last_lines"] == {n: v[-1] for n, v in order.items()}, "revised counts or tails")
    return order, missing


def one(events, tag):
    matches = [e for e in events if e["event"] == tag]
    need(len(matches) == 1, f"expected one {tag}")
    return matches[0]


def timeline(events, order, job, prefix):
    start = one(events, "start")
    title = one(events, "title_ready")
    need(start["audio_driver"] == "Dummy" and start["fixed_fps"] == 60 and title["all_ages"] is True
         and title["skip_seen_movies"] is False and title["auto_voice"] is True and title["mix_rate"] == 48000
         and title["client"] == title["viewport"] == [1280, 960], "wrong startup policy")
    need(one(events, "bookmark_result")["ok"] and one(events, "bookmark_open")["chapter_id"] == job["entry"]["chapter_id"],
         "predecessor not accepted")
    names = list(order)
    opened = []
    counts = Counter()
    visible = 0
    last_frame = -1
    active = None
    current = ""
    kept_pages = 0
    voices = 0
    last_completed = None
    voice_ends = {(e["scene"], e["step"], e["end"]):e for e in events
                  if e["event"]=="audio_end" and e["channel"]=="voice"}
    voice_starts = {(e["scene"],e["step"],e["start"],e["path"]) for e in events
                    if e["event"]=="audio_start" and e["channel"]=="voice"}
    for e in events:
        tag, f = e["event"], e["frame"]
        need(f >= last_frame, "backward frame")
        last_frame = f
        need(tag not in ("choice", "choice_confirm", "age_intermission", "unexpected_state", "movie_begin",
                         "native_credit_begin", "unexpected_line_step"), "unexpected event " + tag)
        if tag == "input":
            need(e["label"] in ("enable_native_auto", "continue_chapter_after_display", "advance_after_reading_and_voice",
                                "confirm_finished_story_photograph", "story_completion_to_title"), "unexpected input")
        if tag == "scene_boundary":
            need(active is None, "unclosed dialogue before scene")
            current = scene(e["reference"]) if e["kept"] else ""
            if current:
                need(len(opened) < len(names) and current == names[len(opened)], "scene order")
                opened.append(current)
            else:
                need(not opened and scene(e["reference"]) == job["entry"]["chapter_id"], "wrong preroll")
        if tag == "dialogue":
            need(active is None, "missing completion")
            active = e["reference"]
            dialogue = e
            pages, shown, cursor, ready, voiced = 0, 0, -1, -1, False
            if current:
                need(scene(active) == current and counts[current] < len(order[current])
                     and active["step"] == order[current][counts[current]], f"step mismatch {current} #{counts[current]+1}")
        if tag in ("dialogue_page", "dialogue_fully_visible", "line_complete", "voice_playing"):
            need(active is not None and active == e["reference"], "dialogue reference drift")
        if tag == "dialogue_page":
            need(e["page"] == shown + 1 and e["cursor"] > cursor and (not pages or pages == e["pages"])
                 and (not pages or ready >= 0), "page order")
            pages, cursor, ready = e["pages"], e["cursor"], -1
        if tag == "dialogue_fully_visible":
            need(ready < 0 and pages == e["pages"] and e["page"] == shown + 1 <= pages
                 and e["glyphs"] > 0 and re.fullmatch("[a-f0-9]{64}", e["text_sha256"]), "page not fully visible")
            shown += 1
            visible += 1
            kept_pages += int(bool(current))
            ready = f
        if tag == "voice_playing":
            voiced = True
        if tag == "line_complete":
            need(e["kept"] is bool(current) and e["pages"] == shown == pages > 0
                 and e["fully_visible_frame"] == ready >= 0 and ready <= f
                 and e["last_voice_frame"] < f and voiced == (e["last_voice_frame"] >= 0), "incomplete page or live voice")
            need(dialogue["voice_active"] is voiced, "missing dialogue voice observation")
            if voiced:
                stamp = (active["scene"], active["step"], e["last_voice_frame"] + 1)
                voice = voice_ends.get(stamp)
                need(voice and dialogue["frame"] <= voice["start"] < voice["end"] <= f
                     and voice["path"] == dialogue["voice_path"] and voice["path"]
                     and (*stamp[:2],voice["start"],voice["path"]) in voice_starts, "unpaired voice interval")
            if current:
                counts[current] += 1
                voices += int(voiced)
                last_completed = e
            active = None
        if tag == "legitimate_checkpoint":
            need(last_completed and job.get("checkpoint_at") and e["saved"] is True and e["result"] == "saved"
                 and e["frame"] == last_completed["frame"] and e["reference"] == last_completed["reference"]
                 and all(e["reference"][k] == v for k,v in job["checkpoint_at"].items()), "wrong checkpoint")
    if not prefix:
        need(opened == names and not active and counts == {n:len(v) for n,v in order.items()}, "truncated or missing scene")
        terminal = one(events, "finish")
        need(events[-1] == terminal and terminal["completed_lines"] == dict(counts)
             and terminal["last_completed_line"] == last_completed["reference"]
             and terminal["last_completed_by_scene"] == job["required_last_lines"]
             and terminal["captured_lines"] == sum(counts.values()) and terminal["scenes"] == job["expected_scenes"]
             and terminal["pages_drawn"] == visible and terminal["all_ages"] is True
             and terminal["age_checks"] == terminal["closed_frame"] - title["frame"], "terminal or age proof drift")
        need(terminal["checkpoint_written"] is bool(job.get("checkpoint_at")), "missing or extra checkpoint")
        need(terminal["lines"] == sum(e["event"]=="dialogue" for e in events)
             and not terminal["age_replacements_confirmed"] and not terminal["movies"]
             and terminal["auto_edges"] > 0 and terminal["manual_edges"] == 0, "unexpected playback policy")
        if job.get("checkpoint_at"):
            need(one(events, "legitimate_checkpoint")["key"] == terminal["checkpoint_key"], "slot contradiction")
        else:
            need(not any(e["event"]=="legitimate_checkpoint" for e in events), "unplanned checkpoint")
        cuts = [e["start_frame"] for e in events if e["event"]=="scene_boundary" and e["kept"]]
        end = one(events, "boundary")
        cuts.append(end["end_frame_exclusive"])
        need(end["frame"] == cuts[-1] == terminal["end_frame_exclusive"] and terminal["start_frame"] == cuts[0]
             and terminal["end_reference"] == end["reference"] and last_completed["frame"] < cuts[-1]
             and all(a < b for a,b in zip(cuts,cuts[1:])), "bad cut")
        need(terminal["segments"] == [{"id":n,"kind":"scene","start_frame":cuts[i],"end_frame_exclusive":cuts[i+1]}
                                     for i,n in enumerate(names)], "segment cut drift")
        if job["stop"]["kind"] == "title":
            need(job["completion_return"] and terminal["completion_returned"] and terminal["completion_photos"] >= 1
                 and one(events,"completion_return")["frame"] <= cuts[-1], "missing real title return")
        else:
            need(job["stop"]["kind"] == "before_scene" and scene(end["reference"]) == scene(job["stop"]), "wrong successor")
    return dict(completed=dict(counts), kept_pages=kept_pages, kept_voiced=voices, observed_through_frame=last_frame)


def review(take, correction, prefix=False):
    take = take.resolve(strict=True)
    need(take.is_relative_to(JOBS) and not (take / "STOP").exists(), "outside J1 or stopped")
    old, revised = read(take/"job.json"), read(correction)
    need(read(take/"assignment.json") == old, "assignment drift")
    order, missing = plan(old, revised)
    invocation = read(take/"invocation.json")
    need(invocation["job_id"] == old["job_id"] and invocation["package"] == PACKAGE
         and invocation["observer_sha256"] == sha(take/"host/recording.gd") == R03, "wrong runtime")
    need(not re.search(r"(?:SCRIPT ERROR|ERROR):", (take/"engine.log").read_text("utf8",errors="replace")), "engine errors")
    raw = (take/"timeline.jsonl").read_bytes()
    if prefix:
        raw = raw[:raw.rfind(b"\n")+1]
    events = [json.loads(x) for x in raw.splitlines()]
    facts = timeline(events, order, revised, prefix)
    result = dict(scope="ordered-dialogue-audit/1", job_id=old["job_id"], take=str(take), observed=facts,
                  expected={k:len(v) for k,v in order.items()}, additions=missing,
                  revision_sha256=sha(correction), observer_sha256=R03, supplement_sha256=SUPPLEMENT,
                  manifest_sha256=MANIFEST, checkpoint_reuse_authorized=False, release_approved=False)
    if prefix:
        return dict(result, verdict="prefix_only", candidate_for_review=False)
    receipt = read(take/"receipt.json")
    desktop = read(take/"desktop.json")
    terminal = read(take/"terminal.json")
    need(terminal == receipt["terminal"] == events[-1] and terminal["code"] == 25
         and terminal["reason"] == "source scene, poem, movie or dialogue did not satisfy the approved plan"
         and all(receipt.get(k) == v for k,v in invocation.items())
         and receipt["status"] == "retry_or_review" and receipt["error"] == "RuntimeError: Incomplete private capture"
         and receipt["closed"] and not receipt["forced_stop"] and not receipt.get("storage_notice")
         and not receipt.get("stop_notice"), "not a closed r03 count-only failure")
    launch = desktop["launch"]
    need(launch == receipt["desktop"] and launch["returncode"] == 25 and launch["desktop_owned"]
         and launch["desktop_closed"] and launch["cleanup_ok"] and launch["desktop_mode"] == "private"
         and launch["pid"] == events[0]["process_id"] and desktop["windows"]
         and not any(launch[k] for k in ("timed_out","observer_errors","launch_error","errors")), "launch error")
    for key, digest in PACKAGE.items():
        need(sha(GAME/key) == digest, "release drift")
    need(sha(take/"host/Wingless.pck") == PACKAGE["Wingless.pck"], "host pack drift")
    for key, digest in receipt["release_assets"].items():
        path = (DATA/key).resolve(strict=True)
        need(path.is_relative_to(DATA) and sha(path) == digest, "sidecar drift")
    media = Path(receipt["capture_path"]).resolve(strict=True)
    need(media == take/"record.ogv" and media.stat().st_size <= old["max_bytes"], "wrong or oversized media")
    streams = json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-of","json",str(media)]))["streams"]
    need(len(streams)==2, "expected two streams")
    video = next(v for v in streams if v["codec_type"]=="video")
    audio = next(v for v in streams if v["codec_type"]=="audio")
    frames = terminal["closed_frame"]
    need((video["codec_name"],video["r_frame_rate"],video["width"],video["height"]) == ("theora","60/1",1280,960)
         and (audio["codec_name"],audio["sample_rate"],audio["channels"]) == ("vorbis","48000",2)
         and all(abs(float(x["duration"])*60-frames) < 2 for x in streams)
         and frames > terminal["end_frame_exclusive"], "media header coverage")
    hashes = {k:sha(take/k) for k in ("receipt.json","desktop.json","terminal.json","job.json","assignment.json",
                                        "timeline.jsonl","engine.log","invocation.json","record.ogv")}
    return dict(result, verdict="candidate_for_independent_review", candidate_for_review=True, original_code=25,
                original_status=receipt["status"], evidence_sha256=hashes, segments=terminal["segments"],
                checkpoint_observed=terminal["checkpoint_written"], media_check="header_and_hash_only")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("take",type=Path)
    parser.add_argument("revised_job",type=Path)
    parser.add_argument("--prefix",action="store_true",help="Inspect an incomplete take without recommending it.")
    args = parser.parse_args()
    try:
        print(json.dumps(review(args.take,args.revised_job,args.prefix),ensure_ascii=False,indent=2))
    except (ValueError,KeyError,TypeError,IndexError,StopIteration,OSError,subprocess.SubprocessError) as exc:
        print(json.dumps(dict(verdict="not_eligible", candidate_for_review=False, reason=str(exc)),ensure_ascii=False))
        raise SystemExit(1)
