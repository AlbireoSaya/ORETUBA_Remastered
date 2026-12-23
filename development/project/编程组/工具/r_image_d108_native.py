#!/usr/bin/env python3
# -*- coding: utf-8 -*-
'''r_image_d108_native.py - actual 4BAA10/4BAB40 guest lifecycle verifier.

Numeric contract is root-supplied. The original file/PE image are read-only; only
guest Unicorn execution of the two backends and their real constructor/base is
performed. The allocator and the two unresolved vtable slots are explicit
numeric hooks. Unknown code stops fail-closed. No OS game or DLL is launched.
'''
from pathlib import Path
import argparse
import hashlib
import json
import struct
import sys
import traceback

try:
    from capstone import Cs, CS_ARCH_X86, CS_MODE_32
except Exception:
    Cs = None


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
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE, UcError
from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_ECX, UC_X86_REG_EIP, UC_X86_REG_ESP

SCHEMA = 'r_image_d108_native/1'
EXE = ROOT / '备份' / '我们没有翅膀R-安装介质' / 'SET_UP' / 'ORETUBAR.EXE'
EXE_SHA256 = 'b26795b15a5b8a1f58102d30dcd60ae2b04cd19a6a936cd7024f55993a8ebf33'

WRAPPER_A = 0x41E740
WRAPPER_B = 0x41E770
BACKEND_A = 0x4BAA10
BACKEND_B = 0x4BAB40
CTOR = 0x4540B0
BASE_CTOR = 0x4D46D0
LOAD_A = 0x454340
LOAD_B = 0x454630
ALLOC = 0x50577F
VTABLE = 0x5197F4
MANAGER_GLOBAL = 0x530C9C
RESOURCE_GLOBAL = 0x5357E8
MANAGER_ARG_OFF = 0x254
MANAGER_LIST_OFF = 0x25C
MANAGER_COUNT_OFF = 0x260
OBJ_SIZE = 0x88
NODE_SIZE = 0x0C
FLAG_OFF = 4

STACK_ESP0 = 0x2008000
SENTINEL = 0x200f000
STACK_START = 0x2000000
STACK_END = 0x2010000

SEH_PAGE = 0x00000000
SEH_PAGE_SIZE = 0x00001000
SEH_HEAD = SEH_PAGE
SEH_HEAD_SIZE = 4
SEH_INITIAL = 0xFFFFFFFF
SEH_CANARY_OFF = 0x100
SEH_CANARY = 0x5EEDC0DE

DATA_START = 0x30000000
DATA_SIZE = 0x00040000
DATA_END = DATA_START + DATA_SIZE - 1
FRAME = DATA_START + 0x100
NAME = DATA_START + 0x200
MANAGER = DATA_START + 0x1000
SENTINEL_NODE = DATA_START + 0x1100
OBJ = DATA_START + 0x10000
NODE = DATA_START + 0x11000
AUX_HEAP_BASE = DATA_START + 0x12000
AUX_HEAP_END = DATA_START + 0x30000
MANAGER_ARG = 0xA55A5A5A
INITIAL_COUNT = 0
INCOMING_ECX_MARKER = 0x13572400
FLAG_VALUE = 0xA5
NAME_BYTES = b'd108-name' + bytes([0])


def _u32(uc, addr):
    return struct.unpack('<I', bytes(uc.mem_read(addr & 0xFFFFFFFF, 4)))[0]


def _u8(uc, addr):
    return bytes(uc.mem_read(addr & 0xFFFFFFFF, 1))[0]


def _fill(uc, addr, size, value=0):
    uc.mem_write(addr, bytes([value & 0xFF]) * size)


def _overlap(a, asize, b, bsize):
    return a < b + bsize and b < a + asize


def _sha_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def _sha_bytes(data):
    return hashlib.sha256(bytes(data)).hexdigest()


def _hex(v):
    if v is None:
        return None
    return hex(v & 0xFFFFFFFF)


def _reg(uc, reg):
    try:
        return uc.reg_read(reg) & 0xFFFFFFFF
    except Exception:
        return None


def _diff_ranges(before, after, base, limit=64):
    out = []
    n = min(len(before), len(after))
    i = 0
    while i < n and len(out) < limit:
        if before[i] != after[i]:
            start = i
            while i < n and before[i] != after[i]:
                i += 1
            out.append({'va': base + start, 'offset': start, 'length': i - start,
                        'before': before[start:i].hex(), 'after': after[start:i].hex()})
        else:
            i += 1
    if len(before) != len(after):
        out.append({'length_mismatch': [len(before), len(after)]})
    return out


def _disasm_window(uc, pe, addr, count=48):
    if Cs is None:
        return None
    try:
        code = bytes(uc.mem_read(addr, count))
        md = Cs(CS_ARCH_X86, CS_MODE_32)
        out = []
        for ins in md.disasm(code, addr):
            out.append({'addr': ins.address, 'bytes': ins.bytes.hex(),
                        'mnemonic': ins.mnemonic, 'op_str': ins.op_str})
            if len(out) >= 12:
                break
        return out
    except Exception as exc:
        return {'error': '%s: %s' % (type(exc).__name__, exc)}


def _ensure_code_target(uc, pe, target, state):
    if not target:
        return False
    if pe.image_base <= target < pe.image_base + pe.size_image:
        state['allowed_code'].add(target & 0xFFFFFFFF)
        return True
    page = target & 0xFFFFF000
    try:
        uc.mem_read(page, 1)
        state['allowed_code'].add(target & 0xFFFFFFFF)
        return True
    except Exception:
        pass
    try:
        uc.mem_map(page, 0x1000)
        uc.mem_write(page, bytes([0xC3]) * 0x1000)
        state['allowed_code'].add(target & 0xFFFFFFFF)
        return True
    except Exception:
        return False


def _simulate_return(uc, ret, pop_bytes, eax):
    esp = _reg(uc, UC_X86_REG_ESP)
    if esp is None:
        raise RuntimeError('missing esp')
    uc.reg_write(UC_X86_REG_EAX, eax & 0xFFFFFFFF)
    uc.reg_write(UC_X86_REG_ESP, (esp + 4 + pop_bytes) & 0xFFFFFFFF)
    uc.reg_write(UC_X86_REG_EIP, ret & 0xFFFFFFFF)


def _words(uc, addr, n):
    return [_u32(uc, addr + 4 * i) for i in range(n)]


def _object_fields(uc, addr):
    if not addr:
        return None
    try:
        return {
            'vtable': _u32(uc, addr),
            'plus4C': _u32(uc, addr + 0x4C),
            'plus50': _u8(uc, addr + 0x50),
            'plus51': _u8(uc, addr + 0x51),
            'plus54': _u32(uc, addr + 0x54),
            'plus58': _u32(uc, addr + 0x58),
            'plus5C': _u32(uc, addr + 0x5C),
            'plus60': _u32(uc, addr + 0x60),
            'plus64': _u32(uc, addr + 0x64),
        }
    except Exception:
        return None


def make_cases():
    out = []
    for tag, wrapper, backend, load in (
        ('A', WRAPPER_A, BACKEND_A, LOAD_A),
        ('B', WRAPPER_B, BACKEND_B, LOAD_B),
    ):
        out.append({'id': tag + '-alloc-null', 'tag': tag, 'wrapper': wrapper,
                    'backend': backend, 'load': load, 'alloc_mode': 'null88',
                    'load_mode': 'actual', 'load_return': None,
                    'expected_backend_eax': 6, 'expected_outslot': 0,
                    'expected_vtable': [], 'expect_count': INITIAL_COUNT,
                    'expect_list': False, 'proof': 'alloc_null_branch'})
        out.append({'id': tag + '-actual-resource-null', 'tag': tag, 'wrapper': wrapper,
                    'backend': backend, 'load': load, 'alloc_mode': 'success',
                    'load_mode': 'actual', 'load_return': None,
                    'expected_backend_eax': 1, 'expected_outslot': 0,
                    'expected_vtable': ['vtable+0'], 'expect_count': INITIAL_COUNT,
                    'expect_list': False, 'proof': 'actual_nonrender_failure'})
        out.append({'id': tag + '-controlled-load-error', 'tag': tag, 'wrapper': wrapper,
                    'backend': backend, 'load': load, 'alloc_mode': 'success',
                    'load_mode': 'intercept', 'load_return': 0x0000BEEF,
                    'expected_backend_eax': 0x0000BEEF, 'expected_outslot': 0,
                    'expected_vtable': ['vtable+0'], 'expect_count': INITIAL_COUNT,
                    'expect_list': False, 'proof': 'factory_lifetime_only'})
        out.append({'id': tag + '-controlled-load-success', 'tag': tag, 'wrapper': wrapper,
                    'backend': backend, 'load': load, 'alloc_mode': 'success',
                    'load_mode': 'intercept', 'load_return': 0,
                    'expected_backend_eax': 0, 'expected_outslot': OBJ,
                    'expected_vtable': ['vtable+54'], 'expect_count': INITIAL_COUNT + 1,
                    'expect_list': True, 'proof': 'factory_lifetime_stub_nondecoder'})
    return out


def _setup_case(uc, case, state):
    _fill(uc, DATA_START, DATA_SIZE, 0)
    uc.mem_write(SEH_HEAD, struct.pack('<I', SEH_INITIAL))
    uc.mem_write(SEH_PAGE + SEH_CANARY_OFF, struct.pack('<I', SEH_CANARY))
    uc.mem_write(NAME, NAME_BYTES)
    uc.mem_write(FRAME, struct.pack('<I', NAME) + struct.pack('<I', FLAG_VALUE))
    uc.mem_write(MANAGER + MANAGER_ARG_OFF, struct.pack('<I', MANAGER_ARG))
    uc.mem_write(MANAGER + MANAGER_LIST_OFF, struct.pack('<I', SENTINEL_NODE))
    uc.mem_write(MANAGER + MANAGER_COUNT_OFF, struct.pack('<I', INITIAL_COUNT))
    uc.mem_write(SENTINEL_NODE, struct.pack('<II', SENTINEL_NODE, SENTINEL_NODE))
    state['heap_cursor'] = AUX_HEAP_BASE


def _run_case(uc, pe, case, state, vtable_targets):
    _setup_case(uc, case, state)
    state['case'] = case['id']
    for key in ('wrapper_entries', 'backend_entries', 'backend_returns', 'load_calls',
                'load_returns', 'ctor_entries', 'base_entries', 'vtable_calls',
                'alloc_calls', 'resource_reads', 'seh_reads', 'seh_writes'):
        state[key] = []
    state['unknown_code'] = None
    state['write_violation'] = None
    state['expect_backend_ret'] = None
    state['expect_load_ret'] = None
    state['in_backend'] = False
    state['in_load'] = False
    case_hooks = []

    def add_hook(h):
        case_hooks.append(h)
        return h

    def on_guard(uc_, address, size_, user):
        a = address & 0xFFFFFFFF
        if pe.image_base <= a < pe.image_base + pe.size_image:
            pass
        elif a == SENTINEL:
            pass
        elif a in state['allowed_code']:
            pass
        else:
            state['unknown_code'] = {'eip': a, 'case': case['id']}
            raise RuntimeError('unexpected guest code at %#x in %s' % (a, case['id']))
        if state['in_backend'] and state['expect_backend_ret'] is not None and a == state['expect_backend_ret']:
            esp = _reg(uc_, UC_X86_REG_ESP)
            eax = _reg(uc_, UC_X86_REG_EAX)
            entry = state['backend_entries'][-1] if state['backend_entries'] else None
            state['backend_returns'].append({
                'case': case['id'], 'eip': a, 'eax': eax, 'esp': esp,
                'expected_esp': None if entry is None else (entry['esp'] + 0x18) & 0xFFFFFFFF,
                'ret14_math_ok': bool(entry is not None and esp == ((entry['esp'] + 0x18) & 0xFFFFFFFF)),
            })
            state['in_backend'] = False
            state['expect_backend_ret'] = None
        if state['in_load'] and state['expect_load_ret'] is not None and a == state['expect_load_ret']:
            esp = _reg(uc_, UC_X86_REG_ESP)
            eax = _reg(uc_, UC_X86_REG_EAX)
            entry = state['load_calls'][-1] if state['load_calls'] else None
            state['load_returns'].append({
                'case': case['id'], 'eip': a, 'eax': eax, 'esp': esp,
                'expected_esp': None if entry is None else (entry['esp'] + 0x14) & 0xFFFFFFFF,
                'ret10_math_ok': bool(entry is not None and esp == ((entry['esp'] + 0x14) & 0xFFFFFFFF)),
            })
            state['in_load'] = False
            state['expect_load_ret'] = None

    def on_write(uc_, access, address, size_, value, user):
        a = address & 0xFFFFFFFF
        s = int(size_)
        if SEH_HEAD <= a and a + s <= SEH_HEAD + SEH_HEAD_SIZE:
            state['seh_writes'].append({'case': case['id'], 'addr': a, 'size': s,
                                        'value': value & 0xFFFFFFFF})
            return
        if pe.image_base <= a < pe.image_base + pe.size_image:
            state['write_violation'] = {'addr': a, 'size': s, 'case': case['id'], 'reason': 'pe'}
            raise RuntimeError('guest write to PE at %#x' % a)
        if STACK_START <= a and a + s <= STACK_END:
            return
        if DATA_START <= a and a + s <= DATA_END + 1:
            return
        state['write_violation'] = {'addr': a, 'size': s, 'case': case['id'], 'reason': 'outside'}
        raise RuntimeError('guest write outside controlled memory at %#x' % a)

    def on_read_resource(uc_, access, address, size_, value, user):
        state['resource_reads'].append({'case': case['id'], 'addr': address & 0xFFFFFFFF,
                                        'size': int(size_), 'value': value & 0xFFFFFFFF})

    def on_seh_read(uc_, access, address, size_, value, user):
        state['seh_reads'].append({'case': case['id'], 'addr': address & 0xFFFFFFFF,
                                   'size': int(size_), 'value': value & 0xFFFFFFFF})

    def on_wrapper(uc_, address, size_, user):
        before = _reg(uc_, UC_X86_REG_ECX)
        seeded = (INCOMING_ECX_MARKER & 0xFFFFFF00) | (before & 0xFF)
        uc_.reg_write(UC_X86_REG_ECX, seeded)
        state['wrapper_entries'].append({'case': case['id'], 'ecx_before': before, 'ecx_seeded': seeded})

    def on_backend_entry(uc_, address, size_, user):
        esp = _reg(uc_, UC_X86_REG_ESP)
        ecx = _reg(uc_, UC_X86_REG_ECX)
        ret = _u32(uc_, esp)
        args = [_u32(uc_, esp + 4 + 4 * i) for i in range(5)]
        state['backend_entries'].append({
            'case': case['id'], 'backend': case['backend'], 'esp': esp, 'ecx': ecx,
            'ret': ret, 'args': args, 'arg_widths': [4, 4, 4, 4, 4],
            'outslot': args[0], 'name': args[1], 'arg3': args[2], 'arg4': args[3],
            'flag_full': args[4], 'flag_low8': args[4] & 0xFF, 'ecx_low8': ecx & 0xFF,
            'ecx_high': ecx & 0xFFFFFF00,
        })
        state['expect_backend_ret'] = ret
        state['in_backend'] = True

    def on_ctor_entry(uc_, address, size_, user):
        esp = _reg(uc_, UC_X86_REG_ESP)
        ecx = _reg(uc_, UC_X86_REG_ECX)
        ret = _u32(uc_, esp)
        state['ctor_entries'].append({'case': case['id'], 'esp': esp, 'ecx': ecx,
                                      'ret': ret, 'stack': _words(uc_, esp, 5)})

    def on_base_entry(uc_, address, size_, user):
        esp = _reg(uc_, UC_X86_REG_ESP)
        ecx = _reg(uc_, UC_X86_REG_ECX)
        ret = _u32(uc_, esp)
        state['base_entries'].append({'case': case['id'], 'esp': esp, 'ecx': ecx,
                                      'ret': ret, 'stack': _words(uc_, esp, 4)})

    def on_alloc(uc_, address, size_, user):
        esp = _reg(uc_, UC_X86_REG_ESP)
        ret = _u32(uc_, esp)
        sz = _u32(uc_, esp + 4)
        ptr = None
        if sz == 0:
            ptr = 0
        elif sz == OBJ_SIZE:
            ptr = 0 if case['alloc_mode'] == 'null88' else OBJ
        elif sz == NODE_SIZE:
            ptr = NODE
        else:
            if sz > 0x100000:
                raise RuntimeError('allocator size too large %#x' % sz)
            cur = state['heap_cursor']
            cur = (cur + 7) & 0xFFFFFFF8
            end = cur + sz
            if end > AUX_HEAP_END:
                raise RuntimeError('aux heap exhausted size %#x' % sz)
            ptr = cur
            state['heap_cursor'] = end
        if ptr:
            uc_.mem_write(ptr, bytes(sz))
        state['alloc_calls'].append({
            'case': case['id'], 'index': len(state['alloc_calls']), 'size': sz,
            'returned': ptr, 'caller_esp': esp, 'ret': ret,
            'esp_after': (esp + 4) & 0xFFFFFFFF, 'mode': case['alloc_mode'],
        })
        _simulate_return(uc_, ret, 0, ptr)

    def on_load_actual(uc_, address, size_, user):
        esp = _reg(uc_, UC_X86_REG_ESP)
        ecx = _reg(uc_, UC_X86_REG_ECX)
        ret = _u32(uc_, esp)
        args = [_u32(uc_, esp + 4 + 4 * i) for i in range(4)]
        state['load_calls'].append({
            'case': case['id'], 'intercepted': False, 'load': case['load'],
            'esp': esp, 'ecx': ecx, 'ret': ret, 'args': args,
            'arg_widths': [4, 4, 4, 4], 'name': args[0], 'arg3': args[1],
            'arg4': args[2], 'flag_full': args[3], 'flag_low8': args[3] & 0xFF,
            'this_obj': ecx,
        })
        state['expect_load_ret'] = ret
        state['in_load'] = True

    def on_load_intercept(uc_, address, size_, user):
        esp = _reg(uc_, UC_X86_REG_ESP)
        ecx = _reg(uc_, UC_X86_REG_ECX)
        ret = _u32(uc_, esp)
        args = [_u32(uc_, esp + 4 + 4 * i) for i in range(4)]
        rv = case['load_return'] & 0xFFFFFFFF
        state['load_calls'].append({
            'case': case['id'], 'intercepted': True, 'load': case['load'],
            'esp': esp, 'ecx': ecx, 'ret': ret, 'args': args,
            'arg_widths': [4, 4, 4, 4], 'name': args[0], 'arg3': args[1],
            'arg4': args[2], 'flag_full': args[3], 'flag_low8': args[3] & 0xFF,
            'this_obj': ecx, 'return_value': rv,
            'esp_after': (esp + 0x14) & 0xFFFFFFFF,
        })
        _simulate_return(uc_, ret, 0x10, rv)

    def make_vtable_hook(slot_name, target, retval, pop_bytes):
        def cb(uc_, address, size_, user):
            esp = _reg(uc_, UC_X86_REG_ESP)
            ecx = _reg(uc_, UC_X86_REG_ECX)
            ret = _u32(uc_, esp)
            args = [_u32(uc_, esp + 4 + 4 * i) for i in range(4)]
            state['vtable_calls'].append({
                'case': case['id'], 'slot': slot_name, 'target': target,
                'esp': esp, 'ecx': ecx, 'ret': ret, 'args': args,
                'arg_widths': [4, 4, 4, 4], 'this_obj': ecx, 'arg1': args[0],
                'return_value': retval & 0xFFFFFFFF, 'pop_bytes': pop_bytes,
                'esp_after': (esp + 4 + pop_bytes) & 0xFFFFFFFF,
            })
            _simulate_return(uc_, ret, pop_bytes, retval)
        return cb

    raw_eax = None
    error = None
    try:
        target0 = vtable_targets[0][1]
        target54 = vtable_targets[1][1]
        if target0 and target54 and target0 == target54:
            raise RuntimeError('vtable+0 and vtable+54 share target; ambiguous fail-closed')
        add_hook(uc.hook_add(UC_HOOK_CODE, on_guard))
        add_hook(uc.hook_add(UC_HOOK_MEM_WRITE, on_write))
        add_hook(uc.hook_add(UC_HOOK_MEM_READ, on_read_resource, begin=RESOURCE_GLOBAL, end=RESOURCE_GLOBAL + 3))
        add_hook(uc.hook_add(UC_HOOK_MEM_READ, on_seh_read, begin=SEH_HEAD, end=SEH_HEAD + SEH_HEAD_SIZE - 1))
        add_hook(uc.hook_add(UC_HOOK_CODE, on_wrapper, begin=case['wrapper'], end=case['wrapper']))
        add_hook(uc.hook_add(UC_HOOK_CODE, on_backend_entry, begin=case['backend'], end=case['backend']))
        add_hook(uc.hook_add(UC_HOOK_CODE, on_ctor_entry, begin=CTOR, end=CTOR))
        add_hook(uc.hook_add(UC_HOOK_CODE, on_base_entry, begin=BASE_CTOR, end=BASE_CTOR))
        add_hook(uc.hook_add(UC_HOOK_CODE, on_alloc, begin=ALLOC, end=ALLOC))
        if case['load_mode'] == 'actual':
            add_hook(uc.hook_add(UC_HOOK_CODE, on_load_actual, begin=case['load'], end=case['load']))
        else:
            add_hook(uc.hook_add(UC_HOOK_CODE, on_load_intercept, begin=case['load'], end=case['load']))
        for slot_name, target in vtable_targets:
            if target:
                add_hook(uc.hook_add(UC_HOOK_CODE, make_vtable_hook(slot_name, target, 0, 4), begin=target, end=target))
        raw_eax = invoke_cdecl(uc, case['wrapper'], [FRAME], count=2000000, timeout=5000000) & 0xFFFFFFFF
    except Exception as exc:
        error = '%s: %s' % (type(exc).__name__, exc)
    finally:
        for h in case_hooks:
            try:
                uc.hook_del(h)
            except Exception:
                pass

    helper_eip = _reg(uc, UC_X86_REG_EIP)
    helper_esp = _reg(uc, UC_X86_REG_ESP)
    try:
        caller_slot = _u32(uc, STACK_ESP0 + 4)
    except Exception:
        caller_slot = None
    try:
        sentinel_word = _u32(uc, STACK_ESP0)
    except Exception:
        sentinel_word = None
    try:
        seh_after = _u32(uc, SEH_HEAD)
        seh_canary_after = _u32(uc, SEH_PAGE + SEH_CANARY_OFF)
    except Exception:
        seh_after = None
        seh_canary_after = None
    outslot_value = caller_slot
    obj_fields = None
    if state['alloc_calls'] and state['alloc_calls'][0]['returned'] == OBJ:
        obj_fields = _object_fields(uc, OBJ)

    manager_count = None
    sent_next = None
    sent_prev = None
    node_next = None
    node_prev = None
    node_plus8 = None
    try:
        manager_count = _u32(uc, MANAGER + MANAGER_COUNT_OFF)
        sent_next = _u32(uc, SENTINEL_NODE)
        sent_prev = _u32(uc, SENTINEL_NODE + 4)
        node_next = _u32(uc, NODE)
        node_prev = _u32(uc, NODE + 4)
        node_plus8 = _u32(uc, NODE + 8)
    except Exception:
        pass

    be = state['backend_entries'][0] if len(state['backend_entries']) == 1 else None
    br = state['backend_returns'][0] if len(state['backend_returns']) == 1 else None
    wr = state['wrapper_entries'][0] if len(state['wrapper_entries']) == 1 else None
    lc = state['load_calls'][0] if len(state['load_calls']) == 1 else None
    vc = state['vtable_calls']
    flag_full_expected = (INCOMING_ECX_MARKER & 0xFFFFFF00) | (FLAG_VALUE & 0xFF)
    expected_ctor = 0 if case['alloc_mode'] == 'null88' else 1
    expected_load = 0 if case['alloc_mode'] == 'null88' else 1
    checks = {
        'error_free': error is None,
        'wrapper_entry_count': len(state['wrapper_entries']) == 1,
        'wrapper_ecx_seeded_high': bool(wr and (wr['ecx_seeded'] & 0xFFFFFF00) == (INCOMING_ECX_MARKER & 0xFFFFFF00)),
        'backend_entry_count': len(state['backend_entries']) == 1,
        'backend_entry_ecx_manager': bool(be and be['ecx'] == MANAGER),
        'backend_entry_flag_full': bool(be and be['args'][4] == flag_full_expected),
        'backend_entry_flag_low8': bool(be and (be['args'][4] & 0xFF) == FLAG_VALUE),
        'backend_entry_args': bool(be and be['args'][0] == (STACK_ESP0 + 4)
                                   and be['args'][1] == NAME
                                   and be['args'][2] == 0
                                   and be['args'][3] == 0
                                   and be['args'][4] == flag_full_expected),
        'backend_arg_widths': bool(be and be['arg_widths'] == [4, 4, 4, 4, 4]),
        'backend_ret14_esp': bool(br and br['ret14_math_ok']),
        'backend_eax_exact': bool(br and br['eax'] == case['expected_backend_eax']),
        'seh_head_restored': seh_after == SEH_INITIAL,
        'seh_canary_intact': seh_canary_after == SEH_CANARY,
        'seh_read_seen': True if not be else (len(state['seh_reads']) >= 1),
        'seh_write_seen': True if not be else (len(state['seh_writes']) >= 1),
        'seh_writes_only_head': all(w['addr'] >= SEH_HEAD and w['addr'] + w['size'] <= SEH_HEAD + SEH_HEAD_SIZE
                                    for w in state['seh_writes']),
        'seh_restore_write': True if not be else bool(
            state['seh_writes'] and (state['seh_writes'][-1]['value'] & 0xFFFFFFFF) == SEH_INITIAL),
        'alloc_first_88': bool(state['alloc_calls'] and state['alloc_calls'][0]['size'] == OBJ_SIZE),
        'alloc_first_return': bool(state['alloc_calls'] and (
            state['alloc_calls'][0]['returned'] == (0 if case['alloc_mode'] == 'null88' else OBJ))),
        'alloc_node_exact': bool(
            (case['expect_list'] and any(r['size'] == NODE_SIZE and r['returned'] == NODE for r in state['alloc_calls']))
            or (not case['expect_list'] and not any(r['size'] == NODE_SIZE for r in state['alloc_calls']))
        ),
        'ctor_count': len(state['ctor_entries']) == expected_ctor,
        'base_count': (len(state['base_entries']) >= 1) if expected_ctor else (len(state['base_entries']) == 0),
        'object_fields': True if expected_ctor == 0 else bool(
            obj_fields is not None
            and obj_fields['vtable'] == VTABLE
            and obj_fields['plus4C'] == 0
            and obj_fields['plus50'] == 0
            and obj_fields['plus51'] == 0
            and obj_fields['plus54'] == 0
            and obj_fields['plus58'] == 0
            and obj_fields['plus5C'] == 0
            and obj_fields['plus60'] == 0
            and obj_fields['plus64'] == 0
        ),
        'load_count': len(state['load_calls']) == expected_load,
        'load_mode_exact': bool(
            (case['load_mode'] == 'actual' and expected_load == 1 and lc is not None and lc['intercepted'] is False)
            or (case['load_mode'] == 'intercept' and expected_load == 1 and lc is not None and lc['intercepted'] is True
                and lc['return_value'] == case['load_return'])
            or (expected_load == 0)
        ),
        'load_args': True if expected_load == 0 else bool(
            lc is not None and lc['this_obj'] == OBJ and lc['name'] == NAME
            and lc['arg3'] == 0 and lc['arg4'] == 0
            and lc['flag_full'] == flag_full_expected
            and (lc['flag_full'] & 0xFF) == FLAG_VALUE
            and lc['arg_widths'] == [4, 4, 4, 4]
        ),
        'load_return_exact': True if expected_load == 0 else bool(
            (case['load_mode'] == 'actual' and len(state['load_returns']) == 1
             and state['load_returns'][0]['eax'] == 1)
            or (case['load_mode'] == 'intercept' and lc is not None and lc['return_value'] == case['load_return'])
        ),
        'load_ret10_esp': True if expected_load == 0 else bool(
            (case['load_mode'] == 'actual' and len(state['load_returns']) == 1
             and state['load_returns'][0]['ret10_math_ok'])
            or (case['load_mode'] == 'intercept' and lc is not None
                and lc['esp_after'] == ((lc['esp'] + 0x14) & 0xFFFFFFFF))
        ),
        'vtable_slots_exact': [c['slot'] for c in vc] == case['expected_vtable'],
        'vtable_this': all(c['this_obj'] == OBJ for c in vc),
        'vtable_returns': all(c['return_value'] == 0 for c in vc),
        'vtable_stack_cleanup': all(c['esp_after'] == ((c['esp'] + 8) & 0xFFFFFFFF) for c in vc),
        'vtable_54_arg': True if 'vtable+54' not in case['expected_vtable'] else bool(
            vc and vc[0]['arg1'] == MANAGER_ARG),
        'outslot_exact': outslot_value == case['expected_outslot'],
        'wrapper_eax_outslot': bool(raw_eax is not None and raw_eax == outslot_value),
        'wrapper_cdecl_ret': helper_esp == (STACK_ESP0 + 4) and helper_eip == SENTINEL,
        'caller_arg_slot': caller_slot == outslot_value and sentinel_word == SENTINEL,
        'manager_count': manager_count == case['expect_count'],
        'list_links': bool(
            (case['expect_list'] and sent_next == NODE and sent_prev == NODE
             and node_next == SENTINEL_NODE and node_prev == SENTINEL_NODE)
            or (not case['expect_list'] and sent_next == SENTINEL_NODE and sent_prev == SENTINEL_NODE)
        ),
        'pe_write_guard': state['write_violation'] is None,
        'unknown_code_free': state['unknown_code'] is None,
    }
    ok = all(checks.values())
    return {
        'case_id': case['id'],
        'backend': case['backend'],
        'wrapper': case['wrapper'],
        'load': case['load'],
        'alloc_mode': case['alloc_mode'],
        'load_mode': case['load_mode'],
        'proof_scope': case['proof'],
        'expected_backend_eax': case['expected_backend_eax'],
        'expected_backend_ecx': MANAGER,
        'expected_flag_full': flag_full_expected,
        'expected_outslot': case['expected_outslot'],
        'raw_wrapper_eax': raw_eax,
        'outslot_value': outslot_value,
        'caller_slot': caller_slot,
        'seh': {'initial': SEH_INITIAL, 'after': seh_after,
                'canary_after': seh_canary_after,
                'reads': state['seh_reads'], 'writes': state['seh_writes']},
        'load_stub_is_not_decoder': case['load_mode'] == 'intercept',
        'load_stub_scope': ('intercept return only; proves factory/lifetime, 0xC node links, '
                            'manager+260 count, outslot and return; not LPK/ELG decode')
                           if case['load_mode'] == 'intercept' else None,
        'helper_eip': helper_eip,
        'helper_esp': helper_esp,
        'error': error,
        'backend_entries': state['backend_entries'],
        'backend_returns': state['backend_returns'],
        'alloc_calls': state['alloc_calls'],
        'load_calls': state['load_calls'],
        'load_returns': state['load_returns'],
        'ctor_entries': state['ctor_entries'],
        'base_entries': state['base_entries'],
        'vtable_calls': state['vtable_calls'],
        'resource_reads': state['resource_reads'],
        'object_fields': obj_fields,
        'manager': {'count_after': manager_count, 'sentinel_next': sent_next,
                    'sentinel_prev': sent_prev, 'node_next': node_next,
                    'node_prev': node_prev, 'node_plus8': node_plus8},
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
    state['allowed_code'] = set()
    if _overlap(DATA_START, DATA_SIZE, pe.image_base, pe.size_image):
        raise RuntimeError('synthetic data overlaps PE')
    if _overlap(SEH_PAGE, SEH_PAGE_SIZE, pe.image_base, pe.size_image):
        raise RuntimeError('low SEH page overlaps PE')
    if _overlap(SEH_PAGE, SEH_PAGE_SIZE, DATA_START, DATA_SIZE):
        raise RuntimeError('low SEH page overlaps synthetic data')
    try:
        uc.mem_map(SEH_PAGE, SEH_PAGE_SIZE, 3)
    except UcError:
        bytes(uc.mem_read(SEH_HEAD, 1))
    uc.mem_write(SEH_HEAD, struct.pack('<I', SEH_INITIAL))
    uc.mem_write(SEH_PAGE + SEH_CANARY_OFF, struct.pack('<I', SEH_CANARY))
    uc.mem_map(DATA_START, DATA_SIZE)
    pristine_pe = bytes(uc.mem_read(pe.image_base, pe.size_image))
    pristine_sha = _sha_bytes(pristine_pe)
    seeds = []
    for va, data in ((MANAGER_GLOBAL, struct.pack('<I', MANAGER)),
                     (RESOURCE_GLOBAL, struct.pack('<I', 0))):
        if not (pe.image_base <= va < pe.image_base + pe.size_image):
            raise RuntimeError('seed global outside PE: %#x' % va)
        before = bytes(uc.mem_read(va, len(data)))
        uc.mem_write(va, data)
        after = bytes(uc.mem_read(va, len(data)))
        seeds.append({'va': va, 'width': len(data), 'before': before.hex(),
                      'after': after.hex(), 'changed': before != after})
    baseline_bytes = bytes(uc.mem_read(pe.image_base, pe.size_image))
    baseline_sha = _sha_bytes(baseline_bytes)
    slot0 = _u32(uc, VTABLE)
    slot54 = _u32(uc, VTABLE + 0x54)
    _ensure_code_target(uc, pe, slot0, state)
    _ensure_code_target(uc, pe, slot54, state)
    vtable_targets = (('vtable+0', slot0), ('vtable+54', slot54))
    disassembly = {
        'wrapper_A': _disasm_window(uc, pe, WRAPPER_A),
        'wrapper_B': _disasm_window(uc, pe, WRAPPER_B),
        'backend_A': _disasm_window(uc, pe, BACKEND_A),
        'backend_B': _disasm_window(uc, pe, BACKEND_B),
        'constructor': _disasm_window(uc, pe, CTOR),
        'base_constructor': _disasm_window(uc, pe, BASE_CTOR),
        'load_A': _disasm_window(uc, pe, LOAD_A),
        'load_B': _disasm_window(uc, pe, LOAD_B),
        'vtable_0': _disasm_window(uc, pe, slot0),
        'vtable_54': _disasm_window(uc, pe, slot54),
    }
    rows = []
    for case in make_cases():
        state['case'] = case['id']
        try:
            rows.append(_run_case(uc, pe, case, state, vtable_targets))
        except Exception as exc:
            rows.append({
                'case_id': case['id'], 'error': '%s: %s' % (type(exc).__name__, exc),
                'checks': {'error_free': False}, 'ok': False,
                'backend': case['backend'], 'wrapper': case['wrapper'], 'load': case['load'],
            })
    after_bytes = bytes(uc.mem_read(pe.image_base, pe.size_image))
    after_sha = _sha_bytes(after_bytes)
    diffs = _diff_ranges(baseline_bytes, after_bytes, pe.image_base)
    original_after = _sha_file(EXE)
    pe_ok = after_bytes == baseline_bytes
    original_ok = original_after == original_before == EXE_SHA256
    all_rows = all(r.get('ok') for r in rows)

    def group_ok(suffix):
        sel = [r for r in rows if r.get('case_id', '').endswith(suffix)]
        return bool(sel) and all(r.get('ok') for r in sel)

    summary = {
        'schema': SCHEMA,
        'issue': 'd108-native-image-factory-lifetime-20261023-01',
        'source_sha256': EXE_SHA256,
        'original_file_sha256_before': original_before,
        'original_file_sha256_after': original_after,
        'original_file_unchanged': original_ok,
        'pe_data_sha256': pe_data_before,
        'mapped_pe_pristine_sha256': pristine_sha,
        'baseline_seeds': seeds,
        'mapped_pe_baseline_sha256': baseline_sha,
        'mapped_pe_after_sha256': after_sha,
        'pe_image_unchanged_after_baseline': pe_ok,
        'unexpected_pe_diffs': diffs,
        'vtable': {'address': VTABLE, 'slot0': slot0, 'slot54': slot54},
        'disassembly': disassembly,
        'case_ids': [c['id'] for c in make_cases()],
        'observed_case_ids': [r.get('case_id') for r in rows],
        'all_cases_ok': all_rows,
        'seh_head_restored_all_cases': all((r.get('checks') or {}).get('seh_head_restored') for r in rows),
        'alloc_null_branch': group_ok('-alloc-null'),
        'actual_resource_null': group_ok('-actual-resource-null'),
        'factory_controlled_error': group_ok('-controlled-load-error'),
        'factory_controlled_success': group_ok('-controlled-load-success'),
        'actual_decode_success': False,
        'render_decode_claimed': False,
        'backend_actual_executed': True,
        'constructor_actual_executed': any(r.get('ctor_entries') for r in rows),
        'base_constructor_actual_executed': any(r.get('base_entries') for r in rows),
        'allocator_model': {'cdecl_alloc_va': ALLOC, 'object_size': OBJ_SIZE,
                            'node_size': NODE_SIZE, 'aux_heap': [AUX_HEAP_BASE, AUX_HEAP_END]},
        'seh_model': {'fs_base': 0, 'page': [SEH_PAGE, SEH_PAGE + SEH_PAGE_SIZE],
                      'head': SEH_HEAD, 'head_width': SEH_HEAD_SIZE,
                      'initial_head': SEH_INITIAL, 'writable_range': [SEH_HEAD, SEH_HEAD + SEH_HEAD_SIZE],
                      'canary': [SEH_PAGE + SEH_CANARY_OFF, SEH_CANARY]},
        'controlled_load_success_scope': ('stub return only: factory construction, 0xC double-linked node, '
                                          'manager+260 count, outslot and return; not real LPK/ELG decoder'),
        'static_load_request_formats': {'0x454340': '32bpp request (static known)',
                                        '0x454630': '8bpp request (static known)',
                                        'rgba_unified': False},
        'substitution_scope': {
            'actual_wrappers': [WRAPPER_A, WRAPPER_B],
            'actual_backends': [BACKEND_A, BACKEND_B],
            'actual_constructor': CTOR,
            'actual_base_constructor': BASE_CTOR,
            'actual_loader_in_resource_null': [LOAD_A, LOAD_B],
            'intercepted_allocator': ALLOC,
            'intercepted_loader_for_controlled_cases': True,
            'intercepted_vtable_0_and_54_numeric': True,
            'synthetic_low_seh_page': [SEH_PAGE, SEH_PAGE + SEH_PAGE_SIZE],
            'synthetic_seh_head_initial': SEH_INITIAL,
            'vtable_actual_destructor_executed': False,
            'list_alloc_null_checked': False,
            'actual_decode_claimed': False,
            'factory_controlled_success_only': True,
        },
        'os_execution': False,
        'original_pe_launched': False,
        'original_dll_loaded': False,
        'unicorn_guest_only': True,
        'capstone_local_readonly_decode': Cs is not None,
        'unverified': [
            'the original EXE/DLL were never launched or loaded by the OS; only the read-only PE image was emulated as a Unicorn x86 guest',
            'the low fs:[0] SEH page is a minimal synthetic guest page, not the original OS TEB/SEH state',
            'actual successful resource load was not run; controlled load error/success use explicit guest hooks and prove factory/lifetime only',
            'controlled load success is a stub return, not a real LPK/ELG decoder; it proves factory construction, the 0x0C double-linked node, manager+0x260 count, outslot and return only',
            'static loader request formats remain 0x454340=32bpp and 0x454630=8bpp; no RGBA unification was applied',
            'vtable+0 and vtable+54 are numeric hooks, not the original destructor or original virtual method',
            'the original list allocator NULL path is not actively exercised because the original has no check',
            'constructor/base are run as real PE guest code only as far as they remain inside controlled PE/guest code; unknown code stops fail-closed',
            'no renderer, decoder, audio, full game state or whole-cascade fidelity is claimed',
            'capstone, when available, is used only for local read-only decode of the pinned PE image',
        ],
        'passed': bool(all_rows and pe_ok and original_ok),
    }
    (stage / 'native-results.json').write_text(
        json.dumps({'schema': SCHEMA, 'source_sha256': EXE_SHA256, 'summary': summary, 'cases': rows},
                   ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    (stage / 'native-summary.json').write_text(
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
        'eip': eip,
        'source_sha256': state.get('source_sha256'),
        'traceback': traceback.format_exc()[-4000:],
        'os_execution': False,
        'original_pe_launched': False,
        'original_dll_loaded': False,
        'fresh_failure_receipt': True,
    }
    (stage / 'failure.json').write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')


def parse_args(argv):
    ap = argparse.ArgumentParser(description='D108 native image factory lifecycle verifier')
    ap.add_argument('--out', required=True, help='fresh absolute d108-* stage under 临时/ or 子代理工作区/')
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

    if not (under(stage, workspace / '临时') or under(stage, workspace / '子代理工作区')):
        raise SystemExit('stage must be under 临时/ or 子代理工作区/')
    if not stage.name.startswith('d108-'):
        raise SystemExit('stage basename must start with d108-')
    if stage.exists():
        raise SystemExit('stage already exists: %s' % stage)
    if not stage.parent.is_dir():
        raise SystemExit('stage parent must exist: %s' % stage.parent)
    return stage


def main(argv=None):
    args = parse_args(sys.argv[1:] if argv is None else argv)
    stage = guard_stage(args.out)
    stage.mkdir(exist_ok=False)
    state = {'uc': None, 'case': None, 'source_sha256': EXE_SHA256}
    try:
        summary = run(stage, state)
    except BaseException as exc:
        failure_receipt(stage, exc, state)
        return 1
    print(json.dumps(summary, ensure_ascii=False, separators=(',', ':')), flush=True)
    return 0 if summary['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
