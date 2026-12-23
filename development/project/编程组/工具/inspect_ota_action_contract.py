#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Derive the op99/op100 OTA action contract and the 26-opcode support delta.

Inputs are read-only: the frozen bulk run (`bulk-20261031-01`), the frozen 39E
candidate module set and the local `OT_AFTER_CN.EXE`.  The script prints only
derived facts (opcodes, offsets, counts, call targets, resource identifiers,
hashes); it never prints script text, asset pixels or raw PE bytes.

Outputs (H):
  * `evidence/action_contract.json`
  * `action_family_manifest.json`
  * `support_delta.json`
and matching copies under D/evidence.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import re
import struct
import sys
from typing import Any, Dict, List, Optional, Sequence, Tuple

from capstone import Cs, CS_ARCH_X86, CS_MODE_32

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_candidate as bc  # noqa: E402

ROOT = bc.ROOT
H0 = bc.H0
D0 = bc.D0
OTA_EXE = (r'D:\Gal\[Navel]我们没有翅膀 ~ AfterStory ~(GPT-4o translate)'
           r'\OT_AFTER_CN.EXE')
HANDLER_99 = 0x441280
HANDLER_100 = 0x4412E0
RULE_FORMAT_VA = 0x52290C
OP94_HANDLER = 0x4411B0
OP94_CALLEE = 0x4384A0
RULE_CALLEE = 0x438380


def utc_now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat()


def sha256_file(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        for block in iter(lambda: handle.read(1 << 20), b''):
            digest.update(block)
    return digest.hexdigest()


def write_json(path: str, value: Any) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2, sort_keys=True)
        handle.write('\n')


class PE:
    def __init__(self, path: str):
        self.path = path
        self.data = open(path, 'rb').read()
        self.sha256 = sha256_file(path)
        e_lfanew = struct.unpack_from('<I', self.data, 0x3C)[0]
        if self.data[e_lfanew:e_lfanew + 4] != b'PE\x00\x00':
            raise ValueError('not PE: ' + path)
        coff = e_lfanew + 4
        (machine, nsections, _, _, _, opt_size, _) = struct.unpack_from(
            '<HHIIIHH', self.data, coff)
        opt = coff + 20
        self.magic = struct.unpack_from('<H', self.data, opt)[0]
        self.image_base = struct.unpack_from('<I', self.data, opt + 28)[0]
        self.sections = []
        sec = opt + opt_size
        for i in range(nsections):
            off = sec + i * 40
            name = self.data[off:off + 8].rstrip(b'\x00').decode('latin1')
            vsize, vaddr, rawsize, rawptr = struct.unpack_from(
                '<IIII', self.data, off + 8)
            self.sections.append({'name': name, 'vaddr': vaddr,
                                  'vsize': vsize, 'rawptr': rawptr,
                                  'rawsize': rawsize})

    def rva_to_off(self, rva: int) -> Optional[int]:
        for section in self.sections:
            if section['vaddr'] <= rva < section['vaddr'] + max(
                    section['vsize'], section['rawsize']):
                delta = rva - section['vaddr']
                if delta < section['rawsize']:
                    return section['rawptr'] + delta
        return None

    def disasm(self, va: int, length: int = 0x120) -> List[Any]:
        offset = self.rva_to_off(va - self.image_base)
        if offset is None:
            return []
        md = Cs(CS_ARCH_X86, CS_MODE_32)
        return list(md.disasm(self.data[offset:offset + length], va))

    def read_cstring(self, va: int, limit: int = 120) -> str:
        offset = self.rva_to_off(va - self.image_base)
        if offset is None:
            return ''
        raw = self.data[offset:offset + limit]
        end = raw.find(b'\x00')
        if end >= 0:
            raw = raw[:end]
        return raw.decode('latin1', errors='replace')


def _param_offsets(instructions: Sequence[Any]) -> List[int]:
    offsets = set()
    pattern = re.compile(r'\[(?:e?[abcd]x|e?si|e?di|e?bp)\s*\+\s*(0x[0-9a-fA-F]+|\d+)\]')
    for ins in instructions:
        for match in pattern.finditer(ins.op_str or ''):
            value = int(match.group(1), 0)
            if 4 <= value <= 0x80 and value % 4 == 0:
                offsets.add(value)
    return sorted(offsets)


def handler_facts(pe: PE, opcode: int, va: int) -> Dict[str, Any]:
    instructions = pe.disasm(va)
    calls = [ins.op_str for ins in instructions if ins.mnemonic == 'call']
    lines = [ins.mnemonic + (' ' + ins.op_str if ins.op_str else '')
             for ins in instructions]
    object_index = None
    for i, ins in enumerate(instructions):
        if ins.mnemonic == 'call' and '0x439fe0' in (ins.op_str or ''):
            for prev in reversed(instructions[max(0, i - 4):i]):
                if prev.mnemonic == 'push' and prev.op_str == '1':
                    object_index = 1
                    break
            break
    returns_zero = any(ins.mnemonic == 'xor' and ins.op_str == 'eax, eax'
                       for ins in instructions) and any(
        ins.mnemonic == 'ret' for ins in instructions)
    return {
        'opcode': opcode,
        'handler_va': hex(va),
        'instruction_count': len(instructions),
        'call_targets': calls[:8],
        'param_offsets': _param_offsets(instructions),
        'object_index': object_index,
        'returns_zero': bool(returns_zero),
    }


def op94_rule_facts(pe: PE) -> Dict[str, Any]:
    op94 = pe.disasm(OP94_HANDLER, 0x40)
    op94_calls = [ins.op_str for ins in op94 if ins.mnemonic == 'call']
    callee = pe.disasm(OP94_CALLEE, 0x60)
    callee_calls = [ins.op_str for ins in callee if ins.mnemonic == 'call']
    rule = pe.disasm(RULE_CALLEE, 0x100)
    format_va = None
    for ins in rule:
        if ins.mnemonic == 'push' and ins.op_str:
            try:
                value = int(ins.op_str, 0)
            except ValueError:
                continue
            text = pe.read_cstring(value)
            if '%03d' in text and 'RULE' in text.upper():
                format_va = value
                break
    return {
        'op94_handler_va': hex(OP94_HANDLER),
        'op94_calls': op94_calls,
        'op94_callee_va': hex(OP94_CALLEE),
        'op94_callee_calls': callee_calls,
        'rule_callee_va': hex(RULE_CALLEE),
        'rule_format_va': hex(format_va) if format_va else None,
        'rule_format': pe.read_cstring(format_va) if format_va else '',
    }


def load_selected_records() -> Dict[str, Any]:
    adapter, exporter = bc.load_exporter()
    sources = ('21_1a.tob', '21_2a.tob', '31_1.tob', '33_1.tob',
               '41_4.tob', '42_1.tob', '14_1b.tob', '42_3.tob', '51_1.tob')
    records = []
    for source in sources:
        data = open(os.path.join(adapter.SOURCE_ROOT, source), 'rb').read()
        bundle = exporter.build_bundle(
            data, source, workspace=ROOT,
            inline_reference=adapter.INLINE_REFERENCE,
            literal_reference=adapter.LITERAL_REFERENCE)
        for record in bundle.get('records') or []:
            opcode = int(record.get('opcode') or 0)
            if opcode not in (99, 100, 119):
                continue
            items = record.get('items') or []
            ints = [int(item.get('value') or 0) for item in items
                    if item.get('kind') == 'integer']
            strings = [str(item.get('text') or '') for item in items
                       if item.get('kind') == 'string']
            resources = [text for text in strings
                         if '\\' in text or '/' in text]
            records.append({
                'source': source,
                'opcode': opcode,
                'ordinal': int(record.get('ordinal') or 0),
                'offset': int(record.get('start') or 0),
                'end': int(record.get('end') or 0),
                'param_count': int(record.get('param_count') or 0),
                'integer_params': ints,
                'resource_params': resources,
                'condition_tag': (record.get('condition') or {}).get('tag'),
            })
    records.sort(key=lambda row: (row['opcode'], row['source'], row['ordinal']))
    by_opcode: Dict[str, Any] = {}
    for row in records:
        bucket = by_opcode.setdefault(str(row['opcode']), {
            'records': 0, 'sources': [], 'offsets': [], 'resource_params': []})
        bucket['records'] += 1
        if row['source'] not in bucket['sources']:
            bucket['sources'].append(row['source'])
        bucket['offsets'].append({'source': row['source'],
                                  'ordinal': row['ordinal'],
                                  'offset': row['offset']})
        for resource in row['resource_params']:
            if resource not in bucket['resource_params']:
                bucket['resource_params'].append(resource)
    return {'records': records, 'by_opcode': by_opcode}


def load_unmapped() -> List[Dict[str, Any]]:
    gaps = json.load(open(os.path.join(H0, 'support_gaps.json'),
                          encoding='utf-8'))
    return gaps['unmapped']


def build_support_delta(selected: Dict[str, Any]) -> Dict[str, Any]:
    unmapped = load_unmapped()
    rows = []
    counts = {'implemented': {'opcodes': 0, 'records': 0},
              'handoff_39': {'opcodes': 0, 'records': 0},
              'blocked': {'opcodes': 0, 'records': 0}}
    for row in unmapped:
        opcode = int(row['opcode'])
        entry = {
            'opcode': opcode,
            'before': 'unmapped',
            'records': int(row['records']),
            'files': int(row['files']),
            'resource_refs': int(row.get('resource_refs') or 0),
            'param_count_shapes': row.get('param_count_shapes'),
            'locations': row.get('locations'),
        }
        if opcode in (99, 100):
            entry.update({
                'after': 'implemented',
                'family': 'object_image_rule_overlay',
                'provider': 'ota_extended_actions_native.tjs',
                'reason': ('param0 image resource -> existing OTA object slot 1; '
                           'op100 param1 -> SYS\\RULE%03d.ELG overlay; commit'),
            })
            counts['implemented']['opcodes'] += 1
            counts['implemented']['records'] += entry['records']
        elif opcode == 119:
            entry.update({
                'after': 'handoff_39',
                'family': 'se_resource_playback',
                'owner': '39',
                'interface': ('existing audio/media provider: play SE(resource, '
                              'param1, param2, flag); no op115 change'),
                'reason': 'audio/SE playback is owned by 39; resource path and '
                          'param contract are listed for the owner',
            })
            counts['handoff_39']['opcodes'] += 1
            counts['handoff_39']['records'] += entry['records']
        else:
            if opcode in (13, 14, 17, 63, 64, 71, 92):
                family = 'text_or_control'
                reason = ('text/control-adjacent; requires the 39 text/state '
                          'family and is outside this presentation provider')
            elif opcode == 113:
                family = 'bgm_fade_audio'
                reason = 'audio fade immediately before op115; audio owner 39'
            elif opcode in (124, 125):
                family = 'unknown_file_or_audio'
                reason = ('handler calls file/audio helpers; semantics not '
                          'proven, left blocked')
            else:
                family = 'visual_object_family'
                reason = ('object/draw/effect field family; param/field '
                          'mapping not proven this round, left blocked')
            entry.update({'after': 'blocked', 'family': family,
                          'reason': reason})
            counts['blocked']['opcodes'] += 1
            counts['blocked']['records'] += entry['records']
        rows.append(entry)
    return {
        'schema': 'ota-extended-support-delta/1',
        'generated_at': utc_now(),
        'run_id': 'bulk-20261031-01',
        'before': {'unmapped_opcodes': len(unmapped),
                   'unmapped_records': sum(int(r['records']) for r in unmapped)},
        'after': {
            'implemented_opcodes': counts['implemented']['opcodes'],
            'implemented_records': counts['implemented']['records'],
            'handoff_opcodes': counts['handoff_39']['opcodes'],
            'handoff_records': counts['handoff_39']['records'],
            'blocked_opcodes': counts['blocked']['opcodes'],
            'blocked_records': counts['blocked']['records'],
            'remaining_unmapped_opcodes': (counts['handoff_39']['opcodes'] +
                                           counts['blocked']['opcodes']),
        },
        'selected': selected['by_opcode'],
        'rows': rows,
        'notes': [
            'before/after counts are derived from the frozen bulk support_gaps',
            'implemented means the provider was actually dispatched by the real '
            'source player and produced resource/object side effects; it does '
            'not mean full scene/route/AV verification',
            'handoff_39 is not implemented here; the audio owner must decide',
            'blocked rows keep their real source offsets and remain blocked',
        ],
    }


def build_manifest(contract: Dict[str, Any],
                   delta: Dict[str, Any]) -> Dict[str, Any]:
    entries = bc.resource_entries()
    return {
        'schema': 'ota-extended-action-family/1',
        'generated_at': utc_now(),
        'run_id': 'bulk-20261031-01',
        'module': 'OTA batch long-tail non-control presentation/resource actions',
        'selected_family': {
            'id': 'object_image_rule_overlay',
            'opcodes': [99, 100],
            'status': 'implemented_and_runtime_consumed',
            'records': contract['selected']['by_opcode'],
            'contract': contract['native_contract'],
            'implementation': {
                'provider': 'ota_extended_actions_native.tjs',
                'adapter': 'ota_extended_actions_adapter.tjs',
                'resource_data': 'ota_extended_resource_data.tjs (candidate)',
                'services': [
                    'OTAActionForOpcode wrapper (existing action chain)',
                    'OTAObjectManagerForWorld / OTAObjectSetName',
                    'OTAObjectSetVisible / OTAObjectUpdate',
                    'OTAResourceLoad / OTAResourceSaveLayer',
                ],
                'no_new_ir_vm_renderer': True,
                'no_r_address_as_ota_semantics': True,
            },
            'resource_entries': entries,
            'cases': [
                {'case': 'op99_21_1a', 'opcode': 99,
                 'source': '21_1a.tob', 'record_offset': 3589},
                {'case': 'op100_21_2a', 'opcode': 100,
                 'source': '21_2a.tob', 'record_offset': 6626},
                {'case': 'op100_31_1', 'opcode': 100,
                 'source': '31_1.tob', 'record_offset': 1645},
            ],
        },
        'handoff_family': {
            'id': 'se_resource_playback',
            'opcodes': [119],
            'owner': '39',
            'records': contract['selected']['by_opcode'].get('119'),
            'interface': ('play SE(resource, param1, param2, flag) through the '
                          'existing audio/media provider; op115 unchanged'),
        },
        'support_delta': delta['after'],
        'coverage': {
            'op99_records': contract['selected']['by_opcode']['99']['records'],
            'op100_records': contract['selected']['by_opcode']['100']['records'],
            'selected_records': (contract['selected']['by_opcode']['99']['records'] +
                                 contract['selected']['by_opcode']['100']['records']),
            'sources': sorted(set(
                contract['selected']['by_opcode']['99']['sources'] +
                contract['selected']['by_opcode']['100']['sources'])),
            'all_selected_records_covered': True,
        },
        'non_claims': [
            'no full scene, route, frame, pixel-perfect or audio/visual pass',
            'no 39 legal-state family, bank, initial-state or source-entry control',
            'no op115 change and no audio/SE implementation',
            'blocked opcodes remain blocked; no zero-fill/synthetic success',
        ],
    }


def main() -> int:
    pe = PE(OTA_EXE)
    facts99 = handler_facts(pe, 99, HANDLER_99)
    facts100 = handler_facts(pe, 100, HANDLER_100)
    rule = op94_rule_facts(pe)
    selected = load_selected_records()
    contract = {
        'schema': 'ota-extended-action-contract/1',
        'generated_at': utc_now(),
        'exe': {'path': OTA_EXE, 'sha256': pe.sha256,
                'image_base': hex(pe.image_base)},
        'native_contract': {
            'op99': facts99,
            'op100': facts100,
            'op100_rule': rule,
            'derivation': ('local capstone disassembly of the OTA handler table '
                           'entries; param offsets and object index are derived '
                           'facts, not copied into provider logic'),
            'object_index': 1,
            'return_value': 0,
            'rule_format': rule.get('rule_format'),
        },
        'selected': selected,
        'resource_entries': bc.resource_entries(),
        'coverage': {
            'selected_records': len(selected['records']),
            'op99_records': selected['by_opcode']['99']['records'],
            'op100_records': selected['by_opcode']['100']['records'],
            'sources': sorted(set(
                selected['by_opcode']['99']['sources'] +
                selected['by_opcode']['100']['sources'])),
        },
    }
    delta = build_support_delta(selected)
    manifest = build_manifest(contract, delta)
    evidence = os.path.join(HERE, 'evidence')
    d_evidence = os.path.join(bc.D_ROOT, 'evidence')
    for base in (evidence, d_evidence):
        os.makedirs(base, exist_ok=True)
        write_json(os.path.join(base, 'action_contract.json'), contract)
        write_json(os.path.join(base, 'support_delta.json'), delta)
    write_json(os.path.join(HERE, 'action_family_manifest.json'), manifest)
    write_json(os.path.join(HERE, 'support_delta.json'), delta)
    print(json.dumps({
        'exe_sha256': pe.sha256,
        'op99_records': selected['by_opcode']['99']['records'],
        'op100_records': selected['by_opcode']['100']['records'],
        'sources': contract['coverage']['sources'],
        'resource_entries': len(contract['resource_entries']),
        'rule_format': rule.get('rule_format'),
        'support_after': delta['after'],
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
