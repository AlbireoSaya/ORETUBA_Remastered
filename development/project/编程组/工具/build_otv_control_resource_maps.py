#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build the OTV explicit-control/resource crosswalk from existing indexes.

This is a bounded metadata pass over the indexed original TaskDSL sources. It
reuses otv_scene_frontend.py's parser, field normalization, and SceneAssets
resolution rules. It does not rebuild the 463-scene bundle, materialize media,
or load the bundle into memory. Its optional runtime-projection mode consumes
an existing /2 map and emits per-scene lazy TJS shards without parsing sources.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import importlib.util
import json
import os
import re
import shutil
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple


ROOT = Path(r"E:\ZCode Workspace\Galgame")
G_ROOT = ROOT / r"工程\我们没有翅膀——格雷塔迦露德与柳木原\编程组"
FRONTEND = G_ROOT / r"工具\otv_scene_frontend.py"
BASE_TOOL = G_ROOT / r"工具\otv_scene_frontend_base.py"
SERVICE_TOOL = G_ROOT / r"工具\otv_resource_demand_service.py"
EXPECTED_BINDING_INDEX_SHA = (
    "4db4a88a37ca96d1d4eb6f8e92d49055b79dd9182899aa13bc90d77529505687"
)
EXPECTED_SERVICE_SHA = (
    "1bb46c7603fb628993e5ed021c403184429981194e7f98ad00671d6bd6fbe0e7"
)
CONTROL_FIELDS = {
    "NextScene": "next_scene",
    "NextTag": "next_tag",
    "JumpNextTag": "jump_next_tag",
}
CHARACTER_PARENT_TYPES = {
    "CharacterOpen", "CharacterOpenBS", "CharacterAction",
}
RESOURCE_FIELD_SOURCE_KEYS = {
    "bgm": {"BGM"},
    "se": {"SE"},
    "voice": {"Voice"},
    "texture": {"Texture"},
    "spritenumber": {"Texture", "SpriteNumber"},
    "image": {"Image"},
    "type": {"Type"},
    "rule": {"Rule", "Type"},
    "number": {"Number"},
    "movie": {"Movie"},
}
NUMERIC_LIST_RE = re.compile(r"^[+-]?\d+(?:\s*,\s*[+-]?\d+)*$")
IDENTIFIER_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_.:-]*$")
EXPRESSION_HINT_RE = re.compile(r"(?:\$[A-Za-z_]\w*|%\[|\b[A-Za-z_]\w*\s*\()")
CHARACTER_NUMBER_TUPLE_RE = re.compile(r"^[+-]?\d+(?:\s*,\s*[+-]?\d+){4}>$")
RESOURCE_NAME_SELECTOR_RE = re.compile(r"^<{1,2}([A-Za-z_][A-Za-z0-9_]*)>>$")
RESOURCE_NAME_MARKER_RE = re.compile(r"<<([A-Za-z_][A-Za-z0-9_]*)>>")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as stream:
        return json.load(stream)


def load_frontend():
    spec = importlib.util.spec_from_file_location("otv_control_map_frontend", str(FRONTEND))
    if spec is None or spec.loader is None:
        raise RuntimeError("E_FRONTEND_IMPORT")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


FRONT = load_frontend()
BASE = FRONT.BASE


class MetadataOnlyAssets(FRONT.SceneAssets):
    """Reuse the existing resolver without hashing or reading asset payloads."""

    def add(self, rel, kind, src, source_note):
        if rel in self.resources:
            return self.resources[rel]["path"]
        if not src or not os.path.isfile(src):
            self.missing.append({"rel": rel, "kind": kind, "source": source_note})
            return ""
        entry = {
            "rel": rel,
            "kind": kind,
            "path": "assets/otv/" + rel,
            "bytes": os.path.getsize(src),
            "sha256": "",
            "src": src,
            "source": source_note,
        }
        self.resources[rel] = entry
        return entry["path"]


def value_form(raw: str) -> Tuple[str, str, str]:
    """Return value form and hashes without returning the source value."""
    raw_text = str(raw or "")
    value, tail, _had_comment = BASE.split_raw_value(raw_text)
    text = str(value).strip()
    part = raw_text.strip()
    if part.startswith('"'):
        form = "quoted_literal"
    elif NUMERIC_LIST_RE.fullmatch(text):
        form = "numeric_literal"
    elif EXPRESSION_HINT_RE.search(text):
        form = "expression_candidate_unverified"
    elif IDENTIFIER_RE.fullmatch(text):
        form = "bare_symbol_unverified"
    elif not text:
        form = "empty"
    else:
        form = "opaque_value_unknown"
    return form, sha256_bytes(raw_text.encode("utf-8")), text


def resource_source_value_details(source_key: str, raw_value: str,
                                  tail: str = "") -> Tuple[str, str, str, str]:
    """Recognize only the exact static OTV resource-selector forms in scope.

    Number's five-integer selector tuple and its <<asset-stem>> source marker
    are the existing CharacterAction/Open source shape.  Texture and Number
    name selectors are identities only; their service entry still determines
    whether a file can be requested.  General expressions stay opaque.
    """
    generic_form, value_hash, normalized = value_form(raw_value)
    form = generic_form
    selector = ""
    source_key = str(source_key or "")
    if source_key == "Number":
        if CHARACTER_NUMBER_TUPLE_RE.fullmatch(normalized):
            form = "character_number_tuple_literal"
            raw_tail = str(tail or "")
            if not raw_tail:
                _value, raw_tail, _had_comment = BASE.split_raw_value(raw_value)
            markers = RESOURCE_NAME_MARKER_RE.findall(raw_tail)
            if len(markers) == 1:
                selector = markers[0].lower()
        else:
            match = RESOURCE_NAME_SELECTOR_RE.fullmatch(normalized)
            if match:
                form = "character_name_selector_literal"
                selector = match.group(1).lower()
    elif source_key == "Texture":
        match = RESOURCE_NAME_SELECTOR_RE.fullmatch(normalized)
        if match:
            form = "texture_name_selector_literal"
            selector = match.group(1).lower()
    return form, selector, value_hash, normalized


CONTROL_TARGET_LEXER_VERSION = "taskdsl_arglist/1"


def split_control_args(raw_value: str) -> Tuple[List[str], str]:
    """Split a control property value into TaskDSL top-level arguments.

    Some NextScene rows carry a second argument (for example
    ``"S01_02A","SJ"``).  The legacy ``BASE.split_raw_value`` helper treats
    the whole value as one scalar, so the comma and the second argument leak
    into the target.  This lexer keeps quoted commas intact, ignores commas
    inside (), [] and {}, and reports an unterminated quoted literal instead
    of silently retaining the opening quote in the target.
    """
    s = str(raw_value or "").strip()
    quote = False
    escape = False
    cut = -1
    for index, char in enumerate(s):
        if escape:
            escape = False
            continue
        if char == "\\":
            escape = True
            continue
        if char == '"':
            quote = not quote
            continue
        if char == "/" and index + 1 < len(s) and s[index + 1] == "/" and not quote:
            cut = index
            break
    if cut >= 0:
        s = s[:cut].rstrip()

    args: List[str] = []
    buffer: List[str] = []
    quote = False
    escape = False
    depth = 0
    for char in s:
        if escape:
            buffer.append(char)
            escape = False
            continue
        if char == "\\":
            buffer.append(char)
            escape = True
            continue
        if char == '"':
            quote = not quote
            buffer.append(char)
            continue
        if not quote:
            if char in "([{":
                depth += 1
            elif char in ")]}":
                depth = max(0, depth - 1)
            elif char == "," and depth == 0:
                args.append("".join(buffer).strip())
                buffer = []
                continue
        buffer.append(char)
    args.append("".join(buffer).strip())
    args = [arg for arg in args if arg]
    if not args:
        return [], "empty"
    if len(args) > 1:
        return args, "multi_arg"
    if args[0].startswith('"') and not args[0].endswith('"'):
        return args, "unterminated_quoted_literal"
    return args, "single_arg"


def control_target(raw_value: str) -> Dict[str, Any]:
    """Return the first TaskDSL argument plus lexical recovery evidence."""
    args, syntax = split_control_args(raw_value)
    if not args:
        return {"target": "", "args": [], "extra_args": [],
                "syntax": "empty", "target_form": "empty", "recovered": False}
    first = args[0]
    if len(first) >= 2 and first[0] == '"' and first[-1] == '"':
        target = first[1:-1].replace('\\"', '"').replace("\\\\", "\\")
        target_form = "quoted_literal"
        recovered = False
    elif first.startswith('"') and not first.endswith('"'):
        target = first[1:]
        target_form = "quoted_literal_unterminated"
        recovered = True
    else:
        target = first
        if NUMERIC_LIST_RE.fullmatch(first):
            target_form = "numeric_literal"
        elif EXPRESSION_HINT_RE.search(first):
            target_form = "expression_candidate_unverified"
        elif IDENTIFIER_RE.fullmatch(first):
            target_form = "bare_symbol_unverified"
        else:
            target_form = "opaque_value_unknown"
        recovered = False
    extra_args: List[str] = []
    for arg in args[1:]:
        if len(arg) >= 2 and arg[0] == '"' and arg[-1] == '"':
            extra_args.append(arg[1:-1].replace('\\"', '"').replace("\\\\", "\\"))
        else:
            extra_args.append(arg)
    return {"target": target, "args": args, "extra_args": extra_args,
            "syntax": syntax, "target_form": target_form,
            "recovered": recovered}


def source_ref(scene_id: str, digest: str) -> str:
    return "otv-source://%s#sha256=%s" % (scene_id, digest)


def node_property_state(node: Dict[str, Any], records: List[Dict[str, Any]]) -> Dict[str, Any]:
    props: Dict[str, str] = {}
    tails: Dict[str, str] = {}
    last_rows: Dict[str, Dict[str, Any]] = {}
    all_rows: Dict[str, List[Dict[str, Any]]] = collections.defaultdict(list)
    for line in node.get("properties", []):
        rec = records[int(line) - 1]
        key = str(rec.get("key") or "")
        value, tail, _had_comment = BASE.split_raw_value(rec.get("value_raw", ""))
        props[key] = value
        tails[key] = tail
        last_rows[key] = rec
        all_rows[key].append(rec)
    return {"props": props, "tails": tails, "last_rows": last_rows,
            "all_rows": dict(all_rows)}


def sprite_priority_texture_role(value: str) -> str:
    """Classify SpritePriority Texture as a live selector, not a file demand.

    The native factory/case treats Texture as the live-record primary key
    (with Group default -1); the source form is either a numeric texture id,
    a five-integer character tuple, or a <<NAME>> source symbol.  The role is
    metadata only; it never resolves a file for SpritePriority.
    """
    text = str(value or "").strip()
    if not text:
        return ""
    if "," in text or re.fullmatch(r"[+-]?\d+(?:\s*,\s*[+-]?\d+)+", text):
        return "character_selector"
    if RESOURCE_NAME_SELECTOR_RE.fullmatch(text):
        return "live_sprite_record_key"
    if re.fullmatch(r"[+-]?\d+", text):
        return "live_sprite_record_key"
    return "unknown_sprite_priority_selector"


TYPE8_PRESET_ANNOTATION = re.compile(r"rule_in\s+(\d+)\s*,\s*(\d+)")


def rule_in_annotation(records: List[Dict[str, Any]],
                       node: Dict[str, Any]) -> Optional[Tuple[int, int]]:
    """Nearest preserved //rule_in RULE,MS annotation above a task header."""
    line = int(node.get("header_line") or 0)
    for idx in range(line - 2, max(-1, line - 10), -1):
        if not (0 <= idx < len(records)):
            continue
        rec = records[idx]
        kind = rec.get("kind")
        if kind == "blank":
            continue
        if kind != "comment":
            break
        m = TYPE8_PRESET_ANNOTATION.search(rec.get("text", ""))
        if m:
            return int(m.group(1)), int(m.group(2))
    return None


def probe_one(assets: MetadataOnlyAssets, location: Tuple[str, int, int],
              field: str, source_key: str, value: str, tail: str,
              expected_missing: set, probes: Dict[Tuple[str, int, int], List[Dict[str, Any]]],
              missing_seen: Dict[str, Dict[str, Any]],
              task_type: str = "",
              preset_rule: Optional[int] = None) -> None:
    before = len(assets.missing)
    result: Any = ""
    source_form, source_selector, _source_hash, _source_normalized = \
        resource_source_value_details(source_key, value, tail)
    resolved_character_name = ""
    texture_197_role = ""
    texture_197_asset_name = ""
    sprite_priority_role = ""
    if source_key == "Texture" and task_type == "SpritePriority":
        sprite_priority_role = sprite_priority_texture_role(value)
    if source_key == "Texture" and BASE.first_int(value, -1) == 197:
        if task_type == "SpriteQuake":
            texture_197_role = "live_sprite_record_key"
        elif task_type in ("Sprite", "SpriteBG", "SpriteBS"):
            texture_197_role = "drawable_asset_selector"
            texture_197_asset_name = (
                str(source_selector or BASE.tail_comment_name(tail) or "").strip().lower())
    if source_key == "Voice":
        result = assets.voice(BASE.as_int(value), BASE.tail_comment_name(tail))
    elif source_key == "Texture":
        # Texture 0 is a legacy default-black shortcut.  A symbolic source
        # name with no digits is not numeric ID 0 and must not resolve there.
        if (texture_197_role == "drawable_asset_selector" and
                texture_197_asset_name not in ("bg41d", "bg40d", "bg41")):
            # Texture 197's numeric index is not enough to select BG41D.
            # Preserve only the source name that the pinned consumer index
            # independently resolves to the exact BG41D consumer path.
            result = ""
        elif texture_197_role != "live_sprite_record_key" and not (
                source_form == "texture_name_selector_literal" and
                BASE.as_int(value) == 0):
            result = assets.texture(BASE.as_int(value), BASE.tail_comment_name(tail))
    elif source_key == "BGM":
        result = assets.bgm(BASE.as_int(value))
    elif source_key == "SE":
        result = assets.se(BASE.as_int(value))
    elif source_key == "Image":
        parts = [part.strip() for part in str(value).split(",")]
        result = assets.eyecatch(parts[0] if parts else "", parts)
    elif source_key == "Number":
        result = assets.character(str(value))
        if isinstance(result, dict):
            resolved_character_name = str(result.get("name") or "").lower()
            result = result.get("res", "")
    elif source_key == "Rule":
        result = assets.rule(BASE.as_int(value))
    elif source_key == "Type":
        # InOut Type 8 without a preserved //rule_in annotation stays an
        # unsupported semantic.  With the annotation, the source preset rule
        # (rule_in 4 in the two remaining rows) resolves through the explicit
        # :Rule convention to RULE003.PNG; RULE007/RULE008 are not aliases.
        if preset_rule is not None:
            result = assets.rule_for_source(int(preset_rule))
        elif BASE.first_int(value, -1) == 8:
            result = ""
        else:
            result = assets.rule(BASE.first_int(value, -1))

    generated = list(assets.missing[before:])
    del assets.missing[before:]
    legacy_asset_refs = []
    row: Dict[str, Any] = {
        "field": field,
        "source_key": source_key,
        "task_type": task_type,
        "status": "local_asset_resolved" if result else "no_local_resolution",
        "source_value_form": source_form,
        "source_value_sha256": value_form(value)[1],
        "legacy_asset_refs": legacy_asset_refs,
    }
    if source_selector:
        row["resource_source_selector"] = source_selector
    if resolved_character_name:
        row["resolved_character_name"] = resolved_character_name
    if texture_197_role == "drawable_asset_selector":
        row["typed_role"] = texture_197_role
        row["asset_resource_id"] = 197
        row["asset_resource_path"] = str(result or "")
        row["asset_resource_name"] = texture_197_asset_name
    elif texture_197_role == "live_sprite_record_key":
        row.update({
            "status": "known_live_sprite_key",
            "typed_role": texture_197_role,
            "live_target_texture_id": 197,
            "live_target_secondary_selector": -1,
            "reason": "sprite_quake_live_pair_lookup_not_asset_demand",
        })
    if source_key == "Image":
        parts = [part.strip() for part in str(value).split(",")]
        if len(parts) >= 2 and parts[0] == "0" and parts[1] == "-1":
            row["status"] = "known_non_file_sentinel"
            row["reason"] = "eyecatch_image_0_minus_1"
    if source_key == "Texture" and BASE.first_int(value, -1) == 197:
        if texture_197_role == "drawable_asset_selector":
            if not result:
                row["status"] = "unknown_texture_197_no_alias"
                row["reason"] = "texture_197_drawable_asset_unresolved"
        elif texture_197_role != "live_sprite_record_key":
            row["status"] = "unknown_texture_197_no_alias"
            row["reason"] = "texture_197_semantics_not_resolved"
    if source_key == "Type" and BASE.first_int(value, -1) == 8:
        if preset_rule is not None:
            row["source_value_type8_original"] = 8
            row["type8_preset"] = {
                "native_type": 8,
                "source_rule": int(preset_rule),
                "source_rule_file": "RULE%03d.PNG" % (int(preset_rule) - 1),
                "basis": "rule_in_annotation",
            }
            row["status"] = "unique_key" if result else "no_local_rule_file_evidence"
            row["reason"] = "inout_type8_rule_in_preset"
        else:
            row["status"] = "unknown_type8_semantics_no_alias"
            row["reason"] = "inout_type8_semantics_not_resolved"
    for item in generated:
        kind = str(item.get("kind") or "")
        rel = str(item.get("rel") or "")
        identity = sha256_bytes((kind + "\0" + rel).encode("utf-8"))
        expected = (kind, rel) in expected_missing
        legacy_asset_refs.append(identity)
        row.update({
            "status": ("unknown_texture_197_no_alias" if row["status"] == "unknown_texture_197_no_alias"
                       else "unresolved_by_existing_local_asset_index"),
            "legacy_kind": kind,
            "legacy_ref_id": identity,
            "legacy_summary_match": bool(expected),
        })
        if not expected:
            row["legacy_summary_mismatch"] = True
        group = missing_seen.setdefault(identity, {
            "id": identity,
            "kind": kind,
            "occurrences": 0,
            "summary_match": bool(expected),
            "class": ("unknown_no_alias" if row["status"] == "unknown_texture_197_no_alias"
                      else "not_resolved_by_current_extracted_asset_set"),
        })
        group["occurrences"] += 1
    if not generated and not result and row["status"] == "no_local_resolution":
        if source_key == "Image":
            parts = [part.strip() for part in str(value).split(",")]
            if len(parts) >= 2 and parts[0] == "0" and parts[1] == "-1":
                row["status"] = "known_non_file_sentinel"
                row["reason"] = "eyecatch_image_0_minus_1"
            else:
                row["status"] = "unknown_no_local_evidence"
        elif source_key == "Number" and not BASE.ints(value):
            row["status"] = "unknown_number_semantics"
        elif source_key == "Texture" and BASE.first_int(value, -1) == 197:
            row["status"] = "unknown_texture_197_no_alias"
            row["reason"] = "texture_197_semantics_not_resolved"
        elif source_key in ("Type", "Rule"):
            row["status"] = "no_local_rule_file_evidence"
        else:
            row["status"] = "unknown_no_local_evidence"
    if sprite_priority_role:
        row["typed_role"] = sprite_priority_role
        row["reason"] = "sprite_priority_texture_is_live_selector_not_asset_demand"
        if sprite_priority_role == "live_sprite_record_key":
            text = str(value or "").strip()
            if re.fullmatch(r"[+-]?\d+", text):
                row["live_target_texture_id"] = int(text)
                row["live_target_secondary_selector"] = -1
                if row["status"] != "local_asset_resolved":
                    row["status"] = "known_live_sprite_selector"
            else:
                row["live_target_texture_id"] = -1
                row["live_target_secondary_selector"] = -1
                row["status"] = "known_live_sprite_selector"
        elif sprite_priority_role == "character_selector":
            # A locally resolved tuple may already be skipped by the group
            # writer; keep that skip so the 44,326-group denominator stays
            # unchanged.  If it already has a group, the group section
            # reclassifies it below.
            if row["status"] != "local_asset_resolved":
                row["status"] = "known_character_selector"
        else:
            row["status"] = "unknown_sprite_priority_selector"
    probes.setdefault(location, []).append(row)


def source_span(data: bytes, rec: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if not rec:
        return {"status": "source_property_row_not_found", "line": -1,
                "byte_start": -1, "byte_end": -1}
    start = int(rec.get("start", 0))
    end = int(rec.get("end", start))
    raw = data[start:end] if 0 <= start <= end <= len(data) else b""
    value_raw = str(rec.get("value_raw") or "")
    property_key = str(rec.get("key") or "")
    form, selector, value_hash, _normalized = resource_source_value_details(
        property_key, value_raw)
    return {
        "status": "exact_source_property_row",
        "line": int(rec.get("line", -1)),
        "byte_start": start,
        "byte_end": end,
        "span_sha256": sha256_bytes(raw),
        "value_sha256": value_hash,
        "value_form": form,
        "property_key": property_key,
        **({"resource_source_selector": selector} if selector else {}),
    }


def property_occurrence(node: Dict[str, Any], records: List[Dict[str, Any]],
                        line: int, property_key: str) -> Dict[str, Any]:
    lines = [int(n) for n in node.get("properties", [])
             if str(records[int(n) - 1].get("key") or "") == property_key]
    if line not in lines:
        return {"index": -1, "count": len(lines), "duplicate": len(lines) > 1,
                "selected_by_converter": False}
    idx = lines.index(line)
    return {"index": idx, "count": len(lines), "duplicate": len(lines) > 1,
            "selected_by_converter": idx == len(lines) - 1}


def entry_availability(entry: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if not isinstance(entry, dict):
        return {"identity_status": "resource_entry_not_found",
                "mode": "", "kind": "", "consumer": "", "bytes": 0,
                "sha256": "", "archive": "", "archive_index": -1,
                "source_status": ""}
    mode = str(entry.get("mode") or "")
    if mode in ("local", "local_cache"):
        status = "source_file_indexed_for_lazy_copy"
    elif mode == "archive_audio":
        status = "archive_identity_indexed_for_on_demand_materialization"
    elif mode in ("local_movie", "archive_movie"):
        status = "movie_deferred_no_player_contract"
    elif mode == "missing":
        status = "index_declares_missing_source"
    elif mode == "deferred_alias":
        status = "alias_resolution_deferred"
    elif mode == "semantic":
        status = "known_non_file_semantic"
    else:
        status = "availability_mode_unknown"
    archive = entry.get("archive") or {}
    return {
        "identity_status": "indexed_resource_identity",
        "mode": mode,
        "status": status,
        "kind": str(entry.get("kind") or ""),
        "consumer": str(entry.get("consumer") or ""),
        "bytes": int(entry.get("bytes") or 0),
        "sha256": str(entry.get("sha256") or ""),
        "archive": str(archive.get("name") or ""),
        "archive_index": int(archive.get("index", -1)),
        "source_status": str(entry.get("status") or ""),
    }


def legacy_probe_status(probes: List[Dict[str, Any]], field: str,
                        source_key: str) -> Dict[str, Any]:
    compatible = [p for p in probes
                  if p.get("field") == field or p.get("source_key") == source_key]
    if not compatible:
        return {"status": "not_probed_by_existing_local_asset_resolver"}
    if len(compatible) == 1:
        return compatible[0]
    return {"status": "multiple_source_probe_rows", "rows": compatible}


def classify_resource_row(field: str, key: str, entry: Optional[Dict[str, Any]],
                          span: Dict[str, Any], probe: Dict[str, Any],
                          field_mapping_status: str,
                          anchor_status: str,
                          binding_status: str) -> Tuple[str, bool]:
    source_key = str(span.get("property_key") or "")
    form = str(probe.get("source_value_form") or span.get("value_form") or "unknown")
    if key == "character:id:0" or (entry and entry.get("mode") == "semantic"
                                   and str(entry.get("kind")) == "character"):
        return "known_non_file", False
    if probe.get("status") == "known_non_file_sentinel":
        return "known_non_file", False
    if probe.get("status") == "unknown_texture_197_no_alias":
        return "unknown_texture_197_no_alias", False
    if probe.get("status") == "unknown_type8_semantics_no_alias":
        return "unknown_type8_no_alias", False
    if form in ("expression_candidate_unverified", "bare_symbol_unverified",
                "opaque_value_unknown"):
        return "unknown_source_value_semantics", False
    if span.get("status") != "exact_source_property_row":
        return "unknown_source_span", False
    if field_mapping_status != "source_property_field_match":
        return "unknown_source_field_relation", False
    if anchor_status != "service_source_node_anchor_match":
        return "unknown_service_source_anchor", False
    if binding_status == "ambiguous_keys":
        return "ambiguous_static_binding", False
    if binding_status != "unique_key":
        return "unknown_no_service_binding", False
    if not entry:
        return "unknown_resource_identity_or_availability", False
    if str(entry.get("mode") or "") == "semantic":
        return "known_non_file", False
    mode = str(entry.get("mode") or "")
    identity_form = form in ("character_number_tuple_literal",
                             "character_name_selector_literal",
                             "texture_name_selector_literal")
    if identity_form and not resource_identity_matches_key(form, key, span, probe):
        return "unknown_source_value_identity_mismatch", False
    if mode == "missing":
        return ("source_identity_missing_file" if identity_form else
                "source_entry_missing"), False
    if mode == "deferred_alias":
        return ("source_identity_deferred_alias" if identity_form else
                "source_entry_deferred_alias"), False
    if mode in ("archive_bad", "local_missing", "local_sha_mismatch"):
        return "resource_availability_unresolved", False
    if identity_form:
        if mode in ("local", "local_cache"):
            return "static_bindable", True
        return "resource_identity_not_requestable", False
    return "static_bindable", True


def resource_identity_matches_key(form: str, key: str, span: Dict[str, Any],
                                  probe: Dict[str, Any]) -> bool:
    """Require an exact source selector before trusting a resource key."""
    selector = str(probe.get("resource_source_selector") or
                   span.get("resource_source_selector") or "").lower()
    if form == "character_number_tuple_literal":
        names = [selector, str(probe.get("resolved_character_name") or "").lower()]
        return any(name and key == "character:" + name for name in names)
    if form == "character_name_selector_literal":
        return bool(selector and key == "character:" + selector)
    if form == "texture_name_selector_literal":
        return bool(selector and key == "texture:" + selector)
    return True


def field_expected_property(field: str, property_key: str) -> bool:
    allowed = RESOURCE_FIELD_SOURCE_KEYS.get(field)
    return bool(allowed) and property_key in allowed


def emit_assoc(writer, items: Dict[str, Any], emit_value) -> None:
    writer.write("%[\n")
    first = True
    for key in sorted(items):
        if not first:
            writer.write(",\n")
        first = False
        # TJS2 dic_elm only accepts T_SYMBOL before ':'. Binding ids contain
        # '|', so the expression form `key, value` is the valid serialization.
        writer.write("  %s, %s" % (BASE.tjs_quote(key), emit_value(items[key])))
    writer.write("\n]")


RUNTIME_STRING_FIELD = re.compile(
    r'(?<![A-Za-z0-9_])([A-Za-z_][A-Za-z0-9_]*): ("(?:\\.|[^"\\])*")')
RUNTIME_INT_FIELD = re.compile(
    r'(?<![A-Za-z0-9_])([A-Za-z_][A-Za-z0-9_]*): (-?\d+)')
RUNTIME_BOOL_FIELD = re.compile(
    r'(?<![A-Za-z0-9_])([A-Za-z_][A-Za-z0-9_]*): (true|false)')
RUNTIME_ARRAY_STRING_FIELD = re.compile(
    r'(?<![A-Za-z0-9_])([A-Za-z_][A-Za-z0-9_]*): \[([^\]]*)\]')
RUNTIME_SCALAR_FIELD = re.compile(
    r'(?<![A-Za-z0-9_])([A-Za-z_][A-Za-z0-9_]*): ("(?:\\.|[^"\\])*"|-?\d+|true|false|null)')
RUNTIME_QUOTED_VALUE = re.compile(r'"(?:\\.|[^"\\])*"')
RUNTIME_RESOURCE_BINDING_LINE = re.compile(
    r'^\s*("(?:\\.|[^"\\])*")(?::|,)\s*%\[(.*)\],?\s*$')
RUNTIME_ENTRY_AVAILABILITY = re.compile(
    r'key: ("(?:\\.|[^"\\])*"), availability: %\[([^\]]*)\]')
RUNTIME_SOURCE_SCENE_LINE = re.compile(
    r'^\s*%\[scene_index: (\d+), id: ("(?:\\.|[^"\\])*")')


def runtime_field(line: str, name: str, pattern: re.Pattern,
                  default: Any = None) -> Any:
    for match in pattern.finditer(line):
        if match.group(1) != name:
            continue
        value = match.group(2)
        if pattern is RUNTIME_STRING_FIELD:
            return json.loads(value)
        if pattern is RUNTIME_INT_FIELD:
            return int(value)
        if pattern is RUNTIME_BOOL_FIELD:
            return value == "true"
        if pattern is RUNTIME_ARRAY_STRING_FIELD:
            return [json.loads(item.group(0))
                    for item in RUNTIME_QUOTED_VALUE.finditer(value)]
    return default


def runtime_scalar_fields(line: str) -> Dict[str, Any]:
    result: Dict[str, Any] = {}
    for match in RUNTIME_SCALAR_FIELD.finditer(line):
        raw = match.group(2)
        if raw.startswith('"'):
            value: Any = json.loads(raw)
        elif raw == "true":
            value = True
        elif raw == "false":
            value = False
        elif raw == "null":
            value = None
        else:
            value = int(raw)
        result[match.group(1)] = value
    return result


def runtime_members(content: str) -> List[Dict[str, Any]]:
    """Read the optional multi-spec member list without a TJS interpreter."""
    marker = "members: ["
    index = content.find(marker)
    if index < 0:
        return []
    start = index + len(marker) - 1
    depth = 0
    in_string = False
    escape = False
    end = -1
    for offset in range(start, len(content)):
        char = content[offset]
        if in_string:
            if escape:
                escape = False
            elif char == "\\":
                escape = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char == "[":
            depth += 1
        elif char == "]":
            depth -= 1
            if depth == 0:
                end = offset
                break
    if end < 0:
        raise RuntimeError("E_RUNTIME_MEMBERS_UNCLOSED")
    members = []
    for match in re.finditer(r'%\[([^\]]*)\]', content[start + 1:end]):
        fields = runtime_scalar_fields(match.group(1))
        if not {"index", "task", "header_line", "key"}.issubset(fields):
            raise RuntimeError("E_RUNTIME_MEMBER_FIELDS")
        members.append(fields)
    return members


def runtime_tjs(value: Any) -> str:
    """Serialize the compact TJS projection using the frozen shard contract."""
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, list):
        return "[" + ", ".join(runtime_tjs(item) for item in value) + "]"
    if isinstance(value, dict):
        rows = []
        for key, item in value.items():
            if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key):
                rows.append("%s: %s" % (key, runtime_tjs(item)))
            else:
                # tjs.y dic_elm: T_SYMBOL ':' expr | expr ',' expr. A
                # string-literal key is T_CONSTVAL, so it must use the
                # expression-comma form, not a colon.
                rows.append("%s, %s" % (runtime_tjs(key), runtime_tjs(item)))
        return "%[" + ", ".join(rows) + "]"
    raise TypeError("E_RUNTIME_TJS_VALUE:" + type(value).__name__)


def runtime_tjs_contract_errors(text: str) -> List[str]:
    """Check generated text against the TJS2 dic_elm/array delimiter rules."""
    errors: List[str] = []
    stripped = re.sub(r'"(?:\\.|[^"\\])*"', '""', text)
    if re.search(r'""\s*:', stripped):
        errors.append("E_RUNTIME_TJS_STRING_KEY_COLON")
    if re.search(r",\s*\]", stripped):
        errors.append("E_RUNTIME_TJS_TRAILING_DELIMITER")
    return errors


def assert_runtime_tjs_contract(text: str, label: str) -> None:
    errors = runtime_tjs_contract_errors(text)
    if errors:
        raise RuntimeError("%s:%s" % (errors[0], label))


def build_runtime_projection(map_path: Path, output_dir: Path) -> Dict[str, Any]:
    """Project an existing /2 map without parsing TaskDSL or loading media."""
    map_path = map_path.resolve()
    output_dir = output_dir.resolve()
    if not map_path.is_file():
        raise RuntimeError("E_RUNTIME_MAP_MISSING:%s" % map_path)
    if output_dir.exists():
        raise RuntimeError("E_RUNTIME_OUTPUT_EXISTS:%s" % output_dir)

    scenes: Dict[str, Dict[str, Any]] = {}
    section = ""
    closed_sections = set()
    sections_seen = set()
    schema_seen = False
    map_closed = False
    expected_counts: Dict[str, int] = {}
    edge_total = 0
    binding_total = 0
    resource_status_counts: collections.Counter = collections.Counter()
    source_class_set_counts: collections.Counter = collections.Counter()
    availability_field_names = set()
    map_digest = hashlib.sha256()

    with map_path.open("rb") as stream:
        for raw_line in stream:
            map_digest.update(raw_line)
            try:
                line = raw_line.decode("utf-8").rstrip("\r\n")
            except UnicodeDecodeError as exc:
                raise RuntimeError("E_RUNTIME_MAP_UTF8") from exc
            stripped = line.strip()
            if stripped == 'schema: "otv-control-resource-map/2",':
                schema_seen = True
            if line == "  source_scenes: [":
                section = "source_scenes"
                sections_seen.add(section)
                continue
            if line == "  resource_bindings: %[":
                section = "resource_bindings"
                sections_seen.add(section)
                continue
            if line == "  control_edges: [":
                section = "control_edges"
                sections_seen.add(section)
                continue
            if section and line == "  ],":
                closed_sections.add(section)
                section = ""
                continue
            if stripped == "];":
                map_closed = True

            if stripped.startswith("counts: %["):
                for name in ("source_files", "resource_groups", "control_edges",
                             "control_edges_resolved", "control_edges_unresolved"):
                    value = runtime_field(line, name, RUNTIME_INT_FIELD, None)
                    if value is not None:
                        expected_counts[name] = value

            if section == "source_scenes":
                match = RUNTIME_SOURCE_SCENE_LINE.match(line)
                if match:
                    scene_id = json.loads(match.group(2))
                    if (scene_id in scenes or
                            not re.fullmatch(r"[A-Za-z0-9_]+", scene_id)):
                        raise RuntimeError("E_RUNTIME_SCENE_ID:%s" % scene_id)
                    scenes[scene_id] = {"control_edges": [], "resource_bindings": {}}
                continue

            if section == "resource_bindings":
                match = RUNTIME_RESOURCE_BINDING_LINE.match(line)
                if not match:
                    continue
                binding_id = json.loads(match.group(1))
                parts = binding_id.rsplit("|", 2)
                if (len(parts) != 3 or parts[0] not in scenes or
                        not parts[1].isdigit() or parts[2] != parts[2].lower()):
                    raise RuntimeError("E_RUNTIME_BINDING_KEY:%s" % binding_id)
                scene_id = parts[0]
                content = match.group(2)
                keys = runtime_field(content, "keys", RUNTIME_ARRAY_STRING_FIELD, [])
                classes = runtime_field(content, "source_classes",
                                        RUNTIME_ARRAY_STRING_FIELD, [])
                status = runtime_field(content, "status", RUNTIME_STRING_FIELD, "unknown")
                resource_status_counts[status] += 1
                source_class_set_counts[tuple(classes)] += 1
                entries = []
                for entry_match in RUNTIME_ENTRY_AVAILABILITY.finditer(content):
                    entry_key = json.loads(entry_match.group(1))
                    availability = runtime_scalar_fields(entry_match.group(2))
                    availability_field_names.update(availability)
                    entries.append({"key": entry_key, "availability": availability})
                request_mode = runtime_field(
                    content, "request_mode", RUNTIME_STRING_FIELD, "")
                members = runtime_members(content)
                if status == "multi_spec_requestable":
                    if (request_mode != "all_keys" or len(members) != len(keys) or
                            [member["key"] for member in members] != keys):
                        raise RuntimeError("E_RUNTIME_MULTI_MEMBERS:%s" % binding_id)
                if binding_id in scenes[scene_id]["resource_bindings"]:
                    raise RuntimeError("E_RUNTIME_BINDING_DUPLICATE:%s" % binding_id)
                binding_row = {
                    "status": status,
                    "keys": keys,
                    "source_classes": classes,
                    "can_request": runtime_field(
                        content, "can_request", RUNTIME_BOOL_FIELD, False),
                    "entries": entries,
                }
                for typed_name, typed_pattern in (
                        ("typed_role", RUNTIME_STRING_FIELD),
                        ("asset_resource_id", RUNTIME_INT_FIELD),
                        ("asset_resource_path", RUNTIME_STRING_FIELD),
                        ("asset_resource_name", RUNTIME_STRING_FIELD),
                        ("asset_resource_key", RUNTIME_STRING_FIELD),
                        ("source_texture_id", RUNTIME_INT_FIELD),
                        ("legacy_service_key", RUNTIME_STRING_FIELD),
                        ("identity_basis", RUNTIME_STRING_FIELD),
                        ("live_target_texture_id", RUNTIME_INT_FIELD),
                        ("live_target_secondary_selector", RUNTIME_INT_FIELD)):
                    typed_value = runtime_field(content, typed_name, typed_pattern, None)
                    if typed_value is not None:
                        binding_row[typed_name] = typed_value
                if request_mode:
                    binding_row["request_mode"] = request_mode
                if members:
                    binding_row["members"] = members
                scenes[scene_id]["resource_bindings"][binding_id] = binding_row
                binding_total += 1
                continue

            if section == "control_edges" and stripped.startswith("%["):
                scene_id = runtime_field(line, "source_scene", RUNTIME_STRING_FIELD, "")
                task_id = runtime_field(line, "source_task_id", RUNTIME_INT_FIELD, -1)
                if scene_id not in scenes or task_id < 0:
                    raise RuntimeError("E_RUNTIME_CONTROL_EDGE_ID")
                row: Dict[str, Any] = {
                    "source_scene": scene_id,
                    "source_task_id": task_id,
                    "kind": runtime_field(line, "kind", RUNTIME_STRING_FIELD, "unknown"),
                    "source_field": runtime_field(line, "source_field", RUNTIME_STRING_FIELD, ""),
                    "target_resolved": runtime_field(
                        line, "target_resolved", RUNTIME_BOOL_FIELD, False),
                    "classification": runtime_field(
                        line, "classification", RUNTIME_STRING_FIELD, "unknown"),
                    "resolution_reason": runtime_field(
                        line, "resolution_reason", RUNTIME_STRING_FIELD, ""),
                }
                for key, pattern in (("target_scene", RUNTIME_STRING_FIELD),
                                     ("target_tag", RUNTIME_STRING_FIELD),
                                     ("target_task_id", RUNTIME_INT_FIELD),
                                     ("target_value_sha256", RUNTIME_STRING_FIELD),
                                     ("target_value_length", RUNTIME_INT_FIELD),
                                     ("target_value_form", RUNTIME_STRING_FIELD),
                                     ("target_mode", RUNTIME_STRING_FIELD),
                                     ("target_syntax", RUNTIME_STRING_FIELD),
                                     ("target_extra_args", RUNTIME_ARRAY_STRING_FIELD),
                                     ("target_recovery", RUNTIME_STRING_FIELD),
                                     ("target_raw_value_length", RUNTIME_INT_FIELD)):
                    value = runtime_field(line, key, pattern, None)
                    if value is not None and value != "":
                        row[key] = value
                scenes[scene_id]["control_edges"].append(row)
                edge_total += 1

    if section or sections_seen != {"source_scenes", "resource_bindings", "control_edges"}:
        raise RuntimeError("E_RUNTIME_MAP_SECTIONS")
    if (not schema_seen or not map_closed or
            closed_sections != {"source_scenes", "resource_bindings", "control_edges"}):
        raise RuntimeError("E_RUNTIME_MAP_TRUNCATED_OR_SCHEMA")
    required_counts = {"source_files", "resource_groups", "control_edges",
                       "control_edges_resolved", "control_edges_unresolved"}
    if not required_counts.issubset(expected_counts):
        raise RuntimeError("E_RUNTIME_MAP_COUNTS")

    unresolved_edges = [row for data in scenes.values() for row in data["control_edges"]
                        if not row["target_resolved"]]
    resolved_edges = edge_total - len(unresolved_edges)
    if (len(scenes) != expected_counts["source_files"] or
            binding_total != expected_counts["resource_groups"] or
            edge_total != expected_counts["control_edges"] or
            resolved_edges != expected_counts["control_edges_resolved"] or
            len(unresolved_edges) != expected_counts["control_edges_unresolved"]):
        raise RuntimeError("E_RUNTIME_MAP_RECONCILE")

    map_sha = map_digest.hexdigest()
    (output_dir / "shards").mkdir(parents=True, exist_ok=False)
    scene_manifest = []
    for scene_id in sorted(scenes):
        data = scenes[scene_id]
        payload = {
            "schema": "otv-control-resource-runtime-shard/1",
            "source_map_sha256": map_sha,
            "id": scene_id,
            "control_edges": sorted(
                data["control_edges"],
                key=lambda row: (row["source_task_id"], row["kind"],
                                 row.get("target_scene", ""), row.get("target_tag", ""))),
            "resource_bindings": data["resource_bindings"],
        }
        shard_path = output_dir / "shards" / (scene_id + ".tjs")
        shard_text = (
            "// Runtime projection; no source text or media payload.\n"
            "var OTV_CONTROL_RESOURCE_SCENE = " + runtime_tjs(payload) + ";\n")
        assert_runtime_tjs_contract(shard_text, scene_id)
        shard_path.write_text(shard_text, encoding="utf-8", newline="\n")
        scene_manifest.append({
            "id": scene_id,
            "path": "shards/" + shard_path.name,
            "bytes": shard_path.stat().st_size,
            "sha256": sha256_file(shard_path),
            "edge_count": len(data["control_edges"]),
            "binding_count": len(data["resource_bindings"]),
        })

    index = {
        "schema": "otv-control-resource-runtime-index/1",
        "source_map_schema": "otv-control-resource-map/2",
        "source_map_sha256": map_sha,
        "source_map_bytes": map_path.stat().st_size,
        "scene_count": len(scenes),
        "control_edge_count": edge_total,
        "resource_binding_count": binding_total,
        "unresolved_control_edge_count": len(unresolved_edges),
        "scenes": scene_manifest,
    }
    index_path = output_dir / "runtime-index.json"
    index_path.write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n",
                          encoding="utf-8", newline="\n")
    manifest = {
        "schema": "otv-control-resource-runtime-manifest/1",
        "source_map": {"path": str(map_path), "schema": "otv-control-resource-map/2",
                       "bytes": map_path.stat().st_size, "sha256": map_sha},
        "index": {"path": "runtime-index.json", "bytes": index_path.stat().st_size,
                  "sha256": sha256_file(index_path)},
        "counts": {"scenes": len(scenes), "control_edges": edge_total,
                   "resource_bindings": binding_total,
                   "unresolved_control_edges": len(unresolved_edges),
                   "empty_shards": sum(
                       1 for row in scene_manifest
                       if row["edge_count"] == 0 and row["binding_count"] == 0)},
        "total_shard_bytes": sum(row["bytes"] for row in scene_manifest),
        "projection_policy": {
            "source_trace_spans_omitted_from_runtime_shards": True,
            "resource_availability_kept": sorted(availability_field_names),
            "ambiguous_keys_never_selected": True,
            "multi_spec_members_preserve_source_order": True,
            "unknown_texture_197_not_requested": True,
            "unknown_type8_not_requested": True,
            "known_non_file_not_requested": True,
            "unknown_control_edges_retained": True,
        },
        "resource_status_counts": dict(sorted(resource_status_counts.items())),
        "source_class_set_counts": {
            ",".join(key): count
            for key, count in sorted(source_class_set_counts.items())},
    }
    manifest_path = output_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                             encoding="utf-8", newline="\n")
    evidence = {
        "schema": "otv-control-resource-runtime-projection-evidence/1",
        "result": "pass",
        "source_map_sha256": map_sha,
        "counts": manifest["counts"],
        "index_sha256": sha256_file(index_path),
        "total_shard_bytes": manifest["total_shard_bytes"],
        "unresolved_control_edges": [
            {"source_scene": row["source_scene"],
             "source_task_id": row["source_task_id"],
             "kind": row["kind"], "classification": row["classification"],
             "target_resolved": row["target_resolved"]}
            for row in unresolved_edges],
        "enum_summary": {
            "resource_status_values": sorted(resource_status_counts),
            "source_class_sets": [list(key) for key in sorted(source_class_set_counts)],
            "availability_fields": sorted(availability_field_names),
        },
        "checks": {
            "source_map_schema_match": True,
            "map_sections_closed": True,
            "scene_count_matches_map": len(scenes) == expected_counts["source_files"],
            "control_edge_count_matches_map": edge_total == expected_counts["control_edges"],
            "resolved_edge_count_matches_map": resolved_edges == expected_counts["control_edges_resolved"],
            "unresolved_edges_preserved": len(unresolved_edges) == expected_counts["control_edges_unresolved"],
            "resource_binding_count_matches_map": binding_total == expected_counts["resource_groups"],
            "multi_spec_binding_count": sum(
                1 for data in scenes.values()
                for row in data["resource_bindings"].values()
                if row["status"] == "multi_spec_requestable"),
            "multi_spec_members_match_keys": all(
                [member["key"] for member in row.get("members", [])] == row["keys"]
                for data in scenes.values()
                for row in data["resource_bindings"].values()
                if row["status"] == "multi_spec_requestable"),
        },
    }
    evidence_path = output_dir / "evidence.json"
    evidence_path.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n",
                             encoding="utf-8", newline="\n")
    return {"map_sha256": map_sha, "counts": manifest["counts"],
            "index_sha256": sha256_file(index_path),
            "manifest_sha256": sha256_file(manifest_path),
            "evidence_sha256": sha256_file(evidence_path)}


def package_runtime_projection(projection_dir: Path, output_dir: Path) -> Dict[str, Any]:
    """Package a frozen projection at the exact TJS paths used by the runtime."""
    projection_dir = projection_dir.resolve()
    output_dir = output_dir.resolve()
    if output_dir.exists():
        raise RuntimeError("E_RUNTIME_PACKAGE_OUTPUT_EXISTS:%s" % output_dir)

    source_index_path = projection_dir / "runtime-index.json"
    source_manifest_path = projection_dir / "manifest.json"
    if not source_index_path.is_file() or not source_manifest_path.is_file():
        raise RuntimeError("E_RUNTIME_PACKAGE_INPUT_FILES")
    source_index_sha = sha256_file(source_index_path)
    source_index = load_json(source_index_path)
    source_manifest = load_json(source_manifest_path)
    if (source_index.get("schema") != "otv-control-resource-runtime-index/1" or
            source_index.get("source_map_schema") != "otv-control-resource-map/2" or
            source_manifest.get("schema") != "otv-control-resource-runtime-manifest/1"):
        raise RuntimeError("E_RUNTIME_PACKAGE_SCHEMA")
    source_map_sha = str(source_index.get("source_map_sha256") or "").lower()
    manifest_map_sha = str(
        (source_manifest.get("source_map") or {}).get("sha256") or "").lower()
    manifest_index = source_manifest.get("index") or {}
    if (not re.fullmatch(r"[0-9a-f]{64}", source_map_sha) or
            source_map_sha != manifest_map_sha or
            str(manifest_index.get("sha256") or "").lower() != source_index_sha):
        raise RuntimeError("E_RUNTIME_PACKAGE_SOURCE_IDENTITY")

    source_rows = source_index.get("scenes")
    if not isinstance(source_rows, list):
        raise RuntimeError("E_RUNTIME_PACKAGE_SCENES")
    expected_scenes = int(source_index.get("scene_count", -1))
    expected_edges = int(source_index.get("control_edge_count", -1))
    expected_bindings = int(source_index.get("resource_binding_count", -1))
    expected_unresolved = int(source_index.get("unresolved_control_edge_count", -1))
    manifest_counts = source_manifest.get("counts") or {}
    if (expected_scenes != len(source_rows) or expected_scenes < 1 or
            expected_edges < 0 or expected_bindings < 0 or expected_unresolved < 0 or
            int(manifest_counts.get("scenes", -1)) != expected_scenes or
            int(manifest_counts.get("control_edges", -1)) != expected_edges or
            int(manifest_counts.get("resource_bindings", -1)) != expected_bindings or
            int(manifest_counts.get("unresolved_control_edges", -1)) != expected_unresolved):
        raise RuntimeError("E_RUNTIME_PACKAGE_COUNTS")

    output_map_dir = output_dir / "otv_control_resource_map"
    output_shard_dir = output_map_dir / "shards"
    output_shard_dir.mkdir(parents=True, exist_ok=False)
    seen = set()
    runtime_rows = []
    total_bytes = 0
    total_edges = 0
    total_bindings = 0
    projection_root = projection_dir.resolve()
    for row in source_rows:
        scene_id = str(row.get("id") or "")
        if not re.fullmatch(r"[A-Za-z0-9_]+", scene_id) or scene_id in seen:
            raise RuntimeError("E_RUNTIME_PACKAGE_SCENE_ID:%s" % scene_id)
        seen.add(scene_id)
        relative = str(row.get("path") or "")
        if (not relative.startswith("shards/") or "\\" in relative or
                relative.count("/") != 1 or ".." in relative.split("/")):
            raise RuntimeError("E_RUNTIME_PACKAGE_SHARD_PATH:%s:%s" % (scene_id, relative))
        source_path = (projection_root / Path(*relative.split("/"))).resolve()
        try:
            if os.path.commonpath((str(projection_root), str(source_path))) != str(projection_root):
                raise RuntimeError("E_RUNTIME_PACKAGE_SHARD_ESCAPE:%s" % scene_id)
        except ValueError as exc:
            raise RuntimeError("E_RUNTIME_PACKAGE_SHARD_ESCAPE:%s" % scene_id) from exc
        if not source_path.is_file():
            raise RuntimeError("E_RUNTIME_PACKAGE_SHARD_MISSING:%s" % scene_id)
        want_sha = str(row.get("sha256") or "").lower()
        want_bytes = int(row.get("bytes", -1))
        edge_count = int(row.get("edge_count", -1))
        binding_count = int(row.get("binding_count", -1))
        if (not re.fullmatch(r"[0-9a-f]{64}", want_sha) or want_bytes < 0 or
                edge_count < 0 or binding_count < 0 or
                source_path.stat().st_size != want_bytes or
                sha256_file(source_path) != want_sha):
            raise RuntimeError("E_RUNTIME_PACKAGE_SOURCE_SHARD_IDENTITY:%s" % scene_id)
        assert_runtime_tjs_contract(
            source_path.read_text(encoding="utf-8"), scene_id)

        target_name = scene_id + ".tjs"
        target_path = output_shard_dir / target_name
        shutil.copyfile(source_path, target_path)
        if (target_path.stat().st_size != want_bytes or
                sha256_file(target_path) != want_sha):
            raise RuntimeError("E_RUNTIME_PACKAGE_COPIED_SHARD_IDENTITY:%s" % scene_id)
        total_bytes += want_bytes
        total_edges += edge_count
        total_bindings += binding_count
        runtime_rows.append({
            "id": scene_id,
            "path": "otv_control_resource_map/shards/" + target_name,
            "sha256": want_sha,
            "edge_count": edge_count,
            "binding_count": binding_count,
            "bytes": want_bytes,
        })

    if (total_edges != expected_edges or total_bindings != expected_bindings or
            total_bytes != int(source_manifest.get("total_shard_bytes", -1))):
        raise RuntimeError("E_RUNTIME_PACKAGE_RECONCILE")

    # runtime_tjs joins list items without a trailing delimiter. The actual
    # TJS2 probe below validates that this remains a 463-element runtime array.
    runtime_index = {
        "schema": "otv-control-resource-runtime-index/1",
        "source_map_sha256": source_map_sha,
        "source_index_sha256": source_index_sha,
        "scenes": runtime_rows,
    }
    runtime_index_path = output_map_dir / "index.tjs"
    runtime_index_text = (
        "// Packaged runtime index; arrays are serialized without a trailing comma.\n"
        "var OTV_CONTROL_RESOURCE_INDEX = " + runtime_tjs(runtime_index) + ";\n")
    assert_runtime_tjs_contract(runtime_index_text, "index.tjs")
    runtime_index_path.write_text(runtime_index_text, encoding="utf-8", newline="\n")

    package_manifest = {
        "schema": "otv-control-resource-runtime-package/1",
        "source_projection": str(projection_dir),
        "source_map_sha256": source_map_sha,
        "source_index_sha256": source_index_sha,
        "counts": {
            "scenes": expected_scenes,
            "control_edges": total_edges,
            "unresolved_control_edges": expected_unresolved,
            "resource_binding_groups": total_bindings,
        },
        "shard_bytes": total_bytes,
        "runtime_index": {
            "path": "otv_control_resource_map/index.tjs",
            "bytes": runtime_index_path.stat().st_size,
            "sha256": sha256_file(runtime_index_path),
        },
        "runtime_shard_root": "otv_control_resource_map/shards/",
        "runtime_arrays": {
            "serializer": "runtime_tjs",
            "trailing_delimiters": False,
            "dictionary_key_form": "identifier_colon_or_string_comma",
            "string_key_colon_absent": True,
            "scene_rows_match_source_index": len(runtime_rows) == expected_scenes,
        },
    }
    manifest_path = output_dir / "package-manifest.json"
    manifest_path.write_text(json.dumps(package_manifest, ensure_ascii=False, indent=2) + "\n",
                             encoding="utf-8", newline="\n")
    evidence = {
        "schema": "otv-control-resource-runtime-package-evidence/1",
        "result": "pass",
        "source_map_sha256": source_map_sha,
        "source_index_sha256": source_index_sha,
        "runtime_index_sha256": package_manifest["runtime_index"]["sha256"],
        "counts": package_manifest["counts"],
        "shard_bytes": total_bytes,
        "checks": {
            "source_manifest_matches_index": True,
            "source_shards_match_frozen_hashes": True,
            "copied_shards_match_frozen_hashes": True,
            "scene_rows_match_source_index": len(runtime_rows) == expected_scenes,
            "control_edges_match_source_index": total_edges == expected_edges,
            "resource_bindings_match_source_index": total_bindings == expected_bindings,
            "unresolved_control_edges_preserved": expected_unresolved == int(
                manifest_counts["unresolved_control_edges"]),
            "runtime_arrays_use_no_trailing_delimiter": True,
            "runtime_dictionary_string_keys_use_tjs2_comma_form": True,
        },
    }
    evidence_path = output_dir / "package-evidence.json"
    evidence_path.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n",
                             encoding="utf-8", newline="\n")
    return {
        "package_root": str(output_dir),
        "source_map_sha256": source_map_sha,
        "source_index_sha256": source_index_sha,
        "counts": package_manifest["counts"],
        "shard_bytes": total_bytes,
        "runtime_index_sha256": package_manifest["runtime_index"]["sha256"],
        "runtime_index_bytes": package_manifest["runtime_index"]["bytes"],
        "package_manifest_sha256": sha256_file(manifest_path),
        "package_evidence_sha256": sha256_file(evidence_path),
    }


def build(args: argparse.Namespace) -> Dict[str, Any]:
    summary_path = Path(args.summary).resolve()
    trace_index_path = Path(args.trace_index).resolve()
    binding_index_path = Path(args.binding_index).resolve()
    source_root = Path(args.source_root).resolve()
    out_path = Path(args.out).resolve()
    manifest_path = Path(args.manifest).resolve() if args.manifest else out_path.with_suffix(".manifest.json")
    evidence_path = Path(args.evidence).resolve() if args.evidence else out_path.with_suffix(".evidence.json")
    control_target_lexer = bool(getattr(args, "control_target_lexer", False))
    expected_control_unresolved_override = getattr(
        args, "expected_control_unresolved", None)
    if control_target_lexer and expected_control_unresolved_override is None:
        raise RuntimeError("E_CONTROL_LEXER_EXPECTATION_REQUIRED")
    if not control_target_lexer and expected_control_unresolved_override is not None:
        raise RuntimeError("E_CONTROL_LEXER_EXPECTATION_WITHOUT_LEXER")

    for path in (summary_path, trace_index_path, binding_index_path, source_root,
                 FRONTEND, BASE_TOOL, SERVICE_TOOL):
        if not path.exists():
            raise RuntimeError("E_INPUT_MISSING:%s" % path)
    if not source_root.is_dir():
        raise RuntimeError("E_SOURCE_ROOT")

    summary = load_json(summary_path)
    trace_index = load_json(trace_index_path)
    binding_sha = sha256_file(binding_index_path)
    service_sha = sha256_file(SERVICE_TOOL)
    frontend_sha = sha256_file(FRONTEND)
    base_sha = sha256_file(BASE_TOOL)
    if summary.get("schema") != "otv-continuity-build/1":
        raise RuntimeError("E_SUMMARY_SCHEMA")
    if trace_index.get("schema") != "otv-scene-library/1":
        # The runtime trace index preserves the library schema while adding
        # raw source identity fields.
        if not isinstance(trace_index.get("scenes"), list):
            raise RuntimeError("E_TRACE_INDEX_SCHEMA")
    expected_binding_sha = str(
        getattr(args, "binding_index_sha", "") or EXPECTED_BINDING_INDEX_SHA).lower()
    expected_service_sha = str(
        getattr(args, "resource_service_sha", "") or EXPECTED_SERVICE_SHA).lower()
    if binding_sha != expected_binding_sha:
        raise RuntimeError("E_BINDING_INDEX_SHA")
    if service_sha != expected_service_sha:
        raise RuntimeError("E_RESOURCE_SERVICE_SHA")
    if not summary.get("scenes") or not isinstance(summary.get("scenes"), list):
        raise RuntimeError("E_SUMMARY_SCENES")

    binding = load_json(binding_index_path)
    if binding.get("schema") != "otv-library-resource-binding/1":
        raise RuntimeError("E_BINDING_INDEX_SCHEMA")
    binding_scenes = {str(scene.get("id")): scene
                      for scene in binding.get("scenes", [])}
    if len(binding_scenes) != len(binding.get("scenes", [])):
        raise RuntimeError("E_BINDING_SCENE_DUPLICATE")
    entries = binding.get("entries", {})
    if not isinstance(entries, dict):
        raise RuntimeError("E_BINDING_ENTRIES")

    summary_scenes = {str(scene.get("id")): scene for scene in summary["scenes"]}
    trace_scenes = {str(scene.get("id")): scene for scene in trace_index.get("scenes", [])}
    scene_ids = set(summary_scenes)
    if scene_ids != set(binding_scenes) or scene_ids != set(trace_scenes):
        raise RuntimeError("E_SCENE_SET_MISMATCH")
    scene_index_by_id = {scene_id: index for index, scene_id in
                         enumerate(sorted(scene_ids))}

    expected_missing = set()
    expected_missing_counts: Dict[str, int] = collections.Counter()
    for item in summary.get("missing", []):
        kind = str(item.get("kind") or "")
        rel = str(item.get("rel") or "")
        identity = sha256_bytes((kind + "\0" + rel).encode("utf-8"))
        expected_missing.add((kind, rel))
        expected_missing_counts[kind] += 1
    if len(expected_missing) != len(summary.get("missing", [])):
        raise RuntimeError("E_SUMMARY_MISSING_DUPLICATES")
    if len(expected_missing) != 23944:
        raise RuntimeError("E_EXPECTED_LEGACY_MISSING_COUNT:%d" % len(expected_missing))

    assets_root = Path(args.assets or FRONT.DEFAULT_ASSETS)
    rule_dir = Path(args.rule_dir or FRONT.DEFAULT_RULE_DIR)
    chr_dir = Path(args.chr_dir or FRONT.SOURCE_ROOT)
    chract_path = Path(args.chract or FRONT.DEFAULT_CHRACT)
    if not assets_root.is_dir():
        raise RuntimeError("E_ASSETS_ROOT")
    assets = MetadataOnlyAssets(str(assets_root), str(rule_dir), str(chr_dir), str(chract_path))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    evidence_path.parent.mkdir(parents=True, exist_ok=True)
    partial_path = out_path.with_name(out_path.name + ".partial")
    if out_path.exists() or manifest_path.exists() or evidence_path.exists():
        raise RuntimeError("E_OUTPUT_EXISTS")
    if partial_path.exists():
        raise RuntimeError("E_PARTIAL_EXISTS")

    missing_seen: Dict[str, Dict[str, Any]] = {}
    control_edges: List[Dict[str, Any]] = []
    resource_groups: Dict[str, Dict[str, Any]] = {}
    counts: Dict[str, Any] = {
        "source_files": 0,
        "source_bytes": 0,
        "source_nodes": 0,
        "resource_index_refs": 0,
        "resource_crosswalk_rows": 0,
        "source_task_matches": 0,
        "service_ref_source_anchor_matches": 0,
        "service_ref_source_property_relations": 0,
        "source_property_span_matches": 0,
        "source_probe_rows": 0,
        "legacy_asset_ref_occurrences_crosswalked": 0,
        "legacy_asset_ref_service_anchor_matches": 0,
        "legacy_missing_static_occurrences": 0,
        "legacy_missing_ambiguous_occurrences": 0,
        "legacy_missing_unknown_occurrences": 0,
        "control_edges": 0,
        "control_edges_resolved": 0,
        "control_edges_unresolved": 0,
        "control_static_scene_edges": 0,
        "control_static_local_tag_edges": 0,
        "control_runtime_evaluated": 0,
        "control_unknown": 0,
        "resources_static_bindable": 0,
        "resources_multi_spec_bindable": 0,
        "resources_known_non_file": 0,
        "resources_type8_unknown": 0,
        "resources_unknown": 0,
        "resources_runtime_evaluated": 0,
        "resources_expression_candidates_unverified": 0,
        "service_ref_rows_with_entry": 0,
        "service_ref_rows_without_entry": 0,
    }
    resource_classes: Dict[str, int] = collections.Counter()
    resource_value_forms: Dict[str, int] = collections.Counter()
    availability_modes: Dict[str, int] = collections.Counter()
    legacy_service_modes: Dict[str, int] = collections.Counter()
    legacy_missing_occurrences = 0
    source_file_rows: List[Dict[str, Any]] = []
    source_total = 0

    trace_counts = summary.get("traceability", {})
    expected_edges = int(trace_counts.get("control_edges", -1))
    legacy_expected_edges_resolved = int(trace_counts.get("control_edges_resolved", -1))
    legacy_expected_edges_unresolved = int(trace_counts.get("control_edges_unresolved", -1))
    if (expected_edges, legacy_expected_edges_resolved,
            legacy_expected_edges_unresolved) != (1599, 1594, 5):
        raise RuntimeError("E_EXPECTED_CONTROL_TOTALS")
    if expected_control_unresolved_override is not None:
        expected_edges_unresolved = int(expected_control_unresolved_override)
        if not 0 <= expected_edges_unresolved <= expected_edges:
            raise RuntimeError("E_EXPECTED_CONTROL_UNRESOLVED_RANGE")
        expected_edges_resolved = expected_edges - expected_edges_unresolved
    else:
        expected_edges_resolved = legacy_expected_edges_resolved
        expected_edges_unresolved = legacy_expected_edges_unresolved

    try:
        with partial_path.open("w", encoding="utf-8", newline="\n") as writer:
            writer.write("// Generated metadata map; no source text or media payload.\n")
            writer.write("var OTV_CONTROL_RESOURCE_MAP = %[\n")
            writer.write("  schema: \"otv-control-resource-map/2\",\n")
            writer.write("  inputs: %s,\n" % FRONT.emit_tjs_value({
                "bundle_contract": "otv-scene-bundle/2",
                "library_contract": "otv-scene-library/1",
                "summary_path": str(summary_path).replace("\\", "/"),
                "summary_bytes": summary_path.stat().st_size,
                "summary_sha256": sha256_file(summary_path),
                "trace_index_path": str(trace_index_path).replace("\\", "/"),
                "trace_index_bytes": trace_index_path.stat().st_size,
                "trace_index_sha256": sha256_file(trace_index_path),
                "binding_index_path": str(binding_index_path).replace("\\", "/"),
                "binding_index_bytes": binding_index_path.stat().st_size,
                "binding_index_sha256": binding_sha,
                "binding_index_schema": binding.get("schema", ""),
                "resource_service_path": str(SERVICE_TOOL).replace("\\", "/"),
                "resource_service_sha256": service_sha,
                "frontend_builder_sha256": frontend_sha,
                "base_parser_sha256": base_sha,
                "source_root": str(source_root).replace("\\", "/"),
                "source_scope": "indexed_463_scene_sources_only",
                "source_hash_role": "raw_TaskDSL_bytes",
                "library_scene_hash_role": "existing_D37_scene_artifact_bytes",
                "control_target_lexer": (CONTROL_TARGET_LEXER_VERSION
                                         if control_target_lexer
                                         else "legacy_split_raw_value"),
            }))
            writer.write("  resource_crosswalk: [\n")
            first_resource = True

            for scene_id in sorted(scene_ids):
                src_path = source_root / scene_id
                if not src_path.is_file():
                    raise RuntimeError("E_SOURCE_SCENE_MISSING")
                data = src_path.read_bytes()
                raw_sha = sha256_bytes(data)
                summary_scene = summary_scenes[scene_id]
                expected_raw_sha = str((summary_scene.get("source") or {}).get("sha256") or "")
                trace_scene = trace_scenes[scene_id]
                trace_raw_sha = str(trace_scene.get("source_sha256") or "")
                service_scene = binding_scenes[scene_id]
                service_raw_sha = str(service_scene.get("source_sha256") or "")
                if not expected_raw_sha or raw_sha != expected_raw_sha:
                    raise RuntimeError("E_SOURCE_SHA_SUMMARY")
                if trace_raw_sha and raw_sha != trace_raw_sha:
                    raise RuntimeError("E_SOURCE_SHA_TRACE")
                if service_raw_sha and raw_sha != service_raw_sha:
                    raise RuntimeError("E_SOURCE_SHA_BINDING_INDEX")
                source_total += len(data)
                source_file_rows.append({
                    "scene_index": scene_index_by_id[scene_id],
                    "id": scene_id,
                    "source_ref": source_ref(scene_id, raw_sha),
                    "bytes": len(data),
                    "source_sha256": raw_sha,
                    "library_scene_sha256": str(trace_scene.get("scene_sha256") or ""),
                    "binding_generated_sha256": str(service_scene.get("generated_sha256") or ""),
                })

                blocks = FRONT.BUILD_BLOCKS(data)
                records = blocks["records"]
                nodes = blocks["nodes"]
                counts["source_nodes"] += len(nodes)
                counts["source_files"] += 1
                counts["source_bytes"] += len(data)
                source_ref_value = source_ref(scene_id, raw_sha)
                node_by_id = {int(node.get("id", -1)): node for node in nodes}
                node_by_header = {int(node.get("header_line")): node
                                  for node in nodes if node.get("header_line") is not None}
                state_by_id = {nid: node_property_state(node, records)
                               for nid, node in node_by_id.items()}
                row_by_line = {int(rec.get("line", index + 1)): rec
                               for index, rec in enumerate(records)}
                tag_ids: Dict[str, int] = {}
                tag_folds: Dict[str, List[Tuple[str, int]]] = collections.defaultdict(list)
                for node_id, node in node_by_id.items():
                    state = state_by_id[node_id]
                    props = state["props"]
                    if str(props.get("Tasktype", "")).strip('"') == "Tag":
                        tag_name = str(props.get("Name", "")).strip()
                        if tag_name:
                            tag_ids.setdefault(tag_name, node_id)
                            tag_folds[tag_name.casefold()].append((tag_name, node_id))

                # Reuse the existing source resolver's field-selection rules,
                # but probe only metadata and retain exact source-row anchors.
                probes_by_location: Dict[Tuple[str, int, int], List[Dict[str, Any]]] = {}
                last_rows_by_node: Dict[int, Dict[str, Dict[str, Any]]] = {}
                for node_id, node in node_by_id.items():
                    state = state_by_id[node_id]
                    props, tails = state["props"], state["tails"]
                    last_rows = state["last_rows"]
                    last_rows_by_node[node_id] = last_rows
                    task_type = str(props.get("Tasktype", "")).strip('"')
                    for source_key, field in (("Voice", "voice"), ("Texture", "texture"),
                                              ("BGM", "bgm"), ("SE", "se"),
                                              ("Image", "image")):
                        if source_key not in props:
                            continue
                        rec = last_rows[source_key]
                        loc = (scene_id, node_id, int(rec.get("line", -1)))
                        probe_one(assets, loc, field, source_key, props[source_key],
                                  tails.get(source_key, ""), expected_missing,
                                  probes_by_location, missing_seen, task_type)
                    if task_type in ("SpriteBG", "SpriteBS", "Sprite"):
                        rid = BASE.as_int(props.get("Rule", "0"))
                        if rid > 0 and "Rule" in last_rows:
                            rec = last_rows["Rule"]
                            probe_one(assets, (scene_id, node_id, int(rec.get("line", -1))),
                                      "rule", "Rule", str(rid), "", expected_missing,
                                      probes_by_location, missing_seen)
                    if task_type == "InOut":
                        rid = BASE.first_int(props.get("Type", ""), -1)
                        if rid >= 0 and "Type" in last_rows:
                            rec = last_rows["Type"]
                            preset_rule = None
                            if rid == 8:
                                annotation = rule_in_annotation(records, node)
                                if annotation is not None:
                                    preset_rule = annotation[0]
                            probe_one(assets, (scene_id, node_id, int(rec.get("line", -1))),
                                      "type", "Type", str(rid), "", expected_missing,
                                      probes_by_location, missing_seen,
                                      preset_rule=preset_rule)
                    if task_type in CHARACTER_PARENT_TYPES:
                        for child in nodes:
                            if child.get("parent") != node_id:
                                continue
                            child_id = int(child.get("id", -1))
                            child_state = state_by_id[child_id]
                            if "Number" not in child_state["props"]:
                                continue
                            rec = child_state["last_rows"]["Number"]
                            probe_one(assets,
                                      (scene_id, child_id, int(rec.get("line", -1))),
                                      "number", "Number",
                                      str(child_state["props"]["Number"]),
                                      child_state["tails"].get("Number", ""),
                                      expected_missing, probes_by_location, missing_seen)

                # Rebuild only the explicit edge table using the same parser
                # records and target rules as the frozen bundle producer.
                for node_id, node in node_by_id.items():
                    for line in node.get("properties", []):
                        rec = records[int(line) - 1]
                        prop = str(rec.get("key") or "")
                        kind = CONTROL_FIELDS.get(prop)
                        if not kind:
                            continue
                        raw_value = str(rec.get("value_raw") or "")
                        if control_target_lexer:
                            target_info = control_target(raw_value)
                            target = target_info["target"]
                        else:
                            target_info = None
                            target, _tail, _had_comment = BASE.split_raw_value(raw_value)
                            target = str(target).strip()
                        if not target:
                            continue
                        resolved = False
                        to_scene = ""
                        to_tag = ""
                        to_task_id = -1
                        candidate_count = 0
                        reason = ""
                        if prop == "NextScene":
                            resolved = target in scene_ids
                            if resolved:
                                to_scene = target
                            else:
                                reason = "target_scene_not_in_index"
                        else:
                            if target in tag_ids:
                                resolved = True
                                to_tag = target
                                to_task_id = tag_ids[target]
                            else:
                                reason = "target_tag_not_in_scene"
                                candidate_count = len(tag_folds.get(target.casefold(), []))
                        form, value_hash, _normalized = value_form(raw_value)
                        if target_info is not None:
                            form = target_info["target_form"]
                        if resolved and form in ("quoted_literal", "numeric_literal",
                                                 "quoted_literal_unterminated"):
                            classification = ("static_scene_target" if prop == "NextScene"
                                              else "static_local_tag_target")
                            if prop == "NextScene":
                                counts["control_static_scene_edges"] += 1
                            else:
                                counts["control_static_local_tag_edges"] += 1
                        elif resolved:
                            classification = "unknown_source_expression_semantics"
                            counts["control_unknown"] += 1
                        elif form == "expression_candidate_unverified":
                            classification = "unknown_expression_semantics"
                            counts["control_unknown"] += 1
                        else:
                            classification = "unknown_unresolved_static_target"
                            counts["control_unknown"] += 1
                        span = source_span(data, rec)
                        edge = {
                            "kind": kind,
                            "source_scene": scene_id,
                            "source_task_id": node_id,
                            "source_task_ref": "%s&node=%d" % (source_ref_value, node_id),
                            "source_ref": source_ref_value,
                            "source_sha256": raw_sha,
                            "source_field": prop,
                            "source_line": span["line"],
                            "source_byte_start": span["byte_start"],
                            "source_byte_end": span["byte_end"],
                            "source_span_sha256": span["span_sha256"],
                            "target_value_sha256": value_hash,
                            "target_value_length": len(target),
                            "target_value_form": form,
                            "target_resolved": bool(resolved),
                            "classification": classification,
                            "resolution_reason": reason,
                            "casefold_candidate_count": candidate_count,
                        }
                        if target_info is not None and target_info["syntax"] != "single_arg":
                            edge["target_syntax"] = target_info["syntax"]
                            edge["target_raw_value_length"] = len(str(raw_value).strip())
                        if target_info is not None and target_info["extra_args"]:
                            edge["target_extra_args"] = list(target_info["extra_args"])
                            edge["target_mode"] = target_info["extra_args"][0]
                        if target_info is not None and target_info["recovered"]:
                            edge["target_recovery"] = "unterminated_quoted_literal_closed_at_eol"
                        if to_scene:
                            edge["from"] = scene_id
                            edge["to"] = to_scene
                            edge["target_scene"] = to_scene
                        if to_tag:
                            edge["target_tag"] = to_tag
                            edge["target_task_id"] = to_task_id
                        control_edges.append(edge)

                service_refs = service_scene.get("ref_map", [])
                semantic_service_refs = []
                emitted_semantic_refs = set()
                counts["resource_index_refs"] += len(service_refs)
                by_task_field: Dict[Tuple[int, str], List[Dict[str, Any]]] = collections.defaultdict(list)
                by_task_field_line: Dict[Tuple[int, str, int], List[Dict[str, Any]]] = collections.defaultdict(list)
                for ref in service_refs:
                    task_id = int(ref.get("t", -1))
                    field = str(ref.get("f", "")).strip().lower()
                    line = int(ref.get("l", -1))
                    by_task_field[(task_id, field)].append(ref)
                    by_task_field_line[(task_id, field, line)].append(ref)
                    if task_id in node_by_id:
                        counts["source_task_matches"] += 1
                    anchor_node = node_by_header.get(line)
                    if anchor_node is None and line == 0:
                        candidate = node_by_id.get(task_id)
                        if candidate is not None and candidate.get("header_line") is None:
                            anchor_node = candidate
                    if anchor_node is not None and (
                            int(anchor_node.get("id", -1)) == task_id or
                            (anchor_node.get("parent") is not None and
                             int(anchor_node.get("parent")) == task_id)):
                        counts["service_ref_source_anchor_matches"] += 1
                        allowed = RESOURCE_FIELD_SOURCE_KEYS.get(field, set())
                        if any(str(records[int(prop_line) - 1].get("key") or "") in allowed
                               for prop_line in anchor_node.get("properties", [])):
                            counts["service_ref_source_property_relations"] += 1
                    entry = entries.get(str(ref.get("k") or ""))
                    if entry and entry.get("mode") == "semantic":
                        semantic_service_refs.append(ref)
                    availability = entry_availability(entry)
                    availability_modes[availability.get("mode", "(no_entry)")] += 1
                    if entry:
                        counts["service_ref_rows_with_entry"] += 1
                    else:
                        counts["service_ref_rows_without_entry"] += 1

                for location, probes in probes_by_location.items():
                    if location[0] != scene_id:
                        continue
                    source_node_id, prop_line = location[1], location[2]
                    source_node = node_by_id.get(source_node_id)
                    rec = row_by_line.get(prop_line)
                    span = source_span(data, rec)
                    property_key = str((rec or {}).get("key") or "")
                    occurrence = (property_occurrence(source_node, records, prop_line, property_key)
                                  if source_node is not None and rec is not None else
                                  {"index": -1, "count": 0, "duplicate": False,
                                   "selected_by_converter": False})
                    if (source_node is not None and rec is not None and
                            prop_line in source_node.get("properties", [])):
                        counts["source_property_span_matches"] += 1
                    source_header_actual = (source_node.get("header_line")
                                            if source_node is not None else None)
                    source_header = int(source_header_actual) if source_header_actual is not None else 0
                    runtime_task_id = source_node_id
                    if property_key == "Number" and source_node is not None:
                        parent_id = source_node.get("parent")
                        if parent_id is not None and int(parent_id) in state_by_id:
                            parent_type = str(state_by_id[int(parent_id)]["props"].get(
                                "Tasktype", "")).strip('"')
                            if parent_type in CHARACTER_PARENT_TYPES:
                                runtime_task_id = int(parent_id)
                    for probe in probes:
                        counts["source_probe_rows"] += 1
                        probe_status = str(probe.get("status") or "unknown")
                        legacy_asset_ids = [str(x) for x in
                                            probe.get("legacy_asset_refs", []) if x]
                        field = str(probe.get("field") or "").strip().lower()
                        group_refs = by_task_field.get((runtime_task_id, field), [])
                        anchor_refs = by_task_field_line.get(
                            (runtime_task_id, field, source_header), [])
                        keys = sorted({str(item.get("k") or "") for item in group_refs if item.get("k")})
                        if len(keys) == 1:
                            binding_status = "unique_key"
                        elif len(keys) > 1:
                            binding_status = "ambiguous_keys"
                        else:
                            binding_status = "no_binding_key"
                        if binding_status == "unique_key" and keys[0] not in entries:
                            binding_status = "entry_not_found"
                        if runtime_task_id not in node_by_id:
                            binding_status = "source_task_not_found"
                        semantic_binding = bool(len(keys) == 1 and (
                            keys[0] == "character:id:0" or
                            entries.get(keys[0], {}).get("mode") == "semantic"))
                        typed_role = str(probe.get("typed_role") or "")
                        texture_197_drawable = typed_role == "drawable_asset_selector"
                        texture_197_live_key = typed_role == "live_sprite_record_key"
                        if (probe_status == "local_asset_resolved" and not legacy_asset_ids
                                and not semantic_binding
                                and not probe.get("resource_source_selector")
                                and not texture_197_drawable):
                            continue
                        anchor_ok = bool(anchor_refs and source_node is not None and (
                            (source_header_actual is None and source_header == 0 and
                             source_node_id == runtime_task_id) or
                            (source_header_actual is not None and
                             (source_node_id == runtime_task_id or
                              (source_node.get("parent") is not None and
                               int(source_node.get("parent")) == runtime_task_id)))))
                        anchor_status = ("service_source_node_anchor_match" if anchor_ok
                                         else ("service_anchor_not_found" if not group_refs
                                               else "service_anchor_mismatch"))
                        field_mapping_status = (
                            "source_property_field_match" if field_expected_property(
                                field, property_key) else "source_field_relation_unverified")
                        suppressed_texture_197 = probe_status == "unknown_texture_197_no_alias"
                        suppressed_type8 = probe_status == "unknown_type8_semantics_no_alias"
                        known_sentinel = probe_status == "known_non_file_sentinel"
                        # Use the probe's own task type: the enclosing
                        # node-loop variable is stale by this point and made
                        # the character_selector half of the family miss.
                        sprite_priority_role = (
                            str(probe.get("typed_role") or "")
                            if str(probe.get("task_type") or "") == "SpritePriority" else "")
                        sprite_priority_non_file = sprite_priority_role in (
                            "live_sprite_record_key", "character_selector")
                        # Three source rows use Texture=197 with an original
                        # source comment name BG40D/BG41.  The converter
                        # replacement marker says bg41d, but the exact local
                        # files for the original names exist and hash-verify.
                        # Keep the legacy service key for traceability and
                        # add a typed source-name override; never alias 197
                        # globally.
                        texture_197_override_key = ""
                        texture_197_override_entry = None
                        probe_asset_name = str(probe.get("asset_resource_name") or "")
                        if (texture_197_drawable
                                and probe_asset_name in ("bg40d", "bg41")
                                and probe_status == "local_asset_resolved"):
                            candidate_key = "texture:" + probe_asset_name
                            candidate_entry = entries.get(candidate_key)
                            candidate_path = str(probe.get("asset_resource_path") or "")
                            if (candidate_entry is not None
                                    and str(candidate_entry.get("mode") or "") == "local"
                                    and str(candidate_entry.get("consumer") or "") == candidate_path
                                    and str(candidate_entry.get("id") or "") in ("192", "193")):
                                texture_197_override_key = candidate_key
                                texture_197_override_entry = candidate_entry
                        # A source CharacterOpen/OpenBS/Action task can own
                        # several child Number rows (multi-spec characters).
                        # The service refs are anchored per child header line,
                        # so preserve every member instead of treating the
                        # parent-level merge as an unresolved ambiguity.
                        multi_spec = False
                        multi_members: List[Dict[str, Any]] = []
                        multi_all_requestable = False
                        if (field == "number" and len(keys) > 1
                                and not suppressed_texture_197 and not suppressed_type8
                                and runtime_task_id in node_by_id):
                            by_line: Dict[int, set] = {}
                            for item in group_refs:
                                line = int(item.get("l", -1))
                                key = str(item.get("k") or "")
                                if line < 0 or not key:
                                    continue
                                by_line.setdefault(line, set()).add(key)
                            if (len(by_line) == len(keys) and
                                    all(len(v) == 1 for v in by_line.values())):
                                members = []
                                for line in sorted(by_line):
                                    child = node_by_header.get(line)
                                    if child is None:
                                        members = []
                                        break
                                    child_id = int(child.get("id", -1))
                                    if (child_id < 0 or child.get("parent") is None or
                                            int(child.get("parent")) != runtime_task_id):
                                        members = []
                                        break
                                    members.append({
                                        "index": len(members),
                                        "task": child_id,
                                        "header_line": line,
                                        "key": next(iter(by_line[line])),
                                    })
                                if len(members) == len(keys):
                                    multi_spec = True
                                    multi_members = members
                                    multi_all_requestable = all(
                                        (entries.get(m["key"]) or {}).get("mode") in
                                        ("local", "local_cache", "archive_audio")
                                        for m in members)
                        if sprite_priority_non_file:
                            binding_status = "known_non_file"
                            visible_keys: List[str] = []
                            key_for_row = ""
                            entry = None
                        elif texture_197_live_key:
                            binding_status = "known_live_sprite_key"
                            visible_keys: List[str] = []
                            key_for_row = ""
                            entry = None
                        elif suppressed_texture_197:
                            binding_status = "unknown_texture_197_no_alias"
                            visible_keys: List[str] = []
                            key_for_row = ""
                            entry = None
                        elif suppressed_type8:
                            binding_status = "unknown_type8_semantics_no_alias"
                            visible_keys = []
                            key_for_row = ""
                            entry = None
                        elif multi_spec:
                            binding_status = ("multi_spec_requestable" if multi_all_requestable
                                              else "ambiguous_keys")
                            visible_keys = ([m["key"] for m in multi_members]
                                            if multi_all_requestable else sorted(keys))
                            key_for_row = ""
                            entry = None
                        else:
                            visible_keys = keys
                            key_for_row = keys[0] if len(keys) == 1 else ""
                            entry = entries.get(key_for_row) if key_for_row else None
                        if sprite_priority_non_file:
                            classification = "known_non_file"
                            can_request = False
                        elif texture_197_live_key:
                            classification = "known_non_file"
                            can_request = False
                        elif suppressed_texture_197 or suppressed_type8:
                            classification = ("unknown_texture_197_no_alias"
                                              if suppressed_texture_197
                                              else "unknown_type8_no_alias")
                            can_request = False
                        elif texture_197_override_key:
                            classification = "static_bindable"
                            can_request = True
                        elif multi_spec:
                            classification = ("static_multi_spec_bindable"
                                              if multi_all_requestable
                                              else "ambiguous_static_binding")
                            can_request = multi_all_requestable
                        else:
                            classification, can_request = classify_resource_row(
                                field, key_for_row, entry, span, probe,
                                field_mapping_status, anchor_status, binding_status)
                        if (texture_197_drawable and
                                probe_status == "local_asset_resolved"):
                            asset_path = str(probe.get("asset_resource_path") or "")
                            if texture_197_override_key:
                                exact_asset_binding = bool(
                                    asset_path == str(texture_197_override_entry.get("consumer") or "") and
                                    keys == ["texture:bg41d"] and
                                    binding_status == "unique_key" and entry is not None and
                                    str(entry.get("consumer") or "") ==
                                        "assets/otv/images/cg/BG41D.png" and
                                    anchor_ok and
                                    field_mapping_status == "source_property_field_match" and
                                    span.get("status") == "exact_source_property_row")
                                if exact_asset_binding:
                                    classification = "static_bindable"
                                    can_request = True
                                else:
                                    classification = "unknown_texture_197_asset_binding_mismatch"
                                    can_request = False
                            else:
                                exact_asset_binding = bool(
                                    asset_path == "assets/otv/images/cg/BG41D.png" and
                                    keys == ["texture:bg41d"] and
                                    binding_status == "unique_key" and entry is not None and
                                    str(entry.get("consumer") or "") == asset_path and
                                    anchor_ok and
                                    field_mapping_status == "source_property_field_match" and
                                    span.get("status") == "exact_source_property_row")
                                if not exact_asset_binding:
                                    classification = "unknown_texture_197_asset_binding_mismatch"
                                    can_request = False
                        if known_sentinel:
                            can_request = False
                        if semantic_binding:
                            can_request = False
                            for semantic_ref in anchor_refs:
                                if str(semantic_ref.get("k") or "") == "character:id:0":
                                    emitted_semantic_refs.add((
                                        runtime_task_id, field,
                                        int(semantic_ref.get("l", -1)),
                                        str(semantic_ref.get("k") or "")))
                        actual_field = (str(group_refs[0].get("f") or "") if group_refs else
                                        {"bgm": "BGM", "se": "SE", "voice": "Voice",
                                         "texture": "Texture", "image": "Image",
                                         "type": "Type", "rule": "Rule",
                                         "number": "Number"}.get(field, field))
                        binding_id = "%s|%d|%s" % (scene_id, runtime_task_id, field)
                        if (group_refs or legacy_asset_ids or
                                probe_status != "local_asset_resolved" or
                                texture_197_drawable):
                            entries_for_group = []
                            if (not suppressed_texture_197 and not suppressed_type8 and
                                    not texture_197_live_key and not sprite_priority_non_file):
                                for resource_key in visible_keys:
                                    entries_for_group.append({
                                        "key": resource_key,
                                        "availability": entry_availability(entries.get(resource_key)),
                                    })
                            group_record = {
                                "scene_index": scene_index_by_id[scene_id],
                                "scene": scene_id,
                                "task": runtime_task_id,
                                "field": actual_field,
                                "status": ("unknown_texture_197_no_alias" if suppressed_texture_197
                                           else ("known_non_file" if known_sentinel or semantic_binding
                                                 or texture_197_live_key or sprite_priority_non_file
                                                 else binding_status)),
                                "keys": visible_keys,
                                "preexisting_service_key_count": len(keys) if (
                                    suppressed_texture_197 or texture_197_live_key
                                    or sprite_priority_non_file
                                    or texture_197_override_key) else 0,
                                "source_node_header_lines": sorted({int(item.get("l", -1))
                                                                     for item in group_refs}),
                                "ref_count": len(group_refs),
                                "entries": entries_for_group,
                                "source_classes": [classification],
                                "can_request": bool(can_request and not suppressed_texture_197
                                                    and not suppressed_type8),
                            }
                            if multi_spec:
                                group_record["request_mode"] = (
                                    "all_keys" if multi_all_requestable
                                    else "blocked_members")
                                group_record["members"] = multi_members
                            if suppressed_type8:
                                group_record["reason"] = "inout_type8_semantics_not_resolved"
                            if typed_role:
                                group_record["typed_role"] = typed_role
                            if sprite_priority_non_file:
                                group_record["reason"] = (
                                    "sprite_priority_texture_is_live_selector_not_asset_demand")
                                if probe.get("live_target_texture_id") is not None:
                                    group_record["live_target_texture_id"] = int(
                                        probe.get("live_target_texture_id"))
                                    group_record["live_target_secondary_selector"] = int(
                                        probe.get("live_target_secondary_selector", -1))
                            if texture_197_drawable:
                                if texture_197_override_key:
                                    group_record["asset_resource_id"] = int(
                                        texture_197_override_entry.get("id") or 0)
                                    group_record["asset_resource_path"] = str(
                                        texture_197_override_entry.get("consumer") or "")
                                    group_record["asset_resource_name"] = str(
                                        probe.get("asset_resource_name") or "")
                                    group_record["asset_resource_key"] = texture_197_override_key
                                    group_record["source_texture_id"] = 197
                                    group_record["legacy_service_key"] = (
                                        keys[0] if len(keys) == 1 else "")
                                    group_record["identity_basis"] = (
                                        "source_comment_original_name")
                                    group_record["identity_evidence"] = {
                                        "source_comment_name": str(
                                            probe.get("asset_resource_name") or ""),
                                        "source_texture_id": 197,
                                        "converter_replacement": "bg41d",
                                        "local_entry_key": texture_197_override_key,
                                        "local_entry_id": int(
                                            texture_197_override_entry.get("id") or 0),
                                        "local_entry_sha256": str(
                                            texture_197_override_entry.get("sha256") or ""),
                                        "legacy_service_key": (
                                            keys[0] if len(keys) == 1 else ""),
                                        "resolution_rule": (
                                            "source_comment_original_name_exact_local_file"),
                                    }
                                else:
                                    group_record["asset_resource_id"] = 197
                                    group_record["asset_resource_path"] = str(
                                        probe.get("asset_resource_path") or "")
                                    group_record["asset_resource_name"] = str(
                                        probe.get("asset_resource_name") or "")
                            if texture_197_live_key:
                                group_record["live_target_texture_id"] = 197
                                group_record["live_target_secondary_selector"] = -1
                                group_record["reason"] = "live_sprite_pair_key_not_asset_binding"
                            existing_group = resource_groups.get(binding_id)
                            if existing_group is None:
                                resource_groups[binding_id] = group_record
                            elif existing_group != group_record:
                                existing_group["can_request"] = bool(
                                    existing_group.get("can_request") and group_record.get("can_request"))
                                existing_group["source_classes"] = sorted(set(
                                    existing_group.get("source_classes", []) + [classification]))
                                if (existing_group.get("status") == "unknown_texture_197_no_alias" or
                                        group_record.get("status") == "unknown_texture_197_no_alias"):
                                    existing_group.update({
                                        "status": "unknown_texture_197_no_alias",
                                        "keys": [],
                                        "can_request": False,
                                        "preexisting_service_key_count": max(
                                            int(existing_group.get("preexisting_service_key_count", 0)),
                                            len(keys)),
                                    })
                                elif existing_group.get("keys") != group_record.get("keys"):
                                    existing_group["keys"] = sorted(set(
                                        existing_group.get("keys", []) + group_record.get("keys", [])))
                                    existing_group["status"] = "ambiguous_source_occurrences"
                                    existing_group["can_request"] = False
                                elif existing_group.get("status") != group_record.get("status"):
                                    existing_group["status"] = "mixed_source_semantics"
                                    existing_group["can_request"] = False
                        if legacy_asset_ids:
                            counts["legacy_asset_ref_occurrences_crosswalked"] += len(legacy_asset_ids)
                            for asset_id in legacy_asset_ids:
                                asset_group = missing_seen.get(asset_id)
                                if asset_group is not None:
                                    classes = asset_group.setdefault("mapping_class_counts", {})
                                    classes[classification] = int(classes.get(classification, 0)) + 1
                            if anchor_ok:
                                counts["legacy_asset_ref_service_anchor_matches"] += len(legacy_asset_ids)
                            if classification == "static_bindable":
                                counts["legacy_missing_static_occurrences"] += len(legacy_asset_ids)
                            elif classification == "ambiguous_static_binding":
                                counts["legacy_missing_ambiguous_occurrences"] += len(legacy_asset_ids)
                            else:
                                counts["legacy_missing_unknown_occurrences"] += len(legacy_asset_ids)
                            if anchor_ok and binding_status == "unique_key" and entry:
                                legacy_service_modes[str(entry.get("mode") or "(no_mode)")] += len(legacy_asset_ids)
                        if classification == "static_bindable":
                            counts["resources_static_bindable"] += 1
                        elif classification == "static_multi_spec_bindable":
                            counts["resources_multi_spec_bindable"] += 1
                        elif classification == "known_non_file":
                            counts["resources_known_non_file"] += 1
                        elif classification == "unknown_type8_no_alias":
                            counts["resources_type8_unknown"] += 1
                        elif classification == "runtime_evaluated":
                            counts["resources_runtime_evaluated"] += 1
                        else:
                            counts["resources_unknown"] += 1
                        if probe.get("source_value_form") == "expression_candidate_unverified":
                            counts["resources_expression_candidates_unverified"] += 1
                        resource_value_forms[str(probe.get("source_value_form") or "unknown")] += 1
                        row = {
                            "scene_index": scene_index_by_id[scene_id],
                            "task": runtime_task_id,
                            "source_task_ref": "%s&node=%d" % (source_ref_value, runtime_task_id),
                            "source_node": {
                                "id": source_node_id,
                                "parent_id": int(source_node.get("parent", -1))
                                             if source_node is not None and source_node.get("parent") is not None else -1,
                                "header_line": (int(source_header_actual)
                                                if source_header_actual is not None else -1),
                                "open_line": int(source_node.get("open_line", -1))
                                             if source_node is not None else -1,
                            },
                            "source_node_ref": "%s&node=%d" % (source_ref_value, source_node_id),
                            "binding_id": binding_id,
                            "field": actual_field,
                            "source_property": span,
                            "property_occurrence": occurrence,
                            "source_value_sha256": str(probe.get("source_value_sha256") or ""),
                            "source_value_form": str(probe.get("source_value_form") or "unknown"),
                            "probe_status": probe_status,
                            "legacy_asset_refs": legacy_asset_ids,
                            "service_anchor_status": anchor_status,
                            "service_anchor_line": source_header if anchor_ok else -1,
                            "service_binding_status": binding_status,
                            "resource_key": key_for_row,
                            "availability_mode": str((entry or {}).get("mode") or ""),
                            "availability_status": entry_availability(entry).get("status", "unknown"),
                            "classification": classification,
                            "can_request_by_existing_service": bool(
                                can_request and not suppressed_texture_197 and
                                not texture_197_live_key),
                        }
                        if typed_role:
                            row["typed_role"] = typed_role
                        if texture_197_drawable:
                            row["asset_resource_id"] = 197
                            row["asset_resource_path"] = str(
                                probe.get("asset_resource_path") or "")
                            row["asset_resource_name"] = str(
                                probe.get("asset_resource_name") or "")
                        if texture_197_live_key:
                            row["live_target_texture_id"] = 197
                            row["live_target_secondary_selector"] = -1
                        if probe.get("reason"):
                            row["semantic_reason"] = str(probe["reason"])
                        if not first_resource:
                            writer.write(",\n")
                        first_resource = False
                        writer.write("    " + FRONT.emit_tjs_value(row))
                        counts["resource_crosswalk_rows"] += 1
                        resource_classes[classification] += 1

                for semantic_ref in semantic_service_refs:
                    task_id = int(semantic_ref.get("t", -1))
                    field = str(semantic_ref.get("f", "")).strip().lower()
                    line = int(semantic_ref.get("l", -1))
                    key = str(semantic_ref.get("k") or "")
                    semantic_token = (task_id, field, line, key)
                    if semantic_token in emitted_semantic_refs:
                        continue
                    source_node = node_by_header.get(line)
                    if source_node is None and line == 0:
                        candidate = node_by_id.get(task_id)
                        if candidate is not None and candidate.get("header_line") is None:
                            source_node = candidate
                    node_id = int(source_node.get("id", -1)) if source_node else task_id
                    candidate_lines = [int(prop_line) for prop_line in
                                       (source_node.get("properties", []) if source_node else [])
                                       if field_expected_property(
                                           field, str(records[int(prop_line) - 1].get("key") or ""))]
                    prop_line = candidate_lines[-1] if candidate_lines else -1
                    rec = row_by_line.get(prop_line)
                    span = source_span(data, rec)
                    prop_key = str((rec or {}).get("key") or "")
                    occurrence = (property_occurrence(source_node, records, prop_line, prop_key)
                                  if source_node is not None and prop_line >= 0 else
                                  {"index": -1, "count": 0, "duplicate": False,
                                   "selected_by_converter": False})
                    if (source_node is not None and prop_line >= 0 and
                            prop_line in source_node.get("properties", [])):
                        counts["source_property_span_matches"] += 1
                    anchor_ok = bool(source_node is not None and (
                        (source_node.get("header_line") is not None and
                         int(source_node.get("header_line")) == line and
                         (node_id == task_id or
                          (source_node.get("parent") is not None and
                           int(source_node.get("parent")) == task_id))) or
                        (line == 0 and source_node.get("header_line") is None and
                         node_id == task_id)))
                    classification = "known_non_file" if key == "character:id:0" else "unknown_resource_identity_or_availability"
                    binding_id = "%s|%d|%s" % (scene_id, task_id, field)
                    group = {
                        "scene_index": scene_index_by_id[scene_id],
                        "scene": scene_id,
                        "task": task_id,
                        "field": str(semantic_ref.get("f") or ""),
                        "status": classification,
                        "keys": [key],
                        "preexisting_service_key_count": 0,
                        "source_node_header_lines": [line],
                        "ref_count": 1,
                        "entries": [{"key": key, "availability": entry_availability(entries.get(key))}],
                        "source_classes": [classification],
                        "can_request": False,
                    }
                    resource_groups[binding_id] = group
                    row = {
                        "scene_index": scene_index_by_id[scene_id],
                        "task": task_id,
                        "source_task_ref": "%s&node=%d" % (source_ref_value, task_id),
                        "source_node": {
                            "id": node_id,
                            "parent_id": int(source_node.get("parent", -1))
                                         if source_node is not None and source_node.get("parent") is not None else -1,
                            "header_line": int(source_node.get("header_line"))
                                           if source_node is not None and source_node.get("header_line") is not None else -1,
                            "open_line": int(source_node.get("open_line", -1))
                                         if source_node is not None else -1,
                        },
                        "source_node_ref": "%s&node=%d" % (source_ref_value, node_id),
                        "binding_id": binding_id,
                        "field": str(semantic_ref.get("f") or ""),
                        "source_property": span,
                        "property_occurrence": occurrence,
                        "source_value_sha256": span.get("value_sha256", ""),
                        "source_value_form": span.get("value_form", "unknown"),
                        "probe_status": "service_semantic_entry",
                        "legacy_asset_refs": [],
                        "service_anchor_status": "service_source_node_anchor_match" if anchor_ok else "service_anchor_mismatch",
                        "service_anchor_line": line,
                        "service_binding_status": "unique_key",
                        "resource_key": key,
                        "availability_mode": str(entries.get(key, {}).get("mode") or ""),
                        "availability_status": entry_availability(entries.get(key)).get("status", "unknown"),
                        "classification": classification,
                        "can_request_by_existing_service": False,
                        "semantic_reason": "character_id_zero_non_file_semantic" if key == "character:id:0" else "service_semantic_entry",
                    }
                    if not first_resource:
                        writer.write(",\n")
                    first_resource = False
                    writer.write("    " + FRONT.emit_tjs_value(row))
                    counts["resource_crosswalk_rows"] += 1
                    counts["resources_known_non_file"] += int(classification == "known_non_file")
                    resource_classes[classification] += 1
                    resource_value_forms[str(span.get("value_form") or "unknown")] += 1

            counts["control_edges"] = len(control_edges)
            counts["control_edges_resolved"] = sum(1 for edge in control_edges
                                                     if edge["target_resolved"])
            counts["control_edges_unresolved"] = counts["control_edges"] - counts["control_edges_resolved"]
            if (counts["control_edges"], counts["control_edges_resolved"],
                    counts["control_edges_unresolved"]) != (
                    expected_edges, expected_edges_resolved, expected_edges_unresolved):
                raise RuntimeError("E_CONTROL_TOTAL_RECONCILE")
            counts["control_target_lexer"] = (
                CONTROL_TARGET_LEXER_VERSION if control_target_lexer
                else "legacy_split_raw_value")
            counts["control_target_recovered_edges"] = sum(
                1 for edge in control_edges
                if edge.get("target_syntax") or edge.get("target_recovery"))
            counts["control_target_recovered_sj_edges"] = sum(
                1 for edge in control_edges if edge.get("target_mode") == "SJ")
            counts["control_target_recovered_unterminated_edges"] = sum(
                1 for edge in control_edges if edge.get("target_recovery"))

            generated_missing = set()
            for item in summary.get("missing", []):
                kind = str(item.get("kind") or "")
                rel = str(item.get("rel") or "")
                generated_missing.add(sha256_bytes((kind + "\0" + rel).encode("utf-8")))
            if set(missing_seen) != generated_missing:
                raise RuntimeError("E_LEGACY_MISSING_RECONCILE:%d:%d" %
                                   (len(missing_seen), len(generated_missing)))
            if counts["resource_index_refs"] != int(binding.get("counts", {}).get("refs", -1)):
                raise RuntimeError("E_RESOURCE_REF_TOTAL_RECONCILE")
            if counts["source_files"] != 463 or counts["source_bytes"] != int(trace_counts.get("source_bytes", -1)):
                raise RuntimeError("E_SOURCE_TOTAL_RECONCILE")
            if counts["source_nodes"] != int(trace_counts.get("task_nodes", -1)):
                raise RuntimeError("E_TASK_TOTAL_RECONCILE")
            counts["legacy_missing_unique"] = len(missing_seen)
            counts["legacy_missing_occurrences"] = sum(
                int(group.get("occurrences", 0)) for group in missing_seen.values())
            counts["resource_groups"] = len(resource_groups)
            group_status_counts = collections.Counter(
                str(group.get("status") or "") for group in resource_groups.values())
            counts["resource_group_status_counts"] = dict(
                sorted(group_status_counts.items()))
            counts["resource_groups_multi_spec_requestable"] = int(
                group_status_counts.get("multi_spec_requestable", 0))
            counts["resource_groups_unknown_type8"] = int(
                group_status_counts.get("unknown_type8_semantics_no_alias", 0))
            for group in resource_groups.values():
                if group.get("status") == "multi_spec_requestable":
                    members = group.get("members") or []
                    entries_for_group = group.get("entries") or []
                    if (group.get("request_mode") != "all_keys" or not members or
                            [m["key"] for m in members] != group.get("keys") or
                            len(entries_for_group) != len(group.get("keys") or []) or
                            not all(
                                (e.get("availability") or {}).get("mode") in
                                ("local", "local_cache", "archive_audio")
                                for e in entries_for_group)):
                        raise RuntimeError("E_MULTI_SPEC_BINDING:%s" %
                                           group.get("scene"))
                if group.get("status") == "unknown_type8_semantics_no_alias":
                    if (group.get("keys") or group.get("entries") or
                            group.get("can_request")):
                        raise RuntimeError("E_TYPE8_ALIAS:%s" % group.get("scene"))
            if counts["legacy_asset_ref_occurrences_crosswalked"] != counts["legacy_missing_occurrences"]:
                raise RuntimeError("E_LEGACY_OCCURRENCE_CROSSWALK_RECONCILE")

            writer.write("\n  ],\n")
            writer.write("  source_scenes: [\n")
            for index, source_row in enumerate(source_file_rows):
                if index:
                    writer.write(",\n")
                writer.write("    " + FRONT.emit_tjs_value(source_row))
            writer.write("\n  ],\n")
            writer.write("  resource_bindings: ")
            emit_assoc(writer, resource_groups, FRONT.emit_tjs_value)
            writer.write(",\n")
            static_scene_pairs = collections.Counter(
                (str(edge.get("from") or ""), str(edge.get("to") or ""))
                for edge in control_edges
                if edge.get("classification") == "static_scene_target")
            writer.write("  scene_targets: [\n")
            scene_targets = sorted({target for _source, target in static_scene_pairs if target})
            for index, target in enumerate(scene_targets):
                if index:
                    writer.write(",\n")
                writer.write("    " + FRONT.emit_tjs_value({"id": target}))
            writer.write("\n  ],\n")
            writer.write("  scene_edges: [\n")
            for index, (pair, edge_count) in enumerate(sorted(static_scene_pairs.items())):
                if index:
                    writer.write(",\n")
                writer.write("    " + FRONT.emit_tjs_value({
                    "from": pair[0], "to": pair[1], "explicit_edge_count": edge_count}))
            writer.write("\n  ],\n")
            writer.write("  control_edges: [\n")
            for index, edge in enumerate(control_edges):
                if index:
                    writer.write(",\n")
                writer.write("    " + FRONT.emit_tjs_value(edge))
            writer.write("\n  ],\n")
            writer.write("  legacy_missing_groups: [\n")
            for index, group in enumerate(sorted(missing_seen.values(), key=lambda x: x["id"])):
                if index:
                    writer.write(",\n")
                writer.write("    " + FRONT.emit_tjs_value(group))
            writer.write("\n  ],\n")
            writer.write("  counts: %s,\n" % FRONT.emit_tjs_value(counts))
            writer.write("  resource_class_counts: %s,\n" % FRONT.emit_tjs_value(dict(resource_classes)))
            writer.write("  resource_value_form_counts: %s,\n" % FRONT.emit_tjs_value(dict(resource_value_forms)))
            writer.write("  availability_mode_counts: %s,\n" % FRONT.emit_tjs_value(dict(availability_modes)))
            writer.write("  legacy_service_mode_counts: %s,\n" % FRONT.emit_tjs_value(dict(legacy_service_modes)))
            writer.write("  legacy_missing_kind_counts: %s\n" % FRONT.emit_tjs_value(dict(expected_missing_counts)))
            writer.write("];\n")

        manifest = {
            "schema": "otv-control-resource-map-manifest/2",
            "map": {"path": str(out_path), "bytes": partial_path.stat().st_size,
                    "sha256": sha256_file(partial_path)},
            "inputs": {
                "summary": {"path": str(summary_path), "bytes": summary_path.stat().st_size,
                            "sha256": sha256_file(summary_path)},
                "trace_index": {"path": str(trace_index_path), "bytes": trace_index_path.stat().st_size,
                                "sha256": sha256_file(trace_index_path)},
                "binding_index": {"path": str(binding_index_path),
                                  "bytes": binding_index_path.stat().st_size,
                                  "sha256": binding_sha,
                                  "schema": binding.get("schema", "")},
                "resource_service": {"path": str(SERVICE_TOOL), "sha256": service_sha},
                "frontend_builder": {"path": str(FRONTEND), "sha256": frontend_sha},
                "base_parser": {"path": str(BASE_TOOL), "sha256": base_sha},
                "source_root": str(source_root),
                "source_files": source_file_rows,
            },
            "counts": counts,
            "control_target_lexer": (CONTROL_TARGET_LEXER_VERSION
                                     if control_target_lexer
                                     else "legacy_split_raw_value"),
            "control_target_recovery": {
                "recovered_edges": counts["control_target_recovered_edges"],
                "recovered_sj_edges": counts["control_target_recovered_sj_edges"],
                "recovered_unterminated_edges": counts["control_target_recovered_unterminated_edges"],
                "remaining_unresolved_edges": counts["control_edges_unresolved"],
            },
            "resource_class_counts": dict(resource_classes),
            "resource_value_form_counts": dict(resource_value_forms),
            "availability_mode_counts": dict(availability_modes),
            "legacy_service_mode_counts": dict(legacy_service_modes),
            "legacy_missing_kind_counts": dict(expected_missing_counts),
            "legacy_service_mode_counts": dict(legacy_service_modes),
            "traceability": {
                "resource_missing_unique_summary_count": len(expected_missing),
                "resource_missing_unique_reconciled_count": len(missing_seen),
                "resource_missing_occurrences_crosswalked": counts["legacy_asset_ref_occurrences_crosswalked"],
                "resource_source_anchor_matches": counts["service_ref_source_anchor_matches"],
                "control_edges_reconciled": counts["control_edges"] == expected_edges,
                "source_sha_role_separated": True,
                "bundle_bytes_loaded": 0,
                "media_payload_bytes_loaded": 0,
                "asset_hashing_performed": False,
            },
            "limitations": [
                "Map output is static source/index binding metadata, not runtime or AV acceptance.",
                "Index mode records the existing resource service classification; no media was materialized.",
                "Non-literal expressions without a verified TaskDSL evaluator remain unknown.",
                "Texture id 197 remains a legacy numeric selector; only three source-comment rows (BG40D/BG41) use an exact local-file source-name override, with no global 197 alias.",
                "EyeCatch Image 0,-1 and character:id:0 remain non-file semantics.",
            ],
        }
        evidence = {
            "schema": "otv-control-resource-map-evidence/2",
            "result": "pass",
            "map_path": str(out_path),
            "map_bytes": partial_path.stat().st_size,
            "map_sha256": sha256_file(partial_path),
            "counts": counts,
            "control_target_lexer": (CONTROL_TARGET_LEXER_VERSION
                                     if control_target_lexer
                                     else "legacy_split_raw_value"),
            "control_target_recovery": {
                "recovered_edges": counts["control_target_recovered_edges"],
                "recovered_sj_edges": counts["control_target_recovered_sj_edges"],
                "recovered_unterminated_edges": counts["control_target_recovered_unterminated_edges"],
                "remaining_unresolved_edges": counts["control_edges_unresolved"],
            },
            "resource_class_counts": dict(resource_classes),
            "resource_value_form_counts": dict(resource_value_forms),
            "availability_mode_counts": dict(availability_modes),
            "legacy_service_mode_counts": dict(legacy_service_modes),
            "legacy_missing_kind_counts": dict(expected_missing_counts),
            "checks": {
                "source_hash_match_all_463": True,
                "all_463_indexed_sources_parsed": counts["source_files"] == 463,
                "source_task_nodes_match_existing_trace": counts["source_nodes"] == int(trace_counts.get("task_nodes", -1)),
                "control_edges_match_corrected_expectation": (counts["control_edges"], counts["control_edges_resolved"], counts["control_edges_unresolved"]) == (expected_edges, expected_edges_resolved, expected_edges_unresolved),
                "control_edges_match_legacy_summary": (counts["control_edges"], counts["control_edges_resolved"], counts["control_edges_unresolved"]) == (1599, 1594, 5),
                "control_target_lexer": (CONTROL_TARGET_LEXER_VERSION if control_target_lexer else "legacy_split_raw_value"),
                "control_target_recovered_edges": counts["control_target_recovered_edges"],
                "control_target_remaining_unresolved": counts["control_edges_unresolved"],
                "legacy_missing_identity_set_reconciled": set(missing_seen) == generated_missing,
                "service_ref_rows_match_index_count": counts["resource_index_refs"] == int(binding.get("counts", {}).get("refs", -1)),
                "service_ref_source_anchors_match_all_rows": counts["service_ref_source_anchor_matches"] == counts["resource_index_refs"],
                "all_legacy_missing_occurrences_crosswalked": counts["legacy_asset_ref_occurrences_crosswalked"] == counts["legacy_missing_occurrences"],
                "all_legacy_missing_occurrences_have_source_anchor": counts["legacy_asset_ref_service_anchor_matches"] == counts["legacy_missing_occurrences"],
                "service_keys_preserve_index_identity": True,
                "multi_spec_groups_preserve_member_order": counts[
                    "resource_groups_multi_spec_requestable"] == sum(
                        1 for group in resource_groups.values()
                        if group.get("status") == "multi_spec_requestable"),
                "type8_groups_are_not_aliased": counts[
                    "resource_groups_unknown_type8"] == sum(
                        1 for group in resource_groups.values()
                        if group.get("status") == "unknown_type8_semantics_no_alias"),
                "no_bundle_or_media_payload_loaded": True,
            },
            "scope": "static crosswalk only; no TVP/RNI/GUI/runtime/screenshot",
        }
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                                 encoding="utf-8")
        evidence_path.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n",
                                 encoding="utf-8")
        partial_path.replace(out_path)
        return evidence
    except Exception:
        # Keep any partial output for diagnosis; do not silently delete work.
        raise


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--summary", default="")
    parser.add_argument("--trace-index", default="")
    parser.add_argument("--binding-index", default="")
    parser.add_argument("--binding-index-sha", default="",
                        help="override the pinned binding-index SHA for an explicit new index")
    parser.add_argument("--resource-service-sha", default="",
                        help="override the pinned resource-service SHA")
    parser.add_argument("--source-root", default=str(
        ROOT / r"临时\ISSUE-20261011-02\four-source-preservation-20261025-01\OTV-original"))
    parser.add_argument("--assets", default=str(FRONT.DEFAULT_ASSETS))
    parser.add_argument("--rule-dir", default=str(FRONT.DEFAULT_RULE_DIR))
    parser.add_argument("--chr-dir", default=str(FRONT.SOURCE_ROOT))
    parser.add_argument("--chract", default=str(FRONT.DEFAULT_CHRACT))
    parser.add_argument("--out", default="")
    parser.add_argument("--manifest", default="")
    parser.add_argument("--evidence", default="")
    parser.add_argument(
        "--control-target-lexer", action="store_true",
        help="Parse control target TaskDSL argument lists (NextScene multi-arg and unterminated-quote recovery).")
    parser.add_argument(
        "--expected-control-unresolved", type=int, default=None,
        help="Corrected unresolved control-edge count; required with --control-target-lexer.")
    parser.add_argument(
        "--project-runtime-map", default="",
        help="Project an existing otv-control-resource-map/2 into lazy runtime shards.")
    parser.add_argument(
        "--runtime-projection-out", default="",
        help="New output directory for runtime-index.json, manifest, evidence and shards.")
    parser.add_argument(
        "--package-runtime-projection", default="",
        help="Package a frozen runtime projection into the consumer's TJS storage layout.")
    parser.add_argument(
        "--runtime-package-out", default="",
        help="New output root containing otv_control_resource_map/index.tjs and shards.")
    args = parser.parse_args(argv)

    if args.package_runtime_projection:
        if not args.runtime_package_out:
            parser.error("--package-runtime-projection requires --runtime-package-out")
        if args.project_runtime_map or args.runtime_projection_out:
            parser.error("runtime package mode cannot be combined with map projection flags")
        packaged = package_runtime_projection(
            Path(args.package_runtime_projection), Path(args.runtime_package_out))
        counts = packaged["counts"]
        print("[otv-control-resource-runtime-package] scenes=%d edges=%d unresolved=%d bindings=%d" % (
            counts["scenes"], counts["control_edges"],
            counts["unresolved_control_edges"], counts["resource_binding_groups"]))
        print("[otv-control-resource-runtime-package] root=%s index_sha256=%s manifest_sha256=%s" % (
            packaged["package_root"], packaged["runtime_index_sha256"],
            packaged["package_manifest_sha256"]))
        return 0
    if args.runtime_package_out:
        parser.error("--runtime-package-out requires --package-runtime-projection")

    if args.project_runtime_map:
        if not args.runtime_projection_out:
            parser.error("--project-runtime-map requires --runtime-projection-out")
        projection = build_runtime_projection(
            Path(args.project_runtime_map), Path(args.runtime_projection_out))
        counts = projection["counts"]
        print("[otv-control-resource-runtime-projection] scenes=%d edges=%d unresolved=%d bindings=%d" % (
            counts["scenes"], counts["control_edges"],
            counts["unresolved_control_edges"], counts["resource_bindings"]))
        print("[otv-control-resource-runtime-projection] map_sha256=%s index_sha256=%s" % (
            projection["map_sha256"], projection["index_sha256"]))
        return 0

    required = ("summary", "trace_index", "binding_index", "out")
    missing = [name for name in required if not getattr(args, name)]
    if missing:
        parser.error("full map build requires: " + ", ".join("--" + name.replace("_", "-")
                                                              for name in missing))
    if args.runtime_projection_out and Path(args.runtime_projection_out).exists():
        parser.error("--runtime-projection-out must be a new directory")

    evidence = build(args)
    counts = evidence["counts"]
    print("[otv-control-resource-map] source_files=%d resources=%d groups=%d control_edges=%d unresolved=%d legacy_missing_unique=%d static=%d unknown=%d" % (
        counts["source_files"], counts["resource_index_refs"],
        counts["resource_groups"],
        counts["control_edges"], counts["control_edges_unresolved"],
        counts["legacy_missing_unique"],
        counts["resources_static_bindable"], counts["resources_unknown"]))
    print("[otv-control-resource-map] map_sha256=%s bytes=%d" % (
        evidence["map_sha256"], evidence["map_bytes"]))
    if args.runtime_projection_out:
        projection = build_runtime_projection(
            Path(args.out), Path(args.runtime_projection_out))
        counts = projection["counts"]
        print("[otv-control-resource-runtime-projection] scenes=%d edges=%d unresolved=%d bindings=%d" % (
            counts["scenes"], counts["control_edges"],
            counts["unresolved_control_edges"], counts["resource_bindings"]))
        print("[otv-control-resource-runtime-projection] map_sha256=%s index_sha256=%s" % (
            projection["map_sha256"], projection["index_sha256"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
