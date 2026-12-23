#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OTA V2 K11 version adapter.

Reads the existing, already-verified OTA source profile and representative
bundle, derives an OTA-specific contract, and emits candidate-local data for
the first real source scene.  It deliberately does not reimplement the TOB
parser, the SOB loader, the R scene player, the VM, or the renderer.

Public inputs (read-only):
  * 86-v2-ota-source-profile-20261027/real-profile-root01/version_profile.json
  * .../source_manifest.json
  * .../representative/scene_recipe.json
  * .../representative/scene_bundle.json
  * 73-v2-resume-20261026/K02-source-partition/out/export_r_scene_bundle.py
  * 工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组/工具/lucifen_sob_loader.py
  * 临时/k09-real-first-scene-assembly-20261031-complete-g0-16/game/
  * the frozen OTA source tree registered by the profile

Public outputs:
  * a fresh candidate game's OTA bundle/catalog/declaration data;
  * safe metadata for verification.json (hashes, counts, offsets, opcodes).
No source text, source byte dump, PE hex, or asset payload is printed.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import importlib.util
import json
import os
import re
import shutil
import struct
import sys
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
B = os.path.join(
    ROOT, '子代理工作区', 'ISSUE-20261011-02',
    'r-local-return-and-conditional-20261019',
    'real32-new-provider-20261025-01')
OLD = os.path.join(B, '86-v2-ota-source-profile-20261027')
PROFILE_DIR = os.path.join(OLD, 'real-profile-root01')
SOURCE_ROOT = os.path.join(
    ROOT, '临时', 'ISSUE-20261011-02',
    'four-source-preservation-20261025-01', 'OTA-roundtrip')
EXPORTER_PATH = os.path.join(
    B, '73-v2-resume-20261026', 'K02-source-partition', 'out',
    'export_r_scene_bundle.py')
SOB_LOADER_PATH = os.path.join(
    ROOT, '工程', '我们没有翅膀——格雷塔迦露德与柳木原', '编程组', '工具',
    'lucifen_sob_loader.py')
K09_GAME = os.path.join(
    ROOT, '临时', 'k09-real-first-scene-assembly-20261031-complete-g0-16',
    'game')
RUNTIME_DIR = os.path.join(
    ROOT, '工程', '我们没有翅膀——格雷塔迦露德与柳木原', '编程组', 'build',
    'runtime')
R_REFERENCE_BUNDLE = os.path.join(K09_GAME, 'r_scene_bundle_data.tjs')
OTA_EXE = os.path.join(
    r'D:\Gal', '[Navel]我们没有翅膀 ~ AfterStory ~(GPT-4o translate)',
    'OT_AFTER_.EXE')
R_EXE = os.path.join(r'D:\Gal', '[Navel]我们没有翅膀', 'ORE_TUBA.EXE')

PROFILE_SCHEMA = 'ota-source-version-profile/1'
BUNDLE_SCHEMA = 'r-scene-source-bundle/1'
DECLARATION_SCHEMA = 'r-cold-declaration-bank-package/1'
DECL_BASE = 0x72000000
SOURCE_BASE = 0x74000000
CONTEXT_BASE = 0x73000000
CONTEXT_SIZE = 0x10000
EXPECTED_SOURCE_REF = 'OTA-roundtrip/13_4f.tob'
EXPECTED_DECL_SOURCE_REF = 'OTA-roundtrip/user_var.sob'


class AdapterError(Exception):
    def __init__(self, code: str, detail: str = ''):
        super().__init__(code)
        self.code = str(code)
        self.detail = str(detail or '')


def _sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        while True:
            block = f.read(1024 * 1024)
            if not block:
                break
            h.update(block)
    return h.hexdigest()


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _read_json(path: str) -> Any:
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)


def _read_bytes(path: str, limit: Optional[int] = None) -> bytes:
    with open(path, 'rb') as f:
        return f.read() if limit is None else f.read(limit)


def _load_module(path: str, label: str) -> Any:
    if not os.path.isfile(path):
        raise AdapterError('E_%s_NOT_FOUND' % label.upper(), path)
    name = 'ota_k11_%s_%s' % (label, _sha256_file(path)[:12])
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise AdapterError('E_%s_IMPORT' % label.upper(), path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _parse_header(exporter: Any, data: bytes) -> Dict[str, Any]:
    header = exporter.parse_header(data)
    if not isinstance(header, dict) or not header.get('valid'):
        raise AdapterError('E_TOB_HEADER', str(header))
    return header


def _header_summary(header: Dict[str, Any]) -> Dict[str, Any]:
    keys = ('valid', 'format', 'magic_hex', 'first', 'second', 'length',
            'count', 'body_offset', 'aux_offset', 'errors')
    return {key: header.get(key) for key in keys}


def _r_reference_header(exporter: Any) -> Dict[str, Any]:
    """Read only the first 4 KiB of the frozen R bundle literal."""
    if not os.path.isfile(R_REFERENCE_BUNDLE):
        return {'present': False, 'reason': 'R_REFERENCE_BUNDLE_MISSING'}
    prefix = _read_bytes(R_REFERENCE_BUNDLE, 4096)
    pattern = re.compile(
        rb'source:\s*%\[\s*name:\s*"([^"]+)"\s*,\s*size:\s*(\d+)\s*,'
        rb'\s*sha256:\s*"([0-9a-f]+)"\s*,\s*hex:\s*"([0-9a-f]+)')
    match = pattern.search(prefix)
    if match is None:
        return {'present': False, 'reason': 'R_REFERENCE_SOURCE_PREFIX_NOT_FOUND'}
    name, size, sha, hex_prefix = match.groups()
    try:
        raw = bytes.fromhex(hex_prefix[:1024].decode('ascii'))
        header = _parse_header(exporter, raw)
    except Exception as exc:
        return {
            'present': False,
            'reason': 'R_REFERENCE_HEADER_PARSE_FAILED',
            'error_type': type(exc).__name__,
        }
    return {
        'present': True,
        'source_name': name.decode('latin1'),
        'source_size': int(size),
        'source_sha256': sha.decode('ascii'),
        'header': _header_summary(header),
    }


def _pe_identity(path: str) -> Dict[str, Any]:
    """Minimal PE identity: hashes and header fields only, never hex or text."""
    if not os.path.isfile(path):
        return {'present': False, 'path': path}
    raw = _read_bytes(path, 4096)
    out: Dict[str, Any] = {
        'present': True,
        'path': path,
        'size': os.path.getsize(path),
        'sha256': _sha256_file(path),
    }
    try:
        if raw[:2] != b'MZ' or len(raw) < 0x40:
            raise ValueError('no DOS header')
        pe_off = struct.unpack_from('<I', raw, 0x3c)[0]
        if pe_off + 24 > len(raw) or raw[pe_off:pe_off + 4] != b'PE\0\0':
            raise ValueError('no PE signature')
        machine, section_count, timestamp = struct.unpack_from(
            '<HH I'.replace(' ', ''), raw, pe_off + 4)
        opt_off = pe_off + 24
        magic = struct.unpack_from('<H', raw, opt_off)[0]
        entry_rva = struct.unpack_from('<I', raw, opt_off + 16)[0]
        image_base = struct.unpack_from('<I', raw, opt_off + 28)[0]
        size_of_image = struct.unpack_from('<I', raw, opt_off + 56)[0]
        out.update({
            'machine': machine,
            'section_count': section_count,
            'timestamp': timestamp,
            'optional_header_magic': magic,
            'entry_rva': entry_rva,
            'image_base': image_base,
            'size_of_image': size_of_image,
            'parse_status': 'ok',
        })
    except Exception as exc:
        out.update({
            'parse_status': 'invalid',
            'parse_error_type': type(exc).__name__,
        })
    return out


def _type_counts(records: Sequence[Dict[str, Any]]) -> Dict[str, int]:
    counts: Dict[str, int] = {}
    for row in records:
        key = str(row.get('type'))
        counts[key] = counts.get(key, 0) + 1
    return counts


def _build_declaration_descriptor(
        decl: Dict[str, Any], bound: Dict[str, Any],
        source_sha: str, source_size: int,
        base: int, arraybase: int) -> Dict[str, Any]:
    original = bytes(decl['initial_data'])
    bound_data = bytes(bound['data'])
    if len(bound_data) != len(original):
        raise AdapterError('E_DECL_BOUND_SIZE')
    bound_sha = _sha256_bytes(bound_data)
    records: List[Dict[str, Any]] = []
    variable_addresses = [int(v) for v in bound['variable_addresses']]
    for row, address in zip(bound['records'], variable_addresses):
        records.append({
            'index': int(row['index']),
            'type': int(row['type']),
            'flags': int(row['flags']),
            'offset': int(row['offset']),
            'extra': int(row['extra']),
            'fileoffset': int(row['fileoffset']),
            'variable_address': int(address),
        })
    relocations: List[Dict[str, Any]] = []
    for site, local in sorted(decl['local_relocations'].items()):
        site = int(site)
        local = int(local)
        original_word = struct.unpack_from('<I', original, site)[0]
        bound_word = (base + local) & 0xffffffff
        actual_word = struct.unpack_from('<I', bound_data, site)[0]
        if actual_word != bound_word:
            raise AdapterError('E_DECL_RELOC_BIND', '%d/%d' % (site, bound_word))
        relocations.append({
            'ordinal': len(relocations),
            'site': site,
            'source_fileoffset': 8 + site,
            'local_offset': local,
            'original_word': int(original_word),
            'bound_word': int(bound_word),
            'bound_by': 'lucifen_sob_loader.bind_sob1',
        })
    array_slots = [int(v) for v in bound['array_slots']]
    descriptor = {
        'schema': DECLARATION_SCHEMA,
        'status': 'declaration_initialized',
        'fresh_scene_ready': 0,
        'cold_boot_complete': 0,
        'whole_cold_boot_complete': 0,
        'source': {
            'name': 'user_var.sob',
            'sha256': source_sha,
            'size': source_size,
            'declaration_count': len(records),
            'relocation_count': len(relocations),
        },
        'layout': {
            'base': base,
            'arraybase': arraybase,
            'array_vector_base': arraybase,
            'array_slot_count': len(array_slots),
            'array_slot_bytes': len(array_slots) * 4,
        },
        'initial_data': {
            'base': base,
            'size': len(bound_data),
            'sha256': bound_sha,
            'hex': bound_data.hex(),
        },
        'records': records,
        'variable_addresses': variable_addresses,
        'array_slots': array_slots,
        'relocations': relocations,
        'known_regions': [{
            'id': 'ota-sob1-initial-data',
            'kind': 'sob1_initial_data',
            'base': base,
            'size': len(bound_data),
            'writable': 1,
            'origin': 'SOB1.initial_data',
            'source_fileoffset': 8,
            'sha256': bound_sha,
        }],
        'provenance': {
            'source_sha256': source_sha,
            'initial_data_original_sha256': _sha256_bytes(original),
            'initial_data_bound_sha256': bound_sha,
            'parse': 'lucifen_sob_loader.parse_sob1',
            'bind': 'lucifen_sob_loader.bind_sob1',
            'binding_base': base,
            'binding_arraybase': arraybase,
            'unknown_fill_policy': 'NO_DEFAULT_FILL',
            'unknown_bytes_allocated': 0,
            'segments': [{
                'base': base,
                'size': len(bound_data),
                'origin': 'SOB1.initial_data',
                'source_offset': 0,
                'relocated': 0,
                'sha256': bound_sha,
            }],
        },
        'unknowns': [
            {
                'id': 'array_vector_contents',
                'status': 'unknown',
                'base': arraybase,
                'size': len(array_slots) * 4,
                'reason': 'parse_sob1/bind_sob1 expose array slot addresses; '
                          'no defined array-vector bytes are present in the '
                          'initial-data image for this adapter to copy',
            },
            {
                'id': 'global_bank_0_mapping',
                'status': 'unknown',
                'reason': 'SOB1 declaration bank has no evidence of equivalence '
                          'to the global bank 0 descriptor/vector layer',
            },
            {
                'id': 'global_bank_1_mapping',
                'status': 'unknown',
                'reason': 'no evidence of equivalence to global bank 1',
            },
            {
                'id': 'global_bank_2_mapping',
                'status': 'unknown',
                'reason': 'no evidence of equivalence to global bank 2',
            },
            {
                'id': 'ctx_fields',
                'status': 'unknown',
                'reason': 'this declaration stage does not establish VM context '
                          'fields or native handler tables',
            },
            {
                'id': 'native_callee',
                'status': 'unknown',
                'reason': 'native handlers and callees are outside the SOB1 '
                          'declaration stage',
            },
        ],
        'counts': {
            'records': len(records),
            'arrays': len(array_slots),
            'relocations': len(relocations),
            'known_regions': 1,
        },
    }
    return descriptor


def _contract_public(contract: Dict[str, Any]) -> Dict[str, Any]:
    """Strip the local-only declaration descriptor/hex before JSON evidence."""
    out = json.loads(json.dumps(contract, ensure_ascii=False))
    decl = out.get('declaration')
    if isinstance(decl, dict):
        decl.pop('descriptor', None)
        decl.pop('initial_data_hex', None)
    return out


def derive_contract() -> Dict[str, Any]:
    profile_path = os.path.join(PROFILE_DIR, 'version_profile.json')
    manifest_path = os.path.join(PROFILE_DIR, 'source_manifest.json')
    recipe_path = os.path.join(PROFILE_DIR, 'representative', 'scene_recipe.json')
    bundle_path = os.path.join(PROFILE_DIR, 'representative', 'scene_bundle.json')
    for path in (profile_path, manifest_path, recipe_path, bundle_path):
        if not os.path.isfile(path):
            raise AdapterError('E_PROFILE_INPUT_MISSING', path)
    profile = _read_json(profile_path)
    manifest = _read_json(manifest_path)
    recipe = _read_json(recipe_path)
    bundle = _read_json(bundle_path)

    if profile.get('schema') != PROFILE_SCHEMA:
        raise AdapterError('E_PROFILE_SCHEMA', str(profile.get('schema')))
    if profile.get('version', {}).get('id') != 'OTA':
        raise AdapterError('E_PROFILE_VERSION')
    if profile.get('module', {}).get('id') != 'V2-K11':
        raise AdapterError('E_PROFILE_MODULE')
    profile_sha = _sha256_file(profile_path)
    manifest_sha = _sha256_file(manifest_path)
    recipe_sha = _sha256_file(recipe_path)
    bundle_sha = _sha256_file(bundle_path)
    if profile.get('contracts', {}).get('source_manifest', {}).get('sha256') != manifest_sha:
        raise AdapterError('E_MANIFEST_SHA')
    if profile.get('contracts', {}).get('r_scene_bundle', {}).get('sha256') != bundle_sha:
        raise AdapterError('E_BUNDLE_SHA_PROFILE')
    if recipe.get('bundle', {}).get('sha256') != bundle_sha:
        raise AdapterError('E_BUNDLE_SHA_RECIPE')
    if bundle.get('schema') != BUNDLE_SCHEMA:
        raise AdapterError('E_BUNDLE_SCHEMA', str(bundle.get('schema')))
    if not bundle.get('coverage_ok') or not bundle.get('structural_complete'):
        raise AdapterError('E_BUNDLE_NOT_LOSSLESS')
    if recipe.get('status') != 'selected_structural':
        raise AdapterError('E_RECIPE_STATUS', str(recipe.get('status')))
    entry_ident = recipe.get('entry_identification') or {}
    if entry_ident.get('status') != 'unknown':
        raise AdapterError('E_ENTRY_IDENTIFICATION')
    if not entry_ident.get('representative_is_not_claimed_as_opening'):
        raise AdapterError('E_OPENING_CLAIM')
    if profile.get('representative', {}).get('is_new_game_entry') != 'unknown':
        raise AdapterError('E_PROFILE_OPENING_CLAIM')

    source_ref = profile.get('representative', {}).get('source_ref')
    if source_ref != EXPECTED_SOURCE_REF:
        raise AdapterError('E_SOURCE_REF', str(source_ref))
    relative = source_ref.split('/', 1)[1]
    source_path = os.path.join(SOURCE_ROOT, relative.replace('/', os.sep))
    if not os.path.isfile(source_path):
        raise AdapterError('E_SOURCE_NOT_FOUND', source_path)
    source_bytes = _read_bytes(source_path)
    source_sha = _sha256_bytes(source_bytes)
    if source_sha != profile.get('representative', {}).get('source_sha256'):
        raise AdapterError('E_SOURCE_SHA_PROFILE')
    if source_sha != bundle.get('source', {}).get('sha256'):
        raise AdapterError('E_SOURCE_SHA_BUNDLE')
    if len(source_bytes) != int(bundle.get('source', {}).get('size', -1)):
        raise AdapterError('E_SOURCE_SIZE')
    if int(profile.get('representative', {}).get('source_size', -1)) != len(source_bytes):
        raise AdapterError('E_SOURCE_SIZE_PROFILE')

    exporter = _load_module(EXPORTER_PATH, 'exporter')
    if not callable(getattr(exporter, 'parse_header', None)):
        raise AdapterError('E_EXPORTER_API')
    header = _parse_header(exporter, source_bytes)
    if header.get('format') != 'TOB0':
        raise AdapterError('E_SOURCE_FORMAT', str(header.get('format')))
    header_summary = _header_summary(header)
    bundle_header = bundle.get('header') or {}
    for key in ('format', 'first', 'second', 'length', 'count',
                'body_offset', 'aux_offset'):
        if bundle_header.get(key) != header.get(key):
            raise AdapterError('E_BUNDLE_HEADER_MISMATCH', key)
    records = bundle.get('records') or []
    if len(records) != int(bundle.get('record_count', -1)):
        raise AdapterError('E_BUNDLE_RECORD_COUNT')
    if not records:
        raise AdapterError('E_BUNDLE_RECORDS_EMPTY')
    first_record = records[0]
    entry_offset = int(first_record.get('start'))
    if entry_offset != int(header.get('body_offset')):
        raise AdapterError('E_ENTRY_NOT_BODY_START', '%d/%d' % (
            entry_offset, int(header.get('body_offset'))))

    opcode_counts: Dict[str, int] = {}
    for row in records:
        key = str(int(row.get('opcode')))
        opcode_counts[key] = opcode_counts.get(key, 0) + 1
    literals = bundle.get('literals') or []
    if len(literals) != int(bundle.get('literal_count', -1)):
        raise AdapterError('E_BUNDLE_LITERAL_COUNT')
    literal_payload_bytes = 0
    literal_payload_hashes: List[str] = []
    literal_text_values: List[str] = []
    decode_status_counts: Dict[str, int] = {}
    for lit in literals:
        payload_hex = lit.get('payload_hex') or ''
        try:
            literal_payload_bytes += len(bytes.fromhex(payload_hex))
        except ValueError:
            raise AdapterError('E_LITERAL_PAYLOAD_HEX')
        literal_payload_hashes.append(str(lit.get('payload_sha256') or ''))
        literal_text_values.append(str(lit.get('text') or ''))
        status = str(lit.get('decode_status') or 'unknown')
        decode_status_counts[status] = decode_status_counts.get(status, 0) + 1
    literal_payload_sha256 = _sha256_bytes(json.dumps(
        literal_payload_hashes, ensure_ascii=False,
        sort_keys=True).encode('utf-8'))
    literal_text_sha256 = _sha256_bytes(json.dumps(
        literal_text_values, ensure_ascii=False,
        sort_keys=True).encode('utf-8'))

    r_reference = _r_reference_header(exporter)
    if not r_reference.get('present'):
        raise AdapterError('E_R_REFERENCE', str(r_reference.get('reason')))
    r_header = r_reference['header']
    ota_formula = (header.get('second') == header.get('first') + 4
                   and header.get('length') == 8 + header.get('count') * 4
                   and header.get('body_offset') ==
                   header.get('first') + 4 + header.get('length'))
    r_formula = (r_header.get('second') == r_header.get('first') + 4
                 and r_header.get('length') == 8 + r_header.get('count') * 4
                 and r_header.get('body_offset') ==
                 r_header.get('first') + 4 + r_header.get('length'))
    version_signature = {
        'ota': header_summary,
        'r_reference': r_header,
        'common': {
            'format': 'TOB0',
            'second_is_first_plus_4': bool(
                header.get('second') == header.get('first') + 4 and
                r_header.get('second') == r_header.get('first') + 4),
            'label_table_length_formula': bool(ota_formula and r_formula),
            'body_formula': bool(ota_formula and r_formula),
        },
        'differences': {
            'first': [header.get('first'), r_header.get('first')],
            'length': [header.get('length'), r_header.get('length')],
            'count': [header.get('count'), r_header.get('count')],
            'body_offset': [header.get('body_offset'), r_header.get('body_offset')],
            'unparsed_prefix_bytes_before_label_table': [
                int(header.get('first')) - 8,
                int(r_header.get('first')) - 8,
            ],
        },
        'same_header_variant': bool(
            header.get('first') == r_header.get('first') and
            header.get('length') == r_header.get('length') and
            header.get('body_offset') == r_header.get('body_offset')),
        'interpretation': 'Both are TOB0 with a label table immediately '
                          'before the body. The OTA selected source starts that '
                          'table at offset 8; the frozen R reference starts it '
                          'at offset 34 after 26 unparsed prefix bytes. No '
                          'semantic meaning is assigned to the prefix bytes.',
    }

    decl_path = os.path.join(SOURCE_ROOT, 'user_var.sob')
    if not os.path.isfile(decl_path):
        raise AdapterError('E_DECL_SOURCE_NOT_FOUND', decl_path)
    decl_bytes = _read_bytes(decl_path)
    decl_sha = _sha256_bytes(decl_bytes)
    supplier = _load_module(SOB_LOADER_PATH, 'sob_loader')
    parse_sob1 = getattr(supplier, 'parse_sob1', None)
    bind_sob1 = getattr(supplier, 'bind_sob1', None)
    if not callable(parse_sob1) or not callable(bind_sob1):
        raise AdapterError('E_SOB_LOADER_API')
    decl = parse_sob1(decl_bytes)
    base = DECL_BASE
    arraybase = (base + len(decl['initial_data']) + 3) & ~3
    bound = bind_sob1(decl, base, arraybase)
    descriptor = _build_declaration_descriptor(
        decl, bound, decl_sha, len(decl_bytes), base, arraybase)
    declaration = {
        'source_ref': EXPECTED_DECL_SOURCE_REF,
        'source_path': decl_path,
        'source_sha256': decl_sha,
        'source_size': len(decl_bytes),
        'initial_data_size': len(decl['initial_data']),
        'record_count': len(decl['records']),
        'type_counts': _type_counts(decl['records']),
        'relocation_count': len(decl['local_relocations']),
        'base': base,
        'arraybase': arraybase,
        'array_slot_count': len(bound['array_slots']),
        'array_slot_bytes': len(bound['array_slots']) * 4,
        'bound_sha256': _sha256_bytes(bytes(bound['data'])),
        'known_regions': 1,
        'descriptor': descriptor,
    }

    pe_ota = _pe_identity(OTA_EXE)
    pe_r = _pe_identity(R_EXE)
    pe = {
        'ota': pe_ota,
        'r': pe_r,
        'same_binary': bool(
            pe_ota.get('present') and pe_r.get('present') and
            pe_ota.get('sha256') == pe_r.get('sha256')),
        'note': 'Only PE identity/hash/size/header fields are compared. No '
                'native address, handler table, or registration vector is '
                'copied or inferred from either binary.',
    }

    contract = {
        'schema': 'ota-v2-k11-contract/1',
        'generated_at': _dt.datetime.now(_dt.timezone.utc).isoformat(),
        'profile': {
            'path': profile_path,
            'sha256': profile_sha,
            'schema': profile.get('schema'),
            'version_id': profile.get('version', {}).get('id'),
            'module_id': profile.get('module', {}).get('id'),
        },
        'manifest': {
            'path': manifest_path,
            'sha256': manifest_sha,
            'schema': manifest.get('schema'),
            'file_count': manifest.get('source_tree', {}).get('file_count'),
            'corpus_sha256': manifest.get('counts', {}).get('corpus_sha256'),
        },
        'recipe': {
            'path': recipe_path,
            'sha256': recipe_sha,
            'schema': recipe.get('schema'),
            'status': recipe.get('status'),
            'entry_identification': entry_ident,
            'execution': recipe.get('execution'),
        },
        'bundle': {
            'path': bundle_path,
            'sha256': bundle_sha,
            'schema': bundle.get('schema'),
            'id': bundle.get('id'),
            'parse_status': bundle.get('parse_status'),
            'structural_complete': bundle.get('structural_complete'),
            'coverage_ok': bundle.get('coverage_ok'),
            'record_count': bundle.get('record_count'),
            'literal_count': bundle.get('literal_count'),
            'terminator_count': bundle.get('terminator_count'),
            'standalone_count': bundle.get('standalone_count'),
            'unknown_segment_count': bundle.get('unknown_segment_count'),
            'header': header_summary,
        },
        'source': {
            'ref': source_ref,
            'relative_path': relative,
            'path': source_path,
            'sha256': source_sha,
            'size': len(source_bytes),
            'format': header.get('format'),
            'header': header_summary,
            'coverage': {
                'ok': bundle.get('coverage_ok'),
                'range_count': len(bundle.get('coverage') or []),
                'ranges_sha256': (recipe.get('offsets', {}).get('coverage', {})
                                  .get('ranges_sha256')),
            },
        },
        'r_reference': r_reference,
        'version_signature': version_signature,
        'opcode_counts': opcode_counts,
        'first_record': {
            'ordinal': first_record.get('ordinal'),
            'start': entry_offset,
            'end': first_record.get('end'),
            'opcode': first_record.get('opcode'),
            'param_count': first_record.get('param_count'),
            'param_end': first_record.get('param_end'),
            'condition_tag': first_record.get('condition_tag'),
            'condition_end': first_record.get('condition_end'),
            'raw_sha256': first_record.get('raw_sha256'),
            'parse_status': first_record.get('parse_status'),
        },
        'literal_identity': {
            'count': len(literals),
            'payload_bytes': literal_payload_bytes,
            'payload_sha256_aggregate': literal_payload_sha256,
            'text_sha256_aggregate': literal_text_sha256,
            'text_character_count': sum(len(value) for value in literal_text_values),
            'decode_status_counts': decode_status_counts,
        },
        'media': {
            'bundle_reference_keys': sorted(
                (bundle.get('references') or {}).keys()),
            'bundle_has_explicit_media_reference_table': False,
            'corpus_category_counts': (
                manifest.get('counts', {}).get('category_counts')),
            'corpus_extension_counts': (
                manifest.get('counts', {}).get('extension_counts')),
            'ota_elg_or_audio_catalog_in_profile': False,
            'media_resolution': 'native-opcode dependent; the profile has no '
                                'OTA ELG/audio catalog and the selected bundle '
                                'carries only inline/literal parser references',
            'claim_real_audio_visual': False,
        },
        'declaration': declaration,
        'pe': pe,
        'candidate_constants': {
            'bundle_id': bundle.get('id'),
            'source_sha256': source_sha,
            'source_size': len(source_bytes),
            'entry_offset': entry_offset,
            'source_base': SOURCE_BASE,
            'context_base': CONTEXT_BASE,
            'context_size': CONTEXT_SIZE,
            'decl_base': base,
            'decl_arraybase': arraybase,
        },
        'non_claims': [
            'representative scene is not the new-game opening',
            'no natural EOF or completed scene is claimed',
            'no real audio/visual or route claim is made',
            'no OTA native handler table, ctx layout, or registration vector '
            'is inferred from R',
            'no source text is translated, truncated, or sent to a model',
        ],
    }
    return contract


def _tjs_string(value: str) -> str:
    out: List[str] = ['"']
    for ch in value:
        code = ord(ch)
        if ch == '\\':
            out.append('\\\\')
        elif ch == '"':
            out.append('\\"')
        elif ch == '\n':
            out.append('\\n')
        elif ch == '\r':
            out.append('\\r')
        elif ch == '\t':
            out.append('\\t')
        elif code < 0x20:
            out.append('\\x%02x' % code)
        else:
            out.append(ch)
    out.append('"')
    return ''.join(out)


def _write_tjs_value(f: Any, value: Any) -> None:
    if value is None:
        f.write('void')
    elif value is True:
        f.write('true')
    elif value is False:
        f.write('false')
    elif isinstance(value, int):
        f.write(str(value))
    elif isinstance(value, float):
        f.write(repr(value))
    elif isinstance(value, str):
        f.write(_tjs_string(value))
    elif isinstance(value, (list, tuple)):
        f.write('[')
        for index, item in enumerate(value):
            if index:
                f.write(',')
            _write_tjs_value(f, item)
        f.write(']')
    elif isinstance(value, dict):
        f.write('%[')
        first = True
        for key, item in value.items():
            if not first:
                f.write(',')
            first = False
            f.write(_tjs_string(str(key)))
            f.write(' => ')
            _write_tjs_value(f, item)
        f.write(']')
    else:
        raise AdapterError('E_TJS_VALUE_TYPE', type(value).__name__)


def _write_tjs_assignment(path: str, name: str, value: Any,
                          tail: str = '') -> None:
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write('// generated by ota_version_adapter.py; local candidate data\n')
        f.write('global.%s = ' % name)
        _write_tjs_value(f, value)
        f.write(';\n')
        if tail:
            f.write(tail)
            if not tail.endswith('\n'):
                f.write('\n')


def _write_text(path: str, text: str) -> None:
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)


def _config_tjs(contract: Dict[str, Any]) -> str:
    c = contract['candidate_constants']
    return (
        "// generated by ota_version_adapter.py: OTA candidate boot config\n"
        "var OTAExpectedBundleId = %s;\n"
        "var OTAExpectedSourceSha = %s;\n"
        "var OTAExpectedEntryOffset = %d;\n"
        "try {\n"
        "    Scripts.execStorage('ota_scene_bridge.tjs');\n"
        "    Scripts.execStorage('ota_cold_declaration_bank_data.tjs');\n"
        "    Debug.message('[OTA][BOOT] adapter loaded source_sha=%s entry_offset=%d');\n"
        "} catch(e0) {\n"
        "    Debug.message('[OTA][BOOT][ERR] adapter load: ' + "
        "((typeof e0.message == 'String') ? e0.message : ('' + e0)));\n"
        "}\n"
        "try {\n"
        "    K09BuildBundleTarget = 'ota_scene_bundle_data.tjs';\n"
        "    K09BuildBundleId = %s;\n"
        "    K09BuildInitTarget = 'ota_initial_state.tjs';\n"
        "    K09BuildServiceTarget = 'ota_services.tjs';\n"
        "    K09BuildMode = 'diagnostic';\n"
        "    K09BuildSourceProfile = 'ota-v2-k11-declared-source';\n"
        "    K09BuildDiagnosticLabel = 'ota-k11-representative-13_4f-not-opening';\n"
        "    K09BuildExpectedSourceSha = %s;\n"
        "    K09BuildTaskId = 'ota-k11-representative-13_4f';\n"
        "    K09BuildStepBudget = 8;\n"
        "    K09BuildSkipPolicy = 'complete_current';\n"
        "    K09BuildSyntheticOnly = 0;\n"
        "    K09BuildAutostart = 1;\n"
        "    Debug.message('[OTA][BOOT] start config bundle=' + K09BuildBundleId + "
        "' entry_offset=%d');\n"
        "    var st = K09ProductStart();\n"
        "    Debug.message('[OTA][BOOT] K09ProductStart returned ' + "
        "((typeof st == 'Object') ? ('terminal=' + st.terminal) : ('type=' + typeof st)));\n"
        "} catch(e1) {\n"
        "    Debug.message('[OTA][BOOT][ERR] start: ' + "
        "((typeof e1.message == 'String') ? e1.message : ('' + e1)));\n"
        "}\n"
    ) % (
        _tjs_string(str(c['bundle_id'])),
        _tjs_string(str(c['source_sha256'])),
        int(c['entry_offset']),
        str(c['source_sha256']),
        int(c['entry_offset']),
        _tjs_string(str(c['bundle_id'])),
        _tjs_string(str(c['source_sha256'])),
        int(c['entry_offset']),
    )


_INIT_TJS = """// generated by ota_version_adapter.py: OTA declared initial state
var K09InitialState = void;
try {
    var wrapper = OTABuildInitialState();
    if (OTAMissing(wrapper)) throw new global.Exception('OTA_INITIAL_STATE_EMPTY');
    K09InitialState = wrapper;
    Debug.message('[OTA][INIT] K09InitialState set label=' + wrapper.label);
} catch(e) {
    K09InitialState = void;
    throw new global.Exception('OTA_INITIAL_STATE_FAILED:' +
        ((typeof e.message == 'String') ? e.message : ('' + e)));
}
"""

_SERVICES_TJS = """// generated by ota_version_adapter.py: OTA-only product services overlay
try {
    Scripts.execStorage('product_services.tjs');
    OTAInstallPlayerWorldAdapter();
    // The R composition module is deliberately not loaded by the OTA
    // candidate.  Create an OTA-only composition owner instead of reading a
    // possibly-missing member.
    global.K09CompositionOwner = %[kind: 'ota-composition-owner'];
    global.K09CompositionOwner.prepare_world = OTABridgePrepareWorld;
    if (!OTAMissing(global.K09Services)) {
        global.K09Services.prepare_world = OTABridgePrepareWorld;
        global.K09Services.required_roles = ['player', 'scheduler', 'host'];
    }
    global.K09SessionOptions = %[
        mode: 'diagnostic',
        diagnostic_label: 'ota-k11-representative-13_4f-not-opening',
        source_profile: 'ota-v2-k11-declared-source',
        task_id: 'ota-k11-representative-13_4f',
        step_budget: 8,
        skip_policy: 'complete_current'
    ];
    OTA_ORIGINAL_K09_REPORT_STATUS = global.K09ReportStatus;
    if (!OTAMissing(OTA_ORIGINAL_K09_REPORT_STATUS)) {
        global.K09ReportStatus = OTAK09ReportStatusWrapper;
    }
    Debug.message('[OTA][SERVICE] product_services loaded; prepare_world=OTABridgePrepareWorld; status_wrapper=' +
        ((OTAMissing(OTA_ORIGINAL_K09_REPORT_STATUS)) ? 0 : 1));
} catch(e) {
    throw new global.Exception('OTA_SERVICE_FAILED:' +
        ((typeof e.message == 'String') ? e.message : ('' + e)));
}
"""


def write_candidate_data(game_dir: str, contract: Dict[str, Any]) -> Dict[str, Any]:
    bundle_path = contract['bundle']['path']
    bundle = _read_json(bundle_path)
    descriptor = contract['declaration']['descriptor']
    c = contract['candidate_constants']
    if not os.path.isdir(game_dir):
        raise AdapterError('E_CANDIDATE_GAME_MISSING', game_dir)
    _write_tjs_assignment(
        os.path.join(game_dir, 'ota_scene_bundle_data.tjs'),
        'RSceneBundleData', [bundle],
        "global.RSceneBundleDataCount = global.RSceneBundleData.count;\n"
        "global.RSceneBundleSchema = 'r-scene-source-bundle/1';\n")
    catalog = [{
        'id': c['bundle_id'],
        'source_id': '13_4f',
        'source': '13_4f.tob',
        'storage': 'ota_scene_bundle_data.tjs',
        'source_sha256': c['source_sha256'],
        'status': 'exported',
    }]
    _write_tjs_assignment(
        os.path.join(game_dir, 'r_scene_bundle_catalog.tjs'),
        'RSceneBundleRegistryCatalog', catalog,
        "global.RSceneBundleRegistryCatalogCount = "
        "global.RSceneBundleRegistryCatalog.count;\n")
    _write_tjs_assignment(
        os.path.join(game_dir, 'ota_cold_declaration_bank_data.tjs'),
        'OTAColdDeclarationBankData', descriptor)
    _write_text(
        os.path.join(game_dir, 'ota_config.tjs'),
        _config_tjs(contract))
    _write_text(os.path.join(game_dir, 'ota_initial_state.tjs'), _INIT_TJS)
    _write_text(os.path.join(game_dir, 'ota_services.tjs'), _SERVICES_TJS)
    bridge_src = os.path.join(HERE, 'ota_scene_bridge.tjs')
    if not os.path.isfile(bridge_src):
        raise AdapterError('E_BRIDGE_SOURCE_MISSING', bridge_src)
    shutil.copyfile(bridge_src, os.path.join(game_dir, 'ota_scene_bridge.tjs'))
    return _contract_public(contract)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description='OTA V2 K11 version adapter')
    parser.add_argument('--json', action='store_true',
                        help='print safe contract metadata only')
    parser.add_argument('--write-game', default='',
                        help='optional fresh candidate game directory')
    args = parser.parse_args(argv)
    try:
        contract = derive_contract()
        if args.write_game:
            public = write_candidate_data(args.write_game, contract)
        else:
            public = _contract_public(contract)
    except AdapterError as exc:
        print('[ota-k11][FATAL] code=%s detail=%s' % (exc.code, exc.detail),
              file=sys.stderr)
        return 2
    except Exception as exc:
        print('[ota-k11][FATAL] type=%s' % type(exc).__name__, file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(public, ensure_ascii=False, sort_keys=True))
    else:
        print('[ota-k11] source=%s sha=%s size=%d entry=%d records=%d literals=%d'
              % (public['source']['ref'], public['source']['sha256'],
                 public['source']['size'],
                 public['candidate_constants']['entry_offset'],
                 public['bundle']['record_count'],
                 public['bundle']['literal_count']))
        print('[ota-k11] decl=%s sha=%s records=%d relocs=%d arrays=%d'
              % (public['declaration']['source_ref'],
                 public['declaration']['source_sha256'],
                 public['declaration']['record_count'],
                 public['declaration']['relocation_count'],
                 public['declaration']['array_slot_count']))
        print('[ota-k11] header ota(first=%s count=%s body=%s) r(first=%s count=%s body=%s)'
              % (public['version_signature']['ota']['first'],
                 public['version_signature']['ota']['count'],
                 public['version_signature']['ota']['body_offset'],
                 public['version_signature']['r_reference']['first'],
                 public['version_signature']['r_reference']['count'],
                 public['version_signature']['r_reference']['body_offset']))
    return 0


if __name__ == '__main__':
    sys.exit(main())
