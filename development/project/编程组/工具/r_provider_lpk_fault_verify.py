#!/usr/bin/env python3
import argparse
import concurrent.futures
import copy
import hashlib
import importlib.util
import json
import os
import stat
import sys
import traceback
from pathlib import Path


def find_root():
    p = Path(__file__).resolve().parent
    for cand in [p] + list(p.parents):
        if (cand / 'AGENTS.md').is_file() and (cand / 'Galgame.md').is_file():
            return cand
    raise RuntimeError('workspace root not found')


def is_reparse(p):
    try:
        st = os.lstat(str(p))
    except OSError:
        return True
    attr = getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 0x400)
    if hasattr(st, 'st_file_attributes'):
        return bool(st.st_file_attributes & attr)
    return stat.S_ISLNK(st.st_mode)


def ensure_plain(p, root, label):
    p = Path(p)
    if not p.exists():
        raise RuntimeError(label + ' missing: ' + str(p))
    try:
        rp = p.resolve(strict=True)
    except OSError as exc:
        raise RuntimeError(label + ' resolve failed: ' + str(exc))
    root_r = Path(root).resolve()
    if not rp.is_relative_to(root_r):
        raise RuntimeError(label + ' outside workspace: ' + str(rp))
    for cand in (p, rp):
        cur = cand
        while True:
            if cur.exists() and is_reparse(cur):
                raise RuntimeError(label + ' reparse point: ' + str(cur))
            parent = cur.parent
            if parent == cur:
                break
            cur = parent
    if not rp.is_file():
        raise RuntimeError(label + ' not a file: ' + str(rp))
    return rp


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for chunk in iter(lambda: f.read(65536), b''):
            h.update(chunk)
    return h.hexdigest()


def load_module(path):
    spec = importlib.util.spec_from_file_location('r_lpk_fault_verifier', str(path))
    if spec is None or spec.loader is None:
        raise RuntimeError('cannot load verifier: ' + str(path))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def load_source(ws_root, m, name):
    source_dir = ws_root.joinpath(*m.SOURCE_REL)
    for cand in (name, name.lower(), name.upper()):
        p = source_dir / cand
        if p.is_file():
            return p.read_bytes()
    raise RuntimeError('source missing: ' + name)


def find_nonce(text):
    for token in text.replace('=', ' ').replace(':', ' ').split():
        if len(token) == 32 and all(c in '0123456789abcdefABCDEF' for c in token):
            return token.lower()
    return None


def mutate_offset(meta, rec):
    ib = list(meta['index_bytes'])
    pos = rec + 1
    before = int.from_bytes(bytes(ib[pos:pos+4]), 'little')
    after = (before + 1) & 0xffffffff
    ib[pos:pos+4] = list(after.to_bytes(4, 'little'))
    m2 = dict(meta)
    m2['index_bytes'] = ib
    return m2, before, after


def mutate_readlen(meta, rec):
    ib = list(meta['index_bytes'])
    pos = rec + 5
    before = int.from_bytes(bytes(ib[pos:pos+4]), 'little')
    after = (before + 1) & 0xffffffff
    ib[pos:pos+4] = list(after.to_bytes(4, 'little'))
    m2 = dict(meta)
    m2['index_bytes'] = ib
    return m2, before, after


def verify_job(job, verdict, run_dir):
    key = job['key']
    name = job['case_ids'][0]
    res = {'key': key, 'case_ids': job['case_ids'], 'mutation': job['mutation'],
           'verdict_passed': verdict.get('passed') if isinstance(verdict, dict) else None,
           'arches': {}, 'ok': False}
    if isinstance(verdict, dict) and verdict.get('error'):
        res['verdict_error'] = verdict.get('error')
        res['verdict_traceback'] = verdict.get('traceback')
    if not isinstance(verdict, dict) or verdict.get('passed') is not False:
        res['error'] = 'expected passed False'
        return res
    all_ok = True
    for arch in ('32', '64'):
        out = (verdict.get('arches') or {}).get(arch)
        if not isinstance(out, dict):
            res['arches'][arch] = {'ok': False, 'error': 'missing arch'}
            all_ok = False
            continue
        proc = out.get('process') if isinstance(out.get('process'), dict) else {}
        ar = {
            'fresh': out.get('fresh'),
            'returncode': proc.get('returncode'),
            'timed_out': proc.get('timed_out'),
            'cleanup_ok': proc.get('cleanup_ok'),
            'engine': out.get('engine'),
            'engine_sha256': out.get('engine_sha256'),
        }
        console_path = run_dir / 'jobs' / key / ('engine' + arch) / 'evidence' / 'console.utf8.txt'
        try:
            text = console_path.read_text(encoding='utf-8', errors='replace')
        except OSError as exc:
            ar['ok'] = False
            ar['console_error'] = str(exc)
            res['arches'][arch] = ar
            all_ok = False
            continue
        ar['console_sha256'] = hashlib.sha256(text.encode('utf-8')).hexdigest()
        nonce = out.get('nonce')
        ar['nonce'] = nonce
        has_nonce = isinstance(nonce, str) and len(nonce) > 0

        def _words(line):
            for sep in ('=', ':', ',', ';', chr(34), chr(39)):
                line = line.replace(sep, ' ')
            return line.split()

        def _fields(line):
            for sep in (',', ';', chr(34), chr(39), '(', ')', '[', ']', '{', '}'):
                line = line.replace(sep, ' ')
            return set(line.split())

        def _norm_lines(text):
            out = []
            for ln in text.splitlines():
                ln = ln.replace(chr(0), '').strip()
                if (len(ln) >= 9 and ln[0:2].isdigit() and ln[2] == ':' and
                        ln[3:5].isdigit() and ln[5] == ':' and ln[6:8].isdigit() and
                        ln[8] == ' '):
                    ln = ln[9:]
                out.append(ln)
            return out

        norm_lines = _norm_lines(text)

        def _case_fail_lines(case_name):
            if not has_nonce:
                return []
            prefix = 'C0_CASE ' + nonce + ' ' + case_name + ' FAIL '
            return [ln for ln in norm_lines if ln.startswith(prefix)]

        checks = {}
        checks['fresh'] = ar['fresh'] is True
        checks['returncode'] = ar['returncode'] == 0
        checks['timed_out'] = ar['timed_out'] is False
        checks['cleanup_ok'] = ar['cleanup_ok'] is True
        checks['nonce'] = has_nonce and nonce in text
        if key in ('offset', 'readlen'):
            marker = 'REJECT_OFFSET' if key == 'offset' else 'REJECT_READLEN'
            exact = marker + (nonce if has_nonce else '')
            checks['marker'] = has_nonce and (sum(1 for ln in norm_lines if ln == exact) == 1)
            checks['no_c0_fail'] = 'C0_FAIL' not in text
            checks['no_target_exception'] = 'TARGET_EXCEPTION' not in text and 'Traceback' not in text
            lines = _case_fail_lines(name)
            checks['c0_case_fail_ret3'] = len(lines) == 1 and 'ret=3' in _fields(lines[0])
        elif key == 'payload_byte':
            checks['no_c0_fail'] = 'C0_FAIL' not in text
            checks['no_target_exception'] = 'TARGET_EXCEPTION' not in text and 'Traceback' not in text
            lines = _case_fail_lines(name)
            checks['c0_case_fail'] = len(lines) == 1
            wanted = ['mismatch=1', 'ret=0', 'seek=1', 'read=1', 'live=0', 'desc=1']
            toks = _fields(lines[0]) if len(lines) == 1 else set()
            checks['fields'] = all(f in toks for f in wanted)
        ar['checks'] = checks
        ar['ok'] = all(checks.values())
        if not ar['ok']:
            all_ok = False
        res['arches'][arch] = ar
    res['ok'] = all_ok
    return res


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run-dir', required=True)
    parser.add_argument('--verifier', required=True)
    parser.add_argument('--fixture', required=True)
    parser.add_argument('--adapter', required=True)
    parser.add_argument('--backend', required=True)
    args = parser.parse_args()
    root = find_root()
    verifier_path = ensure_plain(args.verifier, root, 'verifier')
    m = load_module(verifier_path)
    base = m.load_base(root)
    base.bootstrap_paths(root)
    ws_root, guard = base.resolve_workspace()
    fixture_path = ensure_plain(args.fixture, ws_root, 'fixture')
    adapter_path = ensure_plain(args.adapter, ws_root, 'adapter')
    backend_path = ensure_plain(args.backend, ws_root, 'backend')
    if Path(root).resolve() != Path(ws_root).resolve():
        raise RuntimeError('find_root/base.resolve_workspace mismatch: %s vs %s' % (root, ws_root))
    run_dir = Path(base.prepare_run_dir(ws_root, guard, args.run_dir))
    script_name = 'SCRIPT.LPK'
    lpk_path = ws_root.joinpath(*m.SETUP_REL) / script_name
    meta, entries = base.read_script_index(ws_root, lpk_path)
    if isinstance(meta, dict) and 'entries' in meta and not entries:
        entries = meta['entries']
    entry0 = entries[0]
    rec = meta['entry_start'] + entry0['index'] * 13
    backend_text = backend_path.read_text(encoding='utf-8')
    jobs = []
    m_off, before_off, after_off = mutate_offset(meta, rec)
    e_off = copy.deepcopy(entry0)
    e_off['expected'] = list(load_source(ws_root, m, entry0['name']))
    payload_off = m.emit_payload(m_off, [e_off]) + backend_text
    jobs.append({'key': 'offset', 'expected_cases': 1, 'case_ids': [entry0['name']],
                 'payload': payload_off, 'mutation': {'before': before_off, 'after': after_off}})
    m_read, before_read, after_read = mutate_readlen(meta, rec)
    e_read = copy.deepcopy(entry0)
    e_read['expected'] = list(load_source(ws_root, m, entry0['name']))
    payload_read = m.emit_payload(m_read, [e_read]) + backend_text
    jobs.append({'key': 'readlen', 'expected_cases': 1, 'case_ids': [entry0['name']],
                 'payload': payload_read, 'mutation': {'before': before_read, 'after': after_read}})
    target = None
    for e in entries:
        if e.get('compressed') is False:
            target = e
            break
    if target is None:
        raise RuntimeError('no uncompressed entry')
    e_pay = copy.deepcopy(target)
    e_pay['expected'] = list(load_source(ws_root, m, target['name']))
    stored = list(e_pay['stored'])
    before_byte = stored[0]
    stored[0] = before_byte ^ 1
    e_pay['stored'] = stored
    payload_pay = m.emit_payload(meta, [e_pay]) + backend_text
    jobs.append({'key': 'payload_byte', 'expected_cases': 1, 'case_ids': [target['name']],
                 'payload': payload_pay, 'mutation': {'before': before_byte, 'after': before_byte ^ 1}})
    context = {
        'root': ws_root,
        'run_dir': run_dir,
        'base': base,
        'sdk_dir': ws_root.joinpath(*m.SDK_REL),
        'fixture': fixture_path,
        'adapter_path': adapter_path,
        'engine32': ws_root.joinpath(*m.KRRKZ_REL) / 'tvpwin32.exe',
        'engine64': ws_root.joinpath(*m.KRRKZ_REL) / 'tvpwin64.exe',
    }
    try:
        results = {}
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
            fut_map = {ex.submit(m.build_job, context, j): j['key'] for j in jobs}
            for fut in concurrent.futures.as_completed(fut_map):
                key = fut_map[fut]
                try:
                    results[key] = fut.result()
                except Exception as exc:
                    results[key] = {'key': key, 'passed': False, 'error': str(exc),
                                    'traceback': traceback.format_exc()[-4000:]}
        sdk_hashes = {}
        for name in m.SDK_FILES:
            p = context['sdk_dir'] / name
            sdk_hashes[name] = sha256_file(p) if p.is_file() else None
        tool_path = ws_root.joinpath(*m.BASE_TOOL_REL)
        summary = {
            'passed': True,
            'root': str(ws_root),
            'run_dir': str(run_dir),
            'verifier_sha256': sha256_file(verifier_path),
            'tool_sha256': sha256_file(tool_path) if tool_path.is_file() else None,
            'script_lpk_sha256': sha256_file(lpk_path) if lpk_path.is_file() else None,
            'sdk_sha256': sdk_hashes,
            'fixture_sha256': sha256_file(fixture_path),
            'adapter_sha256': sha256_file(adapter_path),
            'backend_sha256': sha256_file(backend_path),
            'jobs': {},
        }
        for job in jobs:
            res = verify_job(job, results.get(job['key']), run_dir)
            res['payload_sha256'] = hashlib.sha256(job['payload'].encode('utf-8')).hexdigest()
            sources = {}
            for name in m.SDK_FILES:
                p = context['sdk_dir'] / name
                sources[name] = sha256_file(p) if p.is_file() else None
            sources[m.ADAPTER_NAME] = sha256_file(adapter_path)
            sources[m.FIXTURE_NAME] = sha256_file(fixture_path)
            res['sources'] = sources
            summary['jobs'][job['key']] = res
            if not res.get('ok'):
                summary['passed'] = False
    except Exception as exc:
        summary = {'passed': False, 'root': str(ws_root), 'run_dir': str(run_dir),
                   'error': '%s: %s' % (type(exc).__name__, exc),
                   'traceback': traceback.format_exc()[-4000:], 'jobs': {}}
    out = run_dir / 'negative-summary.json'
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    sys.exit(0 if summary['passed'] else 1)


if __name__ == '__main__':
    main()
