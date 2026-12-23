#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""One-shot TJS-facing demand endpoint for OT source voice materialization.

The normal host (ot_source_audio_demand_native.tjs) launches this script with
``pythonw.exe`` for one already-parsed archive_entry token.  This script:

* re-verifies the token identity against the real 412 sidecars and the real
  VOICE.LPK index (it never trusts the caller's numbers);
* reuses an existing identity-named cache entity, including the frozen A cache
  read-only root, without copying it;
* otherwise calls the existing ot_source_voice_materializer.py executor for
  exactly one token (no scene/all-archive mode);
* verifies the resulting cache file (size, container magic, SHA-256);
* writes one atomic JSON receipt and exits with a machine-readable status.

It never prints or stores dialogue/source text, never plays audio, never opens
a window and never creates a second cache.  Audio is not decoded at runtime;
``--decode`` exists only for the verification tool (ffmpeg null sink).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

H = Path(__file__).resolve().parent
sys.path.insert(0, str(H))
import ot_source_voice_materializer as M  # noqa: E402

SCHEMA = "ot-source-audio-service/1"
SCHEMA_PREFLIGHT = "ot-source-audio-preflight/1"
SCHEMA_STATUS = "ot-source-audio-status/1"
TOKEN_RE = re.compile(r"^[A-Za-z0-9_]{1,32}$")

DEFAULT_CACHE_ROOT = H / "shared-cache" / "voice"
DEFAULT_READ_ROOT = Path(
    r"E:\ZCode Workspace\Galgame\子代理工作区\ISSUE-20261011-02"
    r"\dispatch-20261101-node6-ot-normal-source-host\shared-cache\voice"
)
CONTROL_ROOT = DEFAULT_CACHE_ROOT / ".control"
RECEIPT_ROOT = H / "evidence" / "demand"
PID_ROOT = CONTROL_ROOT / "pids"
LOCK_ROOT = CONTROL_ROOT / "locks"
READY_MARKER = CONTROL_ROOT / "consumer_ready.json"
OFF_MARKER = CONTROL_ROOT / "consumer_off"

SCHEMA_READY = "ot-shared-voice-cache/1"
EXIT_READY = 0
EXIT_BLOCKED = 2
EXIT_ERROR = 3


class ServiceError(RuntimeError):
    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(code + ((":" + detail) if detail else ""))
        self.code = code
        self.detail = detail


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def atomic_write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".ot-audio-", suffix=".tmp",
                                    dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(json.dumps(value, ensure_ascii=False,
                                    indent=2, sort_keys=True) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp_name, path)
    finally:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass


def register_pid(mode: str, token: str) -> Path:
    PID_ROOT.mkdir(parents=True, exist_ok=True)
    path = PID_ROOT / ("%d.json" % os.getpid())
    atomic_write_json(path, {
        "schema": "ot-source-audio-pid/1",
        "pid": os.getpid(),
        "mode": mode,
        "token": token,
        "service": str(Path(__file__).resolve()),
        "started_unix": time.time(),
        "command_fingerprint": "source_audio_service.py",
    })
    return path


def unregister_pid(path: Optional[Path]) -> None:
    if path is None:
        return
    try:
        path.unlink()
    except OSError:
        pass


class TokenLock:
    """Small cross-process lock for one cache identity."""

    def __init__(self, token: str, row: Dict[str, Any],
                 timeout_s: float = 25.0) -> None:
        self.path = LOCK_ROOT / (M.cache_base(token, row) + ".lock")
        self.timeout_s = timeout_s
        self.acquired = False

    def __enter__(self) -> "TokenLock":
        LOCK_ROOT.mkdir(parents=True, exist_ok=True)
        started = time.time()
        while True:
            try:
                fd = os.open(str(self.path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                with os.fdopen(fd, "w", encoding="utf-8") as stream:
                    stream.write(json.dumps({
                        "pid": os.getpid(),
                        "created_unix": time.time(),
                    }) + "\n")
                self.acquired = True
                return self
            except FileExistsError:
                try:
                    age = time.time() - self.path.stat().st_mtime
                except OSError:
                    age = 0.0
                if age > 120.0:
                    try:
                        self.path.unlink()
                    except OSError:
                        pass
                    continue
                if time.time() - started >= self.timeout_s:
                    raise ServiceError("lock_timeout", str(self.path))
                time.sleep(0.05)

    def __exit__(self, exc_type, exc, tb) -> None:
        if self.acquired:
            try:
                self.path.unlink()
            except OSError:
                pass


def load_scene(request_hash: int) -> Tuple[Dict[str, Any], Dict[str, Any], Path,
                                          List[Dict[str, Any]]]:
    catalog = M.parse_catalog(M.MAP_ROOT)
    entry = catalog.get(int(request_hash))
    if entry is None:
        raise ServiceError("request_not_in_catalog", str(request_hash))
    map_rel = str(entry.get("map") or "")
    if not map_rel:
        raise ServiceError("map_path_missing", str(request_hash))
    sidecar = M.MAP_ROOT / map_rel
    if not sidecar.is_file():
        raise ServiceError("sidecar_missing", str(sidecar))
    actual_sha = sha256_file(sidecar)
    expected_sha = str(entry.get("map_file_sha256") or "")
    if expected_sha and actual_sha != expected_sha:
        raise ServiceError("sidecar_sha_mismatch", str(request_hash))
    meta, rows = M.parse_sidecar(sidecar)
    if str(meta.get("hash")) != str(request_hash):
        raise ServiceError("sidecar_hash_mismatch", str(request_hash))
    if meta.get("module") != entry.get("module") or \
            meta.get("bundle_id") != entry.get("bundle_id"):
        raise ServiceError("sidecar_binding_mismatch", str(request_hash))
    if int(meta.get("voice_entries") or 0) != len(rows):
        raise ServiceError("sidecar_voice_count_mismatch", str(request_hash))
    for row in rows:
        if str(row.get("token") or "") == "":
            continue
        row["token"] = str(row.get("token"))
    return entry, meta, sidecar, rows


def find_row(rows: List[Dict[str, Any]], token: str) -> Dict[str, Any]:
    for row in rows:
        if str(row.get("token") or "") == token:
            return row
    raise ServiceError("token_not_in_scene", token)


def verify_identity(row: Dict[str, Any], args: argparse.Namespace) -> None:
    if row.get("status") != "archive_entry":
        raise ServiceError("not_archive_entry", str(row.get("status") or ""))
    if str(row.get("archive") or "") != "VOICE.LPK":
        raise ServiceError("archive_not_voice_lpk", str(row.get("archive") or ""))
    for field, expected in (
            ("entry_offset", args.entry_offset),
            ("stored_bytes", args.stored_bytes),
            ("plain_bytes", args.plain_bytes)):
        actual = row.get(field)
        if not isinstance(actual, int) or actual != int(expected):
            raise ServiceError("identity_mismatch",
                               "%s:%s!=%s" % (field, actual, expected))
    if not str(row.get("entry") or ""):
        raise ServiceError("entry_name_missing", args.token)


def cache_describe(path: Path) -> Dict[str, Any]:
    stat = path.stat()
    return {
        "path": str(path),
        "bytes": int(stat.st_size),
        "sha256": sha256_file(path),
        "container": M.audio_magic(path),
        "mtime_ns": int(stat.st_mtime_ns),
    }


def verify_cache(path: Path, expected_sha: str = "") -> Dict[str, Any]:
    if not path.is_file():
        raise ServiceError("cache_missing", str(path))
    detail = cache_describe(path)
    if detail["bytes"] <= 0:
        raise ServiceError("cache_empty", str(path))
    if detail["container"] not in ("ogg", "wav"):
        raise ServiceError("cache_container_unknown", detail["container"])
    if expected_sha and detail["sha256"] != expected_sha:
        raise ServiceError("cache_sha_mismatch", str(path))
    return detail


def find_cache(root: Path, token: str,
               row: Dict[str, Any]) -> Optional[Path]:
    if not root:
        return None
    try:
        return M.cache_existing(root, token, row)
    except OSError:
        return None


def decode_null(path: Path, timeout_s: float = 30.0) -> Dict[str, Any]:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return {"ok": 0, "error": "ffmpeg_missing"}
    started = time.time()
    try:
        proc = subprocess.run(
            [ffmpeg, "-v", "error", "-nostdin", "-i", str(path),
             "-f", "null", "-"],
            capture_output=True, text=True, timeout=timeout_s,
            encoding="utf-8", errors="replace", check=False)
        return {
            "ok": 1 if proc.returncode == 0 else 0,
            "returncode": proc.returncode,
            "elapsed_ms": int((time.time() - started) * 1000),
            "stderr_tail": "\n".join(proc.stderr.splitlines()[-6:]),
            "sink": "null",
            "audio_device": False,
        }
    except (OSError, subprocess.SubprocessError) as exc:
        return {"ok": 0, "error": type(exc).__name__,
                "elapsed_ms": int((time.time() - started) * 1000)}


def preflight(args: argparse.Namespace) -> Dict[str, Any]:
    checks: List[Dict[str, Any]] = []

    def check(name: str, ok: bool, detail: Any = "") -> None:
        checks.append({"name": name, "ok": 1 if ok else 0, "detail": detail})

    check("python_version", sys.version_info >= (3, 8),
          sys.version.split()[0])
    check("service_file", Path(__file__).is_file(), str(Path(__file__).resolve()))
    check("materializer_file", (H / "ot_source_voice_materializer.py").is_file(),
          str(H / "ot_source_voice_materializer.py"))
    check("map_root", M.MAP_ROOT.is_dir(), str(M.MAP_ROOT))
    check("catalog", (M.MAP_ROOT / "ot_text_voice_catalog.tjs").is_file(),
          str(M.MAP_ROOT / "ot_text_voice_catalog.tjs"))
    check("map_manifest", (M.MAP_ROOT / "manifest.json").is_file(),
          str(M.MAP_ROOT / "manifest.json"))
    check("voice_lpk", M.VOICE_LPK.is_file(), str(M.VOICE_LPK))
    check("lpk_tool", (M.LPK_TOOL / "lpk_media.py").is_file(),
          str(M.LPK_TOOL / "lpk_media.py"))
    cache_ok = False
    probe = None
    try:
        DEFAULT_CACHE_ROOT.mkdir(parents=True, exist_ok=True)
        probe = DEFAULT_CACHE_ROOT / (".control/probe-%s" % uuid.uuid4().hex)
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
    check("cache_writable", cache_ok, str(DEFAULT_CACHE_ROOT))
    check("read_root", DEFAULT_READ_ROOT.is_dir(), str(DEFAULT_READ_ROOT))
    ffmpeg = shutil.which("ffmpeg")
    check("ffmpeg_optional", True, ffmpeg or "not_found")

    sentinel = {
        "schema": SCHEMA_PREFLIGHT,
        "ok": 1 if all(item["ok"] == 1 for item in checks) else 0,
        "created_unix": int(time.time()),
        "created_local": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "python": {
            "executable": sys.executable,
            "version": sys.version.split()[0],
            "pythonw": str(Path(sys.executable).with_name("pythonw.exe")),
            "pythonw_exists": Path(sys.executable).with_name("pythonw.exe").is_file(),
        },
        "roots": {
            "cache": str(DEFAULT_CACHE_ROOT),
            "read_only_cache": str(DEFAULT_READ_ROOT),
            "map_root": str(M.MAP_ROOT),
            "voice_lpk": str(M.VOICE_LPK),
        },
        "hashes": {
            "service_sha256": sha256_file(Path(__file__)),
            "materializer_sha256": sha256_file(H / "ot_source_voice_materializer.py"),
            "catalog_sha256": sha256_file(M.MAP_ROOT / "ot_text_voice_catalog.tjs"),
            "manifest_sha256": sha256_file(M.MAP_ROOT / "manifest.json"),
            "lpk_media_sha256": sha256_file(M.LPK_TOOL / "lpk_media.py"),
        },
        "voice_lpk": {
            "path": str(M.VOICE_LPK),
            "bytes": M.VOICE_LPK.stat().st_size if M.VOICE_LPK.is_file() else 0,
            "mtime_ns": M.VOICE_LPK.stat().st_mtime_ns if M.VOICE_LPK.is_file() else 0,
        },
        "checks": checks,
        "cache_schema": SCHEMA_READY,
        "no_source_text": True,
        "no_audio_playback": True,
    }
    if args.write_sentinel:
        if sentinel.get("ok") == 1:
            atomic_write_json(READY_MARKER, sentinel)
            sentinel["sentinel_path"] = str(READY_MARKER)
        else:
            # A failed preflight must not leave a stale success marker that
            # would make the TJS layer launch a demand process.
            try:
                READY_MARKER.unlink()
            except OSError:
                pass
            sentinel["sentinel_path"] = ""
    return sentinel


def scan_cache() -> Dict[str, Any]:
    files: List[Dict[str, Any]] = []
    if DEFAULT_CACHE_ROOT.is_dir():
        for item in sorted(DEFAULT_CACHE_ROOT.iterdir(), key=lambda p: p.name):
            if item.is_file():
                files.append({"name": item.name, "bytes": item.stat().st_size,
                              "sha256": sha256_file(item)})
    read_files: List[Dict[str, Any]] = []
    if DEFAULT_READ_ROOT.is_dir():
        for item in sorted(DEFAULT_READ_ROOT.iterdir(), key=lambda p: p.name):
            if item.is_file():
                read_files.append({"name": item.name,
                                   "bytes": item.stat().st_size,
                                   "sha256": sha256_file(item)})
    return {
        "cache_root": str(DEFAULT_CACHE_ROOT),
        "read_only_root": str(DEFAULT_READ_ROOT),
        "files": files,
        "file_count": len(files),
        "bytes": sum(item["bytes"] for item in files),
        "read_only_files": read_files,
        "read_only_count": len(read_files),
        "read_only_bytes": sum(item["bytes"] for item in read_files),
    }


def active_pids() -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    if not PID_ROOT.is_dir():
        return rows
    for item in sorted(PID_ROOT.glob("*.json")):
        try:
            data = json.loads(item.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        pid = int(data.get("pid") or 0)
        alive = 0
        if pid > 0:
            try:
                os.kill(pid, 0)
                alive = 1
            except OSError:
                alive = 0
        data["alive"] = alive
        rows.append(data)
    return rows


def status() -> Dict[str, Any]:
    sentinel = None
    if READY_MARKER.is_file():
        try:
            sentinel = json.loads(READY_MARKER.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            sentinel = {"ok": 0, "error": "sentinel_unreadable"}
    receipts: List[Dict[str, Any]] = []
    if RECEIPT_ROOT.is_dir():
        for item in sorted(RECEIPT_ROOT.glob("*.json"),
                           key=lambda p: p.stat().st_mtime_ns)[-20:]:
            try:
                data = json.loads(item.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            receipts.append({
                "name": item.name,
                "status": data.get("status"),
                "token": data.get("token"),
                "request_hash": data.get("request_hash"),
                "cache_bytes": data.get("cache", {}).get("bytes"),
                "ok": data.get("ok"),
            })
    return {
        "schema": SCHEMA_STATUS,
        "ok": 1,
        "service": str(Path(__file__).resolve()),
        "cache": scan_cache(),
        "sentinel": sentinel,
        "sentinel_path": str(READY_MARKER),
        "off_marker": OFF_MARKER.is_file(),
        "active_pids": active_pids(),
        "recent_receipts": receipts,
        "no_source_text": True,
    }


def demand(args: argparse.Namespace) -> Dict[str, Any]:
    started = time.time()
    token = str(args.token or "")
    receipt_path = Path(args.receipt) if args.receipt else (
        RECEIPT_ROOT / ("%d_%s.json" % (args.request_hash, token)))
    receipt: Dict[str, Any] = {
        "schema": SCHEMA,
        "ok": 0,
        "status": "blocked",
        "request_hash": int(args.request_hash or 0),
        "module": "",
        "bundle_id": "",
        "map": "",
        "token": token,
        "identity": {
            "entry": "",
            "entry_offset": int(args.entry_offset or 0),
            "stored_bytes": int(args.stored_bytes or 0),
            "plain_bytes": int(args.plain_bytes or 0),
            "cache_base": "",
        },
        "cache": {},
        "source": {
            "archive": "VOICE.LPK",
            "status": "unknown",
            "read_only_root": str(DEFAULT_READ_ROOT),
            "writable_root": str(DEFAULT_CACHE_ROOT),
        },
        "service": {
            "pid": os.getpid(),
            "python": sys.executable,
            "version": sys.version.split()[0],
            "sha256": sha256_file(Path(__file__)),
        },
        "materializer": {
            "path": str(H / "ot_source_voice_materializer.py"),
            "sha256": sha256_file(H / "ot_source_voice_materializer.py"),
        },
        "no_source_text": True,
        "no_audio_playback": True,
        "decode": None,
        "written": 0,
        "reused": 0,
        "elapsed_ms": 0,
    }

    try:
        if not TOKEN_RE.match(token):
            raise ServiceError("invalid_token", "len=%d" % len(token))
        for name in ("request_hash", "entry_offset", "stored_bytes", "plain_bytes"):
            value = int(getattr(args, name))
            if value <= 0:
                raise ServiceError("invalid_argument", name)
        if args.request_hash > 0xFFFFFFFF:
            raise ServiceError("invalid_argument", "request_hash")

        entry, meta, sidecar, rows = load_scene(args.request_hash)
        row = find_row(rows, token)
        verify_identity(row, args)
        row = dict(row)
        row["token"] = token
        cache_base = M.cache_base(token, row)
        receipt["module"] = meta.get("module")
        receipt["bundle_id"] = meta.get("bundle_id")
        receipt["map"] = str(entry.get("map") or "")
        receipt["identity"] = {
            "entry": row.get("entry"),
            "entry_offset": int(row.get("entry_offset") or 0),
            "stored_bytes": int(row.get("stored_bytes") or 0),
            "plain_bytes": int(row.get("plain_bytes") or 0),
            "cache_base": cache_base,
        }
        receipt["source"]["archive"] = row.get("archive")
        receipt["source"]["status"] = row.get("status")

        # Read-only A/H reuse first: never copy a frozen entity and never
        # materialize a second copy of an existing identity.
        read_hit = find_cache(DEFAULT_READ_ROOT, token, row)
        if read_hit is not None:
            detail = verify_cache(read_hit)
            receipt["status"] = "reused_read_only"
            receipt["ok"] = 1
            receipt["reused"] = 1
            receipt["cache"] = detail
            receipt["cache"]["root"] = "read_only"
            receipt["cache"]["name"] = read_hit.name
            receipt["elapsed_ms"] = int((time.time() - started) * 1000)
            if args.decode:
                receipt["decode"] = decode_null(read_hit)
                if receipt["decode"].get("ok") != 1:
                    receipt["ok"] = 0
                    receipt["status"] = "decode_failed"
            atomic_write_json(receipt_path, receipt)
            receipt["receipt"] = str(receipt_path)
            return receipt

        write_hit = find_cache(DEFAULT_CACHE_ROOT, token, row)
        if write_hit is not None:
            detail = verify_cache(write_hit)
            receipt["status"] = "reused"
            receipt["ok"] = 1
            receipt["reused"] = 1
            receipt["cache"] = detail
            receipt["cache"]["root"] = "writable"
            receipt["cache"]["name"] = write_hit.name
            receipt["elapsed_ms"] = int((time.time() - started) * 1000)
            if args.decode:
                receipt["decode"] = decode_null(write_hit)
                if receipt["decode"].get("ok") != 1:
                    receipt["ok"] = 0
                    receipt["status"] = "decode_failed"
            atomic_write_json(receipt_path, receipt)
            receipt["receipt"] = str(receipt_path)
            return receipt

        with TokenLock(token, row):
            # Another process may have completed while we waited for the lock.
            read_hit = find_cache(DEFAULT_READ_ROOT, token, row)
            write_hit = find_cache(DEFAULT_CACHE_ROOT, token, row)
            if read_hit is not None or write_hit is not None:
                hit = read_hit if read_hit is not None else write_hit
                detail = verify_cache(hit)
                receipt["status"] = ("reused_read_only"
                                     if read_hit is not None else "reused")
                receipt["ok"] = 1
                receipt["reused"] = 1
                receipt["cache"] = detail
                receipt["cache"]["root"] = ("read_only"
                                            if read_hit is not None else "writable")
                receipt["cache"]["name"] = hit.name
                receipt["elapsed_ms"] = int((time.time() - started) * 1000)
                atomic_write_json(receipt_path, receipt)
                receipt["receipt"] = str(receipt_path)
                return receipt

            plan = M.materialize_request(
                int(args.request_hash),
                cache_root=DEFAULT_CACHE_ROOT,
                limit=1,
                token_filter=token,
                map_root=M.MAP_ROOT,
                voice_lpk=M.VOICE_LPK,
            )
            items = [item for item in plan.get("materialized", [])
                     if item.get("token") == token]
            if not items:
                planned = [item for item in plan.get("rows", [])
                           if item.get("token") == token]
                status_text = (planned[0].get("effective_status")
                               if planned else "not_selected")
                raise ServiceError("materialize_not_ready", str(status_text))
            item = items[0]
            cache_path = Path(str(item.get("cache") or ""))
            detail = verify_cache(cache_path,
                                  expected_sha=str(item.get("payload_sha256") or ""))
            receipt["status"] = "materialized"
            receipt["ok"] = 1
            receipt["written"] = int(item.get("written") or 0)
            receipt["reused"] = int(item.get("reused") or 0)
            receipt["cache"] = detail
            receipt["cache"]["root"] = "writable"
            receipt["cache"]["name"] = cache_path.name
            receipt["cache"]["payload_bytes"] = int(item.get("payload_bytes") or 0)
            receipt["cache"]["container"] = item.get("container")
            receipt["elapsed_ms"] = int((time.time() - started) * 1000)
            if args.decode:
                receipt["decode"] = decode_null(cache_path)
                if receipt["decode"].get("ok") != 1:
                    receipt["ok"] = 0
                    receipt["status"] = "decode_failed"
            atomic_write_json(receipt_path, receipt)
            receipt["receipt"] = str(receipt_path)
            return receipt
    except ServiceError as exc:
        receipt["status"] = "blocked"
        receipt["ok"] = 0
        receipt["error"] = exc.code
        receipt["detail"] = exc.detail
        receipt["elapsed_ms"] = int((time.time() - started) * 1000)
        atomic_write_json(receipt_path, receipt)
        receipt["receipt"] = str(receipt_path)
        return receipt
    except Exception as exc:  # keep pythonw silent and leave a receipt
        receipt["status"] = "error"
        receipt["ok"] = 0
        receipt["error"] = type(exc).__name__
        receipt["detail"] = str(exc)[:400]
        receipt["elapsed_ms"] = int((time.time() - started) * 1000)
        atomic_write_json(receipt_path, receipt)
        receipt["receipt"] = str(receipt_path)
        return receipt


def main(argv: Optional[List[str]] = None) -> int:
    global DEFAULT_CACHE_ROOT, DEFAULT_READ_ROOT, CONTROL_ROOT
    global RECEIPT_ROOT, PID_ROOT, LOCK_ROOT, READY_MARKER, OFF_MARKER
    parser = argparse.ArgumentParser(
        description="OT source voice demand service (one token per call)")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--demand", action="store_true")
    mode.add_argument("--preflight", action="store_true")
    mode.add_argument("--status", action="store_true")
    parser.add_argument("--request-hash", type=lambda s: int(s, 0), default=0)
    parser.add_argument("--token", default="")
    parser.add_argument("--entry-offset", type=int, default=0)
    parser.add_argument("--stored-bytes", type=int, default=0)
    parser.add_argument("--plain-bytes", type=int, default=0)
    parser.add_argument("--cache-root", type=Path, default=DEFAULT_CACHE_ROOT)
    parser.add_argument("--read-root", type=Path, default=DEFAULT_READ_ROOT)
    parser.add_argument("--receipt", type=Path, default=None)
    parser.add_argument("--decode", action="store_true")
    parser.add_argument("--write-sentinel", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    DEFAULT_CACHE_ROOT = Path(args.cache_root).resolve()
    DEFAULT_READ_ROOT = Path(args.read_root).resolve()
    CONTROL_ROOT = DEFAULT_CACHE_ROOT / ".control"
    RECEIPT_ROOT = H / "evidence" / "demand"
    PID_ROOT = CONTROL_ROOT / "pids"
    LOCK_ROOT = CONTROL_ROOT / "locks"
    READY_MARKER = CONTROL_ROOT / "consumer_ready.json"
    OFF_MARKER = CONTROL_ROOT / "consumer_off"

    try:
        if args.preflight:
            result = preflight(args)
            code = EXIT_READY if result.get("ok") == 1 else EXIT_BLOCKED
        elif args.status:
            result = status()
            code = EXIT_READY
        else:
            pid_file = register_pid("demand", args.token)
            try:
                result = demand(args)
            finally:
                unregister_pid(pid_file)
            if result.get("ok") == 1:
                code = EXIT_READY
            elif result.get("status") == "error":
                code = EXIT_ERROR
            else:
                code = EXIT_BLOCKED
    except ServiceError as exc:
        result = {"schema": SCHEMA, "ok": 0, "status": "blocked",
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
