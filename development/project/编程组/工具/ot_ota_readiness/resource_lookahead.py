#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OT s01_02b resource lookahead and one-shot cache consumption plan.

Reuses the frozen Lucifen SOB0 loader/IR (source_ir.py), the frozen bulk
source map (source_map.jsonl / native_sites.jsonl), the D59 text/voice map,
and the read-only LPK archive indexes (lpk_media.py).

It emits only derived structural values: resource names, name hashes, module
code/file offsets, archive entry offsets/sizes, local cache paths and status.
It never copies dialogue text, image payloads or audio payloads.

Read-only inputs:
  - OT roundtrip scripts (s01_02b.sob and func_lib.sob via the source IR)
  - D59 candidate catalogs and assets (stat/read only)
  - original LPK archives (index read only)
  - H130 live-succ-08 receipt/log summary (read only)

Writes only inside this module directory unless --finalize is used for the
same module's receipt/freeze/index_delta files.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import struct
import sys
import time
from collections import Counter, OrderedDict
from pathlib import Path

ROOT = Path(r"E:\ZCode Workspace\Galgame")
H = Path(__file__).resolve().parent
H_EVIDENCE = H / "evidence"

G = ROOT / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原"
SEM = G / "编程组" / "原作语义"
TOOLS = G / "编程组" / "工具"
RES_TOOLS = G / "资源组" / "工具"
CORPUS = G / "资源组" / "剧本" / "scene_ot.jsonl"

SOURCE_DIR = ROOT / "临时" / "ISSUE-20261011-02" / "four-source-preservation-20261025-01" / "OT-roundtrip"
IR = ROOT / "子代理工作区" / "ISSUE-20261010-06" / "module-b0" / "ir-final-01"
MAPS = Path(r"D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261031-node6-ot-bulk\maps\ot-bulk-20261101-01")

D59 = Path(r"D:\E盘暂存\codex借用\临时\bulk-source-library-production-20261101-59")
D59_DATA = D59 / "data" / "ot_maps"
D59_CAND = D59 / "candidate" / "ot"
GAME = D59_CAND / "game"
OT = Path(r"D:\Gal\[Navel]我们没有翅膀")

H130 = (ROOT / "子代理工作区" / "ISSUE-20261011-02"
        / "dispatch-20261101-thread130-ot-system-successor"
        / "successor-source-production-20261102")
LIVE08 = H130 / "evidence" / "live-succ-08"
LIVE08_RECEIPT = LIVE08 / "runtime_receipt.json"
LIVE08_SUMMARY = LIVE08 / "log_summary.json"

SCENE = "s01_02b"
SCENE_MODULE = "s01_02b.sob"
SCENE_ID = "ot_s01_02b"
SCENE_HASH = 1757736023
BUNDLE_ID = "s01_02b-46a6e86c025a"

SCHEMA_REQ = "ot-resource-lookahead/1"
SCHEMA_PLAN = "ot-resource-cache-consumption-plan/1"
SCHEMA_UNK = "ot-resource-unknown/1"
SCHEMA_VER = "ot-resource-lookahead-verification/1"
SCHEMA_FREEZE = "ot-resource-lookahead-freeze/1"
SCHEMA_RECEIPT = "ot-resource-lookahead-receipt/1"
SCHEMA_DELTA = "galgame-index-delta/1"

sys.path.insert(0, str(RES_TOOLS))
sys.path.insert(0, str(SEM))

# Helper offsets are established by the existing OT source evidence and are
# cross-checked against s01_02a/02b runtime observations in this module.
HELPER_ROLES = {
    108336: "bg_numeric",
    42448: "bg_variant_numeric",
    128512: "bgm_numeric",
    82052: "chr_name",
    115772: "chr_expression_name",
    108632: "pic_string",
    109848: "pic_effect_string",
    130904: "se_string",
}
ROLE_LABEL = {
    "bg_numeric": "background, numeric id + letter variant",
    "bg_variant_numeric": "background variant, numeric id + letter variant",
    "bgm_numeric": "BGM, numeric id + selector",
    "chr_name": "character base, CHR name string",
    "chr_expression_name": "character expression, CHR name string",
    "pic_string": "PIC image, explicit path string",
    "pic_effect_string": "PIC effect, explicit path string",
    "se_string": "SE, explicit path string",
}

# Hash-algorithm validation pairs taken from the live-succ-09 scene2 log and
# resolved read-only against the LPK indexes. These are validation samples,
# not s01_02b requests.
HASH_VALIDATION = [
    (1294954710, r"PIC\BG72.ELG", "live-succ-08 fatal hash, H130 receipt"),
    (3611231407, r"BGM\BGM06B.OGG", "live-succ-08 terminal BGM hash, H130 handoff"),
    (3933125171, r"CHR\KAZ01A.ELG", "live-succ-09 scene2 H228_STAGED"),
    (3935373262, r"CHR\KAZ01B.ELG", "live-succ-09 scene2 H228_STAGED"),
    (3939869444, r"CHR\KAZ01D.ELG", "live-succ-09 scene2 H228_STAGED"),
    (3946613717, r"CHR\KAZ01G.ELG", "live-succ-09 scene2 H228_STAGED"),
    (2066371215, r"PIC\BG41E.ELG", "live-succ-09 scene2 H228_STAGED"),
    (413703038, r"PIC\BG43.ELG", "live-succ-09 scene2 H228_STAGED"),
    (641685666, r"PIC\EC28.ELG", "live-succ-09 scene2 H228_LOAD/STAGED"),
]

PREVIOUS_TERMINAL = {
    "hash": 1294954710,
    "module": "func_lib.sob",
    "codeoffset": 119548,
    "step": 286,
    "exception": "OTK10_ASSET_UNMAPPED",
    "source": "dispatch fact for live-succ-08; confirmed by name hash resolution",
}


class LookaheadError(RuntimeError):
    pass


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")


def read_json(path: Path):
    with path.open("r", encoding="utf-8") as stream:
        return json.load(stream)


def name_hash(name: str) -> int:
    """Lucifen asset name hash (A-Z folded to lowercase; only 0-9/a-z fold)."""
    value = 0
    for ch in name:
        code = ord(ch)
        if 65 <= code <= 90:
            code += 32
        if 48 <= code <= 57 or 97 <= code <= 122:
            value = ((value * 131) + code) & 0xFFFFFFFF
    return value


def variant_suffix(variant: int) -> str | None:
    if variant == 0:
        return ""
    if 1 <= variant <= 26:
        return chr(64 + variant)
    return None


def is_ascii_resource_name(value: str) -> bool:
    return bool(re.fullmatch(r"[A-Za-z0-9_\\/.\-]{2,120}", value))


def decode_cstring(data: bytes, header: int, ptr: int) -> str | None:
    if ptr is None or ptr < 0:
        return None
    start = header + ptr
    if start < 0 or start >= len(data):
        return None
    end = data.find(b"\x00", start, min(len(data), start + 160))
    if end <= start:
        return None
    try:
        text = data[start:end].decode("ascii")
    except UnicodeDecodeError:
        return None
    return text if is_ascii_resource_name(text) else None


def load_source_ir():
    sys.path.insert(0, str(SEM))
    import source_ir  # noqa: E402
    path = SOURCE_DIR / SCENE_MODULE
    data = path.read_bytes()
    container = source_ir.parse_container(data, SCENE_MODULE)
    items = source_ir.decode(container)
    return path, data, container, items


def collect_scene_rows():
    """Stream the frozen bulk source map and keep only the target scene rows."""
    rows = []
    path = MAPS / "source_map.jsonl"
    with path.open("r", encoding="utf-8") as stream:
        for line in stream:
            if '"m":"%s"' % SCENE_MODULE not in line:
                continue
            rows.append(json.loads(line))
    return rows


def collect_func_rows():
    rows = []
    path = MAPS / "source_map.jsonl"
    with path.open("r", encoding="utf-8") as stream:
        for line in stream:
            if '"m":"func_lib.sob"' not in line:
                continue
            rows.append(json.loads(line))
    return rows


def load_procedures():
    path = IR / "procedures.json"
    return read_json(path)["procedures"]


def load_module_index():
    return read_json(MAPS / "module_index.json")


def parse_meta(text: str) -> dict:
    match = re.search(r"OTK10SourceSceneMapMeta = %\[(.*?)\];", text, re.S)
    if not match:
        return {}
    body = match.group(1)
    fields = {}
    for match in re.finditer(r'([A-Za-z0-9_]+):(?:"([^"]*)"|(-?\d+))', body):
        key = match.group(1)
        fields[key] = match.group(2) if match.group(2) is not None else int(match.group(3))
    return fields


def parse_voice_map(text: str) -> list[dict]:
    rows = []
    pattern = re.compile(r'OTK10SourceSceneVoiceMap\["([^"]+)"\] = %\[(.*?)\];', re.S)
    for match in pattern.finditer(text):
        token = match.group(1)
        body = match.group(2)

        def num(key):
            hit = re.search(r"\b%s:(\d+)" % key, body)
            return int(hit.group(1)) if hit else None

        def string(key):
            hit = re.search(r'\b%s:"([^"]*)"' % key, body)
            return hit.group(1) if hit else ""

        sites = []
        for site in re.finditer(r"\[(\d+),(\d+),\"(\d+)\"\]", body):
            sites.append({"codeoffset": int(site.group(1)),
                          "fileoffset": int(site.group(2)),
                          "text_key": site.group(3)})
        rows.append({
            "token": token,
            "status": string("status"),
            "archive": string("archive"),
            "entry": string("entry"),
            "entry_offset": num("entry_offset"),
            "stored_bytes": num("stored_bytes"),
            "plain_bytes": num("plain_bytes"),
            "exported": num("exported"),
            "module_bound": num("module_bound"),
            "sites": sites,
        })
    rows.sort(key=lambda row: row["token"])
    return rows


def load_corpus_scene():
    with CORPUS.open("r", encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            if row.get("script") == SCENE:
                return row
    raise LookaheadError("scene row not found in corpus: %s" % SCENE)


def parse_assignments(path: Path, prefix: str) -> dict[str, str]:
    text = path.read_text(encoding="utf-8", errors="replace")
    return dict(re.findall(r'%s\["([^"]+)"\] = "([^"]*)"' % re.escape(prefix), text))


def parse_demand(path: Path) -> dict[str, dict]:
    text = path.read_text(encoding="utf-8", errors="replace")
    result = {}
    pattern = re.compile(r'OTK10DemandAssetCatalog\["([^"]+)"\] = %\[(.*?)\];', re.S)
    for match in pattern.finditer(text):
        key, body = match.group(1), match.group(2)
        row = {}
        for field in ("path", "kind", "reason"):
            hit = re.search(r'\b%s:"([^"]*)"' % field, body)
            if hit:
                row[field] = hit.group(1)
        for field in ("width", "height", "resolver_usable", "entry_bytes"):
            hit = re.search(r"\b%s:(\d+)" % field, body)
            if hit:
                row[field] = int(hit.group(1))
        result[key] = row
    return result


class ArchiveIndex:
    def __init__(self, path: Path, prefix: str):
        self.path = path
        self.prefix = prefix
        import lpk_media as media
        self.media = media
        self.lp = media.load(str(path), game="Ore-tachi ni Tsubasa wa Nai")
        self.names = media.names(self.lp)
        self.by_lower = {name.lower(): name for name in self.names}
        self._by_hash = None
        self._info = {}

    def by_hash(self, target: int):
        if self._by_hash is None:
            mapping = {}
            for entry in self.names:
                variants = {entry, self.prefix + "\\" + entry, self.prefix + "/" + entry}
                for variant in variants:
                    mapping.setdefault(name_hash(variant), []).append((entry, variant))
            self._by_hash = mapping
        return self._by_hash.get(target, [])

    def info(self, entry: str) -> dict:
        if entry not in self._info:
            try:
                self._info[entry] = self.media.info(self.lp, entry) or {}
            except Exception:
                self._info[entry] = {}
        return self._info[entry]


_ARCHIVES: dict[str, ArchiveIndex] = {}


def archive_for(kind: str, name: str) -> ArchiveIndex:
    if kind == "voice":
        archive = "VOICE.LPK"
    elif kind == "bgm":
        archive = "BGM.LPK"
    elif kind == "se":
        archive = "SE.LPK"
    else:
        prefix = name.split("\\", 1)[0].upper()
        archive = {"PIC": "PIC.LPK", "CHR": "CHR.LPK", "SYS": "SYS.LPK"}.get(prefix)
        if not archive:
            raise LookaheadError("no archive for image prefix: %s" % name)
    if archive not in _ARCHIVES:
        _ARCHIVES[archive] = ArchiveIndex(OT / archive, archive.split(".")[0])
    return _ARCHIVES[archive]


def expected_entry(kind: str, name: str) -> tuple[str, str]:
    if kind == "voice":
        return "VOICE.LPK", name.lower() + ".ogg"
    parts = name.split("\\", 1)
    if len(parts) != 2:
        raise LookaheadError("request name lacks archive prefix: %s" % name)
    prefix, leaf = parts[0].upper(), parts[1]
    if kind == "image":
        archive = {"PIC": "PIC.LPK", "CHR": "CHR.LPK", "SYS": "SYS.LPK"}.get(prefix)
    elif kind == "se":
        archive = "SE.LPK"
    elif kind == "bgm":
        archive = "BGM.LPK"
    else:
        archive = None
    if not archive:
        raise LookaheadError("unsupported request kind/prefix: %s %s" % (kind, name))
    return archive, leaf.lower()


def resolve_archive(kind: str, name: str) -> dict:
    archive_name, entry_lower = expected_entry(kind, name)
    index = archive_for(kind, name)
    entry = index.by_lower.get(entry_lower)
    basis = "exact_name"
    if entry is None:
        hits = index.by_hash(name_hash(name))
        dedup = sorted({hit[0] for hit in hits})
        if len(dedup) == 1:
            entry = dedup[0]
            basis = "name_hash_variant"
        elif len(dedup) > 1:
            return {"archive": archive_name, "entry": None,
                    "status": "ambiguous_archive_entry",
                    "candidates": dedup, "match_basis": "name_hash_variant"}
        else:
            return {"archive": archive_name, "entry": None,
                    "status": "archive_missing", "match_basis": "none"}
    info = index.info(entry)
    return {
        "archive": archive_name,
        "archive_path": str(index.path),
        "entry": entry,
        "match_basis": basis,
        "entry_offset": info.get("off"),
        "stored_bytes": info.get("sc"),
        "plain_bytes": info.get("so"),
        "entry_flags": info.get("eflags"),
        "status": "archive_entry",
    }


def file_fingerprint(path: Path) -> dict:
    if not path.is_file():
        return {"exists": False}
    before = path.stat()
    try:
        digest = sha256_file(path)
    except OSError:
        digest = None
    after = path.stat()
    row = {
        "exists": True,
        "bytes": after.st_size,
        "sha256": digest,
        "mtime_ns": after.st_mtime_ns,
    }
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        row["unstable_during_read"] = True
    return row


def png_dimensions(path: Path):
    try:
        with path.open("rb") as stream:
            head = stream.read(24)
    except OSError:
        return None
    if len(head) < 24 or head[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    return struct.unpack(">II", head[16:24])


def elg_dimensions(payload: bytes):
    try:
        import elg2png
        reader = elg2png.Reader(payload)
        reader.read_header()
        return (reader.w, reader.h)
    except Exception:
        return None


def first_source(row: dict) -> tuple:
    sources = row.get("sources") or []
    if not sources:
        return (1 << 30, 1 << 30)
    best = min(sources, key=lambda s: (s.get("codeoffset") if s.get("codeoffset") is not None else 1 << 30,
                                       s.get("fileoffset") if s.get("fileoffset") is not None else 1 << 30))
    return (best.get("codeoffset") if best.get("codeoffset") is not None else 1 << 30,
            best.get("fileoffset") if best.get("fileoffset") is not None else 1 << 30)


class Requests:
    def __init__(self):
        self.rows: "OrderedDict[tuple[str, str], dict]" = OrderedDict()

    def add(self, kind: str, name: str, source: dict, evidence: str, **extra) -> dict:
        key = (kind, name.upper() if kind != "voice" else name)
        row = self.rows.get(key)
        if row is None:
            row = {
                "kind": kind,
                "request_name": name.upper() if kind != "voice" else name,
                "name_hash": None if kind == "voice" else name_hash(name),
                "hash_basis": "lucifen_name_hash(lowercase A-Z, keep 0-9/a-z)",
                "sources": [],
                "evidence": [],
                "extras": {},
                "required": True,
            }
            self.rows[key] = row
        row["sources"].append(source)
        if evidence not in row["evidence"]:
            row["evidence"].append(evidence)
        for k, v in extra.items():
            if k not in row["extras"]:
                row["extras"][k] = v
            elif isinstance(row["extras"][k], list) and isinstance(v, list):
                row["extras"][k].extend(v)
        if extra.get("required") is False:
            row["required"] = False
        return row


def scan_scene(items, data, header, requests: Requests, scene_rows):
    window = []
    static_paths = []
    events = []
    call_targets = {row["co"]: (row.get("ct") or []) for row in scene_rows}
    for item in items:
        op = item["op"]
        co = item["codeoffset"]
        fo = item["fileoffset"]
        if op == 8:
            ptr = None
            for operand in item["operands"]:
                for rel in operand.get("relocations") or []:
                    if rel.get("table") == 4:
                        ptr = rel.get("value")
            raw = item["raw_operands"][0] if item["raw_operands"] else None
            text = decode_cstring(data, header, ptr) if ptr is not None else None
            if text and ("\\" in text or re.search(r"\.(elg|ogg|png|wav|bmp|mpg|avi)$", text, re.I)):
                static_paths.append({"codeoffset": co, "fileoffset": fo, "value": text})
            window.append({"codeoffset": co, "fileoffset": fo, "raw": raw,
                           "ptr": ptr, "string": text})
            if len(window) > 16:
                del window[:-12]
            continue
        if op == 4 and call_targets.get(co):
            target_list = call_targets[co]
            target = {"module": target_list[0][0], "codeoffset": target_list[0][1]}
            if target.get("module") == "func_lib.sob":
                offset = target.get("codeoffset")
                role = HELPER_ROLES.get(offset)
                if role:
                    nums = [w["raw"] for w in window
                            if w["raw"] is not None and w["ptr"] is None]
                    strings = [w["string"] for w in window if w["string"]]
                    site = {
                        "module": SCENE_MODULE,
                        "codeoffset": co,
                        "fileoffset": fo,
                        "call_target": "func_lib.sob:%d" % offset,
                        "helper_role": role,
                        "origin": "static_call",
                    }
                    push = window[-1] if window else {}
                    if role in ("bg_numeric", "bg_variant_numeric"):
                        if len(nums) >= 2:
                            bg_id, variant = nums[0], nums[1]
                            suffix = variant_suffix(variant)
                            if bg_id >= 0 and suffix is not None:
                                name = "PIC\\BG%d%s.ELG" % (bg_id, suffix)
                                site.update({"numeric_id": bg_id, "variant": variant,
                                             "push_codeoffset": min(w["codeoffset"] for w in window),
                                             "push_fileoffset": min(w["fileoffset"] for w in window)})
                                requests.add("image", name, site, "static_numeric_bg")
                                events.append({"kind": "bg_load", "codeoffset": co,
                                               "id": bg_id, "variant": variant, "name": name})
                            else:
                                events.append({"kind": "bg_unresolved", "codeoffset": co,
                                               "raw": nums[:4]})
                    elif role == "bgm_numeric":
                        if len(nums) >= 3:
                            bgm_id, selector = nums[0], nums[2]
                            if bgm_id == 0:
                                events.append({"kind": "bgm_stop_or_fade", "codeoffset": co,
                                               "raw": nums[:4]})
                            else:
                                special_base = bgm_id in (13, 52, 82, 88) or bgm_id >= 91
                                if special_base:
                                    name = "BGM\\BGM%02d.OGG" % bgm_id
                                    alt = None
                                elif selector == 1:
                                    name = "BGM\\BGM%02dB.OGG" % bgm_id
                                    alt = "BGM\\BGM%02dA.OGG" % bgm_id
                                else:
                                    name = None
                                    alt = None
                                if name is None:
                                    events.append({"kind": "bgm_selector_unresolved",
                                                   "codeoffset": co, "raw": nums[:4]})
                                else:
                                    site.update({"numeric_id": bgm_id, "selector": selector,
                                                 "push_codeoffset": min(w["codeoffset"] for w in window),
                                                 "push_fileoffset": min(w["fileoffset"] for w in window)})
                                    requests.add("bgm", name, site, "static_numeric_bgm")
                                    if alt is not None:
                                        requests.add("bgm", alt, dict(site, role="alternate_variant"),
                                                     "static_numeric_bgm_alternate",
                                                     alternate_of=name, required=False)
                                    events.append({"kind": "bgm_load", "codeoffset": co,
                                                   "id": bgm_id, "selector": selector,
                                                   "name": name, "alternate": alt})
                        else:
                            events.append({"kind": "bgm_unresolved", "codeoffset": co,
                                           "raw": nums[:4]})
                    elif role in ("chr_name", "chr_expression_name"):
                        name = strings[-1] if strings else None
                        if name and re.fullmatch(r"[A-Za-z0-9_]{2,32}", name):
                            site.update({"push_codeoffset": window[-1]["codeoffset"],
                                         "push_fileoffset": window[-1]["fileoffset"],
                                         "pushed_name": name})
                            requests.add("image", "CHR\\%s.ELG" % name, site,
                                         "static_chr_name")
                    elif role in ("pic_string", "pic_effect_string"):
                        name = strings[-1] if strings else None
                        if name and re.fullmatch(r"PIC\\[A-Za-z0-9_]+\.ELG", name.upper()):
                            site.update({"push_codeoffset": window[-1]["codeoffset"],
                                         "push_fileoffset": window[-1]["fileoffset"],
                                         "pushed_name": name})
                            requests.add("image", name, site, "static_pic_string")
                    elif role == "se_string":
                        name = strings[-1] if strings else None
                        if name and re.fullmatch(r"SE\\[A-Za-z0-9_]+\.OGG", name.upper()):
                            site.update({"push_codeoffset": window[-1]["codeoffset"],
                                         "push_fileoffset": window[-1]["fileoffset"],
                                         "pushed_name": name})
                            requests.add("se", name, site, "static_se_string")
            window = []
            continue
        if op in (0, 1, 6, 7):
            window = []
    return static_paths, events


def add_corpus_requests(requests: Requests, corpus: dict, voice_rows: list[dict]):
    for asset in corpus.get("assets") or []:
        ref = asset.get("ref")
        kind = asset.get("kind")
        if not ref or kind not in ("pic", "se"):
            continue
        target_kind = "image" if kind == "pic" else "se"
        requests.add(target_kind, ref, {
            "module": SCENE_MODULE,
            "codeoffset": None,
            "fileoffset": None,
            "origin": "corpus_assets",
            "out_relpath": asset.get("out_relpath"),
            "hit": asset.get("hit"),
        }, "corpus_asset_ref")
    tokens = set()
    for line in corpus.get("lines") or []:
        audio = line.get("audio")
        if not audio:
            continue
        items = audio if isinstance(audio, list) else [audio]
        for item in items:
            base = os.path.basename(str(item)).lower()
            match = re.fullmatch(r"ot_([a-z0-9_]+)\.ogg", base)
            if match:
                tokens.add(match.group(1).upper())
    map_tokens = {row["token"].upper(): row for row in voice_rows}
    for token in sorted(tokens):
        row = map_tokens.get(token, {})
        requests.add("voice", token, {
            "module": SCENE_MODULE,
            "codeoffset": (row.get("sites") or [{}])[0].get("codeoffset"),
            "fileoffset": (row.get("sites") or [{}])[0].get("fileoffset"),
            "origin": "corpus_line_audio",
        }, "corpus_voice_ref")
    return tokens, map_tokens


def add_static_paths(requests: Requests, static_paths):
    for row in static_paths:
        value = row["value"].upper()
        if re.fullmatch(r"PIC\\[A-Za-z0-9_]+\.ELG", value):
            requests.add("image", value, {
                "module": SCENE_MODULE, "codeoffset": row["codeoffset"],
                "fileoffset": row["fileoffset"], "origin": "pushed_string",
            }, "static_string_push")
        elif re.fullmatch(r"SE\\[A-Za-z0-9_]+\.OGG", value):
            requests.add("se", value, {
                "module": SCENE_MODULE, "codeoffset": row["codeoffset"],
                "fileoffset": row["fileoffset"], "origin": "pushed_string",
            }, "static_string_push")


def add_voice_map(requests: Requests, voice_rows):
    for row in voice_rows:
        sites = row.get("sites") or []
        source = {
            "module": SCENE_MODULE,
            "codeoffset": sites[0]["codeoffset"] if sites else None,
            "fileoffset": sites[0]["fileoffset"] if sites else None,
            "origin": "d59_voice_map",
            "text_key": sites[0]["text_key"] if sites else None,
            "archive_meta": {
                "archive": row.get("archive"),
                "entry": row.get("entry"),
                "entry_offset": row.get("entry_offset"),
                "stored_bytes": row.get("stored_bytes"),
                "plain_bytes": row.get("plain_bytes"),
                "status": row.get("status"),
            },
        }
        requests.add("voice", row["token"], source, "d59_voice_map")


def build_local_maps():
    assets = parse_assignments(GAME / "ot_resource_assets.tjs", "OTK10AssetCatalog")
    bgm = parse_assignments(GAME / "ot_bgm_catalog.tjs", "OTK10BgmCatalog")
    se = parse_assignments(GAME / "ot_se_catalog.tjs", "OTK10SeCatalog")
    voice = parse_assignments(GAME / "ot_voice_catalog.tjs", "OTK10VoiceCatalog")
    demand = parse_demand(GAME / "ot_demand_asset_catalog.tjs")
    return {"image": assets, "bgm": bgm, "se": se, "voice": voice, "demand": demand}


def local_resolution(row: dict, maps: dict, archive: dict) -> dict:
    kind = row["kind"]
    name = row["request_name"]
    h = row["name_hash"]
    game = GAME
    exact = None
    catalog_rel = None
    if kind == "image":
        catalog_rel = maps["image"].get(str(h))
        exact = game / "assets" / ("asset_%d.png" % h)
        demand = maps["demand"].get("image:%d" % h)
    elif kind == "bgm":
        catalog_rel = maps["bgm"].get(str(h))
        exact = game / "assets" / "bgm" / ("asset_%d.ogg" % h)
        demand = None
    elif kind == "se":
        catalog_rel = maps["se"].get(str(h))
        entry = archive.get("entry") or (expected_entry(kind, name)[1])
        exact = game / "assets" / "se" / entry.lower()
        demand = None
    else:
        catalog_rel = maps["voice"].get(name)
        entry = archive.get("entry") or (name.lower() + ".ogg")
        exact = game / "assets" / "voice" / entry.lower()
        demand = None
    catalog_path = (game / catalog_rel) if catalog_rel else None
    local = {
        "catalog": {
            "file": {"image": "ot_resource_assets.tjs", "bgm": "ot_bgm_catalog.tjs",
                     "se": "ot_se_catalog.tjs", "voice": "ot_voice_catalog.tjs"}[kind],
            "relative_path": catalog_rel,
            "exists": bool(catalog_rel),
        },
        "catalog_file": file_fingerprint(catalog_path) if catalog_path else {"exists": False},
        "exact_path": str(exact) if exact else None,
        "exact_relative_path": str(exact.relative_to(game)).replace("\\", "/") if exact else None,
        "exact_file": file_fingerprint(exact) if exact else {"exists": False},
        "demand": demand,
    }
    archive_ok = archive.get("status") == "archive_entry"
    if kind == "image":
        dims = None
        if exact and local["exact_file"]["exists"]:
            dims = png_dimensions(exact)
        if dims is None and archive_ok and archive.get("entry"):
            try:
                index = archive_for("image", name)
                dims = elg_dimensions(index.media.read(index.lp, archive["entry"]))
            except Exception:
                dims = None
        local["dims"] = list(dims) if dims else None
        if dims:
            local["dims_line"] = 'OTK10AssetDims["%d"] = [%d, %d];' % (h, dims[0], dims[1])
    if not row.get("required", True):
        local["status"] = "alternate_not_required"
        local["action"] = "none"
        return local
    if catalog_path and local["catalog_file"]["exists"]:
        status = "consumable_catalog"
        action = "none"
    elif kind == "image" and demand and demand.get("resolver_usable") == 1:
        demand_path = game / demand.get("path", "")
        if demand_path.is_file():
            status = "consumable_demand"
            action = "none"
        elif archive_ok:
            status = "archive_only"
            action = "materialize_and_catalog"
        else:
            status = "missing_archive"
            action = "unknown"
    elif kind == "bgm" and exact and local["exact_file"]["exists"]:
        status = "consumable_exact_hash_fallback"
        action = "none"
    elif exact and local["exact_file"]["exists"]:
        status = "needs_catalog_entry"
        action = "add_catalog_only"
    elif archive_ok:
        status = "archive_only"
        action = "materialize_and_catalog"
    else:
        status = "missing_archive"
        action = "unknown"
    local["status"] = status
    local["action"] = action
    if kind == "image" and h is not None:
        local["catalog_line"] = 'OTK10AssetCatalog["%d"] = "%s";' % (
            h, "assets/asset_%d.png" % h)
        local["target_relative_path"] = "assets/asset_%d.png" % h
    elif kind == "bgm" and h is not None:
        local["catalog_line"] = 'OTK10BgmCatalog["%d"] = "%s";' % (
            h, "assets/bgm/asset_%d.ogg" % h)
        local["target_relative_path"] = "assets/bgm/asset_%d.ogg" % h
    elif kind == "se" and h is not None:
        entry = (archive.get("entry") or expected_entry(kind, name)[1]).lower()
        local["catalog_line"] = 'OTK10SeCatalog["%d"] = "%s";' % (h, "assets/se/" + entry)
        local["target_relative_path"] = "assets/se/" + entry
    elif kind == "voice":
        entry = (archive.get("entry") or (name.lower() + ".ogg")).lower()
        local["catalog_line"] = 'OTK10VoiceCatalog["%s"] = "%s";' % (name, "assets/voice/" + entry)
        local["target_relative_path"] = "assets/voice/" + entry
    return local


def build_runtime_crosscheck(requests: Requests):
    receipt = read_json(LIVE08_RECEIPT) if LIVE08_RECEIPT.is_file() else {}
    summary = read_json(LIVE08_SUMMARY) if LIVE08_SUMMARY.is_file() else {}
    checks = []
    for digest, name, basis in HASH_VALIDATION:
        checks.append({
            "hash": digest,
            "expected_name": name,
            "computed_hash": name_hash(name),
            "match": name_hash(name) == digest,
            "basis": basis,
        })
    return {
        "source_receipt": str(LIVE08_RECEIPT),
        "source_summary": str(LIVE08_SUMMARY),
        "receipt_counts": (receipt.get("counts") or {}),
        "summary_counts": (summary.get("counts") or {}),
        "previous_terminal": PREVIOUS_TERMINAL,
        "hash_validation": checks,
    }


def mark_observed(requests: Requests, runtime: dict):
    observed = {}
    for digest in (1294954710, 3611231407):
        for row in requests.rows.values():
            if row.get("name_hash") == digest:
                row.setdefault("runtime", {})["observed_hash"] = digest
                row["runtime"]["observed_basis"] = (
                    "live-succ-08 fatal hash" if digest == 1294954710 else "live-succ-08 BGM hash")
                observed[digest] = row["request_name"]
    runtime["observed_request_map"] = observed


def build_outputs(requests: Requests, runtime: dict, meta: dict, module_row: dict,
                  procedures: list, scene_items: int, func_rows: list, maps: dict,
                  corpus: dict, events: list, scene_rows: list):
    ordered = sorted(requests.rows.values(),
                     key=lambda row: ({"image": 0, "bgm": 1, "se": 2, "voice": 3}[row["kind"]],
                                      first_source(row), row["request_name"]))
    for row in ordered:
        archive = resolve_archive(row["kind"], row["request_name"])
        row["archive_resolution"] = archive
        row["local"] = local_resolution(row, maps, archive)
        row["first_use"] = {"codeoffset": first_source(row)[0] if first_source(row)[0] < (1 << 30) else None,
                            "fileoffset": first_source(row)[1] if first_source(row)[1] < (1 << 30) else None}
    status_counts = Counter(row["local"]["status"] for row in ordered)
    action_counts = Counter(row["local"]["action"] for row in ordered)

    procedure_starts = [p["codeoffset"] for p in procedures if p["module"] == "func_lib.sob"]
    procedure_starts.sort()

    def procedure_for(offset):
        import bisect
        index = bisect.bisect_right(procedure_starts, offset) - 1
        if index < 0:
            return None
        start = procedure_starts[index]
        end = procedure_starts[index + 1] if index + 1 < len(procedure_starts) else None
        return start, end

    direct_calls = {}
    for scene_row in scene_rows:
        for target in scene_row.get("ct") or []:
            if target[0] != "func_lib.sob":
                continue
            offset = int(target[1])
            key = "func_lib.sob:%d" % offset
            entry = direct_calls.setdefault(key, {
                "target": key,
                "helper_role": HELPER_ROLES.get(offset, "presentation_or_control"),
                "calls": 0,
                "scene_sites": [],
                "procedure": None,
                "native_indices_in_procedure_range": [],
                "native_scope": "IR procedure range only; not a per-call proof",
            })
            entry["scene_sites"].append(scene_row.get("co"))
    for entry in direct_calls.values():
        entry["scene_sites"] = sorted({x for x in entry["scene_sites"] if x is not None})
        entry["calls"] = len(entry["scene_sites"])
        offset = int(entry["target"].split(":")[1])
        proc_range = procedure_for(offset)
        if proc_range:
            start, end = proc_range
            entry["procedure"] = start
            indices = set()
            for func_row in func_rows:
                co = func_row["co"]
                if start <= co < (end if end is not None else 1 << 30):
                    if func_row.get("ni") is not None:
                        indices.add(func_row["ni"])
            entry["native_indices_in_procedure_range"] = sorted(indices)
    closure = {
        "scene": {
            "scene_id": SCENE_ID,
            "module": SCENE_MODULE,
            "source_hash": module_row.get("sha256"),
            "instructions": module_row.get("instructions"),
            "native_sites": module_row.get("native_sites"),
            "text_sites": module_row.get("text_sites"),
            "scene_request_hash": SCENE_HASH,
            "bundle_id": BUNDLE_ID,
        },
        "direct_func_lib_calls": sorted(direct_calls.values(),
                                        key=lambda x: int(x["target"].split(":")[1])),
        "h228_native_sites_in_func_lib": [
            {**site, "procedure": procedure_for(site["offset"])[0] if procedure_for(site["offset"]) else None}
            for site in H228_SITES
        ],
        "h650_native_site": {"offset": 129712, "procedure": 128512,
                             "native_index": 650},
        "evidence_level": ("static direct call edges from the frozen SOB0 IR; "
                           "helper procedure native indices are bounded by IR procedure ranges; "
                           "deeper call paths and runtime branches are not fully expanded"),
        "role_basis": ROLE_LABEL,
    }

    request_counts = Counter(row["kind"] for row in ordered)
    required_rows = [row for row in ordered if row.get("required", True)]
    required_counts = Counter(row["kind"] for row in required_rows)
    resource_requests = {
        "schema": SCHEMA_REQ,
        "issue": "ISSUE-20261011-02-original-fidelity",
        "thread": "Apeiria thread 139",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "target": {
            "scene_id": SCENE_ID,
            "module": SCENE_MODULE,
            "scene_hash": SCENE_HASH,
            "bundle_id": BUNDLE_ID,
            "source_path": str(SOURCE_DIR / SCENE_MODULE),
            "source_sha256": module_row.get("sha256"),
            "instructions": module_row.get("instructions"),
        },
        "denominators": {
            "scene_instructions": module_row.get("instructions"),
            "native_sites": module_row.get("native_sites"),
            "text_sites": module_row.get("text_sites"),
            "line_count": meta.get("line_count") or corpus.get("line_count"),
            "voice_count": meta.get("voice_count") or len([r for r in ordered if r["kind"] == "voice"]),
            "image_requests": required_counts.get("image", 0),
            "bgm_requests": required_counts.get("bgm", 0),
            "bgm_primary_requests": required_counts.get("bgm", 0),
            "bgm_alternate_requests": request_counts.get("bgm", 0) - required_counts.get("bgm", 0),
            "se_requests": required_counts.get("se", 0),
            "voice_requests": required_counts.get("voice", 0),
            "required_requests": len(required_rows),
            "all_request_rows": len(ordered),
            "total_requests": len(required_rows),
        },
        "text": {
            "text_sites": module_row.get("text_sites"),
            "line_count": meta.get("line_count") or corpus.get("line_count"),
            "text_status": meta.get("text_status"),
            "voice_status": meta.get("voice_status"),
            "text_resource_files": 0,
            "note": "SOB0 text slots are consumed through the existing text map; no dialogue text is copied here.",
        },
        "closure": closure,
        "requests": ordered,
        "events": events,
        "counts": {
            "by_kind": dict(sorted(request_counts.items())),
            "by_kind_required": dict(sorted(required_counts.items())),
            "by_status": dict(sorted(status_counts.items())),
            "by_action": dict(sorted(action_counts.items())),
        },
        "runtime": runtime,
        "limitations": [
            "Static request set is a superset for conditional branches; only resources observed in live-succ-08 are marked observed.",
            "Character and BGM expressions are name/numeric derivations validated against live-succ-08/09 hashes, not a proof of every runtime branch.",
            "No image or audio payload is copied, decoded or hashed here; archive entries are indexed read-only.",
            "Resource presence does not prove s01_02b play, picture, audio or route acceptance.",
        ],
    }

    batch = []
    for row in ordered:
        local = row["local"]
        if local["action"] == "none" or not row.get("required", True):
            continue
        archive = row["archive_resolution"]
        batch.append({
            "order": len(batch) + 1,
            "kind": row["kind"],
            "request_name": row["request_name"],
            "name_hash": row["name_hash"],
            "status": local["status"],
            "action": local["action"],
            "first_use": row["first_use"],
            "sources": [{"module": s.get("module"), "codeoffset": s.get("codeoffset"),
                         "fileoffset": s.get("fileoffset"), "origin": s.get("origin")}
                        for s in row["sources"]][:6],
            "archive": {
                "archive": archive.get("archive"),
                "entry": archive.get("entry"),
                "entry_offset": archive.get("entry_offset"),
                "stored_bytes": archive.get("stored_bytes"),
                "plain_bytes": archive.get("plain_bytes"),
                "entry_flags": archive.get("entry_flags"),
                "path": archive.get("archive_path"),
            },
            "target_relative_path": local.get("target_relative_path"),
            "cached_file": local.get("exact_file") if local["action"] == "add_catalog_only" else None,
            "catalog_line": local.get("catalog_line"),
            "dims": local.get("dims"),
            "dims_line": local.get("dims_line"),
            "catalog_file": local.get("catalog", {}).get("file"),
            "why": ("cached file exists and matches the archive dimensions; only the catalog/dims entries are missing"
                    if local["action"] == "add_catalog_only" else
                    "not present in the D59 candidate at snapshot time; the runtime would otherwise stop at this exact request"),
        })
    batch.sort(key=lambda item: (
        item["first_use"].get("codeoffset") if item["first_use"].get("codeoffset") is not None else 1 << 30,
        item["request_name"]))
    for index, item in enumerate(batch, 1):
        item["order"] = index

    alternates = []
    for row in ordered:
        if row.get("required", True):
            continue
        alternates.append({
            "kind": row["kind"],
            "request_name": row["request_name"],
            "name_hash": row["name_hash"],
            "status": row["local"]["status"],
            "archive": row["archive_resolution"],
            "alternate_of": row["extras"].get("alternate_of"),
            "note": "not required for this scene; listed only because A/B variants both exist",
        })

    plan = {
        "schema": SCHEMA_PLAN,
        "issue": "ISSUE-20261011-02-original-fidelity",
        "thread": "Apeiria thread 139",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "target": {"scene_id": SCENE_ID, "module": SCENE_MODULE, "scene_hash": SCENE_HASH},
        "snapshot": {
            "candidate_root": str(D59_CAND),
            "game_root": str(GAME),
            "catalogs": {
                "ot_resource_assets.tjs": file_fingerprint(GAME / "ot_resource_assets.tjs"),
                "ot_bgm_catalog.tjs": file_fingerprint(GAME / "ot_bgm_catalog.tjs"),
                "ot_se_catalog.tjs": file_fingerprint(GAME / "ot_se_catalog.tjs"),
                "ot_voice_catalog.tjs": file_fingerprint(GAME / "ot_voice_catalog.tjs"),
                "ot_demand_asset_catalog.tjs": file_fingerprint(GAME / "ot_demand_asset_catalog.tjs"),
            },
            "live_note": "D59 candidate is owned by thread 130 and may advance during this read; re-stat before applying.",
        },
        "summary": {
            "total_requests": len(ordered),
            "required_requests": len(required_rows),
            "already_consumable": sum(1 for row in required_rows if row["local"]["action"] == "none"),
            "batch_items": len(batch),
            "by_status": dict(sorted(status_counts.items())),
            "by_action": dict(sorted(action_counts.items())),
        },
        "batch": batch,
        "alternates": alternates,
        "do_not": [
            "Do not patch or overwrite thread 130 source files from this module.",
            "Do not start a cold scene at s01_02b and call it a natural continuation.",
            "Do not treat resource presence as picture/audio/scene acceptance.",
            "Do not extract whole archives or copy the game tree.",
        ],
    }

    unknown = {
        "schema": SCHEMA_UNK,
        "issue": "ISSUE-20261011-02-original-fidelity",
        "thread": "Apeiria thread 139",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "target": {"scene_id": SCENE_ID, "module": SCENE_MODULE},
        "dynamic": [
            {
                "kind": "bgm_variant_selector",
                "requests": ["BGM\\BGM02B.OGG", "BGM\\BGM02A.OGG"],
                "reason": ("BGM helper 128512 selects a variant branch; selector 1 was observed "
                           "as BGM06B in live-succ-08 and BGM01B in live-succ-09 scene2; "
                           "A and B both exist for BGM02, so A remains an alternate."),
                "observable": "H650_BGM_PLAY hash in the real run",
                "primary": "BGM\\BGM02B.OGG",
                "alternate": "BGM\\BGM02A.OGG",
            },
            {
                "kind": "conditional_static",
                "requests": [row["request_name"] for row in ordered
                             if row["kind"] == "image" and "static_chr_name" in row["evidence"]],
                "reason": "Character name pushes are statically referenced but branch execution is not known before a run.",
                "observable": "H228_STAGED hash sequence",
            },
            {
                "kind": "unresolved_operands",
                "count": module_row.get("unknown_operands"),
                "reason": "The frozen IR marks some operands unresolved_dynamic_or_unclassified; they are not treated as resources.",
                "observable": "control trace / VM error log",
            },
        ],
        "archive_missing": [row["request_name"] for row in ordered
                            if row["archive_resolution"].get("status") == "archive_missing"],
        "notes": [
            "No resource name is guessed from a file name; every request name is either a pushed source string, a numeric helper derivation validated against a live hash, or a corpus asset ref.",
            "Unknown items are listed instead of filled with a default image or zero.",
        ],
    }

    return ordered, resource_requests, plan, unknown


H228_SITES = [
    {"offset": 86964}, {"offset": 119548}, {"offset": 124600}, {"offset": 128284},
    {"offset": 145744}, {"offset": 145808}, {"offset": 146348}, {"offset": 146412},
]


def verify(ordered, runtime, module_row, meta, batch, out_paths, source_sha256,
           input_stats=None):
    checks = []

    def check(name, ok, detail=""):
        checks.append({"check": name, "ok": bool(ok), "detail": detail})

    check("scene_module_sha256", source_sha256 == module_row.get("sha256"),
          "source=%s module_index=%s" % (source_sha256, module_row.get("sha256")))
    check("scene_instruction_denominator", module_row.get("instructions") == 3961,
          "instructions=%s" % module_row.get("instructions"))
    check("scene_text_sites", module_row.get("text_sites") == meta.get("text_sites") == 192,
          "text_sites=%s/%s" % (module_row.get("text_sites"), meta.get("text_sites")))
    check("voice_denominator", meta.get("voice_entries") == 50 and
          sum(1 for r in ordered if r["kind"] == "voice") == 50,
          "voice_entries=%s" % meta.get("voice_entries"))

    bad_hash = [r["request_name"] for r in ordered
                if r["kind"] != "voice" and r["name_hash"] != name_hash(r["request_name"])]
    check("request_name_hashes", not bad_hash, "bad=%r" % bad_hash[:5])

    bad_archive = [r["request_name"] for r in ordered
                   if r["archive_resolution"].get("status") == "ambiguous_archive_entry"]
    check("archive_entry_ambiguity", not bad_archive, "ambiguous=%r" % bad_archive[:5])

    missing_archive = [r["request_name"] for r in ordered
                       if r["archive_resolution"].get("status") == "archive_missing"]
    check("archive_entry_coverage", not missing_archive, "missing=%r" % missing_archive[:5])

    bad_local = []
    for row in ordered:
        local = row["local"]
        if local["status"] == "consumable_catalog" and not local["catalog_file"]["exists"]:
            bad_local.append(row["request_name"])
        if local["status"] == "archive_only" and local["exact_file"]["exists"]:
            bad_local.append(row["request_name"])
    check("local_status_consistency", not bad_local, "bad=%r" % bad_local[:5])

    dimension_checked = 0
    dimension_bad = []
    for row in ordered:
        if row["kind"] != "image":
            continue
        local = row["local"]
        archive = row["archive_resolution"]
        if not local.get("exact_file", {}).get("exists"):
            continue
        if archive.get("status") != "archive_entry":
            continue
        try:
            index = archive_for("image", row["request_name"])
            payload = index.media.read(index.lp, archive["entry"])
            elg = elg_dimensions(payload)
            png = png_dimensions(Path(local["exact_path"]))
        except Exception as exc:
            dimension_bad.append("%s:%s" % (row["request_name"], type(exc).__name__))
            continue
        dimension_checked += 1
        if not elg or not png or elg != png:
            dimension_bad.append("%s:%r!=%r" % (row["request_name"], elg, png))
    check("cached_image_dimensions_match_archive", not dimension_bad,
          "checked=%d bad=%r" % (dimension_checked, dimension_bad[:5]))

    hash_ok = all(item["match"] for item in runtime["hash_validation"])
    check("hash_algorithm_validation", hash_ok,
          "%d samples" % len(runtime["hash_validation"]))
    check("previous_terminal_resolved", runtime.get("observed_request_map", {}).get(1294954710) == r"PIC\BG72.ELG",
          runtime.get("observed_request_map", {}).get(1294954710))
    check("bgm_observed_resolved", runtime.get("observed_request_map", {}).get(3611231407) == r"BGM\BGM06B.OGG",
          runtime.get("observed_request_map", {}).get(3611231407))

    corpus_refs = [r for r in ordered if "corpus_asset_ref" in r["evidence"]]
    check("corpus_assets_covered", len(corpus_refs) >= 5, "corpus_refs=%d" % len(corpus_refs))

    batch_bad = [item["request_name"] for item in batch
                 if not item.get("archive", {}).get("entry")]
    check("batch_has_archive_source", not batch_bad, "bad=%r" % batch_bad[:5])

    expected_batch = [row["request_name"] for row in ordered
                      if row.get("required", True) and row["local"]["action"] != "none"]
    check("batch_matches_required_actions",
          sorted(expected_batch) == sorted(item["request_name"] for item in batch),
          "expected=%d actual=%d" % (len(expected_batch), len(batch)))

    text_hits = []
    for path in out_paths:
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        if re.search(r"[\u3040-\u30ff]", text):
            text_hits.append(str(path))
    check("no_japanese_dialogue_text", not text_hits, "files=%r" % text_hits)

    changed = []
    for path_text, (size, mtime) in (input_stats or {}).items():
        path = Path(path_text)
        try:
            stat = path.stat()
        except OSError:
            changed.append(path_text)
            continue
        if (stat.st_size, stat.st_mtime_ns) != (size, mtime):
            changed.append(path_text)
    check("read_only_inputs_unchanged", not changed, "changed=%r" % changed[:5])

    payload_suffixes = {".png", ".ogg", ".wav", ".elg", ".jpg", ".jpeg", ".bmp",
                        ".mpg", ".avi", ".mp4", ".lpk", ".sob"}
    payload_files = [str(path) for path in H.rglob("*")
                     if path.is_file() and path.suffix.lower() in payload_suffixes]
    check("no_payload_files_in_module", not payload_files,
          "payloads=%r" % payload_files[:5])

    passed = all(item["ok"] for item in checks)
    return {
        "schema": SCHEMA_VER,
        "issue": "ISSUE-20261011-02-original-fidelity",
        "thread": "Apeiria thread 139",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "passed": passed,
        "checks": checks,
        "summary": {
            "checks": len(checks),
            "passed": sum(1 for item in checks if item["ok"]),
            "failed": sum(1 for item in checks if not item["ok"]),
        },
    }


def finalize():
    artifacts = []
    for path in sorted(H.rglob("*")):
        if not path.is_file():
            continue
        if path.name in ("freeze.json",):
            continue
        artifacts.append({
            "path": str(path),
            "relative": str(path.relative_to(H)).replace("\\", "/"),
            "bytes": path.stat().st_size,
            "sha256": sha256_file(path),
        })
    inputs = []
    for path in (SOURCE_DIR / SCENE_MODULE, MAPS / "source_map.jsonl",
                 MAPS / "module_index.json", IR / "procedures.json",
                 CORPUS, D59_DATA / "manifest.json",
                 D59_DATA / "modules" / SCENE / "ot_text_voice_map.tjs",
                 GAME / "ot_resource_assets.tjs", GAME / "ot_bgm_catalog.tjs",
                 GAME / "ot_se_catalog.tjs", GAME / "ot_voice_catalog.tjs",
                 LIVE08_RECEIPT, LIVE08_SUMMARY):
        if path.is_file():
            inputs.append({"path": str(path), "bytes": path.stat().st_size,
                           "sha256": sha256_file(path)})
    for name in ("PIC.LPK", "CHR.LPK", "SE.LPK", "BGM.LPK", "VOICE.LPK"):
        path = OT / name
        if path.is_file():
            inputs.append({"path": str(path), "bytes": path.stat().st_size,
                           "sha256": None,
                           "note": "archive index read only; full-archive hash intentionally not recomputed"})
    freeze = {
        "schema": SCHEMA_FREEZE,
        "issue": "ISSUE-20261011-02-original-fidelity",
        "thread": "Apeiria thread 139",
        "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "module_root": str(H),
        "artifacts": artifacts,
        "engineering_record": None,
        "inputs_read_only": inputs,
        "not_modified": [
            str(OT), str(D59_CAND), str(H130), str(G), str(ROOT / "Galgame.md"),
            str(CORPUS), str(SOURCE_DIR),
        ],
        "git": "No branch switch, stage, commit or merge was performed by thread 139.",
        "note": "freeze.json is self-excluded from its own artifacts list.",
    }
    record_path = (ROOT / "工程记录"
                   / "2026-11-03_对于OT完整场景资源请求前瞻与缓存消费139的修改.md")
    if record_path.is_file():
        freeze["engineering_record"] = {
            "path": str(record_path),
            "bytes": record_path.stat().st_size,
            "sha256": sha256_file(record_path),
        }
    write_json(H / "freeze.json", freeze)

    plan_path = H / "cache_consumption_plan.json"
    if plan_path.is_file():
        plan_now = read_json(plan_path)
        catalog_path = GAME / "ot_resource_assets.tjs"
        catalog_text = catalog_path.read_text(encoding="utf-8", errors="replace") if catalog_path.is_file() else ""
        recheck_items = []
        for item in plan_now.get("batch", []):
            digest = item.get("name_hash")
            target = GAME / (item.get("target_relative_path") or "")
            recheck_items.append({
                "request_name": item.get("request_name"),
                "name_hash": digest,
                "catalog_present": ('OTK10AssetCatalog["%d"]' % digest) in catalog_text,
                "dims_present": ('OTK10AssetDims["%d"]' % digest) in catalog_text,
                "file_exists": target.is_file(),
                "file_bytes": target.stat().st_size if target.is_file() else None,
            })
        plan_now["post_snapshot_recheck"] = {
            "checked_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "catalog_sha256": sha256_file(catalog_path) if catalog_path.is_file() else None,
            "catalog_bytes": catalog_path.stat().st_size if catalog_path.is_file() else None,
            "items": recheck_items,
            "all_present": all(row["catalog_present"] and row["dims_present"] and row["file_exists"]
                               for row in recheck_items) if recheck_items else None,
            "note": ("Snapshot batch is already consumed if all_present is true; "
                     "the snapshot batch remains the historical evidence of what was missing."),
        }
        write_json(plan_path, plan_now)

    req = read_json(H / "resource_requests.json") if (H / "resource_requests.json").is_file() else {}
    plan = read_json(H / "cache_consumption_plan.json") if (H / "cache_consumption_plan.json").is_file() else {}
    unk = read_json(H / "unknown_requests.json") if (H / "unknown_requests.json").is_file() else {}
    ver = read_json(H / "verification.json") if (H / "verification.json").is_file() else {}
    receipt = {
        "schema": SCHEMA_RECEIPT,
        "issue": "ISSUE-20261011-02-original-fidelity",
        "thread": "Apeiria thread 139",
        "role": "apeiria-thread-deepseek / opencode-go/deepseek-v4.1-flash/max",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "target": req.get("target"),
        "denominators": req.get("denominators"),
        "counts": req.get("counts"),
        "plan": plan.get("summary"),
        "post_snapshot_recheck": plan.get("post_snapshot_recheck"),
        "verification": {
            "passed": ver.get("passed"),
            "summary": ver.get("summary"),
            "path": str(H / "verification.json"),
        },
        "unknown": {
            "path": str(H / "unknown_requests.json"),
            "dynamic_kinds": [item.get("kind") for item in unk.get("dynamic", [])],
        },
        "artifacts": {
            "resource_requests": str(H / "resource_requests.json"),
            "cache_consumption_plan": str(H / "cache_consumption_plan.json"),
            "unknown_requests": str(H / "unknown_requests.json"),
            "control_state_reuse": str(H / "control_state_reuse.md"),
            "handoff_to_130": str(H / "handoff-to-130.md"),
            "verification": str(H / "verification.json"),
            "evidence_dir": str(H_EVIDENCE),
            "freeze": str(H / "freeze.json"),
            "index_delta": str(H / "index_delta.json"),
        },
        "limits": [
            "Static superset for branches; only live-succ-08 hashes are observed for this scene.",
            "No play, picture, audio or route acceptance was performed by this module.",
            "Thread 130 remains the only writer of its source and candidate.",
        ],
    }
    write_json(H / "receipt.json", receipt)

    delta = {
        "schema": SCHEMA_DELTA,
        "issue": "ISSUE-20261011-02-original-fidelity",
        "owner": "Apeiria thread 118 (index sole writer)",
        "target": str(ROOT / "Galgame.md"),
        "game_match": "我们没有翅膀（俺たちに翼はない / 2008-12-25 PC 初版 ＋ 第三方简中汉化）",
        "operation": "update existing OT row only; do not add a row",
        "status_append": (
            "2026-11-03 H139：s01_02b（hash 1757736023）资源前瞻完成；"
            "静态直接闭包 3961 指令/192 text sites/50 voices；"
            "快照时 6 项图像 catalog/dims 缺项已给归档来源与一次性消费清单"
            "（BG39/BG39A/BG40D/BG41/ASU02/CIN074），复测已由 130 补齐；"
            "bg72 1294954710 与 bgm06b 3611231407 已按真实 hash 定位；"
            "未运行、未改 130、无画音/整场验收。"
        ),
        "related_record_append": "2026-11-03_对于OT完整场景资源请求前瞻与缓存消费139的修改.md",
        "not_applied_by_139": True,
        "note": "Galgame.md was read-only for this module; thread 118 applies this delta.",
    }
    write_json(H / "index_delta.json", delta)

    # Refresh the artifact hashes after receipt/index_delta are written so the
    # frozen manifest is not one pass stale for those two generated files.
    refreshed = []
    for path in sorted(H.rglob("*")):
        if not path.is_file() or path.name == "freeze.json":
            continue
        refreshed.append({
            "path": str(path),
            "relative": str(path.relative_to(H)).replace("\\", "/"),
            "bytes": path.stat().st_size,
            "sha256": sha256_file(path),
        })
    freeze["artifacts"] = refreshed
    write_json(H / "freeze.json", freeze)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--finalize", action="store_true",
                        help="write receipt/freeze/index_delta after the markdown files exist")
    args = parser.parse_args(argv)

    if args.finalize:
        finalize()
        print(json.dumps({"finalized": True, "root": str(H)}, ensure_ascii=False))
        return 0

    started = time.time()
    scene_path, data, container, items = load_source_ir()
    header = container["header"]
    module_index = load_module_index()
    module_row = module_index["modules"][SCENE_MODULE]
    procedures = load_procedures()
    scene_rows = collect_scene_rows()
    func_rows = collect_func_rows()
    func_rows.sort(key=lambda row: row["co"])

    text_path = D59_DATA / "modules" / SCENE / "ot_text_voice_map.tjs"
    input_paths = [scene_path, MAPS / "source_map.jsonl", MAPS / "module_index.json",
                   IR / "procedures.json", CORPUS, text_path,
                   LIVE08_RECEIPT, LIVE08_SUMMARY]
    input_stats = {str(path): (path.stat().st_size, path.stat().st_mtime_ns)
                   for path in input_paths if path.is_file()}
    text = text_path.read_text(encoding="utf-8", errors="replace")
    meta = parse_meta(text)
    voice_rows = parse_voice_map(text)
    corpus = load_corpus_scene()

    requests = Requests()
    static_paths, events = scan_scene(items, data, header, requests, scene_rows)
    add_static_paths(requests, static_paths)
    add_corpus_requests(requests, corpus, voice_rows)
    add_voice_map(requests, voice_rows)

    maps = build_local_maps()
    runtime = build_runtime_crosscheck(requests)
    mark_observed(requests, runtime)

    ordered, resource_requests, plan, unknown = build_outputs(
        requests, runtime, meta, module_row, procedures, len(items), func_rows,
        maps, corpus, events, scene_rows)

    write_json(H / "resource_requests.json", resource_requests)
    write_json(H / "cache_consumption_plan.json", plan)
    write_json(H / "unknown_requests.json", unknown)

    input_hashes = {
        "scene_source": {"path": str(scene_path), "bytes": len(data),
                         "sha256": sha256_bytes(data)},
        "source_map": {"path": str(MAPS / "source_map.jsonl"),
                       "bytes": (MAPS / "source_map.jsonl").stat().st_size},
        "module_index": {"path": str(MAPS / "module_index.json"),
                         "bytes": (MAPS / "module_index.json").stat().st_size},
        "procedures": {"path": str(IR / "procedures.json"),
                       "bytes": (IR / "procedures.json").stat().st_size},
        "voice_map": {"path": str(text_path), "bytes": text_path.stat().st_size,
                      "sha256": sha256_file(text_path)},
        "corpus": {"path": str(CORPUS), "bytes": CORPUS.stat().st_size,
                   "sha256": sha256_file(CORPUS)},
        "catalogs": {
            name: file_fingerprint(GAME / name)
            for name in ("ot_resource_assets.tjs", "ot_bgm_catalog.tjs",
                         "ot_se_catalog.tjs", "ot_voice_catalog.tjs",
                         "ot_demand_asset_catalog.tjs")
        },
    }
    write_json(H_EVIDENCE / "input_hashes.json", input_hashes)
    write_json(H_EVIDENCE / "observed_crosscheck.json", runtime)

    lines = ["kind\tname\thash\tstatus\taction\tfirst_co\tarchive\tentry\tentry_offset\tstored_bytes\tplain_bytes\tlocal_rel"]
    for row in ordered:
        archive = row["archive_resolution"]
        local = row["local"]
        lines.append("\t".join(str(x) for x in (
            row["kind"], row["request_name"], row["name_hash"] if row["name_hash"] is not None else "",
            local["status"], local["action"], row["first_use"]["codeoffset"],
            archive.get("archive") or "", archive.get("entry") or "",
            archive.get("entry_offset") if archive.get("entry_offset") is not None else "",
            archive.get("stored_bytes") if archive.get("stored_bytes") is not None else "",
            archive.get("plain_bytes") if archive.get("plain_bytes") is not None else "",
            local.get("target_relative_path") or "",
        )))
    (H_EVIDENCE / "request_table.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")

    verification = verify(ordered, runtime, module_row, meta, plan["batch"], [
        H / "resource_requests.json", H / "cache_consumption_plan.json",
        H / "unknown_requests.json", H_EVIDENCE / "input_hashes.json",
        H_EVIDENCE / "observed_crosscheck.json", H_EVIDENCE / "request_table.tsv",
    ], sha256_bytes(data), input_stats)
    write_json(H / "verification.json", verification)

    summary = {
        "elapsed_seconds": round(time.time() - started, 3),
        "scene": SCENE_MODULE,
        "scene_hash": SCENE_HASH,
        "instructions": module_row["instructions"],
        "text_sites": module_row["text_sites"],
        "voices": len(voice_rows),
        "requests": len(ordered),
        "counts": resource_requests["counts"],
        "batch_items": len(plan["batch"]),
        "verification_passed": verification["passed"],
        "verification_summary": verification["summary"],
    }
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
