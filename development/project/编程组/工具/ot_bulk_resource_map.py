#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OT bulk resource-reference map.

Builds a traceable reference graph from the frozen OT modules to the original
LPK archives, entries and already exported candidate assets.  It reads archive
indexes only; it does not extract payloads and does not copy the existing
asset cache.  Dialogue text is never emitted.
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

ROOT = Path(r"E:\ZCode Workspace\Galgame")
H = Path(__file__).resolve().parent
D_ROOT = Path(r"D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261031-node6-ot-bulk")
SOURCE = ROOT / "临时" / "ISSUE-20261011-02" / "four-source-preservation-20261025-01" / "OT-roundtrip"
PROFILE = (ROOT / "子代理工作区" / "ISSUE-20261011-02"
           / "r-local-return-and-conditional-20261019" / "real32-new-provider-20261025-01"
           / "85-v2-ot-source-profile-20261027" / "real-profile-root01")
RES_TOOLS = ROOT / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原" / "资源组" / "工具"
OT_ROOT = Path(r"D:\Gal\[Navel]我们没有翅膀")
CORPUS = (ROOT / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原" / "资源组" / "剧本"
          / "scene_ot.jsonl")
REFERENCE_CANDIDATE = (D_ROOT.parent / "dispatch-20261031-node5-ot-scene2-continuity"
                       / "candidate" / "game")

SCHEMA = "ot-bulk-resource-map/1"
ARCHIVES = ("PIC.LPK", "CHR.LPK", "SYS.LPK", "SE.LPK", "BGM.LPK", "VOICE.LPK")
PREFIX_ARCHIVE = {"PIC": "PIC.LPK", "CHR": "CHR.LPK", "SYS": "SYS.LPK",
                  "SE": "SE.LPK", "SOUND": "SE.LPK", "BGM": "BGM.LPK",
                  "VOICE": "VOICE.LPK", "MOVIE": "MOVIE.LPK", "SCRIPT": "SCRIPT.LPK"}
PREFIX_RE = re.compile(rb"(PIC|CHR|SYS|BGM|SE|SOUND|VOICE|MOVIE|SCRIPT)[\\/]([ -~]{1,120}?\.[A-Za-z0-9]{2,4})")
BARE_RE = re.compile(rb"(?<![A-Za-z0-9_\\/])([A-Za-z0-9_][A-Za-z0-9_.\-]{1,100}\.(?:ELG|OGG|WAV|PNG|BMP|MPG|AVI|DAT|SOB))",
                     re.IGNORECASE)
HASH_RE = re.compile(r'\["(\d+)"\] = "([^"]+)"')


def sha_file(path: Path) -> str:
    import hashlib
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def name_hash(name: str) -> int:
    value = 0
    for ch in name:
        code = ord(ch)
        if 65 <= code <= 90:
            code += 32
        if 48 <= code <= 57 or 97 <= code <= 122:
            value = ((value * 131) + code) & 0xFFFFFFFF
    return value


def read_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as stream:
        return json.load(stream)


def write_json(path: Path, value: Any, compact: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if compact:
        text = json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n"
    else:
        text = json.dumps(value, ensure_ascii=False, indent=2) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")


def load_manifest() -> Dict[str, Any]:
    return read_json(PROFILE / "source_manifest.json")


def load_existing_exports() -> Dict[str, Any]:
    assets: Dict[int, Dict[str, Any]] = {}
    bgm: Dict[int, Dict[str, Any]] = {}
    voice: Dict[str, Dict[str, Any]] = {}
    chr_base: Dict[int, Dict[str, Any]] = {}
    for name, target in (("ot_resource_assets.tjs", assets),
                         ("ot_bgm_catalog.tjs", bgm),
                         ("ot_voice_catalog.tjs", voice)):
        path = REFERENCE_CANDIDATE / name
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        pattern = HASH_RE if target is not voice else re.compile(r'\["([^"]+)"\] = "([^"]+)"')
        for match in pattern.finditer(text):
            key, rel = match.group(1), match.group(2)
            file_path = REFERENCE_CANDIDATE / rel
            row = {
                "catalog": name,
                "relative_path": rel,
                "path": str(file_path),
                "exists": file_path.is_file(),
            }
            if row["exists"]:
                row["sha256"] = sha_file(file_path)
                row["bytes"] = file_path.stat().st_size
            if target is voice:
                voice[key.upper()] = row
            else:
                target[int(key)] = row
    chr_dir = REFERENCE_CANDIDATE / "assets" / "chr"
    if chr_dir.is_dir():
        for file_path in sorted(chr_dir.glob("*.png")):
            stem = file_path.stem
            for entry in (stem + ".elg", stem + ".ELG"):
                variants = (entry, "CHR\\" + entry, "CHR/" + entry)
                for variant in variants:
                    chr_base[name_hash(variant)] = {
                        "catalog": "assets/chr",
                        "relative_path": str(file_path.relative_to(REFERENCE_CANDIDATE)).replace("\\", "/"),
                        "path": str(file_path),
                        "exists": True,
                        "sha256": sha_file(file_path),
                        "bytes": file_path.stat().st_size,
                        "match_variant": variant,
                    }
    return {"assets": assets, "bgm": bgm, "voice": voice, "chr_base": chr_base,
            "counts": {"assets": len(assets), "bgm": len(bgm), "voice": len(voice),
                       "chr_base": len(chr_base)}}


def load_archives() -> Dict[str, Any]:
    sys.path.insert(0, str(RES_TOOLS))
    import lpk_media as media
    archives: Dict[str, Any] = {}
    for archive_name in ARCHIVES:
        path = OT_ROOT / archive_name
        if not path.is_file():
            continue
        lp = media.load(str(path), game="Ore-tachi ni Tsubasa wa Nai")
        names = media.names(lp)
        by_name = {name.lower(): name for name in names}
        prefix = archive_name.split(".")[0]
        by_hash: Dict[int, List[Tuple[str, str]]] = defaultdict(list)
        for entry in names:
            variants = {entry, prefix + "\\" + entry, prefix + "/" + entry}
            for variant in variants:
                by_hash[name_hash(variant)].append((entry, variant))
        archives[archive_name] = {
            "path": str(path),
            "names": names,
            "by_name": by_name,
            "by_hash": by_hash,
            "info": {name: media.info(lp, name) for name in names},
            "entry_count": len(names),
        }
    return archives


def entry_row(archive_name: str, entry: str, archives: Dict[str, Any],
              exports: Dict[str, Any], basis: str) -> Dict[str, Any]:
    archive = archives[archive_name]
    info = archive["info"].get(entry) or {}
    prefix = archive_name.split(".")[0]
    hashes = sorted({name_hash(entry), name_hash(prefix + "\\" + entry),
                     name_hash(prefix + "/" + entry)})
    existing = None
    if archive_name in ("PIC.LPK", "CHR.LPK", "SYS.LPK"):
        for h in hashes:
            if h in exports["assets"]:
                existing = dict(exports["assets"][h])
                existing["match_hash"] = h
                break
        if existing is None:
            for h in hashes:
                if h in exports["chr_base"]:
                    existing = dict(exports["chr_base"][h])
                    existing["match_hash"] = h
                    break
    elif archive_name == "BGM.LPK":
        for h in hashes:
            if h in exports["bgm"]:
                existing = dict(exports["bgm"][h])
                existing["match_hash"] = h
                break
    elif archive_name == "VOICE.LPK":
        token = entry.rsplit(".", 1)[0].upper()
        if token in exports["voice"]:
            existing = dict(exports["voice"][token])
            existing["match_token"] = token
    return {
        "archive": archive_name,
        "entry": entry,
        "entry_lower": entry.lower(),
        "entry_offset": info.get("off"),
        "entry_stored_bytes": info.get("sc"),
        "entry_plain_bytes": info.get("so"),
        "entry_flags": info.get("eflags"),
        "entry_name_hashes": hashes,
        "match_basis": basis,
        "existing_export": existing,
        "status": "exported" if existing else "archive_entry",
    }


def resolve_existing_exports(exports: Dict[str, Any], archives: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Map every reused export to its original archive entry without copying."""
    rows: List[Dict[str, Any]] = []
    for kind in ("assets", "chr_base"):
        for key, export in sorted(exports[kind].items()):
            candidates = []
            for archive_name, archive in archives.items():
                for entry, variant in archive["by_hash"].get(int(key), []):
                    candidates.append((archive_name, entry, variant))
            dedup = {(a, e): v for a, e, v in candidates}
            row = {"kind": kind, "key": key, "existing_export": export,
                   "archive": None, "entry": None,
                   "status": "archive_unresolved" if not dedup else
                   ("ambiguous" if len(dedup) > 1 else "resolved")}
            if len(dedup) == 1:
                (archive_name, entry), variant = next(iter(dedup.items()))
                info = archives[archive_name]["info"].get(entry) or {}
                row.update({"archive": archive_name, "entry": entry,
                            "match_variant": variant, "entry_offset": info.get("off"),
                            "entry_stored_bytes": info.get("sc"),
                            "entry_plain_bytes": info.get("so")})
            elif len(dedup) > 1:
                row["candidates"] = [{"archive": a, "entry": e, "variant": v}
                                     for (a, e), v in sorted(dedup.items())]
            rows.append(row)
    for key, export in sorted(exports["bgm"].items()):
        entry = None
        hits = archives.get("BGM.LPK", {}).get("by_hash", {}).get(int(key), [])
        if hits:
            entry = ("BGM.LPK", hits[0][0], hits[0][1])
        row = {"kind": "bgm", "key": key, "existing_export": export,
               "archive": entry[0] if entry else None,
               "entry": entry[1] if entry else None,
               "status": "resolved" if entry else "archive_unresolved"}
        if entry:
            info = archives[entry[0]]["info"].get(entry[1]) or {}
            row.update({"match_variant": entry[2], "entry_offset": info.get("off"),
                        "entry_stored_bytes": info.get("sc"), "entry_plain_bytes": info.get("so")})
        rows.append(row)
    for token, export in sorted(exports["voice"].items()):
        entry = archives.get("VOICE.LPK", {}).get("by_name", {}).get(token.lower() + ".ogg")
        row = {"kind": "voice", "key": token, "existing_export": export,
               "archive": "VOICE.LPK" if entry else None, "entry": entry,
               "status": "resolved" if entry else "archive_unresolved"}
        if entry:
            info = archives["VOICE.LPK"]["info"].get(entry) or {}
            row.update({"entry_offset": info.get("off"), "entry_stored_bytes": info.get("sc"),
                        "entry_plain_bytes": info.get("so")})
        rows.append(row)
    return rows


def character_refs(voice_rows: List[Dict[str, Any]], archives: Dict[str, Any],
                   exports: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Map voice-token prefixes to the exact CHR base used by the current
    runtime fallback (ot_character_native.tjs: voiceToken[0:3] + '01.png')."""
    groups: Dict[str, Dict[str, Any]] = {}
    for row in voice_rows:
        token = row["token"]
        prefix = token[:3].lower()
        if len(prefix) < 3:
            continue
        group = groups.setdefault(prefix, {"prefix": prefix, "tokens": 0, "sites": 0,
                                           "modules": Counter()})
        group["tokens"] += 1
        group["sites"] += int(row.get("sites") or 0)
        for module, count in (row.get("modules") or {}).items():
            group["modules"][module] += count
    rows: List[Dict[str, Any]] = []
    for prefix, group in sorted(groups.items()):
        entry_name = prefix + "01.elg"
        entry = archives.get("CHR.LPK", {}).get("by_name", {}).get(entry_name)
        export = None
        png = REFERENCE_CANDIDATE / "assets" / "chr" / (prefix + "01.png")
        if png.is_file():
            export = {"catalog": "assets/chr", "relative_path": "assets/chr/" + png.name,
                      "path": str(png), "exists": True, "sha256": sha_file(png),
                      "bytes": png.stat().st_size}
        row = {
            "kind": "character_prefix",
            "prefix": prefix,
            "tokens": group["tokens"],
            "sites": group["sites"],
            "modules": dict(sorted(group["modules"].items())),
            "archive": "CHR.LPK" if entry else None,
            "entry": entry,
            "existing_export": export,
            "status": ("exported" if export else ("archive_entry" if entry else "archive_missing")),
            "basis": "current runtime fallback: voiceToken[0:3] + '01.png'",
        }
        if entry:
            info = archives["CHR.LPK"]["info"].get(entry) or {}
            row.update({"entry_offset": info.get("off"), "entry_stored_bytes": info.get("sc"),
                        "entry_plain_bytes": info.get("so")})
        rows.append(row)
    return rows


def resolve_path(row: Dict[str, Any], archives: Dict[str, Any],
                 exports: Dict[str, Any]) -> Dict[str, Any]:
    prefix = row.get("prefix")
    name = row["name"]
    expected = PREFIX_ARCHIVE.get(prefix or "")
    lower = name.lower()
    if "%" in name:
        row.update({"status": "dynamic_pattern", "reason": "printf-style resource name resolved at runtime",
                    "expected_archive": expected})
        return row
    if prefix in ("MOVIE", "SCRIPT"):
        row.update({"status": "dynamic_pattern", "reason": "archive index for this family not loaded in this batch",
                    "expected_archive": expected})
        return row
    candidates: List[Tuple[str, str, str]] = []
    if expected in archives and lower in archives[expected]["by_name"]:
        entry = archives[expected]["by_name"][lower]
        candidates.append((expected, entry, "expected_name"))
    elif expected in archives:
        for variant in (name, (prefix or "") + "\\" + name, (prefix or "") + "/" + name):
            for entry, matched in archives[expected]["by_hash"].get(name_hash(variant), []):
                candidates.append((expected, entry, "expected_hash"))
    if not candidates and expected is None:
        for archive_name, archive in archives.items():
            if lower in archive["by_name"]:
                candidates.append((archive_name, archive["by_name"][lower], "bare_name"))
    dedup: Dict[Tuple[str, str], str] = {}
    for archive_name, entry, basis in candidates:
        dedup[(archive_name, entry)] = basis
    row["expected_archive"] = expected
    if len(dedup) == 1:
        (archive_name, entry), basis = next(iter(dedup.items()))
        row.update(entry_row(archive_name, entry, archives, exports, basis))
        row["status"] = row.get("status", "archive_entry")
    elif len(dedup) > 1:
        row["status"] = "ambiguous"
        row["candidates"] = [{"archive": a, "entry": e, "basis": b}
                             for (a, e), b in sorted(dedup.items())]
    else:
        if lower.endswith((".dat", ".sys", ".inf")) or lower.startswith(("text_log", "gamedata", "app_cfg", "user")):
            row["status"] = "non_archive"
            row["reason"] = "save/config/runtime file, not an LPK media entry"
        elif lower.startswith(("02d", "03d", "s_test", "s.")) or len(lower) <= 4:
            row["status"] = "format_fragment"
            row["reason"] = "printf fragment extracted from a larger runtime format string"
        else:
            row["status"] = "archive_missing"
            row["reason"] = "concrete name not found in the expected archive"
    return row


def scan_static_paths(manifest: Dict[str, Any]) -> Dict[str, Any]:
    refs: Dict[str, Dict[str, Any]] = {}
    for entry in manifest["code_containers"]:
        module = entry["module"]
        data = (SOURCE / module).read_bytes()
        for match in PREFIX_RE.finditer(data):
            prefix = match.group(1).decode("ascii").upper()
            name = match.group(2).decode("ascii")
            key = prefix + "\\" + name
            row = refs.setdefault(key, {"path": key, "prefix": prefix, "name": name,
                                        "occurrences": 0, "modules": Counter(),
                                        "first_offset": match.start()})
            row["occurrences"] += 1
            row["modules"][module] += 1
        for match in BARE_RE.finditer(data):
            name = match.group(1).decode("ascii")
            key = "\\" + name
            row = refs.setdefault(key, {"path": key, "prefix": None, "name": name,
                                        "occurrences": 0, "modules": Counter(),
                                        "first_offset": match.start()})
            row["occurrences"] += 1
            row["modules"][module] += 1
    for row in refs.values():
        row["modules"] = dict(sorted(row["modules"].items()))
    return refs


def scan_numeric_refs(push_path: Path, archives: Dict[str, Any],
                      exports: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Match 32-bit constants pushed by source code to archive name hashes."""
    rows: List[Dict[str, Any]] = []
    seen = set()
    with push_path.open("r", encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            value = row.get("raw")
            if not isinstance(value, int) or value < 0x1000:
                continue
            hits: List[Tuple[str, str, str]] = []
            for archive_name, archive in archives.items():
                for entry, variant in archive["by_hash"].get(value, []):
                    hits.append((archive_name, entry, variant))
            dedup: Dict[Tuple[str, str], str] = {}
            for archive_name, entry, variant in hits:
                dedup[(archive_name, entry)] = variant
            if not dedup:
                continue
            key = (row.get("m"), row.get("co"), value, tuple(sorted(dedup)))
            if key in seen:
                continue
            seen.add(key)
            for (archive_name, entry), variant in sorted(dedup.items()):
                if len(dedup) > 1:
                    rows.append({
                        "kind": "push_constant",
                        "module": row.get("m"),
                        "codeoffset": row.get("co"),
                        "fileoffset": row.get("fo"),
                        "value": value,
                        "archive": archive_name,
                        "entry": entry,
                        "match_variant": variant,
                        "status": "ambiguous",
                        "candidate_count": len(dedup),
                        "existing_export": None,
                    })
                else:
                    resolved = entry_row(archive_name, entry, archives, exports, "pushed_hash")
                    resolved.update({
                        "kind": "push_constant",
                        "module": row.get("m"),
                        "codeoffset": row.get("co"),
                        "fileoffset": row.get("fo"),
                        "value": value,
                    })
                    rows.append(resolved)
    return rows


def scan_voice_refs(text_path: Path, archives: Dict[str, Any],
                    exports: Dict[str, Any]) -> List[Dict[str, Any]]:
    voice_archive = archives.get("VOICE.LPK")
    tokens: Dict[str, Dict[str, Any]] = {}
    with text_path.open("r", encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            token = row.get("voice_token")
            if not token:
                continue
            token = str(token).upper()
            item = tokens.setdefault(token, {"token": token, "sites": 0, "modules": Counter()})
            item["sites"] += 1
            item["modules"][row.get("m")] += 1
    rows: List[Dict[str, Any]] = []
    for token, item in sorted(tokens.items()):
        entry_name = token.lower() + ".ogg"
        row: Dict[str, Any] = {
            "token": token,
            "sites": item["sites"],
            "modules": dict(sorted(item["modules"].items())),
        }
        if voice_archive and entry_name in voice_archive["by_name"]:
            entry = voice_archive["by_name"][entry_name]
            resolved = entry_row("VOICE.LPK", entry, archives, exports, "voice_token")
            row.update(resolved)
        else:
            row.update({"status": "archive_missing",
                        "reason": "voice token has no <token>.ogg entry in VOICE.LPK"})
        rows.append(row)
    return rows


def main(maps_dir: Path, out_manifest: Path) -> int:
    manifest = load_manifest()
    exports = load_existing_exports()
    archives = load_archives()
    static = scan_static_paths(manifest)
    static_rows = [resolve_path(dict(row), archives, exports) for row in static.values()]
    static_rows.sort(key=lambda row: row["path"].lower())
    numeric_rows = scan_numeric_refs(maps_dir / "push_sites.jsonl", archives, exports)
    voice_rows = scan_voice_refs(maps_dir / "text_sites.jsonl", archives, exports)
    export_map = resolve_existing_exports(exports, archives)
    chars = character_refs(voice_rows, archives, exports)
    all_rows = static_rows + numeric_rows + voice_rows
    status_counts = Counter(row.get("status", "unknown") for row in all_rows)
    kind_counts: Dict[str, Counter] = {
        "static_path": Counter(row.get("status") for row in static_rows),
        "push_constant": Counter(row.get("status") for row in numeric_rows),
        "voice": Counter(row.get("status") for row in voice_rows),
    }
    export_counts = Counter()
    export_bytes = 0
    for row in all_rows:
        existing = row.get("existing_export")
        if existing and existing.get("exists"):
            export_counts["referenced_existing_export"] += 1
            export_bytes += int(existing.get("bytes") or 0)
    detailed = {
        "schema": "ot-bulk-resource-detail/1",
        "generated_at_unix": __import__("time").time_ns(),
        "archives": {name: {"path": a["path"], "entries": a["entry_count"]} for name, a in archives.items()},
        "existing_exports": {
            "candidate_root": str(REFERENCE_CANDIDATE),
            "counts": exports["counts"],
        },
        "existing_export_map": export_map,
        "character_refs": chars,
        "static_refs": static_rows,
        "numeric_refs": numeric_rows,
        "voice_refs": voice_rows,
    }
    detail_path = maps_dir / "resource_refs.json"
    write_json(detail_path, detailed, compact=True)
    missing = [row for row in all_rows if row.get("status") == "archive_missing"]
    dynamic = [row for row in all_rows if row.get("status") == "dynamic_pattern"]
    ambiguous = [row for row in all_rows if row.get("status") == "ambiguous"]
    summary = {
        "schema": SCHEMA,
        "run_id": maps_dir.name,
        "counts": {
            "static_path_refs": len(static_rows),
            "push_constant_refs": len(numeric_rows),
            "voice_refs": len(voice_rows),
            "all_refs": len(all_rows),
            "status": dict(sorted(status_counts.items())),
            "by_kind": {kind: dict(sorted(counter.items())) for kind, counter in kind_counts.items()},
            "referenced_existing_exports": export_counts["referenced_existing_export"],
            "referenced_existing_export_bytes": export_bytes,
            "existing_export_map": len(export_map),
            "existing_export_map_resolved": sum(1 for row in export_map if row["status"] == "resolved"),
            "character_prefix_refs": len(chars),
            "character_prefix_exported": sum(1 for row in chars if row["status"] == "exported"),
        },
        "archives": {name: a["entry_count"] for name, a in archives.items()},
        "existing_exports": {
            "candidate_root": str(REFERENCE_CANDIDATE),
            "counts": exports["counts"],
            "policy": "reference existing exports in place; no payload copied into this run",
        },
        "no_copy_policy": {
            "payload_extracted": False,
            "assets_copied": 0,
            "reused_in_place": export_counts["referenced_existing_export"],
        },
        "archive_missing": missing[:200],
        "archive_missing_count": len(missing),
        "dynamic_patterns": dynamic[:200],
        "dynamic_pattern_count": len(dynamic),
        "ambiguous": ambiguous[:100],
        "ambiguous_count": len(ambiguous),
        "detail": str(detail_path),
        "limitations": [
            "archive entries are indexed, not decoded for content hash; existing exported assets keep their file SHA-256",
            "push-constant references are matched against archive name hashes; a zero count means the source computes the hash at runtime instead of pushing a constant",
            "character expressions are mapped through the current runtime's voice-prefix fallback and the existing export cache, not through a new semantic guess",
            "voice references come from static h462 text pointers; dynamic text buffers remain unresolved",
            "SE/movie/script archives are not played or decoded in this batch",
        ],
    }
    write_json(out_manifest, summary)
    print(json.dumps({k: summary["counts"] for k in ("static_path_refs", "push_constant_refs",
                                                     "voice_refs", "all_refs", "status",
                                                     "referenced_existing_exports")},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="OT bulk resource map")
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    raise SystemExit(main(args.run_dir.resolve(), args.out.resolve()))
