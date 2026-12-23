#!/usr/bin/env python3
# -*- coding: utf-8 -*-
'''r_native_object_virtual_group_native.py - object virtual-group wrapper verifier.

Read-only original PE is emulated only as a Unicorn x86 guest. Synthetic frame,
object, vtable and target stubs live outside the PE. Callback stubs prove only
the four wrapper contracts, not the hidden renderer methods they call.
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
    for cand in (here, *here.parents):
        if (cand / 'AGENTS.md').is_file() and (cand / 'Galgame.md').is_file():
            return cand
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
from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_ECX, UC_X86_REG_EIP, UC_X86_REG_ESP

SCHEMA = 'r_native_object_virtual_group_native/1'
EXE = ROOT / '备份' / '我们没有翅膀R-安装介质' / 'SET_UP' / 'ORETUBAR.EXE'
EXE_SHA256 = 'b26795b15a5b8a1f58102d30dcd60ae2b04cd19a6a936cd7024f55993a8ebf33'
WRAP_B80 = 0x424B80
WRAP_BA0 = 0x424BA0
WRAP_BC0 = 0x424BC0
WRAP_AD0 = 0x424AD0
OFF_B80 = 0x30
OFF_BA0 = 0x34
OFF_BC0 = 0x38
OFF_AD0 = 0x08
DATA_START = 0x30000000
DATA_SIZE = 0x20000
DATA_END = DATA_START + DATA_SIZE
D_OBJ = DATA_START + 0x40
D_VT = DATA_START + 0x1040
D_STUB = DATA_START + 0x2040
D_FA = DATA_START + 0x3044
D_FB = DATA_START + 0x140A8
SP0 = 0x2008000
SENTINEL = 0x200F000
STACK_LO = 0x2000000
STACK_HI = 0x2010000
GUARD = 0xA5
M = 0xFFFFFFFF


def RNative424B80(rd, rb, f, invoke):
    frame = f & M
    p = rd(frame) & M
    if p == 0:
        return 0xFFFFFFFE
    push = ((frame & 0xFFFFFF00) | (rb((frame + 4) & M) & 0xFF)) & M
    vt = rd(p) & M
    target = rd((vt + OFF_B80) & M) & M
    return invoke(target, p, [push]) & M


def RNative424BA0(rd, rb, f, invoke):
    frame = f & M
    p = rd(frame) & M
    if p == 0:
        return 0xFFFFFFFE
    push = ((frame & 0xFFFFFF00) | (rb((frame + 4) & M) & 0xFF)) & M
    vt = rd(p) & M
    target = rd((vt + OFF_BA0) & M) & M
    return invoke(target, p, [push]) & M


def RNative424BC0(rd, f, invoke):
    frame = f & M
    p = rd(frame) & M
    if p == 0:
        return 0
    vt = rd(p) & M
    arg2 = rd((frame + 8) & M) & M
    arg1 = rd((frame + 4) & M) & M
    target = rd((vt + OFF_BC0) & M) & M
    return invoke(target, p, [arg1, arg2]) & 0xFF


def RNative424AD0(rd, f, invoke):
    frame = f & M
    p = rd(frame) & M
    if p == 0:
        return 0
    vt = rd(p) & M
    arg1 = rd((frame + 4) & M) & M
    push = ((frame & 0xFFFFFF00) | (1 if arg1 != 0 else 0)) & M
    target = rd((vt + OFF_AD0) & M) & M
    invoke(target, p, [push])
    return 0


def _sha_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def _sha_bytes(data):
    return hashlib.sha256(data).hexdigest()


def _u32(uc, addr):
    return struct.unpack('<I', bytes(uc.mem_read(addr & M, 4)))[0]


def _fill(uc, addr, size, value=GUARD):
    uc.mem_write(addr, bytes((value,)) * size)


def _stub_bytes(value, pop):
    return (bytes((0xB8,)) + struct.pack('<I', value & M) +
            bytes((0xC2,)) + struct.pack('<H', pop & 0xFFFF) +
            bytes((0x90,)) * 9)


def _overlap(a, asize, b, bsize):
    return a < b + bsize and b < a + asize


def _python_tests():
    out = {}

    def rdmem(mem, reads):
        def rd(addr):
            a = addr & M
            reads.append(a)
            return mem.get(a, 0) & M
        return rd

    def byterdmem(mem, bytemem, reads):
        def rd(addr):
            a = addr & M
            reads.append(('rd', a, 4))
            if a not in mem:
                raise KeyError('unset RD at 0x%08X' % a)
            return mem[a] & M

        def rb(addr):
            a = addr & M
            reads.append(('rb', a, 1))
            if a not in bytemem:
                raise KeyError('unset RB at 0x%08X' % a)
            return bytemem[a] & 0xFF

        return rd, rb

    def inv(calls, value):
        def invoke(target, receiver, args):
            calls.append((target & M, receiver & M, tuple(x & M for x in args)))
            return value & M
        return invoke

    f = 0x5000
    p = 0x1000
    vt = 0x2000
    t = 0x3000
    mem = {f: p, p: vt, vt + OFF_B80: t}
    reads = []
    calls = []
    rd, rb = byterdmem(mem, {f + 4: 0xAB}, reads)
    got = RNative424B80(rd, rb, f, inv(calls, 0x89ABCDEF))
    out['b80_full_return'] = got == 0x89ABCDEF
    out['b80_order'] = reads == [
        ('rd', f, 4), ('rb', f + 4, 1), ('rd', p, 4),
        ('rd', vt + OFF_B80, 4)]
    out['b80_args'] = calls == [(t, p, ((f & 0xFFFFFF00) | 0xAB,))]

    f2 = 0x6000
    mem2 = {f2: p, p: vt, vt + OFF_BA0: t}
    reads2 = []
    calls2 = []
    rd2, rb2 = byterdmem(mem2, {f2 + 4: 0x5A}, reads2)
    got2 = RNative424BA0(rd2, rb2, f2, inv(calls2, 0x80000001))
    out['ba0_full_return'] = got2 == 0x80000001
    out['ba0_order'] = reads2 == [
        ('rd', f2, 4), ('rb', f2 + 4, 1), ('rd', p, 4),
        ('rd', vt + OFF_BA0, 4)]
    out['ba0_args'] = calls2 == [(t, p, ((f2 & 0xFFFFFF00) | 0x5A,))]

    null_mem = {f: 0}
    null_reads = []
    null_calls = []
    null_rd, null_rb = byterdmem(null_mem, {}, null_reads)
    null_got = RNative424B80(null_rd, null_rb, f, inv(null_calls, 0))
    out['b80_null'] = (null_got == 0xFFFFFFFE and
                       null_reads == [('rd', f, 4)] and null_calls == [])

    f3 = 0x7000
    p3 = 0x1100
    vt3 = 0x2200
    t3 = 0x3300
    mem3 = {f3: p3, f3 + 4: 0x11111111, f3 + 8: 0x22222222,
            p3: vt3, vt3 + OFF_BC0: t3}
    reads3 = []
    calls3 = []
    got3 = RNative424BC0(rdmem(mem3, reads3), f3, inv(calls3, 0x12345678))
    out['bc0_low_return'] = got3 == 0x78
    out['bc0_order'] = reads3 == [f3, p3, f3 + 8, f3 + 4, vt3 + OFF_BC0]
    out['bc0_args'] = calls3 == [(t3, p3, (0x11111111, 0x22222222))]

    f4 = 0x8000
    p4 = 0x1200
    vt4 = 0x2300
    t4 = 0x3400
    mem4 = {f4: p4, f4 + 4: 0x100, p4: vt4, vt4 + OFF_AD0: t4}
    reads4 = []
    calls4 = []
    got4 = RNative424AD0(rdmem(mem4, reads4), f4, inv(calls4, 0xFFFFFFFF))
    out['ad0_zero_return'] = got4 == 0
    out['ad0_order'] = reads4 == [f4, p4, f4 + 4, vt4 + OFF_AD0]
    out['ad0_bool1'] = calls4 == [(t4, p4, ((f4 & 0xFFFFFF00) | 1,))]

    mem5 = {f4: p4, f4 + 4: 0, p4: vt4, vt4 + OFF_AD0: t4}
    reads5 = []
    calls5 = []
    RNative424AD0(rdmem(mem5, reads5), f4, inv(calls5, 0))
    out['ad0_bool0'] = calls5 == [(t4, p4, ((f4 & 0xFFFFFF00) | 0,))]

    def boom(_target, _receiver, _args):
        raise RuntimeError('callback')
    try:
        RNative424B80(rd, rb, f, boom)
    except RuntimeError:
        out['callback_error_propagates'] = True
    else:
        out['callback_error_propagates'] = False

    out['ok'] = all(v for k, v in out.items() if k != 'ok')
    return out


def _make_cases():
    def byte_case(cid, wrapper, off, frame, word, result):
        push = ((frame & 0xFFFFFF00) | (word & 0xFF)) & M
        return {
            'id': cid, 'wrapper': wrapper, 'off': off, 'frame': frame,
            'p': D_OBJ, 'frame4': word, 'frame8': None,
            'stub_result': result, 'stub_pop': 4, 'expect_eax': result & M,
            'expect_reads': [(frame, 4), (frame + 4, 1), (D_OBJ, 4),
                             (D_VT + off, 4)],
            'expect_args': [push], 'expect_invokes': 1,
        }

    def byte_null(cid, wrapper, off, frame):
        return {
            'id': cid, 'wrapper': wrapper, 'off': off, 'frame': frame,
            'p': 0, 'frame4': 0xDEADBEEF, 'frame8': None,
            'stub_result': 0, 'stub_pop': 4, 'expect_eax': 0xFFFFFFFE,
            'expect_reads': [(frame, 4)], 'expect_args': [],
            'expect_invokes': 0,
        }

    def bc0_case(cid, frame, arg1, arg2, result):
        return {
            'id': cid, 'wrapper': WRAP_BC0, 'off': OFF_BC0, 'frame': frame,
            'p': D_OBJ, 'frame4': arg1, 'frame8': arg2,
            'stub_result': result, 'stub_pop': 8, 'expect_eax': result & 0xFF,
            'expect_reads': [(frame, 4), (D_OBJ, 4), (frame + 8, 4),
                             (frame + 4, 4), (D_VT + OFF_BC0, 4)],
            'expect_args': [arg1 & M, arg2 & M], 'expect_invokes': 1,
        }

    def bc0_null(cid, frame):
        return {
            'id': cid, 'wrapper': WRAP_BC0, 'off': OFF_BC0, 'frame': frame,
            'p': 0, 'frame4': 0x11111111, 'frame8': 0x22222222,
            'stub_result': 0, 'stub_pop': 8, 'expect_eax': 0,
            'expect_reads': [(frame, 4)], 'expect_args': [],
            'expect_invokes': 0,
        }

    def ad0_case(cid, frame, arg1, result):
        push = ((frame & 0xFFFFFF00) | (1 if arg1 != 0 else 0)) & M
        return {
            'id': cid, 'wrapper': WRAP_AD0, 'off': OFF_AD0, 'frame': frame,
            'p': D_OBJ, 'frame4': arg1, 'frame8': None,
            'stub_result': result, 'stub_pop': 4, 'expect_eax': 0,
            'expect_reads': [(frame, 4), (D_OBJ, 4), (frame + 4, 4),
                             (D_VT + OFF_AD0, 4)],
            'expect_args': [push], 'expect_invokes': 1,
        }

    def ad0_null(cid, frame):
        return {
            'id': cid, 'wrapper': WRAP_AD0, 'off': OFF_AD0, 'frame': frame,
            'p': 0, 'frame4': 0xFFFFFFFF, 'frame8': None,
            'stub_result': 0, 'stub_pop': 4, 'expect_eax': 0,
            'expect_reads': [(frame, 4)], 'expect_args': [],
            'expect_invokes': 0,
        }

    return [
        byte_null('vg_b80_p0', WRAP_B80, OFF_B80, D_FA),
        byte_case('vg_b80_byte00_f44', WRAP_B80, OFF_B80, D_FA, 0x00000000, 0x12345678),
        byte_case('vg_b80_byteff_fa8', WRAP_B80, OFF_B80, D_FB, 0x123456FF, 0x89ABCDEF),
        byte_case('vg_b80_byteab_hi', WRAP_B80, OFF_B80, D_FB, 0x123456AB, 0xFFFFFFFF),
        byte_null('vg_ba0_p0', WRAP_BA0, OFF_BA0, D_FB),
        byte_case('vg_ba0_byte5a_f44', WRAP_BA0, OFF_BA0, D_FA, 0xABCDE05A, 0x80000001),
        byte_case('vg_ba0_byteff_fa8', WRAP_BA0, OFF_BA0, D_FB, 0x000000FF, 0xDEADBEEF),
        bc0_null('vg_bc0_p0', D_FA),
        bc0_case('vg_bc0_args_f44', D_FA, 0x11111111, 0x22222222, 0x12345678),
        bc0_case('vg_bc0_args_fa8', D_FB, 0xFFFFFFFF, 0x00000000, 0x000001FF),
        ad0_null('vg_ad0_p0', D_FB),
        ad0_case('vg_ad0_bool0_f44', D_FA, 0x00000000, 0xFFFFFFFF),
        ad0_case('vg_ad0_bool1_100_fa8', D_FB, 0x00000100, 0x12345678),
        ad0_case('vg_ad0_bool1_ff_fa8', D_FB, 0xFFFFFFFF, 0x89ABCDEF),
    ]


CASES = _make_cases()


def _setup_case(uc, case):
    _fill(uc, DATA_START, DATA_SIZE, GUARD)
    frame = case['frame']
    uc.mem_write(frame, struct.pack('<I', case['p'] & M))
    if case['p'] != 0:
        uc.mem_write(D_OBJ, struct.pack('<I', D_VT))
        uc.mem_write(D_VT + case['off'], struct.pack('<I', D_STUB))
    if case['frame4'] is not None:
        uc.mem_write(frame + 4, struct.pack('<I', case['frame4'] & M))
    if case['frame8'] is not None:
        uc.mem_write(frame + 8, struct.pack('<I', case['frame8'] & M))
    stub = _stub_bytes(case['stub_result'], case['stub_pop'])
    uc.mem_write(D_STUB, stub)
    uc.ctl_remove_cache(D_STUB, D_STUB + len(stub))
    return stub


def _run_case(uc, case):
    stub = _setup_case(uc, case)
    before = _sha_bytes(bytes(uc.mem_read(DATA_START, DATA_SIZE)))
    current = {'armed': False, 'reads': [], 'writes': [], 'stub_calls': []}

    def on_read(uc_, access, addr, size, value, user):
        if not current['armed']:
            return
        a = addr & M
        if DATA_START <= a < DATA_END:
            raw = bytes(uc_.mem_read(a, size))
            current['reads'].append((a, int(size), int.from_bytes(raw, 'little')))

    def on_write(uc_, access, addr, size, value, user):
        if not current['armed']:
            return
        a = addr & M
        s = int(size)
        if STACK_LO <= a and a + s <= STACK_HI:
            return
        current['writes'].append(
            (a, s, uc_.reg_read(UC_X86_REG_EIP) & M))

    def on_stub(uc_, addr, size, user):
        if not current['armed'] or addr != D_STUB:
            return
        esp = uc_.reg_read(UC_X86_REG_ESP) & M
        current['stub_calls'].append({
            'ecx': uc_.reg_read(UC_X86_REG_ECX) & M,
            'esp': esp,
            'arg0': _u32(uc_, (esp + 4) & M),
            'arg1': _u32(uc_, (esp + 8) & M),
            'code': bytes(uc_.mem_read(D_STUB, len(stub))),
        })

    hooks = [
        uc.hook_add(UC_HOOK_MEM_READ, on_read, begin=DATA_START, end=DATA_END - 1),
        uc.hook_add(UC_HOOK_MEM_WRITE, on_write),
        uc.hook_add(UC_HOOK_CODE, on_stub, begin=D_STUB, end=D_STUB),
    ]
    raw_eax = None
    error = None
    eip_after = None
    esp_after = None
    try:
        uc.reg_write(UC_X86_REG_ECX, 0xDEADBEEF)
        current['armed'] = True
        raw_eax = invoke_cdecl(
            uc, case['wrapper'], [case['frame']],
            count=200000, timeout=1000000) & M
        eip_after = uc.reg_read(UC_X86_REG_EIP) & M
        esp_after = uc.reg_read(UC_X86_REG_ESP) & M
    except Exception as exc:
        error = '%s: %s' % (type(exc).__name__, exc)
    finally:
        current['armed'] = False
        for hook in hooks:
            uc.hook_del(hook)

    after = _sha_bytes(bytes(uc.mem_read(DATA_START, DATA_SIZE)))
    try:
        sentinel_word = _u32(uc, SP0)
        stackarg_after = _u32(uc, SP0 + 4)
    except Exception:
        sentinel_word = None
        stackarg_after = None

    exp_reads = [(a, s) for a, s in case['expect_reads']]
    obs_reads = [(a, s) for a, s, _v in current['reads']]
    calls = current['stub_calls']
    exp_args = case['expect_args']

    def args_ok():
        if len(calls) != case['expect_invokes']:
            return False
        if not calls:
            return True
        c = calls[0]
        if c['ecx'] != case['p']:
            return False
        if c['arg0'] != (exp_args[0] & M):
            return False
        if len(exp_args) > 1 and c['arg1'] != (exp_args[1] & M):
            return False
        return True

    target_read_ok = True
    if case['p'] != 0:
        target_read_ok = any(
            a == ((D_VT + case['off']) & M) and v == D_STUB
            for a, _s, v in current['reads'])

    checks = {
        'error_free': error is None,
        'read_order_exact': obs_reads == exp_reads,
        'invoke_count': len(calls) == case['expect_invokes'],
        'callback_args': args_ok(),
        'callback_ecx_p': (len(calls) == 0) or
                          all(c['ecx'] == case['p'] for c in calls),
        'target_read_is_stub': target_read_ok,
        'stub_code_exact': all(c['code'] == stub for c in calls),
        'stub_esp_sane': all(
            c['esp'] % 4 == 0 and STACK_LO <= c['esp'] < STACK_HI
            for c in calls),
        'eax_contract': raw_eax == case['expect_eax'],
        'return_to_sentinel': eip_after == SENTINEL,
        'wrapper_cdecl_ret': esp_after == SP0 + 4,
        'caller_arg_retained': stackarg_after == case['frame'],
        'sentinel_word_intact': sentinel_word == SENTINEL,
        'no_forbidden_writes': not current['writes'],
        'source_immutable': before == after,
    }
    ok = all(checks.values())
    return {
        'case_id': case['id'],
        'wrapper': hex(case['wrapper']),
        'frame': hex(case['frame']),
        'p': hex(case['p']),
        'frame4': None if case['frame4'] is None else hex(case['frame4'] & M),
        'frame8': None if case['frame8'] is None else hex(case['frame8'] & M),
        'stub_result': hex(case['stub_result'] & M),
        'stub_pop': case['stub_pop'],
        'expected_eax': hex(case['expect_eax']),
        'raw_eax': None if raw_eax is None else hex(raw_eax),
        'error': error,
        'expected_reads': [{'addr': hex(a), 'size': s} for a, s in exp_reads],
        'observed_reads': [
            {'addr': hex(a), 'size': s, 'value': hex(v)}
            for a, s, v in current['reads']],
        'expected_args': [hex(x & M) for x in exp_args],
        'stub_calls': [
            {'ecx': hex(c['ecx']), 'esp': hex(c['esp']),
             'arg0': hex(c['arg0']), 'arg1': hex(c['arg1'])}
            for c in calls],
        'writes': [
            {'addr': hex(a), 'size': s, 'eip': hex(e)}
            for a, s, e in current['writes']],
        'eip_after': None if eip_after is None else hex(eip_after),
        'esp_after': None if esp_after is None else hex(esp_after),
        'sentinel_word': None if sentinel_word is None else hex(sentinel_word),
        'stackarg_after': None if stackarg_after is None else hex(stackarg_after),
        'checks': checks,
        'ok': ok,
    }


def run(stage, state):
    if not EXE.is_file():
        raise RuntimeError('missing readonly original: %s' % EXE)
    original_before = _sha_file(EXE)
    if original_before != EXE_SHA256:
        raise RuntimeError('original file sha256 mismatch before run: %s' % original_before)
    pe = PE(str(EXE))
    pe_data_before = _sha_bytes(pe.data)
    if pe_data_before != EXE_SHA256:
        raise RuntimeError('PE data sha256 mismatch: %s' % pe_data_before)
    uc = map_pe(pe)
    state['uc'] = uc
    state['source_sha256'] = original_before
    if _overlap(DATA_START, DATA_SIZE, pe.image_base, pe.size_image):
        raise RuntimeError('synthetic region overlaps original PE')
    uc.mem_map(DATA_START, DATA_SIZE, UC_PROT_ALL)
    pe_baseline = _sha_bytes(bytes(uc.mem_read(pe.image_base, pe.size_image)))

    rows = []
    for case in CASES:
        state['case'] = case['id']
        rows.append(_run_case(uc, case))

    pe_after = _sha_bytes(bytes(uc.mem_read(pe.image_base, pe.size_image)))
    original_after = _sha_file(EXE)
    py = _python_tests()
    expected_ids = [c['id'] for c in CASES]
    observed_ids = [r['case_id'] for r in rows]
    all_rows = all(r['ok'] for r in rows)
    summary = {
        'schema': SCHEMA,
        'issue': 'virtual-wrapper-group-20261023-01',
        'wrapper_vas': {
            '424B80': hex(WRAP_B80),
            '424BA0': hex(WRAP_BA0),
            '424BC0': hex(WRAP_BC0),
            '424AD0': hex(WRAP_AD0),
        },
        'vtable_offsets': {
            '424B80': hex(OFF_B80),
            '424BA0': hex(OFF_BA0),
            '424BC0': hex(OFF_BC0),
            '424AD0': hex(OFF_AD0),
        },
        'frame_addresses': {'f44': hex(D_FA), 'fa8': hex(D_FB)},
        'original_file_sha256_before': original_before,
        'original_file_sha256_after': original_after,
        'original_file_unchanged': original_after == original_before == EXE_SHA256,
        'pe_data_sha256': pe_data_before,
        'mapped_pe_baseline_sha256': pe_baseline,
        'mapped_pe_after_sha256': pe_after,
        'pe_image_unchanged': pe_after == pe_baseline,
        'expected_case_ids': expected_ids,
        'observed_case_ids': observed_ids,
        'expected_case_count': len(expected_ids),
        'observed_case_count': len(observed_ids),
        'all_cases_ok': all_rows,
        'python_negative_tests': py,
        'substitution_scope': {
            'actual_wrappers_emulated': True,
            'synthetic_frame_object_vtable_stub_outside_pe': True,
            'intercept_inside_real_wrapper': False,
            'callback_stubs_only': True,
            'renderer_semantics_guessed': False,
            'whole_game_cascade': False,
        },
        'os_execution': False,
        'original_pe_launched': False,
        'original_dll_loaded': False,
        'unicorn_guest_only': True,
        'tjs_runtime': 'prepared-runtime-pending',
        'unverified': [
            'the original EXE/DLL were never launched or loaded by the OS; only the read-only PE image was emulated as a Unicorn x86 guest',
            'the TJS module and fixture were prepared but not run',
            'callback target stubs prove only wrapper read order, arguments, return truncation and ESP cleanup, not the real virtual methods or rendering semantics',
            'full game state, rendering, audio, OS behavior and whole-cascade fidelity remain unverified',
        ],
        'passed': bool(
            all_rows and py.get('ok') and
            original_after == original_before == EXE_SHA256 and
            pe_after == pe_baseline),
    }
    (stage / 'virtual-group-results.json').write_text(
        json.dumps({'schema': SCHEMA, 'source_sha256': EXE_SHA256,
                    'summary': summary, 'cases': rows},
                   ensure_ascii=False, separators=(',', ':')),
        encoding='utf-8')
    (stage / 'virtual-group-summary.json').write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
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
        json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')


def parse_args(argv):
    ap = argparse.ArgumentParser(
        description='object virtual-group wrapper Unicorn verifier')
    ap.add_argument('--out', required=True,
                    help='fresh absolute stage under 临时/ or 子代理工作区/')
    return ap.parse_args(argv)


def guard_stage(literal):
    p = Path(literal)
    if not p.is_absolute():
        raise SystemExit('stage must be an absolute path')
    stage = p.resolve(strict=False)
    workspace = ROOT.resolve(strict=False)

    def under(path, base):
        try:
            path.relative_to(base)
            return True
        except ValueError:
            return False

    if not (under(stage, workspace / '临时') or
            under(stage, workspace / '子代理工作区')):
        raise SystemExit('stage must be under 临时/ or 子代理工作区/')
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
