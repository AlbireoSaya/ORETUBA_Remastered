#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""One-shot OTV resource-demand service (production G integration).

Apeiria 41 / node5 OTV resource-demand production service.

The TJS adapter launches this script with ``pythonw.exe`` for one explicit
scene/task/field request.  ``--task-root`` selects the task-owned output root
(cache/requests/responses/evidence); the frozen production config, binding
index, audio index and materializer remain read-only inputs.  The service
re-resolves the binding against the production binding index (it never trusts
a caller-supplied key without checking it), then either:

* reuses an already-materialized OGG/image in a read-only shared root,
* reuses a verified file in this task's cache,
* copies one local image/audio source into this task's cache, or
* calls the G persistent ``materialize_otv_audio.py`` for exactly one archived
  audio key (AWB/CPK index -> OGG) into this task's cache.

All new requests, receipts, bindings, cache entries and audio deltas stay under
the task root selected by ``--task-root`` (default: the frozen production root).
The service never exports a scene/disc, never touches G library/frontend,
never rewrites entry/loadable/NextScene, never plays audio and never opens a
window.  The production binding/audio indexes are byte-identical derived
copies of the frozen H41/H41R indexes; no H module source is imported or
executed.

Exit codes: 0 = bound/reused, 2 = blocked/not-ready, 3 = error.
"""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import importlib.util
import json
import os
import re
import shutil
import sys
import tempfile
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    import ctypes.wintypes as _wintypes  # noqa: F401
except Exception:  # pragma: no cover - non-Windows import only
    _wintypes = None

HERE = Path(__file__).resolve().parent
G_ROOT = HERE.parent
PROJECT_ROOT = Path(r"E:\ZCode Workspace\Galgame")
ISSUE = PROJECT_ROOT / "子代理工作区" / "ISSUE-20261011-02"

D_ROOT = Path(r"D:\E盘暂存\codex借用\ISSUE-20261011-02"
              r"\dispatch-20261101-node5-otv-resource-demand-production")
D_CONFIG = D_ROOT / "config" / "runtime_paths.json"
D_INDEX = D_ROOT / "index" / "resource_binding_index.json"
D_AUDIO_INDEX = D_ROOT / "index" / "resource_index.json"
D_CACHE = D_ROOT / "cache"
D_REQUESTS = D_ROOT / "requests"
D_RESPONSES = D_ROOT / "responses"
D_EVIDENCE = D_ROOT / "evidence"
DEFAULT_MATERIALIZER = HERE / "materialize_otv_audio.py"
DEFAULT_SHARED_ROOT = Path(
    r"D:\E盘暂存\codex借用\ISSUE-20261011-02"
    r"\dispatch-20261101-node5-otv-library-resource-binding"
    r"\materialized\choice-body\assets\otv")
PYTHONW = Path(r"E:\Tools\Python\pythonw.exe")

EXPECTED_INDEX_SHA = \
    "4db4a88a37ca96d1d4eb6f8e92d49055b79dd9182899aa13bc90d77529505687"
EXPECTED_AUDIO_INDEX_SHA = \
    "d304a4ad61ee943a3101ad99a7fe65711085e9799d9ec3afcb98084a9396eb38"
EXPECTED_MATERIALIZER_SHA = \
    "97bbe6053178026733186191b4441db3ee62f825353c80ca28ecc79ce64c0cdb"


@dataclass(frozen=True)
class TaskPaths:
    """Task-owned output roots plus the frozen read-only config root."""

    root: Path
    config: Path
    cache: Path
    requests: Path
    responses: Path
    evidence: Path


def task_paths(task_root: Optional[Path] = None) -> TaskPaths:
    """Resolve one explicit task root without rebinding module globals.

    ``task_root`` is the caller's task-owned output root.  Only cache,
    requests, responses and evidence move with it; config, index, audio index,
    shared roots and materializer stay the frozen production inputs.  When no
    root is supplied, the module defaults are used (this keeps old callers that
    still delegate ``main()`` working, without requiring them to rebind
    anything for the new API).
    """
    if task_root is None or str(task_root).strip() == "":
        return TaskPaths(root=Path(D_ROOT), config=Path(D_CONFIG),
                         cache=Path(D_CACHE), requests=Path(D_REQUESTS),
                         responses=Path(D_RESPONSES),
                         evidence=Path(D_EVIDENCE))
    root = Path(task_root).resolve()
    return TaskPaths(root=root, config=Path(D_CONFIG),
                     cache=root / "cache", requests=root / "requests",
                     responses=root / "responses", evidence=root / "evidence")


def task_index_override(task: TaskPaths) -> Dict[str, str]:
    """Read an optional task-owned index pointer.

    A new map build keeps the historical production index read-only.  The
    candidate/task root therefore carries an explicit pointer to the new
    fixed index; the runner's existing preflight command needs no extra argv.
    """
    path = task.root / "index_override.json"
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise RuntimeError("E_INDEX_OVERRIDE_READ %s: %s" % (path, exc))
    if data.get("schema") != "otv-resource-index-override/1":
        raise RuntimeError("E_INDEX_OVERRIDE_SCHEMA %s" % data.get("schema"))
    index = Path(str(data.get("index") or ""))
    sha = str(data.get("sha256") or "").lower()
    if not str(index) or not sha:
        raise RuntimeError("E_INDEX_OVERRIDE_FIELDS")
    if not index.is_absolute():
        index = task.root / index
    return {"index": str(index.resolve()), "sha256": sha}


def _resolve_config_path(value: Any, default: Path) -> Path:
    if value is None or str(value).strip() == "":
        return default
    path = Path(str(value))
    if not path.is_absolute():
        path = D_ROOT / path
    return path


def _load_runtime_config() -> Dict[str, Any]:
    if not D_CONFIG.is_file():
        return {}
    try:
        data = json.loads(D_CONFIG.read_text(encoding="utf-8"))
    except Exception as exc:
        raise RuntimeError("E_CONFIG_READ %s: %s" % (D_CONFIG, exc))
    if data.get("schema") != "otv-resource-demand-production-config/1":
        raise RuntimeError("E_CONFIG_SCHEMA %s" % data.get("schema"))
    return data


_RUNTIME_CONFIG = _load_runtime_config()
INDEX = _resolve_config_path(_RUNTIME_CONFIG.get("index"), D_INDEX)
AUDIO_INDEX = _resolve_config_path(_RUNTIME_CONFIG.get("audio_index"),
                                   D_AUDIO_INDEX)
MATERIALIZER = _resolve_config_path(_RUNTIME_CONFIG.get("materializer"),
                                    DEFAULT_MATERIALIZER)
_shared_values = _RUNTIME_CONFIG.get("shared_roots") or []
DEFAULT_SHARED_ROOTS = [
    _resolve_config_path(value, DEFAULT_SHARED_ROOT) for value in _shared_values
] or [DEFAULT_SHARED_ROOT]

SCHEMA = "otv-resource-demand-receipt/1"
SCHEMA_REQUEST = "otv-runtime-resource-request/1"
SCHEMA_BINDING = "otv-resource-demand-binding/1"
SCHEMA_PREFLIGHT = "otv-resource-demand-preflight/1"
SCHEMA_STATUS = "otv-resource-demand-status/1"

AUDIO_KINDS = ("voice", "bgm", "se")
AUDIO_SUFFIX = (".ogg", ".wav")
IMAGE_SUFFIX = (".png", ".jpg", ".jpeg", ".bmp")
REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9_.-]{1,96}$")
MIN_FREE_MEMORY = 512 * 1024 * 1024
EXIT_READY = 0
EXIT_BLOCKED = 2
EXIT_ERROR = 3


class ServiceError(RuntimeError):
    def __init__(self, code: str, detail: str = "", semantic: bool = False,
                 movie: bool = False) -> None:
        super().__init__(code + ((":" + detail) if detail else ""))
        self.code = code
        self.detail = detail
        self.semantic = semantic
        self.movie = movie


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as stream:
        return json.load(stream)


def atomic_write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".otv-res-", suffix=".tmp",
                                    dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(json.dumps(payload, ensure_ascii=False,
                                    indent=2, sort_keys=True) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp_name, path)
    finally:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass


def atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".otv-res-", suffix=".tmp",
                                    dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp_name, path)
    finally:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass


def is_under(path: Path, root: Path) -> bool:
    try:
        left = os.path.normcase(str(Path(path).resolve()))
        right = os.path.normcase(str(Path(root).resolve()))
        return os.path.commonpath([left, right]) == right
    except (ValueError, OSError):
        return False


def is_reparse(path: Path) -> bool:
    try:
        junction = bool(getattr(path, "is_junction", lambda: False)())
        return junction or bool(path.is_symlink())
    except OSError:
        return False


def cache_reparse_path(cache_root: Path) -> str:
    """Return the first cache writing component that is a junction/symlink.

    The reproduced base write went through cache/resources -> historical
    resource-task cache.  The task-owned cache root itself is inside the task,
    so the old is_under(cache) check passed while the nested junction escaped.
    """
    root = Path(cache_root)
    for rel in ("", "resources", "resources/assets", "resources/assets/otv"):
        candidate = (root / rel) if rel else root
        try:
            if candidate.exists() and is_reparse(candidate):
                return str(candidate)
        except OSError:
            return str(candidate)
    return ""


def ensure_task_output(path: Path, roots: Tuple[Path, ...]) -> Path:
    resolved = Path(path).resolve()
    for root in roots:
        if is_under(resolved, root):
            return resolved
    allowed = ", ".join(str(root) for root in roots)
    raise ServiceError("output_outside_task", "%s not under %s" % (resolved, allowed))


def memory_snapshot() -> Dict[str, Any]:
    if _wintypes is None:
        return {"available_bytes": None, "total_bytes": None,
                "percent_used": None, "source": "unavailable"}
    class _MemoryStatusEx(ctypes.Structure):
        _fields_ = [
            ("dwLength", ctypes.c_ulong),
            ("dwMemoryLoad", ctypes.c_ulong),
            ("ullTotalPhys", ctypes.c_ulonglong),
            ("ullAvailPhys", ctypes.c_ulonglong),
            ("ullTotalPageFile", ctypes.c_ulonglong),
            ("ullAvailPageFile", ctypes.c_ulonglong),
            ("ullTotalVirtual", ctypes.c_ulonglong),
            ("ullAvailVirtual", ctypes.c_ulonglong),
            ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
        ]
    status = _MemoryStatusEx()
    status.dwLength = ctypes.sizeof(_MemoryStatusEx)
    try:
        ok = ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
        if not ok:
            raise OSError("GlobalMemoryStatusEx")
        return {
            "available_bytes": int(status.ullAvailPhys),
            "total_bytes": int(status.ullTotalPhys),
            "percent_used": int(status.dwMemoryLoad),
            "source": "GlobalMemoryStatusEx",
        }
    except Exception as exc:
        return {"available_bytes": None, "total_bytes": None,
                "percent_used": None, "source": type(exc).__name__}


def load_index(path: Path, expected_sha: str = "") -> Dict[str, Any]:
    if not path.is_file():
        raise ServiceError("index_missing", str(path))
    actual = sha256_file(path)
    if expected_sha and actual != expected_sha:
        raise ServiceError("index_sha_mismatch",
                           "%s != %s" % (actual, expected_sha))
    if path.suffix.lower() == ".json":
        data = load_json(path)
        if data.get("schema") != "otv-library-resource-binding/1":
            raise ServiceError("index_schema", str(data.get("schema")))
        return data
    raise ServiceError("index_type", str(path))


def find_scene(index: Dict[str, Any], scene_id: str) -> Dict[str, Any]:
    for scene in index.get("scenes", []):
        if scene.get("id") == scene_id:
            return scene
    raise ServiceError("scene_not_found", scene_id)


def resolve_binding(index: Dict[str, Any], scene_id: str, task: int,
                    field: str, key: str = "") -> Dict[str, Any]:
    scene = find_scene(index, scene_id)
    want_field = str(field or "").strip().lower()
    refs = [r for r in scene.get("ref_map", [])
            if int(r.get("t", -1)) == int(task)
            and str(r.get("f", "")).strip().lower() == want_field]
    if key:
        refs = [r for r in refs if r.get("k") == key]
    if not refs:
        raise ServiceError("binding_not_found",
                           "%s:%d:%s%s" % (scene_id, task, field,
                                           (":" + key) if key else ""))
    keys = sorted({str(r.get("k")) for r in refs})
    if len(keys) > 1:
        raise ServiceError("binding_ambiguous", ",".join(keys))
    chosen = keys[0]
    entry = index.get("entries", {}).get(chosen)
    if not isinstance(entry, dict):
        raise ServiceError("entry_not_found", chosen)
    return {
        "scene": scene,
        "ref": refs[0],
        "key": chosen,
        "task": int(task),
        "field": str(refs[0].get("f", field)),
        "line": int(refs[0].get("l", -1)),
        "entry": entry,
    }


def scene_gap_info(index: Dict[str, Any], scene: Dict[str, Any]
                   ) -> Tuple[List[str], List[str], List[str]]:
    gaps: List[str] = []
    semantic: List[str] = []
    movies: List[str] = []
    for key in scene.get("bindings", []):
        entry = index.get("entries", {}).get(key, {})
        mode = str(entry.get("mode", ""))
        if mode in ("missing", "deferred_alias", "archive_bad",
                    "local_missing", "local_sha_mismatch", "unknown"):
            gaps.append(key)
        elif mode == "semantic":
            semantic.append(key)
        elif mode in ("local_movie", "archive_movie"):
            movies.append(key)
    return sorted(set(gaps)), sorted(set(semantic)), sorted(set(movies))


def entry_summary(entry: Dict[str, Any]) -> Dict[str, Any]:
    archive = entry.get("archive", {}) or {}
    return {
        "key": entry.get("key", ""),
        "kind": entry.get("kind", ""),
        "mode": entry.get("mode", ""),
        "consumer": entry.get("consumer", ""),
        "root": entry.get("root", ""),
        "local": entry.get("local", ""),
        "bytes": int(entry.get("bytes") or 0),
        "sha256": entry.get("sha256", ""),
        "archive": {
            "name": archive.get("name", ""),
            "index": int(archive.get("index", -1)),
            "bytes": int(archive.get("bytes") or 0),
        },
        "notes": entry.get("notes", ""),
    }


def consumer_rel(entry: Dict[str, Any]) -> str:
    consumer = str(entry.get("consumer") or "").replace("\\", "/").strip("/")
    if consumer.startswith("assets/otv/"):
        consumer = consumer[len("assets/otv/"):]
    return consumer


def cache_path(cache_assets: Path, entry: Dict[str, Any]) -> Optional[Path]:
    rel = consumer_rel(entry)
    if not rel:
        return None
    return cache_assets / rel.replace("/", os.sep)


def shared_path(shared_roots: List[Path], entry: Dict[str, Any]) -> Optional[Path]:
    rel = consumer_rel(entry)
    if not rel:
        return None
    for root in shared_roots:
        candidate = Path(root) / rel.replace("/", os.sep)
        if candidate.is_file():
            return candidate
    return None


def file_ok(path: Path, entry: Dict[str, Any], expected_sha: str = "") -> bool:
    if not path.is_file() or path.stat().st_size <= 0:
        return False
    kind = str(entry.get("kind", ""))
    if kind in AUDIO_KINDS:
        try:
            with path.open("rb") as stream:
                if stream.read(4) != b"OggS":
                    return False
        except OSError:
            return False
    elif kind in ("texture", "character", "eyecatch", "rule"):
        try:
            with path.open("rb") as stream:
                head = stream.read(8)
            if not (head.startswith(b"\x89PNG\r\n\x1a\n") or
                    head.startswith(b"\xff\xd8") or head.startswith(b"BM")):
                return False
        except OSError:
            return False
    want = expected_sha or str(entry.get("sha256") or "")
    if want and sha256_file(path) != want:
        return False
    expected_bytes = int(entry.get("bytes") or 0)
    if expected_bytes and path.stat().st_size != expected_bytes:
        return False
    return True


def describe_file(path: Path, entry: Dict[str, Any], root: str) -> Dict[str, Any]:
    stat = path.stat()
    return {
        "consumer": entry.get("consumer", ""),
        "path": str(path).replace("\\", "/"),
        "root": root,
        "bytes": int(stat.st_size),
        "sha256": sha256_file(path),
        "mtime_ns": int(stat.st_mtime_ns),
        "container": ("ogg" if str(entry.get("kind", "")) in AUDIO_KINDS
                      else path.suffix.lower().lstrip(".")),
    }


def reuse_existing(cache_assets: Path, shared_roots: List[Path],
                   entry: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    shared = shared_path(shared_roots, entry)
    if shared is not None and file_ok(shared, entry):
        detail = describe_file(shared, entry, "shared")
        detail["_reused"] = 1
        return detail
    cached = cache_path(cache_assets, entry)
    if cached is not None and file_ok(cached, entry):
        detail = describe_file(cached, entry, "cache")
        detail["_reused"] = 1
        return detail
    return None


def copy_local(index: Dict[str, Any], cache_assets: Path,
               shared_roots: List[Path], entry: Dict[str, Any],
               mode: str) -> Dict[str, Any]:
    existing = reuse_existing(cache_assets, shared_roots, entry)
    if existing is not None:
        return existing
    root_name = str(entry.get("root", ""))
    root = index.get("roots", {}).get(root_name, "")
    local = str(entry.get("local", "")).replace("\\", "/")
    if not root or not local:
        raise ServiceError("local_unresolved", entry.get("key", ""))
    source = Path(root) / local.replace("/", os.sep)
    if not source.is_file():
        raise ServiceError("local_missing", str(source))
    want_sha = str(entry.get("sha256", ""))
    if want_sha and sha256_file(source) != want_sha:
        raise ServiceError("local_sha_mismatch", str(source))
    if int(entry.get("bytes") or 0) and \
            source.stat().st_size != int(entry.get("bytes") or 0):
        raise ServiceError("local_size_mismatch", str(source))
    destination = cache_path(cache_assets, entry)
    if destination is None:
        raise ServiceError("consumer_missing", entry.get("key", ""))
    if mode == "dry-run":
        detail = describe_file(source, entry, "source")
        detail["planned"] = 1
        return detail
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)
    if not file_ok(destination, entry):
        raise ServiceError("local_copy_verify", str(destination))
    return describe_file(destination, entry, "cache")


def import_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, str(path))
    if spec is None or spec.loader is None:
        raise ServiceError("materializer_import", str(path))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def materializer_roots(item: Dict[str, Any], cache_assets: Path,
                       audio_delta: Path) -> Path:
    root_name = str(item.get("root", ""))
    local = str(item.get("local", "")).replace("\\", "/")
    if root_name == "D_overlay":
        return cache_assets / local.replace("/", os.sep)
    if root_name:
        # Re-read only the small resource_roots map from the production audio
        # index when the materializer reports an already-existing E/T/U file.
        source_index = load_json(AUDIO_INDEX)
        root = (source_index.get("resource_roots", {}) or {}).get(root_name, "")
        if root and local:
            return Path(root) / local.replace("/", os.sep)
    raise ServiceError("audio_item_unresolved", str(item.get("key", "")))


def materialize_audio(index: Dict[str, Any], cache_assets: Path,
                      entry: Dict[str, Any], request_id: str,
                      materializer_path: Path,
                      materializer_sha: str,
                      task: TaskPaths) -> Dict[str, Any]:
    if not materializer_path.is_file():
        raise ServiceError("materializer_missing", str(materializer_path))
    actual_sha = sha256_file(materializer_path)
    if actual_sha != materializer_sha:
        raise ServiceError("materializer_sha_mismatch",
                           "%s != %s" % (actual_sha, materializer_sha))
    module = import_module(materializer_path, "otv_g_materializer_service")
    audio_h = task.cache / "audio_service" / "h"
    audio_cache = task.cache / "audio_service" / "cache"
    audio_verify = task.cache / "audio_service" / "verify"
    audio_evidence = task.evidence / "audio_service"
    for directory in (audio_h, audio_cache, audio_verify, audio_evidence,
                      audio_h / "evidence", task.cache / "temp"):
        directory.mkdir(parents=True, exist_ok=True)
    module.H = str(audio_h)
    module.D_ROOT = str(task.root)
    module.D_CACHE = str(audio_cache)
    module.D_VERIFY = str(audio_verify)
    module.D_EVIDENCE = str(audio_evidence)
    module.EVIDENCE = str(audio_h / "evidence")
    module.INDEX = str(AUDIO_INDEX)

    audio_delta = task.requests / ("%s.audio_delta.json" % request_id)
    ensure_task_output(audio_delta, (task.requests,))
    args = ["--index", str(AUDIO_INDEX), "--ids", str(entry.get("key", "")),
            "--out", str(cache_assets), "--delta", str(audio_delta)]
    old_argv = sys.argv[:]
    old_temp = (os.environ.get("TEMP"), os.environ.get("TMP"))
    temp = task.cache / "temp"
    temp.mkdir(parents=True, exist_ok=True)
    os.environ["TEMP"] = str(temp)
    os.environ["TMP"] = str(temp)
    sys.argv = [str(materializer_path)] + args
    started = time.time()
    try:
        returncode = module.main()
    except SystemExit as exc:
        returncode = int(exc.code or 0)
    finally:
        sys.argv = old_argv
        if old_temp[0] is None:
            os.environ.pop("TEMP", None)
        else:
            os.environ["TEMP"] = old_temp[0]
        if old_temp[1] is None:
            os.environ.pop("TMP", None)
        else:
            os.environ["TMP"] = old_temp[1]
    if not audio_delta.is_file():
        raise ServiceError("audio_delta_missing", str(audio_delta))
    delta = load_json(audio_delta)
    items = [item for item in delta.get("items", [])
             if item.get("key") == entry.get("key")]
    if not items:
        raise ServiceError("audio_item_missing", str(entry.get("key")))
    item = items[0]
    status = str(item.get("status", ""))
    if status not in ("materialized", "reused_existing", "reused_materialized"):
        raise ServiceError("materialize_failed",
                           "%s:%s" % (status, item.get("error", "")))
    path = materializer_roots(item, cache_assets, audio_delta)
    if not path.is_file():
        raise ServiceError("audio_output_missing", str(path))
    detail = describe_file(path, entry, "cache" if item.get("root") == "D_overlay"
                           else "source")
    detail["audio_status"] = status
    detail["audio_returncode"] = int(returncode or 0)
    detail["audio_delta"] = {
        "path": str(audio_delta).replace("\\", "/"),
        "bytes": int(audio_delta.stat().st_size),
        "sha256": sha256_file(audio_delta),
    }
    detail["elapsed_s"] = round(time.time() - started, 2)
    detail["format"] = item.get("format", {}) or {}
    return detail


def target_for(field: str, key: str, path: str) -> Dict[str, Any]:
    name = str(field or "").strip().lower()
    res_field = ""
    if name == "bgm":
        res_field = "bgm_res"
    elif name == "se":
        res_field = "se_res"
    elif name == "voice":
        res_field = "voice_res"
    elif name == "texture":
        res_field = "texture_res"
    elif name in ("image", "eyecatch"):
        res_field = "eyecatch_res"
    elif name in ("rule", "type"):
        res_field = "rule_res"
    elif name in ("number", "character"):
        res_field = "char_res"
    elif name == "spritenumber":
        res_field = "sprite_tex_res"
    target: Dict[str, Any] = {
        "res_field": res_field,
        "res_path": path,
        "char_name": "",
        "char_key": "",
    }
    if res_field == "char_res":
        target["char_key"] = key
        target["char_name"] = key.split(":", 1)[1] if ":" in key else key
    return target


def tjs_quote(value: Any) -> str:
    text = str(value).replace("\\", "/")
    text = text.replace("\r", " ").replace("\n", "\\n")
    text = text.replace('"', '\\"')
    return '"' + text + '"'


def binding_tjs(result: Dict[str, Any]) -> str:
    target = result.get("target", {}) or {}
    gaps = result.get("scene_gaps", []) or []
    gap_text = ", ".join(tjs_quote(g) for g in gaps)
    lines = [
        "// generated by otv_resource_demand_service.py; data only, no payload.",
        "var OtvResourceDemandResult = %[",
        "  schema: %s," % tjs_quote(SCHEMA_BINDING),
        "  request_id: %s," % tjs_quote(result.get("request_id", "")),
        "  ok: %d," % int(result.get("ok", 0)),
        "  status: %s," % tjs_quote(result.get("status", "")),
        "  scene: %s," % tjs_quote(result.get("scene", "")),
        "  task: %d," % int(result.get("task", -1)),
        "  line: %d," % int(result.get("line", -1)),
        "  field: %s," % tjs_quote(result.get("field", "")),
        "  key: %s," % tjs_quote(result.get("key", "")),
        "  kind: %s," % tjs_quote(result.get("kind", "")),
        "  mode: %s," % tjs_quote(result.get("mode", "")),
        "  path: %s," % tjs_quote(result.get("resource", {}).get("path", "")),
        "  consumer: %s," % tjs_quote(result.get("resource", {}).get("consumer", "")),
        "  bytes: %d," % int(result.get("resource", {}).get("bytes", 0)),
        "  sha256: %s," % tjs_quote(result.get("resource", {}).get("sha256", "")),
        "  root: %s," % tjs_quote(result.get("resource", {}).get("root", "")),
        "  scene_state: %s," % tjs_quote(result.get("scene_state", "")),
        "  scene_ready: %d," % int(result.get("scene_ready", 0)),
        "  scene_gaps: [%s]," % gap_text,
        "  semantic: %d," % int(result.get("semantic", 0)),
        "  movie: %d," % int(result.get("movie", 0)),
        "  error: %s," % tjs_quote(result.get("error", "")),
        "  detail: %s," % tjs_quote(result.get("detail", "")),
        "  receipt: %s," % tjs_quote(result.get("receipt", "")),
        "  target: %%[res_field: %s, res_path: %s, char_name: %s, char_key: %s]"
        % (tjs_quote(target.get("res_field", "")),
           tjs_quote(target.get("res_path", "")),
           tjs_quote(target.get("char_name", "")),
           tjs_quote(target.get("char_key", ""))),
        "];",
        "",
    ]
    return "\n".join(lines)


def make_request_id(args: argparse.Namespace) -> str:
    raw = "otv_%s_%s_%s_%s_%s" % (
        re.sub(r"[^A-Za-z0-9_.-]", "_", str(args.scene or "scene")),
        int(args.task if args.task is not None else -1),
        re.sub(r"[^A-Za-z0-9_.-]", "_", str(args.field or "field")),
        time.strftime("%Y%m%d%H%M%S"),
        uuid.uuid4().hex[:8],
    )
    return raw[:96]


def base_request(args: argparse.Namespace, request_id: str,
                 task: TaskPaths) -> Dict[str, Any]:
    return {
        "schema": SCHEMA_REQUEST,
        "request_id": request_id,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "scene": args.scene,
        "task": int(args.task),
        "field": args.field,
        "key": args.key,
        "mode": args.mode,
        "task_root": str(task.root),
        "cache_root": str(Path(args.cache_root).resolve()),
        "shared_roots": [str(Path(p).resolve()) for p in args.shared_root],
        "index": str(Path(args.index).resolve()),
        "audio_index": str(Path(args.audio_index).resolve()),
        "materializer": str(Path(args.materializer).resolve()),
        "no_source_text": True,
        "no_audio_playback": True,
    }


def base_result(args: argparse.Namespace, request_id: str,
                task: TaskPaths) -> Dict[str, Any]:
    return {
        "schema": SCHEMA,
        "ok": 0,
        "status": "error",
        "request_id": request_id,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "task_root": str(task.root),
        "scene": args.scene,
        "task": int(args.task),
        "line": -1,
        "field": args.field,
        "key": args.key,
        "kind": "",
        "mode": "",
        "scene_state": "",
        "scene_ready": 0,
        "scene_gaps": [],
        "scene_semantic": [],
        "scene_movies": [],
        "warnings": [],
        "binding": {},
        "entry": {},
        "resource": {},
        "target": {},
        "source": {
            "archive": "",
            "index": -1,
            "status": "",
        },
        "written": 0,
        "reused": 0,
        "semantic": 0,
        "movie": 0,
        "error": "",
        "detail": "",
        "service": {
            "pid": os.getpid(),
            "python": sys.executable,
            "version": sys.version.split()[0],
            "sha256": sha256_file(Path(__file__)),
            "path": str(Path(__file__).resolve()).replace("\\", "/"),
            "index": str(Path(args.index).resolve()).replace("\\", "/"),
            "audio_index": str(Path(args.audio_index).resolve()).replace("\\", "/"),
            "materializer": str(Path(args.materializer).resolve()).replace("\\", "/"),
            "config": str(task.config.resolve()).replace("\\", "/"),
            "task_root": str(task.root.resolve()).replace("\\", "/"),
        },
        "no_source_text": True,
        "no_audio_playback": True,
        "not_verified": [
            "TJS runtime not executed by this service",
            "no scene/AV/audio playback",
            "entry/loadable/NextScene are not modified",
            "movie requests remain deferred_movie",
        ],
    }


def write_outputs(result: Dict[str, Any], args: argparse.Namespace,
                  request_payload: Dict[str, Any],
                  task: TaskPaths) -> None:
    request_id = str(result.get("request_id", ""))
    receipt = (Path(args.receipt) if args.receipt else
               task.responses / ("%s.receipt.json" % request_id))
    binding = (Path(args.binding_out) if args.binding_out else
               task.responses / ("%s.binding.tjs" % request_id))
    request_path = (Path(args.request_out) if args.request_out else
                    task.requests / ("%s.request.json" % request_id))
    receipt = ensure_task_output(receipt, (task.responses, task.evidence))
    binding = ensure_task_output(binding, (task.responses, task.evidence))
    request_path = ensure_task_output(request_path, (task.requests, task.evidence))
    result["receipt"] = str(receipt).replace("\\", "/")
    result["binding_out"] = str(binding).replace("\\", "/")
    result["request_out"] = str(request_path).replace("\\", "/")
    request_payload["result_status"] = result.get("status", "")
    atomic_write_json(request_path, request_payload)
    atomic_write_json(receipt, result)
    atomic_write_text(binding, binding_tjs(result))


def demand(args: argparse.Namespace, task: TaskPaths) -> Dict[str, Any]:
    started = time.time()
    request_id = str(args.request_id or make_request_id(args))
    if not REQUEST_ID_RE.match(request_id):
        request_id = make_request_id(args)
    request_payload = base_request(args, request_id, task)
    result = base_result(args, request_id, task)
    try:
        if not args.scene:
            raise ServiceError("invalid_request", "scene")
        if args.task is None or int(args.task) < 0:
            raise ServiceError("invalid_request", "task")
        if not args.field:
            raise ServiceError("invalid_request", "field")
        memory = memory_snapshot()
        result["memory"] = memory
        available = memory.get("available_bytes")
        if available is not None and int(available) < MIN_FREE_MEMORY:
            raise ServiceError("low_memory",
                               "available=%d threshold=%d" %
                               (int(available), MIN_FREE_MEMORY))
        index = load_index(Path(args.index), args.index_sha)
        result["index"] = {
            "path": str(Path(args.index)).replace("\\", "/"),
            "bytes": int(Path(args.index).stat().st_size),
            "sha256": args.index_sha,
        }
        resolved = resolve_binding(index, args.scene, int(args.task),
                                   args.field, args.key)
        scene = resolved["scene"]
        entry = resolved["entry"]
        key = resolved["key"]
        gaps, semantic, movies = scene_gap_info(index, scene)
        result.update({
            "line": int(resolved["line"]),
            "field": resolved["field"],
            "key": key,
            "kind": entry.get("kind", ""),
            "mode": entry.get("mode", ""),
            "scene_state": scene.get("resource_state", ""),
            "scene_ready": 0 if gaps else (
                1 if str(scene.get("resource_state", "")).startswith("files_ready")
                else 0),
            "scene_gaps": gaps,
            "scene_semantic": semantic,
            "scene_movies": movies,
            "binding": {
                "scene": args.scene,
                "task": int(args.task),
                "line": int(resolved["line"]),
                "field": resolved["field"],
                "key": key,
            },
            "entry": entry_summary(entry),
            "target": target_for(resolved["field"], key, ""),
            "source": {
                "archive": (entry.get("archive", {}) or {}).get("name", ""),
                "index": int((entry.get("archive", {}) or {}).get("index", -1)),
                "status": entry.get("status", ""),
            },
        })
        if gaps:
            result["warnings"].append("scene_has_other_gaps")
        mode = str(entry.get("mode", ""))
        if args.mode == "dry-run":
            result["status"] = "planned"
            result["ok"] = 1
            result["target"] = target_for(resolved["field"], key, "")
            result["resource"] = {
                "consumer": entry.get("consumer", ""),
                "path": "",
                "root": "planned",
                "bytes": 0,
                "sha256": "",
                "container": "",
            }
        elif mode in ("local", "local_cache"):
            cache_assets = Path(args.cache_root) / "resources" / "assets" / "otv"
            resource = copy_local(index, cache_assets,
                                  [Path(p) for p in args.shared_root],
                                  entry, "auto")
            reused = int(resource.pop("_reused", 0))
            result["resource"] = resource
            if reused:
                result["status"] = ("reused_cache" if resource["root"] == "cache"
                                    else "reused_shared")
            else:
                result["status"] = "local_copied"
            result["ok"] = 1
            result["written"] = 0 if reused else 1
            result["reused"] = 1 if reused else 0
        elif mode == "archive_audio":
            cache_assets = Path(args.cache_root) / "resources" / "assets" / "otv"
            existing = reuse_existing(cache_assets,
                                      [Path(p) for p in args.shared_root], entry)
            if existing is not None:
                existing.pop("_reused", None)
                result["resource"] = existing
                result["status"] = ("reused_cache" if existing["root"] == "cache"
                                    else "reused_shared")
                result["ok"] = 1
                result["reused"] = 1
            else:
                cache_assets = Path(args.cache_root) / "resources" / "assets" / "otv"
                cache_assets.mkdir(parents=True, exist_ok=True)
                resource = materialize_audio(index, cache_assets, entry,
                                             request_id, Path(args.materializer),
                                             EXPECTED_MATERIALIZER_SHA, task)
                result["resource"] = resource
                result["status"] = ("materialized" if resource.get("root") == "cache"
                                    else "reused_shared")
                result["ok"] = 1
                result["written"] = 1 if resource.get("root") == "cache" else 0
                result["reused"] = 0 if resource.get("root") == "cache" else 1
        elif mode == "local_movie":
            raise ServiceError("deferred_movie",
                               "local mp4 exists but Movie consumer is not declared "
                               "playable by this module", movie=True)
        elif mode == "archive_movie":
            raise ServiceError("deferred_movie",
                               "USM archive exists but is not exported/playable",
                               movie=True)
        elif mode == "missing":
            raise ServiceError("blocked_missing", key)
        elif mode == "deferred_alias":
            raise ServiceError("blocked_deferred", key)
        elif mode == "semantic":
            raise ServiceError("semantic_not_file", key, semantic=True)
        else:
            raise ServiceError("blocked_unknown_mode", "%s:%s" % (mode, key))
        if result["ok"] == 1:
            result["target"] = target_for(resolved["field"], key,
                                          str(result.get("resource", {}).get("path", "")))
    except ServiceError as exc:
        result["ok"] = 0
        result["status"] = exc.code
        result["error"] = exc.code
        result["detail"] = exc.detail
        result["semantic"] = 1 if exc.semantic else 0
        result["movie"] = 1 if exc.movie else 0
    except Exception as exc:  # keep pythonw silent and leave a receipt
        result["ok"] = 0
        result["status"] = "error"
        result["error"] = type(exc).__name__
        result["detail"] = str(exc)[:400]
    finally:
        result["elapsed_ms"] = int((time.time() - started) * 1000)
        write_outputs(result, args, request_payload, task)
    return result


def preflight(args: argparse.Namespace, task: TaskPaths) -> Dict[str, Any]:
    checks: List[Dict[str, Any]] = []

    def check(name: str, ok: bool, detail: Any = "") -> None:
        checks.append({"name": name, "ok": 1 if ok else 0, "detail": detail})

    index_path = Path(args.index)
    audio_index = Path(args.audio_index)
    materializer = Path(args.materializer)
    check("python_version", sys.version_info >= (3, 8),
          sys.version.split()[0])
    check("service_file", Path(__file__).is_file(), str(Path(__file__).resolve()))
    check("task_root", task.root.is_dir(), str(task.root))
    check("cache_under_task_root", is_under(Path(args.cache_root), task.root),
          str(Path(args.cache_root).resolve()))
    reparse = cache_reparse_path(Path(args.cache_root))
    check("cache_no_reparse", not bool(reparse), reparse or "no junction/symlink")
    check("config_file", task.config.is_file(), str(task.config))
    check("config_schema", bool(_RUNTIME_CONFIG), "otv-resource-demand-production-config/1")
    check("index_file", index_path.is_file(), str(index_path))
    check("index_sha", index_path.is_file() and
          sha256_file(index_path) == args.index_sha, args.index_sha)
    check("audio_index_file", audio_index.is_file(), str(audio_index))
    check("audio_index_sha", audio_index.is_file() and
          sha256_file(audio_index) == EXPECTED_AUDIO_INDEX_SHA,
          EXPECTED_AUDIO_INDEX_SHA)
    check("materializer_file", materializer.is_file(), str(materializer))
    check("materializer_sha", materializer.is_file() and
          sha256_file(materializer) == EXPECTED_MATERIALIZER_SHA,
          EXPECTED_MATERIALIZER_SHA)
    check("pythonw_file", PYTHONW.is_file(), str(PYTHONW))
    shared_ok = 0
    for root in args.shared_root:
        shared_ok += 1 if Path(root).is_dir() else 0
    check("shared_roots", shared_ok == len(args.shared_root),
          [str(Path(p)) for p in args.shared_root])
    cache_ok = False
    probe = None
    try:
        cache_root = Path(args.cache_root)
        cache_root.mkdir(parents=True, exist_ok=True)
        probe = cache_root / (".control/probe-%s" % uuid.uuid4().hex)
        probe.parent.mkdir(parents=True, exist_ok=True)
        probe.write_text("ok\n", encoding="utf-8")
        cache_ok = probe.is_file()
    except OSError:
        cache_ok = False
    finally:
        if probe is not None:
            try:
                probe.unlink()
            except OSError:
                pass
    check("cache_writable", cache_ok, str(Path(args.cache_root)))
    memory = memory_snapshot()
    check("memory", (memory.get("available_bytes") is None or
                     int(memory["available_bytes"]) >= MIN_FREE_MEMORY),
          memory)
    check("ffmpeg_optional", True,
          shutil.which("ffmpeg") or "not_found")
    sentinel = {
        "schema": SCHEMA_PREFLIGHT,
        "ok": 1 if all(item["ok"] == 1 for item in checks) else 0,
        "created_unix": int(time.time()),
        "created_local": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "python": {
            "executable": sys.executable,
            "version": sys.version.split()[0],
            "pythonw": str(PYTHONW),
            "pythonw_exists": PYTHONW.is_file(),
        },
        "roots": {
            "task": str(task.root.resolve()),
            "config": str(task.config.resolve()),
            "cache": str(Path(args.cache_root).resolve()),
            "requests": str(task.requests),
            "responses": str(task.responses),
            "evidence": str(task.evidence),
            "shared": [str(Path(p).resolve()) for p in args.shared_root],
            "index": str(index_path.resolve()),
            "audio_index": str(audio_index.resolve()),
            "materializer": str(materializer.resolve()),
        },
        "hashes": {
            "service_sha256": sha256_file(Path(__file__)),
            "index_sha256": args.index_sha,
            "audio_index_sha256": EXPECTED_AUDIO_INDEX_SHA,
            "materializer_sha256": EXPECTED_MATERIALIZER_SHA,
            "config_sha256": (sha256_file(task.config)
                              if task.config.is_file() else ""),
        },
        "checks": checks,
        "no_source_text": True,
        "no_audio_playback": True,
    }
    sentinel_path = Path(args.cache_root) / "control" / "consumer_ready.json"
    if args.write_sentinel:
        if sentinel["ok"] == 1:
            atomic_write_json(sentinel_path, sentinel)
            sentinel["sentinel_path"] = str(sentinel_path).replace("\\", "/")
        else:
            try:
                sentinel_path.unlink()
            except OSError:
                pass
            sentinel["sentinel_path"] = ""
    return sentinel


def status(args: argparse.Namespace, task: TaskPaths) -> Dict[str, Any]:
    cache_root = Path(args.cache_root)
    files: List[Dict[str, Any]] = []
    assets = cache_root / "resources" / "assets" / "otv"
    if assets.is_dir():
        for item in sorted(assets.rglob("*")):
            if item.is_file():
                files.append({"path": str(item).replace("\\", "/"),
                              "bytes": int(item.stat().st_size),
                              "sha256": sha256_file(item)})
    receipts: List[Dict[str, Any]] = []
    if task.responses.is_dir():
        for item in sorted(task.responses.glob("*.receipt.json"),
                           key=lambda p: p.stat().st_mtime_ns)[-20:]:
            try:
                data = json.loads(item.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            receipts.append({
                "name": item.name,
                "status": data.get("status"),
                "scene": data.get("scene"),
                "task": data.get("task"),
                "field": data.get("field"),
                "key": data.get("key"),
                "ok": data.get("ok"),
                "bytes": (data.get("resource", {}) or {}).get("bytes"),
            })
    sentinel = None
    sentinel_path = Path(args.cache_root) / "control" / "consumer_ready.json"
    if sentinel_path.is_file():
        try:
            sentinel = json.loads(sentinel_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            sentinel = {"ok": 0, "error": "sentinel_unreadable"}
    return {
        "schema": SCHEMA_STATUS,
        "ok": 1,
        "service": str(Path(__file__).resolve()).replace("\\", "/"),
        "task_root": str(task.root.resolve()),
        "cache_root": str(cache_root.resolve()),
        "files": files,
        "file_count": len(files),
        "bytes": sum(item["bytes"] for item in files),
        "sentinel": sentinel,
        "sentinel_path": str(sentinel_path).replace("\\", "/"),
        "recent_receipts": receipts,
        "no_source_text": True,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="OTV resource demand service (one scene/task/field per call)")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--demand", action="store_true")
    mode.add_argument("--preflight", action="store_true")
    mode.add_argument("--status", action="store_true")
    parser.add_argument("--scene", default="")
    parser.add_argument("--task", type=int, default=-1)
    parser.add_argument("--field", default="")
    parser.add_argument("--key", default="")
    parser.add_argument("--request-id", default="")
    parser.add_argument("--mode", choices=("auto", "dry-run"), default="auto")
    parser.add_argument("--task-root", type=Path, default=None,
                        help="task-owned output root; config/index/materializer "
                             "remain the frozen read-only inputs")
    parser.add_argument("--index", type=Path, default=None,
                        help="explicit binding index; default is the task override or "
                             "the frozen production index")
    parser.add_argument("--index-sha", default="",
                        help="expected SHA256 for --index / the task override")
    parser.add_argument("--audio-index", type=Path, default=AUDIO_INDEX)
    parser.add_argument("--materializer", type=Path, default=MATERIALIZER)
    parser.add_argument("--cache-root", type=Path, default=None,
                        help="default: <task-root>/cache")
    parser.add_argument("--shared-root", action="append", default=None)
    parser.add_argument("--receipt", type=Path, default=None)
    parser.add_argument("--binding-out", type=Path, default=None)
    parser.add_argument("--request-out", type=Path, default=None)
    parser.add_argument("--write-sentinel", action="store_true")
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    task = task_paths(args.task_root)
    if args.cache_root is None or str(args.cache_root).strip() == "":
        args.cache_root = task.cache
    args.cache_root = Path(args.cache_root).resolve()
    if not args.shared_root:
        args.shared_root = [str(path) for path in DEFAULT_SHARED_ROOTS]
    if not is_under(args.cache_root, task.root):
        print("E_CACHE_OUTSIDE_TASK %s" % args.cache_root, file=sys.stderr)
        return EXIT_ERROR
    reparse = cache_reparse_path(args.cache_root)
    if reparse:
        print("E_CACHE_REPARSE %s" % reparse, file=sys.stderr)
        return EXIT_ERROR
    for directory in (task.root, task.cache, task.requests, task.responses,
                      task.evidence):
        Path(directory).mkdir(parents=True, exist_ok=True)
    try:
        override = task_index_override(task)
        if args.index is None:
            args.index = Path(override["index"]) if override else INDEX
        if not args.index_sha:
            args.index_sha = override.get("sha256", "") or EXPECTED_INDEX_SHA
        args.index_sha = str(args.index_sha).lower()
        if args.preflight:
            result = preflight(args, task)
            code = EXIT_READY if result.get("ok") == 1 else EXIT_BLOCKED
        elif args.status:
            result = status(args, task)
            code = EXIT_READY
        else:
            result = demand(args, task)
            if result.get("ok") == 1:
                code = EXIT_READY
            elif result.get("status") == "error":
                code = EXIT_ERROR
            else:
                code = EXIT_BLOCKED
    except ServiceError as exc:
        result = {"schema": SCHEMA, "ok": 0, "status": exc.code,
                  "error": exc.code, "detail": exc.detail}
        code = EXIT_BLOCKED
    except Exception as exc:  # last resort; never pop a pythonw error dialog
        result = {"schema": SCHEMA, "ok": 0, "status": "error",
                  "error": type(exc).__name__, "detail": str(exc)[:400]}
        code = EXIT_ERROR
    if args.json:
        print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
