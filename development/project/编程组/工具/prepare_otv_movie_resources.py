#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
prepare_otv_movie_resources.py - OTV Movie family resource helper

Read-only inputs:
  H41R resource_index.json (movie entries + source refs)
  real adv.txt [Movie] table
  463-scene source root only for the 13 MoviePlay/MovieStop task windows
  local E assets / read-only PSV USM media

Outputs:
  H/movie_resource_index.json  functional 11-entry / 13-task mapping
  D/resources/movies/<name>.mp4 for explicitly requested IDs
  D/resources/evidence/*.json for derived metadata

Only IDs, paths, sizes, hashes, codec/duration metadata and status leave this
tool.  It does not print dialogue, SceneName values, pixels, audio or media
bytes, and does not touch the user's game/processes.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True

H = os.path.dirname(os.path.abspath(__file__))
ROOT = r"E:\ZCode Workspace\Galgame"
I = os.path.join(ROOT, r"子代理工作区\ISSUE-20261011-02")
H41R = os.path.join(I, r"dispatch-20261031-node5-otv-batch-resource-preparation")
RESOURCE_INDEX = os.path.join(H41R, "resource_index.json")
SOURCE_ROOT = os.path.join(ROOT, r"工程\我们没有翅膀PSV\脚本解包")
ADV = os.path.join(ROOT, r"临时\ISSUE-20261011-02\four-source-preservation-20261025-01\OTV-original\adv.txt")
E_ASSETS = os.path.join(ROOT, r"工程\我们没有翅膀PSV\素材\美咲线")
D = r"D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261031-node5-otv-movie-task-backend"
D_RES = os.path.join(D, "resources")
D_MOV = os.path.join(D_RES, "movies")
D_EVID = os.path.join(D_RES, "evidence")
INDEX = os.path.join(H, "movie_resource_index.json")
FFMPEG = "ffmpeg"
FFPROBE = "ffprobe"


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for c in iter(lambda: f.read(1024 * 1024), b""):
            h.update(c)
    return h.hexdigest()


def write_json(path, obj):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
        f.write("\n")


def read_json(path):
    return json.load(open(path, "r", encoding="utf-8"))


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError("rc=%d cmd=%s err=%s" % (r.returncode, os.path.basename(cmd[0]), (r.stderr or "")[-400:]))
    return r.stdout


def probe(path):
    out = run([FFPROBE, "-v", "error", "-show_entries",
               "format=duration:stream=codec_type,codec_name,width,height,sample_rate,channels",
               "-of", "json", path])
    d = json.loads(out)
    streams = d.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), {})
    audio = next((s for s in streams if s.get("codec_type") == "audio"), {})
    dur = d.get("format", {}).get("duration")
    return {
        "duration_ms": int(round(float(dur) * 1000)) if dur else 0,
        "video_codec": video.get("codec_name", ""),
        "width": int(video.get("width", 0) or 0),
        "height": int(video.get("height", 0) or 0),
        "audio_codec": audio.get("codec_name", ""),
        "audio_sample_rate": int(audio.get("sample_rate", 0) or 0),
        "audio_channels": int(audio.get("channels", 0) or 0),
        "has_audio": bool(audio),
    }


def parse_adv():
    text = open(ADV, "rb").read().decode("cp932", "replace")
    folder = ""
    max_id = 0
    table = {}
    for line in text.splitlines():
        m = re.search(r":MovieFolder\s+\"([^\"]*)\"", line)
        if m:
            folder = m.group(1)
        m = re.search(r":MovieMax\s+(\d+)", line)
        if m:
            max_id = int(m.group(1))
        m = re.search(r":Movie(\d+)\s+\"([^\"]+)\"\s*,\s*(-?\d+)", line)
        if m:
            table[int(m.group(1))] = {"source_name": m.group(2), "flag": int(m.group(3))}
    return {"folder": folder, "max": max_id, "table": table}


def parse_movie_tasks():
    tasks = []
    if not os.path.isdir(SOURCE_ROOT):
        return tasks
    for fn in sorted(os.listdir(SOURCE_ROOT)):
        p = os.path.join(SOURCE_ROOT, fn)
        if not os.path.isfile(p):
            continue
        try:
            raw = open(p, "rb").read().decode("cp932")
        except Exception:
            continue
        if "MoviePlay" not in raw and "MovieStop" not in raw:
            continue
        lines = raw.splitlines()
        for i, line in enumerate(lines):
            if ':Tasktype\t"MoviePlay"' not in line and ':Tasktype\t"MovieStop"' not in line:
                continue
            task = None
            for j in range(i, -1, -1):
                m = re.match(r"\s*\[Task(\d+)\]", lines[j])
                if m:
                    task = int(m.group(1))
                    break
            if task is None:
                continue
            typ = "MoviePlay" if "MoviePlay" in line else "MovieStop"
            fields = {}
            for j in range(i, min(len(lines), i + 14)):
                m = re.match(r"\s*:(Movie|EndWait|Skip|Loop)\s+(-?\d+)", lines[j])
                if m:
                    fields[m.group(1)] = int(m.group(2))
            stop = None
            if typ == "MoviePlay" and fields.get("EndWait", 0) == 0:
                for k in range(i + 1, min(len(lines), i + 40)):
                    if ':Tasktype\t"MovieStop"' in lines[k]:
                        st = None
                        for q in range(k, max(-1, k - 8), -1):
                            m = re.match(r"\s*\[Task(\d+)\]", lines[q])
                            if m:
                                st = int(m.group(1))
                                break
                        se = None
                        for q in range(k, min(len(lines), k + 8)):
                            m = re.match(r"\s*:EndWait\s+(-?\d+)", lines[q])
                            if m:
                                se = int(m.group(1))
                                break
                        stop = {"task": st, "end_wait": se, "line": k + 1}
                        break
            tasks.append({
                "scene": fn, "task": task, "type": typ, "line": i + 1,
                "movie": fields.get("Movie", -1), "end_wait": fields.get("EndWait", 0),
                "skip": fields.get("Skip", 0), "loop": fields.get("Loop", 0),
                "stop": stop,
            })
    return tasks


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("index")
    b.add_argument("--probe", action="store_true", help="probe 11 media files and hash originals")
    p = sub.add_parser("prepare")
    p.add_argument("--id", type=int, action="append", required=True)
    p.add_argument("--mute-copy", action="store_true", help="also make an audio-less test copy")
    p.add_argument("--out-dir", default=D_MOV)
    a = sub.add_parser("convert-usm")
    a.add_argument("--id", type=int, required=True)
    a.add_argument("--out-dir", default=D_MOV)
    args = ap.parse_args()

    h41 = read_json(RESOURCE_INDEX)
    movies = [e for e in h41["entries"] if e.get("kind") == "movie"]
    by_id = {int(e["id"]): e for e in movies}
    adv = parse_adv()
    tasks = parse_movie_tasks()
    task_by_id = {}
    for t in tasks:
        if t["type"] == "MoviePlay":
            task_by_id.setdefault(t["movie"], []).append(t)

    entries = []
    for mid in sorted(by_id):
        e = by_id[mid]
        src = e["archive"]["path"]
        local = ""
        root = e.get("root", "")
        if e.get("local") and root:
            base = h41["resource_roots"].get(root, "")
            cand = os.path.join(base, e["local"])
            if os.path.isfile(cand):
                local = cand
        probe_path = local if local else src
        meta = {"duration_ms": 0, "video_codec": "", "width": 0, "height": 0,
                "audio_codec": "", "audio_sample_rate": 0, "audio_channels": 0,
                "has_audio": False}
        if os.path.isfile(probe_path):
            try:
                meta = probe(probe_path)
            except Exception as ex:
                meta["probe_error"] = str(ex)[:160]
        source_sha = ""
        if os.path.isfile(src):
            try:
                source_sha = sha256_file(src)
            except Exception:
                source_sha = ""
        name = os.path.splitext(e["name"])[0]
        status = "local_ready" if local else "archive_usm"
        prepared_rel = ""
        if local:
            prepared_rel = "movies/%s.mp4" % name
        entries.append({
            "id": mid,
            "source_name": e["name"],
            "source_container": "local_mp4" if local else "usm",
            "source_path": src,
            "source_bytes": int(e["archive"].get("bytes", 0)),
            "source_sha256": source_sha,
            "local_mp4": local,
            "prepared_rel": prepared_rel,
            "status": status,
            "media": meta,
            "refs": e.get("refs", []),
            "ref_count": e.get("ref_count", 0),
            "task_calls": task_by_id.get(mid, []),
        })

    endwait = {}
    for t in tasks:
        if t["type"] == "MoviePlay":
            k = "end_wait_%d" % t["end_wait"]
            endwait[k] = endwait.get(k, 0) + 1
    out = {
        "schema": "otv-movie-resource-index/1",
        "source": {
            "adv": {"path": ADV, "sha256": sha256_file(ADV)},
            "h41r_index": {"path": RESOURCE_INDEX, "sha256": sha256_file(RESOURCE_INDEX)},
            "source_root": SOURCE_ROOT,
            "e_assets": E_ASSETS,
        },
        "adv_movie": adv,
        "summary": {
            "unique_movies": len(entries),
            "movieplay_calls": len([t for t in tasks if t["type"] == "MoviePlay"]),
            "moviestop_calls": len([t for t in tasks if t["type"] == "MovieStop"]),
            "local_mp4": len([e for e in entries if e["source_container"] == "local_mp4"]),
            "archive_usm": len([e for e in entries if e["source_container"] == "usm"]),
            "end_wait": endwait,
            "skip_values": sorted({t["skip"] for t in tasks if t["type"] == "MoviePlay"}),
            "loop_values": sorted({t["loop"] for t in tasks if t["type"] == "MoviePlay"}),
        },
        "entries": entries,
        "tasks": tasks,
        "notes": [
            "EndWait=1 starts and waits for natural end; EndWait=0 starts immediately and 7/7 are later paired with MovieStop EndWait=1.",
            "Skip=-1 is preserved as unknown; no input/skip behavior is asserted by the adapter.",
            "Loop=0 for all 13 calls; nonzero loop is rejected as unsupported.",
            "Local OP03/ED_misaki are MP4/H.264+AAC 960x544; 9 archive USMs are MPEG-1/ADX 960x544 and require helper conversion to MP4.",
        ],
        "text_fields_emitted": False,
        "raw_media_emitted": False,
    }
    write_json(INDEX, out)
    print("[index] movies=%d MoviePlay=%d MovieStop=%d local=%d usm=%d"
          % (len(entries), out["summary"]["movieplay_calls"], out["summary"]["moviestop_calls"],
             out["summary"]["local_mp4"], out["summary"]["archive_usm"]))
    return 0


def prepare_ids(ids, muted, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    data = read_json(INDEX)
    by_id = {e["id"]: e for e in data["entries"]}
    made = []
    for mid in ids:
        e = by_id.get(mid)
        if e is None:
            raise SystemExit("unknown movie id %s" % mid)
        name = os.path.splitext(e["source_name"])[0]
        dst = os.path.join(out_dir, name + ".mp4")
        if e["local_mp4"]:
            shutil.copy2(e["local_mp4"], dst)
            source_kind = "copy_local_mp4"
        else:
            src = e["source_path"]
            run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-i", src,
                 "-c:v", "libopenh264", "-b:v", "1600k", "-maxrate", "2200k",
                 "-bufsize", "3200k", "-c:a", "aac", "-b:a", "192k",
                 "-movflags", "+faststart", dst])
            source_kind = "usm_to_h264_aac"
        made.append({"id": mid, "target": dst, "bytes": os.path.getsize(dst),
                     "sha256": sha256_file(dst), "source_kind": source_kind})
        if muted:
            mdst = os.path.join(out_dir, name + "_mute.mp4")
            run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-i", dst,
                 "-an", "-c:v", "copy", "-movflags", "+faststart", mdst])
            made.append({"id": mid, "target": mdst, "bytes": os.path.getsize(mdst),
                         "sha256": sha256_file(mdst), "source_kind": "audio_stripped_test_copy"})
    os.makedirs(D_EVID, exist_ok=True)
    write_json(os.path.join(D_EVID, "prepared.json"), {
        "schema": "otv-movie-prepared/1",
        "outputs": made,
        "id_list": ids,
        "mute_copy": muted,
        "text_fields_emitted": False,
    })
    for x in made:
        print("[prep] id=%d %s %d %s" % (x["id"], x["source_kind"], x["bytes"], x["target"]))
    return 0


def main2():
    # argparse setup is in main; this function exists only to keep the module
    # importable without executing a subcommand.
    pass


if __name__ == "__main__":
    # The subparser dispatch above is intentionally simple; route prepare and
    # convert-usm after argparse without duplicating the index construction.
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("index")
    p = sub.add_parser("prepare")
    p.add_argument("--id", type=int, action="append", required=True)
    p.add_argument("--mute-copy", action="store_true")
    p.add_argument("--out-dir", default=D_MOV)
    a = sub.add_parser("convert-usm")
    a.add_argument("--id", type=int, required=True)
    a.add_argument("--out-dir", default=D_MOV)
    args = ap.parse_args()
    if args.cmd == "index":
        sys.exit(main())
    if args.cmd == "prepare":
        sys.exit(prepare_ids(args.id, args.mute_copy, args.out_dir))
    if args.cmd == "convert-usm":
        sys.exit(prepare_ids([args.id], False, args.out_dir))
    sys.exit(2)
