#!/usr/bin/env python3
# -*- coding: utf-8 -*-
'''r_bgm_fade_guest_verify.py - BGM fade update/cleanup Unicorn guest verifier.

Only the read-only original PE is mapped as a Unicorn x86 guest.  The real
update and cleanup routines are executed.  Opaque external boundaries are
synthetic player slot38 (ret8), setvolume 463FD0 (ret12), and stop 4642E0
(ret0).  No OS launch, DLL load, PE patch, input, attach, or audio device is
used.  The player and audio boundaries are stubs; this is a numeric transition
proof, not a decoder/waveform/render/playback fidelity proof.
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
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_WRITE, UC_PROT_ALL
from unicorn.x86_const import (
    UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX,
    UC_X86_REG_EIP, UC_X86_REG_ESP, UC_X86_REG_ESI, UC_X86_REG_EDI,
    UC_X86_REG_EBP,
)

SCHEMA = 'r_bgm_fade_guest_verify/1'
EXE = ROOT / '备份' / '我们没有翅膀R-安装介质' / 'SET_UP' / 'ORETUBAR.EXE'
EXE_SHA256 = 'b26795b15a5b8a1f58102d30dcd60ae2b04cd19a6a936cd7024f55993a8ebf33'

UPDATE_IN = 0x4B8CC0
UPDATE_OUT = 0x4B8EC0
CLEANUP_IN = 0x4B8E70
CLEANUP_OUT = 0x4B8FF0
SETVOLUME = 0x463FD0
STOP = 0x4642E0

OFF_DURATION = 0x24
OFF_TARGET = 0x28
OFF_START = 0x2C
OFF_STATE = 0x30
OFF_MANAGER = 0x34
OFF_PLAYER = 0x38
MANAGER_FLAG_OFF = 0x20D

SP0 = 0x2008000
SENTINEL = 0x200F000
STACK_LO = 0x2000000
STACK_HI = 0x2010000

SYN_LO = 0x30000000
SYN_SIZE = 0x10000
OBJ = 0x30001000
MANAGER = 0x30002000
PLAYER = 0x30003000
VTABLE = 0x30004000
PLAYER_STUB = 0x30005000

GUARD = 0xA5
CANARY_BYTE = 0x5A
U32 = 0xFFFFFFFF

CODE_RANGES = (
    (UPDATE_IN, CLEANUP_IN),
    (CLEANUP_IN, UPDATE_OUT),
    (UPDATE_OUT, CLEANUP_OUT),
    (CLEANUP_OUT, CLEANUP_OUT + 0x400),
)

CANARY_REGIONS = (
    (OBJ - 16, 16),
    (OBJ + 0x40, 0x20),
    (MANAGER + 0x220, 0x20),
    (PLAYER + 0x10, 0x20),
    (VTABLE + 0x40, 0x20),
)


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


def _require_region_covering(uc, addr, size, label):
    for begin, end, _perms in uc.mem_regions():
        if begin <= addr and addr + size <= end + 1:
            return
    raise RuntimeError('%s [%#x, %#x) is not fully mapped' % (label, addr, addr + size))


def _fill(uc, addr, size, value=GUARD):
    uc.mem_write(addr, bytes([value]) * size)


def _in_allowed_code(addr):
    for lo, hi in CODE_RANGES:
        if lo <= addr < hi:
            return True
    return False


def _in_update_code(addr):
    return (UPDATE_IN <= addr < CLEANUP_IN) or (UPDATE_OUT <= addr < CLEANUP_OUT)


def _upd(tick, elig):
    return {'type': 'update', 'tick': tick & U32, 'elig': elig & U32}


def _clean():
    return {'type': 'cleanup'}


def build_cases():
    cases = []

    def add(cid, kind, duration, target, start, state, flag, actions):
        cases.append({
            'id': cid,
            'kind': kind,
            'duration': duration & U32,
            'target': target & U32,
            'start': start & U32,
            'state': state & 0xFF,
            'manager_flag': flag & 0xFF,
            'actions': actions,
        })

    add('in_start_elapsed0', 'IN', 1500, 100, 0x12345678, 0, 1, [_upd(0x12345678, 1)])
    add('in_mid_50', 'IN', 1500, 100, 1000, 1, 1, [_upd(1750, 1)])
    add('in_mid_99', 'IN', 1500, 100, 1000, 1, 1, [_upd(2499, 1)])
    add('in_end_exact', 'IN', 1500, 100, 1000, 1, 1, [_upd(2500, 1)])
    add('in_overend', 'IN', 1500, 100, 1000, 1, 1, [_upd(3000, 1)])
    add('out_start_elapsed0', 'OUT', 1500, 73, 0xFFFFFF00, 0, 1, [_upd(0xFFFFFF00, 0x12345601)])
    add('out_mid_50', 'OUT', 1500, 100, 1000, 1, 1, [_upd(1750, 1)])
    add('out_end_exact', 'OUT', 1500, 73, 1000, 1, 1, [_upd(2500, 1)])
    add('in_duration0', 'IN', 0, 73, 0, 0, 1, [_upd(5, 1)])
    add('out_duration0', 'OUT', 0, 100, 0, 0, 1, [_upd(5, 1)])
    add('in_duration1_seq', 'IN', 1, 100, 0, 1, 1, [_upd(0, 1), _upd(1, 1)])
    add('out_duration1_seq', 'OUT', 1, 73, 0, 1, 1, [_upd(0, 1), _upd(1, 1)])
    add('in_wrap_mid_end', 'IN', 0x30, 73, 0xDEADBEEF, 0, 1, [_upd(0xFFFFFFF0, 1), _upd(0x10, 1), _upd(0x20, 1)])
    add('out_wrap_mid_end', 'OUT', 0x30, 73, 0xDEADBEEF, 0, 1, [_upd(0xFFFFFFF0, 1), _upd(0x10, 1), _upd(0x20, 1)])
    add('in_low32_overflow', 'IN', 5, 0x80000000, 0, 1, 1, [_upd(3, 1)])
    add('out_low32_overflow', 'OUT', 5, 0x80000000, 0, 1, 1, [_upd(3, 1)])
    add('in_large_target', 'IN', 1500, 0xFFFFFFFF, 0, 1, 1, [_upd(1, 1)])
    add('out_large_target', 'OUT', 1500, 0xFFFFFFFF, 0, 1, 1, [_upd(1, 1)])
    add('in_elig_al_zero', 'IN', 1500, 100, 0, 1, 1, [_upd(10, 0xFFFFFF00)])
    add('out_elig_al_zero', 'OUT', 1500, 73, 0, 1, 1, [_upd(10, 0xFFFFFF00)])
    add('in_elig_zero', 'IN', 1500, 100, 0, 1, 1, [_upd(10, 0)])
    add('out_elig_zero', 'OUT', 1500, 73, 0, 1, 1, [_upd(10, 0)])
    add('in_elig_highbits_true', 'IN', 1500, 100, 0, 1, 1, [_upd(750, 0x12345601)])
    add('out_elig_highbits_true', 'OUT', 1500, 73, 0, 1, 1, [_upd(750, 0xABCDEF01)])
    add('in_cleanup_state2_twice', 'IN', 1500, 100, 0, 2, 1, [_clean(), _clean()])
    add('out_cleanup_state2_twice', 'OUT', 1500, 73, 0, 2, 1, [_clean(), _clean()])
    add('in_cleanup_state1_twice', 'IN', 1500, 100, 0, 1, 1, [_clean(), _clean()])
    add('out_cleanup_state1_twice', 'OUT', 1500, 73, 0, 1, 1, [_clean(), _clean()])
    add('in_cleanup_from_state0', 'IN', 1500, 73, 0, 0, 1, [_clean()])
    add('out_cleanup_from_state0', 'OUT', 1500, 100, 0, 0, 1, [_clean()])
    add('in_update_after_finished', 'IN', 1500, 100, 1000, 2, 1, [_upd(1000, 1), _upd(2500, 1)])
    add('out_update_after_finished', 'OUT', 1500, 73, 1000, 2, 1, [_upd(1000, 1), _upd(2500, 1)])
    add('in_target0_mid_end', 'IN', 1500, 0, 0, 1, 1, [_upd(750, 1), _upd(2500, 1)])
    add('out_target0_mid_end', 'OUT', 1500, 0, 0, 1, 1, [_upd(750, 1), _upd(2500, 1)])

    if len(cases) > 100:
        raise RuntimeError('too many cases')
    ids = [item['id'] for item in cases]
    if len(ids) != len(set(ids)):
        raise RuntimeError('duplicate case ids')
    return cases


def model_case(case):
    kind = case['kind']
    if kind not in ('IN', 'OUT'):
        raise ValueError('bad kind')
    duration = case['duration'] & U32
    target = case['target'] & U32
    start = case['start'] & U32
    state = case['state'] & 0xFF
    manager_flag = case['manager_flag'] & 0xFF
    events = []

    def cleanup_events(emit_void):
        nonlocal state, manager_flag
        if state == 2:
            if emit_void:
                events.append({'type': 'cleanup_void'})
            return
        state = 2
        if kind == 'OUT':
            events.append({'type': 'stop', 'ecx': MANAGER})
        events.append({'type': 'setvolume', 'ecx': MANAGER, 'args': [target, U32, 1]})
        manager_flag = 0
        if emit_void:
            events.append({'type': 'cleanup_void'})

    for action in case['actions']:
        if action['type'] == 'update':
            tick = action['tick'] & U32
            elig = action['elig'] & U32
            if state == 0:
                start = tick
                state = 1
            elapsed = (tick - start) & U32
            events.append({'type': 'player', 'ecx': PLAYER, 'arg0': 0, 'arg1': 0, 'ret': elig})
            if (elig & 0xFF) == 0 or elapsed >= duration:
                cleanup_events(False)
                events.append({'type': 'return', 'value': 1})
            else:
                q = ((target * elapsed) & U32) // duration
                vol = q if kind == 'IN' else (target - q) & U32
                events.append({'type': 'setvolume', 'ecx': MANAGER, 'args': [vol, U32, 1]})
                events.append({'type': 'return', 'value': 0})
        elif action['type'] == 'cleanup':
            cleanup_events(True)
        else:
            raise ValueError('bad action')

    return {
        'events': events,
        'fields': {
            'duration': duration,
            'target': target,
            'start': start,
            'state': state,
            'manager': MANAGER,
            'player': PLAYER,
            'manager_flag': manager_flag,
        },
    }


def _first_setvolume(model):
    for event in model['events']:
        if event['type'] == 'setvolume':
            return event
    return None


def _python_contract_tests():
    out = {}

    def mc(kind, duration, target, start, state, flag, actions):
        return model_case({
            'kind': kind,
            'duration': duration & U32,
            'target': target & U32,
            'start': start & U32,
            'state': state & 0xFF,
            'manager_flag': flag & 0xFF,
            'actions': actions,
        })

    m = mc('IN', 5, 0x80000000, 0, 1, 1, [_upd(3, 1)])
    ev = _first_setvolume(m)
    out['low32_product_in'] = bool(ev is not None and ev['args'][0] == 0x19999999)

    m = mc('OUT', 5, 0x80000000, 0, 1, 1, [_upd(3, 1)])
    ev = _first_setvolume(m)
    out['low32_product_out'] = bool(ev is not None and ev['args'][0] == 0x66666667)

    m = mc('IN', 1500, 100, 1000, 1, 1, [_upd(1750, 1)])
    ev = _first_setvolume(m)
    out['mid_50'] = bool(ev is not None and ev['args'][0] == 50 and m['events'][-1] == {'type': 'return', 'value': 0})

    m = mc('IN', 0x30, 73, 0xFFFFFFF0, 1, 1, [_upd(0x10, 1)])
    ev = _first_setvolume(m)
    out['tick_u32_wrap'] = bool(ev is not None and ev['args'][0] == 48)

    m = mc('IN', 1500, 100, 0, 1, 1, [_upd(10, 0xFFFFFF00)])
    ev = _first_setvolume(m)
    out['al_zero_cleanup'] = bool(ev is not None and ev['args'][0] == 100 and m['events'][-1] == {'type': 'return', 'value': 1})

    m = mc('IN', 1500, 100, 0, 1, 1, [_clean(), _clean()])
    setvols = [e for e in m['events'] if e['type'] == 'setvolume']
    out['cleanup_idempotent'] = bool(
        len(setvols) == 1
        and m['events'][-2:] == [{'type': 'cleanup_void'}, {'type': 'cleanup_void'}]
        and not any(e['type'] == 'return' for e in m['events'])
    )

    m = mc('OUT', 1500, 73, 0, 1, 1, [_clean()])
    out['out_cleanup_order'] = bool([e['type'] for e in m['events']] == ['stop', 'setvolume', 'cleanup_void'])

    m = mc('IN', 0, 73, 0, 0, 1, [_upd(5, 1)])
    ev = _first_setvolume(m)
    out['duration0_cleanup'] = bool(ev is not None and ev['args'][0] == 73 and m['events'][-1] == {'type': 'return', 'value': 1})

    m = mc('IN', 1500, 100, 0, 2, 1, [_clean(), _clean()])
    out['state2_noop'] = bool(m['events'] == [{'type': 'cleanup_void'}, {'type': 'cleanup_void'}] and m['fields']['manager_flag'] == 1)

    m = mc('IN', 1500, 100, 0, 1, 1, [_clean()])
    out['cleanup_no_semantic_return'] = bool(
        [e['type'] for e in m['events']] == ['setvolume', 'cleanup_void']
        and not any(e['type'] == 'return' for e in m['events'])
    )

    out['ok'] = all(bool(v) for k, v in out.items() if k != 'ok')
    return out


def _setup_synthetic(uc, case):
    _fill(uc, SYN_LO, SYN_SIZE, GUARD)
    for addr, size in CANARY_REGIONS:
        _fill(uc, addr, size, CANARY_BYTE)
    uc.mem_write(OBJ + OFF_DURATION, struct.pack('<I', case['duration'] & U32))
    uc.mem_write(OBJ + OFF_TARGET, struct.pack('<I', case['target'] & U32))
    uc.mem_write(OBJ + OFF_START, struct.pack('<I', case['start'] & U32))
    uc.mem_write(OBJ + OFF_STATE, bytes([case['state'] & 0xFF]))
    uc.mem_write(OBJ + OFF_MANAGER, struct.pack('<I', MANAGER))
    uc.mem_write(OBJ + OFF_PLAYER, struct.pack('<I', PLAYER))
    uc.mem_write(MANAGER + MANAGER_FLAG_OFF, bytes([case['manager_flag'] & 0xFF]))
    uc.mem_write(PLAYER, struct.pack('<I', VTABLE))
    uc.mem_write(VTABLE + 0x38, struct.pack('<I', PLAYER_STUB))


def _read_fields(uc):
    return {
        'duration': u32(uc, OBJ + OFF_DURATION),
        'target': u32(uc, OBJ + OFF_TARGET),
        'start': u32(uc, OBJ + OFF_START),
        'state': bytes(uc.mem_read(OBJ + OFF_STATE, 1))[0],
        'manager': u32(uc, OBJ + OFF_MANAGER),
        'player': u32(uc, OBJ + OFF_PLAYER),
        'manager_flag': bytes(uc.mem_read(MANAGER + MANAGER_FLAG_OFF, 1))[0],
    }


def _read_canaries(uc):
    return tuple((addr, size, bytes(uc.mem_read(addr, size))) for addr, size in CANARY_REGIONS)


def _allowed_synth_write(addr, size):
    obj_lo = OBJ + OFF_START
    obj_hi = OBJ + OFF_STATE + 4
    man_lo = MANAGER + MANAGER_FLAG_OFF
    man_hi = MANAGER + MANAGER_FLAG_OFF + 4
    return (obj_lo <= addr and addr + size <= obj_hi) or (man_lo <= addr and addr + size <= man_hi)


def _on_write(uc, access, addr, size, value, user):
    current = user
    if not current['armed']:
        return
    if STACK_LO <= addr and addr + size <= STACK_HI:
        return
    if SYN_LO <= addr and addr + size <= SYN_LO + SYN_SIZE:
        if not _allowed_synth_write(addr, size):
            raise RuntimeError('unexpected synthetic write %#x/%d at %#x' % (addr, size, uc.reg_read(UC_X86_REG_EIP)))
        current['writes'].append({'addr': addr, 'size': size, 'eip': uc.reg_read(UC_X86_REG_EIP)})
        return
    raise RuntimeError('forbidden write %#x/%d at %#x' % (addr, size, uc.reg_read(UC_X86_REG_EIP)))


def _on_code(uc, addr, size, user):
    current = user
    if not current['armed']:
        raise RuntimeError('guest code while disarmed')
    if addr == PLAYER_STUB:
        esp = uc.reg_read(UC_X86_REG_ESP)
        ret = u32(uc, esp)
        arg0 = u32(uc, (esp + 4) & U32)
        arg1 = u32(uc, (esp + 8) & U32)
        if not _in_update_code(ret):
            raise RuntimeError('player return not in update: %#x' % ret)
        value = current.get('player_return')
        if value is None:
            raise RuntimeError('unexpected player call')
        current['events'].append({
            'type': 'player',
            'ecx': uc.reg_read(UC_X86_REG_ECX),
            'arg0': arg0,
            'arg1': arg1,
            'ret': value & U32,
            'ret_addr': ret,
            'esp': esp,
        })
        uc.reg_write(UC_X86_REG_EAX, value & U32)
        uc.reg_write(UC_X86_REG_EIP, ret)
        uc.reg_write(UC_X86_REG_ESP, (esp + 12) & U32)
        return
    if addr == SETVOLUME:
        esp = uc.reg_read(UC_X86_REG_ESP)
        ret = u32(uc, esp)
        if not _in_allowed_code(ret):
            raise RuntimeError('setvolume return not in allowed code: %#x' % ret)
        args = [u32(uc, (esp + 4) & U32), u32(uc, (esp + 8) & U32), u32(uc, (esp + 12) & U32)]
        current['events'].append({
            'type': 'setvolume',
            'ecx': uc.reg_read(UC_X86_REG_ECX),
            'args': args,
            'ret_addr': ret,
            'esp': esp,
        })
        uc.reg_write(UC_X86_REG_EAX, 0)
        uc.reg_write(UC_X86_REG_EIP, ret)
        uc.reg_write(UC_X86_REG_ESP, (esp + 16) & U32)
        return
    if addr == STOP:
        esp = uc.reg_read(UC_X86_REG_ESP)
        ret = u32(uc, esp)
        if not _in_allowed_code(ret):
            raise RuntimeError('stop return not in allowed code: %#x' % ret)
        current['events'].append({
            'type': 'stop',
            'ecx': uc.reg_read(UC_X86_REG_ECX),
            'ret_addr': ret,
            'esp': esp,
        })
        uc.reg_write(UC_X86_REG_EAX, 0)
        uc.reg_write(UC_X86_REG_EIP, ret)
        uc.reg_write(UC_X86_REG_ESP, (esp + 4) & U32)
        return
    if _in_allowed_code(addr):
        return
    if addr == SENTINEL:
        return
    raise RuntimeError('unexpected guest instruction at %#x' % addr)


def _invoke_thiscall(uc, entry, ecx, args, current):
    _fill(uc, STACK_LO, STACK_HI - STACK_LO, GUARD)
    uc.mem_write(SP0, struct.pack('<I', SENTINEL))
    for index, value in enumerate(args):
        uc.mem_write(SP0 + 4 + 4 * index, struct.pack('<I', value & U32))
    canary_start = SP0 + 4 + 4 * len(args)
    canary = bytes([CANARY_BYTE]) * 64
    uc.mem_write(canary_start, canary)
    for reg in (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_EDX, UC_X86_REG_ESI, UC_X86_REG_EDI, UC_X86_REG_EBP):
        uc.reg_write(reg, 0)
    uc.reg_write(UC_X86_REG_ECX, ecx & U32)
    uc.reg_write(UC_X86_REG_ESP, SP0)
    current['armed'] = True
    try:
        uc.emu_start(entry, SENTINEL, timeout=2000000, count=500000)
    finally:
        current['armed'] = False
    eip = uc.reg_read(UC_X86_REG_EIP)
    if eip != SENTINEL:
        raise RuntimeError('did not return to sentinel: EIP=%#x' % eip)
    esp = uc.reg_read(UC_X86_REG_ESP)
    expected = SP0 + 4 + 4 * len(args)
    if esp != expected:
        raise RuntimeError('ESP mismatch: got %#x expected %#x' % (esp, expected))
    if u32(uc, SP0) != SENTINEL:
        raise RuntimeError('return sentinel word changed')
    if bytes(uc.mem_read(canary_start, 64)) != canary:
        raise RuntimeError('stack canary changed')
    return uc.reg_read(UC_X86_REG_EAX) & U32


def _core_event(event):
    if event['type'] == 'player':
        return {'type': 'player', 'ecx': event['ecx'], 'arg0': event['arg0'], 'arg1': event['arg1'], 'ret': event['ret']}
    if event['type'] == 'setvolume':
        return {'type': 'setvolume', 'ecx': event['ecx'], 'args': list(event['args'])}
    if event['type'] == 'stop':
        return {'type': 'stop', 'ecx': event['ecx']}
    if event['type'] == 'cleanup_void':
        return {'type': 'cleanup_void'}
    if event['type'] == 'return':
        return {'type': 'return', 'value': event['value']}
    raise ValueError('bad event')


def _dump_event(event):
    out = {}
    for key, value in event.items():
        if key in ('ecx', 'arg0', 'arg1', 'ret', 'ret_addr', 'esp', 'value', 'eax_observed'):
            out[key] = hex(value & U32)
        elif key == 'args':
            out[key] = [hex(v & U32) for v in value]
        else:
            out[key] = value
    return out


def _dump_fields(fields):
    out = {}
    for key, value in fields.items():
        if key in ('duration', 'target', 'start', 'manager', 'player'):
            out[key] = hex(value)
        else:
            out[key] = value
    return out


def _dump_actions(actions):
    out = []
    for action in actions:
        if action['type'] == 'update':
            out.append({'type': 'update', 'tick': hex(action['tick']), 'elig': hex(action['elig'])})
        else:
            out.append({'type': 'cleanup'})
    return out


def _run_case(uc, case, current):
    current.update(armed=False, case=case['id'], events=[], writes=[], player_return=None)
    _setup_synthetic(uc, case)
    canary_before = _read_canaries(uc)
    fields_before = _read_fields(uc)
    expected = model_case(case)
    for action in case['actions']:
        if action['type'] == 'update':
            current['player_return'] = action['elig'] & U32
            entry = UPDATE_IN if case['kind'] == 'IN' else UPDATE_OUT
            eax = _invoke_thiscall(uc, entry, OBJ, [action['tick'] & U32], current)
            current['events'].append({'type': 'return', 'value': eax & U32})
        elif action['type'] == 'cleanup':
            current['player_return'] = None
            entry = CLEANUP_IN if case['kind'] == 'IN' else CLEANUP_OUT
            eax = _invoke_thiscall(uc, entry, OBJ, [], current)
            current['events'].append({'type': 'cleanup_void', 'eax_observed': eax & U32})
        else:
            raise ValueError('bad action')
    fields_after = _read_fields(uc)
    canary_after = _read_canaries(uc)
    actual_core = [_core_event(e) for e in current['events']]
    checks = {
        'events_exact': actual_core == expected['events'],
        'fields_exact': fields_after == expected['fields'],
        'canaries_intact': canary_after == canary_before,
        'manager_flag_exact': fields_after['manager_flag'] == expected['fields']['manager_flag'],
        'object_state_exact': fields_after['state'] == expected['fields']['state'],
        'writes_allowed': True,
    }
    checks['ok'] = all(bool(v) for k, v in checks.items() if k != 'ok')
    return {
        'case_id': case['id'],
        'kind': case['kind'],
        'actions': _dump_actions(case['actions']),
        'duration': hex(case['duration']),
        'target': hex(case['target']),
        'start_initial': hex(case['start']),
        'state_initial': case['state'],
        'manager_flag_initial': case['manager_flag'],
        'fields_before': _dump_fields(fields_before),
        'fields_after': _dump_fields(fields_after),
        'expected_events': expected['events'],
        'actual_events': [_dump_event(e) for e in current['events']],
        'writes': [{'addr': hex(w['addr']), 'size': w['size'], 'eip': hex(w['eip'])} for w in current['writes']],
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
    for name, va in (
        ('update_in', UPDATE_IN),
        ('update_out', UPDATE_OUT),
        ('cleanup_in', CLEANUP_IN),
        ('cleanup_out', CLEANUP_OUT),
        ('setvolume', SETVOLUME),
        ('stop', STOP),
    ):
        if not (pe.image_base <= va < pe.image_base + pe.size_image):
            raise RuntimeError('%s outside PE image' % name)
    uc = map_pe(pe)
    state['uc'] = uc
    state['source_sha256'] = original_before
    _require_region_covering(uc, STACK_LO, STACK_HI - STACK_LO, 'existing stack')
    if _overlap(SYN_LO, SYN_SIZE, pe.image_base, pe.size_image):
        raise RuntimeError('synthetic region overlaps original PE')
    if _overlap(SYN_LO, SYN_SIZE, STACK_LO, STACK_HI - STACK_LO):
        raise RuntimeError('synthetic region overlaps stack')
    if _overlap(SYN_LO, SYN_SIZE, 0x1000000, 0x100000):
        raise RuntimeError('synthetic region overlaps helper context')
    uc.mem_map(SYN_LO, SYN_SIZE, UC_PROT_ALL)
    _fill(uc, STACK_LO, STACK_HI - STACK_LO, GUARD)
    _fill(uc, SYN_LO, SYN_SIZE, GUARD)
    pe_baseline = sha256_bytes(bytes(uc.mem_read(pe.image_base, pe.size_image)))
    current = {
        'armed': False,
        'case': None,
        'events': [],
        'writes': [],
        'player_return': None,
    }
    write_hook = uc.hook_add(UC_HOOK_MEM_WRITE, _on_write, user_data=current)
    code_hook = uc.hook_add(UC_HOOK_CODE, _on_code, user_data=current)
    cases = build_cases()
    rows = []
    try:
        for case in cases:
            state['case'] = case['id']
            rows.append(_run_case(uc, case, current))
    finally:
        uc.hook_del(write_hook)
        uc.hook_del(code_hook)
    pe_after = sha256_bytes(bytes(uc.mem_read(pe.image_base, pe.size_image)))
    original_after = sha256_file(EXE)
    if original_after != original_before or original_after != EXE_SHA256:
        raise RuntimeError('source SHA changed during run')
    if pe_after != pe_baseline:
        raise RuntimeError('mapped PE image changed')
    py = _python_contract_tests()
    expected_ids = [c['id'] for c in cases]
    observed_ids = [r['case_id'] for r in rows]
    cases_ok = len(rows) == len(cases) and observed_ids == expected_ids and all(r['ok'] for r in rows)
    summary = {
        'schema': SCHEMA,
        'source_exe_sha256_expected': EXE_SHA256,
        'source_exe_sha256_before': original_before,
        'source_exe_sha256_after': original_after,
        'source_exe_unchanged': original_after == original_before == EXE_SHA256,
        'pe_data_sha256_before': pe_data_before,
        'mapped_pe_baseline_sha256': pe_baseline,
        'mapped_pe_after_sha256': pe_after,
        'mapped_pe_unchanged': pe_after == pe_baseline,
        'entries': {
            'update_in': hex(UPDATE_IN),
            'update_out': hex(UPDATE_OUT),
            'cleanup_in': hex(CLEANUP_IN),
            'cleanup_out': hex(CLEANUP_OUT),
            'setvolume': hex(SETVOLUME),
            'stop': hex(STOP),
            'player_stub': hex(PLAYER_STUB),
            'object': hex(OBJ),
            'manager': hex(MANAGER),
            'player': hex(PLAYER),
            'vtable': hex(VTABLE),
            'sp0': hex(SP0),
            'sentinel': hex(SENTINEL),
        },
        'object_offsets': {
            'duration': hex(OFF_DURATION),
            'targetvolume': hex(OFF_TARGET),
            'starttick': hex(OFF_START),
            'statebyte': hex(OFF_STATE),
            'manager': hex(OFF_MANAGER),
            'player': hex(OFF_PLAYER),
            'manager_flag': hex(MANAGER_FLAG_OFF),
        },
        'player_boundary': {'abi': 'thiscall', 'ret_bytes': 8, 'ecx_expected': hex(PLAYER), 'stack_args': [0, 0], 'return_used': 'AL'},
        'setvolume_boundary': {'abi': 'thiscall', 'ret_bytes': 12, 'ecx_expected': hex(MANAGER)},
        'stop_boundary': {'abi': 'thiscall', 'ret_bytes': 0, 'ecx_expected': hex(MANAGER)},
        'return_contracts': {
            'update_entry': 'strict 0/1',
            'cleanup_entry': 'void/unspecified EAX; eax_observed is metadata only; no semantic return claim',
        },
        'python_contract_tests': py,
        'case_count': len(rows),
        'expected_case_ids': expected_ids,
        'observed_case_ids': observed_ids,
        'cases_ok': cases_ok,
        'cases': rows,
        'summary_labels': {
            'numeric_transition_proof': True,
            'player_stubbed': True,
            'audio_boundaries_stubbed': True,
            'decoder_waveform_render': False,
            'playback_fidelity_claimed': False,
            'clock_unit': 'unknown_u32_tick_not_ms',
            'scheduler_invented': False,
            'update_or_cleanup_stubbed': False,
            'manual_thiscall_invoker': True,
            'invoke_cdecl_used_for_cleanup': False,
            'cleanup_return_semantic_claim': False,
            'cleanup_eax_observation_only': True,
            'no_semantic_return_claim_for_cleanup': True,
            'update_entry_return_strict_0_or_1': True,
        },
        'os_execution': False,
        'original_pe_launched': False,
        'original_dll_loaded': False,
        'input_injected': False,
        'process_attached': False,
        'unicorn_guest_only': True,
        'unverified': [
            'the original EXE/DLL were not launched or loaded by the OS; only the read-only PE image was executed as a Unicorn x86 guest',
            'player slot38 is a synthetic stub returning only AL eligibility; no real player object exists',
            'setvolume 463FD0 and stop 4642E0 are opaque stubs; no decoder, waveform, audio device, mixer, or playback was observed',
            'the tick unit is unknown and is treated only as an opaque u32; no millisecond interpretation was made',
            'no scheduler was invented; cleanup was called directly in listed cases and update-after-finished behavior was taken from the code path only',
            'cleanup entry EAX is retained only as an observation; the void/unspecified cleanup ABI is not treated as a semantic return contract',
            'full game state, rendering, OS behavior, and audible fidelity remain unverified',
        ],
        'passed': bool(cases_ok and py.get('ok') and original_after == EXE_SHA256 and pe_after == pe_baseline),
    }
    (stage / 'native-summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    return summary


def _failure(stage, exc, state):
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
        'unicorn_guest_only': True,
        'passed': False,
    }
    if stage is not None and stage.exists():
        (stage / 'native-summary.json').write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    return data


def parse_args(argv):
    ap = argparse.ArgumentParser(description='BGM fade update/cleanup Unicorn guest verifier')
    ap.add_argument('--out', required=True, help='fresh absolute workspace stage directory')
    return ap.parse_args(argv)


def guard_stage(literal):
    p = Path(literal)
    if not p.is_absolute():
        raise SystemExit('--out must be absolute')
    stage = p.resolve(strict=False)
    root = ROOT.resolve(strict=False)
    try:
        stage.relative_to(root)
    except ValueError:
        raise SystemExit('--out must be under workspace root')
    if stage.exists():
        raise SystemExit('stage already exists: %s' % stage)
    if not stage.parent.is_dir():
        raise SystemExit('stage parent must exist: %s' % stage.parent)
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
    return stage


def main(argv=None):
    args = parse_args(sys.argv[1:] if argv is None else argv)
    stage = None
    state = {'uc': None, 'case': None, 'source_sha256': None}
    try:
        stage = guard_stage(args.out)
        stage.mkdir(exist_ok=False)
        summary = run(stage, state)
    except BaseException as exc:
        if stage is None or not stage.exists():
            print(json.dumps({'passed': False, 'error': '%s: %s' % (type(exc).__name__, exc)}, ensure_ascii=False), flush=True)
            return 2
        _failure(stage, exc, state)
        print(json.dumps({'passed': False, 'error': '%s: %s' % (type(exc).__name__, exc)}, ensure_ascii=False), flush=True)
        return 1
    print(json.dumps(summary, ensure_ascii=False), flush=True)
    return 0 if summary['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
