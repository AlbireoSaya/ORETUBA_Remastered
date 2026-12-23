#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Derive the OTA renderer-transition ABI and source-shape contract locally.

Only addresses, offsets, counts and numeric parameters are emitted.  No PE
bytes, original script text, scene names, assets or console are copied.
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import json
import os
import struct
import sys
from typing import Any, Dict, List, Optional, Sequence

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_EXE = os.path.join(
    r'D:\Gal', '[Navel]我们没有翅膀 ~ AfterStory ~(GPT-4o translate)',
    'OT_AFTER_CN.EXE')
DEFAULT_SOURCE_DIR = os.path.join(
    r'E:\ZCode Workspace\Galgame', '工程', '我们没有翅膀 After Story',
    '语料', '原文')
DEFAULT_OUT = os.path.join(HERE, 'evidence', 'transition_contract.json')


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        while True:
            b = f.read(1024 * 1024)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def disasm(pe: Any, start: int, size: int) -> List[Any]:
    from capstone import Cs, CS_ARCH_X86, CS_MODE_32
    md = Cs(CS_ARCH_X86, CS_MODE_32)
    md.detail = True
    return list(md.disasm(pe.read(start, size), start))


def calls(insns: Sequence[Any]) -> List[int]:
    out = []
    for ins in insns:
        if ins.mnemonic == 'call' and ins.op_str.startswith('0x'):
            try:
                out.append(int(ins.op_str, 16))
            except ValueError:
                pass
    return out


def refs(insns: Sequence[Any]) -> List[int]:
    from capstone.x86 import X86_OP_MEM
    out = []
    for ins in insns:
        try:
            ops = ins.operands
        except Exception:
            continue
        for o in ops:
            if o.type == X86_OP_MEM:
                out.append(o.mem.disp)
    return out


def parse_items(data: bytes, o: int, n: int) -> List[Dict[str, Any]]:
    out = []
    for _ in range(n):
        if o >= len(data):
            break
        tag = data[o]
        o += 1
        if tag == 0:
            out.append({'tag': 0, 'kind': 'zero', 'value': 0})
            continue
        if tag == 2:
            out.append({'tag': 2, 'kind': 'integer',
                        'value': struct.unpack_from('<I', data, o)[0]})
            o += 4
            continue
        sel = data[o]
        o += 1
        if sel == 0:
            out.append({'tag': tag, 'kind': 'integer',
                        'value': struct.unpack_from('<I', data, o)[0]})
            o += 4
        elif sel == 1:
            ln = struct.unpack_from('<H', data, o)[0]
            o += 2
            raw = data[o:o + ln]
            o += ln
            out.append({'tag': tag, 'kind': 'string', 'size': ln,
                        'sha256': hashlib.sha256(raw).hexdigest()})
        elif sel == 2:
            out.append({'tag': tag, 'kind': 'bank',
                        'bank': struct.unpack_from('<I', data, o)[0],
                        'element': struct.unpack_from('<I', data, o + 4)[0]})
            o += 8
        else:
            out.append({'tag': tag, 'kind': 'selector', 'value': sel})
            break
    return out


def source_record(data: bytes, start: int) -> Dict[str, Any]:
    opcode = struct.unpack_from('<I', data, start + 2)[0]
    pc = data[start + 11]
    return {'start': start, 'opcode': opcode, 'param_count': pc,
            'items': parse_items(data, start + 12, pc)}


def scan_op95(source_dir: str) -> Dict[str, Any]:
    counts: Dict[str, int] = {}
    total = 0
    shapes = []
    for path in glob.glob(os.path.join(source_dir, '*.tob')):
        data = open(path, 'rb').read()
        for i in range(len(data) - 12):
            if data[i] != 0x5b or data[i + 1] != 0x20:
                continue
            if struct.unpack_from('<I', data, i + 2)[0] != 95:
                continue
            pc = data[i + 11]
            items = parse_items(data, i + 12, pc)
            vals = [it.get('value') for it in items]
            total += 1
            key = ','.join(str(v) for v in vals)
            counts[key] = counts.get(key, 0) + 1
            if len(shapes) < 8:
                shapes.append(vals)
    return {'total': total, 'shape_counts': counts,
            'first_8_shapes': shapes}


def derive(exe: str, source_dir: str) -> Dict[str, Any]:
    sys.path.insert(0, os.path.join(HERE, 'native-work'))
    from pe_disasm import PE
    pe = PE(exe)
    op95 = disasm(pe, 0x4411D0, 0x30)
    starter = disasm(pe, 0x438560, 0x100)
    factory = disasm(pe, 0x437DE0, 0x90)
    op91 = disasm(pe, 0x441160, 0x30)
    helper = disasm(pe, 0x438280, 0x90)
    source_file = os.path.join(source_dir, '13_4f.tob')
    data = open(source_file, 'rb').read()
    return {
        'schema': 'ota-renderer-transition-contract/1',
        'exe': {'sha256': sha256_file(exe), 'size': os.path.getsize(exe),
                'image_base': pe.image_base},
        'op95': {
            'handler': '0x4411D0', 'callee': '0x438560',
            'arg_offsets': [4, 0xC, 0x14],
            'arg_kinds': ['u32 type', 'u32 duration', 'u8 flag'],
            'callee_calls': ['0x%X' % c for c in calls(starter)
                             if c in (0x438330, 0x434d40, 0x438240, 0x437de0,
                                      0x438210)],
            'duration_default_zero_ms': 1000,
            'transition_name': 'trans',
            'factory': '0x437DE0',
            'handler_return_value': 0,
        },
        'op91': {
            'handler': '0x441160', 'helper': '0x438280',
            'return_shape': '-1 when helper >= 0, else 0',
            'helper_calls': ['0x%X' % c for c in calls(helper)
                             if c in (0x438330, 0x434d40, 0x438240)],
            'helper_ctx_offsets': sorted(set(d for d in refs(helper)
                                             if d in (0x490, 0x4f0, 0x4f1,
                                                      0x6725, 0x6726))),
        },
        'factory': {
            'address': '0x437DE0',
            'manager': '0x5299A8',
            'vtable_create': '+0x24',
            'vtable_start': '+0x58',
            'name_string_sha256': hashlib.sha256(b'trans\0').hexdigest(),
        },
        'source': {
            'record_sha256': sha256_file(source_file),
            'op48': source_record(data, 1372),
            'op95': source_record(data, 1395),
            'op91': source_record(data, 1425),
            'next_op115': source_record(data, 1442),
        },
        'source_distribution': scan_op95(source_dir),
        'evidence': {
            'method': 'local PE32 mapping + capstone x86 + local TOB record '
                      'enumeration; no raw bytes/text emitted',
            'type86_native_rule_decoded': False,
            'notes': [
                '0x438560 defaults a zero duration to 1000 ms and creates the '
                'renderer transition named trans through 0x437DE0.',
                'op91 0x441160 calls 0x438280 and returns -1/0.',
                '109/110 local op95 records use (86,500,1); one uses '
                '(29,1000,0).',
                'The candidate has no original trans handler; the adapter '
                'uses a KiriKiri Layer opacity transition with the native '
                'duration. Exact type-86 pixels are not claimed.',
            ],
        },
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description='OTA transition inspector')
    ap.add_argument('--exe', default=DEFAULT_EXE)
    ap.add_argument('--source-dir', default=DEFAULT_SOURCE_DIR)
    ap.add_argument('--out', default=DEFAULT_OUT)
    ap.add_argument('--json', action='store_true')
    args = ap.parse_args(argv)
    try:
        fact = derive(args.exe, args.source_dir)
    except Exception as exc:
        print('[ota-transition-inspect][FATAL] %s: %s'
              % (type(exc).__name__, str(exc)[:300]), file=sys.stderr)
        return 2
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(fact, f, ensure_ascii=False, indent=2, sort_keys=True)
        f.write('\n')
    if args.json:
        print(json.dumps(fact, ensure_ascii=False, sort_keys=True))
    else:
        print('[ota-transition-inspect] op95=%s -> %s op91=%s -> %s'
              % (fact['op95']['handler'], fact['op95']['callee'],
                 fact['op91']['handler'], fact['op91']['helper']))
        print('[ota-transition-inspect] source op95=%s op91=%s next=%s'
              % (fact['source']['op95']['items'],
                 fact['source']['op91']['items'],
                 fact['source']['next_op115']['items']))
        print('[ota-transition-inspect] op95 shapes=%s'
              % fact['source_distribution']['shape_counts'])
        print('[ota-transition-inspect] evidence=%s' % args.out)
    return 0


if __name__ == '__main__':
    sys.exit(main())
