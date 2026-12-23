#!/usr/bin/env python3
# -*- coding: utf-8 -*-
'''r_audio_d109_selector0_native.py - RAudioD109418650 selector0 CPU verifier.

The read-only original PE is executed only as a Unicorn x86 guest. The
original 41D420 callee is never executed. UC_HOOK_CODE at its entry records
the guest ESP and three cdecl words, then performs a cdecl RET that pops only
the return address. The original wrapper performs add esp,12. No OS process,
DLL load, VM, player, timer, or PE patch is used.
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
from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EIP, UC_X86_REG_ESP

SCHEMA = 'r_audio_d109_selector0_native/1'
EXE = ROOT / '备份' / '我们没有翅膀R-安装介质' / 'SET_UP' / 'ORETUBAR.EXE'
EXE_SHA256 = 'b26795b15a5b8a1f58102d30dcd60ae2b04cd19a6a936cd7024f55993a8ebf33'
WRAPPER = 0x418650
STUB = 0x41D420
SP0 = 0x2008000
SENTINEL = 0x200F000
STACK_LO = 0x2000000
STACK_HI = 0x2010000
FRAME_REGION = 0x30000000
FRAME_SIZE = 0x1000
FRAME = FRAME_REGION + 0x100
GUARD = 0xA5
U32 = 0xFFFFFFFF
EXPECTED_STUB_ESP = SP0 - 20
W = Path(__file__).resolve().parent.parent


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


def build_cases():
    numbers = [99, 98, 0, 0xFFFFFFFF]
    params = [1500, 0, 0x80000000]
    flags = [0, 1, 2, 0x80000000]
    returns = [0, 1, 0xFFFFFFFF]
    actual = {(99, 1500, 1), (98, 1500, 1)}
    cases = []
    for number in numbers:
        for param in params:
            for flag in flags:
                for ret in returns:
                    cid = 'n%08x_p%08x_f%08x_r%08x' % (
                        number & U32, param & U32, flag & U32, ret & U32)
                    cases.append({
                        'id': cid,
                        'number': number & U32,
                        'param': param & U32,
                        'flag': flag & U32,
                        'flag_bool': 1 if flag != 0 else 0,
                        'callback_return': ret & U32,
                        'actual_d67_frame': (number, param, flag) in actual,
                    })
    return cases


def _python_contract_tests():
    out = {}

    def model(rd, wr, rb, handlerVA, framePtr, resourceBackend):
        if handlerVA != 0x418650:
            raise ValueError('handler')
        if not callable(rd):
            raise ValueError('rd')
        selector = rd(framePtr) & U32
        if selector != 0:
            raise ValueError('selector')
        flag_word = rd((framePtr + 12) & U32) & U32
        param2 = rd((framePtr + 8) & U32) & U32
        number = rd((framePtr + 4) & U32) & U32
        flag = 1 if flag_word != 0 else 0
        if not isinstance(resourceBackend, dict):
            raise ValueError('backend')
        cb = resourceBackend.get('invoke418650Selector0')
        if not callable(cb):
            raise ValueError('callback')
        return cb(number, param2, flag) & U32

    def make_rd(frame):
        mem = {0x3000: frame[0], 0x3004: frame[1], 0x3008: frame[2], 0x300C: frame[3]}
        reads = []

        def rd(addr):
            reads.append(addr)
            return mem.get(addr, 0)

        return rd, reads

    rd, reads = make_rd([0, 99, 1500, 1])
    calls = []

    def cb(n, p, f):
        calls.append((n, p, f))
        return 0xFFFFFFFF

    result = model(rd, None, None, 0x418650, 0x3000, {'invoke418650Selector0': cb})
    out['read_order'] = reads == [0x3000, 0x300C, 0x3008, 0x3004]
    out['callback_args'] = calls == [(99, 1500, 1)]
    out['u32_callback_return'] = result == 0xFFFFFFFF

    rd, reads = make_rd([0, 1, 2, 3])
    out['wrong_handler_no_read'] = False
    try:
        model(rd, None, None, 0x418651, 0x3000, {})
    except ValueError:
        out['wrong_handler_no_read'] = reads == []

    rd, reads = make_rd([1, 99, 1500, 1])
    out['wrong_selector_only_selector_read'] = False
    try:
        model(rd, None, None, 0x418650, 0x3000, {})
    except ValueError:
        out['wrong_selector_only_selector_read'] = reads == [0x3000]

    rd, reads = make_rd([0, 99, 1500, 1])
    out['missing_callback_after_four_reads'] = False
    try:
        model(rd, None, None, 0x418650, 0x3000, {})
    except ValueError:
        out['missing_callback_after_four_reads'] = reads == [0x3000, 0x300C, 0x3008, 0x3004]

    rd, reads = make_rd([0, 99, 1500, 1])
    out['nonfunction_callback_throws'] = False
    try:
        model(rd, None, None, 0x418650, 0x3000, {'invoke418650Selector0': 7})
    except ValueError:
        out['nonfunction_callback_throws'] = reads == [0x3000, 0x300C, 0x3008, 0x3004]

    out['ok'] = all(bool(v) for k, v in out.items() if k != 'ok')
    return out


def _run_case(uc, case, current, pe):
    current.update(
        armed=False,
        case=case['id'],
        reads=[],
        writes=[],
        stub_calls=[],
        stub_hits=0,
        callback_return=case['callback_return'] & U32,
    )
    _fill(uc, FRAME_REGION, FRAME_SIZE, GUARD)
    frame = struct.pack('<IIII', 0, case['number'] & U32, case['param'] & U32, case['flag'] & U32)
    uc.mem_write(FRAME, frame)
    frame_before = bytes(uc.mem_read(FRAME, 16))
    canary_before = bytes(uc.mem_read(FRAME - 16, 16)) + bytes(uc.mem_read(FRAME + 16, 16))
    current['armed'] = True
    try:
        actual_eax = invoke_cdecl(uc, WRAPPER, [FRAME], count=200000, timeout=1000000) & U32
    finally:
        current['armed'] = False
    eip_after = uc.reg_read(UC_X86_REG_EIP)
    esp_after = uc.reg_read(UC_X86_REG_ESP)
    stackarg_after = u32(uc, SP0 + 4)
    sentinel_word = u32(uc, SP0)
    frame_after = bytes(uc.mem_read(FRAME, 16))
    canary_after = bytes(uc.mem_read(FRAME - 16, 16)) + bytes(uc.mem_read(FRAME + 16, 16))
    stub_calls = current['stub_calls']
    stub = stub_calls[0] if len(stub_calls) == 1 else None
    expected_flag = 1 if (case['flag'] & U32) != 0 else 0
    actual_reads = [item['addr'] for item in current['reads']]
    expected_reads = [FRAME, FRAME + 12, FRAME + 8, FRAME + 4]
    checks = {
        'stub_hit_once': current['stub_hits'] == 1 and len(stub_calls) == 1,
        'stub_esp_exact': bool(stub is not None and stub['esp'] == EXPECTED_STUB_ESP),
        'stub_number_exact': bool(stub is not None and stub['number'] == (case['number'] & U32)),
        'stub_param2_exact': bool(stub is not None and stub['param2'] == (case['param'] & U32)),
        'stub_flag_exact': bool(stub is not None and stub['flag'] == expected_flag),
        'actual_eax_exact': actual_eax == (case['callback_return'] & U32),
        'read_order': actual_reads == expected_reads,
        'frame_unchanged': frame_after == frame_before,
        'frame_canaries_intact': canary_after == canary_before,
        'returned_to_sentinel': eip_after == SENTINEL,
        'caller_stackarg_retained': esp_after == SP0 + 4,
        'stackarg_memory_intact': stackarg_after == FRAME,
        'sentinel_word_intact': sentinel_word == SENTINEL,
        'no_forbidden_writes': not current['writes'],
        'pe_addresses_in_range': bool(
            pe.image_base <= WRAPPER < pe.image_base + pe.size_image
            and pe.image_base <= STUB < pe.image_base + pe.size_image),
    }
    checks['ok'] = all(bool(v) for k, v in checks.items() if k != 'ok')
    return {
        'case_id': case['id'],
        'number': hex(case['number'] & U32),
        'param2': hex(case['param'] & U32),
        'flag_word': hex(case['flag'] & U32),
        'flag_nonzero': expected_flag,
        'callback_return': hex(case['callback_return'] & U32),
        'actual_eax': hex(actual_eax),
        'actual_reads': [hex(x) for x in actual_reads],
        'stub_calls': [{
            'esp': hex(item['esp']),
            'return_addr': hex(item['return_addr']),
            'number': hex(item['number']),
            'param2': hex(item['param2']),
            'flag': hex(item['flag']),
        } for item in stub_calls],
        'writes': [{'addr': hex(w['addr']), 'size': w['size'], 'eip': hex(w['eip'])} for w in current['writes']],
        'eip_after': hex(eip_after),
        'esp_after': hex(esp_after),
        'stackarg_after': hex(stackarg_after),
        'sentinel_word_after': hex(sentinel_word),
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
    if not (pe.image_base <= WRAPPER < pe.image_base + pe.size_image):
        raise RuntimeError('wrapper outside PE image')
    if not (pe.image_base <= STUB < pe.image_base + pe.size_image):
        raise RuntimeError('stub outside PE image')
    uc = map_pe(pe)
    state['uc'] = uc
    state['source_sha256'] = original_before
    _require_region_covering(uc, STACK_LO, STACK_HI - STACK_LO, 'existing stack')
    if _overlap(FRAME_REGION, FRAME_SIZE, pe.image_base, pe.size_image):
        raise RuntimeError('synthetic frame region %#x overlaps original PE' % FRAME_REGION)
    uc.mem_map(FRAME_REGION, FRAME_SIZE, UC_PROT_ALL)
    _fill(uc, STACK_LO, STACK_HI - STACK_LO, GUARD)
    _fill(uc, FRAME_REGION, FRAME_SIZE, GUARD)
    pe_baseline = sha256_bytes(bytes(uc.mem_read(pe.image_base, pe.size_image)))
    current = {
        'armed': False,
        'case': None,
        'reads': [],
        'writes': [],
        'stub_calls': [],
        'stub_hits': 0,
        'callback_return': 0,
    }

    def on_read(uc_, access, addr, size, value, user):
        if not current['armed']:
            return
        if FRAME <= addr < FRAME + 16:
            current['reads'].append({'addr': addr, 'size': size, 'value': value & U32})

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

    def on_stub(uc_, addr, size, user):
        if not current['armed']:
            raise RuntimeError('stub entered while disarmed')
        if addr != STUB:
            return
        if current['stub_hits'] >= 1:
            raise RuntimeError('stub entered more than once in %s' % current['case'])
        current['stub_hits'] = 1
        esp = uc_.reg_read(UC_X86_REG_ESP)
        ret = u32(uc_, esp)
        current['stub_calls'].append({
            'addr': addr,
            'esp': esp,
            'return_addr': ret,
            'number': u32(uc_, (esp + 4) & U32),
            'param2': u32(uc_, (esp + 8) & U32),
            'flag': u32(uc_, (esp + 12) & U32),
        })
        uc_.reg_write(UC_X86_REG_EAX, current['callback_return'] & U32)
        uc_.reg_write(UC_X86_REG_EIP, ret)
        uc_.reg_write(UC_X86_REG_ESP, (esp + 4) & U32)

    read_hook = uc.hook_add(UC_HOOK_MEM_READ, on_read)
    write_hook = uc.hook_add(UC_HOOK_MEM_WRITE, on_write)
    stub_hook = uc.hook_add(UC_HOOK_CODE, on_stub, begin=STUB, end=STUB)
    cases = build_cases()
    rows = []
    try:
        for case in cases:
            state['case'] = case['id']
            rows.append(_run_case(uc, case, current, pe))
    finally:
        uc.hook_del(read_hook)
        uc.hook_del(write_hook)
        uc.hook_del(stub_hook)
    pe_after = sha256_bytes(bytes(uc.mem_read(pe.image_base, pe.size_image)))
    original_after = sha256_file(EXE)
    py = _python_contract_tests()
    expected_ids = [c['id'] for c in cases]
    observed_ids = [r['case_id'] for r in rows]
    cases_ok = all(r['ok'] for r in rows)
    actual_frames = [
        {
            'frame': [0, c['number'], c['param'], c['flag']],
            'callback_return': hex(c['callback_return']),
            'case_id': c['id'],
        } for c in cases if c['actual_d67_frame'] and c['callback_return'] == 0
    ]
    summary = {
        'schema': SCHEMA,
        'issue': 'ISSUE-20261011-02',
        'wrapper_va': hex(WRAPPER),
        'stub_va': hex(STUB),
        'expected_stub_esp': hex(EXPECTED_STUB_ESP),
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
        'all_cases_ok': cases_ok,
        'python_contract_tests': py,
        'actual_d67_frames': actual_frames,
        'cases': rows,
        'provenance': {
            'helper_modules': [
                'pe_min.PE',
                'lucifen_vm_micro.map_pe',
                'lucifen_cdecl_probe.invoke_cdecl',
            ],
            'new_pe_loader': False,
            'original_image_readonly': True,
            'synthetic_regions': [
                {'name': 'stack', 'addr': hex(STACK_LO), 'size': hex(STACK_HI - STACK_LO)},
                {'name': 'frame', 'addr': hex(FRAME_REGION), 'size': hex(FRAME_SIZE)},
            ],
            'stub_is_code_hook_not_pe_patch': True,
            'guest_41d420_never_executed': True,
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
        ),
        'unverified': [
            'the original EXE/DLL were never launched or loaded by the OS; only the read-only PE image was emulated as a Unicorn x86 guest',
            '41D420 was not executed; only its cdecl entry, three stack words and simulated RET were observed',
            'backend/codec/audio playback/scheduling semantics and the meaning of parameter 1500 are not proved',
            'the TJS module and fixture were prepared but not run; TJS/native GUI runtime remains pending',
            'full game state, rendering, Win7/Win10 OS behavior and four-version fidelity remain unverified',
        ],
    }
    (stage / 'native-summary.json').write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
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
    (stage / 'native-summary.json').write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    return data


def parse_args(argv):
    ap = argparse.ArgumentParser(description='RAudioD109418650 selector0 Unicorn verifier')
    ap.add_argument('--out', required=True, help='fresh absolute stage W/d109-*')
    return ap.parse_args(argv)


def guard_stage(literal):
    p = Path(literal)
    if not p.is_absolute():
        raise SystemExit('--out must be absolute')
    stage = p.resolve(strict=False)
    workspace = W.resolve(strict=False)
    try:
        stage.relative_to(workspace)
    except ValueError:
        raise SystemExit('--out must be under W')
    if not stage.name.startswith('d109-'):
        raise SystemExit('--out basename must start with d109-')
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
        if stage is None:
            print(json.dumps({'passed': False, 'error': '%s: %s' % (type(exc).__name__, exc)}, ensure_ascii=False), flush=True)
            return 2
        _failure(stage, exc, state)
        print(json.dumps({'passed': False, 'error': '%s: %s' % (type(exc).__name__, exc)}, ensure_ascii=False), flush=True)
        return 1
    print(json.dumps(summary, ensure_ascii=False), flush=True)
    return 0 if summary['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
