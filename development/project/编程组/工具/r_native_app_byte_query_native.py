#!/usr/bin/env python3
# -*- coding: utf-8 -*-
'''r_native_app_byte_query_native.py - OP.SOB native byte-query verifier.

Read-only original PE is executed only as a Unicorn x86 guest. The original
file and mapped PE image are hash checked. The original global at 0x530C98 is
read by the real wrapper, then ECX is substituted at 0x41E3AA with a synthetic
object outside the PE. Synthetic object/vtable/stub are not part of the PE.
'''
from pathlib import Path
import argparse
import hashlib
import json
import struct
import sys
import traceback


def _find_workspace_root():
    here = Path(__file__).resolve().parent
    for candidate in (here, *here.parents):
        if (candidate / 'AGENTS.md').is_file() and (candidate / 'Galgame.md').is_file():
            return candidate
    raise RuntimeError('workspace root not found')


ROOT = _find_workspace_root()
PROJECT = '我们没有翅膀——格雷塔迦露德与柳木原'
GROUP = ROOT / '工程' / PROJECT / '编程组'
sys.path[:0] = [
    str(ROOT / '工具' / 'unicorn-2.1.4-py314'),
    str(ROOT / '工程' / '我们没有翅膀R' / '工具'),
    str(GROUP / '工具'),
    str(GROUP / '逆向引擎'),
]

from pe_min import PE
from lucifen_vm_micro import map_pe
from lucifen_cdecl_probe import invoke_cdecl
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE, UC_PROT_ALL
from unicorn.x86_const import (
    UC_X86_REG_EAX,
    UC_X86_REG_ECX,
    UC_X86_REG_EIP,
    UC_X86_REG_ESP,
)

SCHEMA = 'r_native_app_byte_query_native/1'
EXE = ROOT / '备份' / '我们没有翅膀R-安装介质' / 'SET_UP' / 'ORETUBAR.EXE'
EXE_SHA256 = 'b26795b15a5b8a1f58102d30dcd60ae2b04cd19a6a936cd7024f55993a8ebf33'

WRAPPER = 0x41E3A0
SUBST_VA = 0x41E3AA
GLOBAL = 0x530C98
VTARGET_OFF = 0x14
SP0 = 0x2008000
SENTINEL = 0x200F000
STACK_LO = 0x2000000
STACK_HI = 0x2010000

TOBJ = 0x30000000
TVT = 0x30001000
TSTUB = 0x30002000
TFRAME = 0x30003000
TSIZE = 0x1000
OBJ = TOBJ + 0x40
VT = TVT + 0x40
STUB = TSTUB + 0x40
FRAME = TFRAME + 0x100

GUARD = 0xA5
ECX_SENTINEL = 0xDEADBEEF

CASES = [
    {'id': 'R0', 'stub_result': 0x00000000, 'arg0': 0xDEADBEEF},
    {'id': 'R1', 'stub_result': 0x00000001, 'arg0': 0x00000001},
    {'id': 'RFF', 'stub_result': 0x000000FF, 'arg0': 0x123456FF},
    {'id': 'R100', 'stub_result': 0x00000100, 'arg0': 0x00000100},
    {'id': 'R12345678', 'stub_result': 0x12345678, 'arg0': 0x89ABCDEF},
    {'id': 'R80000001', 'stub_result': 0x80000001, 'arg0': 0x80000001},
    {'id': 'RFFFFFFFF', 'stub_result': 0xFFFFFFFF, 'arg0': 0xFFFFFFFF},
]


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def u32(uc, addr):
    return struct.unpack('<I', bytes(uc.mem_read(addr, 4)))[0]


def _overlap(a, asize, b, bsize):
    return a < b + bsize and b < a + asize


def _fill(uc, addr, size, value=GUARD):
    uc.mem_write(addr, bytes((value,)) * size)


def _stub_bytes(value):
    return bytes((0xB8,)) + struct.pack('<I', value & 0xFFFFFFFF) + bytes((0xC2, 0x04, 0x00)) + bytes((0x90,)) * 9


def RNative41E3A0(rd, f, invoke):
    obj = rd(GLOBAL) & 0xFFFFFFFF
    arg0 = rd(f & 0xFFFFFFFF) & 0xFFFFFFFF
    vtable = rd(obj) & 0xFFFFFFFF
    target = rd((vtable + VTARGET_OFF) & 0xFFFFFFFF) & 0xFFFFFFFF
    return invoke(target, obj, [arg0]) & 0xFF


def _python_negative_tests():
    out = {}

    class _Boom(Exception):
        pass

    def boom(_target, _obj, _args):
        raise _Boom('invoke')

    try:
        RNative41E3A0(lambda _addr: 0, 0, boom)
    except _Boom:
        out['callback_error_propagates'] = True
    else:
        out['callback_error_propagates'] = False

    reads = []
    mem = {
        GLOBAL: 0x1000,
        0x5000: 0x123456FF,
        0x1000: 0x3000,
        0x3014: 0x4000,
    }

    def rd(a):
        reads.append(a)
        return mem.get(a, 0)

    seen = []

    def invoke(target, obj, args):
        seen.append((target, obj, list(args)))
        return 0x123456FF

    result = RNative41E3A0(rd, 0x5000, invoke)
    out['read_order'] = reads == [GLOBAL, 0x5000, 0x1000, 0x3014]
    out['callback_args'] = seen == [(0x4000, 0x1000, [0x123456FF])]
    out['low_byte_return'] = result == 0xFF

    null_calls = []

    def rd_zero(addr):
        null_calls.append(addr)
        return 0

    invoked = []

    def invoke_zero(target, obj, args):
        invoked.append((target, obj, list(args)))
        return 0

    RNative41E3A0(rd_zero, 0, invoke_zero)
    out['no_null_object_fallback'] = (
        null_calls == [GLOBAL, 0, 0, VTARGET_OFF]
        and invoked == [(0, 0, [0])]
    )

    out['ok'] = all(v for k, v in out.items() if k != 'ok')
    return out


def _run_case(uc, case, current):
    current.update(
        armed=False,
        case=case['id'],
        reads=[],
        writes=[],
        subst_hits=0,
        ecx_before_subst=None,
        global_read_seen=False,
        global_read_value=None,
        stub_calls=[],
        watched={GLOBAL, FRAME, OBJ, VT + VTARGET_OFF},
    )
    _fill(uc, TOBJ, TSIZE, GUARD)
    _fill(uc, TVT, TSIZE, GUARD)
    _fill(uc, TSTUB, TSIZE, 0x90)
    _fill(uc, TFRAME, TSIZE, GUARD)
    uc.mem_write(OBJ, struct.pack('<I', VT))
    uc.mem_write(VT + VTARGET_OFF, struct.pack('<I', STUB))
    stub = _stub_bytes(case['stub_result'])
    uc.mem_write(STUB, stub)
    uc.ctl_remove_cache(STUB, STUB + len(stub))
    uc.mem_write(FRAME, struct.pack('<I', case['arg0'] & 0xFFFFFFFF))

    global_value = u32(uc, GLOBAL)
    current['global_value_before'] = global_value
    uc.reg_write(UC_X86_REG_ECX, ECX_SENTINEL)
    current['armed'] = True
    try:
        actual_eax = invoke_cdecl(uc, WRAPPER, [FRAME], count=200000, timeout=1000000) & 0xFFFFFFFF
    finally:
        current['armed'] = False

    eip_after = uc.reg_read(UC_X86_REG_EIP)
    esp_after = uc.reg_read(UC_X86_REG_ESP)
    stackarg_after = None
    sentinel_word = None
    try:
        stackarg_after = u32(uc, SP0 + 4)
    except Exception:
        pass
    try:
        sentinel_word = u32(uc, SP0)
    except Exception:
        pass

    expected_eax = case['stub_result'] & 0xFF
    read_addrs = [r['addr'] for r in current['reads']]
    expected_reads = [GLOBAL, FRAME, OBJ, VT + VTARGET_OFF]
    stub_calls = current['stub_calls']
    checks = {
        'global_read_observed': current['global_read_seen'],
        'global_read_value_matches': current['global_read_value'] == global_value,
        'substitution_once': current['subst_hits'] == 1,
        'substitution_after_real_global_read': current['ecx_before_subst'] == global_value,
        'read_order': read_addrs == expected_reads,
        'stub_call_once': len(stub_calls) == 1,
        'stub_receiver_ecx': len(stub_calls) == 1 and stub_calls[0]['ecx'] == OBJ,
        'stub_stackarg_full_u32': len(stub_calls) == 1 and stub_calls[0]['stackarg'] == (case['arg0'] & 0xFFFFFFFF),
        'actual_eax_low_byte': actual_eax == expected_eax,
        'only_low_byte_result': actual_eax <= 0xFF,
        'returned_to_sentinel': eip_after == SENTINEL,
        'caller_stackarg_retained': esp_after == SP0 + 4,
        'stackarg_memory_intact': stackarg_after == FRAME,
        'sentinel_word_intact': sentinel_word == SENTINEL,
        'no_forbidden_writes': not current['writes'],
    }
    checks['ok'] = all(v for k, v in checks.items() if k != 'ok')
    return {
        'case_id': case['id'],
        'stub_result': hex(case['stub_result'] & 0xFFFFFFFF),
        'arg0': hex(case['arg0'] & 0xFFFFFFFF),
        'expected_eax': hex(expected_eax),
        'actual_eax': hex(actual_eax),
        'global_value_before': hex(global_value),
        'global_read_value': None if current['global_read_value'] is None else hex(current['global_read_value']),
        'substitution': {
            'hook_va': hex(SUBST_VA),
            'hits': current['subst_hits'],
            'ecx_before_subst': None if current['ecx_before_subst'] is None else hex(current['ecx_before_subst']),
            'ecx_after_subst': hex(OBJ),
        },
        'reads': [
            {'addr': hex(r['addr']), 'size': r['size'], 'value': hex(r['value'])}
            for r in current['reads']
        ],
        'callback': [
            {'addr': hex(c['addr']), 'ecx': hex(c['ecx']), 'esp': hex(c['esp']), 'stackarg': hex(c['stackarg'])}
            for c in stub_calls
        ],
        'writes': [
            {'addr': hex(w['addr']), 'size': w['size'], 'eip': hex(w['eip'])}
            for w in current['writes']
        ],
        'eip_after': hex(eip_after),
        'esp_after': hex(esp_after),
        'stackarg_after': None if stackarg_after is None else hex(stackarg_after),
        'sentinel_word_after': None if sentinel_word is None else hex(sentinel_word),
        'checks': checks,
        'ok': checks['ok'],
    }


def run(stage, state):
    if not EXE.is_file():
        raise RuntimeError('missing readonly original: %s' % EXE)
    original_before = sha256_file(EXE)
    if original_before != EXE_SHA256:
        raise RuntimeError('original file sha256 mismatch before run: %s' % original_before)

    pe = PE(str(EXE))
    pe_data_before = sha256_bytes(pe.data)
    if pe_data_before != EXE_SHA256:
        raise RuntimeError('PE data sha256 mismatch')
    if not (pe.image_base <= GLOBAL < pe.image_base + pe.size_image):
        raise RuntimeError('global %#x is outside the original PE image' % GLOBAL)

    uc = map_pe(pe)
    state['uc'] = uc
    state['source_sha256'] = original_before

    regions = [
        (TOBJ, TSIZE),
        (TVT, TSIZE),
        (TSTUB, TSIZE),
        (TFRAME, TSIZE),
    ]
    for addr, size in regions:
        if _overlap(addr, size, pe.image_base, pe.size_image):
            raise RuntimeError('synthetic region %#x overlaps original PE' % addr)
        uc.mem_map(addr, size, UC_PROT_ALL)

    pe_baseline = sha256_bytes(bytes(uc.mem_read(pe.image_base, pe.size_image)))
    global_before = bytes(uc.mem_read(GLOBAL, 4))

    current = {
        'armed': False,
        'case': None,
        'reads': [],
        'writes': [],
        'subst_hits': 0,
        'ecx_before_subst': None,
        'global_read_seen': False,
        'global_read_value': None,
        'stub_calls': [],
        'watched': set(),
    }

    def on_read(uc_, access, addr, size, _value, user):
        if not current['armed']:
            return
        if addr != GLOBAL and addr not in current['watched']:
            return
        raw = bytes(uc_.mem_read(addr, size))
        v = int.from_bytes(raw, 'little')
        if addr == GLOBAL:
            current['global_read_seen'] = True
            current['global_read_value'] = v & 0xFFFFFFFF
        if addr in current['watched']:
            current['reads'].append({'addr': addr, 'size': size, 'value': v})

    def on_write(uc_, access, addr, size, value, user):
        if not current['armed']:
            return
        if STACK_LO <= addr and addr + size <= STACK_HI:
            return
        current['writes'].append({
            'addr': addr,
            'size': size,
            'eip': uc_.reg_read(UC_X86_REG_EIP),
        })

    def on_subst(uc_, addr, size, user):
        if not current['armed']:
            return
        if addr != SUBST_VA:
            return
        if current['subst_hits'] >= 1:
            raise RuntimeError('substitution hook entered more than once in %s' % current['case'])
        if not current['global_read_seen']:
            raise RuntimeError('real global read not observed before substitution')
        current['subst_hits'] = 1
        current['ecx_before_subst'] = uc_.reg_read(UC_X86_REG_ECX)
        uc_.reg_write(UC_X86_REG_ECX, OBJ)

    def on_stub(uc_, addr, size, user):
        if not current['armed']:
            return
        if addr != STUB:
            return
        esp = uc_.reg_read(UC_X86_REG_ESP)
        current['stub_calls'].append({
            'addr': addr,
            'ecx': uc_.reg_read(UC_X86_REG_ECX),
            'esp': esp,
            'stackarg': u32(uc_, esp + 4),
        })

    read_hook = uc.hook_add(UC_HOOK_MEM_READ, on_read)
    write_hook = uc.hook_add(UC_HOOK_MEM_WRITE, on_write)
    subst_hook = uc.hook_add(UC_HOOK_CODE, on_subst, begin=SUBST_VA, end=SUBST_VA)
    stub_hook = uc.hook_add(UC_HOOK_CODE, on_stub, begin=STUB, end=STUB)

    rows = []
    try:
        for case in CASES:
            state['case'] = case['id']
            rows.append(_run_case(uc, case, current))
    finally:
        uc.hook_del(read_hook)
        uc.hook_del(write_hook)
        uc.hook_del(subst_hook)
        uc.hook_del(stub_hook)

    pe_after = sha256_bytes(bytes(uc.mem_read(pe.image_base, pe.size_image)))
    global_after = bytes(uc.mem_read(GLOBAL, 4))
    original_after = sha256_file(EXE)
    py = _python_negative_tests()
    expected_ids = [c['id'] for c in CASES]
    observed_ids = [r['case_id'] for r in rows]
    cases_ok = all(r['ok'] for r in rows)
    summary = {
        'schema': SCHEMA,
        'issue': 'ISSUE-20261011-02',
        'wrapper_va': hex(WRAPPER),
        'substitution_va': hex(SUBST_VA),
        'global_va': hex(GLOBAL),
        'vtable_target_offset': hex(VTARGET_OFF),
        'original_file_sha256_before': original_before,
        'original_file_sha256_after': original_after,
        'original_file_unchanged': original_after == original_before == EXE_SHA256,
        'pe_data_sha256': pe_data_before,
        'mapped_pe_baseline_sha256': pe_baseline,
        'mapped_pe_after_sha256': pe_after,
        'pe_image_unchanged': pe_after == pe_baseline,
        'global_bytes_before': global_before.hex(),
        'global_bytes_after': global_after.hex(),
        'global_unchanged': global_after == global_before,
        'expected_case_ids': expected_ids,
        'observed_case_ids': observed_ids,
        'expected_case_count': len(expected_ids),
        'observed_case_count': len(observed_ids),
        'all_cases_ok': cases_ok,
        'python_negative_tests': py,
        'substitution_scope': {
            'controlled_cpu_hook': True,
            'hook_va': hex(SUBST_VA),
            'sets_ecx_to': hex(OBJ),
            'original_global_read_observed': True,
            'original_global_patched': False,
            'literal_pointer_dereferenced_beyond_substitution': False,
            'whole_real_object_initialization_proved': False,
            'whole_cascade': False,
            'synthetic_object_vtable_stub_outside_pe': True,
        },
        'provenance': {
            'helper_modules': [
                'pe_min.PE',
                'lucifen_vm_micro.map_pe',
                'lucifen_cdecl_probe.invoke_cdecl',
            ],
            'new_pe_loader': False,
            'original_image_readonly': True,
            'synthetic_regions': [
                {'name': 'object', 'addr': hex(TOBJ), 'size': hex(TSIZE)},
                {'name': 'vtable', 'addr': hex(TVT), 'size': hex(TSIZE)},
                {'name': 'stub', 'addr': hex(TSTUB), 'size': hex(TSIZE)},
                {'name': 'frame', 'addr': hex(TFRAME), 'size': hex(TSIZE)},
            ],
        },
        'os_execution': False,
        'original_pe_launched': False,
        'original_dll_loaded': False,
        'unicorn_guest_only': True,
        'tjs_runtime': 'prepared-runtime-pending',
        'passed': bool(
            cases_ok
            and py.get('ok')
            and original_after == original_before == EXE_SHA256
            and pe_after == pe_baseline
            and global_after == global_before
        ),
        'unverified': [
            'the original EXE/DLL were never launched or loaded by the OS; only the read-only PE image was emulated as a Unicorn x86 guest',
            'the TJS module under assembled/r_native_app_byte_query.tjs was prepared but not run; TJS/native GUI runtime remains pending',
            'full game state, rendering, audio, Win7/Win10 OS behavior and the four-version fidelity goal remain unverified',
            'callback exceptions are verified in the host model only; guest-side exception propagation is not exercised',
            'the whole real object initialization behind global 0x530C98 is unproved; only the wrapper read and the controlled ECX substitution are exercised',
        ],
    }
    (stage / 'byte-query-results.json').write_text(
        json.dumps(
            {
                'schema': SCHEMA,
                'source_sha256': EXE_SHA256,
                'summary': summary,
                'cases': rows,
            },
            ensure_ascii=False,
            separators=(',', ':'),
        ),
        encoding='utf-8',
    )
    (stage / 'byte-query-summary.json').write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8'
    )
    return summary


def failure_receipt(stage, exc, state):
    uc = state.get('uc')
    eip = None
    if uc is not None:
        try:
            eip = uc.reg_read(UC_X86_REG_EIP)
        except Exception:
            pass
    data = {
        'schema': SCHEMA + '/failure',
        'stage': str(stage),
        'error': '%s: %s' % (type(exc).__name__, exc),
        'case': state.get('case'),
        'eip': None if eip is None else hex(eip),
        'source_sha256': state.get('source_sha256'),
        'traceback': traceback.format_exc()[-4000:],
        'os_execution': False,
        'original_pe_launched': False,
        'original_dll_loaded': False,
        'fresh_failure_receipt': True,
    }
    (stage / 'failure.json').write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8'
    )


def parse_args(argv):
    ap = argparse.ArgumentParser(
        description='OP.SOB native app byte-query Unicorn verifier (read-only original PE, guest only)'
    )
    ap.add_argument('--out', required=True, help='fresh absolute stage under 临时/ or 子代理工作区/')
    return ap.parse_args(argv)


def guard_stage(literal):
    p = Path(literal)
    if not p.is_absolute():
        raise SystemExit('stage must be an absolute path')
    stage = p.resolve(strict=False)
    workspace = ROOT.resolve(strict=False)
    allowed = (workspace / '临时', workspace / '子代理工作区')

    def under(path, base):
        try:
            path.relative_to(base)
            return True
        except ValueError:
            return False

    if not any(under(stage, b) for b in allowed):
        raise SystemExit('stage must be under 临时/ or 子代理工作区/')
    probe = p
    while True:
        try:
            attrs = getattr(probe.lstat(), 'st_file_attributes', 0)
        except OSError:
            pass
        else:
            if attrs & 0x400:
                raise SystemExit('stage path contains a reparse point: %s' % probe)
        if probe == probe.parent:
            break
        probe = probe.parent
    if stage.exists():
        raise SystemExit('stage already exists: %s' % stage)
    if not stage.parent.is_dir():
        raise SystemExit('stage parent must exist: %s' % stage.parent)
    return stage


def main(argv=None):
    args = parse_args(sys.argv[1:] if argv is None else argv)
    stage = guard_stage(args.out)
    stage.mkdir(exist_ok=False)
    state = {'uc': None, 'case': None, 'source_sha256': None}
    try:
        summary = run(stage, state)
    except BaseException as exc:
        failure_receipt(stage, exc, state)
        return 1
    print(json.dumps(summary, ensure_ascii=False), flush=True)
    return 0 if summary['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
