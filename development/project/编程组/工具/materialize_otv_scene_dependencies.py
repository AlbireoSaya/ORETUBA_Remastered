#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
materialize_otv_scene_dependencies.py — on-demand OTV scene/task resource materializer
=====================================================================================
Apeiria 41 / OTV library resource binding.

Consumes resource_binding_index.json and materializes only the resources for an
explicit scene/task request.  Archived audio is fetched through the confirmed
H41S materializer by exact AWB/CPK index; local images are copied/hardlinked
only when requested.  Missing/deferred/semantic entries are reported, never
filled with placeholders.

API (33 reads README):
  --index       resource_binding_index.json
  --scenes      S01_02D1,S01_02D2
  --scene-tasks S01_02C:238-245,S01_02D1:*
  --tasks       global task id filter (optional)
  --ids         voice:11667,bgm:81 (optional)
  --request     JSON request file (optional)
  --out         D/materialized/<run>
  --delta       H/resource_delta.json (explicit; never the old H default)
  --mode        auto|reuse|no-audio|dry-run
  --force       re-materialize existing OGG
  --no-prepare  only materialize/copy, do not emit prepared scenes

Outputs:
  <out>/assets/otv/...                 selected local/audio resources
  <out>/scene_library/scenes/*.tjs     prepared scene files (source text local-only)
  <out>/scene_library/index_fragment.tjs
  <out>/binding_manifest.json
  <out>/audio_delta.json               H41S overlay delta (if audio requested)
  H/resource_delta.json                merged delta (materialized + prepared)
  H/evidence/<run>.json                headless run evidence
"""
import argparse
import collections
import hashlib
import importlib.util
import json
import os
import re
import shutil
import sys
import time

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = r"E:\ZCode Workspace\Galgame"
ISSUE = os.path.join(ROOT, r"子代理工作区\ISSUE-20261011-02")
H41S = os.path.join(ISSUE, "dispatch-20261031-node5-otv-demand-audio-materialization")
MATERIALIZER = os.path.join(H41S, "materialize_otv_audio.py")
H41R_INDEX = os.path.join(ISSUE, "dispatch-20261031-node5-otv-batch-resource-preparation",
                          "resource_index.json")
EXPECTED_MATERIALIZER_SHA = \
    "97bbe6053178026733186191b4441db3ee62f825353c80ca28ecc79ce64c0cdb"

D_ROOT = os.path.join(r"D:\E盘暂存\codex借用\ISSUE-20261011-02",
                      "dispatch-20261101-node5-otv-library-resource-binding")
D_CACHE = os.path.join(D_ROOT, "cache")
D_REQUESTS = os.path.join(D_ROOT, "requests")
D_EVIDENCE = os.path.join(D_ROOT, "evidence")
D_MATERIALIZED = os.path.join(D_ROOT, "materialized")

G59_ASSETS = os.path.join(
    r"D:\E盘暂存\codex借用\临时",
    "bulk-source-library-production-20261101-59", "candidate", "otv", "game",
    "assets", "otv")

AUDIO_KINDS = ("voice", "bgm", "se")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def write_json(path, payload):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, path)


def as_int(v, default=0):
    try:
        return int(str(v).strip())
    except Exception:
        return default


def norm_rel(rel):
    return str(rel or "").replace("\\", "/").strip("/")


def safe_join(root, rel):
    return os.path.join(root, norm_rel(rel).replace("/", os.sep))


def sha256_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def import_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def parse_scene_tasks(spec):
    out = {}
    for chunk in (spec or "").replace(";", ",").split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        if ":" in chunk:
            sid, rng = chunk.split(":", 1)
        else:
            sid, rng = chunk, "*"
        sid = sid.strip()
        if rng.strip() in ("", "*", "all"):
            out[sid] = None
            continue
        ids = set()
        for part in rng.split("+"):
            part = part.strip()
            if "-" in part:
                a, b = part.split("-", 1)
                ids.update(range(int(a), int(b) + 1))
            elif part:
                ids.add(int(part))
        out[sid] = ids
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
        if k not in AUDIO_KINDS:
            raise SystemExit("E_ID_KIND " + k)
        out.append((k, str(as_int(i))))
    return out


def root_path(catalog, root):
    if root == "D_G59_assets":
        return G59_ASSETS
    return catalog.get("roots", {}).get(root, "")


def selected_from_scene(catalog, sid, task_filter):
    scene = None
    for sc in catalog["scenes"]:
        if sc["id"] == sid:
            scene = sc
            break
    if scene is None:
        raise SystemExit("E_SCENE_UNKNOWN " + sid)
    out = []
    for r in scene.get("ref_map", []):
        if task_filter is not None and r["t"] not in task_filter:
            continue
        key = r["k"]
        if key not in catalog["entries"]:
            raise SystemExit("E_KEY_UNKNOWN " + key)
        out.append({"key": key, "ref": "%s:%d:%d:%s" % (sid, r["t"], r["l"], r["f"]),
                    "scene": sid, "task": r["t"], "line": r["l"], "field": r["f"]})
    return out


def select_request(catalog, path):
    req = load_json(path)
    out = []
    for it in req.get("items", []):
        if not isinstance(it, dict):
            raise SystemExit("E_REQUEST_ITEM")
        sid = str(it.get("scene", "") or "")
        if it.get("kind") and it.get("id") is not None:
            k = str(it["kind"]).lower()
            if k not in AUDIO_KINDS:
                raise SystemExit("E_REQUEST_KIND " + k)
            key = "%s:%s" % (k, as_int(it["id"]))
            if key not in catalog["entries"]:
                raise SystemExit("E_REQUEST_KEY " + key)
            out.append({"key": key, "ref": "", "scene": sid,
                        "task": it.get("task"), "line": -1, "field": ""})
            continue
        if not sid:
            raise SystemExit("E_REQUEST_NEEDS_SCENE_OR_ID")
        tasks = it.get("tasks")
        task_filter = None
        if isinstance(tasks, list):
            task_filter = {int(x) for x in tasks}
        elif it.get("task") is not None:
            task_filter = {int(it["task"])}
        out.extend(selected_from_scene(catalog, sid, task_filter))
    return out


def materialize_local(catalog, selected, out, mode, force):
    copied = []
    reused = []
    gaps = []
    seen = set()
    for s in selected:
        key = s["key"]
        if key in seen:
            continue
        seen.add(key)
        e = catalog["entries"][key]
        m = e.get("mode", "")
        if m in ("local", "local_cache"):
            rp = root_path(catalog, e.get("root", ""))
            if not rp or not e.get("local"):
                gaps.append({"key": key, "kind": e.get("kind"), "status": "local_unresolved",
                             "reason": "no root/local"})
                continue
            src = safe_join(rp, e["local"])
            if not os.path.isfile(src):
                gaps.append({"key": key, "kind": e.get("kind"), "status": "local_missing",
                             "reason": src})
                continue
            rel = norm_rel(e.get("consumer", ""))
            if rel.startswith("assets/otv/"):
                rel = rel[len("assets/otv/"):]
            dst = safe_join(os.path.join(out, "assets", "otv"), rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            want_sha = e.get("sha256", "")
            if os.path.isfile(dst) and not force:
                got = sha256_file(dst)
                if (not want_sha or got == want_sha) and os.path.getsize(dst) == e.get("bytes"):
                    reused.append({"key": key, "kind": e.get("kind"),
                                   "consumer": "assets/otv/" + rel,
                                   "bytes": os.path.getsize(dst), "sha256": got,
                                   "status": "reused_local"})
                    continue
            if mode == "dry-run":
                copied.append({"key": key, "kind": e.get("kind"),
                               "consumer": "assets/otv/" + rel,
                               "bytes": os.path.getsize(src),
                               "sha256": e.get("sha256", ""),
                               "status": "planned"})
                continue
            shutil.copy2(src, dst)
            got = sha256_file(dst)
            if want_sha and got != want_sha:
                raise SystemExit("E_LOCAL_COPY_SHA " + key)
            copied.append({"key": key, "kind": e.get("kind"),
                           "consumer": "assets/otv/" + rel,
                           "bytes": os.path.getsize(dst), "sha256": got,
                           "status": "copied_local"})
        elif m == "local_movie":
            gaps.append({"key": key, "kind": e.get("kind"),
                         "status": "frontend_unsupported",
                         "reason": "movie consumer is movies/<name>.mp4; not copied by this helper"})
        elif m in ("missing", "deferred_alias", "semantic", "archive_movie",
                   "archive_bad", "local_missing", "local_sha_mismatch", "unknown"):
            gaps.append({"key": key, "kind": e.get("kind"), "status": m,
                         "reason": e.get("notes", "")})
    return copied, reused, gaps


def run_audio_materializer(audio_keys, out_assets, audio_delta, mode, force):
    if not audio_keys:
        return {"requested": 0, "materialized": 0, "reused": 0, "failed": 0,
                "missing": 0, "returncode": 0}
    if mode == "dry-run":
        return {"requested": len(audio_keys), "planned": len(audio_keys),
                "materialized": 0, "reused": 0, "failed": 0, "missing": 0,
                "returncode": 0}
    if mode == "reuse":
        if not os.path.isfile(audio_delta):
            raise SystemExit("E_REUSE_DELTA_MISSING " + audio_delta)
        delta = load_json(audio_delta)
        by_key = {i.get("key"): i for i in delta.get("items", [])}
        verified = 0
        failed = 0
        details = []
        for key in audio_keys:
            item = by_key.get(key)
            src = ""
            if item and item.get("root") == "D_overlay" and item.get("local"):
                src = safe_join(out_assets, item["local"])
            ok = bool(item and src and os.path.isfile(src) and
                      item.get("bytes") == os.path.getsize(src) and
                      item.get("sha256") == sha256_file(src))
            if ok:
                with open(src, "rb") as f:
                    ok = f.read(4) == b"OggS"
            if ok:
                verified += 1
            else:
                failed += 1
                details.append({"key": key, "ok": False,
                                "local": item.get("local", "") if item else ""})
        return {"requested": len(audio_keys), "materialized": 0,
                "reused": verified, "failed": failed, "missing": 0,
                "returncode": 0 if failed == 0 else 1,
                "verified": verified, "details": details}
    if not os.path.isfile(MATERIALIZER):
        raise SystemExit("E_MATERIALIZER_MISSING " + MATERIALIZER)
    got = sha256_file(MATERIALIZER)
    if got != EXPECTED_MATERIALIZER_SHA:
        raise SystemExit("E_MATERIALIZER_SHA %s != %s" % (got, EXPECTED_MATERIALIZER_SHA))
    mod = import_module(MATERIALIZER, "otv_h41s_materializer")
    # Never write the old H41S H/evidence; rebind to this H/D.
    mod.H = os.path.join(HERE, "evidence", "audio_materialize")
    mod.D_ROOT = D_ROOT
    mod.D_CACHE = os.path.join(D_CACHE, "audio")
    mod.D_VERIFY = os.path.join(D_ROOT, "cache", "audio_verify")
    mod.D_EVIDENCE = os.path.join(D_EVIDENCE, "audio_materialize")
    mod.EVIDENCE = os.path.join(mod.H, "evidence")
    # H41S speaks the frozen H41R schema, not this H's binding schema.
    mod.INDEX = H41R_INDEX
    for d in (mod.H, mod.EVIDENCE, mod.D_CACHE, mod.D_VERIFY, mod.D_EVIDENCE):
        os.makedirs(d, exist_ok=True)
    args = ["--index", H41R_INDEX, "--ids", ",".join(audio_keys),
            "--out", out_assets, "--delta", audio_delta]
    if force:
        args.append("--force")
    old_argv = sys.argv[:]
    old_temp = (os.environ.get("TEMP"), os.environ.get("TMP"))
    temp = os.path.join(D_CACHE, "temp")
    os.makedirs(temp, exist_ok=True)
    os.environ["TEMP"] = temp
    os.environ["TMP"] = temp
    sys.argv = [MATERIALIZER] + args
    t0 = time.time()
    try:
        rc = mod.main()
    except SystemExit as e:
        rc = int(e.code or 0)
    finally:
        sys.argv = old_argv
        if old_temp[0] is not None:
            os.environ["TEMP"] = old_temp[0]
        else:
            os.environ.pop("TEMP", None)
        if old_temp[1] is not None:
            os.environ["TMP"] = old_temp[1]
        else:
            os.environ.pop("TMP", None)
    delta = load_json(audio_delta) if os.path.isfile(audio_delta) else {"items": []}
    counts = collections.Counter(i.get("status") for i in delta.get("items", []))
    return {"requested": len(audio_keys), "returncode": rc,
            "elapsed_s": round(time.time() - t0, 2),
            "materialized": counts.get("materialized", 0),
            "reused": counts.get("reused_materialized", 0) + counts.get("reused_existing", 0),
            "failed": counts.get("decode_failed", 0),
            "missing": counts.get("missing_archive", 0),
            "delta": {"path": audio_delta, "bytes": os.path.getsize(audio_delta),
                      "sha256": sha256_file(audio_delta)}}


def annotate_audio_delta(audio_delta, out_assets):
    if not os.path.isfile(audio_delta):
        return {}
    delta = load_json(audio_delta)
    by_key = {}
    for item in delta.get("items", []):
        key = item.get("key", "")
        local = item.get("local", "")
        root = item.get("root", "")
        if root == "D_overlay" and local:
            item["_source_path"] = safe_join(out_assets, local)
        else:
            item["_source_path"] = ""
        if local:
            item["consumer"] = "assets/otv/" + norm_rel(local)
        by_key[key] = item
    write_json(audio_delta, delta)
    return by_key


def merge_delta(delta_path, run, copied, audio_items, prepared, gaps):
    if os.path.isfile(delta_path):
        delta = load_json(delta_path)
    else:
        delta = {"schema": "otv-library-resource-delta/1",
                 "summary": {}, "materialized": [], "prepared_scenes": [], "runs": []}
    delta.setdefault("summary", {})
    delta.setdefault("materialized", [])
    delta.setdefault("prepared_scenes", [])
    delta.setdefault("runs", [])
    existing = {m.get("key"): m for m in delta["materialized"] if m.get("key")}
    first = {"materialized", "copied_local"}
    for item in copied + audio_items:
        key = item.get("key")
        if not key:
            continue
        rec = dict(item)
        rec.pop("_source_path", None)
        old = existing.get(key)
        if old and old.get("status") in first and rec.get("status") not in first:
            for f in ("consumer", "consumer_path"):
                if not old.get(f) and rec.get(f):
                    old[f] = rec[f]
            continue
        existing[key] = rec
    delta["materialized"] = sorted(existing.values(), key=lambda x: x.get("key", ""))
    prepared_ids = {p.get("id") for p in delta["prepared_scenes"]}
    for p in prepared:
        if p.get("id") not in prepared_ids:
            delta["prepared_scenes"].append(p)
    delta["runs"].append(run)
    auto_runs = [r for r in delta["runs"] if r.get("mode") != "reuse"]
    reuse_runs = [r for r in delta["runs"] if r.get("mode") == "reuse"]
    delta["runs"] = auto_runs + (reuse_runs[-1:] if reuse_runs else [])
    # The H41S delta file is rewritten by later reuse/annotation passes; keep all
    # historical run records pointing at the current bytes/SHA, not a stale one.
    audio_paths = set()
    for r in delta["runs"]:
        a = r.get("audio")
        if isinstance(a, dict):
            p = (a.get("delta") or {}).get("path")
            if p:
                audio_paths.add(p)
    for p in audio_paths:
        if os.path.isfile(p):
            for r in delta["runs"]:
                a = r.get("audio")
                if isinstance(a, dict) and (a.get("delta") or {}).get("path") == p:
                    a["delta"]["sha256"] = sha256_file(p)
                    a["delta"]["bytes"] = os.path.getsize(p)
    new_files = [m for m in delta["materialized"]
                 if m.get("status") in first]
    delta["summary"]["audio_materialized_new"] = sum(
        1 for m in new_files if m.get("kind") in AUDIO_KINDS and
        m.get("status") == "materialized")
    delta["summary"]["files_materialized_new"] = len(new_files)
    delta["summary"]["bytes_materialized_new"] = sum(int(m.get("bytes") or 0)
                                                     for m in new_files)
    write_json(delta_path, delta)
    return delta


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--index", default=os.path.join(HERE, "resource_binding_index.json"))
    ap.add_argument("--scenes", default="")
    ap.add_argument("--scene-tasks", default="")
    ap.add_argument("--tasks", default="")
    ap.add_argument("--ids", default="")
    ap.add_argument("--request", default="")
    ap.add_argument("--out", default="")
    ap.add_argument("--delta", default=os.environ.get("OTV_RESOURCE_DELTA", ""),
                        help="explicit delta path; never the old helper default")
    ap.add_argument("--mode", default="auto",
                    choices=("auto", "reuse", "no-audio", "dry-run"))
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--no-prepare", action="store_true")
    args = ap.parse_args()

    index_path = os.path.abspath(args.index)
    if not os.path.isfile(index_path):
        raise SystemExit("E_INDEX_MISSING " + index_path)
    catalog = load_json(index_path)
    if catalog.get("schema") != "otv-library-resource-binding/1":
        raise SystemExit("E_INDEX_SCHEMA " + str(catalog.get("schema")))
    out = os.path.abspath(args.out or os.path.join(D_MATERIALIZED, "run"))
    os.makedirs(out, exist_ok=True)
    os.makedirs(D_REQUESTS, exist_ok=True)
    os.makedirs(D_EVIDENCE, exist_ok=True)
    audio_delta = os.path.join(out, "audio_delta.json")
    out_assets = os.path.join(out, "assets", "otv")

    selected = []
    specs = {}
    if args.scene_tasks:
        specs = parse_scene_tasks(args.scene_tasks)
    elif args.scenes:
        specs = parse_scene_tasks(args.scenes)
    global_tasks = None
    if args.tasks:
        global_tasks = set()
        for part in args.tasks.replace(";", ",").split(","):
            part = part.strip()
            if "-" in part:
                a, b = part.split("-", 1)
                global_tasks.update(range(int(a), int(b) + 1))
            elif part:
                global_tasks.add(int(part))
    for sid, tf in specs.items():
        if global_tasks is not None:
            tf = global_tasks if tf is None else (tf & global_tasks)
        selected.extend(selected_from_scene(catalog, sid, tf))
    if args.ids:
        for k, i in parse_ids(args.ids):
            key = "%s:%s" % (k, i)
            if key not in catalog["entries"]:
                raise SystemExit("E_ID_UNKNOWN " + key)
            selected.append({"key": key, "ref": "", "scene": "", "task": None,
                             "line": -1, "field": ""})
    if args.request:
        selected.extend(select_request(catalog, args.request))
    if not selected and not specs:
        raise SystemExit("E_NO_REQUEST (use --scenes/--scene-tasks/--ids/--request)")

    # Dedup by key, merge refs.
    merged = {}
    for s in selected:
        key = s["key"]
        if key not in merged:
            merged[key] = {"key": key, "refs": [], "scenes": set(), "tasks": set()}
        if s.get("ref"):
            merged[key]["refs"].append(s["ref"])
        if s.get("scene"):
            merged[key]["scenes"].add(s["scene"])
        if s.get("task") is not None:
            merged[key]["tasks"].add(s["task"])
    merged = list(merged.values())
    for m in merged:
        m["scenes"] = sorted(m["scenes"])
        m["tasks"] = sorted(m["tasks"])
        m["refs"] = sorted(set(m["refs"]))

    audio_keys = []
    for m in merged:
        e = catalog["entries"][m["key"]]
        if e.get("mode") == "archive_audio":
            audio_keys.append(m["key"])
    audio_keys = sorted(set(audio_keys), key=lambda x: (x.split(":")[0], as_int(x.split(":")[1])))

    # Request snapshot (derived only).
    request = {
        "schema": "otv-scene-dependency-request/1",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "scenes": sorted(specs),
        "scene_tasks": {k: (sorted(v) if v is not None else "*") for k, v in specs.items()},
        "items": merged,
        "audio_keys": audio_keys,
        "index": {"path": index_path, "sha256": sha256_file(index_path),
                  "bytes": os.path.getsize(index_path)},
        "out": out,
        "mode": args.mode,
    }
    request_path = os.path.join(D_REQUESTS, "request_%s.json" %
                                time.strftime("%Y%m%d-%H%M%S"))
    write_json(request_path, request)

    print("[select] entries=%d audio=%d scenes=%s out=%s"
          % (len(merged), len(audio_keys), ",".join(sorted(specs)), out))
    copied, reused, gaps = materialize_local(catalog, merged, out, args.mode, args.force)
    audio_meta = {"requested": 0}
    audio_items = []
    if audio_keys and args.mode != "no-audio":
        audio_meta = run_audio_materializer(audio_keys, out_assets, audio_delta,
                                            args.mode, args.force)
        audio_items = list(annotate_audio_delta(audio_delta, out_assets).values())
        # Only selected keys are considered.
        audio_items = [a for a in audio_items if a.get("key") in set(audio_keys)]
    elif audio_keys:
        gaps.extend({"key": k, "kind": "audio", "status": "deferred",
                     "reason": "no-audio mode"} for k in audio_keys)
        audio_meta = {"requested": len(audio_keys), "deferred": len(audio_keys)}

    prepared = []
    prepare_rc = 0
    if not args.no_prepare and specs:
        prep = import_module(os.path.join(HERE, "prepare_otv_scene_resources.py"),
                             "otv_prepare_scene_resources")
        prep_args = argparse.Namespace(
            build=False,
            scenes="",
            scene_tasks=",".join(
                "%s:%s" % (sid, ("*" if tf is None else
                                 "%d-%d" % (min(tf), max(tf))))
                for sid, tf in specs.items()),
            index=index_path,
            out=out,
            audio_delta=audio_delta if os.path.isfile(audio_delta) else "",
            verify=False,
        )
        prepare_rc = prep.cmd_prepare(prep_args)
        manifest_path = os.path.join(out, "binding_manifest.json")
        if os.path.isfile(manifest_path):
            manifest = load_json(manifest_path)
            prepared = manifest.get("scenes", [])

    run = {
        "at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "mode": args.mode,
        "out": out,
        "request": {"path": request_path, "sha256": sha256_file(request_path)},
        "selected": len(merged),
        "audio": audio_meta,
        "copied": len(copied),
        "reused_local": len(reused),
        "gaps": len(gaps),
        "prepared": len(prepared),
        "prepare_rc": prepare_rc,
    }
    if args.mode != "dry-run":
        delta = merge_delta(os.path.abspath(args.delta), run, copied + reused,
                            audio_items, prepared, gaps)
    else:
        delta = {"summary": {}, "prepared_scenes": prepared, "runs": [run]}
    audio_bad = (int(audio_meta.get("failed") or 0) +
                 int(audio_meta.get("missing") or 0))
    local_bad = [g for g in gaps if g.get("status") in
                 ("local_unresolved", "local_missing")]
    evidence = {
        "schema": "otv-scene-dependency-materialization/1",
        "status": "pass" if not local_bad and audio_bad == 0 and prepare_rc == 0 else "fail",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "index": {"path": index_path, "sha256": sha256_file(index_path)},
        "out": out,
        "scenes": sorted(specs),
        "selected_entries": len(merged),
        "audio_keys": audio_keys,
        "audio": audio_meta,
        "copied": copied,
        "reused_local": reused,
        "gaps": gaps,
        "prepared": prepared,
        "binding_manifest": {
            "path": os.path.join(out, "binding_manifest.json"),
            "sha256": sha256_file(os.path.join(out, "binding_manifest.json"))
            if os.path.isfile(os.path.join(out, "binding_manifest.json")) else "",
        },
        "delta": {"path": os.path.abspath(args.delta),
                  "sha256": sha256_file(os.path.abspath(args.delta))},
        "no_gui": True,
        "not_verified": [
            "TJS runtime not executed; no TVP/game/movie started",
            "audio not played; no human AV",
            "entry/initial flags for prepared scenes remain unproven (33 owner)",
        ],
    }
    evidence_path = os.path.join(D_EVIDENCE, "materialize_%s.json" %
                                 time.strftime("%Y%m%d-%H%M%S"))
    write_json(evidence_path, evidence)
    write_json(os.path.join(HERE, "evidence", "materialize_latest.json"), evidence)

    print("[materialize] copied=%d reused=%d audio(materialized=%d reused=%d failed=%d) "
          "prepared=%d gaps=%d"
          % (len(copied), len(reused), audio_meta.get("materialized", 0),
             audio_meta.get("reused", 0), audio_meta.get("failed", 0),
             len(prepared), len(gaps)))
    print("[materialize] %s sha256=%s" % (out, sha256_file(os.path.join(out, "binding_manifest.json"))
                                          if os.path.isfile(os.path.join(out, "binding_manifest.json")) else ""))
    print("[delta] %s sha256=%s" % (os.path.abspath(args.delta),
                                    sha256_file(os.path.abspath(args.delta))))
    if gaps:
        for g in gaps:
            print("[gap] %s %s %s" % (g.get("key", ""), g.get("status", ""),
                                      g.get("reason", "")))
    return 0 if evidence["status"] == "pass" and prepare_rc == 0 else 2


if __name__ == "__main__":
    sys.exit(main())
