#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""r_full_tob_lpk_target_verify.py - ISSUE-20261011-02 task C, target dual-arch driver.

One selected SCRIPT.LPK ``.tob`` entry per job; every job replays that entry on the
real krkrZ target (tvpwin32 + tvpwin64) in two modes, so each architecture must
report exactly the two case ids ``<entry.name>@0`` and ``<entry.name>@1``.

This tool never launches the original EXE; the A side (original x86 CPU chain) is
separate evidence.  A pass here is therefore NOT a native / full picture-audio /
four-version-100%% claim.

Reused as installed, never re-implemented:
  * r_provider_lpk_verify: load_base / emit_payload / cross_check_case_ids / tjs
  * r_lpk_reader_verify (base): prepare_run_dir / run_engine / read_script_index,
    plus its workspace guard, reparse-point rejection and process runner.
All artefacts stay inside the workspace; the run directory must be brand new.
"""

import argparse
import concurrent.futures
import hashlib
import importlib.util
import json
import re
import shutil
import sys
import traceback
import uuid
from pathlib import Path

PROJECT = '我们没有翅膀——格雷塔迦露德与柳木原'
PROGRAM_GROUP = ('工程', PROJECT, '编程组')
PROVIDER_TOOL_REL = PROGRAM_GROUP + ('工具', 'r_provider_lpk_verify.py')
PROVIDER_FIXTURE_NAME = 'r_provider_lpk_fixture.tjs'
SOURCE_MAP_REL = PROGRAM_GROUP + ('演出链路',
                                  'R_TJS资源提供者与真实文件装载证据_20261018',
                                  'runtime-source-map.json')
SETUP_REL = ('备份', '我们没有翅膀R-安装介质', 'SET_UP')
SOURCE_REL = ('工程', '我们没有翅膀R', '语料', 'R版SCRIPT')
KRRKZ_REL = ('工具', 'krkrz', 'krkrz_20171225')
SCRIPT_LPK_NAME = 'SCRIPT.LPK'
TOB_SUFFIX = '.tob'
TARGET_MAIN = 'RFullTOBLPKFixtureMain'      # 不复用旧 fixture 的启动名
PAYLOAD_NAME = 'r_full_tob_lpk_payload.tjs'
STARTUP_NAME = 'startup.tjs'
MAX_JOBS = 4                                # 与已安装 r_provider_lpk_verify 的 --jobs 上限一致
SAFE_NAME = re.compile(r'^[A-Za-z0-9_.-]+$')  # execStorage 字面量只接受这类 ASCII 名
EXIT_OK = 0
EXIT_FAIL = 1


class DriverError(Exception):
    """Missing precondition / bad invocation (reported as an input failure)."""


def log(message):
    print(message, file=sys.stderr, flush=True)


def fail(message):
    raise DriverError(message)


def find_workspace_root():
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / 'AGENTS.md').is_file() and (parent / 'Galgame.md').is_file():
            return parent
    fail('workspace root (AGENTS.md + Galgame.md) not found above %s' % here)


def load_provider(root):
    """Import the installed provider verifier; its helpers are reused verbatim."""
    tool = Path(root).joinpath(*PROVIDER_TOOL_REL)
    if not tool.is_file():
        fail('installed provider tool missing: %s' % tool)
    spec = importlib.util.spec_from_file_location('r_full_tob_lpk_provider', tool)
    if spec is None or spec.loader is None:
        fail('cannot import provider tool: %s' % tool)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def resolve_input(prov, base, root, raw, label):
    path = Path(raw)
    if not path.is_absolute():
        path = root / path
    return prov.validate_input_path(base, root, path, label)


def resolve_input_dir(base, root, raw, label):
    path = Path(raw)
    if not path.is_absolute():
        path = root / path
    resolved = path.resolve()
    if not resolved.is_dir():
        fail('missing %s: %s' % (label, resolved))
    if not base.is_inside(resolved, root):
        fail('%s outside the workspace: %s' % (label, resolved))
    base.reject_reparse_ancestors(root, resolved)
    return resolved


def provenance(root, name, path):
    """Raw and canonical-LF hashes of one consumed source file."""
    data = Path(path).read_bytes()
    return {'name': name,
            'source': str(Path(path).resolve().relative_to(root)),
            'bytes': len(data),
            'raw_sha256': hashlib.sha256(data).hexdigest(),
            'canonical_lf_sha256': hashlib.sha256(data.replace(b'\r\n', b'\n')).hexdigest()}


def read_source_map(prov, base, root, path):
    """runtime-source-map.json is a flat object: module basename -> workspace path."""
    doc = json.loads(Path(path).read_text(encoding='utf-8'))
    if not isinstance(doc, dict) or not doc:
        fail('runtime-source-map.json must be a non-empty JSON object: %s' % path)
    out = []
    for name in sorted(doc):
        rel = doc[name]
        if not isinstance(rel, str) or not name.endswith('.tjs'):
            fail('bad runtime-source-map record: %r => %r' % (name, rel))
        if name != Path(name).name or not SAFE_NAME.match(name):
            fail('runtime-source-map key is not a safe ASCII basename: %r' % name)
        out.append((name, resolve_input(prov, base, root, rel, 'source-map:%s' % name)))
    return out


def select_entries(entries, limit, start_index=0):
    if start_index < 0:
        fail('--start-index must be >= 0')
    tobs = [e for e in entries if str(e['name']).lower().endswith(TOB_SUFFIX)]
    if not tobs:
        fail('no %s entries in the SCRIPT index' % TOB_SUFFIX)
    tobs.sort(key=lambda e: (int(e['decoded_size']), e['name']))
    tob_total = len(tobs)
    if start_index >= tob_total:
        fail('--start-index %d >= %d %s entries; no use cases' % (start_index, tob_total, TOB_SUFFIX))
    remaining = tobs[start_index:]
    take = len(remaining) if limit == 0 else min(limit, len(remaining))
    return remaining[:take], tob_total


def attach_expected(selected, source_dir):
    """Verify each selected entry against the immutable R-version plain source."""
    for entry in selected:
        plain = source_dir / entry['name']
        if not plain.is_file():
            fail('missing R-version SCRIPT plain: %s' % plain)
        data = plain.read_bytes()
        if len(data) != int(entry['decoded_size']):
            fail('R-version plain size mismatch on %s: %d != %d'
                 % (entry['name'], len(data), int(entry['decoded_size'])))
        entry['expected'] = data
        entry['plain_sha256'] = hashlib.sha256(data).hexdigest()
        stem = str(entry['name'])[:-len(TOB_SUFFIX)].lower()
        try:
            stem.encode('ascii')
        except UnicodeEncodeError:
            fail('R-version SCRIPT stem must be ASCII: %r' % entry['name'])
        entry['stem'] = stem


def build_payload(prov, meta, chunk):
    """emit_payload keeps the original stored bytes and index; extras are added in TJS.

    emit_payload drops unknown entry keys, so the per-entry ``name_stem_bytes`` and
    ``mode_list`` are attached by iterating the emitted dictionary with valid TJS.
    Byte lists go through the already verified prov.tjs serializer (no manual
    splicing of names).
    """
    base_text = prov.emit_payload(meta, chunk)
    stems = [[b for b in entry['stem'].encode('ascii')] for entry in chunk]
    modes = [[0, 1] for _ in chunk]
    lines = [
        'var RFullStems = ' + prov.tjs(stems) + ';',
        'var RFullModes = ' + prov.tjs(modes) + ';',
        'for (var RFullI = 0; RFullI < global.C1Payload.entries.count; RFullI = RFullI + 1) {',
        '  global.C1Payload.entries[RFullI]["name_stem_bytes"] = RFullStems[RFullI];',
        '  global.C1Payload.entries[RFullI]["mode_list"] = RFullModes[RFullI];',
        '}',
        'global.C2ExpectedCases = ' + str(2 * len(chunk)) + ';',
    ]
    return base_text + '\n'.join(lines) + '\n'


def build_startup(load_names, nonce):
    lines = ['Debug.startLogToFile();', 'try {']
    for name in load_names:
        if not SAFE_NAME.match(name):
            fail('unsafe execStorage name: %r' % name)
        lines.append("  Scripts.execStorage('%s');" % name)
    lines += [
        "  global.C0Nonce = '%s';" % nonce,
        '  %s();' % TARGET_MAIN,
        '} catch(e) {',
        "  Debug.message('C0_FAIL ' + global.C0Nonce + ' ' + "
        "((typeof e == 'Object') ? e.message : ('' + e)));",
        '}',
        'System.exit();',
    ]
    return '\n'.join(lines) + '\n'


def build_job(context, job):
    root = context['root']
    run_dir = context['run_dir']
    key = job['key']
    job_dir = run_dir / 'jobs' / key
    job_dir.mkdir(parents=True, exist_ok=True)
    verdict = {'key': key, 'entry': job['entry'], 'case_ids': list(job['case_ids']),
               'expected_cases': len(job['case_ids']), 'passed': False, 'arches': {}}
    try:
        for arch, engine in (('32', context['engine32']), ('64', context['engine64'])):
            arch_dir = job_dir / ('engine' + arch)
            game = arch_dir / 'game'
            savedata = arch_dir / 'savedata'
            evidence = arch_dir / 'evidence'
            for folder in (game, savedata, evidence):
                folder.mkdir(parents=True, exist_ok=True)
            for name, source in context['copy_plan']:
                shutil.copyfile(source, game / name)
            (game / PAYLOAD_NAME).write_text(job['payload'], encoding='utf-8', newline='\n')
            nonce = uuid.uuid4().hex
            (game / STARTUP_NAME).write_text(build_startup(context['load_names'], nonce),
                                             encoding='utf-8', newline='\n')
            outcome = context['base'].run_engine(engine, game, savedata, nonce, arch_dir,
                                                 len(job['case_ids']))
            outcome['engine'] = str(Path(engine).resolve().relative_to(root))
            outcome['engine_sha256'] = context['prov'].sha256_file(engine)
            try:
                console = (evidence / 'console.utf8.txt').read_text(encoding='utf-8',
                                                                    errors='replace')
            except OSError as exc:
                console = ''
                outcome['console_error'] = str(exc)
            check = context['prov'].cross_check_case_ids(console, nonce, job['case_ids'])
            outcome['case_ids'] = check
            if not check['ok']:
                outcome['ok'] = False
            verdict['arches'][arch] = outcome
        verdict['passed'] = (len(verdict['arches']) == 2 and
                             all(bool(v.get('ok')) for v in verdict['arches'].values()))
    except Exception as exc:
        verdict['passed'] = False
        verdict['error'] = '%s: %s' % (type(exc).__name__, exc)
        verdict['traceback'] = traceback.format_exc()[-4000:]
    (run_dir / 'evidence' / (key + '.verdict.json')).write_text(
        json.dumps(verdict, ensure_ascii=False, indent=2), encoding='utf-8')
    return verdict


def describe(entry):
    return {'name': entry['name'], 'index': entry['index'],
            'decoded_size': int(entry['decoded_size']),
            'stored_size': int(entry['stored_size']),
            'compressed': bool(entry['compressed']),
            'stored_sha256': hashlib.sha256(entry['stored']).hexdigest(),
            'plain_sha256': entry['plain_sha256'],
            'stem_bytes': len(entry['stem'].encode('ascii'))}


def write_receipt(run_dir, summary):
    path = Path(run_dir) / 'receipt.json'
    path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    log('receipt: %s' % path)


def parse_args(argv):
    parser = argparse.ArgumentParser(prog='r_full_tob_lpk_target_verify.py',
                                     description='ISSUE-20261011-02 target dual-arch .tob driver')
    parser.add_argument('--run-dir', required=True,
                        help='fresh directory under 临时/ or 子代理工作区/; must not exist')
    parser.add_argument('--fixture', required=True,
                        help='B stage fixture defining %s' % TARGET_MAIN)
    parser.add_argument('--adapter', default=None,
                        help='new provider/archive LPK adapter module; required (no default is assumed)')
    parser.add_argument('--extra-sdk', action='append', default=[],
                        help='additional .tjs SDK source; may be repeated')
    parser.add_argument('--c1-fixture', default=None,
                        help='C1 stage fixture (default: <provider tool dir>/%s)' % PROVIDER_FIXTURE_NAME)
    parser.add_argument('--source-map', default=None, help='runtime-source-map.json')
    parser.add_argument('--script-lpk', default=None)
    parser.add_argument('--source-dir', default=None)
    parser.add_argument('--engine32', default=None)
    parser.add_argument('--engine64', default=None)
    parser.add_argument('--limit', type=int, default=1, help='0 = all .tob entries (418)')
    parser.add_argument('--start-index', type=int, default=0,
                        help='0-based sorted-.tob start index (default 0 = old behavior)')
    parser.add_argument('--jobs', type=int, default=4)
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(sys.argv[1:] if argv is None else argv)
    summary = {
        'schema': 'r_full_tob_lpk_target_verify/1',
        'issue': 'ISSUE-20261011-02-original-fidelity',
        'scope': 'target-only dual-arch replay of selected SCRIPT.LPK .tob entries; '
                 'mode0 delete(index0) / mode1 pop, one entry per job',
        'passed': False,
        'failures': [],
        'reuse': [
            'r_provider_lpk_verify.load_base/emit_payload/cross_check_case_ids/tjs/sha256_*',
            'r_lpk_reader_verify.prepare_run_dir/run_engine/read_script_index/workspace guard',
        ],
        'unverified': [
            'A 侧原 CPU 链不在本驱动内执行（原始 EXE 不由 OS 运行），A 另立证据',
            '本驱动通过 != native / 全画音通过，也不等于四版本 100%',
            'name_stem_bytes 取 SCRIPT 索引名的 ASCII 小写无扩展名形式（emit_payload 的 name_bytes 为小写约定）',
            'C1 fixture 默认路径为 <provider tool dir>/%s，实际路径须由 --c1-fixture 确认'
            % PROVIDER_FIXTURE_NAME,
            'Win7 / Win10 未验，本轮仅当前 Windows 目标环境',
        ],
    }
    run_dir = None
    try:
        if args.limit < 0:
            fail('--limit must be >= 0')
        if args.jobs <= 0 or args.jobs > MAX_JOBS:
            fail('--jobs must be 1..%d' % MAX_JOBS)
        root = find_workspace_root()
        prov = load_provider(root)
        base = prov.load_base(root)
        guard_root, guard = base.resolve_workspace()
        if Path(guard_root).resolve() != root:
            fail('workspace guard mismatch: %s vs %s' % (guard_root, root))
        root = Path(guard_root).resolve()
        base.bootstrap_paths(root)
        run_dir = base.prepare_run_dir(root, guard, args.run_dir)
        summary['run_dir'] = str(run_dir.relative_to(root))
        tool = Path(__file__).resolve()
        if base.is_inside(tool, root):
            summary['tool'] = str(tool.relative_to(root))
            summary['tool_sha256'] = prov.sha256_file(tool)

        source_map = resolve_input(
            prov, base, root,
            args.source_map or str(root.joinpath(*SOURCE_MAP_REL)), '--source-map')
        sdk_sources = read_source_map(prov, base, root, source_map)
        if not args.adapter:
            fail('--adapter is required: the new provider/archive LPK adapter module is not '
                 'listed in runtime-source-map.json and no default path is assumed')
        adapter = resolve_input(prov, base, root, args.adapter, '--adapter')
        fixture = resolve_input(prov, base, root, args.fixture, '--fixture')
        c1_raw = args.c1_fixture or (Path(prov.__file__).resolve().parent / PROVIDER_FIXTURE_NAME)
        c1_fixture = resolve_input(prov, base, root, c1_raw, '--c1-fixture')

        have = {}
        for name, path in sdk_sources:
            if name in have:
                fail('duplicate runtime-source-map SDK name: %s' % name)
            have[name] = path
        sdk_base = root.joinpath(*prov.SDK_REL)
        for sdk_item in prov.SDK_FILES:
            sdk_name = Path(sdk_item).name
            source = resolve_input(prov, base, root, sdk_base / sdk_item, 'sdk:%s' % sdk_name)
            prior = have.get(sdk_name)
            if prior is not None:
                prior_path = Path(prior)
                source_path = Path(source)
                if not prior_path.is_absolute():
                    prior_path = root / prior_path
                if not source_path.is_absolute():
                    source_path = root / source_path
                if prior_path.resolve() != source_path.resolve():
                    fail('SDK source conflict for %s: %s != %s' % (sdk_name, prior, source))
                continue
            have[sdk_name] = source
        for raw in args.extra_sdk:
            name = Path(raw).name
            if not name.endswith('.tjs') or not SAFE_NAME.match(name) or Path(name).name != name:
                fail('invalid extra SDK name: %s' % raw)
            source = resolve_input(prov, base, root, raw, 'extra-sdk:%s' % name)
            prior = have.get(name)
            if prior is not None:
                prior_path = Path(prior)
                source_path = Path(source)
                if not prior_path.is_absolute():
                    prior_path = root / prior_path
                if not source_path.is_absolute():
                    source_path = root / source_path
                if prior_path.resolve() != source_path.resolve():
                    fail('SDK source conflict for %s: %s != %s' % (name, prior, source))
                continue
            have[name] = source
        copy_plan = list(have.items())
        load_names = [name for name, _ in copy_plan]
        extras = [('adapter', adapter), ('c1_fixture', c1_fixture), ('b_fixture', fixture)]
        extra_names = [path.name for _, path in extras]
        if len(set(extra_names)) != len(extra_names):
            fail('adapter / fixtures share a basename: %s' % extra_names)
        clash = sorted((set(extra_names) | {PAYLOAD_NAME, STARTUP_NAME}) & set(load_names))
        if clash:
            fail('runtime-source-map.json collides with driver artefacts: %s' % clash)
        for _, path in extras:
            copy_plan.append((path.name, path))
            load_names.append(path.name)
        load_names.append(PAYLOAD_NAME)
        summary['load_order'] = list(load_names)
        summary['sources'] = [provenance(root, name, path) for name, path in copy_plan]
        summary['source_map'] = provenance(root, Path(source_map).name, source_map)

        script_lpk = resolve_input(
            prov, base, root, args.script_lpk or str(root.joinpath(*SETUP_REL, SCRIPT_LPK_NAME)),
            '--script-lpk')
        source_dir = resolve_input_dir(
            base, root, args.source_dir or str(root.joinpath(*SOURCE_REL)), '--source-dir')
        engine32 = resolve_input(
            prov, base, root, args.engine32 or str(root.joinpath(*KRRKZ_REL, 'tvpwin32.exe')),
            '--engine32')
        engine64 = resolve_input(
            prov, base, root, args.engine64 or str(root.joinpath(*KRRKZ_REL, 'tvpwin64.exe')),
            '--engine64')

        meta, entries = base.read_script_index(root, script_lpk)
        selected, tob_total = select_entries(entries, args.limit, args.start_index)
        attach_expected(selected, source_dir)
        summary['script_lpk'] = str(Path(script_lpk).resolve().relative_to(root))
        summary['script_entry_count'] = len(entries)
        summary['tob_entries'] = tob_total
        summary['selected_entries'] = len(selected)
        summary['expected_total_cases'] = 2 * len(selected)
        summary['selection'] = [describe(entry) for entry in selected]

        jobs = []
        for pos, entry in enumerate(selected):
            jobs.append({'key': 'tob-%04d' % pos,
                         'entry': entry['name'],
                         'case_ids': ['%s@0' % entry['name'], '%s@1' % entry['name']],
                         'payload': build_payload(prov, meta, [entry])})
        for job in jobs:
            side = run_dir / 'sidecars' / job['key']
            side.mkdir(parents=True, exist_ok=True)
            (side / PAYLOAD_NAME).write_text(job['payload'], encoding='utf-8', newline='\n')
        summary['gate_job'] = jobs[0]['key']

        context = {'root': root, 'run_dir': run_dir, 'base': base, 'prov': prov,
                   'engine32': engine32, 'engine64': engine64,
                   'copy_plan': copy_plan, 'load_names': load_names}
        verdicts = [build_job(context, jobs[0])]
        if not verdicts[0].get('passed'):
            for job in jobs[1:]:
                verdicts.append({'key': job['key'], 'entry': job['entry'],
                                 'case_ids': list(job['case_ids']), 'passed': False,
                                 'error': 'skipped: gate job %s failed' % jobs[0]['key'],
                                 'arches': {}})
        elif len(jobs) > 1:
            with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
                futures = [(job, pool.submit(build_job, context, job)) for job in jobs[1:]]
                for job, future in futures:
                    try:
                        verdicts.append(future.result())
                    except Exception as exc:
                        verdicts.append({'key': job['key'], 'entry': job['entry'],
                                         'case_ids': list(job['case_ids']), 'passed': False,
                                         'error': '%s: %s' % (type(exc).__name__, exc),
                                         'traceback': traceback.format_exc()[-4000:],
                                         'arches': {}})
        verdicts.sort(key=lambda v: str(v.get('key', '')))

        failures = []
        arch_cases = {'32': 0, '64': 0}
        for verdict in verdicts:
            if not verdict.get('passed'):
                failures.append({'key': verdict.get('key'), 'error': verdict.get('error'),
                                 'arches': {a: {'ok': o.get('ok'), 'judged': o.get('judged'),
                                                'case_ids': o.get('case_ids')}
                                            for a, o in (verdict.get('arches') or {}).items()}})
                continue
            for arch, outcome in verdict['arches'].items():
                check = outcome.get('case_ids') or {}
                if not check.get('ok'):
                    failures.append({'key': verdict['key'], 'arch': arch,
                                     'error': 'case id cross-check failed',
                                     'detail': check.get('errors')})
                    continue
                arch_cases[arch] += int((outcome.get('judged') or {}).get('cases', 0))
        want = 2 * len(selected)
        for arch in ('32', '64'):
            if arch_cases[arch] != want:
                failures.append({'key': 'arch-' + arch,
                                 'error': 'case total %d != %d' % (arch_cases[arch], want)})

        summary['jobs'] = [
            {'key': v.get('key'), 'entry': v.get('entry'), 'passed': bool(v.get('passed')),
             'expected_cases': v.get('expected_cases'), 'case_ids': v.get('case_ids'),
             'error': v.get('error'),
             'arches': {a: {'ok': o.get('ok'), 'fresh': o.get('fresh'),
                            'start_ns': o.get('start_ns'), 'nonce': o.get('nonce'),
                            'console_sha256': o.get('console_sha256'),
                            'engine_sha256': o.get('engine_sha256'),
                            'process': o.get('process'), 'judged': o.get('judged'),
                            'case_ids': o.get('case_ids')}
                        for a, o in (v.get('arches') or {}).items()}}
            for v in verdicts]
        summary['arch_case_totals'] = arch_cases
        summary['failures'] = failures
        summary['passed'] = bool(not failures and len(verdicts) == len(jobs))
        write_receipt(run_dir, summary)
        if summary['passed']:
            log('PASS: %d .tob entries, %d cases per arch (target only)'
                % (len(selected), want))
            return EXIT_OK
        log('FAIL: see receipt.json')
        return EXIT_FAIL
    except Exception as exc:
        kind = 'input' if isinstance(exc, DriverError) else 'internal'
        summary['failures'].append({'kind': kind,
                                    'detail': '%s: %s' % (type(exc).__name__, exc),
                                    'traceback': traceback.format_exc()[-4000:]})
        log('ERROR: %s' % exc)
        if run_dir is not None:
            write_receipt(run_dir, summary)
        return EXIT_FAIL


if __name__ == '__main__':
    sys.exit(main())
