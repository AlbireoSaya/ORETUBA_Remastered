#!/usr/bin/env python3
# -*- coding: utf-8 -*-
'''r_audio_d109_native.py - read-only Unicorn guest verifier for audio wrapper 4264A0.

The original PE is read from its fixed path and hash. It is mapped and executed
only as a Unicorn x86 guest. The original global at 0x531098 is read by the real
wrapper, then ECX is substituted at 0x4264B4 with a synthetic manager outside
the PE. No PE bytes are patched. Only 0x4896F0, 0x4A3C60 and synthetic vtable
targets 0x3C/0x40 are stubbed. Real stop 0x4649A0 is never stubbed.
'''
from pathlib import Path
import argparse
import hashlib
import json
import os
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
SCRIPT_DIR = Path(__file__).resolve().parent
W = SCRIPT_DIR.parent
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
    UC_X86_REG_EAX,
    UC_X86_REG_ECX,
    UC_X86_REG_EIP,
    UC_X86_REG_ESP,
)

SCHEMA = 'r_audio_d109_native/1'
SAMPLES_SCHEMA = 'r_audio_d109_source_audio_samples/1'
ISSUE = 'ISSUE-20261011-02'
EXE = ROOT / '备份' / '我们没有翅膀R-安装介质' / 'SET_UP' / 'ORETUBAR.EXE'
EXE_SHA256 = 'b26795b15a5b8a1f58102d30dcd60ae2b04cd19a6a936cd7024f55993a8ebf33'

WRAPPER = 0x4264A0
SUBST_VA = 0x4264B4
GLOBAL = 0x531098
METHOD = 0x464860
STOP = 0x4649A0
LOAD_EMBED = 0x4896F0
LOAD_ALT = 0x4A3C60
VT_SETVOL_OFF = 0x3C
VT_START_OFF = 0x40

SP0 = 0x2008000
SENTINEL = 0x200F000
STACK_LO = 0x2000000
STACK_HI = 0x2010000

SBASE = 0x31000000
SSIZE = 0x40000
MGR = SBASE + 0x1000
TABLE = SBASE + 0x2000
CELL = SBASE + 0x3000
VT = SBASE + 0x4000
STUB_SETVOL = SBASE + 0x6000
STUB_START = SBASE + 0x6100
STUB_LOAD = SBASE + 0x6200
STUB_ALT = SBASE + 0x6300
FRAME = SBASE + 0x7000
NAME = SBASE + 0x8000

GUARD = 0xA5
ECX_SENTINEL = 0xDEADBEEF
CELL134_SENTINEL = 0x13572468
CELL138_SENTINEL = 0x24681357
CELL_DC_SENTINEL = 0x11111111
STOP_SENTINEL = 0x14014014
START_ARG = 0x0BADF00D
NAME_TEXT = b'audio_probe'
CHANNEL_COUNT = 2

INSN_COUNT = 400000
TIMEOUT_US = 2000000


CASES = [
    {'id': 'W0_type2_normal', 'mode': 'wrapper', 'channel': 0, 'name_null': False, 'type': 2, 'default': 100, 'over2': 300, 'over4': -1, 'f4': 0x180, 'f8': 0x100, 'load_result': 0, 'alt_result': 0, 'arg4': 0},
    {'id': 'W1_type4_already', 'mode': 'wrapper', 'channel': 1, 'name_null': False, 'type': 4, 'default': 100, 'over2': -1, 'over4': 200, 'f4': 0x200, 'f8': 0x80, 'load_result': 1, 'alt_result': 0, 'arg4': 0},
    {'id': 'W2_channel_neg', 'mode': 'wrapper', 'channel': -1, 'name_null': False, 'type': 0, 'default': 100, 'over2': -1, 'over4': -1, 'f4': 0x180, 'f8': 0x100, 'load_result': 0, 'alt_result': 0, 'arg4': 0},
    {'id': 'W3_channel_2', 'mode': 'wrapper', 'channel': 2, 'name_null': False, 'type': 0, 'default': 100, 'over2': -1, 'over4': -1, 'f4': 0x180, 'f8': 0x100, 'load_result': 0, 'alt_result': 0, 'arg4': 0},
    {'id': 'W4_name_null', 'mode': 'wrapper', 'channel': 0, 'name_null': True, 'type': 0, 'default': 100, 'over2': -1, 'over4': -1, 'f4': 0x180, 'f8': 0x100, 'load_result': 0, 'alt_result': 0, 'arg4': 0},
    {'id': 'D1_type2_override', 'mode': 'direct', 'channel': 0, 'name_null': False, 'type': 2, 'default': 100, 'over2': 300, 'over4': -1, 'f4': 0x180, 'f8': 0x100, 'load_result': 0, 'alt_result': 0, 'arg4': 0},
    {'id': 'D2_type4_double', 'mode': 'direct', 'channel': 0, 'name_null': False, 'type': 4, 'default': 100, 'over2': -1, 'over4': 200, 'f4': 0x200, 'f8': 0x80, 'load_result': 0, 'alt_result': 0, 'arg4': 0},
    {'id': 'D3_default_neg', 'mode': 'direct', 'channel': 0, 'name_null': False, 'type': 0, 'default': -5, 'over2': -1, 'over4': -1, 'f4': 0x180, 'f8': 0x100, 'load_result': 0, 'alt_result': 0, 'arg4': 0},
    {'id': 'D4_default_over', 'mode': 'direct', 'channel': 0, 'name_null': False, 'type': 0, 'default': 300, 'over2': -1, 'over4': -1, 'f4': 0x180, 'f8': 0x100, 'load_result': 0, 'alt_result': 0, 'arg4': 0},
    {'id': 'D5_override_neg', 'mode': 'direct', 'channel': 0, 'name_null': False, 'type': 2, 'default': 150, 'over2': -1, 'over4': -1, 'f4': 0x180, 'f8': 0x100, 'load_result': 0, 'alt_result': 0, 'arg4': 0},
    {'id': 'D6_alt_positive', 'mode': 'direct', 'channel': 0, 'name_null': False, 'type': 0, 'default': 128, 'over2': -1, 'over4': -1, 'f4': 0x180, 'f8': 0x100, 'load_result': 0, 'alt_result': 1, 'arg4': 1},
]


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def s32(v):
    v = int(v) & 0xFFFFFFFF
    return v - 0x100000000 if v & 0x80000000 else v


def imul_sar(a, b, shift):
    prod = (s32(a) * s32(b)) & 0xFFFFFFFF
    return s32(prod) >> shift


def clamp_volume(v):
    v = s32(v)
    if v < 0:
        return 0
    if v > 256:
        return 256
    return v


def compute_volume(type_, default, over2, over4, f4, f8):
    t = int(type_) & 0xFF
    d = s32(default)
    o2 = s32(over2)
    o4 = s32(over4)
    if t == 2 and o2 >= 0:
        chosen = o2
    elif t == 4 and o4 >= 0:
        chosen = o4
    else:
        chosen = d
    clamped = clamp_volume(chosen)
    eff = imul_sar(f4, clamped, 8)
    if t == 4:
        eff = imul_sar(f8, eff, 8)
    return chosen, clamped, eff


def _overlap(a, asize, b, bsize):
    return a < b + bsize and b < a + asize


def _fill(uc, addr, size, value=GUARD):
    uc.mem_write(addr, bytes((value & 0xFF,)) * size)


def _u32(uc, addr):
    return struct.unpack('<I', bytes(uc.mem_read(addr, 4)))[0]


def _u8(uc, addr):
    return bytes(uc.mem_read(addr, 1))[0]


def _write_u32(uc, addr, value):
    uc.mem_write(addr, struct.pack('<I', value & 0xFFFFFFFF))


def _write_u8(uc, addr, value):
    uc.mem_write(addr, bytes((value & 0xFF,)))


def _region_is_guard(uc, addr, size):
    return bytes(uc.mem_read(addr, size)) == bytes((GUARD,)) * size


def _stub_bytes(result, ret_bytes):
    return (
        bytes((0xB8,))
        + struct.pack('<I', result & 0xFFFFFFFF)
        + bytes((0xC2, ret_bytes & 0xFF, (ret_bytes >> 8) & 0xFF))
        + bytes((0x90,)) * 8
    )


def _write_stub(uc, addr, result, ret_bytes):
    data = _stub_bytes(result, ret_bytes)
    uc.mem_write(addr, data)
    uc.ctl_remove_cache(addr, addr + len(data))


def _build_expected(case):
    channel = int(case['channel'])
    nameptr = 0 if case.get('name_null') else NAME
    arg4 = int(case.get('arg4', 0))
    channel_u = channel & 0xFFFFFFFF
    type_byte = int(case['type']) & 0xFF
    cell140_seed = (STOP_SENTINEL & 0xFF00FFFF) | (type_byte << 16)
    cell140_stopped = cell140_seed & 0xFFFFFF00
    out = {
        'method_args': [channel_u, nameptr, 0, arg4],
        'method_eax': None,
        'eax': None,
        'stop': False,
        'setvol_arg': None,
        'load_kind': None,
        'load_name': nameptr,
        'load_arg2': 0,
        'start': False,
        'start_arg': None,
        'events': [],
        'cell0': 0,
        'cell134': CELL134_SENTINEL,
        'cell138': CELL138_SENTINEL,
        'cell140': cell140_seed,
        'object_ecx': None,
        'volume': None,
    }
    valid = 0 <= channel < CHANNEL_COUNT and nameptr != 0
    if case['mode'] == 'wrapper':
        out['object_ecx'] = CELL + 0xE0
        if not valid:
            out.update(method_eax=1, eax=1)
            return out
        chosen, clamped, eff = compute_volume(case['type'], case['default'], case['over2'], case['over4'], case['f4'], case['f8'])
        out['volume'] = {'chosen': chosen, 'clamped': clamped, 'effective': eff}
        if int(case['load_result']) > 0:
            out.update(
                method_eax=2,
                eax=2,
                stop=True,
                setvol_arg=eff,
                load_kind='embed',
                start=False,
                events=['stop', 'setvol', 'load'],
                cell0=0,
                cell134=100,
                cell138=clamped,
                cell140=cell140_stopped,
            )
        else:
            out.update(
                method_eax=0,
                eax=0,
                stop=True,
                setvol_arg=eff,
                load_kind='embed',
                start=True,
                start_arg=START_ARG,
                events=['stop', 'setvol', 'load', 'start'],
                cell0=CELL + 0xE0,
                cell134=100,
                cell138=clamped,
                cell140=cell140_stopped,
            )
        return out

    if not valid:
        raise RuntimeError('direct method case must use a valid channel and name: %s' % case['id'])
    chosen, clamped, eff = compute_volume(case['type'], case['default'], case['over2'], case['over4'], case['f4'], case['f8'])
    out['volume'] = {'chosen': chosen, 'clamped': clamped, 'effective': eff}
    if arg4 == 1:
        if int(case.get('alt_result', 0)) <= 0:
            raise RuntimeError('alternate <=0 branch is explicitly not tested: %s' % case['id'])
        out.update(
            object_ecx=CELL + 4,
            method_eax=2,
            eax=2,
            stop=True,
            setvol_arg=eff,
            load_kind='alt',
            start=False,
            events=['stop', 'setvol', 'load'],
            cell0=0,
            cell134=100,
            cell138=clamped,
            cell140=cell140_stopped,
        )
    else:
        out['object_ecx'] = CELL + 0xE0
        if int(case['load_result']) > 0:
            out.update(
                method_eax=2,
                eax=2,
                stop=True,
                setvol_arg=eff,
                load_kind='embed',
                start=False,
                events=['stop', 'setvol', 'load'],
                cell0=0,
                cell134=100,
                cell138=clamped,
                cell140=cell140_stopped,
            )
        else:
            out.update(
                method_eax=0,
                eax=0,
                stop=True,
                setvol_arg=eff,
                load_kind='embed',
                start=True,
                start_arg=START_ARG,
                events=['stop', 'setvol', 'load', 'start'],
                cell0=CELL + 0xE0,
                cell134=100,
                cell138=clamped,
                cell140=cell140_stopped,
            )
    return out


def _prepare_case(uc, case):
    _fill(uc, MGR, 0x300, GUARD)
    _fill(uc, TABLE, 0x100, GUARD)
    _fill(uc, CELL - 0x40, 0x340, GUARD)
    _fill(uc, VT - 0x40, 0x200, GUARD)
    _fill(uc, FRAME, 0x100, GUARD)
    _fill(uc, NAME, 0x100, 0)
    uc.mem_write(NAME, NAME_TEXT)
    uc.mem_write(NAME + len(NAME_TEXT), bytes((0,)))

    _write_u32(uc, MGR + 0x1F4, CHANNEL_COUNT)
    _write_u32(uc, MGR + 0x1F8, TABLE)
    _write_u32(uc, MGR + 0x1FC, case['default'])
    _write_u32(uc, MGR + 0x200, case['over2'])
    _write_u32(uc, MGR + 0x204, case['over4'])
    _write_u32(uc, MGR + 0x210, 0)
    _write_u32(uc, MGR + 4, case['f4'])
    _write_u32(uc, MGR + 8, case['f8'])

    _write_u32(uc, TABLE, CELL)
    _write_u32(uc, TABLE + 4, CELL)

    _write_u32(uc, CELL, 0)
    _write_u32(uc, CELL + 4, VT)
    _write_u32(uc, CELL + 0xDC, CELL_DC_SENTINEL)
    _write_u32(uc, CELL + 0xE0, VT)
    _write_u32(uc, CELL + 0x134, CELL134_SENTINEL)
    _write_u32(uc, CELL + 0x138, CELL138_SENTINEL)
    _write_u32(uc, CELL + 0x13C, START_ARG)
    _write_u32(uc, CELL + 0x140, STOP_SENTINEL)
    _write_u8(uc, CELL + 0x142, case['type'])
    _write_u32(uc, CELL + 0x144, 0)

    _write_u32(uc, VT + VT_SETVOL_OFF, STUB_SETVOL)
    _write_u32(uc, VT + VT_START_OFF, STUB_START)

    _write_stub(uc, STUB_SETVOL, 0, 4)
    _write_stub(uc, STUB_START, 0, 4)
    _write_stub(uc, STUB_LOAD, int(case['load_result']), 8)
    _write_stub(uc, STUB_ALT, int(case.get('alt_result', 0)), 8)

    nameptr = 0 if case.get('name_null') else NAME
    _write_u32(uc, FRAME, int(case['channel']) & 0xFFFFFFFF)
    _write_u32(uc, FRAME + 4, nameptr)


def _run_case(uc, case, current):
    exp = case['expected']
    current.update(
        armed=False,
        case=case['id'],
        mode=case['mode'],
        expected=exp,
        events=[],
        subst_hits=0,
        ecx_before_subst=None,
        ecx_after_subst=None,
        global_read_seen=False,
        global_read_value=None,
        method_entries=[],
        stop_entries=[],
        setvol_calls=[],
        load_calls=[],
        start_calls=[],
        load_redirects=0,
        writes=[],
        pe_writes=[],
        manager_writes=[],
        cell_writes=[],
    )
    _prepare_case(uc, case)
    current['manager_snapshot'] = bytes(uc.mem_read(MGR, 0x300))
    current['table_snapshot'] = bytes(uc.mem_read(TABLE, 0x100))
    current['vt_snapshot'] = bytes(uc.mem_read(VT - 0x40, 0x200))
    current['frame_snapshot'] = bytes(uc.mem_read(FRAME, 0x100))
    current['name_snapshot'] = bytes(uc.mem_read(NAME, 0x100))
    current['global_bytes_before'] = bytes(uc.mem_read(GLOBAL, 4))
    current['global_value_before'] = _u32(uc, GLOBAL)
    current['cell_lo_snapshot'] = bytes(uc.mem_read(CELL - 0x40, 0x40))
    current['cell_hi_snapshot'] = bytes(uc.mem_read(CELL + 0x150, 0x1B0))

    channel_u = int(case['channel']) & 0xFFFFFFFF
    nameptr = 0 if case.get('name_null') else NAME
    arg4 = int(case.get('arg4', 0))
    if case['mode'] == 'wrapper':
        uc.reg_write(UC_X86_REG_ECX, ECX_SENTINEL)
        invoke_args = [FRAME]
        expected_esp = SP0 + 4
    else:
        uc.reg_write(UC_X86_REG_ECX, MGR)
        invoke_args = [channel_u, nameptr, 0, arg4]
        expected_esp = SP0 + 4 + 16

    current['armed'] = True
    try:
        if case['mode'] == 'wrapper':
            actual = invoke_cdecl(uc, WRAPPER, invoke_args, count=INSN_COUNT, timeout=TIMEOUT_US)
        else:
            actual = invoke_thiscall_args(
                uc, METHOD, MGR, invoke_args,
                count=INSN_COUNT, timeout=TIMEOUT_US, esp0=SP0, sentinel=SENTINEL,
            )
    finally:
        current['armed'] = False
    if actual is None:
        raise RuntimeError('invoke_cdecl returned None for %s' % case['id'])
    actual_u = int(actual) & 0xFFFFFFFF
    actual_s = s32(actual_u)
    eip_after = uc.reg_read(UC_X86_REG_EIP)
    esp_after = uc.reg_read(UC_X86_REG_ESP)
    try:
        sentinel_word = _u32(uc, SP0)
    except Exception:
        sentinel_word = None
    stack_args = []
    try:
        count = 1 if case['mode'] == 'wrapper' else 4
        for i in range(count):
            stack_args.append(_u32(uc, SP0 + 4 + i * 4))
    except Exception:
        stack_args = []

    checks = _validate_case(uc, case, current, actual_s, eip_after, esp_after, sentinel_word, stack_args, expected_esp)
    return {
        'case_id': case['id'],
        'mode': case['mode'],
        'channel': int(case['channel']),
        'channel_hex': hex(channel_u),
        'nameptr': None if nameptr == 0 else hex(nameptr),
        'type': case['type'],
        'manager_volume_fields': {
            'default': case['default'],
            'over2': case['over2'],
            'over4': case['over4'],
            'factor4': case['f4'],
            'factor8': case['f8'],
        },
        'expected': {
            'method_eax': exp['method_eax'],
            'eax': exp['eax'],
            'stop': exp['stop'],
            'setvol_arg': exp['setvol_arg'],
            'load_kind': exp['load_kind'],
            'start': exp['start'],
            'events': exp['events'],
            'cell0': hex(exp['cell0']),
            'cell134': exp['cell134'],
            'cell138': exp['cell138'],
            'cell140': hex(exp['cell140']),
            'volume': exp['volume'],
        },
        'actual': {
            'eax_hex': hex(actual_u),
            'eax_signed': actual_s,
            'eip_after': hex(eip_after),
            'esp_after': hex(esp_after),
            'expected_esp': hex(expected_esp),
            'sentinel_word': None if sentinel_word is None else hex(sentinel_word),
            'stack_args': [hex(v) for v in stack_args],
            'events': list(current['events']),
            'substitution_hits': current['subst_hits'],
            'global_read_seen': current['global_read_seen'],
            'global_read_value': None if current['global_read_value'] is None else hex(current['global_read_value']),
            'global_value_before': hex(current['global_value_before']),
            'ecx_before_subst': None if current['ecx_before_subst'] is None else hex(current['ecx_before_subst']),
            'ecx_after_subst': None if current['ecx_after_subst'] is None else hex(current['ecx_after_subst']),
            'method_entries': _entries_hex(current['method_entries']),
            'stop_entries': _entries_hex(current['stop_entries']),
            'setvol_calls': _entries_hex(current['setvol_calls']),
            'load_calls': _entries_hex(current['load_calls']),
            'start_calls': _entries_hex(current['start_calls']),
            'cell0': hex(_u32(uc, CELL)),
            'cell134': _u32(uc, CELL + 0x134),
            'cell138': _u32(uc, CELL + 0x138),
            'cell140': hex(_u32(uc, CELL + 0x140)),
            'cell142': _u8(uc, CELL + 0x142),
            'cell_dc': hex(_u32(uc, CELL + 0xDC)),
            'cell_144': hex(_u32(uc, CELL + 0x144)),
            'pe_write_count': len(current['pe_writes']),
            'manager_write_count': len(current['manager_writes']),
            'cell_write_offsets': [hex(CELL - w['addr']) if w['addr'] < CELL else hex(w['addr'] - CELL) for w in current['cell_writes']],
        },
        'checks': checks,
        'ok': checks['ok'],
    }


def _entries_hex(entries):
    out = []
    for e in entries:
        row = {}
        for k, v in e.items():
            if k == 'args':
                row[k] = [hex(x) for x in v]
            elif isinstance(v, int):
                row[k] = hex(v)
            else:
                row[k] = v
        out.append(row)
    return out


def _validate_case(uc, case, current, actual_s, eip_after, esp_after, sentinel_word, stack_args, expected_esp):
    exp = case['expected']
    checks = {}
    if case['mode'] == 'wrapper':
        checks['substitution_once'] = current['subst_hits'] == 1
        checks['substitution_after_global_read'] = current['global_read_seen'] and current['ecx_before_subst'] == current['global_value_before']
        checks['substitution_sets_manager'] = current['ecx_after_subst'] == MGR
        checks['global_read_value_matches'] = current['global_read_value'] == current['global_value_before']
    else:
        checks['no_wrapper_substitution'] = current['subst_hits'] == 0

    checks['method_entry_once'] = len(current['method_entries']) == 1
    me = current['method_entries'][0] if current['method_entries'] else None
    checks['method_entry_ecx'] = bool(me) and me['ecx'] == MGR
    checks['method_entry_args'] = bool(me) and me['args'] == exp['method_args']

    checks['stop_count'] = len(current['stop_entries']) == (1 if exp['stop'] else 0)

    if exp['setvol_arg'] is None:
        checks['setvol_absent'] = len(current['setvol_calls']) == 0
    else:
        checks['setvol_once'] = len(current['setvol_calls']) == 1
        sc = current['setvol_calls'][0] if current['setvol_calls'] else None
        checks['setvol_arg'] = bool(sc) and sc['args'][0] == (exp['setvol_arg'] & 0xFFFFFFFF)
        checks['setvol_ecx'] = bool(sc) and sc['ecx'] == exp['object_ecx']

    if exp['load_kind'] is None:
        checks['load_absent'] = len(current['load_calls']) == 0
    else:
        checks['load_once'] = len(current['load_calls']) == 1
        lc = current['load_calls'][0] if current['load_calls'] else None
        checks['load_kind'] = bool(lc) and lc['kind'] == exp['load_kind']
        checks['load_ecx'] = bool(lc) and lc['ecx'] == exp['object_ecx']
        checks['load_nameptr'] = bool(lc) and lc['args'][0] == (exp['load_name'] & 0xFFFFFFFF)
        checks['load_arg2_zero'] = bool(lc) and lc['args'][1] == 0

    if not exp['start']:
        checks['start_absent'] = len(current['start_calls']) == 0
    else:
        checks['start_once'] = len(current['start_calls']) == 1
        st = current['start_calls'][0] if current['start_calls'] else None
        checks['start_arg'] = bool(st) and st['args'][0] == (START_ARG & 0xFFFFFFFF)
        checks['start_ecx'] = bool(st) and st['ecx'] == exp['object_ecx']

    checks['event_order'] = current['events'] == exp['events']
    checks['eax'] = actual_s == exp['eax']
    checks['return_to_sentinel'] = eip_after == SENTINEL
    checks['esp_cleanup'] = esp_after == expected_esp
    checks['sentinel_word_intact'] = sentinel_word == SENTINEL

    channel_u = int(case['channel']) & 0xFFFFFFFF
    nameptr = 0 if case.get('name_null') else NAME
    arg4 = int(case.get('arg4', 0))
    if case['mode'] == 'wrapper':
        checks['stack_args_intact'] = len(stack_args) == 1 and stack_args[0] == FRAME
    else:
        checks['stack_args_intact'] = (
            len(stack_args) == 4
            and stack_args[0] == channel_u
            and stack_args[1] == nameptr
            and stack_args[2] == 0
            and stack_args[3] == arg4
        )

    checks['cell0'] = _u32(uc, CELL) == exp['cell0']
    checks['cell134'] = _u32(uc, CELL + 0x134) == exp['cell134']
    checks['cell138'] = _u32(uc, CELL + 0x138) == exp['cell138']
    checks['cell140'] = _u32(uc, CELL + 0x140) == exp['cell140']
    checks['cell142'] = _u8(uc, CELL + 0x142) == (case['type'] & 0xFF)
    checks['cell_dc_unchanged'] = _u32(uc, CELL + 0xDC) == CELL_DC_SENTINEL
    checks['cell_144_unchanged'] = _u32(uc, CELL + 0x144) == 0

    checks['cell_lo_canary'] = _region_is_guard(uc, CELL - 0x40, 0x40)
    checks['cell_hi_canary'] = _region_is_guard(uc, CELL + 0x150, 0x1B0)
    checks['manager_unchanged'] = bytes(uc.mem_read(MGR, 0x300)) == current['manager_snapshot']
    checks['table_unchanged'] = bytes(uc.mem_read(TABLE, 0x100)) == current['table_snapshot']
    checks['vtable_unchanged'] = bytes(uc.mem_read(VT - 0x40, 0x200)) == current['vt_snapshot']
    checks['frame_unchanged'] = bytes(uc.mem_read(FRAME, 0x100)) == current['frame_snapshot']
    checks['name_unchanged'] = bytes(uc.mem_read(NAME, 0x100)) == current['name_snapshot']
    checks['global_unchanged_case'] = bytes(uc.mem_read(GLOBAL, 4)) == current['global_bytes_before']

    checks['no_forbidden_pe_writes'] = len(current['pe_writes']) == 0
    checks['no_manager_writes'] = len(current['manager_writes']) == 0
    allowed = {0, 0x134, 0x138, 0x140}
    bad = []
    for w in current['cell_writes']:
        if CELL <= w['addr'] < CELL + 0x150:
            off = w['addr'] - CELL
            if off not in allowed:
                bad.append(off)
    checks['no_unexpected_cell_writes'] = not bad
    checks['write_count_bounded'] = len(current['writes']) < 4096

    checks['ok'] = all(bool(v) for k, v in checks.items() if k != 'ok')
    return checks


def _python_self_tests():
    checks = {}
    checks['s32_ffffffff'] = s32(0xFFFFFFFF) == -1
    checks['clamp_neg'] = clamp_volume(-1) == 0
    checks['clamp_high'] = clamp_volume(300) == 256
    checks['type2_override'] = compute_volume(2, 100, 300, -1, 0x180, 0x100) == (300, 256, 384)
    checks['type4_double'] = compute_volume(4, 100, -1, 200, 0x200, 0x80) == (200, 200, 200)
    checks['default_neg'] = compute_volume(0, -5, -1, -1, 0x180, 0x100) == (-5, 0, 0)
    checks['override_neg_fallback'] = compute_volume(2, 150, -1, -1, 0x180, 0x100) == (150, 150, 225)
    checks['ok'] = all(bool(v) for k, v in checks.items() if k != 'ok')
    return checks


def _short(v, limit=240):
    if isinstance(v, (dict, list)):
        s = json.dumps(v, ensure_ascii=False, separators=(',', ':'))
    elif isinstance(v, bytes):
        s = v.hex()
    else:
        s = str(v)
    return s[:limit]


def _parse_int(v):
    if isinstance(v, bool):
        return None
    if isinstance(v, int):
        return v
    if isinstance(v, float) and v.is_integer():
        return int(v)
    if isinstance(v, str):
        s = v.strip()
        try:
            return int(s, 0)
        except Exception:
            pass
        low = s.lower()
        pos = low.find('0x')
        if pos >= 0:
            chars = '0123456789abcdef'
            i = pos + 2
            j = i
            while j < len(low) and low[j] in chars:
                j += 1
            if j > i:
                try:
                    return int(low[i:j], 16)
                except Exception:
                    pass
        try:
            return int(s, 16)
        except Exception:
            return None
    return None


def _get_any(obj, names):
    wanted = set(n.lower() for n in names)
    if isinstance(obj, dict):
        for k, v in obj.items():
            if str(k).lower() in wanted:
                return v
        for v in obj.values():
            r = _get_any(v, names)
            if r is not None:
                return r
    elif isinstance(obj, list):
        for v in obj:
            r = _get_any(v, names)
            if r is not None:
                return r
    return None


def _get_str(obj, names):
    v = _get_any(obj, names)
    if isinstance(v, str) and v:
        return v
    return None


def _get_arg(obj, index):
    for name in ('arg%d' % index, 'arg_%d' % index, 'a%d' % index, 'param%d' % index):
        v = _get_any(obj, [name])
        if v is not None:
            return v
    for name in ('args', 'arguments', 'params', 'parameters', 'frame', 'frame_args', 'snapshot', 'stack_args'):
        v = _get_any(obj, [name])
        if isinstance(v, list) and len(v) > index:
            return v[index]
        if isinstance(v, dict):
            for k in ('arg%d' % index, str(index), 'a%d' % index):
                if k in v:
                    return v[k]
    return None


def _extract_tid(obj):
    return _get_any(obj, ['tid', 'thread_id', 'thread', 'same_tid', 'os_tid', 'dwthreadid', 'dw_thread_id'])


def _extract_run(obj):
    return _get_any(obj, ['run', 'run_id', 'runid', 'evidence', 'trace', 'source_run', 'trace_id'])


def _extract_source(obj):
    return _get_any(obj, ['source', 'source_file', 'provenance', 'owner', 'origin'])


def _extract_eax(obj):
    return _get_any(obj, ['eax', 'return_value', 'retval', 'ret', 'result', 'actual_eax'])


def _matches_handler(obj):
    targets = {0x264A0, 0x4264A0}
    tokens = ('rva', 'handler', 'target', 'call', 'eip', 'addr', 'address', 'offset')
    def rec(v):
        if isinstance(v, dict):
            for k, val in v.items():
                kl = str(k).lower()
                if kl in ('va', 'vaddr', 'virtual_address') or any(t in kl for t in tokens):
                    iv = _parse_int(val)
                    if iv in targets:
                        return True
                if rec(val):
                    return True
        elif isinstance(v, list):
            for x in v:
                if rec(x):
                    return True
        return False
    return rec(obj)


def _resource_basename(res):
    v = _get_any(res, ['basename', 'name', 'filename', 'file_name', 'resource', 'resource_name', 'path', 'archive_path', 'ogg', 'audio'])
    if isinstance(v, str) and v:
        s = v.replace(chr(92), '/')
        return s.rstrip('/').split('/')[-1]
    return None


def _resource_entry(res):
    return {
        'top_level_keys': list(res.keys()) if isinstance(res, dict) else [],
        'basename': _resource_basename(res),
        'tid': _short(_extract_tid(res)),
        'source': _short(_extract_source(res)),
        'run': _short(_extract_run(res)),
        'coverage': _short(_get_any(res, ['coverage', 'coverage_id', 'span', 'span_id'])),
    }


def _read_jsonl(path, max_lines=200000):
    rows = []
    errors = []
    total = 0
    if path is None:
        return rows, errors, total
    with open(path, 'r', encoding='utf-8', errors='replace') as f:
        for line in f:
            total += 1
            if total > max_lines:
                break
            s = line.strip()
            if not s:
                continue
            try:
                obj = json.loads(s)
            except Exception as exc:
                if len(errors) < 8:
                    errors.append({'line': total, 'error': '%s: %s' % (type(exc).__name__, exc)})
                continue
            rows.append((s, obj))
    return rows, errors, total


def _find_file(name, roots):
    seen = 0
    visited = set()
    for root in roots:
        if not root.is_dir():
            continue
        key = str(root.resolve(strict=False))
        if key in visited:
            continue
        visited.add(key)
        for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
            dirnames[:] = [d for d in dirnames if not d.startswith('.') and d not in ('__pycache__', 'node_modules')]
            if name in filenames:
                return Path(dirpath) / name
            seen += len(filenames)
            if seen > 200000:
                break
    return None


def _resolve_input(literal, roots, default_name):
    if literal:
        p = Path(literal)
        if not p.is_absolute():
            p = ROOT / p
        p = p.resolve(strict=False)
        return p if p.is_file() else None
    return _find_file(default_name, roots)


def _scan_source_audio(stage, samples_name, native_explicit, resource_explicit):
    roots = [W, ROOT / '临时', ROOT / '子代理工作区']
    native_path = _resolve_input(native_explicit, roots, 'native_calls.jsonl')
    resource_path = _resolve_input(resource_explicit, roots, 'resource_native_spans.jsonl')
    result = {
        'schema': SAMPLES_SCHEMA,
        'issue': ISSUE,
        'available': bool(native_path is not None and resource_path is not None),
        'native_calls_file': None if native_path is None else str(native_path),
        'resource_spans_file': None if resource_path is None else str(resource_path),
        'native_calls_sha256': None if native_path is None else sha256_file(native_path),
        'resource_spans_sha256': None if resource_path is None else sha256_file(resource_path),
        'search_roots': [str(p) for p in roots],
        'sample_limit': 4,
        'samples': [],
        'summary': {},
        'schema_observation': {},
        'unknown': [
            'resource association is same_tid only; no direct ogg open result is interpreted as no resource or as played',
            'native_calls.jsonl and resource_native_spans.jsonl schemas are treated generically; top-level keys are preserved for root review',
            'D67/D100 input SHA and run reconciliation were already checked by root and are not repeated here',
        ],
    }
    try:
        native_rows, native_errors, native_total = _read_jsonl(native_path)
        resource_rows, resource_errors, resource_total = _read_jsonl(resource_path)
        native_matches = [(line, obj) for line, obj in native_rows if _matches_handler(obj)]
        resources_by_tid = {}
        for line, obj in resource_rows:
            tid = _extract_tid(obj)
            if tid is None:
                continue
            resources_by_tid.setdefault(str(tid), []).append(obj)
        samples = []
        for line, obj in native_matches[:4]:
            tid = _extract_tid(obj)
            matches = resources_by_tid.get(str(tid), []) if tid is not None else []
            resource_entries = [_resource_entry(r) for r in matches[:4]]
            first_basename = None
            for e in resource_entries:
                if e.get('basename'):
                    first_basename = e['basename']
                    break
            arg0_raw = _get_arg(obj, 0)
            arg1_raw = _get_arg(obj, 1)
            arg0_i = _parse_int(arg0_raw)
            arg1_i = _parse_int(arg1_raw) if not isinstance(arg1_raw, str) else None
            name_decoded = _get_str(obj, ['name', 'arg1_str', 'string', 'name_str', 'decoded_name', 'resource_name'])
            if name_decoded is not None:
                decodable = True
            elif arg1_i == 0 or arg1_raw == 0:
                decodable = False
            else:
                decodable = None
            eax_raw = _extract_eax(obj)
            eax_i = _parse_int(eax_raw)
            derived = {
                'handler_match_0x264a0_or_0x4264a0': True,
                'tid': None if tid is None else _short(tid),
                'channel_arg0': None if arg0_i is None else s32(arg0_i),
                'channel_arg0_hex': None if arg0_i is None else hex(arg0_i & 0xFFFFFFFF),
                'nameptr_arg1': None if arg1_i is None else hex(arg1_i & 0xFFFFFFFF),
                'nameptr_decodable': decodable,
                'nameptr_decoded': name_decoded,
                'actual_eax': None if eax_i is None else s32(eax_i),
                'actual_eax_hex': None if eax_i is None else hex(eax_i & 0xFFFFFFFF),
                'source': _short(_extract_source(obj)),
                'run_evidence': _short(_extract_run(obj)),
                'coverage': _short(_get_any(obj, ['coverage', 'coverage_id', 'span', 'span_id'])),
                'resource_matches_same_tid': resource_entries,
                'resource_basename': first_basename,
            }
            samples.append({
                'line_number_in_file': None,
                'line_sha256': sha256_bytes(line.encode('utf-8')),
                'top_level_keys': list(obj.keys()) if isinstance(obj, dict) else [],
                'raw_line_local_only': line,
                'derived': derived,
            })
        native_keys = []
        for _, obj in native_rows[:3]:
            if isinstance(obj, dict):
                for k in obj.keys():
                    if k not in native_keys:
                        native_keys.append(k)
        resource_keys = []
        for _, obj in resource_rows[:3]:
            if isinstance(obj, dict):
                for k in obj.keys():
                    if k not in resource_keys:
                        resource_keys.append(k)
        channels = []
        eax_values = []
        basenames = []
        sources = []
        runs = []
        tids = []
        dec_true = 0
        dec_false = 0
        dec_unknown = 0
        same_tid_count = 0
        for s in samples:
            d = s['derived']
            if d['channel_arg0'] is not None and d['channel_arg0'] not in channels:
                channels.append(d['channel_arg0'])
            if d['actual_eax_hex'] is not None and d['actual_eax_hex'] not in eax_values:
                eax_values.append(d['actual_eax_hex'])
            if d['resource_basename'] and d['resource_basename'] not in basenames:
                basenames.append(d['resource_basename'])
            if d['source'] and d['source'] not in sources:
                sources.append(d['source'])
            if d['run_evidence'] and d['run_evidence'] not in runs:
                runs.append(d['run_evidence'])
            if d['tid'] is not None and d['tid'] not in tids:
                tids.append(d['tid'])
            if d['nameptr_decodable'] is True:
                dec_true += 1
            elif d['nameptr_decodable'] is False:
                dec_false += 1
            else:
                dec_unknown += 1
            same_tid_count += len(d['resource_matches_same_tid'])
        result.update({
            'native_calls_lines_total': native_total,
            'resource_spans_lines_total': resource_total,
            'handler_matches': len(native_matches),
            'samples_emitted': len(samples),
            'parse_errors': native_errors + resource_errors,
            'samples': samples,
            'schema_observation': {
                'native_calls_top_level_keys': native_keys,
                'resource_spans_top_level_keys': resource_keys,
            },
            'summary': {
                'handler_matches': len(native_matches),
                'samples_emitted': len(samples),
                'same_tid_resource_matches': same_tid_count,
                'tids': tids,
                'channels': channels,
                'eax_values': eax_values,
                'resource_basenames': basenames,
                'source_owners': sources,
                'run_evidence': runs,
                'nameptr_decodable_true': dec_true,
                'nameptr_decodable_false': dec_false,
                'nameptr_decodable_unknown': dec_unknown,
                'direct_ogg_open_failure_interpreted_as_no_resource_or_played': False,
            },
        })
    except BaseException as exc:
        result['error'] = '%s: %s' % (type(exc).__name__, exc)
        result['traceback_tail'] = traceback.format_exc()[-3000:]
    (stage / samples_name).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    return {
        'available': result.get('available'),
        'samples_file': str(stage / samples_name),
        'native_calls_file': result.get('native_calls_file'),
        'resource_spans_file': result.get('resource_spans_file'),
        'handler_matches': result.get('summary', {}).get('handler_matches'),
        'samples_emitted': result.get('summary', {}).get('samples_emitted'),
        'error': result.get('error'),
    }


def run(stage, state, args, summary_name, samples_name):
    if not EXE.is_file():
        raise RuntimeError('missing readonly original: %s' % EXE)
    original_before = sha256_file(EXE)
    if original_before != EXE_SHA256:
        raise RuntimeError('original file sha256 mismatch before run: %s' % original_before)
    state['source_sha256'] = original_before

    pe = PE(str(EXE))
    pe_data_before = sha256_bytes(pe.data)
    if pe_data_before != EXE_SHA256:
        raise RuntimeError('PE data sha256 mismatch: %s' % pe_data_before)
    if not (pe.image_base <= GLOBAL < pe.image_base + pe.size_image):
        raise RuntimeError('global %#x is outside the original PE image' % GLOBAL)

    uc = map_pe(pe)
    state['uc'] = uc
    if _overlap(SBASE, SSIZE, pe.image_base, pe.size_image):
        raise RuntimeError('synthetic region overlaps original PE')
    uc.mem_map(SBASE, SSIZE, UC_PROT_ALL)
    uc.mem_write(SBASE, bytes((GUARD,)) * SSIZE)

    pe_baseline = sha256_bytes(bytes(uc.mem_read(pe.image_base, pe.size_image)))
    global_before = bytes(uc.mem_read(GLOBAL, 4))

    current = {
        'armed': False,
        'case': None,
        'mode': None,
        'events': [],
        'subst_hits': 0,
        'ecx_before_subst': None,
        'ecx_after_subst': None,
        'global_read_seen': False,
        'global_read_value': None,
        'method_entries': [],
        'stop_entries': [],
        'setvol_calls': [],
        'load_calls': [],
        'start_calls': [],
        'writes': [],
        'pe_writes': [],
        'manager_writes': [],
        'cell_writes': [],
    }

    def on_read(uc_, access, addr, size, value, user):
        if not current['armed']:
            return
        if addr == GLOBAL:
            current['global_read_seen'] = True
            current['global_read_value'] = _u32(uc_, GLOBAL)

    def on_write(uc_, access, addr, size, value, user):
        if not current['armed']:
            return
        if STACK_LO <= addr and addr + size <= STACK_HI:
            return
        eip = uc_.reg_read(UC_X86_REG_EIP)
        current['writes'].append({'addr': addr, 'size': size, 'eip': eip})
        if len(current['writes']) > 4096:
            raise RuntimeError('too many guest writes in %s' % current['case'])
        if pe.image_base <= addr < pe.image_base + pe.size_image:
            current['pe_writes'].append({'addr': addr, 'size': size, 'eip': eip})
        if MGR <= addr < MGR + 0x300:
            current['manager_writes'].append({'addr': addr - MGR, 'size': size, 'eip': eip})
        if CELL - 0x40 <= addr < CELL + 0x300:
            current['cell_writes'].append({'addr': addr, 'size': size, 'eip': eip})

    def on_subst(uc_, addr, size, user):
        if not current['armed'] or addr != SUBST_VA:
            return
        if current['subst_hits'] >= 1:
            raise RuntimeError('substitution hook entered more than once in %s' % current['case'])
        if not current['global_read_seen']:
            raise RuntimeError('real global read not observed before substitution in %s' % current['case'])
        current['subst_hits'] = 1
        current['ecx_before_subst'] = uc_.reg_read(UC_X86_REG_ECX)
        uc_.reg_write(UC_X86_REG_ECX, MGR)
        current['ecx_after_subst'] = uc_.reg_read(UC_X86_REG_ECX)

    def on_method(uc_, addr, size, user):
        if not current['armed'] or addr != METHOD:
            return
        esp = uc_.reg_read(UC_X86_REG_ESP)
        if current['mode'] == 'direct':
            uc_.reg_write(UC_X86_REG_ECX, MGR)
        ecx = uc_.reg_read(UC_X86_REG_ECX)
        args = [_u32(uc_, esp + 4 + i * 4) for i in range(4)]
        current['method_entries'].append({'ecx': ecx, 'esp': esp, 'args': args})

    def on_stop(uc_, addr, size, user):
        if not current['armed'] or addr != STOP:
            return
        esp = uc_.reg_read(UC_X86_REG_ESP)
        current['events'].append('stop')
        current['stop_entries'].append({'ecx': uc_.reg_read(UC_X86_REG_ECX), 'esp': esp, 'args': [_u32(uc_, esp + 4)]})

    def on_setvol(uc_, addr, size, user):
        if not current['armed'] or addr != STUB_SETVOL:
            return
        esp = uc_.reg_read(UC_X86_REG_ESP)
        current['events'].append('setvol')
        current['setvol_calls'].append({'ecx': uc_.reg_read(UC_X86_REG_ECX), 'esp': esp, 'args': [_u32(uc_, esp + 4)]})

    def on_start(uc_, addr, size, user):
        if not current['armed'] or addr != STUB_START:
            return
        esp = uc_.reg_read(UC_X86_REG_ESP)
        current['events'].append('start')
        current['start_calls'].append({'ecx': uc_.reg_read(UC_X86_REG_ECX), 'esp': esp, 'args': [_u32(uc_, esp + 4)]})

    def on_load(uc_, addr, size, user):
        if not current['armed'] or addr != LOAD_EMBED:
            return
        esp = uc_.reg_read(UC_X86_REG_ESP)
        args = [_u32(uc_, esp + 4), _u32(uc_, esp + 8)]
        current['events'].append('load')
        current['load_calls'].append({'kind': 'embed', 'ecx': uc_.reg_read(UC_X86_REG_ECX), 'esp': esp, 'args': args})
        current['load_redirects'] += 1
        if current['load_redirects'] > 4:
            raise RuntimeError('too many load redirects in %s' % current['case'])
        uc_.reg_write(UC_X86_REG_EIP, STUB_LOAD)

    def on_load_alt(uc_, addr, size, user):
        if not current['armed'] or addr != LOAD_ALT:
            return
        esp = uc_.reg_read(UC_X86_REG_ESP)
        args = [_u32(uc_, esp + 4), _u32(uc_, esp + 8)]
        current['events'].append('load')
        current['load_calls'].append({'kind': 'alt', 'ecx': uc_.reg_read(UC_X86_REG_ECX), 'esp': esp, 'args': args})
        current['load_redirects'] += 1
        if current['load_redirects'] > 4:
            raise RuntimeError('too many load redirects in %s' % current['case'])
        uc_.reg_write(UC_X86_REG_EIP, STUB_ALT)

    hooks = []
    hooks.append(uc.hook_add(UC_HOOK_MEM_READ, on_read))
    hooks.append(uc.hook_add(UC_HOOK_MEM_WRITE, on_write))
    hooks.append(uc.hook_add(UC_HOOK_CODE, on_subst, begin=SUBST_VA, end=SUBST_VA))
    hooks.append(uc.hook_add(UC_HOOK_CODE, on_method, begin=METHOD, end=METHOD))
    hooks.append(uc.hook_add(UC_HOOK_CODE, on_stop, begin=STOP, end=STOP))
    hooks.append(uc.hook_add(UC_HOOK_CODE, on_setvol, begin=STUB_SETVOL, end=STUB_SETVOL))
    hooks.append(uc.hook_add(UC_HOOK_CODE, on_start, begin=STUB_START, end=STUB_START))
    hooks.append(uc.hook_add(UC_HOOK_CODE, on_load, begin=LOAD_EMBED, end=LOAD_EMBED))
    hooks.append(uc.hook_add(UC_HOOK_CODE, on_load_alt, begin=LOAD_ALT, end=LOAD_ALT))

    rows = []
    try:
        for raw_case in CASES:
            state['case'] = raw_case['id']
            case = dict(raw_case)
            case['expected'] = _build_expected(case)
            rows.append(_run_case(uc, case, current))
    finally:
        for h in hooks:
            try:
                uc.hook_del(h)
            except Exception:
                pass

    pe_after = sha256_bytes(bytes(uc.mem_read(pe.image_base, pe.size_image)))
    original_after = sha256_file(EXE)
    global_after = bytes(uc.mem_read(GLOBAL, 4))
    py = _python_self_tests()
    expected_ids = [c['id'] for c in CASES]
    observed_ids = [r['case_id'] for r in rows]
    cases_ok = all(r['ok'] for r in rows)
    scan_summary = _scan_source_audio(stage, samples_name, args.native_calls, args.resource_spans)
    summary = {
        'schema': SCHEMA,
        'issue': ISSUE,
        'source_pe': str(EXE),
        'source_sha256_expected': EXE_SHA256,
        'source_sha256_before': original_before,
        'source_sha256_after': original_after,
        'original_file_unchanged': original_after == original_before == EXE_SHA256,
        'pe_data_sha256': pe_data_before,
        'mapped_pe_baseline_sha256': pe_baseline,
        'mapped_pe_after_sha256': pe_after,
        'pe_image_unchanged': pe_after == pe_baseline,
        'global_bytes_before': global_before.hex(),
        'global_bytes_after': global_after.hex(),
        'global_unchanged': global_after == global_before,
        'wrapper_va': hex(WRAPPER),
        'substitution_va': hex(SUBST_VA),
        'global_va': hex(GLOBAL),
        'method_va': hex(METHOD),
        'stop_va': hex(STOP),
        'load_embed_va': hex(LOAD_EMBED),
        'load_alternate_va': hex(LOAD_ALT),
        'manager_layout': {
            'manager': hex(MGR),
            'table': hex(TABLE),
            'cell': hex(CELL),
            'vtable': hex(VT),
            'channel_count_1f4': CHANNEL_COUNT,
            'volume_default_1fc': 'per-case',
            'override_type2_200': 'per-case',
            'override_type4_204': 'per-case',
            'factor_4': 'per-case',
            'factor_8': 'per-case',
            'cell_type_142_byte': 'per-case',
        },
        'expected_case_ids': expected_ids,
        'observed_case_ids': observed_ids,
        'expected_case_count': len(expected_ids),
        'observed_case_count': len(observed_ids),
        'all_cases_ok': cases_ok,
        'python_self_tests': py,
        'cases': rows,
        'source_audio_scan': scan_summary,
        'provenance': {
            'helper_modules': [
                'pe_min.PE',
                'lucifen_vm_micro.map_pe',
                'lucifen_cdecl_probe.invoke_cdecl',
                'lucifen_thiscall_probe.invoke_thiscall_args',
            ],
            'new_pe_loader': False,
            'original_image_readonly': True,
            'pe_patched': False,
            'synthetic_regions': [
                {'name': 'all synthetic data and stubs', 'addr': hex(SBASE), 'size': hex(SSIZE)},
            ],
            'real_stop_not_stubbed': True,
            'stub_policy': [hex(LOAD_EMBED), hex(LOAD_ALT), 'synthetic vtable +0x3C', 'synthetic vtable +0x40'],
            'substitution_scope': 'ECX only at 0x4264B4 after real global read; original PE image and global remain unchanged',
        },
        'os_execution': False,
        'original_pe_launched': False,
        'original_dll_loaded': False,
        'unicorn_guest_only': True,
        'no_computer_use': True,
        'tjs_runtime': 'not-run',
        'passed': bool(
            cases_ok
            and py.get('ok')
            and original_after == original_before == EXE_SHA256
            and pe_after == pe_baseline
            and global_after == global_before
        ),
        'unknown': [
            'original load/codec/archive fallback/wait-timing behavior is not covered',
            'character mapping and full original playback integrity are not covered',
            'alternate arg4=1 load<=0 branch is explicitly not tested because it may enter strlen/malloc/strcpy',
            'stop virtual +0x10 and +0x8 cleanup branches are not exercised because old cell pointers are initialized to zero',
            'real4264A0 returns method EAX unchanged including 2 under finite controlled guest cases; no claim of full original playback',
            'source-audio samples are same_tid associations only; direct ogg open failures are not interpreted as no resource or as played',
            'the original EXE/DLL were not launched or loaded by the OS; only the read-only PE image was emulated as a Unicorn guest',
        ],
    }
    (stage / summary_name).write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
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
    (stage / 'failure.json').write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')


def parse_args(argv):
    ap = argparse.ArgumentParser(description='Read-only Unicorn guest verifier for audio wrapper 4264A0')
    ap.add_argument('--out', required=True, help='fresh absolute stage under 临时/ or 子代理工作区/')
    ap.add_argument('--native-calls', default=None, help='optional explicit native_calls.jsonl path')
    ap.add_argument('--resource-spans', default=None, help='optional explicit resource_native_spans.jsonl path')
    ap.add_argument('--summary-name', default='native-summary.json', help='summary file name inside stage')
    ap.add_argument('--samples-name', default='source-audio-samples.json', help='source audio sample file name inside stage')
    return ap.parse_args(argv)


def _safe_name(name, default):
    literal = name if name else default
    p = Path(literal)
    if p.name != literal or literal in ('', '.', '..'):
        raise SystemExit('output name must be a simple file name: %s' % literal)
    return literal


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
    summary_name = _safe_name(args.summary_name, 'native-summary.json')
    samples_name = _safe_name(args.samples_name, 'source-audio-samples.json')
    stage = guard_stage(args.out)
    stage.mkdir(exist_ok=False)
    state = {'uc': None, 'case': None, 'source_sha256': None}
    try:
        summary = run(stage, state, args, summary_name, samples_name)
    except BaseException as exc:
        failure_receipt(stage, exc, state)
        return 1
    print(json.dumps(summary, ensure_ascii=False), flush=True)
    return 0 if summary['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
