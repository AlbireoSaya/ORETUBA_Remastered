#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OTA (After Story) full-source bulk export pipeline.

Reuses, without re-implementing, the existing owners:

  * `build_ota_source_profile.py` results (`version_profile.json`,
    `source_manifest.json`) as the authoritative 193-file denominator;
  * `export_r_scene_bundle.py` (`build_bundle`, `build_bundle_tjs`) as the TOB
    parser/IR/runtime-bundle owner;
  * `lucifen_sob_loader.py` profile results recorded by the manifest for the
    15 SOB files (they are not R-bundle eligible);
  * `lucifen_*_reference.py` as the inline/literal reference owners;
  * `lpk_patch.py` (existing Lucifen LPK reader) for archive-entry identity;
  * `ota_bulk_resource_map.py` for existing-cache resource mapping;
  * `ota_bulk_adapter.py` for the runtime catalog/storage contract.

The batch gap filled here is: per-source bundle export for every structurally
supported TOB, an addressable catalog for all 193 sources (with explicit
blocked/SOB/opaque rows), a traceable source map, resource mapping onto
existing caches, and an opcode/support gap aggregation for the frozen 39E
runtime.  It does not run scenes, does not translate, and does not claim
route/audio-visual completeness.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import re
import shutil
import sys
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

sys.dont_write_bytecode = True

import ota_bulk_adapter as adapter
import ota_bulk_resource_map as resource_map

PIPELINE_SCHEMA = 'ota-bulk-pipeline/1'
BATCH_SCHEMA = 'ota-bulk-batch-manifest/1'
SOURCE_MAP_SCHEMA = 'ota-bulk-source-map/1'
SUPPORT_SCHEMA = 'ota-bulk-support-gaps/1'
DEFAULT_RUN_ID = 'bulk-20261031-01'
EXPECTED_FILES = 193
EXPECTED_BYTES = 4805252
EXPECTED_TOB0 = 172
EXPECTED_TOB_STRUCTURAL = 171
EXPECTED_TOB_BLOCKED = 1
EXPECTED_SOB = 15
EXPECTED_OPAQUE = 6
EXPECTED_LITERALS = 18027
EXPECTED_STANDALONE = 94
EXPECTED_TERMINATORS = 171
EXPECTED_UNKNOWN_SEGMENTS = 0
CORE_OPCODES = tuple(range(0, 12))
TEXT_OPCODES = (12, 16, 18, 24, 102)


def utc_now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat()


def ensure_fresh(path: str, label: str) -> None:
    if os.path.exists(path):
        raise SystemExit('[ota-bulk][FATAL] %s exists, refusing to overwrite: %s'
                         % (label, path))
    os.makedirs(path)


def write_json(path: str, value: Any) -> None:
    adapter.write_json(path, value)


def load_authoritative() -> Tuple[Dict[str, Any], Dict[str, Any],
                                  List[Dict[str, Any]]]:
    profile = adapter.read_json(adapter.VERSION_PROFILE)
    manifest = adapter.read_json(adapter.SOURCE_MANIFEST)
    rows = manifest.get('files') or []
    return profile, manifest, rows


def verify_source_tree(rows: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    names = sorted(os.listdir(adapter.SOURCE_ROOT))
    files = [name for name in names
             if os.path.isfile(os.path.join(adapter.SOURCE_ROOT, name))]
    dirs = [name for name in names if name not in files]
    by_name = {str(row.get('relative_path')): row for row in rows}
    sha_mismatch: List[str] = []
    missing: List[str] = []
    extra: List[str] = []
    total_bytes = 0
    for name in files:
        path = os.path.join(adapter.SOURCE_ROOT, name)
        total_bytes += os.path.getsize(path)
        row = by_name.get(name)
        if row is None:
            extra.append(name)
            continue
        if adapter.sha256_file(path) != row.get('sha256'):
            sha_mismatch.append(name)
    for name in by_name:
        if name not in files:
            missing.append(name)
    return {
        'file_count': len(files),
        'directory_count': len(dirs),
        'total_bytes': total_bytes,
        'sha_mismatch': sha_mismatch,
        'missing': missing,
        'extra': extra,
        'ok': (len(files) == EXPECTED_FILES and total_bytes == EXPECTED_BYTES
               and not sha_mismatch and not missing and not extra),
    }


def _coverage_rows(bundle: Dict[str, Any]) -> List[Dict[str, Any]]:
    rows = []
    for seg in bundle.get('coverage') or []:
        rows.append({'start': int(seg.get('start')),
                     'end': int(seg.get('end')),
                     'kind': seg.get('kind'),
                     'sha256': seg.get('sha256')})
    return rows


def reconcile_bundle(bundle: Dict[str, Any],
                     row: Dict[str, Any]) -> Dict[str, Any]:
    counts = row.get('counts') or {}
    expected_coverage = [
        {'start': int(seg.get('start')), 'end': int(seg.get('end')),
         'kind': seg.get('kind'), 'sha256': seg.get('sha256')}
        for seg in (row.get('coverage') or {}).get('ranges') or []
    ]
    actual_coverage = _coverage_rows(bundle)
    checks = {
        'source_sha256': (bundle.get('source', {}).get('sha256') ==
                          row.get('sha256')),
        'source_size': (int(bundle.get('source', {}).get('size', -1)) ==
                        int(row.get('size', -2))),
        'record_count': (int(bundle.get('record_count') or 0) ==
                         int(counts.get('record_count') or 0)),
        'literal_count': (int(bundle.get('literal_count') or 0) ==
                          int(counts.get('literal_runs') or 0)),
        'standalone_count': (int(bundle.get('standalone_count') or 0) ==
                             int(counts.get('standalone_expressions') or 0)),
        'terminator_count': (int(bundle.get('terminator_count') or 0) ==
                             int(counts.get('terminators') or 0)),
        'unknown_segment_count': (
            int(bundle.get('unknown_segment_count') or 0) ==
            int(counts.get('unknown_segments') or 0)),
        'parse_status': (str(bundle.get('parse_status')) ==
                         str(row.get('parse_status'))),
        'structural_complete': (bool(bundle.get('structural_complete')) ==
                                bool(counts.get('structural_complete'))),
        'coverage_ranges': actual_coverage == expected_coverage,
        'coverage_closed': bool(bundle.get('coverage_ok')) == 1,
    }
    return {
        'ok': all(checks.values()),
        'checks': checks,
        'expected': {
            'record_count': int(counts.get('record_count') or 0),
            'literal_count': int(counts.get('literal_runs') or 0),
            'standalone_count': int(counts.get('standalone_expressions') or 0),
            'terminator_count': int(counts.get('terminators') or 0),
            'unknown_segment_count': int(counts.get('unknown_segments') or 0),
            'parse_status': row.get('parse_status'),
            'coverage_ranges': len(expected_coverage),
        },
        'actual': {
            'record_count': int(bundle.get('record_count') or 0),
            'literal_count': int(bundle.get('literal_count') or 0),
            'standalone_count': int(bundle.get('standalone_count') or 0),
            'terminator_count': int(bundle.get('terminator_count') or 0),
            'unknown_segment_count': int(bundle.get('unknown_segment_count') or 0),
            'parse_status': bundle.get('parse_status'),
            'coverage_ranges': len(actual_coverage),
        },
    }


def _parse_int_list(text: str) -> List[int]:
    return [int(value) for value in re.findall(r'\d+', text)]


def build_support_table() -> Dict[str, Any]:
    """Derive current support state from the frozen 39E module + evidence."""
    actions_text = open(adapter.H0_ACTIONS, 'r', encoding='utf-8').read()
    whitelist_match = re.search(
        r'var\s+OTASceneActionWhitelist\s*=\s*\[([^\]]*)\];', actions_text)
    if whitelist_match is None:
        raise SystemExit('[ota-bulk][FATAL] 39E whitelist not found')
    whitelist = _parse_int_list(whitelist_match.group(1))
    action_body = actions_text[actions_text.find('function OTASceneAction('):
                               actions_text.find('function OTASceneActionForOpcode')]
    families: Dict[int, str] = {}
    consumers: Dict[int, str] = {}
    for opcode in whitelist:
        families[opcode] = 'control'
        consumers[opcode] = 'ota_first_scene_actions_native.tjs'
    for opcode in (34, 48, 91, 95):
        families[opcode] = 'presentation'
        consumers[opcode] = 'ota_first_scene_actions_native.tjs (H39B/H39C)'
    stage_match = re.search(
        r'if\s*\(([^)]*)\)\s*\{\s*//\s*Apply the generated stage timeline',
        action_body, re.S)
    if stage_match:
        for opcode in _parse_int_list(stage_match.group(1)):
            families[opcode] = 'presentation'
            consumers[opcode] = 'ota_first_scene_actions_native.tjs (stage)'
    for opcode in TEXT_OPCODES:
        if opcode in (18,):
            families[opcode] = 'text'
            consumers[opcode] = 'r_text_command18_copy.tjs'
        elif opcode in (12, 16, 24, 102):
            families[opcode] = 'text'
            consumers[opcode] = 'ota_first_scene_actions_native.tjs (text)'
    for opcode in whitelist:
        if opcode in (115,):
            families[opcode] = 'audio'
            consumers[opcode] = 'ota_first_scene_actions_native.tjs (bgm)'
        elif opcode in TEXT_OPCODES:
            continue
        elif opcode in (34, 48, 91, 95):
            continue
        elif families.get(opcode) == 'control' and opcode in (
                57, 97, 116, 118, 104, 105, 73, 81, 82, 85, 86, 90, 93, 94,
                96, 101, 106, 107, 110, 111, 114, 120, 121):
            families[opcode] = 'presentation'
            consumers[opcode] = 'ota_first_scene_actions_native.tjs (stage)'
    verification = adapter.read_json(adapter.H0_VERIFICATION)
    observed = (verification.get('observed') or {}).get('actions') or {}
    table: Dict[int, Dict[str, Any]] = {}
    for opcode in range(0, 4096):
        entry: Dict[str, Any] = {
            'opcode': opcode,
            'supported': False,
            'support': 'unmapped',
            'family': 'unknown',
            'consumer': None,
            'runtime_observed_39e': int(observed.get(str(opcode), 0)),
        }
        if opcode in CORE_OPCODES:
            entry.update({'supported': True, 'support': 'core_player',
                          'family': 'core',
                          'consumer': 'r_scene_source_player.tjs'})
        if opcode in whitelist:
            entry.update({'supported': True, 'support': 'native_action_39e',
                          'family': families.get(opcode, 'control'),
                          'consumer': consumers.get(opcode)})
        if opcode == 18:
            entry.update({'supported': True, 'support': 'text_backend',
                          'family': 'text',
                          'consumer': 'r_text_command18_copy.tjs'})
        if entry['runtime_observed_39e'] > 0:
            entry['support'] = 'runtime_observed_39e'
            entry['supported'] = True
        table[opcode] = entry
    # H39B/H39C own these opcodes through OTASceneOriginalActionFor even when
    # they are not members of the 39E whitelist (notably opcode 95).
    for opcode in (34, 48, 91, 95):
        table[opcode].update({
            'supported': True,
            'support': 'native_action_39e_owned',
            'family': 'presentation',
            'consumer': 'ota_first_scene_actions_native.tjs (H39B/H39C)',
        })
        if table[opcode]['runtime_observed_39e'] > 0:
            table[opcode]['support'] = 'runtime_observed_39e'
    approximations = []
    readme = open(os.path.join(adapter.H0, 'README.md'), 'r',
                  encoding='utf-8').read().splitlines()
    for line_no, line in enumerate(readme, 1):
        stripped = line.strip()
        if not stripped:
            continue
        if ('type86' in stripped or 'target-equivalent' in stripped or
                'op115' in stripped or 'wrapper' in stripped):
            approximations.append({
                'line': line_no,
                'text': stripped[:400],
                'evidence': os.path.join(adapter.H0, 'README.md'),
            })
    for opcode in (95,):
        table[opcode]['approximation'] = 'type86_opacity_target_equivalent'
    table[115]['approximation'] = 'bgm_id_consumed_per_id_audio_unproven'
    table[8]['approximation'] = 'native_0x43FEE0_verified_noop'
    return {
        'whitelist': whitelist,
        'observed_actions': {str(k): int(v) for k, v in observed.items()},
        'table': table,
        'approximations': approximations,
        'evidence': {
            'actions': {'path': adapter.H0_ACTIONS,
                        'sha256': adapter.sha256_file(adapter.H0_ACTIONS)},
            'verification': {'path': adapter.H0_VERIFICATION,
                             'sha256': adapter.sha256_file(
                                 adapter.H0_VERIFICATION)},
        },
    }


def new_opcode_stats() -> Dict[int, Dict[str, Any]]:
    return {}


def add_opcode_record(stats: Dict[int, Dict[str, Any]], opcode: int,
                      source_ref: str, record: Dict[str, Any]) -> None:
    row = stats.get(opcode)
    if row is None:
        row = {
            'records': 0,
            'files': set(),
            'param_count_shapes': {},
            'item_kinds': {},
            'condition_tags': {},
            'expressions': 0,
            'locations': [],
        }
        stats[opcode] = row
    row['records'] += 1
    row['files'].add(source_ref)
    shape = str(int(record.get('param_count') or 0))
    row['param_count_shapes'][shape] = \
        row['param_count_shapes'].get(shape, 0) + 1
    for item in record.get('items') or []:
        kind = str(item.get('kind'))
        row['item_kinds'][kind] = row['item_kinds'].get(kind, 0) + 1
        if kind == 'expression':
            row['expressions'] += 1
    tag = str((record.get('condition') or {}).get('tag'))
    row['condition_tags'][tag] = row['condition_tags'].get(tag, 0) + 1
    if len(row['locations']) < 8:
        row['locations'].append({
            'source_ref': source_ref,
            'record_offset': int(record.get('start') or 0),
            'ordinal': int(record.get('ordinal') or 0),
        })


def opcode_stats_public(stats: Dict[int, Dict[str, Any]]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for opcode in sorted(stats):
        row = stats[opcode]
        out[str(opcode)] = {
            'records': row['records'],
            'files': len(row['files']),
            'param_count_shapes': dict(sorted(row['param_count_shapes'].items())),
            'item_kinds': dict(sorted(row['item_kinds'].items())),
            'condition_tags': dict(sorted(row['condition_tags'].items())),
            'expressions': row['expressions'],
            'locations': row['locations'],
        }
    return out


def lpk_mapping(source_names: Sequence[str]) -> Dict[str, Any]:
    lpk = adapter.load_lpk_tool()
    lpk_path = os.path.join(adapter.SOURCE_ROOT, 'SCRIPT.LPK')
    archive = lpk.load(lpk_path)
    entries: Dict[str, Any] = {}
    sha_mismatch: List[str] = []
    decoded = 0
    for name in source_names:
        try:
            entry = lpk.read_entry(archive, name)
        except KeyError:
            entries[name] = {'status': 'NOT_IN_ARCHIVE'}
            continue
        plain_sha = adapter.sha256_bytes(entry['plain'])
        decoded += 1
        source_sha = adapter.sha256_file(
            os.path.join(adapter.SOURCE_ROOT, name))
        if plain_sha != source_sha:
            sha_mismatch.append(name)
        entries[name] = {
            'status': 'mapped',
            'entry': name,
            'num': int(entry['num']),
            'record_offset': int(entry['rec_off']),
            'data_offset': int(entry['fo']),
            'compressed': int(entry['is_c']),
            'compressed_len': int(entry['cl']),
            'uncompressed_len': int(entry['ul']),
            'plain_sha256': plain_sha,
            'sha_match': plain_sha == source_sha,
        }
    return {
        'path': lpk_path,
        'sha256': adapter.sha256_file(lpk_path),
        'size': os.path.getsize(lpk_path),
        'flags': int(archive['flags']),
        'declared_count': int(archive['cnt']),
        'entry_count': len(archive['ents']),
        'record_size': int(archive['rec_size']),
        'decoded_entries': decoded,
        'sha_mismatch': sha_mismatch,
        'entries': entries,
    }


def build_support_gaps(run_id: str, support: Dict[str, Any],
                       stats: Dict[int, Dict[str, Any]],
                       resource_refs: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    table = support['table']
    refs_by_opcode: Dict[int, int] = {}
    for row in resource_refs:
        for opcode_text, count in (row.get('opcode_occurrences') or {}).items():
            opcode = int(opcode_text)
            refs_by_opcode[opcode] = refs_by_opcode.get(opcode, 0) + int(count)
    opcodes = []
    groups: Dict[str, Dict[str, Any]] = {}
    total_records = 0
    supported_records = 0
    unmapped_records = 0
    for opcode in sorted(stats):
        row = stats[opcode]
        entry = dict(table.get(opcode) or {
            'opcode': opcode, 'supported': False, 'support': 'unmapped',
            'family': 'unknown', 'consumer': None,
            'runtime_observed_39e': 0})
        entry.update({
            'records': row['records'],
            'files': len(row['files']),
            'param_count_shapes': dict(sorted(row['param_count_shapes'].items())),
            'item_kinds': dict(sorted(row['item_kinds'].items())),
            'condition_tags': dict(sorted(row['condition_tags'].items())),
            'expressions': row['expressions'],
            'resource_refs': refs_by_opcode.get(opcode, 0),
            'locations': row['locations'],
        })
        opcodes.append(entry)
        total_records += row['records']
        if entry['supported']:
            supported_records += row['records']
        else:
            unmapped_records += row['records']
        bucket = groups.setdefault(entry['family'], {
            'opcodes': [], 'records': 0, 'files': 0, 'resource_refs': 0})
        bucket['opcodes'].append(opcode)
        bucket['records'] += row['records']
        bucket['files'] += len(row['files'])
        bucket['resource_refs'] += refs_by_opcode.get(opcode, 0)
    unmapped = [row for row in opcodes if not row['supported']]
    return {
        'schema': SUPPORT_SCHEMA,
        'run_id': run_id,
        'basis': {
            'frozen_39e_actions': support['evidence']['actions'],
            'frozen_39e_verification': support['evidence']['verification'],
            'whitelist': support['whitelist'],
            'observed_actions': support['observed_actions'],
            'core_opcodes': list(CORE_OPCODES),
            'text_opcodes': list(TEXT_OPCODES),
        },
        'summary': {
            'opcodes_observed': len(opcodes),
            'opcodes_supported': len(opcodes) - len(unmapped),
            'opcodes_unmapped': len(unmapped),
            'records_total': total_records,
            'records_supported': supported_records,
            'records_unmapped': unmapped_records,
            'resource_refs_total': sum(refs_by_opcode.values()),
            'resource_refs_unmapped': sum(
                row.get('resource_refs', 0) for row in unmapped),
        },
        'groups': {name: {'opcodes': sorted(value['opcodes']),
                          'records': value['records'],
                          'files': value['files'],
                          'resource_refs': value['resource_refs']}
                   for name, value in sorted(groups.items())},
        'opcodes': opcodes,
        'unmapped': [{'opcode': row['opcode'], 'records': row['records'],
                      'files': row['files'],
                      'resource_refs': row.get('resource_refs', 0),
                      'param_count_shapes': row['param_count_shapes'],
                      'locations': row['locations']}
                     for row in unmapped],
        'approximations': support['approximations'],
        'notes': [
            'support status is derived from the frozen 39E action whitelist, '
            'its runtime-observed action counts, the core player contract and '
            'the text command 18 module; it is not a new semantic claim',
            'unmapped opcodes are real blockers for the current runtime and '
            'are listed for one central 39 fix; no zero/success was invented',
            'wrapper/host approximations are listed verbatim from the frozen '
            '39E README and remain approximations',
            'no scene execution, route, audio or visual pass is claimed',
        ],
    }


def _stats_from_index(opcodes: Dict[str, Any]) -> Dict[int, Dict[str, Any]]:
    stats: Dict[int, Dict[str, Any]] = {}
    for opcode_text, row in opcodes.items():
        opcode = int(opcode_text)
        stats[opcode] = {
            'records': int(row.get('records') or 0),
            'files': set(range(int(row.get('files') or 0))),
            'param_count_shapes': dict(row.get('param_count_shapes') or {}),
            'item_kinds': dict(row.get('item_kinds') or {}),
            'condition_tags': dict(row.get('condition_tags') or {}),
            'expressions': int(row.get('expressions') or 0),
            'locations': list(row.get('locations') or []),
        }
    return stats


def recompute_support_only(run_id: str) -> Dict[str, Any]:
    """Recompute derived support/resource status without re-exporting bundles.

    The 171 bundles and the 193-source map are reused byte-for-byte.  Only the
    derived support classification (and the resource rows whose consumer set
    changed) are rewritten after the frozen 39E H39B/H39C ownership correction
    for opcode 95.
    """
    converted_root = os.path.join(adapter.D_ROOT, 'converted', run_id)
    maps_root = os.path.join(adapter.D_ROOT, 'maps', run_id)
    evidence_root = os.path.join(adapter.D_ROOT, 'evidence', run_id)
    batch_path = os.path.join(adapter.HERE, 'batch_manifest.json')
    if not os.path.isdir(converted_root) or not os.path.isdir(maps_root):
        raise SystemExit('[ota-bulk][FATAL] run not found for support repair: '
                         + run_id)
    batch = adapter.read_json(batch_path)
    source_map = adapter.read_json(os.path.join(maps_root, 'source_map.json'))
    opcode_index = adapter.read_json(os.path.join(maps_root,
                                                  'opcode_index.json'))
    resource = adapter.read_json(os.path.join(maps_root, 'resource_map.json'))
    support = build_support_table()
    stats = _stats_from_index(opcode_index.get('opcodes') or {})
    support_gaps = build_support_gaps(run_id, support, stats,
                                      resource.get('refs') or [])
    table = support['table']

    # Preserve the pre-repair derived snapshot before rewriting it.
    pre_path = os.path.join(evidence_root, 'support_gaps_pre_repair.json')
    if not os.path.exists(pre_path):
        adapter.write_json(pre_path, adapter.read_json(
            os.path.join(maps_root, 'support_gaps.json')))

    changed_refs = 0
    for row in resource.get('refs') or []:
        opcodes = [int(op) for op in row.get('opcodes') or []]
        supported = [op for op in opcodes
                     if table.get(op, {}).get('supported')]
        old_support = row.get('support')
        old_status = row.get('status')
        new_support = 'supported' if supported else 'unsupported'
        if old_status == 'missing':
            new_status = 'missing'
        elif row.get('ota_asset') is not None:
            new_status = 'resolved' if supported else 'resolved_unsupported'
        else:
            new_status = 'missing'
        if new_status == 'missing':
            new_support = 'missing'
        if (old_support != new_support or old_status != new_status or
                row.get('supported_opcodes') != supported):
            changed_refs += 1
        row['support'] = new_support
        row['supported_opcodes'] = supported
        row['status'] = new_status
    totals = resource.get('totals') or {}
    totals['refs_unique'] = len(resource.get('refs') or [])
    totals['occurrences'] = sum(int(row.get('occurrences') or 0)
                                for row in resource.get('refs') or [])
    totals['resolved'] = sum(1 for row in resource.get('refs') or []
                             if row.get('status') == 'resolved')
    totals['resolved_unsupported'] = sum(
        1 for row in resource.get('refs') or []
        if row.get('status') == 'resolved_unsupported')
    totals['missing'] = sum(1 for row in resource.get('refs') or []
                            if row.get('status') == 'missing')
    totals['with_frontend_asset'] = sum(
        1 for row in resource.get('refs') or [] if row.get('frontend_asset'))
    by_category: Dict[str, Dict[str, int]] = {}
    for row in resource.get('refs') or []:
        bucket = by_category.setdefault(
            row['category'], {'refs': 0, 'resolved': 0,
                              'resolved_unsupported': 0, 'missing': 0,
                              'occurrences': 0})
        bucket['refs'] += 1
        bucket['occurrences'] += int(row.get('occurrences') or 0)
        status = row.get('status')
        if status in bucket:
            bucket[status] += 1
    resource['totals'] = totals
    resource['by_category'] = by_category

    resource_path = os.path.join(maps_root, 'resource_map.json')
    support_path = os.path.join(maps_root, 'support_gaps.json')
    adapter.write_json(resource_path, resource)
    adapter.write_json(support_path, support_gaps)
    adapter.write_json(os.path.join(adapter.HERE, 'resource_manifest.json'),
                       resource)
    adapter.write_json(os.path.join(adapter.HERE, 'support_gaps.json'),
                       support_gaps)
    previous_repairs = [row for row in (batch.get('repair') or [])
                        if row.get('kind') == 'support-status-recompute']
    repair_entry = {
        'kind': 'support-status-recompute',
        'run_id': run_id,
        'reason': ('two derived-status corrections without bundle re-export: '
                   '(1) frozen 39E H39B/H39C owns opcode 95 outside the action '
                   'whitelist, so op95 must not be unmapped; (2) missing refs '
                   'keep support=missing while still listing supported '
                   'consumer opcodes'),
        'bundles_reexported': False,
        'source_map_rewritten': False,
        'changed_resource_rows': changed_refs,
        'passes': len(previous_repairs) + 1,
        'pre_repair_snapshot': pre_path,
    }
    batch['repair'] = [row for row in (batch.get('repair') or [])
                       if row.get('kind') != 'support-status-recompute']
    batch['repair'].append(repair_entry)
    batch['resources'] = {
        'totals': totals,
        'by_category': by_category,
        'manifest_path': resource_path,
        'missing_refs': totals['missing'],
    }
    batch['support'] = {
        'summary': support_gaps['summary'],
        'unmapped_opcodes': [row['opcode']
                             for row in support_gaps['unmapped']],
        'path': support_path,
    }
    batch.setdefault('maps', {})
    batch['maps']['resource_map'] = {
        'path': resource_path,
        'sha256': adapter.sha256_file(resource_path)}
    batch['maps']['support_gaps'] = {
        'path': support_path,
        'sha256': adapter.sha256_file(support_path)}
    adapter.write_json(batch_path, batch)
    evidence_path = os.path.join(evidence_root, 'bulk_evidence.json')
    if os.path.isfile(evidence_path):
        evidence = adapter.read_json(evidence_path)
        evidence['resources'] = batch['resources']
        evidence['support'] = batch['support']
        evidence['maps'] = batch['maps']
        evidence['support_repair'] = batch['repair'][-1]
        adapter.write_json(evidence_path, evidence)
    return {
        'run_id': run_id,
        'changed_resource_rows': changed_refs,
        'resources': totals,
        'support': support_gaps['summary'],
        'unmapped_opcodes': batch['support']['unmapped_opcodes'],
        'pre_repair_snapshot': pre_path,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--run-id', default=DEFAULT_RUN_ID)
    parser.add_argument('--support-only', action='store_true')
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args(argv)
    if args.support_only:
        print(json.dumps(recompute_support_only(args.run_id),
                         ensure_ascii=False, indent=2))
        return 0
    run_id = args.run_id
    if not re.match(r'^[A-Za-z0-9._-]+$', run_id):
        raise SystemExit('[ota-bulk][FATAL] invalid run id: %r' % run_id)
    converted_root = os.path.join(adapter.D_ROOT, 'converted', run_id)
    maps_root = os.path.join(adapter.D_ROOT, 'maps', run_id)
    evidence_root = os.path.join(adapter.D_ROOT, 'evidence', run_id)
    verify_root = os.path.join(adapter.D_ROOT, 'verify-run', run_id)
    for path, label in ((converted_root, 'converted'),
                        (maps_root, 'maps'),
                        (evidence_root, 'evidence'),
                        (verify_root, 'verify-run')):
        ensure_fresh(path, label)
    bundle_dir = os.path.join(converted_root, adapter.BUNDLE_DIR_NAME)
    os.makedirs(bundle_dir)

    profile, manifest, rows = load_authoritative()
    source_check = verify_source_tree(rows)
    if not source_check['ok']:
        raise SystemExit('[ota-bulk][FATAL] source tree check failed: %s'
                         % json.dumps(source_check, ensure_ascii=False))

    exporter = adapter.load_exporter()
    exporter_contract = adapter.exporter_contract()
    reference_contract = {
        'inline': {'path': adapter.INLINE_REFERENCE,
                   'sha256': adapter.sha256_file(adapter.INLINE_REFERENCE)},
        'literal': {'path': adapter.LITERAL_REFERENCE,
                    'sha256': adapter.sha256_file(adapter.LITERAL_REFERENCE)},
    }

    inventory = resource_map.Inventory()
    story = resource_map.StoryIndex()
    support = build_support_table()
    support_by_opcode = support['table']
    stats: Dict[int, Dict[str, Any]] = {}
    aggregate_refs: Dict[Tuple[str, str], Dict[str, Any]] = {}
    expression_sites = 0
    expression_by_opcode: Dict[int, int] = {}
    expression_sources: Dict[str, int] = {}
    unresolved_conditions = 0
    unresolved_condition_by_tag: Dict[str, int] = {}
    unclassified = 0
    string_sites = 0

    stem_counts: Dict[str, int] = {}
    for row in rows:
        stem = os.path.splitext(str(row.get('relative_path')))[0]
        stem_counts[stem] = stem_counts.get(stem, 0) + 1

    source_rows: List[Dict[str, Any]] = []
    record_rows: List[Dict[str, Any]] = []
    catalog_rows: List[Dict[str, Any]] = []
    reconciliation_rows: List[Dict[str, Any]] = []
    totals = {'records': 0, 'literals': 0, 'standalone': 0,
              'terminators': 0, 'unknown_segments': 0, 'segments': 0}
    bundle_bytes = 0

    for row in rows:
        name = str(row.get('relative_path'))
        stem = os.path.splitext(name)[0]
        source_id = stem if stem_counts.get(stem, 0) == 1 else name
        fmt = str(row.get('format'))
        parse_status = str(row.get('parse_status'))
        category = str(row.get('category'))
        source_sha = str(row.get('sha256'))
        size = int(row.get('size') or 0)
        counts = row.get('counts') or {}
        base = {
            'source_ref': 'OTA-roundtrip/' + name,
            'file': name,
            'source_id': source_id,
            'sha256': source_sha,
            'size': size,
            'category': category,
            'format': fmt,
            'parse_status': parse_status,
        }
        structural = (fmt == 'TOB0' and parse_status == 'lossless_structural')
        if structural:
            data = open(os.path.join(adapter.SOURCE_ROOT, name), 'rb').read()
            bundle = exporter.build_bundle(
                data, name, workspace=adapter.ROOT,
                inline_reference=adapter.INLINE_REFERENCE,
                literal_reference=adapter.LITERAL_REFERENCE)
            recon = reconcile_bundle(bundle, row)
            recon['source_ref'] = base['source_ref']
            reconciliation_rows.append(recon)
            if not recon['ok']:
                raise SystemExit('[ota-bulk][FATAL] bundle reconciliation failed'
                                 ' for %s: %s' % (name, json.dumps(
                                     recon['checks'], ensure_ascii=False)))
            storage_rel = adapter.bundle_storage_rel(source_id)
            storage_path = os.path.join(converted_root,
                                        storage_rel.replace('/', os.sep))
            os.makedirs(os.path.dirname(storage_path), exist_ok=True)
            text = exporter.build_bundle_tjs(bundle)
            adapter.write_text(storage_path, text)
            bundle_bytes += os.path.getsize(storage_path)
            extracted = resource_map.extract_occurrences(
                bundle, base['source_ref'], inventory)
            for key, raw in extracted['refs'].items():
                target = aggregate_refs.get(key)
                if target is None:
                    target = {'category': raw['category'],
                              'entry': raw['entry'],
                              'match_kind': raw['match_kind'],
                              'occurrences': 0,
                              'opcodes': {},
                              'locations': [],
                              'sources': set()}
                    aggregate_refs[key] = target
                target['occurrences'] += raw['occurrences']
                for opcode, count in raw['opcodes'].items():
                    target['opcodes'][opcode] = \
                        target['opcodes'].get(opcode, 0) + count
                target['sources'].update(raw['sources'])
                for loc in raw['locations']:
                    if len(target['locations']) < 6:
                        target['locations'].append(loc)
            expression_sites += extracted['expression_sites']
            for opcode, count in extracted['expression_by_opcode'].items():
                expression_by_opcode[opcode] = \
                    expression_by_opcode.get(opcode, 0) + count
            for src, count in extracted['expression_sources'].items():
                expression_sources[src] = \
                    expression_sources.get(src, 0) + count
            unresolved_conditions += extracted['unresolved_conditions']
            for tag, count in extracted['unresolved_condition_by_tag'].items():
                unresolved_condition_by_tag[tag] = \
                    unresolved_condition_by_tag.get(tag, 0) + count
            unclassified += extracted['unclassified_ascii_strings']
            string_sites += extracted['string_sites']
            for record in bundle.get('records') or []:
                opcode = int(record.get('opcode') or 0)
                add_opcode_record(stats, opcode, base['source_ref'], record)
                condition = record.get('condition') or {}
                record_rows.append({
                    'source_ref': base['source_ref'],
                    'ordinal': int(record.get('ordinal') or 0),
                    'start': int(record.get('start') or 0),
                    'end': int(record.get('end') or 0),
                    'opcode': opcode,
                    'param_count': int(record.get('param_count') or 0),
                    'condition_tag': condition.get('tag'),
                    'condition_kind': condition.get('kind'),
                    'condition_expression': condition.get('expression') is not None,
                    'next_cursor': int(record.get('next_cursor') or 0),
                    'raw_sha256': record.get('raw_sha256'),
                    'expression_items': sum(
                        1 for item in record.get('items') or []
                        if item.get('kind') == 'expression'),
                })
            totals['records'] += int(bundle.get('record_count') or 0)
            totals['literals'] += int(bundle.get('literal_count') or 0)
            totals['standalone'] += int(bundle.get('standalone_count') or 0)
            totals['terminators'] += int(bundle.get('terminator_count') or 0)
            totals['unknown_segments'] += int(
                bundle.get('unknown_segment_count') or 0)
            totals['segments'] += int(bundle.get('segment_count') or 0)
            source_row = dict(base)
            source_row.update({
                'status': adapter.STATUS_EXPORTED,
                'bundle_id': bundle.get('id'),
                'storage': storage_rel,
                'bundle_sha256': adapter.sha256_file(storage_path),
                'bundle_bytes': os.path.getsize(storage_path),
                'record_count': int(bundle.get('record_count') or 0),
                'literal_count': int(bundle.get('literal_count') or 0),
                'standalone_count': int(bundle.get('standalone_count') or 0),
                'terminator_count': int(bundle.get('terminator_count') or 0),
                'unknown_segment_count': int(
                    bundle.get('unknown_segment_count') or 0),
                'segment_count': int(bundle.get('segment_count') or 0),
                'coverage_ok': bool(bundle.get('coverage_ok')),
                'first_structural_blocker': bundle.get(
                    'first_structural_blocker'),
                'entry_offset': int((bundle.get('header') or {}).get(
                    'body_offset') or 0),
            })
            source_rows.append(source_row)
            catalog_rows.append(adapter.catalog_row(
                source_id, name, source_sha, adapter.STATUS_EXPORTED,
                storage=storage_rel, fmt=fmt, size=size))
        elif fmt == 'TOB0':
            reason = 'R_TOB_HEADER_INVALID'
            source_row = dict(base)
            source_row.update({
                'status': adapter.STATUS_BLOCKED,
                'bundle_id': adapter.bundle_id_for(source_id, source_sha),
                'storage': '',
                'record_count': 0,
                'literal_count': 0,
                'standalone_count': 0,
                'terminator_count': 0,
                'unknown_segment_count': 0,
                'segment_count': 0,
                'coverage_ok': False,
                'first_structural_blocker': reason,
                'reason': reason,
                'retained_bytes': size,
            })
            source_rows.append(source_row)
            catalog_rows.append(adapter.catalog_row(
                source_id, name, source_sha, adapter.STATUS_BLOCKED,
                fmt=fmt, size=size, reason=reason))
        elif fmt in ('SOB0', 'SOB1', 'SOB2'):
            reason = 'SOB_FORMAT_NOT_R_BUNDLE'
            source_row = dict(base)
            source_row.update({
                'status': adapter.STATUS_SOB,
                'bundle_id': adapter.bundle_id_for(source_id, source_sha),
                'storage': '',
                'sob_records': int(counts.get('records') or 0),
                'sob_arrays': int(counts.get('arrays') or 0),
                'sob_relocations': int(counts.get('relocations') or 0),
                'reason': reason,
                'retained_bytes': size,
            })
            source_rows.append(source_row)
            catalog_rows.append(adapter.catalog_row(
                source_id, name, source_sha, adapter.STATUS_SOB,
                fmt=fmt, size=size, reason=reason))
        else:
            reason = 'OPAQUE_ASSET'
            source_row = dict(base)
            source_row.update({
                'status': adapter.STATUS_OPAQUE,
                'bundle_id': adapter.bundle_id_for(source_id, source_sha),
                'storage': '',
                'reason': reason,
                'retained_bytes': size,
            })
            source_rows.append(source_row)
            catalog_rows.append(adapter.catalog_row(
                source_id, name, source_sha, adapter.STATUS_OPAQUE,
                fmt=fmt, size=size, reason=reason))

    catalog_check = adapter.validate_catalog_rows(catalog_rows)
    if not catalog_check['ok']:
        raise SystemExit('[ota-bulk][FATAL] catalog validation failed: %s'
                         % json.dumps(catalog_check['errors'][:5],
                                      ensure_ascii=False))
    catalog_path = os.path.join(converted_root, 'r_scene_bundle_catalog.tjs')
    adapter.write_catalog_tjs(catalog_path, catalog_rows)
    write_json(os.path.join(converted_root, 'catalog_rows.json'), catalog_rows)

    resolved = resource_map.resolve_refs(
        aggregate_refs, inventory, story, support_by_opcode, {})
    resource_manifest = resource_map.build_manifest(
        run_id, {
            'string_sites': string_sites,
            'unclassified_ascii_strings': unclassified,
            'expression_sites': expression_sites,
            'expression_by_opcode': expression_by_opcode,
            'expression_sources': expression_sources,
            'unresolved_conditions': unresolved_conditions,
            'unresolved_condition_by_tag': unresolved_condition_by_tag,
        }, resolved, inventory, story, len(source_rows))
    resource_manifest['inputs']['reference_modules'] = reference_contract
    resource_path = os.path.join(maps_root, 'resource_map.json')
    write_json(resource_path, resource_manifest)
    write_json(os.path.join(adapter.HERE, 'resource_manifest.json'),
               resource_manifest)

    support_gaps = build_support_gaps(
        run_id, support, stats, resolved['refs'])
    support_path = os.path.join(maps_root, 'support_gaps.json')
    write_json(support_path, support_gaps)
    write_json(os.path.join(adapter.HERE, 'support_gaps.json'), support_gaps)

    lpk = lpk_mapping([row['file'] for row in source_rows])
    for source_row in source_rows:
        entry = lpk['entries'].get(source_row['file'])
        if entry and entry.get('status') == 'mapped':
            source_row['lpk_entry'] = {
                'num': entry['num'],
                'data_offset': entry['data_offset'],
                'compressed_len': entry['compressed_len'],
                'uncompressed_len': entry['uncompressed_len'],
                'sha_match': entry['sha_match'],
            }
        else:
            source_row['lpk_entry'] = {'status': 'NOT_IN_ARCHIVE'}

    status_counts: Dict[str, int] = {}
    for row in source_rows:
        status_counts[row['status']] = status_counts.get(row['status'], 0) + 1
    denominator_ok = (
        len(source_rows) == EXPECTED_FILES and
        status_counts.get(adapter.STATUS_EXPORTED) == EXPECTED_TOB_STRUCTURAL and
        status_counts.get(adapter.STATUS_BLOCKED) == EXPECTED_TOB_BLOCKED and
        status_counts.get(adapter.STATUS_SOB) == EXPECTED_SOB and
        status_counts.get(adapter.STATUS_OPAQUE) == EXPECTED_OPAQUE and
        sum(1 for row in source_rows if row.get('format') == 'TOB0') ==
        EXPECTED_TOB0)
    totals_ok = (
        totals['literals'] == EXPECTED_LITERALS and
        totals['standalone'] == EXPECTED_STANDALONE and
        totals['terminators'] == EXPECTED_TERMINATORS and
        totals['unknown_segments'] == EXPECTED_UNKNOWN_SEGMENTS)
    recon_ok = all(row['ok'] for row in reconciliation_rows)
    lpk_ok = (len(lpk['sha_mismatch']) == 0 and
              lpk['decoded_entries'] == EXPECTED_FILES - 1 and
              lpk['entry_count'] == EXPECTED_FILES - 1)

    source_map = {
        'schema': SOURCE_MAP_SCHEMA,
        'run_id': run_id,
        'source_root': adapter.SOURCE_ROOT,
        'authoritative_manifest': {
            'path': adapter.SOURCE_MANIFEST,
            'sha256': adapter.sha256_file(adapter.SOURCE_MANIFEST),
        },
        'bundle_schema': adapter.BUNDLE_SCHEMA,
        'bundle_storage_dir': bundle_dir,
        'catalog': catalog_path,
        'sources': source_rows,
        'lpk': lpk,
        'records': record_rows,
        'record_count': len(record_rows),
        'totals': totals,
    }
    source_map_path = os.path.join(maps_root, 'source_map.json')
    write_json(source_map_path, source_map)

    opcode_index = {
        'schema': 'ota-bulk-opcode-index/1',
        'run_id': run_id,
        'opcodes': opcode_stats_public(stats),
    }
    opcode_index_path = os.path.join(maps_root, 'opcode_index.json')
    write_json(opcode_index_path, opcode_index)

    batch = {
        'schema': BATCH_SCHEMA,
        'run_id': run_id,
        'generated_at': utc_now(),
        'thread': 'Apeiria 47号线程',
        'issue': 'ISSUE-20261011-02',
        'mode': 'bulk-static-export-plus-runtime-load',
        'source_root': adapter.SOURCE_ROOT,
        'source_tree': source_check,
        'authoritative_inputs': {
            'version_profile': {
                'path': adapter.VERSION_PROFILE,
                'sha256': adapter.sha256_file(adapter.VERSION_PROFILE),
            },
            'source_manifest': {
                'path': adapter.SOURCE_MANIFEST,
                'sha256': adapter.sha256_file(adapter.SOURCE_MANIFEST),
            },
            'exporter': exporter_contract,
            'reference_modules': reference_contract,
            'sob_loader': {
                'path': adapter.SOB_LOADER,
                'sha256': adapter.sha256_file(adapter.SOB_LOADER),
            },
            'lpk_archive': {
                'path': lpk['path'],
                'sha256': lpk['sha256'],
                'flags': lpk['flags'],
                'entry_count': lpk['entry_count'],
            },
        },
        'denominators': {
            'files': EXPECTED_FILES,
            'bytes': EXPECTED_BYTES,
            'tob0': EXPECTED_TOB0,
            'tob_structural_exported': EXPECTED_TOB_STRUCTURAL,
            'tob_header_invalid_blocked': EXPECTED_TOB_BLOCKED,
            'sob_total': EXPECTED_SOB,
            'sob_by_format': {'SOB0': 13, 'SOB1': 1, 'SOB2': 1},
            'opaque_other': EXPECTED_OPAQUE,
            'ok': denominator_ok,
            'status_counts': status_counts,
        },
        'totals': {
            **totals,
            'bundle_files': len([r for r in source_rows
                                 if r['status'] == adapter.STATUS_EXPORTED]),
            'bundle_bytes': bundle_bytes,
            'record_index_rows': len(record_rows),
            'lpk_mapped_entries': lpk['decoded_entries'],
            'lpk_sha_mismatch': len(lpk['sha_mismatch']),
        },
        'reconciliation': {
            'bundle_ok': recon_ok,
            'bundle_checked': len(reconciliation_rows),
            'bundle_failures': [row['source_ref'] for row in reconciliation_rows
                                if not row['ok']],
            'manifest_totals_ok': totals_ok,
            'lpk_ok': lpk_ok,
            'catalog_ok': catalog_check['ok'],
            'catalog': catalog_check,
            'denominator_ok': denominator_ok,
            'all_ok': bool(recon_ok and totals_ok and lpk_ok and
                           catalog_check['ok'] and denominator_ok),
        },
        'catalog': {
            'path': catalog_path,
            'sha256': adapter.sha256_file(catalog_path),
            'rows': len(catalog_rows),
            'status_counts': catalog_check['status_counts'],
            'storage_dir': adapter.BUNDLE_DIR_NAME,
        },
        'bundles': {
            'dir': bundle_dir,
            'count': len([r for r in source_rows
                          if r['status'] == adapter.STATUS_EXPORTED]),
            'bytes': bundle_bytes,
        },
        'maps': {
            'source_map': {'path': source_map_path,
                           'sha256': adapter.sha256_file(source_map_path)},
            'resource_map': {'path': resource_path,
                             'sha256': adapter.sha256_file(resource_path)},
            'support_gaps': {'path': support_path,
                             'sha256': adapter.sha256_file(support_path)},
            'opcode_index': {'path': opcode_index_path,
                             'sha256': adapter.sha256_file(opcode_index_path)},
        },
        'resources': {
            'totals': resource_manifest['totals'],
            'by_category': resource_manifest['by_category'],
            'manifest_path': resource_path,
            'missing_refs': len(resource_manifest['missing']),
        },
        'support': {
            'summary': support_gaps['summary'],
            'unmapped_opcodes': [row['opcode'] for row in support_gaps['unmapped']],
            'path': support_path,
        },
        'sources': source_rows,
        'suggested_targets': {
            'g_module_root': ('工程\\我们没有翅膀——格雷塔迦露德与柳木原'
                              '\\编程组\\原作语义\\ota_bulk\\'),
            'g_bundles': ('工程\\我们没有翅膀——格雷塔迦露德与柳木原'
                          '\\编程组\\原作语义\\ota_bulk\\ota_bulk_bundles\\'),
            'g_catalog': ('工程\\我们没有翅膀——格雷塔迦露德与柳木原'
                          '\\编程组\\原作语义\\ota_bulk\\r_scene_bundle_catalog.tjs'),
            'g_source_map': ('工程\\我们没有翅膀——格雷塔迦露德与柳木原'
                             '\\编程组\\原作语义\\ota_bulk\\source_map.json'),
            'g_resource_map': ('工程\\我们没有翅膀——格雷塔迦露德与柳木原'
                               '\\编程组\\原作语义\\ota_bulk\\resource_map.json'),
            'g_support_gaps': ('工程\\我们没有翅膀——格雷塔迦露德与柳木原'
                               '\\编程组\\原作语义\\ota_bulk\\support_gaps.json'),
            'g_tools': [
                'ota_bulk_pipeline.py', 'ota_bulk_adapter.py',
                'ota_bulk_resource_map.py', 'verify_ota_bulk.py',
                'run_bulk.cmd'],
            'integration_patch': os.path.join(adapter.HERE, 'integration.patch'),
            'applied': False,
            'reason': ('suggestion only; G is read-only for this thread and '
                       '39 owns the runtime/native core'),
        },
        'galgame_index_delta': {
            'row': '我们没有翅膀 After Story',
            'delta_lines': 0,
            'reason': ('no game-level state change; bulk artifacts stay in the '
                       'issue workspace and do not claim a playable product'),
        },
        'limits': [
            'static per-source bundle export and a runtime catalog load test '
            'only; no scene execution, route, frame or audio/visual pass',
            'sr.tob stays blocked with R_TOB_HEADER_INVALID; its 291 bytes are '
            'retained but no bundle was invented',
            '15 SOB files are profiled as SOB0/SOB1/SOB2 and are not '
            'R-bundle compatible; they are not exported as scenes',
            '6 opaque files are retained as opaque assets, not scripts',
            'resource mapping is static against existing caches; dynamic '
            'expression targets and unresolved conditions stay unresolved',
            'the runtime load test proves catalog/registry/storage/literal '
            'consumption, not full scene semantics',
        ],
    }
    batch_path = os.path.join(adapter.HERE, 'batch_manifest.json')
    write_json(batch_path, batch)

    evidence = {
        'schema': 'ota-bulk-evidence/1',
        'run_id': run_id,
        'source_tree': source_check,
        'denominators': batch['denominators'],
        'totals': batch['totals'],
        'reconciliation': batch['reconciliation'],
        'lpk': {key: lpk[key] for key in
                ('path', 'sha256', 'size', 'flags', 'declared_count',
                 'entry_count', 'record_size', 'decoded_entries',
                 'sha_mismatch')},
        'catalog': batch['catalog'],
        'bundles': batch['bundles'],
        'maps': batch['maps'],
        'resources': batch['resources'],
        'support': batch['support'],
    }
    write_json(os.path.join(evidence_root, 'bulk_evidence.json'), evidence)

    summary = {
        'run_id': run_id,
        'converted_root': converted_root,
        'maps_root': maps_root,
        'catalog': catalog_path,
        'bundle_count': batch['bundles']['count'],
        'bundle_bytes': bundle_bytes,
        'denominators': batch['denominators'],
        'totals': batch['totals'],
        'reconciliation': batch['reconciliation'],
        'resources': batch['resources']['totals'],
        'support': batch['support']['summary'],
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
