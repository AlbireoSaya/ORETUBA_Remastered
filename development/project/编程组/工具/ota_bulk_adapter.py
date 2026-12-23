#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OTA bulk adapter: source request -> existing runtime bundle storage.

This module owns only the batch-facing adapter layer around the frozen
contracts already used by the current OTA candidate:

  * `export_r_scene_bundle.py` owns TOB parsing/IR and the runtime bundle
    object plus `build_bundle_tjs()`; this module never re-implements them.
  * `ota_version_adapter.py` (K11) owns the TJS value/assignment writer that
    produced the runtime catalog currently consumed by
    `r_scene_bundle_registry.tjs`; this module reuses that writer verbatim.
  * `lucifen_sob_loader.py` stays the SOB owner; this adapter only records the
    authoritative per-file SOB profile from the existing source manifest.

No source text, source bytes, PE bytes or asset payload is printed by this
module.  It writes local TJS/JSON files under the authorised D/E paths only.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import sys
from typing import Any, Dict, List, Optional, Sequence

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = r'E:\ZCode Workspace\Galgame'
D_ROOT = (r'D:\E盘暂存\codex借用\ISSUE-20261011-02'
          r'\dispatch-20261031-node6-ota-bulk')
ISSUE = os.path.join(ROOT, '子代理工作区', 'ISSUE-20261011-02')

SOURCE_ROOT = os.path.join(
    ROOT, '临时', 'ISSUE-20261011-02',
    'four-source-preservation-20261025-01', 'OTA-roundtrip')
PROFILE_DIR = os.path.join(
    ISSUE, 'r-local-return-and-conditional-20261019',
    'real32-new-provider-20261025-01', '86-v2-ota-source-profile-20261027',
    'real-profile-root01')
VERSION_PROFILE = os.path.join(PROFILE_DIR, 'version_profile.json')
SOURCE_MANIFEST = os.path.join(PROFILE_DIR, 'source_manifest.json')
EXPORTER = os.path.join(
    ISSUE, 'r-local-return-and-conditional-20261019',
    'real32-new-provider-20261025-01', '73-v2-resume-20261026',
    'K02-source-partition', 'out', 'export_r_scene_bundle.py')
TOOLS = os.path.join(
    ROOT, '工程', '我们没有翅膀——格雷塔迦露德与柳木原', '编程组', '工具')
SOB_LOADER = os.path.join(TOOLS, 'lucifen_sob_loader.py')
INLINE_REFERENCE = os.path.join(TOOLS, 'lucifen_inline_expression_reference.py')
LITERAL_REFERENCE = os.path.join(TOOLS, 'lucifen_literal_run_reference.py')
K11_ADAPTER = os.path.join(HERE, 'ota_version_adapter.py')
K11_GAME = os.path.join(
    ISSUE, 'dispatch-20261031-node5-ota-k11', 'candidate', 'game')
RUNTIME_EXE = os.path.join(
    ISSUE, 'dispatch-20261031-node5-ota-k11', 'candidate', 'runtime',
    'tvpwin32.exe')
H0 = os.path.join(ISSUE, 'dispatch-20261031-node5-ota-scene-continuity')
H0_ACTIONS = os.path.join(H0, 'ota_first_scene_actions_native.tjs')
H0_VERIFICATION = os.path.join(H0, 'verification.json')
OTA_ASSET_ROOT = os.path.join(
    ROOT, '工程', '我们没有翅膀——格雷塔迦露德与柳木原',
    '资源组', 'krkr素材库', 'ota')
OTA_INVENTORY = os.path.join(OTA_ASSET_ROOT, '_清单.json')
STORY_ASSETS = os.path.join(
    ROOT, '工程', '我们没有翅膀——格雷塔迦露德与柳木原',
    '编程组', 'build', 'game', 'story_assets')
LPK_TOOL = os.path.join(
    ROOT, '工程', '我们没有翅膀R', '工具', 'lpk_patch.py')
PRIVATE_DESKTOP = os.path.join(TOOLS, 'r_private_desktop_process.py')

BUNDLE_DIR_NAME = 'ota_bulk_bundles'
BUNDLE_SCHEMA = 'r-scene-source-bundle/1'
CATALOG_SCHEMA = 'ota-bulk-bundle-catalog/1'
STATUS_EXPORTED = 'exported'
STATUS_BLOCKED = 'blocked'
STATUS_SOB = 'not_bundle_compatible'
STATUS_OPAQUE = 'opaque_asset'

ARCHIVE_BY_CATEGORY = {
    'PIC': 'PIC.LPK',
    'CHR': 'CHR.LPK',
    'SYS': 'SYS.LPK',
    'SE': 'SE.LPK',
    'BGM': 'BGM.LPK',
    'VOICE': 'VOICE.LPK',
    'MOVIE': 'DATA.LPK',
    'DATA': 'DATA.LPK',
}


class AdapterError(Exception):
    def __init__(self, code: str, detail: Any = None):
        self.code = code
        self.detail = detail
        super().__init__(code + ('' if detail is None else ': ' + str(detail)))


def sha256_file(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        while True:
            block = handle.read(1024 * 1024)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_json(path: str) -> Any:
    with open(path, 'r', encoding='utf-8') as handle:
        return json.load(handle)


def write_json(path: str, value: Any) -> None:
    parent = os.path.dirname(os.path.abspath(path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2, sort_keys=True)
        handle.write('\n')


def write_text(path: str, text: str) -> None:
    parent = os.path.dirname(os.path.abspath(path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as handle:
        handle.write(text)


def load_module(path: str, name: str) -> Any:
    if not os.path.isfile(path):
        raise AdapterError('E_MODULE_MISSING', path)
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise AdapterError('E_MODULE_IMPORT', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_exporter() -> Any:
    return load_module(EXPORTER, 'ota_bulk_exporter')


def load_k11_adapter() -> Any:
    return load_module(K11_ADAPTER, 'ota_bulk_k11_adapter')


def load_lpk_tool() -> Any:
    tool_dir = os.path.dirname(LPK_TOOL)
    if tool_dir not in sys.path:
        sys.path.insert(0, tool_dir)
    return load_module(LPK_TOOL, 'ota_bulk_lpk_tool')


def exporter_contract() -> Dict[str, Any]:
    return {
        'path': EXPORTER,
        'sha256': sha256_file(EXPORTER),
        'schema': BUNDLE_SCHEMA,
        'entrypoint': 'build_bundle',
        'tjs_writer': 'build_bundle_tjs',
    }


def _tjs_value_writer() -> Any:
    adapter = load_k11_adapter()
    writer = getattr(adapter, '_write_tjs_value', None)
    if writer is None:
        raise AdapterError('E_TJS_WRITER_MISSING', K11_ADAPTER)
    return writer


def write_catalog_tjs(path: str, rows: Sequence[Dict[str, Any]]) -> None:
    """Write the catalog with the exact value writer the current registry reads."""
    writer = _tjs_value_writer()
    parent = os.path.dirname(os.path.abspath(path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as handle:
        handle.write('// generated by ota_bulk_adapter.py; local bulk catalog\n')
        handle.write('global.RSceneBundleRegistryCatalog = ')
        writer(handle, list(rows))
        handle.write(';\n')
        handle.write(
            'global.RSceneBundleRegistryCatalogCount = '
            'global.RSceneBundleRegistryCatalog.count;\n')


def bundle_storage_rel(source_id: str) -> str:
    return BUNDLE_DIR_NAME + '/' + source_id + '.tjs'


def bundle_id_for(source_id: str, source_sha256: str) -> str:
    return '%s-%s' % (source_id, source_sha256[:12])


def catalog_row(source_id: str, source: str, source_sha256: str,
                status: str, storage: str = '', fmt: Optional[str] = None,
                size: Optional[int] = None,
                reason: Optional[str] = None) -> Dict[str, Any]:
    row: Dict[str, Any] = {
        'id': bundle_id_for(source_id, source_sha256),
        'source_id': source_id,
        'source': source,
        'storage': storage,
        'source_sha256': source_sha256,
        'status': status,
    }
    if fmt is not None:
        row['format'] = fmt
    if size is not None:
        row['bytes'] = int(size)
    if reason is not None:
        row['reason'] = reason
    return row


def registry_key(value: Any) -> str:
    """Mirror RSceneBundleRegistryKey() from the current runtime adapter."""
    if value is None:
        return ''
    key = str(value).lower()
    slash = max(key.rfind('/'), key.rfind('\\'))
    if slash >= 0:
        key = key[slash + 1:]
    if key.endswith('.tob'):
        key = key[:-4]
    return key


def lookup_row(rows: Sequence[Dict[str, Any]],
               request: str) -> Optional[Dict[str, Any]]:
    key = registry_key(request)
    for row in rows:
        if (registry_key(row.get('id')) == key or
                registry_key(row.get('source_id')) == key or
                registry_key(row.get('source')) == key):
            return row
    return None


def validate_catalog_rows(rows: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    required = ('id', 'source_id', 'source', 'storage', 'source_sha256',
                'status')
    seen: Dict[str, str] = {}
    errors: List[Dict[str, Any]] = []
    counts: Dict[str, int] = {}
    for index, row in enumerate(rows):
        for field in required:
            if field not in row:
                errors.append({'row': index, 'error': 'missing_field',
                               'field': field})
        status = str(row.get('status'))
        counts[status] = counts.get(status, 0) + 1
        for field in ('id', 'source_id'):
            key = registry_key(row.get(field))
            if not key:
                errors.append({'row': index, 'error': 'empty_key',
                               'field': field})
            elif key in seen and seen[key] != str(row.get('id')):
                errors.append({'row': index, 'error': 'duplicate_key',
                               'field': field, 'key': key})
            else:
                seen[key] = str(row.get('id'))
        if status == STATUS_EXPORTED and not row.get('storage'):
            errors.append({'row': index, 'error': 'exported_without_storage'})
        if status != STATUS_EXPORTED and row.get('storage'):
            errors.append({'row': index, 'error': 'non_exported_with_storage'})
    return {'ok': not errors, 'errors': errors, 'status_counts': counts,
            'row_count': len(rows)}


def build_bundle_storage(bundle: Dict[str, Any]) -> str:
    exporter = load_exporter()
    writer = getattr(exporter, 'build_bundle_tjs', None)
    if writer is None:
        raise AdapterError('E_BUNDLE_TJS_WRITER_MISSING', EXPORTER)
    return writer(bundle)


def write_bundle_storage(path: str, bundle: Dict[str, Any]) -> int:
    text = build_bundle_storage(bundle)
    write_text(path, text)
    return len(text.encode('utf-8'))


def module_provenance(paths: Sequence[str]) -> List[Dict[str, Any]]:
    return [{'path': path, 'sha256': sha256_file(path)}
            for path in paths if os.path.isfile(path)]


if __name__ == '__main__':
    print(json.dumps({
        'schema': CATALOG_SCHEMA,
        'source_root': SOURCE_ROOT,
        'exporter': exporter_contract(),
        'provenance': module_provenance(
            [EXPORTER, SOB_LOADER, INLINE_REFERENCE, LITERAL_REFERENCE,
             K11_ADAPTER, H0_ACTIONS]),
    }, ensure_ascii=False, indent=2))
