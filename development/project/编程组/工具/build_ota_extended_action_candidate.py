#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build/run the OTA op99/op100 long-tail action provider candidate.

The candidate is materialised from the frozen 39E scene-continuity candidate
(read-only): top-level code files are copied, asset containers are junctions,
and only the new provider/adapter/resource data/sliced representative bundle
are added.  A real source record is selected from the frozen bulk run
(`bulk-20261031-01`) and the existing source player executes it.

No original script text, asset pixels or PE bytes are printed; logs carry only
resource identifiers, hashes, counts, offsets and statuses.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import shutil
import stat
import struct
import subprocess
import sys
from typing import Any, Dict, List, Optional, Sequence, Tuple

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = r'E:\ZCode Workspace\Galgame'
ISSUE = os.path.join(ROOT, '子代理工作区', 'ISSUE-20261011-02')
D_ROOT = (r'D:\E盘暂存\codex借用\ISSUE-20261011-02'
          r'\dispatch-20261101-node6-ota-extended-actions')
H0 = os.path.join(ISSUE, 'dispatch-20261031-node6-ota-bulk')
D0 = (r'D:\E盘暂存\codex借用\ISSUE-20261011-02'
      r'\dispatch-20261031-node6-ota-bulk')
RUN = 'bulk-20261031-01'
SCENE_BASE = (r'D:\E盘暂存\codex借用\ISSUE-20261011-02'
              r'\dispatch-20261031-node5-ota-scene-continuity\candidate')
SCENE_GAME = os.path.join(SCENE_BASE, 'game')
SCENE_RUNTIME = os.path.join(SCENE_BASE, 'runtime')
OTA_ASSET_ROOT = os.path.join(
    ROOT, '工程', '我们没有翅膀——格雷塔迦露德与柳木原',
    '资源组', 'krkr素材库', 'ota')
OTA_INVENTORY = os.path.join(OTA_ASSET_ROOT, '_清单.json')
PRIVATE_DESKTOP = os.path.join(
    ROOT, '工程', '我们没有翅膀——格雷塔迦露德与柳木原',
    '编程组', '工具', 'r_private_desktop_process.py')
BULK_RESOURCE = os.path.join(H0, 'resource_manifest.json')
BULK_SUPPORT = os.path.join(H0, 'support_gaps.json')
CASES = {
    'op99_21_1a': {'source': '21_1a.tob', 'opcode': 99},
    'op100_21_2a': {'source': '21_2a.tob', 'opcode': 100},
    'op100_31_1': {'source': '31_1.tob', 'opcode': 100},
}
CONTAINER_DIRS = {
    'assets', 'audio_assets', 'bundles', 'elg_assets', 'eyecatch', 'movies',
    'original_otr', 'story', 'story_assets', 'story_assets_13_4g',
}


class BuildError(Exception):
    pass


def _sha256(path: str) -> str:
    import hashlib
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        for block in iter(lambda: handle.read(1 << 20), b''):
            digest.update(block)
    return digest.hexdigest()


def _write_json(path: str, value: Any) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2, sort_keys=True)
        handle.write('\n')


def _write_text(path: str, text: str) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as handle:
        handle.write(text)


def _tjs_string(value: str) -> str:
    out = ['"']
    for ch in value:
        code = ord(ch)
        if ch == '\\':
            out.append('\\\\')
        elif ch == '"':
            out.append('\\"')
        elif ch == '\n':
            out.append('\\n')
        elif ch == '\r':
            out.append('\\r')
        elif ch == '\t':
            out.append('\\t')
        elif 32 <= code <= 126:
            out.append(ch)
        else:
            out.append('\\x%04x' % code)
    out.append('"')
    return ''.join(out)


def _is_reparse(path: str) -> bool:
    try:
        attrs = os.lstat(path).st_file_attributes
    except (AttributeError, OSError):
        return False
    return bool(attrs & getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 0x400))


def _junction(link: str, target: str) -> None:
    if os.path.exists(link) or os.path.islink(link):
        raise BuildError('junction exists: ' + link)
    command = 'mklink /J "%s" "%s"' % (link, target)
    proc = subprocess.run(command, shell=True, capture_output=True, text=True,
                          encoding='mbcs', errors='replace')
    if proc.returncode != 0 or not os.path.isdir(link):
        raise BuildError('junction failed: %s -> %s rc=%d %s' % (
            link, target, proc.returncode,
            (proc.stdout or proc.stderr or '')[:300]))
    if os.path.normcase(os.path.realpath(link)) != os.path.normcase(
            os.path.realpath(target)):
        raise BuildError('junction target mismatch: ' + link)


def materialize_game(src: str, dst: str) -> Dict[str, Any]:
    os.makedirs(dst)
    copied_files = 0
    copied_bytes = 0
    junctions = []
    for name in sorted(os.listdir(src)):
        sp = os.path.join(src, name)
        dp = os.path.join(dst, name)
        if os.path.isdir(sp):
            if _is_reparse(sp) or name in CONTAINER_DIRS:
                target = os.path.realpath(sp)
                _junction(dp, target)
                junctions.append({'name': name, 'target': target})
                continue
            for root, dirs, files in os.walk(sp):
                dirs[:] = [d for d in dirs
                           if not _is_reparse(os.path.join(root, d))]
                rel = os.path.relpath(root, sp)
                target_dir = dp if rel == '.' else os.path.join(dp, rel)
                os.makedirs(target_dir, exist_ok=True)
                for filename in files:
                    source_file = os.path.join(root, filename)
                    dest_file = os.path.join(target_dir, filename)
                    shutil.copy2(source_file, dest_file)
                    copied_files += 1
                    copied_bytes += os.path.getsize(source_file)
        else:
            shutil.copy2(sp, dp)
            copied_files += 1
            copied_bytes += os.path.getsize(sp)
    return {'copied_files': copied_files, 'copied_bytes': copied_bytes,
            'junctions': junctions}


def load_exporter() -> Any:
    sys.path.insert(0, H0)
    import ota_bulk_adapter as adapter
    return adapter, adapter.load_exporter()


def load_private_desktop() -> Any:
    spec = importlib.util.spec_from_file_location(
        'ota_ext_private_desktop', PRIVATE_DESKTOP)
    if spec is None or spec.loader is None:
        raise BuildError('private desktop import failed')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def slice_bundle(exporter: Any, adapter: Any, source: str,
                 opcode: int) -> Dict[str, Any]:
    path = os.path.join(adapter.SOURCE_ROOT, source)
    data = open(path, 'rb').read()
    bundle = exporter.build_bundle(
        data, source, workspace=ROOT,
        inline_reference=adapter.INLINE_REFERENCE,
        literal_reference=adapter.LITERAL_REFERENCE)
    index = None
    for i, record in enumerate(bundle.get('records') or []):
        if int(record.get('opcode') or 0) == opcode:
            index = i
            break
    if index is None:
        raise BuildError('opcode %d not found in %s' % (opcode, source))
    records = bundle['records'][index:index + 4]
    if not records:
        raise BuildError('empty slice for %s op%d' % (source, opcode))
    bundle['records'] = records
    bundle['record_count'] = len(records)
    entry_offset = int(records[0]['start'])
    return {
        'bundle': bundle,
        'entry_offset': entry_offset,
        'opcode': opcode,
        'source': source,
        'source_sha256': bundle['source']['sha256'],
        'bundle_id': bundle['id'],
        'record_start': entry_offset,
        'record_ordinal': int(records[0].get('ordinal') or 0),
        'record_count': len(records),
        'tjs': exporter.build_bundle_tjs(bundle),
    }


def _png_size(path: str) -> Tuple[int, int]:
    raw = open(path, 'rb').read(33)
    if raw[:8] != b'\x89PNG\r\n\x1a\n':
        raise BuildError('not a PNG: ' + path)
    width, height = struct.unpack('>II', raw[16:24])
    return int(width), int(height)


def resource_entries() -> List[Dict[str, Any]]:
    resource = json.load(open(BULK_RESOURCE, encoding='utf-8'))
    inventory = json.load(open(OTA_INVENTORY, encoding='utf-8'))
    adapter, exporter = load_exporter()
    inv = {}
    for entry in inventory.get('entries') or []:
        inv[(entry.get('archive'), str(entry.get('orig_name') or '').lower())] = entry
    wanted: Dict[str, Dict[str, Any]] = {}
    for row in resource.get('refs') or []:
        ops = set(int(op) for op in row.get('opcodes') or [])
        if not (ops & {99, 100}):
            continue
        category = str(row.get('category'))
        if category not in ('PIC',):
            continue
        entry_name = str(row.get('entry'))
        asset = row.get('ota_asset') or {}
        path = asset.get('path')
        if not path or not os.path.isfile(path):
            raise BuildError('resource asset missing: ' + str(row.get('ref_id')))
        rel = os.path.relpath(path, OTA_ASSET_ROOT).replace(os.sep, '/')
        width, height = _png_size(path)
        key = category + '\\' + entry_name.upper()
        wanted[key] = {
            'path': key,
            'png': 'ota_pic_assets/' + rel,
            'width': width,
            'height': height,
            'png_sha256': str(asset.get('sha256') or _sha256(path)),
            'png_size': os.path.getsize(path),
            'original': '%s:%s' % (row.get('archive'), entry_name.upper()),
            'original_sha256': '',
            'original_size': 0,
            'ref_id': row.get('ref_id'),
            'opcodes': sorted(ops),
        }
    # Rule overlays used by op100 (SYS\RULE%03d.ELG) across every op100 source.
    op100_sources = ('21_2a.tob', '31_1.tob', '33_1.tob', '41_4.tob',
                     '42_1.tob')
    rules = set()
    for source in op100_sources:
        data = open(os.path.join(adapter.SOURCE_ROOT, source), 'rb').read()
        bundle = exporter.build_bundle(
            data, source, workspace=ROOT,
            inline_reference=adapter.INLINE_REFERENCE,
            literal_reference=adapter.LITERAL_REFERENCE)
        for record in bundle.get('records') or []:
            if int(record.get('opcode') or 0) != 100:
                continue
            ints = [int(item.get('value') or 0)
                    for item in record.get('items') or []
                    if item.get('kind') == 'integer']
            if ints:
                rules.add(ints[0])
    for number in sorted(rules):
        name = 'rule%03d.elg' % number
        entry = inv.get(('SYS.LPK', name))
        if entry is None:
            raise BuildError('rule entry missing: ' + name)
        rel = str(entry.get('out_relpath') or '').replace('/', '/')
        asset_path = os.path.join(OTA_ASSET_ROOT, rel.replace('/', os.sep))
        if not os.path.isfile(asset_path):
            raise BuildError('rule png missing: ' + asset_path)
        width, height = _png_size(asset_path)
        key = 'SYS\\RULE%03d.ELG' % number
        wanted[key] = {
            'path': key,
            'png': 'ota_pic_assets/' + rel,
            'width': width,
            'height': height,
            'png_sha256': _sha256(asset_path),
            'png_size': os.path.getsize(asset_path),
            'original': 'SYS.LPK:' + name.upper(),
            'original_sha256': '',
            'original_size': 0,
            'ref_id': 'SYS:rule%03d.elg' % number,
            'opcodes': [100],
        }
    return [wanted[key] for key in sorted(wanted)]


def write_resource_data(path: str, entries: Sequence[Dict[str, Any]]) -> None:
    lines = [
        '// generated by build_candidate.py; existing exported PNG cache only',
        'global.OTAExtResourceData = %[',
        "    schema: 'ota-extended-resource/1',",
        "    source: 'bulk-20261031-01 resource_map + ota exported PNG cache',",
        '    entries: [',
    ]
    for index, entry in enumerate(entries):
        fields = []
        for key in ('path', 'png', 'width', 'height', 'png_sha256',
                    'png_size', 'original', 'original_sha256', 'original_size'):
            value = entry[key]
            if isinstance(value, int):
                fields.append('%s: %d' % (key, value))
            else:
                fields.append('%s: %s' % (key, _tjs_string(str(value))))
        suffix = ',' if index + 1 < len(entries) else ''
        lines.append('        %%[%s]%s' % (', '.join(fields), suffix))
    lines += ['    ]', '];', '']
    _write_text(path, '\n'.join(lines))


BOOT_PREFIX = '''// generated by build_candidate.py: OTA extended action representative boot
var OTAExpectedBundleId = %(bundle_id)s;
var OTAExpectedSourceSha = %(source_sha)s;
var OTAExpectedEntryOffset = %(entry_offset)d;
try {
    Scripts.execStorage('r_source_text_record_backend.tjs');
    Scripts.execStorage('ota_param_marshal.tjs');
    Scripts.execStorage('ota_action_native.tjs');
    Scripts.execStorage('ota_native_provider.tjs');
    Scripts.execStorage('ota_context_data.tjs');
    Scripts.execStorage('ota_context_native.tjs');
    Scripts.execStorage('ota_scene_bridge.tjs');
    Scripts.execStorage('ota_resource_native.tjs');
    Scripts.execStorage('ota_object_manager_native.tjs');
    Scripts.execStorage('ota_object_resource_data.tjs');
    Scripts.execStorage('ota_object_action_adapter.tjs');
    Scripts.execStorage('ota_object_effect_native.tjs');
    Scripts.execStorage('ota_object_effect_action_adapter.tjs');
    Scripts.execStorage('ota_renderer_transition_native.tjs');
    Scripts.execStorage('ota_renderer_transition_action_adapter.tjs');
    Scripts.execStorage('ota_first_scene_actions_native.tjs');
    OTASceneInstall();
    Scripts.execStorage('ota_cold_declaration_bank_data.tjs');
    Scripts.execStorage('ota_extended_actions_native.tjs');
    Scripts.execStorage('ota_extended_actions_adapter.tjs');
    Debug.message('[OTA][BOOT] extended actions loaded case=%(case)s');
} catch(e0) {
    Debug.message('[OTA][BOOT][ERR] adapter load: ' + ((typeof e0.message == 'String') ? e0.message : ('' + e0)));
}
try {
    K09BuildBundleTarget = 'ota_ext_case_bundle.tjs';
    K09BuildBundleId = %(bundle_id)s;
    K09BuildInitTarget = 'ota_initial_state.tjs';
    K09BuildServiceTarget = 'ota_services.tjs';
    K09BuildMode = 'diagnostic';
    K09BuildSourceProfile = 'ota-extended-actions';
    K09BuildDiagnosticLabel = %(label)s;
    K09BuildExpectedSourceSha = %(source_sha)s;
    K09BuildTaskId = %(task)s;
    K09BuildStepBudget = 8;
    K09BuildSkipPolicy = 'complete_current';
    K09BuildSyntheticOnly = 0;
    K09BuildAutostart = 1;
    Debug.message('[OTA][BOOT] start extended case=%(case)s bundle=' + K09BuildBundleId + ' entry_offset=%(entry_offset)d');
    var st = K09ProductStart();
    Debug.message('[OTA][BOOT] K09ProductStart returned ' + ((typeof st == 'Object') ? ('terminal=' + st.terminal) : ('type=' + typeof st)));
} catch(e1) {
    Debug.message('[OTA][BOOT][ERR] start: ' + ((typeof e1.message == 'String') ? e1.message : ('' + e1)));
}
'''


def write_boot(path: str, case: str, info: Dict[str, Any]) -> None:
    _write_text(path, BOOT_PREFIX % {
        'bundle_id': _tjs_string(info['bundle_id']),
        'source_sha': _tjs_string(info['source_sha256']),
        'entry_offset': info['entry_offset'],
        'case': case,
        'label': _tjs_string('ota-ext-' + case),
        'task': _tjs_string('ota-ext-' + case),
    })


def build(case: str, candidate_dir: str) -> Dict[str, Any]:
    if case not in CASES:
        raise BuildError('unknown case: ' + case)
    if os.path.exists(candidate_dir):
        raise BuildError('candidate exists (history not overwritten): ' +
                         candidate_dir)
    if not os.path.isdir(SCENE_GAME):
        raise BuildError('frozen 39E candidate missing: ' + SCENE_GAME)
    os.makedirs(candidate_dir)
    game = os.path.join(candidate_dir, 'game')
    runtime = os.path.join(candidate_dir, 'runtime')
    materialized = materialize_game(SCENE_GAME, game)
    shutil.copytree(SCENE_RUNTIME, runtime)
    _junction(os.path.join(game, 'ota_pic_assets'), OTA_ASSET_ROOT)

    adapter, exporter = load_exporter()
    info = slice_bundle(exporter, adapter, CASES[case]['source'],
                        CASES[case]['opcode'])
    _write_text(os.path.join(game, 'ota_ext_case_bundle.tjs'), info['tjs'])
    shutil.copyfile(os.path.join(HERE, 'ota_extended_actions_native.tjs'),
                    os.path.join(game, 'ota_extended_actions_native.tjs'))
    shutil.copyfile(os.path.join(HERE, 'ota_extended_actions_adapter.tjs'),
                    os.path.join(game, 'ota_extended_actions_adapter.tjs'))
    entries = resource_entries()
    write_resource_data(os.path.join(game, 'ota_extended_resource_data.tjs'),
                        entries)
    write_boot(os.path.join(game, 'ota_config.tjs'), case, info)
    with open(os.path.join(candidate_dir, 'start.cmd'), 'wb') as handle:
        handle.write((
            '@echo off\r\ncd /d "%~dp0runtime"\r\n'
            'if not exist "%~dp0savedata" mkdir "%~dp0savedata"\r\n'
            '"%~dp0runtime\\tvpwin32.exe" "%~dp0game" '
            '-datapath="%~dp0savedata\\" -logdir="%~dp0savedata\\" '
            '-userconf=no\r\n').encode('ascii'))
    meta = {
        'schema': 'ota-extended-candidate/1',
        'case': case,
        'candidate_dir': candidate_dir,
        'game': game,
        'runtime': runtime,
        'materialized': materialized,
        'bundle': {
            'source': info['source'],
            'source_sha256': info['source_sha256'],
            'bundle_id': info['bundle_id'],
            'entry_offset': info['entry_offset'],
            'record_ordinal': info['record_ordinal'],
            'record_count': info['record_count'],
            'storage': 'ota_ext_case_bundle.tjs',
        },
        'resources': entries,
        'runtime_exe_sha256': _sha256(os.path.join(runtime, 'tvpwin32.exe')),
        'provider_sha256': _sha256(os.path.join(
            game, 'ota_extended_actions_native.tjs')),
        'adapter_sha256': _sha256(os.path.join(
            game, 'ota_extended_actions_adapter.tjs')),
        'resource_data_sha256': _sha256(os.path.join(
            game, 'ota_extended_resource_data.tjs')),
        'config_sha256': _sha256(os.path.join(game, 'ota_config.tjs')),
    }
    _write_json(os.path.join(candidate_dir, 'build.json'), meta)
    return meta


def parse_log(path: str) -> Dict[str, Any]:
    raw = open(path, 'rb').read() if os.path.isfile(path) else b''
    text = raw.decode('utf-16-le', errors='replace') if raw else ''
    lines = [line.strip() for line in text.splitlines()]
    ext = [line for line in lines if '[OTA][EXT]' in line]
    object_lines = [line for line in lines if '[OTA][OBJECT]' in line]
    resource_lines = [line for line in lines if '[OTA][RESOURCE]' in line]
    blocks = [line for line in lines
              if '[K09][BLOCK]' in line or '[OTA][BOOT][ERR]' in line or
              'UNMAPPED_MEMORY' in line or 'OTA_EXT_' in line and 'FAIL' in line]
    return {
        'log_path': path,
        'log_exists': os.path.isfile(path),
        'log_bytes': len(raw),
        'log_sha256': _sha256(path) if os.path.isfile(path) else None,
        'ext': ext,
        'object': object_lines[-20:],
        'resource': resource_lines[-20:],
        'blocks': blocks[:20],
        'has_dispatch_99': any('[OTA][EXT][99]' in line for line in ext),
        'has_dispatch_100': any('[OTA][EXT][100]' in line for line in ext),
        'has_commit': any('[OTA][EXT][COMMIT]' in line for line in ext),
        'has_fail': any('[OTA][EXT][FAIL]' in line or
                        'OTA_EXT_' in line and 'FAILED' in line
                        for line in lines),
    }


def run(candidate_dir: str, timeout: int) -> Dict[str, Any]:
    meta = json.load(open(os.path.join(candidate_dir, 'build.json'),
                          encoding='utf-8'))
    savedata = os.path.join(candidate_dir, 'savedata')
    os.makedirs(savedata, exist_ok=True)
    log_path = os.path.join(savedata, 'krkr.console.log')
    if os.path.exists(log_path):
        os.remove(log_path)
    runner = load_private_desktop()
    env = os.environ.copy()
    env['TMP'] = savedata
    env['TEMP'] = savedata
    env['TMPDIR'] = savedata
    env['PYTHONDONTWRITEBYTECODE'] = '1'
    command = [
        os.path.join(meta['runtime'], 'tvpwin32.exe'), meta['game'],
        '-datapath=' + savedata + os.sep,
        '-logdir=' + savedata + os.sep,
        '-userconf=no',
    ]
    launch = runner.run_private(command, cwd=ROOT, env=env, timeout=timeout)
    parsed = parse_log(log_path)
    result = {
        'schema': 'ota-extended-run/1',
        'case': meta['case'],
        'candidate_dir': candidate_dir,
        'launch': launch,
        'log': parsed,
    }
    _write_json(os.path.join(candidate_dir, 'run.json'), result)
    return result


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--case', choices=sorted(CASES), required=True)
    parser.add_argument('--candidate-dir', default=None)
    parser.add_argument('--build-only', action='store_true')
    parser.add_argument('--run-only', action='store_true')
    parser.add_argument('--timeout', type=int, default=45)
    args = parser.parse_args(argv)
    candidate_dir = args.candidate_dir or os.path.join(
        D_ROOT, 'candidate', args.case)
    try:
        if not args.run_only:
            meta = build(args.case, candidate_dir)
            print('[ota-ext] built %s bundle=%s entry=%d resources=%d' % (
                candidate_dir, meta['bundle']['bundle_id'],
                meta['bundle']['entry_offset'], len(meta['resources'])))
            if args.build_only:
                return 0
        result = run(candidate_dir, args.timeout)
        print(json.dumps({
            'case': result['case'],
            'launch': result['launch'],
            'has_dispatch_99': result['log']['has_dispatch_99'],
            'has_dispatch_100': result['log']['has_dispatch_100'],
            'has_commit': result['log']['has_commit'],
            'has_fail': result['log']['has_fail'],
            'blocks': result['log']['blocks'][:5],
            'ext': result['log']['ext'][:8],
        }, ensure_ascii=False, indent=2))
        return 0
    except Exception as exc:
        print('[ota-ext][FATAL] %s: %s' % (type(exc).__name__, str(exc)[:600]),
              file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
