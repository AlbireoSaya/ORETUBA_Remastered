#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OTA bulk resource reference mapper.

Reads resource-like references out of the already-built source bundles and
maps them onto the existing local caches only:

  * `资源组\\krkr素材库\\ota\\_清单.json` (archive -> exported entry inventory)
  * the files that inventory already exported under `资源组\\krkr素材库\\ota\\`
  * the existing frontend `build\\game\\story_assets\\` files

It never re-decodes an archive, never copies an asset, and never prints source
text.  References are classified into static-resolved, static-missing,
unsupported-consumer and dynamic-expression buckets so a missing file is not
silently treated as a success.
"""
from __future__ import annotations

import hashlib
import argparse
import json
import os
import re
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from ota_bulk_adapter import (
    ARCHIVE_BY_CATEGORY,
    OTA_ASSET_ROOT,
    OTA_INVENTORY,
    STORY_ASSETS,
    sha256_file,
)

SCHEMA = 'ota-bulk-resource-manifest/1'
EXPLICIT_REF = re.compile(
    r'^(PIC|CHR|SYS|SE|BGM|VOICE|MOVIE|DATA)[\\/]([^\\/]+)$', re.IGNORECASE)
SPRITE_REF = re.compile(r'^([A-Za-z]{2,4})_?(\d{2,3})([A-Za-z]?)$')
VOICE_REF = re.compile(r'^([A-Za-z]{2,4})(\d{3,5})$')
ONE_LETTER_RESOURCE_REF = re.compile(r'^([A-Za-z])(\d{3,5})([A-Za-z]?)$')
ASSET_NAME = re.compile(r'^[A-Za-z0-9_./\\-]+$')

FRONTEND_PATTERNS = {
    'PIC': ('bg__%s.jpg', 'bg__%s.png', 'bg__ota_%s.jpg', 'bg__ota_%s.png'),
    'CHR': ('chr__%s.png', 'chr__ota_%s.png'),
    'SE': ('se__%s.ogg', 'se__ota_%s.ogg'),
    'BGM': ('bgm__%s.ogg', 'bgm__ota_%s.ogg'),
    'VOICE': ('vo__%s.ogg', 'vo__ota_%s.ogg'),
    'SYS': ('sys__%s.png', 'sys__ota_%s.png'),
}


def _sha_cached(path: str, cache: Dict[str, Any]) -> Dict[str, Any]:
    key = os.path.normcase(os.path.abspath(path))
    row = cache.get(key)
    if row is None:
        row = {
            'path': path,
            'sha256': sha256_file(path),
            'bytes': os.path.getsize(path),
        }
        cache[key] = row
    return row


class Inventory:
    def __init__(self, path: str = OTA_INVENTORY):
        with open(path, 'r', encoding='utf-8') as handle:
            payload = json.load(handle)
        self.path = path
        self.sha256 = sha256_file(path)
        self.entries = payload.get('entries') or []
        self.by_archive: Dict[str, Dict[str, Dict[str, Any]]] = {}
        self.archive_counts: Dict[str, int] = {}
        for entry in self.entries:
            archive = str(entry.get('archive') or '')
            name = str(entry.get('orig_name') or '').lower()
            if not archive or not name:
                continue
            self.by_archive.setdefault(archive, {})[name] = entry
            self.archive_counts[archive] = self.archive_counts.get(archive, 0) + 1
        self.asset_root = OTA_ASSET_ROOT

    def lookup(self, archive: str, entry_name: str) -> Optional[Dict[str, Any]]:
        return self.by_archive.get(archive, {}).get(entry_name.lower())


class StoryIndex:
    def __init__(self, root: str = STORY_ASSETS):
        self.root = root
        self.by_name: Dict[str, str] = {}
        if os.path.isdir(root):
            for name in os.listdir(root):
                self.by_name.setdefault(name.lower(), name)
        self.count = len(self.by_name)

    def find(self, names: Sequence[str]) -> Optional[str]:
        for name in names:
            hit = self.by_name.get(name.lower())
            if hit is not None:
                return hit
        return None


def classify(text: str, inventory: Inventory) -> Optional[Tuple[str, str, str]]:
    """Return (category, entry_name, match_kind) or None.

    Resolution order is evidence driven: explicit archive path first, then an
    existing CHR sprite entry, then an existing VOICE entry, then the same two
    patterns as explicit missing candidates.
    """
    if not text or len(text) > 120:
        return None
    match = EXPLICIT_REF.match(text)
    if match:
        category = match.group(1).upper()
        entry = match.group(2)
        return category, entry, 'explicit_path'
    sprite = SPRITE_REF.match(text)
    if sprite:
        entry = text.lower() + '.elg'
        if inventory.lookup('CHR.LPK', entry) is not None:
            return 'CHR', entry, 'sprite_entry'
    voice = VOICE_REF.match(text)
    if voice:
        prefix = voice.group(1).lower()
        number = voice.group(2)
        for candidate in (prefix + number + '.ogg', prefix + '_' + number + '.ogg'):
            if inventory.lookup('VOICE.LPK', candidate) is not None:
                return 'VOICE', candidate, 'voice_entry'
    one_letter = ONE_LETTER_RESOURCE_REF.match(text)
    if one_letter:
        prefix, number, suffix = one_letter.groups()
        chr_entry = text.lower() + '.elg'
        chr_hit = inventory.lookup('CHR.LPK', chr_entry)
        voice_hits = []
        if not suffix:
            for candidate in (prefix.lower() + number + '.ogg',
                              prefix.lower() + '_' + number + '.ogg'):
                hit = inventory.lookup('VOICE.LPK', candidate)
                if hit is not None:
                    voice_hits.append((candidate, hit))
        if chr_hit is not None and not voice_hits:
            return 'CHR', chr_entry, 'sprite_entry_existing_one_letter'
        if voice_hits and chr_hit is None:
            return 'VOICE', str(voice_hits[0][1].get('orig_name') or voice_hits[0][0]), \
                'voice_entry_existing_one_letter'
    if sprite:
        return 'CHR', text.lower() + '.elg', 'sprite_candidate_missing'
    if voice:
        return 'VOICE', voice.group(1).lower() + voice.group(2) + '.ogg', \
            'voice_candidate_missing'
    return None


def frontend_names(category: str, entry_name: str) -> List[str]:
    stem = os.path.splitext(entry_name)[0]
    patterns = FRONTEND_PATTERNS.get(category, ())
    return [pattern % stem for pattern in patterns]


def _short_location(source_ref: str, record: Dict[str, Any],
                    item_index: int) -> Dict[str, Any]:
    return {
        'source_ref': source_ref,
        'record_offset': int(record.get('start') or 0),
        'ordinal': int(record.get('ordinal') or 0),
        'opcode': int(record.get('opcode') or 0),
        'item': item_index,
    }


def extract_occurrences(bundle: Dict[str, Any], source_ref: str,
                        inventory: Inventory) -> Dict[str, Any]:
    refs: Dict[Tuple[str, str], Dict[str, Any]] = {}
    expression_sites = 0
    expression_by_opcode: Dict[int, int] = {}
    expression_sources: Dict[str, int] = {}
    unresolved_conditions = 0
    unresolved_condition_by_tag: Dict[str, int] = {}
    unclassified = 0
    string_sites = 0
    for record in bundle.get('records') or []:
        opcode = int(record.get('opcode') or 0)
        condition = record.get('condition') or {}
        tag = str(condition.get('tag'))
        if tag != '1':
            if condition.get('expression') is None:
                unresolved_conditions += 1
                unresolved_condition_by_tag[tag] = \
                    unresolved_condition_by_tag.get(tag, 0) + 1
        for item_index, item in enumerate(record.get('items') or []):
            kind = item.get('kind')
            if kind == 'expression':
                expression_sites += 1
                expression_by_opcode[opcode] = \
                    expression_by_opcode.get(opcode, 0) + 1
                expression_sources[source_ref] = \
                    expression_sources.get(source_ref, 0) + 1
                continue
            if kind != 'string':
                continue
            string_sites += 1
            text = item.get('text') or ''
            classified = classify(text, inventory)
            if classified is None:
                if text and len(text) < 40 and ASSET_NAME.match(text):
                    unclassified += 1
                continue
            category, entry_name, match_kind = classified
            key = (category, entry_name.lower())
            row = refs.get(key)
            if row is None:
                row = {
                    'category': category,
                    'entry': entry_name,
                    'match_kind': match_kind,
                    'occurrences': 0,
                    'opcodes': {},
                    'locations': [],
                    'sources': set(),
                }
                refs[key] = row
            row['occurrences'] += 1
            row['opcodes'][opcode] = row['opcodes'].get(opcode, 0) + 1
            row['sources'].add(source_ref)
            if len(row['locations']) < 6:
                row['locations'].append(_short_location(source_ref, record,
                                                         item_index))
    return {
        'refs': refs,
        'string_sites': string_sites,
        'unclassified_ascii_strings': unclassified,
        'expression_sites': expression_sites,
        'expression_by_opcode': expression_by_opcode,
        'expression_sources': expression_sources,
        'unresolved_conditions': unresolved_conditions,
        'unresolved_condition_by_tag': unresolved_condition_by_tag,
    }


def resolve_refs(refs: Dict[Tuple[str, str], Dict[str, Any]],
                 inventory: Inventory, story: StoryIndex,
                 support_by_opcode: Dict[int, Dict[str, Any]],
                 hash_cache: Dict[str, Any]) -> Dict[str, Any]:
    rows: List[Dict[str, Any]] = []
    missing: List[Dict[str, Any]] = []
    for (category, key), raw in sorted(refs.items()):
        archive = ARCHIVE_BY_CATEGORY.get(category, '')
        entry = inventory.lookup(archive, raw['entry']) if archive else None
        opcodes = sorted(int(op) for op in raw['opcodes'])
        supported_opcodes = [op for op in opcodes
                             if support_by_opcode.get(op, {}).get('supported')]
        row: Dict[str, Any] = {
            'ref_id': category + ':' + key,
            'category': category,
            'entry': raw['entry'],
            'match_kind': raw['match_kind'],
            'occurrences': raw['occurrences'],
            'source_count': len(raw['sources']),
            'opcodes': opcodes,
            'opcode_occurrences': {str(op): raw['opcodes'][op]
                                   for op in opcodes},
            'locations': raw['locations'],
        }
        if entry is None:
            row.update({
                'archive': archive,
                'status': 'missing',
                'reason': 'ARCHIVE_ENTRY_NOT_FOUND',
                'support': 'missing',
            })
            missing.append(row)
            rows.append(row)
            continue
        asset_rel = str(entry.get('out_relpath') or '')
        asset_path = os.path.join(inventory.asset_root, asset_rel.replace('/', os.sep))
        asset_meta = None
        if asset_rel and os.path.isfile(asset_path):
            asset_meta = _sha_cached(asset_path, hash_cache)
        frontend = story.find(frontend_names(category, raw['entry']))
        frontend_meta = None
        if frontend:
            frontend_meta = _sha_cached(os.path.join(story.root, frontend),
                                        hash_cache)
        row.update({
            'archive': archive,
            'archive_entry': str(entry.get('orig_name') or ''),
            'archive_src_bytes': entry.get('src_bytes'),
            'archive_out_bytes': entry.get('out_bytes'),
            'archive_kind': entry.get('kind'),
            'ota_asset': asset_meta,
            'frontend_asset': frontend_meta,
            'status': ('resolved' if supported_opcodes
                       else 'resolved_unsupported'),
            'support': ('supported' if supported_opcodes else 'unsupported'),
            'supported_opcodes': supported_opcodes,
        })
        if asset_meta is None:
            row['status'] = 'missing'
            row['reason'] = 'EXPORTED_ASSET_NOT_FOUND'
            missing.append(row)
        rows.append(row)
    totals = {
        'refs_unique': len(rows),
        'occurrences': sum(row['occurrences'] for row in rows),
        'resolved': sum(1 for row in rows if row['status'] == 'resolved'),
        'resolved_unsupported': sum(
            1 for row in rows if row['status'] == 'resolved_unsupported'),
        'missing': sum(1 for row in rows if row['status'] == 'missing'),
        'with_frontend_asset': sum(1 for row in rows
                                   if row.get('frontend_asset')),
    }
    by_category: Dict[str, Dict[str, int]] = {}
    for row in rows:
        bucket = by_category.setdefault(row['category'],
                                        {'refs': 0, 'resolved': 0,
                                         'resolved_unsupported': 0,
                                         'missing': 0, 'occurrences': 0})
        bucket['refs'] += 1
        bucket['occurrences'] += row['occurrences']
        status = row['status']
        if status in bucket:
            bucket[status] += 1
    return {'refs': rows, 'missing': missing, 'totals': totals,
            'by_category': by_category}


def build_manifest(run_id: str, extracted: Dict[str, Any],
                   resolved: Dict[str, Any], inventory: Inventory,
                   story: StoryIndex,
                   source_count: int) -> Dict[str, Any]:
    totals = dict(resolved['totals'])
    totals.update({
        'string_sites': extracted['string_sites'],
        'unclassified_ascii_strings':
            extracted['unclassified_ascii_strings'],
        'dynamic_expression_sites': extracted['expression_sites'],
        'unresolved_conditions': extracted['unresolved_conditions'],
        'sources_with_refs': len({row['locations'][0]['source_ref']
                                  for row in resolved['refs']
                                  if row.get('locations')}),
    })
    return {
        'schema': SCHEMA,
        'run_id': run_id,
        'inputs': {
            'inventory': {'path': inventory.path,
                          'sha256': inventory.sha256,
                          'entries': len(inventory.entries),
                          'archive_counts': inventory.archive_counts},
            'ota_asset_root': inventory.asset_root,
            'story_assets': {'path': story.root, 'files': story.count},
        },
        'totals': totals,
        'by_category': resolved['by_category'],
        'refs': resolved['refs'],
        'missing': resolved['missing'],
        'dynamic': {
            'expression_sites': extracted['expression_sites'],
            'by_opcode': {str(k): v for k, v in
                          sorted(extracted['expression_by_opcode'].items())},
            'sources': dict(sorted(extracted['expression_sources'].items())),
            'policy': 'expression bytes retained in bundle; target not inferred',
        },
        'unresolved_conditions': {
            'count': extracted['unresolved_conditions'],
            'by_tag': extracted['unresolved_condition_by_tag'],
            'policy': 'condition tag/raw bytes retained; no success assumed',
        },
        'coverage': {
            'bundles_scanned': source_count,
            'note': ('static reference mapping only; no archive decode, no '
                     'asset copy, no runtime audio/visual claim'),
        },
    }


def render_tjs_story_asset_binding_table(bindings: Dict[str, str]) -> str:
    """Render the UI map as deterministic TJS2 quoted-key assignments."""
    lines = [
        "// OTA UI static aliases: frozen 174 base plus op73 CHR frontends.",
        "// Target namespace: story_assets_13_4g; this table is not runtime AV evidence.",
        "var OTAUIStoryAssetBindings = %[];",
    ]
    for key in sorted(bindings):
        lines.append("OTAUIStoryAssetBindings[%s] = %s;" % (
            json.dumps(key, ensure_ascii=True),
            json.dumps(bindings[key], ensure_ascii=True),
        ))
    lines.extend([
        "function OTAUIStoryAssetBindingResolve(path) {",
        "    if (path === void || path === null) return void;",
        "    var key = (\"\" + path).split(\"\\\\\").join(\"/\").toLowerCase();",
        "    var storage = OTAUIStoryAssetBindings[key];",
        "    if (storage === void || storage === null || (\"\" + storage) == \"\") return void;",
        "    return \"\" + storage;",
        "}",
    ])
    return "\n".join(lines) + "\n"


RESOURCE_PATH_FIELD = re.compile(r'\bpath:\s*"((?:[^"\\]|\\.)*)"')
RESOURCE_ROW = re.compile(r'^\s*%\[path:\s*"((?:[^"\\]|\\.)*)",')
RESOURCE_SHA = re.compile(r'\b(?:png_sha256|original_sha256):\s*"([^"]*)"')


def _resource_key(path: str) -> str:
    """Normalize only path separators and case for exact registry identity."""
    return path.replace('\\\\', '\\').replace('/', '\\').casefold()


def merge_object_resource_registration_delta(
        base: bytes, delta: bytes, expected_base_sha256: str,
        expected_delta_sha256: str, expected_rows: int) -> Tuple[bytes, Dict[str, Any]]:
    """Append a pinned, disjoint exact-path registration delta to entries.

    The function preserves existing registrations and their field bytes. If
    the old final entry lacks an array separator, it adds that delimiter at
    the insertion boundary before the new rows. It refuses stale inputs,
    malformed rows, and any key that already exists in the base table; it
    never edits or replaces an existing registration.
    """
    base_sha = hashlib.sha256(base).hexdigest()
    delta_sha = hashlib.sha256(delta).hexdigest()
    if base_sha.lower() != expected_base_sha256.lower():
        raise ValueError('base SHA-256 does not match the frozen input')
    if delta_sha.lower() != expected_delta_sha256.lower():
        raise ValueError('delta SHA-256 does not match the frozen input')
    try:
        base_text = base.decode('utf-8')
        delta_text = delta.decode('utf-8')
    except UnicodeDecodeError as exc:
        raise ValueError('resource table and delta must be UTF-8') from exc

    delta_rows = []
    delta_keys = set()
    for line_number, line in enumerate(delta_text.splitlines(), 1):
        match = RESOURCE_ROW.match(line)
        if not match:
            if line.strip() and not line.lstrip().startswith('//'):
                raise ValueError('unexpected delta content at line %d' % line_number)
            continue
        path = match.group(1)
        key = _resource_key(path)
        if not path or key in delta_keys:
            raise ValueError('empty or duplicate delta resource path: %s' % path)
        for field in ('png:', 'width:', 'height:', 'png_sha256:', 'png_size:',
                      'original:', 'original_sha256:', 'original_size:'):
            if field not in line:
                raise ValueError('delta row missing %s: %s' % (field, path))
        for sha in RESOURCE_SHA.findall(line):
            if sha and not re.fullmatch(r'[0-9a-fA-F]{64}', sha):
                raise ValueError('malformed SHA-256 in delta row: %s' % path)
        png_sha = re.search(r'\bpng_sha256:\s*"([0-9a-fA-F]{64})"', line)
        png_size = re.search(r'\bpng_size:\s*(\d+)', line)
        width = re.search(r'\bwidth:\s*(\d+)', line)
        height = re.search(r'\bheight:\s*(\d+)', line)
        if not png_sha or not png_size or not width or not height:
            raise ValueError('delta row lacks verified image metadata: %s' % path)
        if int(png_size.group(1)) <= 0 or int(width.group(1)) <= 0 \
                or int(height.group(1)) <= 0:
            raise ValueError('delta row has non-positive image metadata: %s' % path)
        delta_keys.add(key)
        delta_rows.append(line)
    if len(delta_rows) != expected_rows:
        raise ValueError('expected %d delta rows, got %d'
                         % (expected_rows, len(delta_rows)))

    base_keys = {_resource_key(match.group(1))
                 for match in RESOURCE_PATH_FIELD.finditer(base_text)}
    overlap = sorted(base_keys.intersection(delta_keys))
    if overlap:
        raise ValueError('delta would replace existing exact path: %s'
                         % overlap[0])

    lines = base_text.splitlines(keepends=True)
    entries_start = [i for i, line in enumerate(lines)
                     if re.match(r'^\s*entries:\s*\[\s*(?:\r?\n)?$', line)]
    if len(entries_start) != 1:
        raise ValueError('expected one entries array, got %d' % len(entries_start))
    start = entries_start[0]
    closes = [i for i in range(start + 1, len(lines))
              if re.match(r'^ {4}\]\s*(?:\r?\n)?$', lines[i])]
    if len(closes) != 1:
        raise ValueError('could not identify one outer entries-array close')
    close = closes[0]
    newline = '\r\n' if '\r\n' in base_text else '\n'
    separator_added = False
    previous_entry_index = next((i for i in range(close - 1, start, -1)
                                 if lines[i].strip()
                                 and not lines[i].lstrip().startswith('//')),
                                None)
    if delta_rows and previous_entry_index is not None:
        previous_entry = lines[previous_entry_index]
        previous_content = previous_entry.rstrip('\r\n').rstrip()
        if not previous_content.endswith(','):
            if not previous_content.endswith(']'):
                raise ValueError('could not identify the old final entry separator')
            previous_newline = '\r\n' if previous_entry.endswith('\r\n') else '\n'
            lines[previous_entry_index] = previous_content + ',' + previous_newline
            separator_added = True
    inserted = ["        " + row + newline for row in delta_rows]
    result = ''.join(lines[:close] + inserted + lines[close:]).encode('utf-8')
    result_text = result.decode('utf-8')
    return result, {
        'base_sha256': base_sha,
        'delta_sha256': delta_sha,
        'output_sha256': hashlib.sha256(result).hexdigest(),
        'array_separator_added': separator_added,
        'base_row_occurrences': len(RESOURCE_PATH_FIELD.findall(base_text)),
        'delta_rows': len(delta_rows),
        'output_row_occurrences': len(RESOURCE_PATH_FIELD.findall(result_text)),
        'new_paths': len(delta_keys),
        'protected_existing_paths': len(base_keys),
    }


def _merge_resource_delta_cli() -> int:
    parser = argparse.ArgumentParser(
        description='Append a pinned, non-overlapping OTA object-resource delta.')
    parser.add_argument('--base', required=True)
    parser.add_argument('--delta', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--expected-base-sha256', required=True)
    parser.add_argument('--expected-delta-sha256', required=True)
    parser.add_argument('--expected-rows', required=True, type=int)
    args = parser.parse_args()
    with open(args.base, 'rb') as handle:
        base = handle.read()
    with open(args.delta, 'rb') as handle:
        delta = handle.read()
    output, summary = merge_object_resource_registration_delta(
        base, delta, args.expected_base_sha256,
        args.expected_delta_sha256, args.expected_rows)
    if os.path.abspath(args.output) == os.path.abspath(args.base):
        raise ValueError('output must be a separate candidate path')
    with open(args.output, 'xb') as handle:
        handle.write(output)
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(_merge_resource_delta_cli())
