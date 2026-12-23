#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# r_native_index_query_target_verify.py
# Private-desktop dual-architecture TJS2 verification for the supplied
# RNativeIndexQuery / RNative413DF0 / RVMNDispatch adapter.

import argparse
import ctypes
import importlib.util
import json
import os
import re
import shutil
import sys
import time
import traceback
import uuid
from ctypes import wintypes
from pathlib import Path

U32 = 0xFFFFFFFF
EXIT_OK = 0
EXIT_FAIL = 1
EXIT_INPUT = 2
EXECUTE_TIMEOUT = 60
SEM_FAILCRITICALERRORS = 0x0001
SEM_NOGPFAULTERRORBOX = 0x0002
SEM_NOOPENFILEERRORBOX = 0x8000

PROJECT = '我们没有翅膀——格雷塔迦露德与柳木原'
PROGRAM_GROUP = ('工程', PROJECT, '编程组')
BASE_TOOL_REL = PROGRAM_GROUP + ('工具', 'r_lpk_reader_verify.py')
KRRKZ_REL = ('工具', 'krkrz', 'krkrz_20171225')
ENGINE_FMT = 'tvpwin%d.exe'
QUERY_NAME = 'r_native_index_query.tjs'
DISPATCH_NAME = 'r_vm_native_dispatch_index_query_fixture.tjs'
FIXTURE_NAME = 'r_native_index_query_fixture.tjs'

CASE_IDS = [
    'q_null_base_no_count',
    'q_index_count_minus_1',
    'q_index_count',
    'q_index_ffff',
    'q_index_highbits_low16',
    'q_eax_80000001',
    'q_eax_ffffffff',
    'q_wrapper_word_boundary',
    'q_source_immutable_read_order',
    'q_host_exception',
    'd_old_control',
    'd_old_query_418650',
    'd_old_channel',
    'd_old_flags_411c40',
    'd_old_keyboard',
    'd_old_flags_418650',
    'd_new_valid',
    'd_missing_rh',
    'd_nonfunction_rh',
    'd_missing_invoke',
    'd_nonfunction_invoke',
    'd_missing_native413df0',
    'd_nonfunction_native413df0',
]
EXPECTED_CASES = len(CASE_IDS)
DEFAULT_CASE_IDS = tuple(CASE_IDS)

BASE = None


def _load_run_private():
    path = Path(__file__).resolve().with_name('r_private_desktop_process.py')
    spec = importlib.util.spec_from_file_location('_rni_private_desktop_process', str(path))
    if spec is None or spec.loader is None:
        raise RuntimeError('cannot load r_private_desktop_process: %s' % path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.run_private


try:
    run_private = _load_run_private()
    _RUN_PRIVATE_IMPORT_ERROR = None
except Exception as exc:
    run_private = None
    _RUN_PRIVATE_IMPORT_ERROR = '%s: %s' % (type(exc).__name__, exc)

STARTUP_TEMPLATE = '''Debug.startLogToFile();
try {
  global.RNI_Nonce = %(nonce)s;
  Scripts.execStorage(%(query)s);
  Scripts.execStorage(%(dispatch)s);
%(extra)s  Scripts.execStorage(%(fixture)s);
  RNIFixtureMain();
} catch(e) {
  Debug.message('C0_FAIL ' + global.RNI_Nonce + ' ' + ((typeof e == 'Object') ? e.message : ('' + e)));
}
System.exit();
'''


def _tjs_quote(value):
    if BASE is None:
        raise RuntimeError('base harness is not initialized')
    return BASE.tjs(str(value))


def build_startup(nonce, extra_modules):
    extra = ''.join('  Scripts.execStorage(%s);\n' % _tjs_quote(item['name'])
                    for item in extra_modules)
    return STARTUP_TEMPLATE % {
        'nonce': _tjs_quote(nonce),
        'query': _tjs_quote(QUERY_NAME),
        'dispatch': _tjs_quote(DISPATCH_NAME),
        'extra': extra,
        'fixture': _tjs_quote(FIXTURE_NAME),
    }


def find_workspace():
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / 'AGENTS.md').is_file() and (parent / 'Galgame.md').is_file():
            return parent
    raise RuntimeError('workspace root (AGENTS.md + Galgame.md) not found above %s' % here)


def load_base(root):
    path = root.joinpath(*BASE_TOOL_REL)
    if not path.is_file():
        raise RuntimeError('missing base harness: %s' % path)
    spec = importlib.util.spec_from_file_location('_rni_base_harness', str(path))
    if spec is None or spec.loader is None:
        raise RuntimeError('cannot load base harness: %s' % path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write_text(path, text):
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with open(str(target), 'w', encoding='utf-8', newline='') as handle:
        handle.write(text)


def strip_timestamp(line):
    if (len(line) >= 9 and line[0:2].isdigit() and line[2] == ':'
            and line[3:5].isdigit() and line[5] == ':' and line[6:8].isdigit()
            and line[8] == ' '):
        return line[9:]
    return line


def parse_case_ids(text, nonce):
    prefix = 'C0_CASE ' + nonce + ' '
    ids = []
    for raw in text.replace('\x00', '').splitlines():
        line = strip_timestamp(raw.strip())
        if line.startswith(prefix):
            parts = line.split()
            if len(parts) >= 4:
                ids.append(parts[2])
    return ids


def _resolve_workspace_input(root, path_text, label):
    path = Path(path_text)
    if not path.is_absolute():
        path = Path.cwd() / path
    path = path.resolve()
    if not path.is_file():
        raise BASE.InputError('missing %s: %s' % (label, path))
    if not BASE.is_inside(path, root):
        raise BASE.BoundaryError('%s outside workspace: %s' % (label, path))
    return path


def load_case_ids(root, path_text):
    path = _resolve_workspace_input(root, path_text, 'case ids json')
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except Exception as exc:
        raise BASE.InputError('invalid case ids json: %s: %s' % (path, exc))
    if not isinstance(data, list) or not data:
        raise BASE.InputError('case ids json must be a non-empty array')
    ids = []
    seen = set()
    for item in data:
        if not isinstance(item, str) or not item:
            raise BASE.InputError('case id must be a non-empty string')
        try:
            item.encode('ascii')
        except UnicodeEncodeError:
            raise BASE.InputError('case id is not ASCII: %r' % item)
        if not re.match(r'^[A-Za-z0-9_.-]+$', item):
            raise BASE.InputError('case id has unsupported characters: %r' % item)
        if item in seen:
            raise BASE.InputError('duplicate case id: %s' % item)
        seen.add(item)
        ids.append(item)
    return ids


def load_extra_modules(root, specs, label='extra module', seen_names=None):
    reserved = set(name.lower() for name in (QUERY_NAME, DISPATCH_NAME, FIXTURE_NAME, 'startup.tjs'))
    modules = []
    seen = seen_names if seen_names is not None else set()
    for spec in specs or []:
        path = _resolve_workspace_input(root, spec, label)
        if path.suffix.lower() != '.tjs':
            raise BASE.InputError('%s must be .tjs: %s' % (label, path))
        name = path.name
        try:
            name.encode('ascii')
        except UnicodeEncodeError:
            raise BASE.InputError('%s basename is not ASCII: %s' % (label, name))
        if not re.match(r'^[A-Za-z0-9_.-]+$', name):
            raise BASE.InputError('%s basename has unsupported characters: %s' % (label, name))
        if name.lower() in reserved:
            raise BASE.InputError('%s basename conflicts with existing file: %s' % (label, name))
        if name.lower() in seen:
            raise BASE.InputError('duplicate module basename across inputs: %s' % name)
        seen.add(name.lower())
        modules.append({'name': name, 'source': path})
    return modules


def decode_console(raw):
    if raw[:2] == bytes((0xFF, 0xFE)) or raw[:2] == bytes((0xFE, 0xFF)):
        return raw.decode('utf-16', errors='replace')
    if raw[:3] == bytes((0xEF, 0xBB, 0xBF)):
        return raw.decode('utf-8-sig', errors='replace')
    if raw.count(bytes((0,))) > max(1, len(raw) // 4):
        return raw.decode('utf-16-le', errors='replace')
    return raw.decode('utf-8', errors='replace')


def set_error_mode(mode):
    kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
    fn = kernel32.SetErrorMode
    fn.argtypes = [wintypes.UINT]
    fn.restype = wintypes.UINT
    return int(fn(mode))





def run_engine_private(engine, game, savedata, nonce, arch_dir, expected_cases):
    evidence = Path(arch_dir) / 'evidence'
    evidence.mkdir(parents=True, exist_ok=True)
    tmp = Path(arch_dir) / 'tmp'
    tmp.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env['TMP'] = str(tmp)
    env['TEMP'] = str(tmp)
    env['TMPDIR'] = str(tmp)
    argv = [str(engine), str(game), '-datapath=' + str(savedata) + os.sep,
            '-readencoding=UTF-8', '-startup=startup.tjs', '-userconf=no']
    started_ns = time.time_ns()
    process = None
    process_error = None
    if run_private is None:
        process_error = 'r_private_desktop_process.run_private unavailable: %s' % _RUN_PRIVATE_IMPORT_ERROR
    else:
        try:
            process = run_private(argv, str(game), env, timeout=EXECUTE_TIMEOUT)
        except Exception as exc:
            process_error = '%s: %s' % (type(exc).__name__, exc)
    finished_ns = time.time_ns()
    log_path = Path(savedata) / 'krkr.console.log'
    raw = b''
    if log_path.is_file():
        raw = log_path.read_bytes()
    (evidence / 'krkr.console.log').write_bytes(raw)
    text = decode_console(raw)
    (evidence / 'console.utf8.txt').write_text(text, encoding='utf-8')
    fresh = bool(log_path.is_file() and log_path.stat().st_mtime_ns >= started_ns)
    judged = BASE.judge_log(text, nonce, expected_cases)
    ids = parse_case_ids(text, nonce)
    id_ok = bool(ids == CASE_IDS)
    receipt = process if isinstance(process, dict) else None
    returncode = receipt.get('returncode') if receipt is not None else None
    timed_out = bool(receipt.get('timed_out')) if receipt is not None else False
    cleanup_ok = bool(receipt.get('cleanup_ok')) if receipt is not None else False
    launch_error = receipt.get('launch_error') if receipt is not None else None
    desktop_name = receipt.get('desktop_name') if receipt is not None else None
    desktop_closed = bool(receipt.get('desktop_closed')) if receipt is not None else False
    process_ok = bool(
        process_error is None
        and receipt is not None
        and cleanup_ok
        and desktop_closed
        and isinstance(desktop_name, str)
        and bool(desktop_name.strip())
        and not launch_error
        and not timed_out
        and returncode == 0
    )
    ok = bool(judged['ok'] and id_ok and fresh and process_ok)
    return {
        'ok': ok,
        'judged': judged,
        'case_ids': ids,
        'id_ok': id_ok,
        'fresh': fresh,
        'console_sha256': BASE.sha256_bytes(raw),
        'start_ns': started_ns,
        'finish_ns': finished_ns,
        'nonce': nonce,
        'process_error': process_error,
        'process': process,
    }


def build_job_sources(modules, fixture, copy_only_modules, extra_modules):
    sources = [
        (QUERY_NAME, modules / QUERY_NAME),
        (DISPATCH_NAME, modules / DISPATCH_NAME),
    ]
    sources.extend((item['name'], item['source']) for item in copy_only_modules)
    sources.extend((item['name'], item['source']) for item in extra_modules)
    sources.append((FIXTURE_NAME, fixture))
    return sources


def stage_job_sources(game, sources, nonce, extra_modules):
    game.mkdir(parents=True, exist_ok=True)
    for name, src in sources:
        shutil.copyfile(str(src), str(game / name))
    write_text(game / 'startup.tjs', build_startup(nonce, extra_modules))


def build_job(context):
    root = context['root']
    run_dir = context['run_dir']
    modules = context['modules_dir']
    fixture = context['fixture']
    job_dir = run_dir / 'jobs' / 'rni'
    job_dir.mkdir(parents=True, exist_ok=True)
    copy_only_modules = context.get('copy_only_modules') or []
    extra_modules = context.get('extra_modules') or []
    sources = build_job_sources(modules, fixture, copy_only_modules, extra_modules)
    verdict = {
        'key': 'rni',
        'expected_cases': EXPECTED_CASES,
        'case_ids': list(CASE_IDS),
        'arches': {},
        'passed': False,
        'sources': [],
        'copy_only_modules': [item['name'] for item in copy_only_modules],
        'preexecuted_extra_modules': [item['name'] for item in extra_modules],
    }
    try:
        for name, src in sources:
            verdict['sources'].append({
                'name': name,
                'source': BASE.rel_posix(src, root),
                'source_sha256': BASE.sha256_file(src),
            })
        for arch, engine in (('32', context['engine32']), ('64', context['engine64'])):
            arch_dir = job_dir / ('engine' + arch)
            game = arch_dir / 'game'
            savedata = arch_dir / 'savedata'
            savedata.mkdir(parents=True, exist_ok=True)
            nonce = uuid.uuid4().hex
            stage_job_sources(game, sources, nonce, extra_modules)
            outcome = run_engine_private(engine, game, savedata, nonce,
                                         arch_dir, EXPECTED_CASES)
            receipt = outcome.get('process')
            receipt = receipt if isinstance(receipt, dict) else {}
            desktop_name = receipt.get('desktop_name')
            desktop_closed = receipt.get('desktop_closed')
            outcome['desktop'] = {
                'name': desktop_name if isinstance(desktop_name, str) and desktop_name.strip() else None,
                'closed': desktop_closed if isinstance(desktop_closed, bool) else None,
                'source': 'process_receipt',
            }
            outcome['engine'] = BASE.rel_posix(engine, root)
            outcome['engine_sha256'] = BASE.sha256_file(engine)
            verdict['arches'][arch] = outcome
        verdict['passed'] = bool(len(verdict['arches']) == 2
                                 and all(item.get('ok') for item in verdict['arches'].values()))
    except Exception as exc:
        verdict['passed'] = False
        verdict['error'] = '%s: %s' % (type(exc).__name__, exc)
        verdict['traceback'] = traceback.format_exc()[-4000:]
    write_text(run_dir / 'evidence' / 'rni.verdict.json',
               json.dumps(verdict, ensure_ascii=False, indent=2))
    return verdict


def parse_args(argv):
    parser = argparse.ArgumentParser(
        prog='r_native_index_query_target_verify.py',
        description='RNativeIndexQuery / RVMNDispatch private-desktop TJS2 verifier')
    parser.add_argument('--out', required=True,
                        help='fresh absolute directory below 临时/ or 子代理工作区/')
    parser.add_argument('--modules-dir', default=None)
    parser.add_argument('--fixture', default=None)
    parser.add_argument('--case-ids-json', default=None,
                        help='optional explicit non-empty unique ASCII case id array')
    parser.add_argument('--extra-module', action='append', default=[],
                        help='repeatable workspace .tjs module executed before the fixture')
    parser.add_argument('--copy-only-module', action='append', default=[],
                        help='repeatable workspace .tjs copied into temp game but not executed by startup')
    parser.add_argument('--engine32', default=None)
    parser.add_argument('--engine64', default=None)
    return parser.parse_args(argv)


def main(argv=None):
    global BASE, EXPECTED_CASES
    args = parse_args(sys.argv[1:] if argv is None else argv)
    CASE_IDS[:] = list(DEFAULT_CASE_IDS)
    EXPECTED_CASES = len(CASE_IDS)
    summary = {
        'schema': 'r_native_index_query_target_verify/1',
        'scope': 'supplied RNativeIndexQuery/RNative413DF0/RVMNDispatch on real krkrZ Win32/Win64',
        'passed': False,
        'failures': [],
        'case_ids': list(CASE_IDS),
        'expected_cases': EXPECTED_CASES,
    }
    run_dir = None
    old_mode = None
    try:
        if os.name != 'nt':
            raise RuntimeError('Windows required')
        if not Path(args.out).is_absolute():
            raise RuntimeError('--out must be absolute')
        root = find_workspace()
        BASE = load_base(root)
        guard_root, guard = BASE.resolve_workspace()
        if Path(guard_root).resolve() != root:
            raise BASE.BoundaryError('workspace guard mismatch: %s vs %s' % (guard_root, root))
        BASE.bootstrap_paths(root)
        if args.case_ids_json:
            CASE_IDS[:] = load_case_ids(root, args.case_ids_json)
            EXPECTED_CASES = len(CASE_IDS)
            summary['case_ids'] = list(CASE_IDS)
            summary['expected_cases'] = EXPECTED_CASES
        run_dir = BASE.prepare_run_dir(root, guard, args.out)
        summary['run_dir'] = BASE.rel_posix(run_dir, root)
        summary['tool_sha256'] = BASE.sha256_file(Path(__file__).resolve())
        old_mode = set_error_mode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX | SEM_NOOPENFILEERRORBOX)
        modules_dir = Path(args.modules_dir) if args.modules_dir else Path(__file__).resolve().parent
        fixture = Path(args.fixture) if args.fixture else Path(__file__).resolve().with_name(FIXTURE_NAME)
        engine32 = Path(args.engine32) if args.engine32 else root.joinpath(*KRRKZ_REL) / (ENGINE_FMT % 32)
        engine64 = Path(args.engine64) if args.engine64 else root.joinpath(*KRRKZ_REL) / (ENGINE_FMT % 64)
        for path in (modules_dir / QUERY_NAME, modules_dir / DISPATCH_NAME, fixture, engine32, engine64):
            if not path.is_file():
                raise BASE.InputError('missing required file: %s' % path)
            if not BASE.is_inside(path.resolve(), root):
                raise BASE.BoundaryError('input outside workspace: %s' % path)
        input_names = set()
        extra_modules = load_extra_modules(root, args.extra_module, seen_names=input_names)
        copy_only_modules = load_extra_modules(
            root, args.copy_only_module, label='copy-only module', seen_names=input_names)
        summary['engines'] = {
            '32': BASE.rel_posix(engine32, root),
            '64': BASE.rel_posix(engine64, root),
        }
        context = {
            'root': root,
            'run_dir': run_dir,
            'modules_dir': modules_dir,
            'fixture': fixture,
            'engine32': engine32,
            'engine64': engine64,
            'extra_modules': extra_modules,
            'copy_only_modules': copy_only_modules,
        }
        verdict = build_job(context)
        summary['jobs'] = [verdict]
        failures = []
        if not verdict.get('passed'):
            failures.append({
                'key': 'rni',
                'error': verdict.get('error'),
                'arches': dict((a, {
                    'ok': item.get('ok'),
                    'judged': item.get('judged'),
                    'id_ok': item.get('id_ok'),
                    'fresh': item.get('fresh'),
                    'process_error': item.get('process_error'),
                    'process': item.get('process'),
                    'desktop': item.get('desktop'),
                }) for a, item in verdict.get('arches', {}).items()),
            })
        for arch in ('32', '64'):
            item = verdict.get('arches', {}).get(arch)
            if item is None:
                failures.append({'key': 'arch-' + arch, 'error': 'missing arch'})
                continue
            judged = item.get('judged') or {}
            if int(judged.get('cases', 0)) != EXPECTED_CASES:
                failures.append({'key': 'arch-' + arch,
                                 'error': 'judged cases %s != %d' % (judged.get('cases'), EXPECTED_CASES)})
            if item.get('case_ids') != CASE_IDS:
                failures.append({'key': 'arch-' + arch, 'error': 'case ids mismatch'})
        summary['failures'] = failures
        summary['passed'] = bool(verdict.get('passed') and not failures)
        summary['finished_unix'] = int(time.time())
        BASE._write_receipt(run_dir, summary)
        if summary['passed']:
            return EXIT_OK
        return EXIT_FAIL
    except Exception as exc:
        code = EXIT_FAIL
        kind = 'internal'
        if BASE is not None:
            if isinstance(exc, BASE.BoundaryError):
                kind = 'boundary'
                code = EXIT_INPUT
            elif isinstance(exc, BASE.InputError):
                kind = 'input'
                code = EXIT_INPUT
            elif isinstance(exc, BASE.VerificationError):
                kind = 'verification'
                code = EXIT_FAIL
        summary['failures'].append({
            'kind': kind,
            'detail': '%s: %s' % (type(exc).__name__, exc),
            'traceback': traceback.format_exc()[-4000:],
        })
        summary['passed'] = False
        summary['finished_unix'] = int(time.time())
        if BASE is not None and run_dir is not None:
            try:
                BASE._write_receipt(run_dir, summary)
            except Exception:
                print(json.dumps({'passed': False, 'failures': summary['failures']}, ensure_ascii=False))
        else:
            print(json.dumps({'passed': False, 'failures': summary['failures']}, ensure_ascii=False))
        return code
    finally:
        if old_mode is not None:
            try:
                set_error_mode(old_mode)
            except Exception:
                pass


if __name__ == '__main__':
    sys.exit(main())
