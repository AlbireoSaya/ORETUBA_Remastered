#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
materialize_otv_audio.py — OTV 归档音轨按源场景/任务/ID 需求物化（H41S）
====================================================================
输入：H41R resource_index.json（只读）+ voice/bgm/se 请求
行为：现有 E/T/U 文件直接引用；archive_unexported 按精确 AWB/CPK index
      取原始 HCA/ADX，定向 ffmpeg 转 OGG 到 D overlay；不批量、不播放。
输出：D/audio/otv/audio/{voice,bgm,se}/*.ogg
      H/audio_delta.json（功能增量映射）
      H/verification.json + H/evidence/verify.json
"""
import argparse
import collections
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time

ROOT = r"E:\ZCode Workspace\Galgame"
ISSUE = os.path.join(ROOT, r"子代理工作区\ISSUE-20261011-02")
H = os.path.join(ISSUE, r"dispatch-20261031-node5-otv-demand-audio-materialization")
H41R = os.path.join(ISSUE, r"dispatch-20261031-node5-otv-batch-resource-preparation")
INDEX = os.path.join(H41R, "resource_index.json")
D_ROOT = os.path.join(r"D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261031-node5-otv-demand-audio-materialization")
D_AUDIO = os.path.join(D_ROOT, "audio", "otv")
D_CACHE = os.path.join(D_ROOT, "cache")
D_VERIFY = os.path.join(D_ROOT, "verify-run")
D_EVIDENCE = os.path.join(D_ROOT, "evidence")
EVIDENCE = os.path.join(H, "evidence")
MEDIA = os.path.join(ROOT, r"工程\我们没有翅膀PSV\解密\PCSG00299\media")
CRICODECS = os.path.join(ROOT, r"工具\pylibs")
FFMPEG = "ffmpeg"
FFPROBE = "ffprobe"
KINDS = ("voice", "bgm", "se")


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def as_int(s, default=0):
    try:
        return int(str(s).strip())
    except Exception:
        return default


def safe_name(s, fallback):
    s = (s or "").strip()
    if not s or s.upper() == "NULL":
        return fallback
    s = re.sub(r"[^A-Za-z0-9_.-]+", "_", s).strip("._")
    return s or fallback


def container_for(kind):
    return {"voice": "VOICE.AWB", "bgm": "BGM.AWB", "se": "SE.AWB"}[kind]


class AudioArchive:
    def __init__(self):
        if CRICODECS not in sys.path:
            sys.path.insert(0, CRICODECS)
        import cricodecs
        self.cricodecs = cricodecs
        self.handles = {}
        self.old = os.getcwd()
        os.chdir(MEDIA)

    def _load(self, name):
        if name not in self.handles:
            if name == "VOICE.AWB":
                self.handles[name] = self.cricodecs.awb.load(name)
            else:
                self.handles[name] = self.cricodecs.cpk.load(name)
        return self.handles[name]

    def count(self, name):
        return int(self._load(name).file_count)

    def data(self, name, index):
        return self._load(name).file_bytes(int(index))

    def close(self):
        os.chdir(self.old)


def sniff(b):
    if b[:4] == b"HCA\x00":
        return "HCA"
    if len(b) >= 2 and b[0] == 0x80 and b[1] == 0x00:
        return "ADX"
    if b[:4] == b"OggS":
        return "OGG"
    return "UNKNOWN"


def ogg_head_ok(p):
    with open(p, "rb") as f:
        return f.read(4) == b"OggS"


def probe(p):
    r = subprocess.run([FFPROBE, "-hide_banner", "-v", "error",
                        "-show_entries", "stream=codec_name,sample_rate,channels",
                        "-show_entries", "format=duration",
                        "-of", "json", p], capture_output=True)
    if r.returncode != 0:
        return None, r.stderr.decode("utf-8", "replace").strip()[:300]
    try:
        j = json.loads(r.stdout.decode("utf-8", "replace"))
        st = (j.get("streams") or [{}])[0]
        dur = (j.get("format") or {}).get("duration")
        return {"codec": st.get("codec_name", ""),
                "sample_rate": as_int(st.get("sample_rate", 0)),
                "channels": as_int(st.get("channels", 0)),
                "duration_s": float(dur) if dur else 0.0}, None
    except Exception as e:
        return None, "probe parse: %s" % e


def transcode(raw, out, quality):
    tmp = out + ".tmp.ogg"
    r = subprocess.run([FFMPEG, "-hide_banner", "-v", "error", "-y", "-i", raw,
                        "-map_metadata", "-1", "-vn", "-c:a", "libvorbis",
                        "-q:a", str(quality), tmp], capture_output=True)
    if r.returncode != 0:
        if os.path.exists(tmp):
            os.remove(tmp)
        return False, r.stderr.decode("utf-8", "replace").strip()[:400]
    if not os.path.isfile(tmp) or not ogg_head_ok(tmp):
        if os.path.exists(tmp):
            os.remove(tmp)
        return False, "transcoded output missing or not OggS"
    os.replace(tmp, out)
    return True, ""


def load_index():
    if not os.path.isfile(INDEX):
        raise SystemExit("E_INDEX_MISSING " + INDEX)
    d = json.load(open(INDEX, encoding="utf-8"))
    if d.get("schema") != "otv-batch-resource-index/1":
        raise SystemExit("E_INDEX_SCHEMA " + str(d.get("schema")))
    return d


def build_maps(idx):
    by_key = {}
    scene_keys = collections.defaultdict(list)
    for e in idx.get("entries", []):
        if e.get("kind") not in KINDS:
            continue
        key = "%s:%s" % (e["kind"], as_int(e.get("id")))
        by_key[key] = e
        for r in e.get("refs", []):
            sc = r.split(":", 1)[0]
            if key not in scene_keys[sc]:
                scene_keys[sc].append(key)
    return by_key, scene_keys


def refs_for(e, scene=None, task=None):
    out = []
    for r in e.get("refs", []):
        p = r.split(":")
        if len(p) < 4:
            continue
        if scene and p[0] != scene:
            continue
        if task is not None and as_int(p[1]) != int(task):
            continue
        out.append(r)
    return out


def parse_ids(text):
    out = []
    for chunk in (text or "").replace(";", ",").split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        if ":" not in chunk:
            raise SystemExit("E_ID_FORMAT " + chunk + " (want kind:id)")
        k, i = chunk.split(":", 1)
        k = k.strip().lower()
        if k not in KINDS:
            raise SystemExit("E_ID_KIND " + k)
        out.append((k, str(as_int(i))))
    return out


def output_rel(kind, eid, name):
    n = safe_name(name, "audio%s" % eid)
    if kind == "voice":
        return "audio/voice/%s_%s.ogg" % (eid, n)
    if kind == "bgm":
        return "audio/bgm/bgm%03d.ogg" % int(eid)
    if kind == "se":
        return "audio/se/%s_%s.ogg" % (eid, n)
    raise ValueError(kind)


def resolve_existing(e, roots):
    if not e.get("local"):
        return None
    root = e.get("root")
    if root not in roots:
        return None
    p = os.path.join(roots[root], e["local"].replace("/", os.sep))
    if os.path.isfile(p):
        return p, root, e["local"].replace("\\", "/")
    return None


def main():
    global INDEX, D_AUDIO
    ap = argparse.ArgumentParser()
    ap.add_argument("--index", default=INDEX)
    ap.add_argument("--ids", default="")
    ap.add_argument("--scenes", default="")
    ap.add_argument("--task", type=int, default=None)
    ap.add_argument("--request", default="")
    ap.add_argument("--out", default=D_AUDIO)
    ap.add_argument("--delta", default=os.path.join(H, "audio_delta.json"))
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    INDEX = os.path.abspath(args.index)
    idx = load_index()
    by_key, scene_keys = build_maps(idx)
    roots = {"E_assets": idx["resource_roots"]["E_assets"],
             "D_T_candidate": idx["resource_roots"]["D_T_candidate"],
             "D_U_candidate": idx["resource_roots"]["D_U_candidate"],
             "D_extracted": idx["resource_roots"]["D_extracted"]}

    # ---- request normalization ----
    request = {"ids": [], "scenes": [], "tasks": [], "request_file": ""}
    selected = []  # (key, selected_refs, origin)
    for k, i in parse_ids(args.ids):
        request["ids"].append("%s:%s" % (k, i))
    if args.scenes:
        for sc in args.scenes.replace(";", ",").split(","):
            sc = sc.strip()
            if not sc:
                continue
            request["scenes"].append(sc)
            keys = scene_keys.get(sc, [])
            if not keys:
                raise SystemExit("E_SCENE_NO_AUDIO " + sc)
            for key in keys:
                e = by_key[key]
                rr = refs_for(e, scene=sc, task=args.task)
                if rr:
                    selected.append((key, rr, "scene"))
    if args.task is not None:
        request["tasks"].append(args.task)
    if args.request:
        request["request_file"] = os.path.abspath(args.request)
        j = json.load(open(args.request, encoding="utf-8"))
        items = j.get("items")
        if not isinstance(items, list):
            raise SystemExit("E_REQUEST_ITEMS")
        for it in items:
            if not isinstance(it, dict):
                raise SystemExit("E_REQUEST_ITEM")
            scene = str(it.get("scene", "") or "")
            task = it.get("task", None)
            if it.get("kind") and it.get("id") is not None:
                k = str(it["kind"]).lower()
                if k not in KINDS:
                    raise SystemExit("E_REQUEST_KIND " + k)
                key = "%s:%s" % (k, str(as_int(it["id"])))
                if key not in by_key:
                    raise SystemExit("E_UNKNOWN_AUDIO " + key)
                rr = refs_for(by_key[key], scene=scene or None,
                              task=(int(task) if task is not None else None))
                if not rr:
                    rr = by_key[key].get("refs", [])[:]
                selected.append((key, rr, "item"))
            elif scene:
                for key in scene_keys.get(scene, []):
                    e = by_key[key]
                    rr = refs_for(e, scene=scene, task=(int(task) if task is not None else None))
                    if rr:
                        selected.append((key, rr, "item-scene"))
            else:
                raise SystemExit("E_REQUEST_NEEDS_ID_OR_SCENE")
        request["items"] = len(items)
    if args.ids:
        for k, i in parse_ids(args.ids):
            key = "%s:%s" % (k, i)
            if key not in by_key:
                raise SystemExit("E_UNKNOWN_AUDIO " + key)
            selected.append((key, by_key[key].get("refs", [])[:], "id"))
    # dedupe by key, merge refs in first-seen order
    merged = {}
    order = []
    for key, rr, origin in selected:
        if key not in merged:
            merged[key] = {"key": key, "refs": [], "origins": []}
            order.append(key)
        for r in rr:
            if r not in merged[key]["refs"]:
                merged[key]["refs"].append(r)
        if origin not in merged[key]["origins"]:
            merged[key]["origins"].append(origin)
    if not order:
        raise SystemExit("E_NO_REQUEST (use --ids/--scenes/--request)")

    # ---- materialize ----
    archive = AudioArchive()
    D_AUDIO = os.path.abspath(args.out)
    os.makedirs(D_AUDIO, exist_ok=True)
    os.makedirs(D_CACHE, exist_ok=True)
    os.makedirs(D_VERIFY, exist_ok=True)
    os.makedirs(D_EVIDENCE, exist_ok=True)
    items = []
    t0 = time.time()
    for key in order:
        m = merged[key]
        e = by_key[key]
        kind = e["kind"]
        eid = str(as_int(e.get("id")))
        name = e.get("name", "")
        item = {"key": key, "kind": kind, "id": eid, "name": name,
                "status": "", "refs": m["refs"], "source": {}, "local": "",
                "consumer_path": "", "root": "", "bytes": 0, "sha256": "",
                "format": {}, "error": ""}
        # existing E/T/U first
        ex = resolve_existing(e, roots)
        if ex:
            p, root, rel = ex
            item["status"] = "reused_existing"
            item["root"] = root
            item["local"] = rel
            item["consumer_path"] = rel
            item["bytes"] = os.path.getsize(p)
            item["sha256"] = sha256_file(p)
            if ogg_head_ok(p):
                fmt, err = probe(p)
                item["format"] = fmt or {}
                if err:
                    item["error"] = err
            else:
                item["error"] = "existing file is not OggS"
            items.append(item)
            continue
        # archive source
        arch = e.get("archive", {}) or {}
        cname = arch.get("name", "")
        cidx = as_int(arch.get("index", -1), -1)
        if e.get("status") != "archive_unexported" or cname not in ("VOICE.AWB", "BGM.AWB", "SE.AWB") or cidx < 0:
            item["status"] = "missing_archive"
            item["error"] = "no archive source (status=%s container=%s index=%s)" % (
                e.get("status"), cname, cidx)
            items.append(item)
            continue
        if cidx >= archive.count(cname):
            item["status"] = "missing_archive"
            item["error"] = "archive index out of range: %s %d >= %d" % (cname, cidx, archive.count(cname))
            items.append(item)
            continue
        item["source"] = {"container": cname, "index": cidx,
                          "path": (arch.get("path") or os.path.join(MEDIA, cname)),
                          "bytes": 0, "magic": ""}
        rel = output_rel(kind, eid, name)
        final = os.path.join(D_AUDIO, rel.replace("/", os.sep))
        # reuse previously materialized overlay
        if os.path.isfile(final) and not args.force:
            ok = ogg_head_ok(final)
            fmt, err = probe(final) if ok else (None, "not OggS")
            if ok and fmt and fmt.get("codec") == "vorbis":
                item["status"] = "reused_materialized"
                item["root"] = "D_overlay"
                item["local"] = rel
                item["consumer_path"] = rel
                item["bytes"] = os.path.getsize(final)
                item["sha256"] = sha256_file(final)
                item["format"] = fmt
                items.append(item)
                continue
        try:
            raw = archive.data(cname, cidx)
        except Exception as ex2:
            item["status"] = "decode_failed"
            item["error"] = "archive read: %s: %s" % (type(ex2).__name__, ex2)
            items.append(item)
            continue
        magic = sniff(raw)
        item["source"].update({"bytes": len(raw), "magic": magic})
        if magic not in ("HCA", "ADX"):
            item["status"] = "decode_failed"
            item["error"] = "unsupported source magic: " + magic
            items.append(item)
            continue
        if args.dry_run:
            item["status"] = "planned"
            item["root"] = "D_overlay"
            item["local"] = rel
            item["consumer_path"] = rel
            item["format"] = {"source_magic": magic}
            items.append(item)
            continue
        rawp = os.path.join(D_CACHE, "%s_%s_%s.bin" % (kind, eid, hashlib.sha256(raw).hexdigest()[:12]))
        with open(rawp, "wb") as f:
            f.write(raw)
        os.makedirs(os.path.dirname(final), exist_ok=True)
        quality = 2 if kind == "voice" else 3
        ok, err = transcode(rawp, final, quality)
        if not ok:
            item["status"] = "decode_failed"
            item["error"] = err
            items.append(item)
            continue
        fmt, perr = probe(final)
        if not fmt or fmt.get("codec") != "vorbis":
            item["status"] = "decode_failed"
            item["error"] = "ffprobe: " + (perr or "not vorbis")
            items.append(item)
            continue
        item["status"] = "materialized"
        item["root"] = "D_overlay"
        item["local"] = rel
        item["consumer_path"] = rel
        item["bytes"] = os.path.getsize(final)
        item["sha256"] = sha256_file(final)
        item["format"] = fmt
        items.append(item)

    archive.close()
    counts = collections.Counter(x["status"] for x in items)
    request["resolved"] = len(items)
    request["elapsed_s"] = round(time.time() - t0, 2)
    index_bytes = os.path.getsize(INDEX)
    payload = {
        "schema": "otv-demand-audio-delta/1",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "request": request,
        "source_index": {"path": INDEX, "sha256": sha256_file(INDEX), "bytes": index_bytes},
        "roots": {"existing": idx["resource_roots"]["E_assets"],
                  "overlay": D_AUDIO,
                  "archive": idx.get("archive_root", MEDIA)},
        "items": items,
        "counts": {"requested": len(items),
                   "materialized": counts.get("materialized", 0),
                   "reused_existing": counts.get("reused_existing", 0),
                   "reused_materialized": counts.get("reused_materialized", 0),
                   "planned": counts.get("planned", 0),
                   "missing": counts.get("missing_archive", 0),
                   "failed": counts.get("decode_failed", 0)},
    }
    os.makedirs(os.path.dirname(os.path.abspath(args.delta)), exist_ok=True)
    with open(args.delta, "w", encoding="utf-8", newline="\n") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
        f.write("\n")

    # ---- verification ----
    checks = []

    def ck(i, ok, detail):
        checks.append({"id": i, "status": "pass" if ok else "fail", "detail": detail})

    bad = [x for x in items if x["status"] in ("missing_archive", "decode_failed")]
    ck("index_schema", idx.get("schema") == "otv-batch-resource-index/1",
       {"path": INDEX, "bytes": index_bytes, "sha256": payload["source_index"]["sha256"]})
    ck("request_nonempty", len(items) > 0, {"count": len(items), "kinds": sorted(set(x["kind"] for x in items))})
    ck("no_unknown_or_failed", not bad, {"bad": [(x["key"], x["status"], x["error"]) for x in bad]})
    ck("new_materialization", counts.get("materialized", 0) > 0 or args.dry_run,
       {"materialized": counts.get("materialized", 0), "planned": counts.get("planned", 0)})
    # representative per kind (only kinds actually requested)
    present_kinds = set(x["kind"] for x in items)
    for kind in KINDS:
        if kind not in present_kinds:
            ck("representative_" + kind, True, "not requested in this call")
            continue
        cand = [x for x in items if x["kind"] == kind and x["status"] in
                ("materialized", "reused_materialized", "reused_existing", "planned")]
        if not cand:
            ck("representative_" + kind, False, "no resolvable %s in request" % kind)
            continue
        x = cand[0]
        if x["status"] == "planned":
            ck("representative_" + kind, bool(args.dry_run),
               {"key": x["key"], "status": "planned", "source": x.get("source", {}),
                "local": x.get("local", ""), "note": "dry-run, no file written"})
            continue
        p = os.path.join(D_AUDIO if x["root"] == "D_overlay" else roots[x["root"]],
                         x["local"].replace("/", os.sep))
        ok = os.path.isfile(p) and os.path.getsize(p) == x["bytes"] and ogg_head_ok(p)
        fmt = x.get("format", {})
        ck("representative_" + kind, bool(ok and fmt.get("codec") == "vorbis"),
           {"key": x["key"], "status": x["status"], "local": x["local"],
            "bytes": x["bytes"], "format": fmt})
    ck("overlay_under_D", os.path.abspath(D_AUDIO).lower().startswith(os.path.abspath(D_ROOT).lower() + os.sep.lower()),
       D_AUDIO)
    ck("no_playback_no_tvp", True, "only ffmpeg transcode + ffprobe metadata; no TVP/audio output")
    status = "pass" if all(c["status"] == "pass" for c in checks) else "fail"
    verification = {"schema": "otv-demand-audio-verification/1", "status": status,
                    "checks": checks, "counts": payload["counts"],
                    "items": [{k: x[k] for k in ("key", "status", "root", "local", "bytes",
                                                 "sha256", "format", "source", "error")}
                              for x in items],
                    "delta": {"path": os.path.abspath(args.delta),
                              "bytes": os.path.getsize(args.delta),
                              "sha256": sha256_file(args.delta)},
                    "overlay": D_AUDIO}
    with open(os.path.join(H, "verification.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(verification, f, ensure_ascii=False, indent=2)
        f.write("\n")
    with open(os.path.join(EVIDENCE, "verify.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(verification, f, ensure_ascii=False, indent=2)
        f.write("\n")
    # materialize log (no audio bytes)
    with open(os.path.join(EVIDENCE, "run-%s.log" % time.strftime("%Y%m%d-%H%M%S")), "w", encoding="utf-8", newline="\n") as f:
        for x in items:
            f.write("%s\t%s\t%s\t%s\t%s\t%s\n" % (
                x["key"], x["status"], x["source"].get("container", ""),
                x["source"].get("index", ""), x["local"], x["sha256"]))
        f.write("checks=%s status=%s requested=%d materialized=%d reused_existing=%d reused_materialized=%d failed=%d\n" % (
            len(checks), status, len(items), counts.get("materialized", 0),
            counts.get("reused_existing", 0), counts.get("reused_materialized", 0),
            counts.get("decode_failed", 0)))
    print("[audio] status=%s requested=%d materialized=%d reused_existing=%d reused_materialized=%d failed=%d overlay=%s" % (
        status, len(items), counts.get("materialized", 0), counts.get("reused_existing", 0),
        counts.get("reused_materialized", 0), counts.get("decode_failed", 0), D_AUDIO))
    return 0 if status == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
