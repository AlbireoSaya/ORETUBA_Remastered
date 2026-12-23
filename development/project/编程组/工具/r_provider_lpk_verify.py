#!/usr/bin/env python3
# -*- coding: utf-8 -*-
'''r_provider_lpk_verify.py - ISSUE-20261011-02 provider/archive LPK integration verifier.

This module runs the real original x86 0x492370 provider archive open path on
Unicorn, with the real 0x491360, 0x4f9a20, 0x491430, 0x4912a0 and 0x4b0c80
entries, then replays the same cases through the target TJS adapter
RProviderLPKStorageInvoke.  A target return code alone is never accepted.

The original EXE is never launched by the OS and no original DLL is loaded.
All artefacts stay inside the workspace.
'''
import argparse
import concurrent.futures
import importlib.util
import json
import os
import shutil
import struct
import sys
import time
import traceback
import uuid
from pathlib import Path

PROJECT = '我们没有翅膀——格雷塔迦露德与柳木原'
PROGRAM_GROUP = ('工程', PROJECT, '编程组')
BASE_TOOL_REL = PROGRAM_GROUP + ('工具', 'r_lpk_reader_verify.py')
SDK_REL = PROGRAM_GROUP + ('原作忠实层', 'R')
SETUP_REL = ('备份', '我们没有翅膀R-安装介质', 'SET_UP')
SOURCE_REL = ('工程', '我们没有翅膀R', '语料', 'R版SCRIPT')
KRRKZ_REL = ('工具', 'krkrz', 'krkrz_20171225')
ORETUBAR_SHA256 = 'b26795b15a5b8a1f58102d30dcd60ae2b04cd19a6a936cd7024f55993a8ebf33'
SCRIPT_LPK_NAME = 'SCRIPT.LPK'
EXPECTED_ENTRIES = 446
EXIT_OK = 0
EXIT_FAIL = 1
EXIT_INPUT = 2

SDK_FILES = (
    'r_lpk_codec.tjs',
    'r_lpk_record.tjs',
    'r_lpk_entry.tjs',
    'r_lpk_reader.tjs',
    'r_provider_prefix_scan.tjs',
    'r_provider_archive_find.tjs',
    'r_provider_archive_next.tjs',
    'r_provider_archive_call.tjs',
    'r_provider_archive_continue.tjs',
    'r_provider_archive_open.tjs',
    'r_provider_foreign_invoke.tjs',
    'r_provider_alloc_buffer.tjs',
    'r_provider_free_buffer.tjs',
    'r_provider_storage_invoke.tjs',
)

ADAPTER_NAME = 'r_provider_lpk_adapter.tjs'
FIXTURE_NAME = 'r_provider_lpk_fixture.tjs'
PAYLOAD_NAME = 'r_provider_lpk_payload.tjs'

STARTUP_TEMPLATE = (
    "Debug.startLogToFile();\n"
    "try {\n"
    "  Scripts.execStorage('r_lpk_codec.tjs');\n"
    "  Scripts.execStorage('r_lpk_record.tjs');\n"
    "  Scripts.execStorage('r_lpk_entry.tjs');\n"
    "  Scripts.execStorage('r_lpk_reader.tjs');\n"
    "  Scripts.execStorage('r_provider_prefix_scan.tjs');\n"
    "  Scripts.execStorage('r_provider_archive_find.tjs');\n"
    "  Scripts.execStorage('r_provider_archive_next.tjs');\n"
    "  Scripts.execStorage('r_provider_archive_call.tjs');\n"
    "  Scripts.execStorage('r_provider_archive_continue.tjs');\n"
    "  Scripts.execStorage('r_provider_archive_open.tjs');\n"
    "  Scripts.execStorage('r_provider_foreign_invoke.tjs');\n"
    "  Scripts.execStorage('r_provider_alloc_buffer.tjs');\n"
    "  Scripts.execStorage('r_provider_free_buffer.tjs');\n"
    "  Scripts.execStorage('r_provider_storage_invoke.tjs');\n"
    "  Scripts.execStorage('r_provider_lpk_adapter.tjs');\n"
    "  Scripts.execStorage('r_provider_lpk_fixture.tjs');\n"
    "  Scripts.execStorage('r_provider_lpk_payload.tjs');\n"
    "  global.C0Nonce = '%s';\n"
    "  RProviderLPKFixtureMain();\n"
    "} catch(e) {\n"
    "  Debug.message('C0_FAIL ' + global.C0Nonce + ' ' + ((typeof e == 'Object') ? e.message : ('' + e)));\n"
    "}\n"
    "System.exit();\n"
)


def find_workspace_root():
    '''Locate the real workspace root from this file's ancestors.

    The tool file itself is never used as the workspace root; only an ancestor
    that carries both AGENTS.md and Galgame.md is accepted.
    '''
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / 'AGENTS.md').is_file() and (parent / 'Galgame.md').is_file():
            return parent
    raise RuntimeError('workspace root (AGENTS.md + Galgame.md) not found above %s' % here)


def load_base(root):
    '''Import the shared base helper from the already validated workspace root.'''
    tool = Path(root).joinpath(*BASE_TOOL_REL)
    if not tool.is_file():
        raise RuntimeError('base tool missing: %s' % tool)
    spec = importlib.util.spec_from_file_location('r_lpk_reader_verify_base', tool)
    if spec is None or spec.loader is None:
        raise RuntimeError('cannot import base tool: %s' % tool)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def validate_input_path(base, root, raw, label):
    '''Resolve a read-only input that must live inside the workspace.

    Nothing is written here; only the shared workspace guard and the
    reparse-point check of the base helper are reused.
    '''
    resolved = Path(raw).resolve()
    if not resolved.is_file():
        raise RuntimeError('missing %s: %s' % (label, resolved))
    if not base.is_inside(resolved, root):
        raise RuntimeError('%s outside the workspace: %s' % (label, resolved))
    base.reject_reparse_ancestors(root, resolved)
    return resolved


def sha256_file(path):
    import hashlib
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        while True:
            block = handle.read(1 << 20)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def sha256_bytes(data):
    import hashlib
    return hashlib.sha256(data).hexdigest()


def log(message):
    print(message, file=sys.stderr, flush=True)


def cross_check_case_ids(text, nonce, expected_ids):
    '''Item-by-item cross-check of the C0_CASE ids between Python input and log.'''
    marker = 'C0_CASE ' + nonce + ' '
    order = []
    seen = {}
    for raw in text.replace('\x00', '').splitlines():
        line = raw.strip()
        if (len(line) >= 9 and line[2] == ':' and line[5] == ':' and line[8] == ' '
                and line[:2].isdigit() and line[3:5].isdigit() and line[6:8].isdigit()):
            line = line[9:]
        if not line.startswith(marker):
            continue
        parts = line.split()
        if len(parts) < 4:
            continue
        cid = parts[2]
        order.append(cid)
        seen[cid] = seen.get(cid, 0) + 1
    errors = []
    expected = [str(c) for c in expected_ids]
    expected_set = set(expected)
    if len(expected_set) != len(expected):
        errors.append('python_case_ids_not_unique')
    for cid in sorted(seen):
        if seen[cid] != 1:
            errors.append('duplicate_case_id:%s x%d' % (cid, seen[cid]))
    log_ids = set(order)
    missing = [cid for cid in expected if cid not in log_ids]
    extra = sorted(set(cid for cid in order if cid not in expected_set))
    if missing:
        errors.append('missing_case_ids:%d:%s' % (len(missing), ','.join(missing[:8])))
    if extra:
        errors.append('unexpected_case_ids:%d:%s' % (len(extra), ','.join(extra[:8])))
    if len(order) != len(expected):
        errors.append('case_lines=%d expected=%d' % (len(order), len(expected)))
    return {'ok': not errors, 'errors': errors, 'lines': len(order),
            'unique': len(seen), 'expected': len(expected)}


def parse_args(argv):
    parser = argparse.ArgumentParser(prog='r_provider_lpk_verify.py',
                                     description='ISSUE-20261011-02 provider archive LPK integration verifier')
    parser.add_argument('--run-dir', required=True)
    parser.add_argument('--adapter', required=True,
                        help='audited external LPK adapter candidate inside the workspace')
    parser.add_argument('--fixture', default=None)
    parser.add_argument('--limit', type=int, default=16)
    parser.add_argument('--jobs', type=int, default=2)
    parser.add_argument('--chunk-size', type=int, default=4)
    parser.add_argument('--exe', default=None)
    parser.add_argument('--script-lpk', default=None)
    parser.add_argument('--source-dir', default=None)
    parser.add_argument('--engine32', default=None)
    parser.add_argument('--engine64', default=None)
    return parser.parse_args(argv)


def run_provider_native(root, exe_path, meta, entries, selected):
    from pe_min import PE
    from lucifen_vm_micro import map_pe
    from lucifen_thiscall_probe import invoke_thiscall_args
    from lucifen_cdecl_probe import invoke_cdecl
    from lucifen_host_memory import HostMemory
    from lucifen_guest_memory_bridge import GuestMemoryBlocks
    from lucifen_readonly_io_bridge import ReadOnlyFiles
    from lucifen_readonly_io_guest import bridge_ReadFile, bridge_SetFilePointer
    from lucifen_host_string_bridge import bridge_lstrcpyA, read_z
    from lucifen_host_version import host_version_ex_a
    from unicorn import UC_HOOK_CODE
    from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_ESP, UC_X86_REG_EIP
    import collections

    pe = PE(str(exe_path))
    u = map_pe(pe)
    u.mem_map(0, 0x1000)
    u.mem_map(0x1FE0000, 0x20000)
    u.mem_map(0x05000000, 0x200000)
    u.mem_map(0x06000000, 0x100000)
    u.mem_write(0, b'\xff' * 4)
    u.mem_write(0x05000000, bytes(meta['index_bytes']))

    proxy = {
        0x0200E400: ('HeapCreate', 0x518104, 12),
        0x0200E410: ('HeapDestroy', 0x518108, 4),
        0x0200E420: ('HeapAlloc', 0x51814C, 12),
        0x0200E430: ('HeapFree', 0x518168, 12),
        0x0200E440: ('GlobalAlloc', 0x5181CC, 8),
        0x0200E450: ('GlobalFree', 0x518194, 4),
        0x0200E460: ('GetVersionExA', 0x518278, 4),
        0x0200E470: ('ReadFile', 0x518248, 20),
        0x0200E480: ('SetFilePointer', 0x518244, 16),
        0x0200E490: ('lstrcpyA', 0x5181DC, 8),
        0x0200E4A0: ('CharLowerA', 0x5182E8, 4),
    }
    for addr, (name, iat, argc) in proxy.items():
        u.mem_write(iat, struct.pack('<I', addr))
        u.mem_write(addr, b'\xc2' + struct.pack('<H', argc))

    counts = collections.Counter()
    rows = []
    heap_handles = {}
    sequences = []
    code_hooks = []
    seq = []

    def on_code(uc, addr, size, user):
        seq.append(addr)

    for address in (0x492370, 0x491360, 0x491430, 0x4912A0, 0x4B0C80, 0x4F9A20):
        code_hooks.append(u.hook_add(UC_HOOK_CODE, on_code, begin=address, end=address))

    native_archive_path = meta.get("archive_path") or str(root.joinpath(*SETUP_REL) / SCRIPT_LPK_NAME)
    with HostMemory() as memory, ReadOnlyFiles([native_archive_path]) as files:
        mirror = GuestMemoryBlocks(u, memory)
        token, err = files.open(native_archive_path)
        if err != 0:
            raise RuntimeError('cannot open SCRIPT.LPK')

        def hook(uc, a, n, ud):
            name, iat, argc = proxy[a]
            esp = uc.reg_read(UC_X86_REG_ESP)
            args = struct.unpack('<%dI' % (argc // 4), uc.mem_read(esp + 4, argc))
            rd = lambda q, k: bytes(uc.mem_read(q, k))
            wr = lambda q, b: uc.mem_write(q, b)
            if name == 'HeapCreate':
                actual = memory.heap_create(*args)
                value = 0x68000000 + len(heap_handles)
                heap_handles[value] = actual
            elif name == 'HeapDestroy':
                actual = heap_handles[args[0]]
                value = int(memory.heap_destroy(actual))
                del heap_handles[args[0]]
            elif name == 'HeapAlloc':
                actual = memory.heap_alloc(heap_handles[args[0]], args[1], args[2])
                value = mirror.bind(actual)
            elif name == 'HeapFree':
                mirror.sync(args[2])
                actual = mirror.host_pointer(args[2])
                value = int(memory.heap_free(heap_handles[args[0]], args[1], actual))
                mirror.unmap(args[2])
            elif name == 'GlobalAlloc':
                actual = memory.global_alloc(*args)
                value = mirror.bind(actual)
            elif name == 'GlobalFree':
                mirror.sync(args[0])
                actual = mirror.host_pointer(args[0])
                memory.global_free(actual)
                value = 0
                mirror.unmap(args[0])
            elif name == 'GetVersionExA':
                ok, data, err = host_version_ex_a(rd(args[0], 148))
                wr(args[0], data)
                value = int(ok)
            elif name == 'ReadFile':
                value, err = bridge_ReadFile(files, rd, wr, *args)
                mirror.sync(args[1])
            elif name == 'SetFilePointer':
                value, err = bridge_SetFilePointer(files, rd, wr, *args)
            elif name == 'lstrcpyA':
                value = bridge_lstrcpyA(rd, wr, args[0], args[1], 260)
            elif name == 'CharLowerA':
                data = read_z(rd, args[0], 260)
                if any(b > 0x7F for b in data):
                    raise ValueError('CharLowerA non-ASCII')
                wr(args[0], bytes(b + 32 if 65 <= b <= 90 else b for b in data) + b'\x00')
                value = args[0]
            counts[name] += 1
            uc.reg_write(UC_X86_REG_EAX, value & 0xFFFFFFFF)

        handle = u.hook_add(UC_HOOK_CODE, hook, begin=0x0200E400, end=0x0200E4AF)
        if invoke_cdecl(u, 0x0050A11A, [1], timeout=0) != 1:
            raise RuntimeError('CRT heap init failed')

        reader = 0x100E000
        if invoke_thiscall_args(u, 0x00490B70, reader, [], timeout=0) != reader:
            raise RuntimeError('reader constructor failed')
        u.mem_write(reader + 8, struct.pack('<I', token))
        u.mem_write(reader + 0x0C, bytes([0, 1, 1, 1, 1]))
        u.mem_write(reader + 0x14, struct.pack('<I', meta['k1']))
        u.mem_write(reader + 0x18, struct.pack('<I', meta['entry_count']))
        u.mem_write(reader + 0x1C, struct.pack('<II', 0x05000000, 0x05000000 + meta['trie_start']))
        u.mem_write(reader + 0x24, bytes([0, 0]))
        u.mem_write(reader + 0x28, struct.pack('<II', 0x05000000 + 5, 0x05000000 + meta['entry_start']))
        u.mem_write(reader + 0x34, bytes([0]) * 8)

        provider = 0x06000000
        dh = 0x06001000
        head = 0x06001800
        node = 0x06002000
        entry = 0x06003000
        prefix = 0x06004000
        name_buf = 0x06005000
        out_slots = 0x06006000
        u.mem_write(prefix, b'c:\\root\\script\\\x00')
        u.mem_write(dh, struct.pack('<I', dh))
        u.mem_write(provider + 8, struct.pack('<I', dh))
        u.mem_write(provider + 12, struct.pack('<I', 0))
        u.mem_write(provider + 0x24, struct.pack('<I', head))
        u.mem_write(head, struct.pack('<I', node))
        u.mem_write(node, struct.pack('<I', head))
        u.mem_write(node + 8, struct.pack('<I', entry))
        u.mem_write(entry, struct.pack('<I', reader))
        u.mem_write(entry + 4, struct.pack('<I', prefix))
        u.mem_write(entry + 12, struct.pack('<I', 0))

        source_image = bytes(u.mem_read(pe.image_base, pe.size_image))
        for e in selected:
            seq[:] = []
            name = b'c:\\root\\script\\' + e['name'].encode('ascii').lower() + b'\x00'
            u.mem_write(name_buf, name)
            u.mem_write(out_slots, b'\xd5' * 8)
            rc = invoke_thiscall_args(u, 0x00492370, provider,
                                      [name_buf, 0x00491E20, 0x00491E50, out_slots],
                                      timeout=0, count=e['decoded_size'] * 80 + 200000)
            if rc != 0:
                raise RuntimeError('original 0x492370 rc=%d on %s' % (rc, e['name']))
            guestptr, size = struct.unpack('<II', u.mem_read(out_slots, 8))
            if size != e['decoded_size']:
                raise RuntimeError('size mismatch on %s' % e['name'])
            decoded = mirror.sync(guestptr)
            if decoded != e['expected']:
                raise RuntimeError('native plain mismatch on %s' % e['name'])
            if bytes(u.mem_read(pe.image_base, pe.size_image)) != source_image:
                raise RuntimeError('PE guest image changed')
            if bytes(u.mem_read(0x05000000, len(meta['index_bytes']))) != bytes(meta['index_bytes']):
                raise RuntimeError('guest index changed')
            invoke_cdecl(u, 0x00491E50, [out_slots], timeout=0)
            if bytes(u.mem_read(out_slots, 4)) != b'\x00' * 4:
                raise RuntimeError('output context not released on %s' % e['name'])
            sequences.append(list(seq))
            rows.append({
                'name': e['name'],
                'index': e['index'],
                'stored_size': e['stored_size'],
                'decoded_size': e['decoded_size'],
                'compressed': e['compressed'],
                'stored_offset': e['stored_offset'],
                'stored_sha256': sha256_bytes(e['stored']),
                'plain_sha256': sha256_bytes(decoded),
                'source_sha256': sha256_bytes(e['expected']),
                'nested_sequence': list(seq),
            })
        if getattr(memory, '_blocks', None):
            raise RuntimeError('host memory leak')
        if getattr(mirror, 'live_count', 0) != 0:
            raise RuntimeError('guest mirror leak')
        if files.close(token) != (True, 0):
            raise RuntimeError('host close failed')
        u.hook_del(handle)
        for h in code_hooks:
            u.hook_del(h)
    if bytes(u.mem_read(pe.image_base, pe.size_image)) != source_image:
        raise RuntimeError('PE guest image changed after the run')
    summary = {
        'cases': len(rows),
        'api_counts': dict(counts),
        'compressed': sum(1 for r in rows if r['compressed']),
        'decoded_bytes': sum(r['decoded_size'] for r in rows),
    }
    return rows, summary


def emit_payload(meta, chunk):
    entries = []
    for e in chunk:
        entries.append({
            'name': e['name'],
            'name_bytes': list(e['name'].encode('ascii').lower()),
            'index': e['index'],
            'stored_offset': e['stored_offset'],
            'stored_size': e['stored_size'],
            'decoded_size': e['decoded_size'],
            'compressed': e['compressed'],
            'stored': list(e['stored']),
            'expected': list(e['expected']),
        })
    payload = {
        'mode': 'provider',
        'expected_cases': len(entries),
        'k1': meta['k1'],
        'entry_count': meta['entry_count'],
        'trie_start': meta['trie_start'],
        'entry_start': meta['entry_start'],
        'index_bytes': meta['index_bytes'],
        'entries': entries,
    }
    return 'global.C1Payload = ' + tjs(payload) + ';\n'


def tjs(value):
    if value is None:
        return 'null'
    if value is True:
        return 'true'
    if value is False:
        return 'false'
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, int):
        return str(value)
    if isinstance(value, (list, tuple)):
        return '[' + ','.join(tjs(v) for v in value) + ']'
    if isinstance(value, dict):
        return '%[' + ','.join(json.dumps(k, ensure_ascii=False) + '=>' + tjs(v) for k, v in value.items()) + ']'
    raise TypeError('cannot emit %r' % type(value))


def build_job(context, job):
    run_dir = context['run_dir']
    key = job['key']
    job_dir = run_dir / 'jobs' / key
    job_dir.mkdir(parents=True, exist_ok=True)
    verdict = {'key': key, 'expected_cases': job['expected_cases'], 'passed': False,
               'arches': {}, 'sources': [], 'case_ids': list(job.get('case_ids', []))}
    try:
        verdict['sources'] = [
            {'name': name,
             'source': str((context['sdk_dir'] / name).relative_to(context['root'])),
             'source_sha256': sha256_file(context['sdk_dir'] / name)}
            for name in SDK_FILES]
        for name, path in ((ADAPTER_NAME, context['adapter_path']),
                           (FIXTURE_NAME, context['fixture'])):
            verdict['sources'].append({'name': name,
                                       'source': str(path.relative_to(context['root'])),
                                       'source_sha256': sha256_file(path)})
        for arch, engine in (('32', context['engine32']), ('64', context['engine64'])):
            arch_dir = job_dir / ('engine' + arch)
            game = arch_dir / 'game'
            savedata = arch_dir / 'savedata'
            evidence = arch_dir / 'evidence'
            game.mkdir(parents=True, exist_ok=True)
            savedata.mkdir(parents=True, exist_ok=True)
            evidence.mkdir(parents=True, exist_ok=True)
            for name in SDK_FILES:
                shutil.copyfile(context['sdk_dir'] / name, game / name)
            shutil.copyfile(context['adapter_path'], game / ADAPTER_NAME)
            shutil.copyfile(context['fixture'], game / FIXTURE_NAME)
            (game / PAYLOAD_NAME).write_text(job['payload'], encoding='utf-8', newline='\n')
            nonce = uuid.uuid4().hex
            (game / 'startup.tjs').write_text(STARTUP_TEMPLATE % nonce, encoding='utf-8', newline='\n')
            outcome = context['base'].run_engine(engine, game, savedata, nonce, arch_dir, job['expected_cases'])
            outcome['engine'] = str(engine)
            outcome['engine_sha256'] = sha256_file(engine)
            try:
                console_text = (evidence / 'console.utf8.txt').read_text(encoding='utf-8',
                                                                        errors='replace')
            except OSError as exc:
                console_text = ''
                outcome['console_error'] = str(exc)
            check = cross_check_case_ids(console_text, nonce, job.get('case_ids', []))
            outcome['case_ids'] = check
            if not check['ok']:
                outcome['ok'] = False
            verdict['arches'][arch] = outcome
        verdict['passed'] = all(v['ok'] for v in verdict['arches'].values())
    except Exception as exc:
        verdict['passed'] = False
        verdict['error'] = '%s: %s' % (type(exc).__name__, exc)
        verdict['traceback'] = traceback.format_exc()[-4000:]
    out = run_dir / 'evidence' / (key + '.verdict.json')
    out.write_text(json.dumps(verdict, ensure_ascii=False, indent=2), encoding='utf-8')
    return verdict


def main(argv=None):
    args = parse_args(sys.argv[1:] if argv is None else argv)
    summary = {'schema': 'r_provider_lpk_verify/1', 'issue': 'ISSUE-20261011-02-original-fidelity',
               'scope': 'real 492370 provider archive open -> 491360 -> 4f9a20 -> 491430 -> 4912a0/4b0c80, target adapter replay',
               'passed': False, 'failures': [], 'unverified': []}
    run_dir = None
    try:
        if args.limit < 0:
            raise RuntimeError('--limit must be >= 0')
        if args.jobs <= 0 or args.jobs > 4:
            raise RuntimeError('--jobs must be 1..4')
        if args.chunk_size <= 0:
            raise RuntimeError('--chunk-size must be > 0')
        root = find_workspace_root()
        base = load_base(root)
        guard_root, guard = base.resolve_workspace()
        if Path(guard_root).resolve() != root:
            raise RuntimeError('workspace guard mismatch: %s vs %s' % (guard_root, root))
        root = Path(guard_root).resolve()
        base.bootstrap_paths(root)
        run_dir = base.prepare_run_dir(root, guard, args.run_dir)
        summary['run_dir'] = str(run_dir.relative_to(root))
        summary['tool_sha256'] = sha256_file(Path(__file__).resolve())
        exe = Path(args.exe) if args.exe else root.joinpath(*SETUP_REL) / 'ORETUBAR.EXE'
        script_lpk = Path(args.script_lpk) if args.script_lpk else root.joinpath(*SETUP_REL) / SCRIPT_LPK_NAME
        source_dir = Path(args.source_dir) if args.source_dir else root.joinpath(*SOURCE_REL)
        engine32 = Path(args.engine32) if args.engine32 else root.joinpath(*KRRKZ_REL) / 'tvpwin32.exe'
        engine64 = Path(args.engine64) if args.engine64 else root.joinpath(*KRRKZ_REL) / 'tvpwin64.exe'
        sdk_dir = root.joinpath(*SDK_REL)
        fixture = validate_input_path(
            base, root,
            args.fixture if args.fixture else Path(__file__).resolve().parent / FIXTURE_NAME,
            '--fixture')
        adapter_path = validate_input_path(base, root, args.adapter, '--adapter')
        for path in [exe, script_lpk, engine32, engine64] + [sdk_dir / n for n in SDK_FILES]:
            if not path.is_file():
                raise RuntimeError('missing required file: %s' % path)
        summary['exe_sha256'] = sha256_file(exe)
        if summary['exe_sha256'] != ORETUBAR_SHA256:
            raise RuntimeError('ORETUBAR.EXE sha256 mismatch')
        summary['fixture_sha256'] = sha256_file(fixture)
        summary['adapter_sha256'] = sha256_file(adapter_path)
        summary['adapter_path'] = str(adapter_path.relative_to(root))
        summary['sdk_sha256'] = dict((n, sha256_file(sdk_dir / n)) for n in SDK_FILES)
        meta, entries = base.read_script_index(root, script_lpk)
        meta["archive_path"] = str(Path(script_lpk).resolve())
        if len(entries) != EXPECTED_ENTRIES:
            raise RuntimeError('SCRIPT entry count mismatch')
        entry_ids = set()
        for e in entries:
            key = (e['name'], e['index'])
            if key in entry_ids:
                raise RuntimeError('duplicate SCRIPT entry (name,index): %s' % (key,))
            entry_ids.add(key)
            src = source_dir / e['name']
            if not src.is_file():
                raise RuntimeError('missing source plain: %s' % src)
            expected = src.read_bytes()
            if len(expected) != e['decoded_size']:
                raise RuntimeError('source size mismatch on %s' % e['name'])
            e['expected'] = expected
            e['stored_sha256'] = sha256_bytes(e['stored'])
            e['source_sha256'] = sha256_bytes(expected)
        limit = len(entries) if args.limit == 0 else min(args.limit, len(entries))
        selected = entries[:limit]
        log('original provider oracle on %d entries ...' % len(selected))
        native_rows, native_summary = run_provider_native(root, exe, meta, entries, selected)
        if len(native_rows) != len(selected):
            raise RuntimeError('native row count %d != selected %d'
                               % (len(native_rows), len(selected)))
        for pos, (e, row) in enumerate(zip(selected, native_rows)):
            if row['name'] != e['name'] or row['index'] != e['index']:
                raise RuntimeError('native row order mismatch at %d: %s != %s'
                                   % (pos, row['name'], e['name']))
            if (row['plain_sha256'] != e['source_sha256'] or
                    row['source_sha256'] != e['source_sha256']):
                raise RuntimeError('native/source mismatch on %s' % e['name'])
        summary['native'] = native_summary
        summary['selected_cases'] = len(selected)
        index_sha = sha256_bytes(bytes(meta['index_bytes']))
        source_chain_sha = sha256_bytes(
            ''.join(e['source_sha256'] for e in selected).encode('ascii'))
        summary['native_index_bytes_sha256'] = index_sha
        summary['native_source_chain_sha256'] = source_chain_sha
        shard_index = len(list((run_dir / 'native').glob('*.json')))
        native_doc = {
            'schema': 'r_provider_lpk_verify/native/1',
            'shard': shard_index,
            'count': len(native_rows),
            'index_bytes_sha256': index_sha,
            'encrypted_index_sha256': meta['encrypted_index_sha256'],
            'decrypted_table_sha256': meta['decrypted_table_sha256'],
            'trie_start': meta['trie_start'],
            'entry_start': meta['entry_start'],
            'entry_count': meta['entry_count'],
            'source_chain_sha256': source_chain_sha,
            'summary': native_summary,
            'rows': native_rows,
        }
        (run_dir / 'native' / ('%04d.json' % shard_index)).write_text(
            json.dumps(native_doc, ensure_ascii=False, indent=2), encoding='utf-8')
        chunks = [selected[i:i + args.chunk_size] for i in range(0, len(selected), args.chunk_size)]
        jobs = []
        assigned_ids = set()
        for ci, chunk in enumerate(chunks):
            key = 'chunk-%04d' % ci
            case_ids = [e['name'] for e in chunk]
            for cid in case_ids:
                if cid in assigned_ids:
                    raise RuntimeError('case id assigned twice: %s' % cid)
                assigned_ids.add(cid)
            jobs.append({'key': key, 'expected_cases': len(case_ids),
                         'case_ids': case_ids,
                         'payload': emit_payload(meta, chunk)})
        for job in jobs:
            side = run_dir / 'sidecars' / job['key']
            side.mkdir(parents=True, exist_ok=True)
            (side / 'r_provider_lpk_payload.tjs').write_text(job['payload'], encoding='utf-8', newline='\n')
        context = {'root': root, 'run_dir': run_dir, 'base': base, 'sdk_dir': sdk_dir,
                   'fixture': fixture, 'adapter_path': adapter_path,
                   'engine32': engine32, 'engine64': engine64}
        log('running %d jobs x 2 arches (jobs %d) ...' % (len(jobs), args.jobs))
        verdicts = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
            futures = [pool.submit(build_job, context, job) for job in jobs]
            for job, future in zip(jobs, futures):
                try:
                    verdicts.append(future.result())
                except Exception as exc:
                    verdicts.append({'key': job['key'], 'passed': False,
                                     'error': '%s: %s' % (type(exc).__name__, exc)})
        verdicts.sort(key=lambda v: v.get('key', ''))
        failures = []
        arch_cases = {'32': 0, '64': 0}
        for verdict in verdicts:
            if not verdict.get('passed'):
                failures.append({'key': verdict.get('key'), 'error': verdict.get('error'),
                                 'arches': dict((a, {'ok': v.get('ok'), 'judged': v.get('judged')})
                                                for a, v in verdict.get('arches', {}).items())})
                continue
            for arch, outcome in verdict.get('arches', {}).items():
                case_check = outcome.get('case_ids') or {}
                if not case_check.get('ok'):
                    failures.append({'key': verdict.get('key'), 'arch': arch,
                                     'error': 'case id cross-check failed',
                                     'detail': case_check.get('errors')})
                    continue
                arch_cases[arch] += int(outcome['judged']['cases'])
        for arch in ('32', '64'):
            if arch_cases[arch] != len(selected):
                failures.append({'key': 'arch-' + arch,
                                 'error': 'case total %d != %d' % (arch_cases[arch], len(selected))})
        summary['jobs'] = [{'key': v.get('key'), 'passed': bool(v.get('passed')),
                            'expected_cases': v.get('expected_cases'),
                            'case_ids': v.get('case_ids'),
                            'sources': v.get('sources'),
                            'error': v.get('error'),
                            'arches': dict((a, {'ok': o.get('ok'), 'fresh': o.get('fresh'),
                                                'start_ns': o.get('start_ns'), 'nonce': o.get('nonce'),
                                                'console_sha256': o.get('console_sha256'),
                                                'engine_sha256': o.get('engine_sha256'),
                                                'process': o.get('process'),
                                                'case_ids': o.get('case_ids'),
                                                'judged': o.get('judged')})
                                           for a, o in v.get('arches', {}).items())}
                           for v in verdicts]
        summary['arch_case_totals'] = arch_cases
        summary['failures'] = failures
        summary['passed'] = bool(not failures and len(verdicts) == len(jobs))
        (run_dir / 'receipt.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
        if summary['passed']:
            log('PASS: %d provider cases on both arches' % len(selected))
            return EXIT_OK
        log('FAIL: see receipt.json')
        return EXIT_FAIL
    except Exception as exc:
        summary['failures'].append({'kind': 'internal', 'detail': '%s: %s' % (type(exc).__name__, exc),
                                    'traceback': traceback.format_exc()[-4000:]})
        log('ERROR: %s' % exc)
        if run_dir is not None:
            (run_dir / 'receipt.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
        return EXIT_FAIL


if __name__ == '__main__':
    sys.exit(main())
