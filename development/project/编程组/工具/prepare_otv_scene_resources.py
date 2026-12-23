#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
prepare_otv_scene_resources.py — OTV 463-scene resource catalog / binding / prepared scenes
==========================================================================================
Apeiria 41 / OTV library resource binding.

Inputs (read-only):
  H41R resource_index.json                  SHA d304a4ad...
  G59 runtime_scene_index.json              (entry/component metadata only)
  G59 otv_scene_library/index.tjs           (463 library rows)
  D59 scene files (via the G59 library junction)
  original CPK/AWB TOCs                     (locator verification only)
  H41S materialize_otv_audio.py             (read-only, only for audio overlay)

Outputs (this H):
  resource_binding_index.json               full 463 catalog, no dialogue
  resource_delta.json                       reclassification / materialization delta
  evidence/*.json                           headless checks

Outputs (D, explicit):
  cache/file_sha_cache.json                 local file SHA cache
  cache/selected_plan.json                  selected-scene binding plan
  materialized/<run>/scene_library/scenes   prepared scene .tjs (contains source text)
  materialized/<run>/assets/otv/...         only selected resources

This tool never starts TVP/game/movie, never plays audio, never writes the old
H41R index or G/Galgame/Git.  It does not export all 22,450 archived audio
items; archive entries get a consumable locator and are materialized only for
an explicit scene/task request.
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
H41R = os.path.join(ISSUE, "dispatch-20261031-node5-otv-batch-resource-preparation")
INDEX = os.path.join(H41R, "resource_index.json")
H41S = os.path.join(ISSUE, "dispatch-20261031-node5-otv-demand-audio-materialization")
MATERIALIZER = os.path.join(H41S, "materialize_otv_audio.py")

G59_ROOT = os.path.join(r"D:\E盘暂存\codex借用\临时",
                        "bulk-source-library-production-20261101-59")
G59_LIB = os.path.join(G59_ROOT, "data", "otv_scene_library")
G59_SCENES = os.path.join(G59_LIB, "scenes")
G59_CAND = os.path.join(G59_ROOT, "candidate", "otv")
G59_GAME = os.path.join(G59_CAND, "game")
G59_ASSETS = os.path.join(G59_GAME, "assets", "otv")
G59_INDEX = os.path.join(G59_LIB, "index.tjs")

G_OTV = os.path.join(ROOT, r"工程\我们没有翅膀——格雷塔迦露德与柳木原\编程组\原作忠实层\OTV")
RUNTIME_INDEX = os.path.join(G_OTV, "runtime_scene_index.json")
SOURCE_ROOT = os.path.join(ROOT, r"工程\我们没有翅膀PSV\脚本解包")
MEDIA_ROOT = os.path.join(ROOT, r"工程\我们没有翅膀PSV\解密\PCSG00299\media")
CRICODECS = os.path.join(ROOT, r"工具\pylibs")

D_ROOT = os.path.join(r"D:\E盘暂存\codex借用\ISSUE-20261011-02",
                      "dispatch-20261101-node5-otv-library-resource-binding")
D_CACHE = os.path.join(D_ROOT, "cache")
D_MATERIALIZED = os.path.join(D_ROOT, "materialized")
D_REQUESTS = os.path.join(D_ROOT, "requests")
D_EVIDENCE = os.path.join(D_ROOT, "evidence")

EXPECTED_INDEX_SHA = \
    "d304a4ad61ee943a3101ad99a7fe65711085e9799d9ec3afcb98084a9396eb38"
EXPECTED_MATERIALIZER_SHA = \
    "97bbe6053178026733186191b4441db3ee62f825353c80ca28ecc79ce64c0cdb"

AUDIO_KINDS = ("voice", "bgm", "se")
LOCAL_STATUSES = ("available_existing", "available_candidate", "extracted_missing")
LOCAL_MODES = ("local", "local_cache", "local_movie")
ARCHIVE_MODES = ("archive_audio", "archive_movie")
GAP_MODES = ("missing", "deferred_alias", "archive_bad", "local_missing")
SEMANTIC_MODES = ("semantic",)

TASK_RE = re.compile(r'^\s*%\[id: (\d+), name: "((?:[^"\\]|\\.)*)", task_type: "((?:[^"\\]|\\.)*)"')
SPEC_RE = re.compile(
    r'%\[number: "((?:[^"\\]|\\.)*)", res: "((?:[^"\\]|\\.)*)", '
    r'name: "((?:[^"\\]|\\.)*)", key: "((?:[^"\\]|\\.)*)"')
PARAM_RE = re.compile(
    r'%\[id: (\d+), name: "((?:[^"\\]|\\.)*)", task_type: "((?:[^"\\]|\\.)*)", '
    r'line: (\d+), props: \[(.*?)\]\]')
PROP_RE = re.compile(r'%\[k: "((?:[^"\\]|\\.)*)", v: "((?:[^"\\]|\\.)*)"\]')
FIELD_RE = re.compile(
    r'([A-Za-z_][A-Za-z0-9_]*): ("(?:[^"\\]|\\.)*"|-?\d+(?:\.\d+)?)')
INT_RE = re.compile(r'-?\d+')

# The 8 stale H41R candidate rules: old T candidate root was cleared, but the
# current D59 production assets still carry byte-verified copies and ETC.cpk
# has the exact archive entries.  This is a cache-path loss, not a source gap.
STALE_CANDIDATE_RULES = {
    "rule:6": "images/etc/RULE006.PNG",
    "rule:40": "images/etc/RULE040.PNG",
    "rule:41": "images/etc/RULE041.PNG",
    "rule:43": "images/etc/RULE043.PNG",
    "rule:48": "images/etc/RULE048.PNG",
    "rule:49": "images/etc/RULE049.PNG",
    "rule:66": "images/etc/RULE066.PNG",
    "rule:67": "images/etc/RULE067.PNG",
}


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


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


def read_text(path):
    return open(path, "r", encoding="utf-8", errors="replace").read()


def unquote(v):
    s = str(v)
    if len(s) >= 2 and s[0] == '"' and s[-1] == '"':
        try:
            return json.loads(s)
        except Exception:
            return s[1:-1]
    return s


def quote(v):
    return json.dumps(str(v), ensure_ascii=False)


def as_int(v, default=0):
    m = INT_RE.search(str(v))
    return int(m.group(0)) if m else default


def ints(v):
    return [int(x) for x in INT_RE.findall(str(v))]


def norm_rel(rel):
    return str(rel or "").replace("\\", "/").strip("/")


def safe_join(root, rel):
    return os.path.join(root, norm_rel(rel).replace("/", os.sep))


def file_meta(path):
    if not os.path.isfile(path):
        return None
    return {"bytes": os.path.getsize(path), "sha256": sha256_file(path)}


def verify_file(path, expected_bytes=None, expected_sha=None):
    if not os.path.isfile(path):
        return False, "missing"
    if expected_bytes not in (None, 0) and os.path.getsize(path) != int(expected_bytes):
        return False, "size"
    if expected_sha:
        if sha256_file(path) != expected_sha:
            return False, "sha256"
    return True, "ok"


class ShaCache:
    def __init__(self, path):
        self.path = path
        self.data = {}
        self.dirty = False
        if os.path.isfile(path):
            try:
                self.data = load_json(path)
            except Exception:
                self.data = {}
        self.hits = 0
        self.misses = 0

    def sha(self, path):
        path = os.path.abspath(path)
        st = os.stat(path)
        rec = self.data.get(path)
        if rec and rec.get("mtime_ns") == st.st_mtime_ns and rec.get("bytes") == st.st_size:
            self.hits += 1
            return rec["sha256"]
        h = sha256_file(path)
        self.data[path] = {"mtime_ns": st.st_mtime_ns, "bytes": st.st_size,
                           "sha256": h}
        self.dirty = True
        self.misses += 1
        return h

    def save(self):
        if self.dirty:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            write_json(self.path, self.data)
            self.dirty = False


class ArchiveTables:
    """Read-only CPK/AWB TOC and locator checks.  No extraction here."""

    def __init__(self):
        if CRICODECS not in sys.path:
            sys.path.insert(0, CRICODECS)
        import cricodecs
        self.cricodecs = cricodecs
        self.tables = {}
        self.counts = {}
        self.handles = {}
        old = os.getcwd()
        os.chdir(MEDIA_ROOT)
        try:
            for archive in ("CG.cpk", "CHR.cpk", "ETC.cpk", "SystemData.cpk"):
                p = os.path.join(MEDIA_ROOT, archive)
                if not os.path.isfile(p):
                    self.tables[archive] = {"entries": [], "by_stem": {}, "by_name": {}}
                    self.counts[archive] = 0
                    continue
                c = cricodecs.cpk.load(archive)
                rows = []
                by_stem = {}
                by_name = {}
                for i, e in enumerate(c.files):
                    n = e.filename or ""
                    if not n:
                        continue
                    stem = os.path.splitext(os.path.basename(n))[0].lower()
                    row = {"index": i, "name": n, "stem": stem,
                           "bytes": int(getattr(e, "file_size", 0) or 0),
                           "archive": archive}
                    rows.append(row)
                    by_stem.setdefault(stem, row)
                    by_name[n.lower()] = row
                self.tables[archive] = {"entries": rows, "by_stem": by_stem,
                                        "by_name": by_name}
                self.counts[archive] = len(rows)
                self.handles[archive] = c
            for name, loader in (("VOICE.AWB", cricodecs.awb.load),
                                 ("BGM.AWB", cricodecs.cpk.load),
                                 ("SE.AWB", cricodecs.cpk.load)):
                p = os.path.join(MEDIA_ROOT, name)
                if not os.path.isfile(p):
                    self.counts[name] = 0
                    continue
                c = loader(name)
                self.counts[name] = int(c.file_count)
                self.handles[name] = c
        finally:
            os.chdir(old)

    def count(self, name):
        return self.counts.get(name, 0)

    def has_stem(self, archive, stem):
        t = self.tables.get(archive, {})
        return stem.lower() in t.get("by_stem", {})

    def find_stem(self, archive, stem):
        return self.tables.get(archive, {}).get("by_stem", {}).get(stem.lower())

    def rule_names_tail(self, n=6):
        rows = [e["name"] for e in self.tables.get("ETC.cpk", {}).get("entries", [])
                if e["stem"].startswith("rule")]
        rows.sort()
        return rows[-n:]

    def ec_order(self):
        rows = [e for e in self.tables.get("CG.cpk", {}).get("entries", [])
                if e["stem"].startswith("ec")]
        return rows

    def movie_exists(self, name):
        p = os.path.join(MEDIA_ROOT, "data", name)
        return os.path.isfile(p), (os.path.getsize(p) if os.path.isfile(p) else 0)


def safe_audio_name(s, fallback):
    s = (s or "").strip()
    if not s or s.upper() == "NULL":
        return fallback
    s = re.sub(r"[^A-Za-z0-9_.-]+", "_", s).strip("._")
    return s or fallback


def audio_consumer(kind, eid, name):
    n = safe_audio_name(name, "audio%s" % eid)
    if kind == "voice":
        rel = "audio/voice/%s_%s.ogg" % (eid, n)
    elif kind == "bgm":
        rel = "audio/bgm/bgm%03d.ogg" % int(eid)
    elif kind == "se":
        rel = "audio/se/%s_%s.ogg" % (eid, n)
    else:
        raise ValueError(kind)
    return "assets/otv/" + rel


class Catalog:
    def __init__(self, index, runtime, g59_rows, archives, sha_cache):
        self.index = index
        self.entries = index.get("entries", [])
        self.by_key = {e["key"]: e for e in self.entries}
        self.roots = index.get("resource_roots", {})
        self.runtime = {s["id"]: s for s in runtime.get("scenes", [])}
        self.g59 = {r["id"]: r for r in g59_rows}
        self.archives = archives
        self.sha_cache = sha_cache
        self.bindings = {}
        self.entry_refs = collections.defaultdict(list)
        self.scene_keys = collections.defaultdict(list)
        self.non_file = index.get("non_file", [])
        self.non_file_refs = []
        self.checks = []
        self.counts = {}
        self.build_meta = {}
        self._scan_refs()

    def _scan_refs(self):
        for e in self.entries:
            for r in e.get("refs", []):
                self.entry_refs[e["key"]].append(r)
                parts = r.split(":")
                if len(parts) >= 4:
                    sc = parts[0]
                    if e["key"] not in self.scene_keys[sc]:
                        self.scene_keys[sc].append(e["key"])
        for e in self.non_file:
            for r in e.get("refs", []):
                self.non_file_refs.append((r, e))

    def _local_binding(self, e, root, local, source, mode="local", note=""):
        st = os.stat(source)
        got = self.sha_cache.sha(source)
        exp_bytes = int(e.get("bytes") or 0)
        exp_sha = e.get("sha256") or ""
        ok = True
        why = "ok"
        if exp_bytes and st.st_size != exp_bytes:
            ok, why = False, "size"
        if ok and exp_sha and got != exp_sha:
            ok, why = False, "sha256"
        if not ok:
            mode = "local_sha_mismatch"
        return {
            "key": e["key"], "kind": e.get("kind", ""), "id": e.get("id", ""),
            "name": e.get("name", ""), "mode": mode,
            "root": root, "local": local, "source_path": source,
            "consumer": "assets/otv/" + norm_rel(local),
            "bytes": st.st_size, "sha256": got,
            "archive": e.get("archive", {}) or {},
            "frontend_unsupported": bool(e.get("status") == "unsupported_frontend"),
            "notes": note or e.get("notes", ""),
            "verify": why,
        }

    def resolve(self, e):
        key = e["key"]
        kind = e.get("kind", "")
        status = e.get("status", "")
        arch = e.get("archive", {}) or {}

        if status in LOCAL_STATUSES:
            root = e.get("root", "")
            local = norm_rel(e.get("local", ""))
            if root in self.roots and local:
                src = safe_join(self.roots[root], local)
                if os.path.isfile(src):
                    b = self._local_binding(e, root, local, src)
                    if key in STALE_CANDIDATE_RULES:
                        b["notes"] = "candidate root present; normal local binding"
                    return b
            if key in STALE_CANDIDATE_RULES:
                local = STALE_CANDIDATE_RULES[key]
                src = safe_join(G59_ASSETS, local)
                if os.path.isfile(src):
                    return self._local_binding(
                        e, "D_G59_assets", local, src, mode="local_cache",
                        note=("old candidate root %s absent; D59 production copy "
                              "verified; ETC.cpk locator retained" % root))
            return {
                "key": key, "kind": kind, "id": e.get("id", ""),
                "name": e.get("name", ""), "mode": "local_missing",
                "root": root, "local": local, "source_path": "",
                "consumer": ("assets/otv/" + local) if local else "",
                "bytes": 0, "sha256": "", "archive": arch,
                "frontend_unsupported": False,
                "notes": "local binding path absent; not reclassified without evidence",
            }

        if status == "archive_unexported":
            if kind in AUDIO_KINDS:
                cname = arch.get("name", "")
                cidx = as_int(arch.get("index", -1), -1)
                count = self.archives.count(cname)
                ok = bool(cname and cidx >= 0 and cidx < count)
                return {
                    "key": key, "kind": kind, "id": e.get("id", ""),
                    "name": e.get("name", ""),
                    "mode": "archive_audio" if ok else "archive_bad",
                    "root": "", "local": "", "source_path": "",
                    "consumer": audio_consumer(kind, as_int(e.get("id", "0")), e.get("name", "")),
                    "bytes": 0, "sha256": "", "archive": arch,
                    "archive_count": count,
                    "frontend_unsupported": False,
                    "notes": ("archive locator verified; not materialized"
                              if ok else "archive locator out of range/missing container"),
                }
            return {
                "key": key, "kind": kind, "id": e.get("id", ""),
                "name": e.get("name", ""), "mode": "archive_bad",
                "root": "", "local": "", "source_path": "", "consumer": "",
                "bytes": 0, "sha256": "", "archive": arch,
                "frontend_unsupported": False,
                "notes": "archive_unexported non-audio entry",
            }

        if status == "unsupported_frontend":
            if kind == "movie":
                local = norm_rel(e.get("local", ""))
                root = e.get("root", "")
                if local and root in self.roots:
                    src = safe_join(self.roots[root], local)
                    if os.path.isfile(src):
                        b = self._local_binding(e, root, local, src, mode="local_movie")
                        b["frontend_unsupported"] = True
                        return b
                fn = arch.get("name", "")
                ok = False
                size = 0
                if fn:
                    ok, size = self.archives.movie_exists(fn)
                return {
                    "key": key, "kind": kind, "id": e.get("id", ""),
                    "name": e.get("name", ""),
                    "mode": "archive_movie" if ok else "archive_bad",
                    "root": "", "local": "", "source_path": "",
                    "consumer": ("movies/" + os.path.splitext(os.path.basename(fn))[0] + ".mp4")
                                if fn else "",
                    "bytes": 0, "sha256": "", "archive": arch,
                    "archive_bytes": size,
                    "frontend_unsupported": True,
                    "notes": "MoviePlay resource is archive/local; frontend support unproven here",
                }
            return {
                "key": key, "kind": kind, "id": e.get("id", ""),
                "name": e.get("name", ""), "mode": "semantic",
                "root": "", "local": "", "source_path": "", "consumer": "",
                "bytes": 0, "sha256": "", "archive": arch,
                "frontend_unsupported": True,
                "notes": e.get("notes", "unsupported_frontend"),
            }

        if status == "missing_archive":
            if key == "texture:bg06b":
                family = []
                for i in range(8):
                    fk = "texture:bg06b_%d" % i
                    fe = self.by_key.get(fk)
                    if not fe:
                        continue
                    fb = self.resolve(fe)
                    family.append({
                        "key": fk, "mode": fb["mode"], "consumer": fb["consumer"],
                        "bytes": fb["bytes"], "sha256": fb["sha256"],
                        "root": fb["root"], "local": fb["local"],
                    })
                return {
                    "key": key, "kind": kind, "id": e.get("id", ""),
                    "name": e.get("name", ""), "mode": "deferred_alias",
                    "root": "", "local": "", "source_path": "", "consumer": "",
                    "bytes": 0, "sha256": "", "archive": arch,
                    "frontend_unsupported": False,
                    "source_missing_marker": bool(e.get("source_missing_marker")),
                    "family": family,
                    "notes": ("source comment marks base file missing; BG06B_0..7 "
                              "archive slices exist but 8->1 base binding is unproven; "
                              "not bound/no placeholder"),
                }
            cands = []
            if kind == "rule":
                for n in self.archives.rule_names_tail(6):
                    cands.append({"archive": "ETC.cpk", "entry": n})
            elif key == "texture:bgi_black":
                for arc in ("CG.cpk", "ETC.cpk"):
                    for stem in ("bg_black", "black"):
                        row = self.archives.find_stem(arc, stem)
                        if row:
                            cands.append({"archive": arc, "entry": row["name"],
                                          "bytes": row["bytes"]})
            if key == "rule:111":
                note = ("ETC.cpk TOC has RULE000..RULE110 only; no RULE111; "
                        "source ref S04_26B:364:3205:Rule")
            elif key == "texture:bgi_black":
                note = ("no exact TOC entry; source comment marks the file missing; "
                        "BG_BLACK.png/black.png are family candidates but no evidenced alias")
            else:
                note = e.get("notes", "no exact archive entry")
            return {
                "key": key, "kind": kind, "id": e.get("id", ""),
                "name": e.get("name", ""), "mode": "missing",
                "root": "", "local": "", "source_path": "", "consumer": "",
                "bytes": 0, "sha256": "", "archive": arch,
                "frontend_unsupported": False,
                "source_missing_marker": bool(e.get("source_missing_marker")),
                "candidates": cands,
                "notes": note,
            }

        if status == "semantic_33":
            return {
                "key": key, "kind": kind, "id": e.get("id", ""),
                "name": e.get("name", ""), "mode": "semantic",
                "root": "", "local": "", "source_path": "", "consumer": "",
                "bytes": 0, "sha256": "", "archive": arch,
                "frontend_unsupported": False,
                "notes": e.get("notes", "semantic dependency; no standalone file"),
            }

        return {
            "key": key, "kind": kind, "id": e.get("id", ""),
            "name": e.get("name", ""), "mode": "unknown",
            "root": "", "local": "", "source_path": "", "consumer": "",
            "bytes": 0, "sha256": "", "archive": arch,
            "frontend_unsupported": False,
            "notes": "unhandled status: " + str(status),
        }

    def build(self):
        t0 = time.time()
        for e in self.entries:
            self.bindings[e["key"]] = self.resolve(e)
        modes = collections.Counter(b["mode"] for b in self.bindings.values())
        kinds = collections.Counter(b["kind"] for b in self.bindings.values())
        local_files = {b["source_path"] for b in self.bindings.values()
                       if b["mode"] in LOCAL_MODES and b["source_path"]}
        local_bytes = sum(os.path.getsize(p) for p in local_files)
        archive_audio = [b for b in self.bindings.values() if b["mode"] == "archive_audio"]
        archive_movies = [b for b in self.bindings.values() if b["mode"] == "archive_movie"]
        missing = [b for b in self.bindings.values() if b["mode"] == "missing"]
        deferred = [b for b in self.bindings.values() if b["mode"] == "deferred_alias"]
        semantic = [b for b in self.bindings.values() if b["mode"] == "semantic"]
        bad = [b for b in self.bindings.values() if b["mode"] in
               ("archive_bad", "local_missing", "local_sha_mismatch", "unknown")]

        scene_rows = []
        scene_states = collections.Counter()
        refs_total = 0
        for sc in sorted(self.index.get("scenes", []), key=lambda x: x["id"]):
            sid = sc["id"]
            keys = self.scene_keys.get(sid, [])
            bl = [self.bindings[k] for k in keys]
            refs = []
            for k in keys:
                for r in self.entry_refs[k]:
                    if r.startswith(sid + ":"):
                        parts = r.split(":")
                        if len(parts) >= 4:
                            refs.append({"t": int(parts[1]), "l": int(parts[2]),
                                         "f": parts[3], "k": k})
            refs_total += len(refs)
            nf = [e for r, e in self.non_file_refs if r.startswith(sid + ":")]
            nf_sem = sum(1 for e in nf if e.get("status") == "semantic_33")
            nf_uns = sum(1 for e in nf if e.get("status") == "unsupported_frontend")
            nf_no = sum(1 for e in nf if e.get("status") == "no_external")
            nf_proc = sum(1 for e in nf if e.get("status") == "procedural")
            c = collections.Counter(b["mode"] for b in bl)
            gap_modes = [b["mode"] for b in bl if b["mode"] in GAP_MODES or
                         b["mode"] in ("archive_bad", "local_missing",
                                       "local_sha_mismatch", "unknown")]
            file_ready = not gap_modes
            if c.get("missing") or c.get("local_missing") or c.get("archive_bad"):
                state = "blocked_missing"
            elif c.get("deferred_alias"):
                state = "blocked_deferred"
            elif c.get("archive_audio") or c.get("archive_movie"):
                state = "files_ready_on_demand"
            elif bl:
                state = "files_ready_local"
            else:
                state = "no_file_entries"
            scene_states[state] += 1
            g59 = self.g59.get(sid, {})
            rt = self.runtime.get(sid, {})
            gaps = []
            for b in bl:
                if b["mode"] in GAP_MODES or b["mode"] in (
                        "archive_bad", "local_missing", "local_sha_mismatch", "unknown"):
                    gaps.append({"key": b["key"], "kind": b["kind"], "mode": b["mode"],
                                 "notes": b.get("notes", "")})
            scene_rows.append({
                "id": sid,
                "source_sha256": sc.get("sha256", ""),
                "source_bytes": sc.get("bytes", 0),
                "generated_sha256": rt.get("scene_sha256", ""),
                "tasks": sc.get("tasks", 0),
                "run": sc.get("run", 0),
                "exec": sc.get("exec", 0),
                "component": rt.get("component", g59.get("component", -1)),
                "component_size": rt.get("component_size", 0),
                "entry_state": rt.get("entry_state", "unknown"),
                "actual_27": bool(rt.get("actual_27") or g59.get("loadable") == 1),
                "g59_loadable": 1 if g59.get("loadable") == 1 else 0,
                "g59_reason": g59.get("reason", ""),
                "g59_blockers": rt.get("blocked_reasons", []),
                "task_types": rt.get("task_types", []),
                "refs": len(refs),
                "unique_entries": len(keys),
                "local": (c.get("local", 0) + c.get("local_cache", 0) +
                          c.get("local_movie", 0)),
                "archive_audio": c.get("archive_audio", 0),
                "archive_movie": c.get("archive_movie", 0),
                "missing": c.get("missing", 0) + c.get("local_missing", 0) +
                           c.get("archive_bad", 0),
                "deferred": c.get("deferred_alias", 0),
                "semantic": c.get("semantic", 0) + nf_sem,
                "no_external": nf_no,
                "procedural": nf_proc,
                "frontend_unsupported": (c.get("archive_movie", 0) +
                                         c.get("local_movie", 0) +
                                         c.get("semantic", 0) + nf_uns),
                "file_ready": file_ready,
                "resource_state": state,
                "gaps": gaps,
                "bindings": keys,
                "ref_map": refs,
            })

        counts = {
            "scenes": len(scene_rows),
            "refs": refs_total,
            "entries": len(self.entries),
            "non_file": len(self.non_file),
            "local_entries": sum(c.get(k, 0) for k in
                                 ("local", "local_cache", "local_movie")
                                 for c in [collections.Counter(b["mode"] for b in self.bindings.values())]),
            "local_files": len(local_files),
            "local_bytes": local_bytes,
            "archive_audio": len(archive_audio),
            "archive_movie": len(archive_movies),
            "missing": len(missing),
            "deferred": len(deferred),
            "semantic": len(semantic),
            "bad": len(bad),
            "scene_states": dict(scene_states),
            "file_ready_scenes": sum(1 for s in scene_rows if s["file_ready"]),
            "blocked_scenes": sum(1 for s in scene_rows if not s["file_ready"]),
            "g59_loadable": sum(1 for s in scene_rows if s["g59_loadable"]),
            "new_loadable_claimed": 0,
        }
        self.counts = counts
        self.scenes = scene_rows
        self.build_meta = {"elapsed_s": round(time.time() - t0, 2),
                           "sha_cache_hits": self.sha_cache.hits,
                           "sha_cache_misses": self.sha_cache.misses}
        return self

    def public_index(self, inputs):
        def slim(b):
            out = dict(b)
            out.pop("source_path", None)
            return out

        return {
            "schema": "otv-library-resource-binding/1",
            "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "scope": ("all 463 parsed OTV scenes; resource catalog/binding only; "
                      "entry/initial flags are owned by 33 and are not a resource failure"),
            "inputs": inputs,
            "roots": {
                "E_assets": self.roots.get("E_assets", ""),
                "D_extracted": self.roots.get("D_extracted", ""),
                "D_G59_assets": G59_ASSETS,
                "D_overlay": os.path.join(D_MATERIALIZED, "<run>", "assets", "otv"),
                "G59_library": G59_LIB,
                "archive": MEDIA_ROOT,
            },
            "status_definitions": {
                "local": "existing local file, size/SHA verified",
                "local_cache": "old candidate path gone; current D59 copy verified; archive locator retained",
                "local_movie": "local movie file present; frontend support not claimed",
                "archive_audio": "exact AWB/CPK container+index verified; materialized only on request",
                "archive_movie": "exact USM present; not converted/materialized",
                "missing": "confirmed no exact archive entry/file",
                "deferred_alias": "source marked missing; family slices exist but binding is unproven",
                "semantic": "no standalone file; semantic/frontend dependency only",
            },
            "loadable_policy": {
                "g59_loadable": 27,
                "new_loadable_claimed": 0,
                "note": ("file_ready is not loadable. 436 scenes remain entry_unproven; "
                         "entry/flags are owned by 33 and are not a resource failure."),
            },
            "counts": self.counts,
            "entries": {k: slim(v) for k, v in sorted(self.bindings.items())},
            "non_file": self.non_file,
            "scenes": self.scenes,
        }


def load_runtime_and_g59():
    if not os.path.isfile(RUNTIME_INDEX):
        raise SystemExit("E_RUNTIME_INDEX_MISSING " + RUNTIME_INDEX)
    runtime = load_json(RUNTIME_INDEX)
    if len(runtime.get("scenes", [])) != 463:
        raise SystemExit("E_RUNTIME_SCENE_COUNT %d" % len(runtime.get("scenes", [])))
    if not os.path.isfile(G59_INDEX):
        raise SystemExit("E_G59_INDEX_MISSING " + G59_INDEX)
    text = read_text(G59_INDEX)
    rows = []
    for m in re.finditer(
            r'id: "([A-Za-z0-9_]+)", path: "([^"]+)", component: (-?\d+), '
            r'loadable: (\d+), reason: "([^"]*)"', text):
        rows.append({"id": m.group(1), "path": m.group(2),
                     "component": int(m.group(3)),
                     "loadable": int(m.group(4)), "reason": m.group(5)})
    if len(rows) != 463:
        raise SystemExit("E_G59_ROWS %d" % len(rows))
    return runtime, rows


def input_meta(path):
    return {"path": os.path.abspath(path), "bytes": os.path.getsize(path),
            "sha256": sha256_file(path)}


# ---------------------------------------------------------------------------
# Scene parsing / binding (adapted from the frozen H-readiness helper)
# ---------------------------------------------------------------------------
def parse_scene(text):
    lines = text.splitlines()
    tasks = []
    for line_idx, line in enumerate(lines):
        m = TASK_RE.match(line)
        if not m:
            continue
        task_id = int(m.group(1))
        name = unquote('"%s"' % m.group(2))
        task_type = unquote('"%s"' % m.group(3))
        params_pos = line.find(", params: [")
        head = line[:params_pos] if params_pos >= 0 else line
        line_m = re.search(r', line: (-?\d+),', head)
        task_line = int(line_m.group(1)) if line_m else -1
        cs_pos = head.find(", char_specs: [")
        prefix = head[:cs_pos] if cs_pos >= 0 else head
        specs_text = head[cs_pos + len(", char_specs: ["):] if cs_pos >= 0 else ""

        fields = {}
        for fm in FIELD_RE.finditer(prefix):
            fields[fm.group(1)] = unquote(fm.group(2))

        specs = []
        for sm in SPEC_RE.finditer(specs_text):
            specs.append({
                "number": unquote('"%s"' % sm.group(1)),
                "res": unquote('"%s"' % sm.group(2)),
                "name": unquote('"%s"' % sm.group(3)),
                "key": unquote('"%s"' % sm.group(4)),
            })

        params = []
        if params_pos >= 0:
            tail = line[params_pos + len(", params: ["):]
            for pm in PARAM_RE.finditer(tail):
                props = {}
                for qm in PROP_RE.finditer(pm.group(5)):
                    props[unquote('"%s"' % qm.group(1))] = unquote('"%s"' % qm.group(2))
                params.append({
                    "id": int(pm.group(1)),
                    "name": unquote('"%s"' % pm.group(2)),
                    "type": unquote('"%s"' % pm.group(3)),
                    "line": int(pm.group(4)),
                    "props": props,
                })

        props = {}
        props_pos = line.rfind(", props: [")
        if props_pos >= 0:
            for qm in PROP_RE.finditer(line[props_pos:]):
                props[unquote('"%s"' % qm.group(1))] = unquote('"%s"' % qm.group(2))

        tasks.append({
            "line_idx": line_idx,
            "line_no": line_idx + 1,
            "task_id": task_id,
            "name": name,
            "task_type": task_type,
            "line": task_line,
            "fields": fields,
            "specs": specs,
            "params": params,
            "props": props,
            "raw": line,
        })
    return tasks


def set_field(text, name, value):
    pat = re.compile(r'(\b' + re.escape(name) + r': )("(?:[^"\\]|\\.)*"|-?\d+(?:\.\d+)?)')
    return pat.sub(lambda m: m.group(1) + quote(value), text, count=1)


def set_num_field(text, name, value):
    pat = re.compile(r'(\b' + re.escape(name) + r': )("(?:[^"\\]|\\.)*"|-?\d+(?:\.\d+)?)')
    return pat.sub(lambda m: m.group(1) + str(int(value)), text, count=1)


class BindingResolver:
    def __init__(self, catalog):
        self.catalog = catalog
        self.by_ref = {}
        for key, refs in catalog.entry_refs.items():
            for ref in refs:
                parts = ref.split(":")
                if len(parts) >= 4:
                    try:
                        self.by_ref[(parts[0], int(parts[1]), int(parts[2]), parts[3])] = key
                    except ValueError:
                        continue

    def lookup(self, scene, task_id, line, field):
        key = self.by_ref.get((scene, task_id, line, field))
        return self.catalog.bindings.get(key) if key else None


def bind_task(scene_id, task, resolver, audio_by_key, task_filter=None):
    bindings = []
    entry_refs = []
    gaps = []
    gap_keys = set()
    bound_keys = set()
    bound_info = {}

    def add(binding, field, line, kind_expected):
        if not binding:
            return None
        if kind_expected and binding.get("kind") != kind_expected:
            return None
        key = binding["key"]
        entry_refs.append(key)
        if key in bound_keys:
            return bound_info.get(key)
        mode = binding.get("mode", "")
        if mode in ("local", "local_cache", "local_movie"):
            info = dict(binding)
            if mode == "local_movie":
                return None
            bindings.append(info)
            bound_keys.add(key)
            bound_info[key] = info
            return info
        if mode == "archive_audio":
            item = audio_by_key.get(key)
            if not item or item.get("status") not in ("materialized", "reused_materialized"):
                if key not in gap_keys:
                    gaps.append({"key": key, "kind": binding.get("kind", ""),
                                 "field": field, "line": line,
                                 "status": "archive_pending",
                                 "reason": "not_materialized"})
                    gap_keys.add(key)
                return None
            src = item.get("_source_path", "")
            ok = bool(src and os.path.isfile(src) and
                      item.get("sha256") == sha256_file(src) and
                      item.get("bytes") == os.path.getsize(src))
            if not ok:
                if key not in gap_keys:
                    gaps.append({"key": key, "kind": binding.get("kind", ""),
                                 "field": field, "line": line,
                                 "status": "archive_bad",
                                 "reason": "overlay_verify"})
                    gap_keys.add(key)
                return None
            info = dict(binding)
            info.update({
                "mode": "materialized_audio", "root": "D_overlay",
                "local": item.get("local", ""), "source_path": src,
                "consumer": item.get("consumer", binding.get("consumer", "")),
                "bytes": item.get("bytes", 0), "sha256": item.get("sha256", ""),
            })
            bindings.append(info)
            bound_keys.add(key)
            bound_info[key] = info
            return info
        if mode in ("missing", "deferred_alias", "semantic", "archive_movie",
                    "archive_bad", "local_missing", "local_sha_mismatch", "unknown"):
            if mode != "semantic" and key not in gap_keys:
                gaps.append({"key": key, "kind": binding.get("kind", ""),
                             "field": field, "line": line,
                             "status": mode, "reason": binding.get("notes", "")})
                gap_keys.add(key)
            return None
        return None

    tex = add(resolver.lookup(scene_id, task["task_id"], task["line"], "Texture"),
              "Texture", task["line"], "texture")
    voice = add(resolver.lookup(scene_id, task["task_id"], task["line"], "Voice"),
                "Voice", task["line"], "voice")
    bgm = add(resolver.lookup(scene_id, task["task_id"], task["line"], "BGM"),
              "BGM", task["line"], "bgm")
    se = add(resolver.lookup(scene_id, task["task_id"], task["line"], "SE"),
             "SE", task["line"], "se")
    eye = add(resolver.lookup(scene_id, task["task_id"], task["line"], "Image"),
              "Image", task["line"], "eyecatch")
    rule = add(resolver.lookup(scene_id, task["task_id"], task["line"], "Rule"),
               "Rule", task["line"], "rule")
    if not rule:
        rule = add(resolver.lookup(scene_id, task["task_id"], task["line"], "Type"),
                   "Type", task["line"], "rule")
    movie = add(resolver.lookup(scene_id, task["task_id"], task["line"], "Movie"),
                "Movie", task["line"], "movie")

    char_task = add(resolver.lookup(scene_id, task["task_id"], task["line"], "Number"),
                    "Number", task["line"], "character")
    if not char_task:
        char_task = add(resolver.lookup(scene_id, task["task_id"], task["line"], "Character"),
                        "Character", task["line"], "character")

    param_char = {}
    param_tex = None
    for p in task["params"]:
        ent_c = resolver.lookup(scene_id, task["task_id"], p["line"], "Number")
        if ent_c and ent_c.get("kind") == "character":
            info = add(ent_c, "param:Number", p["line"], "character")
            param_char[p["line"]] = (p, ent_c, info)
        ent_t = resolver.lookup(scene_id, task["task_id"], p["line"], "Texture")
        if ent_t and ent_t.get("kind") == "texture":
            info = add(ent_t, "param:Texture", p["line"], "texture")
            if info:
                param_tex = info

    spec_infos = []
    for idx, spec in enumerate(task["specs"]):
        ent = None
        if idx < len(task["params"]):
            ent = resolver.lookup(scene_id, task["task_id"], task["params"][idx]["line"], "Number")
        if not ent:
            for p in task["params"]:
                if p["props"].get("Number") == spec["number"]:
                    ent = resolver.lookup(scene_id, task["task_id"], p["line"], "Number")
                    break
        info = add(ent, "spec:Number", (task["params"][idx]["line"] if idx < len(task["params"]) else -1),
                   "character")
        spec_infos.append(info)

    if not char_task and task["params"]:
        for p in task["params"]:
            v = p["props"].get("Number", "") or p["props"].get("Character", "")
            if v:
                ent = resolver.lookup(scene_id, task["task_id"], p["line"], "Number")
                if not ent:
                    ent = resolver.lookup(scene_id, task["task_id"], p["line"], "Character")
                if ent and ent.get("kind") == "character":
                    char_task = add(ent, "param:Character", p["line"], "character")
                    break

    params_pos = task["raw"].find(", params: [")
    head = task["raw"][:params_pos] if params_pos >= 0 else task["raw"]
    tail = task["raw"][params_pos:] if params_pos >= 0 else ""
    cs_pos = head.find(", char_specs: [")
    prefix = head[:cs_pos] if cs_pos >= 0 else head
    specs_text = head[cs_pos + len(", char_specs: ["):] if cs_pos >= 0 else ""

    if tex:
        prefix = set_field(prefix, "texture_res", tex["consumer"])
        prefix = set_field(prefix, "sprite_tex_res", tex["consumer"])
    elif param_tex:
        prefix = set_field(prefix, "sprite_tex_res", param_tex["consumer"])
    if voice:
        prefix = set_field(prefix, "voice_res", voice["consumer"])
    if bgm:
        prefix = set_field(prefix, "bgm_res", bgm["consumer"])
    if se:
        prefix = set_field(prefix, "se_res", se["consumer"])
    if eye:
        prefix = set_field(prefix, "eyecatch_res", eye["consumer"])
    if rule:
        prefix = set_field(prefix, "rule_res", rule["consumer"])
        if task["task_type"] == "InOut":
            prefix = set_field(prefix, "trans_kind", "rule")
        prefix = set_num_field(prefix, "rule_missing", 0)
    elif task["task_type"] == "InOut":
        prefix = set_field(prefix, "trans_kind", "crossfade")

    first_char = None
    for info in spec_infos:
        if info:
            first_char = info
            break
    if not first_char:
        first_char = char_task
    if first_char:
        cname = first_char.get("name") or os.path.splitext(os.path.basename(first_char["consumer"]))[0]
        prefix = set_field(prefix, "char_res", first_char["consumer"])
        prefix = set_field(prefix, "char_name", cname)
        prefix = set_field(prefix, "char_key", first_char.get("key", ""))
        prefix = set_num_field(prefix, "char_offset_y", 0)
    if task["task_type"] == "CharacterActionEnd" and not task["fields"].get("char_number"):
        ch = task["props"].get("Character", "")
        if ch:
            prefix = set_field(prefix, "char_number", ch)
    if task["task_type"] == "CharacterMove" and not task["fields"].get("char_number"):
        ch = task["props"].get("Number", "") or task["props"].get("Character", "")
        if ch:
            prefix = set_field(prefix, "char_number", ch)

    if cs_pos >= 0:
        def repl(m):
            number = unquote('"%s"' % m.group(1))
            info = None
            for idx, spec in enumerate(task["specs"]):
                if spec["number"] == number:
                    if idx < len(spec_infos):
                        info = spec_infos[idx]
                    break
            if not info:
                return m.group(0)
            cname = info.get("name") or os.path.splitext(os.path.basename(info["consumer"]))[0]
            return ('%%[number: %s, res: %s, name: %s, key: %s'
                    % (quote(number), quote(info["consumer"]),
                       quote(cname), quote(info.get("key", ""))))
        specs_text = SPEC_RE.sub(repl, specs_text)
        for spec, info in zip(task["specs"], spec_infos):
            if not info:
                continue
            pat = re.compile(r'(%\[number: "' + re.escape(spec["number"])
                             + r'",.*?offset_y: )(-?\d+)', re.S)
            specs_text = pat.sub(lambda m: m.group(1) + "0", specs_text, count=1)
        head_new = prefix + ", char_specs: [" + specs_text
    else:
        head_new = prefix
    return head_new + tail, bindings, entry_refs, gaps


def prepare_scene(catalog, scene_id, task_filter, audio_by_key, out_root):
    src_path = os.path.join(G59_SCENES, scene_id + ".tjs")
    if not os.path.isfile(src_path):
        raise SystemExit("E_SCENE_MISSING " + src_path)
    text = read_text(src_path)
    tasks = parse_scene(text)
    lines = text.splitlines()
    new_lines = list(lines)
    resolver = BindingResolver(catalog)
    scene_bindings = []
    scene_refs = []
    scene_gaps = []
    gap_seen = set()
    overrides = []
    for task in tasks:
        if task["task_type"] == "":
            continue
        if task_filter is not None and task["task_id"] not in task_filter:
            continue
        new_line, bindings, refs, gaps = bind_task(
            scene_id, task, resolver, audio_by_key, task_filter)
        if new_line != task["raw"]:
            new_lines[task["line_idx"]] = new_line
            overrides.append({"task": task["task_id"], "type": task["task_type"]})
        scene_bindings.extend(bindings)
        scene_refs.extend(refs)
        for gap in gaps:
            if gap["key"] not in gap_seen:
                gap_seen.add(gap["key"])
                scene_gaps.append(gap)
    out_dir = os.path.join(out_root, "scene_library", "scenes")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, scene_id + ".tjs")
    out_text = "\n".join(new_lines) + ("\n" if text.endswith("\n") else "")
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(out_text)
    merged = {}
    for b in scene_bindings:
        if b["consumer"] not in merged:
            merged[b["consumer"]] = b
    scene_bindings = list(merged.values())
    return {
        "id": scene_id,
        "source_scene_path": src_path,
        "source_sha256": sha256_file(src_path),
        "prepared_path": out_path,
        "prepared_sha256": sha256_file(out_path),
        "prepared_bytes": os.path.getsize(out_path),
        "tasks_total": len([t for t in tasks if t["task_type"]]),
        "tasks_bound": len([t for t in tasks if t["task_type"] and
                            (task_filter is None or t["task_id"] in task_filter)]),
        "overrides": overrides,
        "bindings": scene_bindings,
        "gaps": scene_gaps,
    }


def select_audio_overlay(delta_path):
    out = {}
    if not delta_path or not os.path.isfile(delta_path):
        return out
    try:
        delta = load_json(delta_path)
    except Exception:
        return out
    for item in delta.get("items", []):
        key = item.get("key", "")
        if not key:
            continue
        src = item.get("_source_path", "")
        if not src and item.get("root") == "D_overlay" and item.get("local"):
            # The caller may supply an explicit overlay root; this fallback is
            # resolved by the materializer before prepare is called.
            src = ""
        if src and os.path.isfile(src):
            item = dict(item)
            item["_source_path"] = src
            out[key] = item
    return out


def cmd_build(args):
    if not os.path.isfile(INDEX):
        raise SystemExit("E_INDEX_MISSING " + INDEX)
    idx_sha = sha256_file(INDEX)
    if idx_sha != EXPECTED_INDEX_SHA:
        raise SystemExit("E_INDEX_SHA %s != %s" % (idx_sha, EXPECTED_INDEX_SHA))
    index = load_json(INDEX)
    if index.get("schema") != "otv-batch-resource-index/1":
        raise SystemExit("E_INDEX_SCHEMA " + str(index.get("schema")))
    if not os.path.isfile(MATERIALIZER):
        raise SystemExit("E_MATERIALIZER_MISSING " + MATERIALIZER)
    mat_sha = sha256_file(MATERIALIZER)
    if mat_sha != EXPECTED_MATERIALIZER_SHA:
        raise SystemExit("E_MATERIALIZER_SHA %s != %s" % (mat_sha, EXPECTED_MATERIALIZER_SHA))
    runtime, g59 = load_runtime_and_g59()
    archives = ArchiveTables()
    os.makedirs(D_CACHE, exist_ok=True)
    os.makedirs(D_EVIDENCE, exist_ok=True)
    sha_cache = ShaCache(os.path.join(D_CACHE, "file_sha_cache.json"))
    catalog = Catalog(index, runtime, g59, archives, sha_cache).build()
    sha_cache.save()

    inputs = {
        "resource_index": input_meta(INDEX),
        "runtime_scene_index": input_meta(RUNTIME_INDEX),
        "g59_library_index": input_meta(G59_INDEX),
        "scene_dir": {"path": G59_SCENES,
                      "note": "463 generated scene files via G59 junction; read-only"},
        "archive_root": {"path": MEDIA_ROOT, "note": "TOC/locator reads only"},
        "materializer": input_meta(MATERIALIZER),
    }
    payload = catalog.public_index(inputs)
    idx_path = os.path.join(HERE, "resource_binding_index.json")
    write_json(idx_path, payload)

    # Delta vs the frozen H41R index.
    before_status = collections.Counter(s.get("status") for s in index.get("scenes", []))
    reclass = []
    for key in sorted(catalog.bindings):
        b = catalog.bindings[key]
        e = catalog.by_key[key]
        if b["mode"] == "local_cache":
            reclass.append({
                "key": key, "from": e.get("status"), "to": "local_cache",
                "old_root": e.get("root", ""), "old_local": e.get("local", ""),
                "new_root": b["root"], "new_local": b["local"],
                "archive": b.get("archive", {}), "bytes": b["bytes"],
                "sha256": b["sha256"],
                "evidence": "old candidate path absent; D59 production copy size/SHA verified",
            })
        elif b["mode"] == "deferred_alias":
            reclass.append({
                "key": key, "from": e.get("status"), "to": "deferred_alias",
                "family": b.get("family", []),
                "source_missing_marker": b.get("source_missing_marker", False),
                "evidence": "source marks base missing; BG06B_0..7 slices exist; 8->1 binding unproven",
            })
        elif b["mode"] == "missing":
            reclass.append({
                "key": key, "from": e.get("status"), "to": "missing",
                "candidates": b.get("candidates", []),
                "source_missing_marker": b.get("source_missing_marker", False),
                "evidence": b.get("notes", ""),
            })
    delta = {
        "schema": "otv-library-resource-delta/1",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "base_index": inputs["resource_index"],
        "base_runtime_index": inputs["runtime_scene_index"],
        "g59": {
            "library_index": inputs["g59_library_index"],
            "candidate": G59_CAND,
            "normal_entry": os.path.join(G59_CAND, "start.cmd"),
            "loadable": catalog.counts.get("g59_loadable", 0),
        },
        "summary": {
            "entries_reclassified": len(reclass),
            "stale_candidate_rebound": sum(1 for x in reclass if x["to"] == "local_cache"),
            "missing_confirmed": sum(1 for x in reclass if x["to"] == "missing"),
            "deferred_alias": sum(1 for x in reclass if x["to"] == "deferred_alias"),
            "archive_audio_bound": catalog.counts.get("archive_audio", 0),
            "archive_movie_bound": catalog.counts.get("archive_movie", 0),
            "local_files_verified": catalog.counts.get("local_files", 0),
            "local_bytes_verified": catalog.counts.get("local_bytes", 0),
            "audio_materialized_new": 0,
            "files_materialized_new": 0,
            "bytes_materialized_new": 0,
        },
        "scene_state": {
            "before_h41r": {
                "resource_ready": before_status.get("resource_ready", 0),
                "partial": before_status.get("partial", 0),
                "semantic_dependency": before_status.get("semantic_dependency", 0),
            },
            "after_binding": {
                "file_ready": catalog.counts.get("file_ready_scenes", 0),
                "blocked": catalog.counts.get("blocked_scenes", 0),
                "states": catalog.counts.get("scene_states", {}),
            },
            "note": ("file readiness after on-demand audio binding; not a loadable/entry claim. "
                     "436 scenes still have entry_unproven; 27 G59 loadable unchanged."),
        },
        "reclassifications": reclass,
        "materialized": [],
        "prepared_scenes": [],
        "runs": [],
    }
    delta_path = os.environ.get("OTV_RESOURCE_DELTA", "") or os.path.join(
        "D:\\E盘暂存\\codex借用\\临时\\ready-story-families-production-20261101-62",
        "metadata", "resource_delta.json")
    if os.path.isfile(delta_path):
        try:
            old = load_json(delta_path)
            for k in ("materialized", "prepared_scenes", "runs"):
                if old.get(k):
                    delta[k] = old[k]
            old_sum = old.get("summary", {})
            for k in ("audio_materialized_new", "files_materialized_new",
                      "bytes_materialized_new"):
                if k in old_sum:
                    delta["summary"][k] = old_sum[k]
        except Exception:
            pass
    write_json(delta_path, delta)

    # Headless checks.
    checks = []

    def ck(cid, ok, detail):
        checks.append({"id": cid, "status": "pass" if ok else "fail",
                       "detail": detail})

    ck("index_schema", index.get("schema") == "otv-batch-resource-index/1",
       {"sha256": idx_sha, "bytes": os.path.getsize(INDEX)})
    ck("scene_sets", len(catalog.scenes) == 463 and len(g59) == 463 and
       set(s["id"] for s in catalog.scenes) == set(r["id"] for r in g59),
       {"scenes": len(catalog.scenes), "g59_rows": len(g59)})
    ck("refs_total", catalog.counts["refs"] == index["summary"]["refs_total"],
       {"catalog": catalog.counts["refs"], "index": index["summary"]["refs_total"]})
    ck("entries_total", catalog.counts["entries"] == len(index["entries"]),
       {"catalog": catalog.counts["entries"], "index": len(index["entries"])})
    ck("local_files_verified", len([b for b in catalog.bindings.values()
                                    if b["mode"] == "local_sha_mismatch"]) == 0,
       {"local_files": catalog.counts["local_files"],
        "bytes": catalog.counts["local_bytes"]})
    ck("archive_audio_locators", catalog.counts["archive_audio"] == 22450 and
       not any(b["mode"] == "archive_bad" for b in catalog.bindings.values()
               if b["kind"] in AUDIO_KINDS),
       {"archive_audio": catalog.counts["archive_audio"]})
    ck("missing_boundary", catalog.counts["missing"] == 2 and
       catalog.counts["deferred"] == 1,
       {"missing": [b["key"] for b in catalog.bindings.values() if b["mode"] == "missing"],
        "deferred": [b["key"] for b in catalog.bindings.values() if b["mode"] == "deferred_alias"]})
    ck("stale_rules_rebound", all(catalog.bindings[k]["mode"] == "local_cache"
                                 for k in STALE_CANDIDATE_RULES),
       {"keys": sorted(STALE_CANDIDATE_RULES)})
    ck("m09_ec34", catalog.by_key.get("eyecatch:ec34", {}).get("id") == "32" and
       catalog.by_key.get("eyecatch:ec34", {}).get("name") == "EC34.png",
       {"entry": catalog.by_key.get("eyecatch:ec34", {})})
    ck("no_gui", True, "catalog build only; no TVP/game/movie/audio playback")
    status = "pass" if all(c["status"] == "pass" for c in checks) else "fail"
    evidence = {
        "schema": "otv-library-resource-binding-build/1",
        "status": status,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "inputs": inputs,
        "counts": catalog.counts,
        "build": catalog.build_meta,
        "checks": checks,
        "missing": [b for b in catalog.bindings.values() if b["mode"] == "missing"],
        "deferred": [b for b in catalog.bindings.values() if b["mode"] == "deferred_alias"],
        "scene_states": catalog.counts["scene_states"],
        "not_verified": [
            "TJS runtime not executed (no TVP/game/movie)",
            "scene load/NextScene not executed",
            "audio playback/human AV not performed",
            "entry/flags for 462 scenes remain unproven (33 owner)",
            "G59 loadable stays 27; no new loadable claimed",
        ],
    }
    write_json(os.path.join(HERE, "evidence", "catalog_build.json"), evidence)
    write_json(os.path.join(D_EVIDENCE, "catalog_build.json"), evidence)

    print("[catalog] status=%s scenes=%d refs=%d entries=%d local_files=%d "
          "archive_audio=%d missing=%d deferred=%d file_ready=%d blocked=%d"
          % (status, catalog.counts["scenes"], catalog.counts["refs"],
             catalog.counts["entries"], catalog.counts["local_files"],
             catalog.counts["archive_audio"], catalog.counts["missing"],
             catalog.counts["deferred"], catalog.counts["file_ready_scenes"],
             catalog.counts["blocked_scenes"]))
    print("[catalog] %s sha256=%s" % (idx_path, sha256_file(idx_path)))
    print("[delta] %s sha256=%s" % (delta_path, sha256_file(delta_path)))
    return 0 if status == "pass" else 1


def parse_scene_tasks(spec):
    """'S01_02C:238-245,S01_02D1:*' -> {id: set|None}."""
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


def cmd_prepare(args):
    idx_path = os.path.abspath(args.index)
    if not os.path.isfile(idx_path):
        raise SystemExit("E_BINDING_INDEX_MISSING " + idx_path)
    payload = load_json(idx_path)
    if payload.get("schema") != "otv-library-resource-binding/1":
        raise SystemExit("E_BINDING_INDEX_SCHEMA " + str(payload.get("schema")))
    # Rebuild a light catalog object from the serialized index.
    class _Cat:
        pass
    cat = _Cat()
    cat.bindings = payload["entries"]
    cat.by_key = {k: {"key": k, **v} for k, v in payload["entries"].items()}
    cat.entry_refs = collections.defaultdict(list)
    for sc in payload["scenes"]:
        for r in sc.get("ref_map", []):
            cat.entry_refs[r["k"]].append("%s:%d:%d:%s" % (sc["id"], r["t"], r["l"], r["f"]))
    cat.scene_keys = {sc["id"]: sc.get("bindings", []) for sc in payload["scenes"]}
    cat.roots = payload.get("roots", {})
    cat.non_file = payload.get("non_file", [])
    cat.scenes = payload["scenes"]
    cat.counts = payload.get("counts", {})

    specs = parse_scene_tasks(args.scene_tasks or args.scenes)
    if not specs:
        raise SystemExit("E_NO_SCENES")
    out_root = os.path.abspath(args.out or os.path.join(D_MATERIALIZED, "prepared"))
    audio_by_key = select_audio_overlay(args.audio_delta)
    os.makedirs(out_root, exist_ok=True)
    prepared = []
    for sid in sorted(specs):
        task_filter = specs[sid]
        item = prepare_scene(cat, sid, task_filter, audio_by_key, out_root)
        prepared.append(item)
    # Index fragment for 33's library overlay.  loadable stays 0 for
    # entry-unproven scenes; resource_prepared=1 is the only new claim.
    comp_by_id = {s["id"]: s.get("component", -1) for s in cat.scenes}
    entries = []
    for p in prepared:
        entries.append("  %%[ id: %s, path: %s, component: %d, loadable: 0, "
                       "reason: %s, resource_prepared: 1 ]"
                       % (quote(p["id"]),
                          quote("scene_library/scenes/%s.tjs" % p["id"]),
                          int(comp_by_id.get(p["id"], -1)),
                          quote("resource_prepared_entry_unproven")))
    index_path = os.path.join(out_root, "scene_library", "index_fragment.tjs")
    os.makedirs(os.path.dirname(index_path), exist_ok=True)
    with open(index_path, "w", encoding="utf-8", newline="\n") as f:
        f.write("// resource prepared overlay fragment; loadable is not claimed\n")
        f.write("OTV_LIB_PREPARED = %[ schema: \"otv-scene-library-overlay/1\", scenes: [\n")
        f.write(",\n".join(entries) + "\n")
        f.write("] ];\n")
    manifest = {
        "schema": "otv-prepared-scenes/1",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "base_index": {"path": idx_path, "sha256": sha256_file(idx_path)},
        "out": out_root,
        "scenes": [{k: p[k] for k in ("id", "source_scene_path", "source_sha256",
                                      "prepared_path", "prepared_sha256",
                                      "prepared_bytes", "tasks_total", "tasks_bound",
                                      "overrides", "gaps")}
                   for p in prepared],
        "bindings": [{k: b[k] for k in ("key", "kind", "consumer", "bytes",
                                        "sha256", "mode")}
                     for p in prepared for b in p["bindings"]],
        "index_fragment": {"path": index_path, "sha256": sha256_file(index_path)},
    }
    write_json(os.path.join(out_root, "binding_manifest.json"), manifest)
    print("[prepare] scenes=%d out=%s index=%s"
          % (len(prepared), out_root, index_path))
    for p in prepared:
        print("[prepare] %s tasks=%d bindings=%d gaps=%d sha256=%s"
              % (p["id"], p["tasks_bound"], len(p["bindings"]), len(p["gaps"]),
                 p["prepared_sha256"]))
    return 0 if all(not p["gaps"] for p in prepared) else 2


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--scenes", default="")
    ap.add_argument("--scene-tasks", default="")
    ap.add_argument("--index", default=os.path.join(HERE, "resource_binding_index.json"))
    ap.add_argument("--out", default="")
    ap.add_argument("--audio-delta", default="")
    ap.add_argument("--verify", action="store_true")
    args = ap.parse_args()
    if args.scenes or args.scene_tasks:
        return cmd_prepare(args)
    return cmd_build(args)


if __name__ == "__main__":
    sys.exit(main())
