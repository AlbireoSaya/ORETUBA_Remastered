#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# test_r_scene_system_manager_native.py
# One-command private-desktop dual-architecture self-check for
# r_scene_system_manager_native.tjs.  Reuses the mature workspace guard and
# private-desktop launcher; does not create a second runner family.

import argparse
import importlib.util
import json
import os
import re
import shutil
import sys
import time
import traceback
import uuid
from pathlib import Path

PROJECT = '我们没有翅膀——格雷塔迦露德与柳木原'
PROGRAM = ('工程', PROJECT, '编程组')
RR = PROGRAM + ('原作忠实层', 'R')
BASE_TOOL = PROGRAM + ('工具', 'r_lpk_reader_verify.py')
PRIVATE_TOOL = PROGRAM + ('工具', 'r_private_desktop_process.py')
KRRKZ = ('工具', 'krkrz', 'krkrz_20171225')
MODULE_NAME = 'r_scene_system_manager_native.tjs'
FIXTURE_NAME = 'manager_fixture.tjs'
CASE_IDS_NAME = 'case_ids.json'
MEMORY_MODULES = (
    'r_memory_access.tjs',
    'r_memory_region.tjs',
    'r_memory_create.tjs',
    'r_memory_read.tjs',
    'r_memory_find.tjs',
    'r_memory_write8.tjs',
    'r_memory_write32.tjs',
)
STARTUP = '''Debug.startLogToFile();
try {
%(loads)s  global.RSM_Nonce = %(nonce)s;
  RSceneSystemManagerFixtureMain();
} catch(e) {
  Debug.message('C0_FAIL ' + global.RSM_Nonce + ' ' + ((typeof e == 'Object') ? e.message : ('' + e)));
}
System.exit();
'''

BASE = None
RUN_PRIVATE = None
RUN_PRIVATE_ERROR = None


def load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, str(path))
    if spec is None or spec.loader is None:
        raise RuntimeError('cannot load %s' % path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def find_workspace():
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / 'AGENTS.md').is_file() and (parent / 'Galgame.md').is_file():
            return parent
    raise RuntimeError('workspace root not found above %s' % here)


def decode_console(raw):
    if raw[:2] == bytes((0xFF, 0xFE)) or raw[:2] == bytes((0xFE, 0xFF)):
        return raw.decode('utf-16', errors='replace')
    if raw[:3] == bytes((0xEF, 0xBB, 0xBF)):
        return raw.decode('utf-8-sig', errors='replace')
    if raw.count(bytes((0,))) > max(1, len(raw) // 4):
        return raw.decode('utf-16-le', errors='replace')
    return raw.decode('utf-8', errors='replace')


def strip_timestamp(line):
    if (len(line) >= 9 and line[0:2].isdigit() and line[2] == ':'
            and line[3:5].isdigit() and line[5] == ':' and line[6:8].isdigit()
            and line[8] == ' '):
        return line[9:]
    return line


def load_case_ids(path):
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    if not isinstance(data, list) or not data:
        raise RuntimeError('case ids must be a non-empty array')
    ids = []
    seen = set()
    for item in data:
        if not isinstance(item, str) or not item:
            raise RuntimeError('case id must be non-empty string')
        if not re.match(r'^[A-Za-z0-9_.-]+$', item):
            raise RuntimeError('unsupported case id: %r' % item)
        if item in seen:
            raise RuntimeError('duplicate case id: %s' % item)
        seen.add(item)
        ids.append(item)
    return ids


def build_startup(nonce, module_names):
    loads = ''.join('  Scripts.execStorage(%s);\n' % BASE.tjs(name) for name in module_names)
    return STARTUP % {'nonce': BASE.tjs(nonce), 'loads': loads}


def run_arch(root, out, arch, engine, module, fixture, module_names, expected_ids):
    arch_dir = out / 'jobs' / ('engine' + arch)
    game = arch_dir / 'game'
    savedata = arch_dir / 'savedata'
    evidence = arch_dir / 'evidence'
    tmp = arch_dir / 'tmp'
    game.mkdir(parents=True, exist_ok=True)
    savedata.mkdir(parents=True, exist_ok=True)
    evidence.mkdir(parents=True, exist_ok=True)
    tmp.mkdir(parents=True, exist_ok=True)
    sources = []
    rr = root.joinpath(*RR)
    for name in MEMORY_MODULES:
        sources.append((name, rr / name))
    sources.append((MODULE_NAME, module))
    sources.append((FIXTURE_NAME, fixture))
    for name, src in sources:
        shutil.copyfile(str(src), str(game / name))
    nonce = uuid.uuid4().hex
    (game / 'startup.tjs').write_text(build_startup(nonce, [name for name, _ in sources]),
                                      encoding='utf-8', newline='')
    env = os.environ.copy()
    env['TMP'] = str(tmp)
    env['TEMP'] = str(tmp)
    env['TMPDIR'] = str(tmp)
    argv = [str(engine), str(game), '-datapath=' + str(savedata) + os.sep,
            '-readencoding=UTF-8', '-startup=startup.tjs', '-userconf=no']
    started_ns = time.time_ns()
    process = None
    process_error = None
    if RUN_PRIVATE is None:
        process_error = 'private desktop unavailable: %s' % RUN_PRIVATE_ERROR
    else:
        try:
            process = RUN_PRIVATE(argv, str(game), env, timeout=60)
        except Exception as exc:
            process_error = '%s: %s' % (type(exc).__name__, exc)
    log_path = savedata / 'krkr.console.log'
    raw = log_path.read_bytes() if log_path.is_file() else b''
    (evidence / 'krkr.console.log').write_bytes(raw)
    text = decode_console(raw)
    (evidence / 'console.utf8.txt').write_text(text, encoding='utf-8')
    judged = BASE.judge_log(text, nonce, len(expected_ids))
    ids = []
    prefix = 'C0_CASE ' + nonce + ' '
    for line in text.replace('\x00', '').splitlines():
        line = strip_timestamp(line.strip())
        if line.startswith(prefix):
            parts = line.split()
            if len(parts) >= 4:
                ids.append(parts[2])
    receipt = process if isinstance(process, dict) else {}
    process_ok = bool(
        process_error is None
        and receipt
        and receipt.get('cleanup_ok')
        and receipt.get('desktop_closed')
        and not receipt.get('timed_out')
        and receipt.get('returncode') == 0
    )
    fresh = bool(log_path.is_file() and log_path.stat().st_mtime_ns >= started_ns)
    ok = bool(judged.get('ok') and ids == expected_ids and fresh and process_ok)
    return {
        'arch': arch,
        'engine': BASE.rel_posix(engine, root),
        'engine_sha256': BASE.sha256_file(engine),
        'sources': [
            {'name': name, 'source': BASE.rel_posix(src, root), 'sha256': BASE.sha256_file(src)}
            for name, src in sources
        ],
        'nonce': nonce,
        'console_sha256': BASE.sha256_bytes(raw),
        'fresh': fresh,
        'judged': judged,
        'case_ids': ids,
        'ids_ok': ids == expected_ids,
        'process_error': process_error,
        'process_ok': process_ok,
        'process': receipt,
        'ok': ok,
    }


def main(argv=None):
    global BASE, RUN_PRIVATE, RUN_PRIVATE_ERROR
    parser = argparse.ArgumentParser(description='r_scene_system_manager_native self-check')
    parser.add_argument('--out', required=True, help='fresh absolute run directory')
    parser.add_argument('--module', default=None)
    parser.add_argument('--fixture', default=None)
    parser.add_argument('--case-ids-json', default=None)
    parser.add_argument('--engine32', default=None)
    parser.add_argument('--engine64', default=None)
    args = parser.parse_args(argv)
    summary = {'schema': 'r_scene_system_manager_native_selfcheck/1',
               'passed': False, 'failures': [], 'arches': {}}
    try:
        if os.name != 'nt':
            raise RuntimeError('Windows required')
        root = find_workspace()
        BASE = load_module(root.joinpath(*BASE_TOOL), '_rsm_base')
        try:
            RUN_PRIVATE = load_module(root.joinpath(*PRIVATE_TOOL), '_rsm_private').run_private
            RUN_PRIVATE_ERROR = None
        except Exception as exc:
            RUN_PRIVATE = None
            RUN_PRIVATE_ERROR = '%s: %s' % (type(exc).__name__, exc)
        summary['base_tool_sha256'] = BASE.sha256_file(root.joinpath(*BASE_TOOL))
        guard_root, guard = BASE.resolve_workspace()
        if Path(guard_root).resolve() != root:
            raise RuntimeError('workspace guard mismatch')
        out = BASE.prepare_run_dir(root, guard, args.out)
        module = Path(args.module) if args.module else root.joinpath(*RR, MODULE_NAME)
        fixture = Path(args.fixture) if args.fixture else root.joinpath(
            '子代理工作区', 'ISSUE-20261011-02', 'dispatch-20261031-node5-manager', FIXTURE_NAME)
        case_ids_path = Path(args.case_ids_json) if args.case_ids_json else fixture.parent.joinpath(CASE_IDS_NAME)
        engine32 = Path(args.engine32) if args.engine32 else root.joinpath(*KRRKZ, 'tvpwin32.exe')
        engine64 = Path(args.engine64) if args.engine64 else root.joinpath(*KRRKZ, 'tvpwin64.exe')
        for path in (module, fixture, case_ids_path, engine32, engine64):
            if not path.is_file():
                raise RuntimeError('missing required file: %s' % path)
            if not BASE.is_inside(path.resolve(), root):
                raise RuntimeError('input outside workspace: %s' % path)
        expected_ids = load_case_ids(case_ids_path)
        summary['expected_ids'] = expected_ids
        summary['module_sha256'] = BASE.sha256_file(module)
        summary['fixture_sha256'] = BASE.sha256_file(fixture)
        summary['case_ids_sha256'] = BASE.sha256_file(case_ids_path)
        summary['run_dir'] = BASE.rel_posix(out, root)
        for arch, engine in (('32', engine32), ('64', engine64)):
            result = run_arch(root, out, arch, engine, module, fixture,
                              [MODULE_NAME] + list(MEMORY_MODULES) + [FIXTURE_NAME], expected_ids)
            summary['arches'][arch] = result
            if not result['ok']:
                summary['failures'].append({
                    'arch': arch,
                    'judged': result['judged'],
                    'ids_ok': result['ids_ok'],
                    'fresh': result['fresh'],
                    'process_ok': result['process_ok'],
                    'process_error': result['process_error'],
                    'process': result['process'],
                })
        summary['passed'] = bool(
            len(summary['arches']) == 2
            and all(item['ok'] for item in summary['arches'].values()))
        summary['finished_unix'] = int(time.time())
        (out / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2),
                                          encoding='utf-8')
        print(json.dumps({'passed': summary['passed'],
                          'summary': str(out / 'summary.json')}, ensure_ascii=False))
        return 0 if summary['passed'] else 1
    except Exception as exc:
        summary['failures'].append({'detail': '%s: %s' % (type(exc).__name__, exc),
                                    'traceback': traceback.format_exc()[-4000:]})
        summary['finished_unix'] = int(time.time())
        print(json.dumps(summary, ensure_ascii=False))
        return 1


if __name__ == '__main__':
    sys.exit(main())
