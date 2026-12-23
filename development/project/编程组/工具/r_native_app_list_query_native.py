#!/usr/bin/env python3
# -*- coding: utf-8 -*-
'''r_native_app_list_query_native.py - real native 0x485E70 list-query verifier.

Read-only original PE is executed only as a Unicorn x86 guest. The original
file and mapped PE image are hash checked. The real method 0x485E70 is run
directly and through the real wrapper 0x41E3A0. At wrapper substitution VA
0x41E3AA ECX is replaced once with a synthetic object; the original global
0x530C98 is still actually read. All objects/lists/head/payload/frame are
synthetic guest memory outside the PE. No result stub is written.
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
from lucifen_thiscall_probe import invoke_thiscall_args
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE, UC_PROT_ALL
from unicorn.x86_const import (
    UC_X86_REG_ECX,
    UC_X86_REG_EIP,
    UC_X86_REG_ESI,
    UC_X86_REG_ESP,
)

SCHEMA = 'r_native_app_list_query_native/1'
EXE = ROOT / '备份' / '我们没有翅膀R-安装介质' / 'SET_UP' / 'ORETUBAR.EXE'
EXE_SHA256 = 'b26795b15a5b8a1f58102d30dcd60ae2b04cd19a6a936cd7024f55993a8ebf33'

TARGET = 0x485E70
WRAPPER = 0x41E3A0
SUBST_VA = 0x41E3AA
GLOBAL = 0x530C98
VTARGET_OFF = 0x14

SP0 = 0x2008000
SENTINEL = 0x200F000
STACK_LO = 0x2000000
STACK_HI = 0x2010000
ESI_SENTINEL = 0x5A5A5A5A
ECX_SENTINEL = 0xDEADBEEF
MASK = 0xFFFFFFFF
GUARD = 0xA5
PAGE_SIZE = 0x1000

OBJ = 0x30000023
HEAD = 0x31000003
N1 = 0x32000105
N2 = 0x33000207
N3 = 0x34000309
P1 = 0x3500040B
P2 = 0x3600050D
P3 = 0x3700060F
VT = 0x38000811
FRAME = 0x39000913

SYNTH_PAGES = [
    ('object', 0x30000000),
    ('head', 0x31000000),
    ('node1', 0x32000000),
    ('node2', 0x33000000),
    ('node3', 0x34000000),
    ('payload1', 0x35000000),
    ('payload2', 0x36000000),
    ('payload3', 0x37000000),
    ('vtable', 0x38000000),
    ('frame', 0x39000000),
]
SYNTH_RANGES = [(base, PAGE_SIZE) for _, base in SYNTH_PAGES]


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def u32(uc, addr):
    return struct.unpack('<I', bytes(uc.mem_read(addr & MASK, 4)))[0]


def set32(uc, addr, value):
    uc.mem_write(addr & MASK, struct.pack('<I', value & MASK))


def _safe_u32(uc, addr):
    try:
        return u32(uc, addr)
    except Exception:
        return None


def _overlap(a, asize, b, bsize):
    return a < b + bsize and b < a + asize


def _fill_page(uc, base, size, value=GUARD):
    uc.mem_write(base, bytes((value & 0xFF,)) * size)


def _in_ranges(addr, size):
    for base, sz in SYNTH_RANGES:
        if _overlap(addr, size, base, sz):
            return True
    return False


def _snapshot_synth(uc):
    return {base: bytes(uc.mem_read(base, PAGE_SIZE)) for _, base in SYNTH_PAGES}


def RNative485E70Model(rd, obj, key):
    object_va = obj & MASK
    want = key & MASK
    head = rd((object_va + 8) & MASK) & MASK
    node = rd(head) & MASK
    if node == head:
        return (node & 0xFFFFFF00) & MASK
    while True:
        payload = rd((node + 8) & MASK) & MASK
        value = rd((payload + 4) & MASK) & MASK
        if value == want:
            return ((node & 0xFFFFFF00) | 1) & MASK
        node = rd(node) & MASK
        if node == head:
            return (node & 0xFFFFFF00) & MASK


def _python_negative_tests():
    out = {}

    class _Boom(Exception):
        pass

    reads = []

    def rd_boom(addr):
        reads.append(addr & MASK)
        raise _Boom('read')

    try:
        RNative485E70Model(rd_boom, OBJ, 0)
    except _Boom:
        out['read_error_propagates'] = True
    else:
        out['read_error_propagates'] = False
    out['read_error_at_first_read'] = reads == [(OBJ + 8) & MASK]

    reads = []
    mem = {
        (OBJ + 8) & MASK: HEAD,
        HEAD: HEAD,
    }

    def rd_empty(addr):
        reads.append(addr & MASK)
        return mem.get(addr & MASK, 0)

    result = RNative485E70Model(rd_empty, OBJ, 0x11223344)
    out['empty_returns_head_high'] = result == ((HEAD & 0xFFFFFF00) & MASK)
    out['empty_reads_no_payload'] = reads == [(OBJ + 8) & MASK, HEAD]

    reads = []
    mem = {
        (OBJ + 8) & MASK: HEAD,
        HEAD: N1,
        N1: N2,
        (N1 + 8) & MASK: P1,
        (P1 + 4) & MASK: 0xABCDEF01,
        N2: HEAD,
        (N2 + 8) & MASK: P2,
        (P2 + 4) & MASK: 0xABCDEF01,
    }

    def rd_dup(addr):
        reads.append(addr & MASK)
        return mem.get(addr & MASK, 0)

    result = RNative485E70Model(rd_dup, OBJ, 0xABCDEF01)
    out['duplicate_first_match'] = result == (((N1 & 0xFFFFFF00) | 1) & MASK)
    out['duplicate_early_exit'] = reads == [
        (OBJ + 8) & MASK,
        HEAD,
        (N1 + 8) & MASK,
        (P1 + 4) & MASK,
    ]

    reads = []
    mem = {
        (OBJ + 8) & MASK: 0,
        0: 0,
    }

    def rd_zero(addr):
        reads.append(addr & MASK)
        return mem.get(addr & MASK, 0)

    result = RNative485E70Model(rd_zero, OBJ, 0)
    out['no_null_fallback_zero_head'] = (result == 0 and reads == [(OBJ + 8) & MASK, 0])
    out['ok'] = all(v for k, v in out.items() if k != 'ok')
    return out


def _scenarios():
    other_a = 0x11111111
    other_b = 0x22222222
    other_c = 0x33333333
    return [
        {'id': 'empty', 'key': 0x11223344, 'nodes': []},
        {'id': 'first_hit', 'key': 0xA1B2C3D4, 'nodes': [
            {'node': N1, 'payload': P1, 'key': 0xA1B2C3D4},
            {'node': N2, 'payload': P2, 'key': other_a},
            {'node': N3, 'payload': P3, 'key': other_b},
        ]},
        {'id': 'mid_hit', 'key': 0xB2C3D4E5, 'nodes': [
            {'node': N1, 'payload': P1, 'key': other_a},
            {'node': N2, 'payload': P2, 'key': 0xB2C3D4E5},
            {'node': N3, 'payload': P3, 'key': other_b},
        ]},
        {'id': 'last_hit', 'key': 0xC3D4E5F6, 'nodes': [
            {'node': N1, 'payload': P1, 'key': other_a},
            {'node': N2, 'payload': P2, 'key': other_b},
            {'node': N3, 'payload': P3, 'key': 0xC3D4E5F6},
        ]},
        {'id': 'all_miss', 'key': 0xD4E5F607, 'nodes': [
            {'node': N1, 'payload': P1, 'key': other_a},
            {'node': N2, 'payload': P2, 'key': other_b},
            {'node': N3, 'payload': P3, 'key': other_c},
        ]},
        {'id': 'duplicate_first', 'key': 0xE5F60718, 'nodes': [
            {'node': N1, 'payload': P1, 'key': 0xE5F60718},
            {'node': N2, 'payload': P2, 'key': 0xE5F60718},
            {'node': N3, 'payload': P3, 'key': other_c},
        ]},
        {'id': 'key_zero_hit', 'key': 0x00000000, 'nodes': [
            {'node': N1, 'payload': P1, 'key': other_a},
            {'node': N2, 'payload': P2, 'key': 0x00000000},
            {'node': N3, 'payload': P3, 'key': other_b},
        ]},
        {'id': 'key_ffffffff_hit', 'key': 0xFFFFFFFF, 'nodes': [
            {'node': N1, 'payload': P1, 'key': 0x00000000},
            {'node': N2, 'payload': P2, 'key': 0xFFFFFFFF},
            {'node': N3, 'payload': P3, 'key': 0x7FFFFFFF},
        ]},
        {'id': 'key_80000000_hit', 'key': 0x80000000, 'nodes': [
            {'node': N1, 'payload': P1, 'key': 0x7FFFFFFF},
            {'node': N2, 'payload': P2, 'key': 0x80000000},
            {'node': N3, 'payload': P3, 'key': 0xFFFFFFFF},
        ]},
        {'id': 'key_zero_miss', 'key': 0x00000000, 'nodes': [
            {'node': N1, 'payload': P1, 'key': other_a},
            {'node': N2, 'payload': P2, 'key': other_b},
            {'node': N3, 'payload': P3, 'key': other_c},
        ]},
    ]


def _method_result(sc):
    key = sc['key'] & MASK
    for node in sc['nodes']:
        if (node['key'] & MASK) == key:
            return ((node['node'] & 0xFFFFFF00) | 1) & MASK
    return (HEAD & 0xFFFFFF00) & MASK


def _method_reads(sc):
    reads = [(OBJ + 8) & MASK, HEAD]
    key = sc['key'] & MASK
    for node in sc['nodes']:
        node_va = node['node'] & MASK
        payload_va = node['payload'] & MASK
        reads.append((node_va + 8) & MASK)
        reads.append((payload_va + 4) & MASK)
        if (node['key'] & MASK) == key:
            return reads
        reads.append(node_va)
    return reads


def _setup_case(uc, sc, mode):
    for _, base in SYNTH_PAGES:
        _fill_page(uc, base, PAGE_SIZE, GUARD)
    set32(uc, OBJ, VT)
    set32(uc, (OBJ + 8) & MASK, HEAD)
    set32(uc, (VT + VTARGET_OFF) & MASK, TARGET)
    set32(uc, FRAME, sc['key'] & MASK)
    nodes = sc['nodes']
    if not nodes:
        set32(uc, HEAD, HEAD)
        return
    set32(uc, HEAD, nodes[0]['node'] & MASK)
    for i, node in enumerate(nodes):
        node_va = node['node'] & MASK
        payload_va = node['payload'] & MASK
        next_va = (nodes[i + 1]['node'] & MASK) if i + 1 < len(nodes) else HEAD
        set32(uc, node_va, next_va)
        set32(uc, (node_va + 8) & MASK, payload_va)
        set32(uc, (payload_va + 4) & MASK, node['key'] & MASK)


def _run_case(uc, sc, mode, current):
    case_id = mode + '_' + sc['id']
    current.update(
        armed=False,
        mode=mode,
        case=case_id,
        reads=[],
        writes=[],
        subst_hits=0,
        ecx_before_subst=None,
        global_read_seen=False,
        global_read_value=None,
        method_entries=[],
    )
    _setup_case(uc, sc, mode)
    synth_before = _snapshot_synth(uc)
    global_before = bytes(uc.mem_read(GLOBAL, 4))
    global_value_before = int.from_bytes(global_before, 'little') & MASK
    uc.reg_write(UC_X86_REG_ESI, ESI_SENTINEL)
    uc.reg_write(UC_X86_REG_ECX, ECX_SENTINEL)
    current['armed'] = True
    try:
        if mode == 'direct':
            actual_eax = invoke_thiscall_args(
                uc,
                TARGET,
                OBJ,
                [sc['key'] & MASK],
                count=500000,
                timeout=2000000,
                esp0=SP0,
                sentinel=SENTINEL,
            ) & MASK
        else:
            actual_eax = invoke_cdecl(uc, WRAPPER, [FRAME], count=500000, timeout=2000000) & MASK
    finally:
        current['armed'] = False
    eip_after = uc.reg_read(UC_X86_REG_EIP) & MASK
    esp_after = uc.reg_read(UC_X86_REG_ESP) & MASK
    esi_after = uc.reg_read(UC_X86_REG_ESI) & MASK
    synth_after = _snapshot_synth(uc)
    global_after = bytes(uc.mem_read(GLOBAL, 4))
    stackarg_after = _safe_u32(uc, SP0 + 4)
    sentinel_word = _safe_u32(uc, SP0)
    method_reads = _method_reads(sc)
    method_result = _method_result(sc)
    if mode == 'direct':
        expected_reads = method_reads
        expected_eax = method_result
    else:
        expected_reads = [GLOBAL, FRAME, OBJ, (VT + VTARGET_OFF) & MASK] + method_reads
        expected_eax = method_result & 0xFF
    entries = current['method_entries']
    entry = entries[0] if len(entries) == 1 else None
    entry_esp = None if entry is None else entry['esp']
    entry_key = None if entry is None else entry['key']
    entry_ecx_before = None if entry is None else entry['ecx_before']
    entry_ecx_after = None if entry is None else entry['ecx_after']
    entry_stackarg = None if entry_esp is None else _safe_u32(uc, entry_esp + 4)
    checks = {}
    checks['method_entry_once'] = len(entries) == 1
    checks['method_entry_key'] = entry_key == (sc['key'] & MASK)
    checks['esi_preserved'] = esi_after == ESI_SENTINEL
    checks['returned_to_sentinel'] = eip_after == SENTINEL
    checks['sentinel_word_intact'] = sentinel_word == SENTINEL
    checks['no_forbidden_writes'] = not current['writes']
    checks['synthetic_memory_unchanged'] = synth_after == synth_before
    checks['read_order_exact'] = [r['addr'] for r in current['reads']] == expected_reads
    checks['read_sizes_4'] = all(r['size'] == 4 for r in current['reads'])
    checks['expected_result_uses_high_bits'] = method_result > 0xFF
    if mode == 'direct':
        checks['full_u32_result'] = actual_eax == method_result
        checks['direct_ecx_set'] = entry_ecx_after == OBJ
        checks['method_entry_esp_is_sp0'] = entry_esp == SP0
        checks['ret4_esp'] = (entry_esp is not None) and (esp_after == entry_esp + 8)
        checks['stackarg_memory_intact'] = entry_stackarg == (sc['key'] & MASK)
        checks['direct_eax_expected'] = actual_eax == expected_eax
    else:
        checks['low_byte_result'] = actual_eax == (method_result & 0xFF)
        checks['only_low_byte_result'] = actual_eax <= 0xFF
        checks['global_read_observed'] = current['global_read_seen']
        checks['global_read_value_matches'] = current['global_read_value'] == global_value_before
        checks['substitution_once'] = current['subst_hits'] == 1
        checks['substitution_after_global_read'] = current['ecx_before_subst'] == global_value_before
        checks['method_entry_ecx_obj'] = entry_ecx_before == OBJ
        checks['wrapper_cdecl_esp'] = esp_after == SP0 + 4
        checks['wrapper_stackarg_retained'] = stackarg_after == FRAME
        checks['original_global_unchanged_in_case'] = global_after == global_before
        target_read = next(
            (r for r in current['reads'] if r['addr'] == ((VT + VTARGET_OFF) & MASK)),
            None,
        )
        checks['synthetic_vtable_target_is_method'] = bool(
            target_read and target_read['value'] == TARGET
        )
        checks['wrapper_eax_expected'] = actual_eax == expected_eax
    checks['ok'] = all(v for k, v in checks.items() if k != 'ok')
    row = {
        'case_id': case_id,
        'mode': mode,
        'scenario': sc['id'],
        'key': hex(sc['key'] & MASK),
        'expected_method_result': hex(method_result),
        'expected_eax': hex(expected_eax),
        'actual_eax': hex(actual_eax),
        'global_value_before': hex(global_value_before),
        'global_read_value': None if current['global_read_value'] is None else hex(current['global_read_value']),
        'substitution': None if mode == 'direct' else {
            'hook_va': hex(SUBST_VA),
            'hits': current['subst_hits'],
            'ecx_before_subst': None if current['ecx_before_subst'] is None else hex(current['ecx_before_subst']),
            'ecx_after_subst': hex(OBJ),
        },
        'method_entries': [
            {
                'eip': hex(e['eip']),
                'esp': hex(e['esp']),
                'ecx_before': hex(e['ecx_before']),
                'ecx_after': hex(e['ecx_after']),
                'key': None if e['key'] is None else hex(e['key']),
            }
            for e in entries
        ],
        'expected_reads': [hex(a) for a in expected_reads],
        'reads': [
            {'addr': hex(r['addr']), 'size': r['size'], 'value': hex(r['value'])}
            for r in current['reads']
        ],
        'writes': [
            {'addr': hex(w['addr']), 'size': w['size'], 'eip': hex(w['eip'])}
            for w in current['writes']
        ],
        'eip_after': hex(eip_after),
        'esp_after': hex(esp_after),
        'esi_after': hex(esi_after),
        'stackarg_after': None if stackarg_after is None else hex(stackarg_after),
        'sentinel_word_after': None if sentinel_word is None else hex(sentinel_word),
        'entry_stackarg': None if entry_stackarg is None else hex(entry_stackarg),
        'checks': checks,
        'ok': checks['ok'],
    }
    return row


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
    for name, va in (('target', TARGET), ('wrapper', WRAPPER), ('global', GLOBAL)):
        if not (pe.image_base <= va < pe.image_base + pe.size_image):
            raise RuntimeError('%s %#x is outside the original PE image' % (name, va))

    uc = map_pe(pe)
    state['uc'] = uc
    state['source_sha256'] = original_before

    for name, base in SYNTH_PAGES:
        if _overlap(base, PAGE_SIZE, pe.image_base, pe.size_image):
            raise RuntimeError('synthetic region %s %#x overlaps original PE' % (name, base))
        uc.mem_map(base, PAGE_SIZE, UC_PROT_ALL)

    pe_baseline = sha256_bytes(bytes(uc.mem_read(pe.image_base, pe.size_image)))
    global_before = bytes(uc.mem_read(GLOBAL, 4))

    current = {
        'armed': False,
        'mode': None,
        'case': None,
        'reads': [],
        'writes': [],
        'subst_hits': 0,
        'ecx_before_subst': None,
        'global_read_seen': False,
        'global_read_value': None,
        'method_entries': [],
    }

    def on_read(uc_, access, addr, size, _value, user):
        if not current['armed']:
            return
        if addr != GLOBAL and not _in_ranges(addr, size):
            return
        raw = bytes(uc_.mem_read(addr, size))
        value = int.from_bytes(raw, 'little')
        if addr == GLOBAL:
            current['global_read_seen'] = True
            current['global_read_value'] = value & MASK
        current['reads'].append({'addr': addr & MASK, 'size': size, 'value': value})

    def on_write(uc_, access, addr, size, value, user):
        if not current['armed']:
            return
        if STACK_LO <= addr and addr + size <= STACK_HI:
            return
        current['writes'].append({
            'addr': addr & MASK,
            'size': size,
            'eip': uc_.reg_read(UC_X86_REG_EIP) & MASK,
        })

    def on_method_entry(uc_, addr, size, user):
        if not current['armed']:
            return
        if addr != TARGET:
            return
        esp = uc_.reg_read(UC_X86_REG_ESP) & MASK
        ecx_before = uc_.reg_read(UC_X86_REG_ECX) & MASK
        key = _safe_u32(uc_, (esp + 4) & MASK)
        rec = {
            'eip': addr & MASK,
            'esp': esp,
            'ecx_before': ecx_before,
            'key': key,
            'ecx_after': None,
        }
        current['method_entries'].append(rec)
        if current['mode'] == 'direct':
            # The direct thiscall invoker sets ECX=OBJ before entry. This
            # equal-value write is not relied on to repair the method's
            # internal thiscall handling.
            uc_.reg_write(UC_X86_REG_ECX, OBJ)
        rec['ecx_after'] = uc_.reg_read(UC_X86_REG_ECX) & MASK

    def on_subst(uc_, addr, size, user):
        if not current['armed']:
            return
        if current['mode'] != 'wrapper':
            return
        if addr != SUBST_VA:
            return
        if current['subst_hits'] >= 1:
            raise RuntimeError('substitution hook entered more than once in %s' % current['case'])
        if not current['global_read_seen']:
            raise RuntimeError('real global read not observed before substitution')
        current['subst_hits'] += 1
        current['ecx_before_subst'] = uc_.reg_read(UC_X86_REG_ECX) & MASK
        uc_.reg_write(UC_X86_REG_ECX, OBJ)

    read_hook = uc.hook_add(UC_HOOK_MEM_READ, on_read)
    write_hook = uc.hook_add(UC_HOOK_MEM_WRITE, on_write)
    method_hook = uc.hook_add(UC_HOOK_CODE, on_method_entry, begin=TARGET, end=TARGET)
    subst_hook = uc.hook_add(UC_HOOK_CODE, on_subst, begin=SUBST_VA, end=SUBST_VA)

    rows = []
    scenarios = _scenarios()
    try:
        for sc in scenarios:
            for mode in ('direct', 'wrapper'):
                state['case'] = mode + '_' + sc['id']
                rows.append(_run_case(uc, sc, mode, current))
    finally:
        uc.hook_del(read_hook)
        uc.hook_del(write_hook)
        uc.hook_del(method_hook)
        uc.hook_del(subst_hook)

    pe_after = sha256_bytes(bytes(uc.mem_read(pe.image_base, pe.size_image)))
    global_after = bytes(uc.mem_read(GLOBAL, 4))
    original_after = sha256_file(EXE)
    py = _python_negative_tests()
    expected_ids = [mode + '_' + sc['id'] for sc in scenarios for mode in ('direct', 'wrapper')]
    observed_ids = [r['case_id'] for r in rows]
    cases_ok = all(r['ok'] for r in rows)
    address_shape = {
        'object': hex(OBJ),
        'head': hex(HEAD),
        'nodes': [hex(N1), hex(N2), hex(N3)],
        'payloads': [hex(P1), hex(P2), hex(P3)],
        'head_low_byte_nonzero': (HEAD & 0xFF) != 0,
        'node_low_bytes_nonzero': all((n & 0xFF) != 0 for n in (N1, N2, N3)),
        'head_upper_differs_from_nodes': len({HEAD >> 8, N1 >> 8, N2 >> 8, N3 >> 8}) == 4,
    }
    summary = {
        'schema': SCHEMA,
        'issue': 'ISSUE-20261011-02',
        'target_va': hex(TARGET),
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
        'address_shape': address_shape,
        'chain_lookup_observation': {
            'source': 'provided D52 read-only chain lookup numeric observation',
            'global_va': hex(GLOBAL),
            'object_va': hex(0x19FD7C),
            'vtable_va': hex(0x518850),
            'slot_offset': hex(VTARGET_OFF),
            'target_va': hex(TARGET),
            'lookup_is_not_execution': True,
            'note': 'the chain lookup is a target-address clue only; this module proves guest execution of the numeric target',
        },
        'substitution_scope': {
            'controlled_cpu_hook': True,
            'hook_va': hex(SUBST_VA),
            'sets_ecx_to': hex(OBJ),
            'original_global_read_observed': True,
            'original_global_patched': False,
            'synthetic_object_vtable_target': hex(TARGET),
            'synthetic_vtable_target_is_original_method': True,
            'result_stub_used': False,
            'complete_wrapper_plus_real_method': True,
            'direct_real_method_cases': True,
        },
        'cache_policy': {
            'code_modified': False,
            'same_uc_reused': True,
            'cache_flush_needed': False,
            'ctl_remove_cache_used': False,
            'note': 'synthetic object/list/head/payload/frame are data only; original method code is unchanged; no result stub is written',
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
                {'name': name, 'addr': hex(base), 'size': hex(PAGE_SIZE)}
                for name, base in SYNTH_PAGES
            ],
            'target_method': hex(TARGET),
            'wrapper': hex(WRAPPER),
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
            'the TJS module and fixture were prepared but not run here; TJS/native GUI runtime remains pending',
            'the whole real object initialization behind global 0x530C98 is unproved; only the wrapper read and the controlled ECX substitution are exercised',
            'callback/read exceptions are verified in the host model only; guest-side exception propagation is not exercised',
            'the D52 chain lookup is a provided lookup observation, not a callee execution trace',
            'all objects/lists/head/payload/frame are synthetic guest memory, not original game objects',
            'no full scene, frame, route, audio or original four-version fidelity comparison is claimed',
        ],
    }
    (stage / 'list-query-results.json').write_text(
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
    (stage / 'list-query-summary.json').write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8'
    )
    return summary


def failure_receipt(stage, exc, state):
    uc = state.get('uc')
    eip = None
    if uc is not None:
        try:
            eip = uc.reg_read(UC_X86_REG_EIP) & MASK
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
        description='real native 0x485E70 list-query Unicorn verifier (read-only original PE, guest only)'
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
