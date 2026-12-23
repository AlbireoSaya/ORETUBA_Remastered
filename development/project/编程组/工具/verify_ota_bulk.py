#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""One meaningful self-check for the OTA bulk artifacts.

It reconciles the emitted 193-source map/catalog/bundles against the
authoritative profile manifest, re-checks the LPK archive-entry identity, the
resource mapping buckets and the opcode support aggregation, then loads the
real catalog through the current runtime adapter (`r_scene_bundle_registry.tjs`
+ `r_scene_source_player.tjs`) in the real tvpwin32 runtime on a private
desktop, including an `RLiteralRun` payload identity check.

It does not run a scene, does not translate, and does not claim audio/visual
or route completeness.  `scene_verified` is intentionally false.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from typing import Any, Dict, List, Optional, Sequence, Tuple

sys.dont_write_bytecode = True

import ota_bulk_adapter as adapter

SCHEMA = 'ota-bulk-verification/1'
DEFAULT_RUN_ID = 'bulk-20261031-01'
KANA = re.compile('[\u3040-\u30ff]')


def utc_now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat()


def sha256_file(path: str) -> str:
    return adapter.sha256_file(path)


def read_json(path: str) -> Any:
    return adapter.read_json(path)


def write_json(path: str, value: Any) -> None:
    adapter.write_json(path, value)


def check(checks: List[Dict[str, Any]], name: str, ok: bool,
          detail: Any = None) -> bool:
    checks.append({'check': name, 'ok': bool(ok), 'detail': detail})
    return bool(ok)


def load_private_desktop() -> Any:
    if not os.path.isfile(adapter.PRIVATE_DESKTOP):
        raise RuntimeError('private desktop helper missing: ' +
                           adapter.PRIVATE_DESKTOP)
    spec = importlib.util.spec_from_file_location(
        'ota_bulk_private_desktop', adapter.PRIVATE_DESKTOP)
    if spec is None or spec.loader is None:
        raise RuntimeError('private desktop import failed')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _junction(link: str, target: str) -> None:
    if os.path.isdir(link):
        return
    subprocess.run(['cmd', '/c', 'mklink', '/J', link, target],
                   check=False, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL)
    if not os.path.isdir(link):
        raise RuntimeError('junction failed: %s -> %s' % (link, target))


STARTUP = r'''try { Debug.startLogToFile(); } catch (eLog) { }
Debug.message('[BULK][START] harness');
try { Scripts.execStorage('r_scene_source_player.tjs'); Debug.message('[BULK][LOADED] player'); }
catch (e1) { Debug.message('[BULK][FAIL] player ' + ('' + e1.message)); }
try { Scripts.execStorage('r_literal_run.tjs'); Debug.message('[BULK][LOADED] literal_run'); }
catch (e1b) { Debug.message('[BULK][FAIL] literal_run ' + ('' + e1b.message)); }
try { Scripts.execStorage('r_scene_bundle_registry.tjs'); Debug.message('[BULK][LOADED] registry'); }
catch (e2) { Debug.message('[BULK][FAIL] registry ' + ('' + e2.message)); }
try { Scripts.execStorage('r_scene_bundle_catalog.tjs'); Debug.message('[BULK][LOADED] catalog'); }
catch (e3) { Debug.message('[BULK][FAIL] catalog ' + ('' + e3.message)); }

function BulkMissing(v) { var t = typeof v; return (t == 'void' || t == 'undefined' || t == 'Undefined' || v === null); }
function BulkHex2(value) { var digits = '0123456789abcdef'; var v = 0 + value; return digits.charAt((v >> 4) & 15) + digits.charAt(v & 15); }
function BulkReadByte(pos) { return 0 + global.BulkBytes[pos]; }
function BulkLoad(req) {
    var b = void;
    try { b = RSceneBundleRegistryGetBundle(req); }
    catch (e) { Debug.message('[BULK][LOAD][FAIL] req=' + req + ' code=' + ('' + e.message)); return void; }
    Debug.message('[BULK][LOAD] req=' + req + ' id=' + b.id + ' records=' + b.record_count + ' literals=' + b.literal_count + ' size=' + b.source.size);
    return b;
}

var cat = global.RSceneBundleRegistryCatalog;
var n = BulkMissing(cat) ? -1 : (0 + cat.count);
var exported = 0; var blocked = 0; var sob = 0; var opaque = 0; var exist = 0; var missing = 0;
if (n > 0) {
    for (var i = 0; i < n; i = i + 1) {
        var row = cat[i];
        var st = '' + row.status;
        if (st == 'exported') {
            exported = exported + 1;
            if (Storages.isExistentStorage('' + row.storage)) { exist = exist + 1; }
            else { missing = missing + 1; Debug.message('[BULK][STORAGE][MISS] ' + row.source); }
        } else if (st == 'blocked') { blocked = blocked + 1; }
        else if (st == 'not_bundle_compatible') { sob = sob + 1; }
        else if (st == 'opaque_asset') { opaque = opaque + 1; }
    }
}
Debug.message('[BULK][CATALOG] rows=' + n + ' exported=' + exported + ' blocked=' + blocked + ' sob=' + sob + ' opaque=' + opaque);
Debug.message('[BULK][STORAGE] exported=' + exported + ' exist=' + exist + ' missing=' + missing);

var b1 = BulkLoad('13_4f');
var b2 = BulkLoad('13_4g.tob');
var b3 = BulkLoad('11_1b');

if (!BulkMissing(b1)) {
    global.BulkBytes = RScenePlayerBytesFromHex('' + b1.source.hex);
    Debug.message('[BULK][DIAG] fnType=' + (typeof BulkReadByte) + ' bytesType=' + (typeof global.BulkBytes) + ' bytesCount=' + ((BulkMissing(global.BulkBytes)) ? -1 : (0 + global.BulkBytes.count)));
    try { var rb0 = BulkReadByte(0); Debug.message('[BULK][DIAG] byte0=' + rb0 + ' type=' + (typeof rb0)); }
    catch (eR) { Debug.message('[BULK][DIAG][ERR] readbyte ' + ('' + eR.message)); }
    try { var r0 = RLiteralRun(BulkReadByte, 0 + b1.literals[0].start, 0 + b1.literals[0].end); Debug.message('[BULK][DIAG] r0=' + r0.end + '/' + r0.payload.count); }
    catch (e0) { Debug.message('[BULK][DIAG][ERR] literal ' + ('' + e0.message)); }
    var matched = 0; var mismatch = 0; var exc = 0; var payloadBytes = 0;
    for (var k = 0; k < b1.literal_count; k = k + 1) {
        var lit = b1.literals[k];
        try {
            var r = RLiteralRun(BulkReadByte, 0 + lit.start, 0 + lit.end);
            var got = '';
            for (var j = 0; j < r.payload.count; j = j + 1) { got = got + BulkHex2(r.payload[j]); }
            if (got == lit.payload_hex) { matched = matched + 1; } else { mismatch = mismatch + 1; }
            payloadBytes = payloadBytes + r.payload.count;
        } catch (eLit) { exc = exc + 1; if (exc <= 3) Debug.message('[BULK][LITERAL][ERR] ' + ('' + eLit.message)); }
    }
    Debug.message('[BULK][LITERAL] bundle=' + b1.id + ' count=' + b1.literal_count + ' matched=' + matched + ' mismatch=' + mismatch + ' exceptions=' + exc + ' payload_bytes=' + payloadBytes);
}

try { var xb = RSceneBundleRegistryGetBundle('sr'); Debug.message('[BULK][BLOCKED] req=sr unexpected=1 id=' + xb.id); }
catch (eB) { Debug.message('[BULK][BLOCKED] req=sr ok=1 code=' + ('' + eB.message)); }
try { var yb = RSceneBundleRegistryGetBundle('user_var'); Debug.message('[BULK][BLOCKED] req=user_var unexpected=1 id=' + yb.id); }
catch (eC) { Debug.message('[BULK][BLOCKED] req=user_var ok=1 code=' + ('' + eC.message)); }
try { var zb = RSceneBundleRegistryGetBundle('no_such_source'); Debug.message('[BULK][BLOCKED] req=no_such_source unexpected=1 id=' + zb.id); }
catch (eD) { Debug.message('[BULK][BLOCKED] req=no_such_source ok=1 code=' + ('' + eD.message)); }

Debug.message('[BULK][DONE] ok=1');
var w = new Window();
w.width = 320; w.height = 200; w.visible = true;
var t = new Timer(function () { try { w.close(); } catch (eW) { } }, '');
t.interval = 600; t.enabled = true;
'''


def build_harness(verify_root: str, converted_root: str) -> Dict[str, Any]:
    game = os.path.join(verify_root, 'game')
    savedata = os.path.join(verify_root, 'savedata')
    tmp = os.path.join(verify_root, 'tmp')
    for path in (game, savedata, tmp):
        os.makedirs(path, exist_ok=True)
    copied = []
    for name in ('r_scene_source_player.tjs', 'r_scene_bundle_registry.tjs',
                 'r_literal_run.tjs'):
        source = os.path.join(adapter.K11_GAME, name)
        if not os.path.isfile(source):
            raise RuntimeError('adapter module missing: ' + source)
        target = os.path.join(game, name)
        shutil.copyfile(source, target)
        copied.append({'name': name, 'source': source,
                       'sha256': sha256_file(target),
                       'bytes': os.path.getsize(target)})
    catalog_src = os.path.join(converted_root, 'r_scene_bundle_catalog.tjs')
    catalog_dst = os.path.join(game, 'r_scene_bundle_catalog.tjs')
    shutil.copyfile(catalog_src, catalog_dst)
    copied.append({'name': 'r_scene_bundle_catalog.tjs',
                   'source': catalog_src,
                   'sha256': sha256_file(catalog_dst),
                   'bytes': os.path.getsize(catalog_dst)})
    bundle_target = os.path.join(converted_root, adapter.BUNDLE_DIR_NAME)
    bundle_link = os.path.join(game, adapter.BUNDLE_DIR_NAME)
    _junction(bundle_link, bundle_target)
    adapter.write_text(os.path.join(game, 'startup.tjs'), STARTUP)
    return {
        'game': game,
        'savedata': savedata,
        'tmp': tmp,
        'copied': copied,
        'startup_sha256': sha256_file(os.path.join(game, 'startup.tjs')),
        'bundle_link': bundle_link,
        'bundle_target': bundle_target,
    }


def run_harness(harness: Dict[str, Any], timeout: int) -> Dict[str, Any]:
    runner = load_private_desktop()
    savedata = harness['savedata']
    log_path = os.path.join(savedata, 'krkr.console.log')
    if os.path.exists(log_path):
        os.remove(log_path)
    env = os.environ.copy()
    env['TMP'] = harness['tmp']
    env['TEMP'] = harness['tmp']
    env['TMPDIR'] = harness['tmp']
    env['PYTHONDONTWRITEBYTECODE'] = '1'
    command = [
        adapter.RUNTIME_EXE, harness['game'],
        '-datapath=' + savedata + os.sep,
        '-logdir=' + savedata + os.sep,
        '-userconf=no',
    ]
    launch = runner.run_private(command, cwd=adapter.ROOT, env=env,
                                timeout=timeout)
    raw = b''
    if os.path.isfile(log_path):
        raw = open(log_path, 'rb').read()
    text = raw.decode('utf-16-le', errors='replace') if raw else ''
    lines = [line.strip() for line in text.splitlines()
             if '[BULK]' in line]
    return {
        'launch': launch,
        'log_path': log_path,
        'log_exists': os.path.isfile(log_path),
        'log_sha256': sha256_file(log_path) if os.path.isfile(log_path) else None,
        'log_bytes': len(raw),
        'lines': lines,
    }


def parse_markers(lines: Sequence[str]) -> Dict[str, Any]:
    markers: Dict[str, Any] = {
        'catalog': None, 'storage': None, 'loads': {}, 'literal': None,
        'blocked': {}, 'done': 0, 'fail': [],
    }
    for line in lines:
        match = re.search(
            r'\[BULK\]\[CATALOG\] rows=(-?\d+) exported=(\d+) blocked=(\d+) '
            r'sob=(\d+) opaque=(\d+)', line)
        if match:
            markers['catalog'] = {
                'rows': int(match.group(1)),
                'exported': int(match.group(2)),
                'blocked': int(match.group(3)),
                'sob': int(match.group(4)),
                'opaque': int(match.group(5)),
            }
            continue
        match = re.search(
            r'\[BULK\]\[STORAGE\] exported=(\d+) exist=(\d+) missing=(\d+)',
            line)
        if match:
            markers['storage'] = {
                'exported': int(match.group(1)),
                'exist': int(match.group(2)),
                'missing': int(match.group(3)),
            }
            continue
        match = re.search(
            r'\[BULK\]\[LOAD\] req=(\S+) id=(\S+) records=(\d+) '
            r'literals=(\d+) size=(\d+)', line)
        if match:
            markers['loads'][match.group(1)] = {
                'id': match.group(2),
                'records': int(match.group(3)),
                'literals': int(match.group(4)),
                'size': int(match.group(5)),
            }
            continue
        match = re.search(
            r'\[BULK\]\[LITERAL\] bundle=(\S+) count=(\d+) matched=(\d+) '
            r'mismatch=(\d+) exceptions=(\d+) payload_bytes=(\d+)', line)
        if match:
            markers['literal'] = {
                'bundle': match.group(1),
                'count': int(match.group(2)),
                'matched': int(match.group(3)),
                'mismatch': int(match.group(4)),
                'exceptions': int(match.group(5)),
                'payload_bytes': int(match.group(6)),
            }
            continue
        match = re.search(r'\[BULK\]\[BLOCKED\] req=(\S+) ok=1 code=(.*)',
                          line)
        if match:
            markers['blocked'][match.group(1)] = match.group(2).strip()
            continue
        if '[BULK][DONE] ok=1' in line:
            markers['done'] += 1
            continue
        if '[BULK][FAIL]' in line:
            markers['fail'].append(line[:300])
    return markers


def _find_source(sources: Sequence[Dict[str, Any]],
                 source_id: str) -> Optional[Dict[str, Any]]:
    for row in sources:
        if str(row.get('source_id')) == source_id:
            return row
    return None


def verify(run_id: str, timeout: int) -> Dict[str, Any]:
    h = adapter.HERE
    d = adapter.D_ROOT
    converted_root = os.path.join(d, 'converted', run_id)
    maps_root = os.path.join(d, 'maps', run_id)
    evidence_root = os.path.join(d, 'evidence', run_id)
    verify_root = os.path.join(d, 'verify-run', run_id)
    checks: List[Dict[str, Any]] = []
    if not os.path.isdir(converted_root) or not os.path.isdir(maps_root):
        raise SystemExit('[verify][FATAL] run not found: ' + run_id)
    os.makedirs(evidence_root, exist_ok=True)

    batch = read_json(os.path.join(h, 'batch_manifest.json'))
    resource = read_json(os.path.join(h, 'resource_manifest.json'))
    support = read_json(os.path.join(h, 'support_gaps.json'))
    source_map = read_json(os.path.join(maps_root, 'source_map.json'))
    opcode_index = read_json(os.path.join(maps_root, 'opcode_index.json'))
    catalog_rows = read_json(os.path.join(converted_root, 'catalog_rows.json'))

    # 1. source tree identity (re-hash every one of the 193 files).
    sources = source_map.get('sources') or []
    by_file = {str(row.get('file')): row for row in sources}
    file_names = sorted(os.listdir(adapter.SOURCE_ROOT))
    files = [name for name in file_names
             if os.path.isfile(os.path.join(adapter.SOURCE_ROOT, name))]
    sha_mismatch = []
    total_bytes = 0
    for name in files:
        path = os.path.join(adapter.SOURCE_ROOT, name)
        total_bytes += os.path.getsize(path)
        row = by_file.get(name)
        if row is None or sha256_file(path) != row.get('sha256'):
            sha_mismatch.append(name)
    check(checks, 'source_tree', (
        len(files) == 193 and total_bytes == 4805252 and
        not sha_mismatch and len(sources) == 193),
        {'files': len(files), 'bytes': total_bytes,
         'sha_mismatch': sha_mismatch, 'source_rows': len(sources)})

    # 2. denominators and status split.
    den = batch.get('denominators') or {}
    status = den.get('status_counts') or {}
    check(checks, 'denominators', bool(
        den.get('ok') and den.get('files') == 193 and
        den.get('bytes') == 4805252 and den.get('tob0') == 172 and
        status.get('exported') == 171 and status.get('blocked') == 1 and
        status.get('not_bundle_compatible') == 15 and
        status.get('opaque_asset') == 6), den)

    # 3. catalog rows, uniqueness and storage existence.
    catalog_check = adapter.validate_catalog_rows(catalog_rows)
    bundle_dir = os.path.join(converted_root, adapter.BUNDLE_DIR_NAME)
    bundle_files = sorted(os.listdir(bundle_dir)) if os.path.isdir(bundle_dir) else []
    storage_missing = []
    storage_sha_mismatch = []
    for row in catalog_rows:
        if row.get('status') != adapter.STATUS_EXPORTED:
            if row.get('storage'):
                storage_missing.append('unexpected_storage:' + str(row.get('source')))
            continue
        path = os.path.join(converted_root,
                            str(row['storage']).replace('/', os.sep))
        if not os.path.isfile(path):
            storage_missing.append(str(row.get('source')))
            continue
        source_row = by_file.get(str(row.get('source')))
        if source_row is None or sha256_file(path) != source_row.get('bundle_sha256'):
            storage_sha_mismatch.append(str(row.get('source')))
    check(checks, 'catalog', bool(
        catalog_check['ok'] and len(catalog_rows) == 193 and
        len(bundle_files) == 171 and not storage_missing and
        not storage_sha_mismatch),
        {'rows': len(catalog_rows),
         'status_counts': catalog_check.get('status_counts'),
         'bundle_files': len(bundle_files),
         'storage_missing': storage_missing,
         'storage_sha_mismatch': storage_sha_mismatch,
         'errors': catalog_check.get('errors')})

    # 4. source map / bundle reconciliation.
    exported = [row for row in sources
                if row.get('status') == adapter.STATUS_EXPORTED]
    record_rows = source_map.get('records') or []
    per_source_records: Dict[str, int] = {}
    for row in record_rows:
        ref = str(row.get('source_ref'))
        per_source_records[ref] = per_source_records.get(ref, 0) + 1
    record_mismatch = []
    for row in exported:
        ref = str(row.get('source_ref'))
        if per_source_records.get(ref, 0) != int(row.get('record_count') or 0):
            record_mismatch.append(ref)
    totals = batch.get('totals') or {}
    check(checks, 'source_map', bool(
        len(record_rows) == 72881 and
        len(exported) == 171 and
        not record_mismatch and
        int(totals.get('records') or 0) == 72881 and
        int(totals.get('literals') or 0) == 18027 and
        int(totals.get('standalone') or 0) == 94 and
        int(totals.get('terminators') or 0) == 171 and
        int(totals.get('unknown_segments') or 0) == 0),
        {'record_rows': len(record_rows),
         'exported_sources': len(exported),
         'record_mismatch': record_mismatch,
         'totals': totals})

    # 5. LPK archive-entry identity.
    lpk = source_map.get('lpk') or {}
    lpk_entries = lpk.get('entries') or {}
    lpk_bad = [name for name, row in lpk_entries.items()
               if row.get('status') == 'mapped' and not row.get('sha_match')]
    script_row = by_file.get('SCRIPT.LPK') or {}
    check(checks, 'lpk_identity', bool(
        int(lpk.get('entry_count') or 0) == 192 and
        int(lpk.get('decoded_entries') or 0) == 192 and
        not lpk.get('sha_mismatch') and not lpk_bad and
        (script_row.get('lpk_entry') or {}).get('status') == 'NOT_IN_ARCHIVE'),
        {'entry_count': lpk.get('entry_count'),
         'decoded_entries': lpk.get('decoded_entries'),
         'sha_mismatch': lpk.get('sha_mismatch'),
         'bad_entries': lpk_bad[:5],
         'archive_sha256': lpk.get('sha256')})

    # 6. resource mapping buckets.
    refs = resource.get('refs') or []
    ref_ids = [str(row.get('ref_id')) for row in refs]
    duplicate_refs = len(ref_ids) - len(set(ref_ids))
    resolved = [row for row in refs if row.get('status') == 'resolved']
    unsupported = [row for row in refs
                   if row.get('status') == 'resolved_unsupported']
    missing = [row for row in refs if row.get('status') == 'missing']
    bad_assets = []
    for row in resolved + unsupported:
        asset = row.get('ota_asset') or {}
        path = asset.get('path')
        if not path or not os.path.isfile(path):
            bad_assets.append(str(row.get('ref_id')))
        elif os.path.getsize(path) != int(asset.get('bytes') or -1):
            bad_assets.append(str(row.get('ref_id')))
    missing_with_asset = [row.get('ref_id') for row in missing
                          if row.get('ota_asset')]
    # Re-check a deterministic sample of hashes and every missing entry.
    sample = sorted(resolved, key=lambda row: str(row.get('ref_id')))[::500]
    sample_bad = []
    for row in sample:
        asset = row.get('ota_asset') or {}
        if sha256_file(asset['path']) != asset.get('sha256'):
            sample_bad.append(str(row.get('ref_id')))
    inventory = read_json(adapter.OTA_INVENTORY)
    inventory_names = {}
    for entry in inventory.get('entries') or []:
        inventory_names.setdefault(str(entry.get('archive')), set()).add(
            str(entry.get('orig_name') or '').lower())
    missing_still_absent = []
    for row in missing:
        archive = str(row.get('archive') or '')
        entry = str(row.get('entry') or '').lower()
        if entry in inventory_names.get(archive, set()):
            missing_still_absent.append(str(row.get('ref_id')))
    totals_r = resource.get('totals') or {}
    check(checks, 'resources', bool(
        len(refs) == 11729 and len(resolved) == 11718 and
        len(unsupported) == 3 and len(missing) == 8 and
        duplicate_refs == 0 and not bad_assets and
        not missing_with_asset and not sample_bad and
        not missing_still_absent and
        int(totals_r.get('dynamic_expression_sites') or 0) == 363 and
        int(totals_r.get('unresolved_conditions') or 0) == 24),
        {'refs': len(refs), 'resolved': len(resolved),
         'resolved_unsupported': len(unsupported),
         'missing': len(missing), 'duplicate_refs': duplicate_refs,
         'bad_assets': bad_assets[:5], 'missing_with_asset': missing_with_asset,
         'sample_hashes_checked': len(sample), 'sample_bad': sample_bad,
         'missing_still_absent': missing_still_absent,
         'dynamic_expression_sites': totals_r.get('dynamic_expression_sites'),
         'unresolved_conditions': totals_r.get('unresolved_conditions')})

    # 7. opcode support aggregation.
    summary = support.get('summary') or {}
    opcodes = support.get('opcodes') or []
    opcode_records = sum(int(row.get('records') or 0) for row in opcodes)
    unmapped = support.get('unmapped') or []
    op95 = [row for row in opcodes if int(row.get('opcode')) == 95]
    check(checks, 'support', bool(
        int(summary.get('opcodes_observed') or 0) == 79 and
        int(summary.get('opcodes_supported') or 0) == 53 and
        int(summary.get('opcodes_unmapped') or 0) == 26 and
        int(summary.get('records_total') or 0) == 72881 and
        int(summary.get('records_unmapped') or 0) == 362 and
        opcode_records == 72881 and len(unmapped) == 26 and
        len(op95) == 1 and op95[0].get('supported') is True and
        op95[0].get('support') != 'unmapped' and
        not any(int(row.get('opcode')) == 95 for row in unmapped) and
        len(support.get('approximations') or []) >= 3),
        {'summary': summary, 'opcode_records': opcode_records,
         'unmapped_opcodes': [row.get('opcode') for row in unmapped],
         'op95': op95[0] if op95 else None})

    # 8. runtime catalog/registry/storage/literal consumption.
    harness = build_harness(verify_root, converted_root)
    run = run_harness(harness, timeout)
    markers = parse_markers(run['lines'])
    log_copy = os.path.join(evidence_root, 'runtime_load.log')
    if run['log_exists']:
        shutil.copyfile(run['log_path'], log_copy)
        log_copy_sha = sha256_file(log_copy)
    else:
        log_copy_sha = None
    source_13_4f = _find_source(sources, '13_4f') or {}
    source_13_4g = _find_source(sources, '13_4g') or {}
    source_11_1b = _find_source(sources, '11_1b') or {}
    load_13_4f = (markers['loads'] or {}).get('13_4f') or {}
    load_13_4g = (markers['loads'] or {}).get('13_4g.tob') or {}
    load_11_1b = (markers['loads'] or {}).get('11_1b') or {}
    literal = markers['literal'] or {}
    blocked = markers['blocked'] or {}
    runtime_ok = bool(
        markers['catalog'] == {'rows': 193, 'exported': 171,
                               'blocked': 1, 'sob': 15, 'opaque': 6} and
        markers['storage'] == {'exported': 171, 'exist': 171, 'missing': 0} and
        load_13_4f.get('id') == source_13_4f.get('bundle_id') and
        load_13_4f.get('records') == source_13_4f.get('record_count') and
        load_13_4f.get('literals') == source_13_4f.get('literal_count') and
        load_13_4f.get('size') == source_13_4f.get('size') and
        load_13_4g.get('id') == source_13_4g.get('bundle_id') and
        load_11_1b.get('id') == source_11_1b.get('bundle_id') and
        literal.get('count') == 324 and literal.get('matched') == 324 and
        literal.get('mismatch') == 0 and literal.get('exceptions') == 0 and
        len(blocked) == 3 and all('R_SCENE_BUNDLE_NOT_FOUND' in value
                                  for value in blocked.values()) and
        markers['done'] == 1 and not markers['fail'])
    check(checks, 'runtime_load', runtime_ok, {
        'catalog': markers['catalog'], 'storage': markers['storage'],
        'loads': markers['loads'], 'literal': markers['literal'],
        'blocked': markers['blocked'], 'done': markers['done'],
        'fail': markers['fail'],
        'log_path': run['log_path'], 'log_sha256': run['log_sha256'],
        'log_copy': log_copy, 'log_copy_sha256': log_copy_sha,
        'launch': run['launch'],
        'harness_startup_sha256': harness['startup_sha256'],
        'harness_modules': harness['copied'],
    })

    # 9. privacy: H manifests must not contain kana script text.
    kana_hits = 0
    for name in ('batch_manifest.json', 'resource_manifest.json',
                 'support_gaps.json'):
        path = os.path.join(h, name)
        if os.path.isfile(path):
            kana_hits += len(KANA.findall(
                open(path, 'r', encoding='utf-8').read()))
    check(checks, 'no_script_text_in_manifests', kana_hits == 0,
          {'kana_hits': kana_hits})

    # 10. commands/readme presence.
    check(checks, 'delivery_surface', all(
        os.path.isfile(os.path.join(h, name))
        for name in ('run_bulk.cmd', 'README.md', 'integration.patch')),
        {'files': sorted(name for name in os.listdir(h)
                         if name in ('run_bulk.cmd', 'README.md',
                                     'integration.patch'))})

    static_ok = all(row['ok'] for row in checks
                    if row['check'] != 'runtime_load')
    ok = all(row['ok'] for row in checks)
    payload = {
        'schema': SCHEMA,
        'generated_at': utc_now(),
        'run_id': run_id,
        'ok': ok,
        'static_ok': static_ok,
        'runtime_ok': runtime_ok,
        'stages': {
            'parsed': {
                'ok': True,
                'detail': ('193 source files / 4,805,252 B; 172 TOB0 with '
                           '171 structurally exported and 1 header-invalid; '
                           '15 SOB0/1/2; 6 opaque; 72,881 records; 18,027 '
                           'literals; 94 standalone; 171 terminators'),
            },
            'implemented': {
                'ok': runtime_ok,
                'detail': ('193-row addressable catalog; 171 runtime bundle '
                           'storages; real registry load + RLiteralRun payload '
                           'identity on 13_4f; explicit blocked rows'),
            },
            'scene_verified': {
                'ok': False,
                'detail': ('not attempted: no scene execution, no route, no '
                           'frame or audio/visual verification'),
            },
        },
        'checks': checks,
        'counts': {
            'sources': 193,
            'tob0': 172,
            'bundles': 171,
            'blocked': 1,
            'sob': 15,
            'opaque': 6,
            'records': 72881,
            'literals': 18027,
            'standalone': 94,
            'terminators': 171,
            'lpk_entries': 192,
            'resource_refs': 11729,
            'resource_resolved': 11718,
            'resource_unsupported': 3,
            'resource_missing': 8,
            'dynamic_expression_sites': 363,
            'unresolved_conditions': 24,
            'opcodes_observed': 79,
            'opcodes_supported': 53,
            'opcodes_unmapped': 26,
            'records_unmapped': 362,
        },
        'hashes': {
            'catalog': sha256_file(os.path.join(
                converted_root, 'r_scene_bundle_catalog.tjs')),
            'source_map': sha256_file(os.path.join(maps_root,
                                                   'source_map.json')),
            'resource_map': sha256_file(os.path.join(maps_root,
                                                     'resource_map.json')),
            'support_gaps': sha256_file(os.path.join(maps_root,
                                                     'support_gaps.json')),
            'batch_manifest': sha256_file(os.path.join(
                h, 'batch_manifest.json')),
            'resource_manifest': sha256_file(os.path.join(
                h, 'resource_manifest.json')),
            'runtime_log': log_copy_sha,
        },
        'runtime': {
            'log_path': run['log_path'],
            'log_sha256': run['log_sha256'],
            'log_copy': log_copy,
            'log_copy_sha256': log_copy_sha,
            'markers': markers,
            'harness': harness,
        },
        'limits': [
            'runtime load evidence is catalog/registry/storage/RLiteralRun '
            'consumption only; no scene step, no input wait, no route',
            'no pixel/audio/human verification; type86 opacity and host '
            'projections remain target-equivalent approximations',
            'sr.tob stays blocked (R_TOB_HEADER_INVALID) and 15 SOB files are '
            'not R-bundle compatible; they are not counted as scenes',
            'resource mapping is static against existing caches; dynamic '
            'expression targets and unresolved conditions remain unresolved',
        ],
    }
    write_json(os.path.join(h, 'verification.json'), payload)
    return payload


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--run-id', default=DEFAULT_RUN_ID)
    parser.add_argument('--timeout', type=int, default=45)
    args = parser.parse_args(argv)
    try:
        payload = verify(args.run_id, args.timeout)
    except Exception as exc:
        print('[verify][FATAL] %s: %s' % (type(exc).__name__, str(exc)[:800]),
              file=sys.stderr)
        return 2
    print(json.dumps({
        'ok': payload['ok'],
        'static_ok': payload['static_ok'],
        'runtime_ok': payload['runtime_ok'],
        'counts': payload['counts'],
        'checks': [{'check': row['check'], 'ok': row['ok']}
                   for row in payload['checks']],
    }, ensure_ascii=False, indent=2))
    return 0 if payload['ok'] else 3


if __name__ == '__main__':
    sys.exit(main())
