#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Request-scoped OT archive-only voice materializer.

The only supported identity source is a real h1 scene-request hash from the
frozen 51 catalog and its 412 sidecars in the normal host data root
(D59/data/ot_maps).  One request selects one scene module; only the voice
tokens referenced by that module are considered.  There is no all-scene /
all-archive mode and no filename or prefix guessing.

Plan mode is the default and never writes audio.  ``--materialize`` is the
explicit request-scoped switch used by this task for a small number of real
source requests: it reads the exact VOICE.LPK entry through the already
registered lpk_media tool, verifies index identity, probes the container
magic, and writes one identity-named file into the single shared cache.  An
existing cache file with the same payload hash is reused, never duplicated.

No source dialogue text is printed or written to any report.  Sidecars are
parsed only for metadata, voice tokens, entry/offset/size and hashes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

H = Path(__file__).resolve().parent
# Exact normal-host data root (G loader constant).  The 40M copy is only a
# frozen reference with the same catalog hash; neither tree is copied into H.
D59_MAPS = Path(
    r"D:\E盘暂存\codex借用\临时\bulk-source-library-production-20261101-59"
    r"\data\ot_maps"
)
A_MAPS = Path(
    r"E:\ZCode Workspace\Galgame\子代理工作区\ISSUE-20261011-02"
    r"\dispatch-20261101-node6-ot-bulk-text-voice-maps\maps\ot-text-voice-20261101-01"
)
MAP_ROOT = D59_MAPS
SHARED_CACHE = H / "shared-cache" / "voice"
VOICE_LPK = Path(r"D:\Gal\[Navel]我们没有翅膀\VOICE.LPK")
LPK_TOOL = Path(
    r"E:\ZCode Workspace\Galgame\工程\我们没有翅膀——格雷塔迦露德与柳木原"
    r"\资源组\工具"
)
G_DEMAND = Path(
    r"E:\ZCode Workspace\Galgame\工程\我们没有翅膀——格雷塔迦露德与柳木原"
    r"\编程组\原作忠实层\OT\ot_demand_asset_catalog.tjs"
)
DEFAULT_REUSE_ROOTS = [
    Path(
        r"E:\ZCode Workspace\Galgame\子代理工作区\ISSUE-20261011-02"
        r"\dispatch-20261101-node6-ot-bulk-text-voice-maps\candidate\game"
    ),
    Path(
        r"D:\E盘暂存\codex借用\ISSUE-20261011-02"
        r"\dispatch-20261101-node6-ot-source-request-loader\candidate\game"
    ),
    Path(
        r"D:\E盘暂存\codex借用\ISSUE-20261011-02"
        r"\dispatch-20261101-node6-ot-source-audio-path\candidate\game"
    ),
]
GAME_KEY = "Ore-tachi ni Tsubasa wa Nai"
SCHEMA_PLAN = "ot-source-voice-plan/1"
SCHEMA_MANIFEST = "ot-source-voice-materialization/1"

TOKEN_RE = re.compile(r"^[A-Za-z0-9_]{1,32}$")
FIELD_RE_TMPL = r"\b%s:(?:\"((?:\\\\.|[^\"\\\\])*)\"|(-?\d+))"


class DemandError(RuntimeError):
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


def tjs_unescape(value: str) -> str:
    out: List[str] = []
    i = 0
    while i < len(value):
        ch = value[i]
        if ch == "\\" and i + 1 < len(value):
            nxt = value[i + 1]
            mapping = {"n": "\n", "r": "\r", "t": "\t", '"': '"', "\\": "\\"}
            if nxt in mapping:
                out.append(mapping[nxt])
                i += 2
                continue
            if nxt == "x" and i + 5 <= len(value):
                try:
                    out.append(chr(int(value[i + 2:i + 6], 16)))
                    i += 6
                    continue
                except ValueError:
                    pass
        out.append(ch)
        i += 1
    return "".join(out)


def field(body: str, name: str) -> Any:
    match = re.search(FIELD_RE_TMPL % re.escape(name), body)
    if not match:
        return None
    if match.group(1) is not None:
        return tjs_unescape(match.group(1))
    return int(match.group(2))


def parse_catalog(map_root: Path) -> Dict[int, Dict[str, Any]]:
    path = map_root / "ot_text_voice_catalog.tjs"
    if not path.is_file():
        raise DemandError("catalog_missing", str(path))
    text = path.read_text(encoding="utf-8", errors="replace")
    rows: Dict[int, Dict[str, Any]] = {}
    pattern = re.compile(
        r'OTK10SourceTextVoiceCatalog\["(\d+)"\] = %\[(.*?)\];', re.S
    )
    for match in pattern.finditer(text):
        body = match.group(2)
        rows[int(match.group(1))] = {
            "module": field(body, "module"),
            "bundle": field(body, "bundle"),
            "bundle_id": field(body, "bundle_id"),
            "map": field(body, "map"),
            "map_sha256": field(body, "map_sha256"),
            "map_file_sha256": field(body, "map_file_sha256"),
            "text_entries": field(body, "text_entries"),
            "name_entries": field(body, "name_entries"),
            "voice_entries": field(body, "voice_entries"),
            "text_sites": field(body, "text_sites"),
            "text_status": field(body, "text_status"),
            "voice_status": field(body, "voice_status"),
            "name_status": field(body, "name_status"),
            "overall": field(body, "overall"),
            "runnable_text": field(body, "runnable_text"),
        }
    if not rows:
        raise DemandError("catalog_empty", str(path))
    return rows


def parse_sidecar(path: Path) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    if not path.is_file():
        raise DemandError("sidecar_missing", str(path))
    text = path.read_text(encoding="utf-8", errors="replace")
    meta_match = re.search(r"OTK10SourceSceneMapMeta = %\[(.*?)\];", text, re.S)
    if not meta_match:
        raise DemandError("sidecar_meta_missing", str(path))
    meta_body = meta_match.group(1)
    meta = {
        "bundle_id": field(meta_body, "bundle_id"),
        "hash": field(meta_body, "hash"),
        "module": field(meta_body, "module"),
        "module_base": field(meta_body, "module_base"),
        "name_entries": field(meta_body, "name_entries"),
        "name_status": field(meta_body, "name_status"),
        "overall": field(meta_body, "overall"),
        "role": field(meta_body, "role"),
        "schema": field(meta_body, "schema"),
        "source_sha256": field(meta_body, "source_sha256"),
        "text_entries": field(meta_body, "text_entries"),
        "text_sites": field(meta_body, "text_sites"),
        "text_status": field(meta_body, "text_status"),
        "voice_entries": field(meta_body, "voice_entries"),
        "voice_sites": field(meta_body, "voice_sites"),
        "voice_status": field(meta_body, "voice_status"),
        "map_sha256": field(meta_body, "map_sha256"),
    }
    rows: List[Dict[str, Any]] = []
    pattern = re.compile(
        r'OTK10SourceSceneVoiceMap\["([^"]*)"\] = %\[(.*?)\];', re.S
    )
    for match in pattern.finditer(text):
        body = match.group(2)
        rows.append(
            {
                "token": match.group(1),
                "status": field(body, "status"),
                "path": field(body, "path") or "",
                "archive": field(body, "archive") or "",
                "entry": field(body, "entry") or "",
                "entry_offset": field(body, "entry_offset"),
                "stored_bytes": field(body, "stored_bytes"),
                "plain_bytes": field(body, "plain_bytes"),
                "exported": field(body, "exported") or 0,
                "module_bound": field(body, "module_bound") or 0,
            }
        )
    return meta, rows


def parse_demand_catalog(path: Path) -> Dict[str, Dict[str, Any]]:
    rows: Dict[str, Dict[str, Any]] = {}
    if not path.is_file():
        return rows
    text = path.read_text(encoding="utf-8", errors="replace")
    pattern = re.compile(
        r'OTK10DemandAssetCatalog\["voice:([^"]+)"\] = %\[(.*?)\];', re.S
    )
    for match in pattern.finditer(text):
        body = match.group(2)
        rows[match.group(1)] = {
            "status": field(body, "status"),
            "path": field(body, "path") or "",
            "resolver_usable": field(body, "resolver_usable") or 0,
            "archive": field(body, "archive") or "",
            "entry": field(body, "entry") or "",
        }
    return rows


def load_lpk(path: Path = VOICE_LPK):
    if not (LPK_TOOL / "lpk_media.py").is_file():
        raise DemandError("lpk_tool_missing", str(LPK_TOOL / "lpk_media.py"))
    if not path.is_file():
        raise DemandError("voice_lpk_missing", str(path))
    sys.path.insert(0, str(LPK_TOOL))
    import lpk_media as media  # type: ignore

    return media, media.load(str(path), game=GAME_KEY)


def audio_magic(path: Path) -> str:
    try:
        with path.open("rb") as stream:
            head = stream.read(16)
    except OSError:
        return "unreadable"
    if head[:4] == b"OggS":
        return "ogg"
    if head[:4] == b"RIFF" and head[8:12] == b"WAVE":
        return "wav"
    return "unknown"


def reuse_path(row: Dict[str, Any], roots: Iterable[Path]) -> Optional[Path]:
    rel = str(row.get("path") or "")
    if not rel:
        return None
    for root in roots:
        candidate = root / rel
        try:
            if candidate.is_file() and candidate.stat().st_size > 0:
                return candidate
        except OSError:
            continue
    return None


def demand_path(token: str, roots: Iterable[Path],
                demand: Dict[str, Dict[str, Any]]) -> Optional[Path]:
    row = demand.get(token)
    if not row or row.get("resolver_usable") != 1:
        return None
    rel = str(row.get("path") or "")
    if not rel:
        return None
    for root in roots:
        candidate = root / rel
        try:
            if candidate.is_file() and candidate.stat().st_size > 0:
                return candidate
        except OSError:
            continue
    return None


def cache_base(token: str, row: Dict[str, Any]) -> str:
    return "%s_%s_%s_%s" % (
        token,
        int(row.get("entry_offset") or 0),
        int(row.get("stored_bytes") or 0),
        int(row.get("plain_bytes") or 0),
    )


def cache_candidates(cache_root: Path, token: str,
                     row: Dict[str, Any]) -> List[Path]:
    base = cache_root / cache_base(token, row)
    return [Path(str(base) + ".ogg"), Path(str(base) + ".wav")]


def cache_existing(cache_root: Path, token: str,
                   row: Dict[str, Any]) -> Optional[Path]:
    for candidate in cache_candidates(cache_root, token, row):
        try:
            if candidate.is_file() and candidate.stat().st_size > 0:
                return candidate
        except OSError:
            continue
    return None


def cache_describe(path: Path) -> Dict[str, Any]:
    """Metadata only.  The caller already knows the sidecar identity."""
    try:
        stat = path.stat()
        return {
            "path": str(path),
            "bytes": int(stat.st_size),
            "sha256": sha256_file(path),
            "container": audio_magic(path),
        }
    except OSError:
        return {"path": str(path), "bytes": 0, "sha256": "",
                "container": "unreadable"}


def _cache_snapshot(cache_root: Path) -> Dict[str, Any]:
    files: List[Dict[str, Any]] = []
    try:
        if cache_root.is_dir():
            for item in sorted(cache_root.iterdir(), key=lambda p: p.name):
                if item.is_file():
                    stat = item.stat()
                    files.append({"name": item.name, "bytes": int(stat.st_size)})
    except OSError:
        return {"files": [], "count": -1, "bytes": -1}
    return {"files": files, "count": len(files),
            "bytes": sum(item["bytes"] for item in files)}


def plan_request(
    request_hash: int,
    map_root: Path = MAP_ROOT,
    voice_lpk: Path = VOICE_LPK,
    cache_root: Path = SHARED_CACHE,
    reuse_roots: Optional[List[Path]] = None,
    demand_catalog: Path = G_DEMAND,
    include_rows: bool = True,
) -> Dict[str, Any]:
    """Read-only plan.  Never reads a voice payload and never writes a file."""
    catalog = parse_catalog(map_root)
    entry = catalog.get(int(request_hash))
    if entry is None:
        raise DemandError("request_not_in_catalog", str(request_hash))
    map_rel = str(entry.get("map") or "")
    if not map_rel:
        raise DemandError("map_path_missing", str(request_hash))
    sidecar = map_root / map_rel
    actual_sha = sha256_file(sidecar)
    expected_sha = str(entry.get("map_file_sha256") or "")
    if expected_sha and actual_sha != expected_sha:
        raise DemandError("sidecar_sha_mismatch", str(request_hash))
    meta, voice_rows = parse_sidecar(sidecar)
    if str(meta.get("hash")) != str(request_hash):
        raise DemandError("sidecar_hash_mismatch", str(request_hash))
    if meta.get("module") != entry.get("module") or \
            meta.get("bundle_id") != entry.get("bundle_id"):
        raise DemandError("sidecar_binding_mismatch", str(request_hash))
    if int(meta.get("voice_entries") or 0) != len(voice_rows):
        raise DemandError("sidecar_voice_count_mismatch", str(request_hash))

    roots = list(reuse_roots or DEFAULT_REUSE_ROOTS)
    demand = parse_demand_catalog(demand_catalog)
    media = None
    lp = None
    rows: List[Dict[str, Any]] = []
    counts = {
        "voice_entries": len(voice_rows),
        "ready_exported": 0,
        "ready_materialized": 0,
        "archive_only": 0,
        "blocked": 0,
    }
    for source_row in voice_rows:
        token = str(source_row.get("token") or "")
        row = dict(source_row)
        row["token"] = token
        row["cache_base"] = cache_base(token, row)
        row["reuse_host"] = ""
        row["cache_host"] = ""
        row["playable"] = 0
        if not TOKEN_RE.match(token):
            row["effective_status"] = "invalid_token"
            counts["blocked"] += 1
        elif int(row.get("exported") or 0) == 1:
            found = reuse_path(row, roots)
            if found is not None and audio_magic(found) in ("ogg", "wav"):
                row["effective_status"] = "ready_exported"
                row["reuse_host"] = str(found)
                row["playable"] = 1
                counts["ready_exported"] += 1
            else:
                row["effective_status"] = "exported_missing_or_unreadable"
                counts["blocked"] += 1
        elif row.get("status") == "archive_entry":
            if media is None:
                media, lp = load_lpk(voice_lpk)
            info = media.info(lp, row["entry"])
            if info is None:
                row["effective_status"] = "voice_lpk_missing"
                counts["blocked"] += 1
            elif (int(info.get("off") or -1) != int(row.get("entry_offset") or -2) or
                  int(info.get("sc") or -1) != int(row.get("stored_bytes") or -2) or
                  int(info.get("so") or -1) != int(row.get("plain_bytes") or -2)):
                row["effective_status"] = "voice_lpk_identity_mismatch"
                counts["blocked"] += 1
            else:
                cached = cache_existing(cache_root, token, row)
                if cached is not None:
                    detail = cache_describe(cached)
                    row["cache_host"] = str(cached)
                    row["cache_bytes"] = detail["bytes"]
                    row["cache_sha256"] = detail["sha256"]
                    row["cache_container"] = detail["container"]
                    if detail["container"] not in ("ogg", "wav"):
                        row["effective_status"] = "cache_invalid"
                        counts["blocked"] += 1
                    else:
                        row["effective_status"] = "ready_materialized"
                        row["playable"] = 1
                        counts["ready_materialized"] += 1
                else:
                    row["effective_status"] = "archive_only"
                    counts["archive_only"] += 1
        else:
            row["effective_status"] = str(row.get("status") or "blocked")
            counts["blocked"] += 1
        rows.append(row)

    plan = {
        "schema": SCHEMA_PLAN,
        "request_hash": int(request_hash),
        "module": meta.get("module"),
        "bundle_id": meta.get("bundle_id"),
        "map": map_rel,
        "map_file_sha256": actual_sha,
        "text_status": meta.get("text_status"),
        "voice_status": meta.get("voice_status"),
        "text_entries": int(meta.get("text_entries") or 0),
        "counts": counts,
        "rows": rows if include_rows else [],
        "map_root": str(map_root),
        "cache_root": str(cache_root),
        "cache_schema": "ot-shared-voice-cache/1",
        "cache_state": _cache_snapshot(cache_root),
        "no_payload_read": True,
        "no_audio_write": True,
    }
    return plan


def _atomic_write(path: Path, payload: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".otvoice-", suffix=".tmp",
                                    dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp_name, path)
    finally:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass


def materialize_request(
    request_hash: int,
    cache_root: Path = SHARED_CACHE,
    limit: int = 0,
    token_filter: Optional[str] = None,
    map_root: Path = MAP_ROOT,
    voice_lpk: Path = VOICE_LPK,
    reuse_roots: Optional[List[Path]] = None,
    demand_catalog: Path = G_DEMAND,
) -> Dict[str, Any]:
    """Explicit request path.  Writes only identity-named shared cache files."""
    plan = plan_request(
        request_hash,
        map_root=map_root,
        voice_lpk=voice_lpk,
        cache_root=cache_root,
        reuse_roots=reuse_roots,
        demand_catalog=demand_catalog,
        include_rows=True,
    )
    media, lp = load_lpk(voice_lpk)
    selected = [
        row for row in plan["rows"]
        if row["effective_status"] == "archive_only"
        and (not token_filter or row["token"] == token_filter)
    ]
    if limit and limit > 0:
        selected = selected[:limit]
    written: List[Dict[str, Any]] = []
    for row in selected:
        payload = media.read(lp, row["entry"])
        prefix_len = len(lp.get("prefix", b""))
        expected = {int(row["stored_bytes"]) + prefix_len,
                    int(row["plain_bytes"]) + prefix_len}
        if len(payload) not in expected:
            raise DemandError("payload_size_mismatch", row["token"])
        magic = "ogg" if payload[:4] == b"OggS" else (
            "wav" if payload[:4] == b"RIFF" and payload[8:12] == b"WAVE"
            else "unknown")
        if magic == "unknown":
            raise DemandError("unsupported_voice_container", row["token"])
        digest = hashlib.sha256(payload).hexdigest()
        dest = cache_root / (cache_base(row["token"], row) + "." + magic)
        reused = False
        if dest.is_file():
            try:
                reused = (sha256_file(dest) == digest)
            except OSError:
                reused = False
        if not reused:
            _atomic_write(dest, payload)
        written.append({
            "request_hash": int(request_hash),
            "token": row["token"],
            "entry": row["entry"],
            "entry_offset": row["entry_offset"],
            "stored_bytes": row["stored_bytes"],
            "plain_bytes": row["plain_bytes"],
            "payload_bytes": len(payload),
            "payload_sha256": digest,
            "container": magic,
            "cache": str(dest),
            "reused": 1 if reused else 0,
            "written": 0 if reused else 1,
        })
        row["effective_status"] = "ready_materialized"
        row["playable"] = 1
    if written:
        plan["counts"]["archive_only"] = max(
            0, plan["counts"]["archive_only"] - len(written))
        plan["counts"]["ready_materialized"] += len(written)
    plan["materialized"] = written
    plan["materialization_executed"] = True
    plan["cache_state"] = _cache_snapshot(cache_root)
    plan["no_audio_write"] = False
    plan["no_payload_read"] = False
    return plan


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Request-scoped OT archive voice planner/materializer")
    parser.add_argument("--request-hash", type=lambda s: int(s, 0), required=True)
    parser.add_argument("--map-root", type=Path, default=MAP_ROOT)
    parser.add_argument("--voice-lpk", type=Path, default=VOICE_LPK)
    parser.add_argument("--cache-root", type=Path, default=SHARED_CACHE)
    parser.add_argument("--reuse-root", type=Path, action="append", default=[])
    parser.add_argument("--demand-catalog", type=Path, default=G_DEMAND)
    parser.add_argument("--token", default="")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--materialize", action="store_true")
    parser.add_argument("--json-out", type=Path, default=None)
    args = parser.parse_args(argv)
    roots = args.reuse_root or None
    try:
        if args.materialize:
            plan = materialize_request(
                args.request_hash,
                cache_root=args.cache_root,
                limit=args.limit,
                token_filter=args.token or None,
                map_root=args.map_root,
                voice_lpk=args.voice_lpk,
                reuse_roots=roots,
                demand_catalog=args.demand_catalog,
            )
        else:
            plan = plan_request(
                args.request_hash,
                map_root=args.map_root,
                voice_lpk=args.voice_lpk,
                cache_root=args.cache_root,
                reuse_roots=roots,
                demand_catalog=args.demand_catalog,
                include_rows=True,
            )
    except DemandError as exc:
        print(json.dumps({"ok": 0, "error": exc.code, "detail": exc.detail},
                         ensure_ascii=False))
        return 2
    materialized = plan.get("materialized", [])
    summary = {
        "ok": 1,
        "schema": plan["schema"],
        "request_hash": plan["request_hash"],
        "module": plan["module"],
        "text_entries": plan["text_entries"],
        "counts": plan["counts"],
        "map_root": plan.get("map_root", ""),
        "cache_root": plan.get("cache_root", ""),
        "cache_files": plan.get("cache_state", {}).get("count", 0),
        "cache_bytes": plan.get("cache_state", {}).get("bytes", 0),
        "materialized": len(materialized),
        "written": sum(1 for item in materialized if item.get("written") == 1),
        "reused": sum(1 for item in materialized if item.get("reused") == 1),
        "no_audio_write": plan["no_audio_write"],
        "no_payload_read": plan["no_payload_read"],
    }
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(
            json.dumps(plan, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
