#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Derive the OTA op119 SE contract and the 24-opcode support delta.

Read-only inputs: frozen bulk `bulk-20261031-01`, frozen extended-actions
support_delta, the 49 audio assets, and the local `OT_AFTER_CN.EXE`.
Outputs only derived facts (opcodes, offsets, counts, call targets, hashes,
status); no script text, audio samples, pixels or raw PE bytes.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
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
OTA_EXE = (r'D:\Gal\[Navel]我们没有翅膀 ~ AfterStory ~(GPT-4o translate)'
           r'\OT_AFTER_CN.EXE')
OP119 = 0x4417C0
OP113 = 0x4416C0
SE_HELPER = 0x43E980
LANE_HELPER = 0x43E7E0
SE_CTOR = 0x4BBCD0
SE_PLAY = 0x4BBD70
BGM_FADE = 0x435370
OP119_SOURCES = ('14_1b.tob', '42_3.tob', '51_1.tob')
OLD_EXT = os.path.join(
    ROOT, '子代理工作区', 'ISSUE-20261011-02',
    'dispatch-20261101-node6-ota-extended-actions')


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
        (_, nsections, _, _, _, opt_size, _) = struct.unpack_from(
            '<HHIIIHH', self.data, coff)
        opt = coff + 20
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


def _param_offsets(instructions: Sequence[Any]) -> List[int]:
    import re
    offsets = set()
    pattern = re.compile(
        r'\[(?:e?[abcd]x|e?si|e?di|e?bp)\s*\+\s*(0x[0-9a-fA-F]+|\d+)\]')
    for ins in instructions:
        for match in pattern.finditer(ins.op_str or ''):
            value = int(match.group(1), 0)
            if 4 <= value <= 0x80 and value % 4 == 0:
                offsets.add(value)
    return sorted(offsets)


def facts(pe: PE, opcode: int, va: int, length: int = 0x120) -> Dict[str, Any]:
    ins = pe.disasm(va, length)
    calls = [x.op_str for x in ins if x.mnemonic == 'call']
    return {
        'opcode': opcode,
        'handler_va': hex(va),
        'instruction_count': len(ins),
        'param_offsets': _param_offsets(ins),
        'call_targets': calls[:10],
        'returns_zero': any(x.mnemonic == 'xor' and x.op_str == 'eax, eax'
                            for x in ins) and any(
            x.mnemonic == 'ret' for x in ins),
    }


def op119_semantics(pe: PE) -> Dict[str, Any]:
    ins = pe.disasm(OP119, 0x30)
    assert any(x.mnemonic == 'call' and x.op_str == '0x43e980' for x in ins)
    helper = pe.disasm(SE_HELPER, 0x130)
    lane = pe.disasm(LANE_HELPER, 0x50)
    volume_default = None
    for i, x in enumerate(helper):
        if x.mnemonic == 'mov' and x.op_str == 'ebp, 0x3e8':
            volume_default = 1000
            break
    lane_offset = None
    for x in lane:
        if x.mnemonic in ('add', 'lea') and 'esi' in (x.op_str or ''):
            if '7' in (x.op_str or ''):
                lane_offset = 7
                break
    ctor = any(x.mnemonic == 'call' and x.op_str == '0x4bbcd0' for x in helper)
    play = any(x.mnemonic == 'call' and x.op_str == '0x4bbd70' for x in helper)
    return {
        'handler': facts(pe, 119, OP119, 0x30),
        'se_helper_va': hex(SE_HELPER),
        'lane_helper_va': hex(LANE_HELPER),
        'volume_default': volume_default,
        'lane_offset': lane_offset,
        'constructs_sound_buffer': bool(ctor),
        'plays_sound_buffer': bool(play),
        'param_map': {
            'param0': 'SE resource string',
            'param1': 'volume (default 1000)',
            'param2': 'SE lane index (native helper adds 7)',
            'param3': 'flag/bool (all frozen records 0)',
        },
        'return_value': 0,
        'derivation': ('local capstone disassembly of the OTA handler table '
                       'entry and its SE helper; addresses are provenance only'),
    }


def op113_contract(pe: PE) -> Dict[str, Any]:
    f = facts(pe, 113, OP113, 0x40)
    body = pe.disasm(OP113, 0x40)
    duration_default = None
    for x in body:
        if x.mnemonic == 'mov' and x.op_str == 'edx, 0x12c':
            duration_default = 300
            break
    fade = pe.disasm(BGM_FADE, 0x360)
    blocking = any(x.mnemonic == 'mov' and x.op_str == 'al, byte ptr [esp + 0x78]'
                   for x in fade)
    return {
        'handler': f,
        'fade_helper_va': hex(BGM_FADE),
        'duration_default': duration_default,
        'observed_params': [0, 750, 1],
        'observed_semantics': ('fade out (arg0=0) over duration, then stop; '
                               'arg2=1 blocks until the fade completes'),
        'blocking_wait': bool(blocking),
        'status': 'blocked',
        'reason': ('blocking fade/wait completion is not reusable through the '
                   'existing async uiAudio fade without adding a wait engine'),
    }


def load_op119_records() -> Dict[str, Any]:
    adapter, exporter = bc.load_exporter()
    records = []
    for source in OP119_SOURCES:
        data = open(os.path.join(adapter.SOURCE_ROOT, source), 'rb').read()
        bundle = exporter.build_bundle(
            data, source, workspace=ROOT,
            inline_reference=adapter.INLINE_REFERENCE,
            literal_reference=adapter.LITERAL_REFERENCE)
        for record in bundle.get('records') or []:
            if int(record.get('opcode') or 0) != 119:
                continue
            items = record.get('items') or []
            ints = [int(item.get('value') or 0) for item in items
                    if item.get('kind') == 'integer']
            strings = [str(item.get('text') or '') for item in items
                       if item.get('kind') == 'string']
            records.append({
                'source': source,
                'ordinal': int(record.get('ordinal') or 0),
                'offset': int(record.get('start') or 0),
                'end': int(record.get('end') or 0),
                'param_count': int(record.get('param_count') or 0),
                'resource': strings[0] if strings else '',
                'integer_params': ints,
                'lane': ints[1] if len(ints) > 1 else None,
                'flag': ints[2] if len(ints) > 2 else 0,
                'condition_tag': (record.get('condition') or {}).get('tag'),
            })
    records.sort(key=lambda row: (row['source'], row['ordinal']))
    return {
        'records': records,
        'count': len(records),
        'sources': sorted({row['source'] for row in records}),
        'assets': bc.audio_assets(),
    }


def load_old_delta() -> Dict[str, Any]:
    return json.load(open(os.path.join(OLD_EXT, 'support_delta.json'),
                          encoding='utf-8'))


def build_support_delta(contract: Dict[str, Any]) -> Dict[str, Any]:
    old = load_old_delta()
    rows = []
    counts = {'implemented': {'opcodes': 0, 'records': 0},
              'blocked': {'opcodes': 0, 'records': 0}}
    for old_row in old['rows']:
        opcode = int(old_row['opcode'])
        if opcode in (99, 100):
            continue
        row = {
            'opcode': opcode,
            'before': 'unmapped',
            'records': int(old_row['records']),
            'files': int(old_row['files']),
            'resource_refs': int(old_row.get('resource_refs') or 0),
            'param_count_shapes': old_row.get('param_count_shapes'),
            'locations': old_row.get('locations'),
        }
        if opcode == 119:
            row.update({
                'after': 'implemented',
                'family': 'se_lane_resource_playback',
                'provider': 'ota_extended_audio_native.tjs',
                'reason': ('param0 SE path -> audio_assets_ota/se; param1 '
                           'volume; param2 lane; param3 flag; existing 12-lane '
                           'uiAudioPlaySe open/play/stop'),
            })
            counts['implemented']['opcodes'] += 1
            counts['implemented']['records'] += row['records']
        else:
            family = old_row.get('family') or 'blocked'
            reason = old_row.get('reason') or 'left blocked'
            if opcode == 113:
                family = 'bgm_fade_blocking'
                reason = contract['op113']['reason']
            elif opcode == 124:
                family = 'unknown_control'
                reason = ('params [0,1] with no resource string; native '
                          'file/audio helper chain not proven')
            elif opcode == 125:
                family = 'voice_name_unresolved'
                reason = ('source strings are character/voice names '
                          '(NAR_SP15 etc.), not direct SE paths; no proven '
                          'asset/catalog mapping')
            row.update({'after': 'blocked', 'family': family, 'reason': reason})
            counts['blocked']['opcodes'] += 1
            counts['blocked']['records'] += row['records']
        rows.append(row)
    return {
        'schema': 'ota-extended-audio-support-delta/1',
        'generated_at': utc_now(),
        'run_id': 'bulk-20261031-01',
        'previous_module': {
            'implemented_opcodes': 2,
            'implemented_records': 10,
            'handoff_opcodes': 1,
            'handoff_records': 3,
        },
        'before_this_module': {
            'unmapped_opcodes': 24,
            'unmapped_records': 352,
        },
        'after_this_module': {
            'implemented_opcodes': counts['implemented']['opcodes'],
            'implemented_records': counts['implemented']['records'],
            'blocked_opcodes': counts['blocked']['opcodes'],
            'blocked_records': counts['blocked']['records'],
            'remaining_unmapped_opcodes': counts['blocked']['opcodes'],
            'remaining_unmapped_records': counts['blocked']['records'],
        },
        'frozen_26': {
            'implemented_opcodes': 3,
            'implemented_records': 13,
            'blocked_opcodes': 23,
            'blocked_records': 349,
            'remaining_unmapped_opcodes': 23,
        },
        'selected': contract['op119']['records'],
        'rows': rows,
        'notes': [
            'before_this_module is the frozen 24-unmapped denominator after '
            'the previous op99/op100 module',
            'op119 handoff is now implemented; the 23 blocked opcodes keep '
            'their real offsets and are not zero-filled',
            'no full scene/route/AV claim; representative single-record '
            'dispatch only',
        ],
    }


def build_manifest(contract: Dict[str, Any],
                   delta: Dict[str, Any]) -> Dict[str, Any]:
    return {
        'schema': 'ota-extended-audio-family/1',
        'generated_at': utc_now(),
        'run_id': 'bulk-20261031-01',
        'module': 'OTA long-tail audio/media resource-consumption provider',
        'selected_family': {
            'id': 'se_lane_resource_playback',
            'opcodes': [119],
            'status': 'implemented_and_runtime_consumed',
            'records': contract['op119']['records'],
            'count': contract['op119']['count'],
            'sources': contract['op119']['sources'],
            'contract': contract['op119'],
            'assets': contract['op119']['assets'],
            'implementation': {
                'provider': 'ota_extended_audio_native.tjs',
                'adapter': 'ota_extended_audio_adapter.tjs',
                'consumer': ('existing 49/OTV 12-lane ui_audio: '
                             'uiAudioPlaySe(path,lane) / uiAudioStopSe(lane)'),
                'mapping': ('SE\\NAME.OGG -> audio_assets_ota/se/name.ogg; '
                            'volume param1 (default 1000) -> buffer volume '
                            'clamp(0..1000)*100; lane param2 -> 0..11; '
                            'flag param3=0 only'),
                'no_new_player': True,
                'no_address_as_semantics': True,
            },
            'cases': [
                {'case': 'op119_14_1b', 'source': '14_1b.tob',
                 'offset': 8258, 'resource': 'SE\\SE633.OGG',
                 'volume_raw': 200, 'lane': 3, 'flag': 0},
                {'case': 'op119_42_3', 'source': '42_3.tob',
                 'offset': 368, 'resource': 'SE\\SE605.OGG',
                 'volume_raw': 3000, 'lane': 3, 'flag': 0},
                {'case': 'op119_51_1', 'source': '51_1.tob',
                 'offset': 14248, 'resource': 'SE\\SE772.OGG',
                 'volume_raw': 1000, 'lane': 3, 'flag': 0},
            ],
            'normal_entry': {
                'candidate': 'op119_14_1b',
                'mute_file': False,
                'test_plan': False,
                'volume': 'normal (param1*100; 3000 clamps to 100000)',
            },
        },
        'blocked_family': contract['op113'],
        'support_delta': delta['after_this_module'],
        'frozen_26': delta['frozen_26'],
        'non_claims': [
            'no full scene/route/AV or human-ear pass',
            'op113 blocking BGM fade remains blocked; no wait engine added',
            'op124/op125 and 20 other opcodes remain blocked',
            'no op115/core/39/G modification',
        ],
    }


def main() -> int:
    pe = PE(OTA_EXE)
    op119 = op119_semantics(pe)
    op113 = op113_contract(pe)
    records = load_op119_records()
    contract = {
        'schema': 'ota-extended-audio-contract/1',
        'generated_at': utc_now(),
        'exe': {'path': OTA_EXE, 'sha256': pe.sha256,
                'image_base': hex(pe.image_base)},
        'op119': {**op119, **records},
        'op113': op113,
        'audio_surface': {
            'lane_ui_audio': {
                'path': bc.LANE_UI_AUDIO,
                'bytes': os.path.getsize(bc.LANE_UI_AUDIO),
                'sha256': sha256_file(bc.LANE_UI_AUDIO),
            },
            'se_product': {
                'path': bc.SE_PRODUCT,
                'bytes': os.path.getsize(bc.SE_PRODUCT),
                'sha256': sha256_file(bc.SE_PRODUCT),
            },
            'base_candidate': bc.BASE,
            'audio_assets_root': bc.OTA_AUDIO_ROOT,
        },
    }
    delta = build_support_delta(contract)
    manifest = build_manifest(contract, delta)
    evidence = os.path.join(HERE, 'evidence')
    d_evidence = os.path.join(bc.D_ROOT, 'evidence')
    for base in (evidence, d_evidence):
        os.makedirs(base, exist_ok=True)
        write_json(os.path.join(base, 'audio_contract.json'), contract)
        write_json(os.path.join(base, 'support_delta.json'), delta)
    write_json(os.path.join(HERE, 'audio_family_manifest.json'), manifest)
    write_json(os.path.join(HERE, 'support_delta.json'), delta)
    print(json.dumps({
        'exe_sha256': pe.sha256,
        'op119_records': records['count'],
        'sources': records['sources'],
        'assets': records['assets'],
        'before': delta['before_this_module'],
        'after': delta['after_this_module'],
        'frozen_26': delta['frozen_26'],
        'op113': {'status': op113['status'],
                  'blocking_wait': op113['blocking_wait']},
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
