#!/usr/bin/env python3
# -*- coding: utf-8 -*-
'''Export Lucifen ELG assets from explicit names or bundle records.

The exporter reuses the project archive reader lpk_media and the
Lucifen-Tools elg2png.Reader. It does not implement another LPK or ELG
decoder. Original archives are opened read-only. Only a fresh output
directory is written.

Compatibility:
  --names-json keeps the original explicit-name interface.
  --records-root scans records.json files recursively and extracts only
already-confirmed archive-prefixed ELG references from string items.

The catalog keeps the requested original name, archive, archive entry,
storage path, dimensions, ELG header offsets and content hashes.
Records mode also writes source_manifest.json (locators only) and
export_report.json. Dialogue text and source bytes are never copied into
the manifest or report.
'''

from __future__ import annotations

import argparse
import atexit
import hashlib
import json
import os
import re
import shutil
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

DEFAULT_STORAGE_PREFIX = 'elg_assets/images'
BACKSLASH = chr(92)
INVALID_COMPONENT_CHARS = '<>:' + chr(34) + '|?*'

# Only archive prefixes already confirmed for static ELG resources.
ELG_ARCHIVE_PREFIXES = frozenset(('CHR', 'PIC', 'SYS'))
ELG_LIKE_RE = re.compile(
    r'^(?P<prefix>[A-Za-z0-9_]+)[\\/]'
    r'(?P<tail>[^\\/]+(?:[\\/][^\\/]+)*\.elg)$',
    re.IGNORECASE,
)
MISSING_ERROR_CODES = frozenset(('ARCHIVE_NOT_FOUND', 'ARCHIVE_ENTRY_NOT_FOUND'))

_WORKER_STATE = None
_ATEXIT_REGISTERED = False


class AssetExportError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


def fail(message):
    raise SystemExit('r_scene_elg_assets: ' + message)


def parse_args():
    parser = argparse.ArgumentParser(
        description='Export Lucifen ELG assets and emit a TJS asset catalog.'
    )
    parser.add_argument('--workspace', required=True)
    parser.add_argument('--archive-root', required=True)
    parser.add_argument('--out', required=True)
    source_group = parser.add_mutually_exclusive_group(required=True)
    source_group.add_argument('--names-json')
    source_group.add_argument('--records-root')
    parser.add_argument('--reference-root')
    parser.add_argument('--storage-prefix', default=DEFAULT_STORAGE_PREFIX)
    parser.add_argument('--workers', type=int, default=1)
    return parser.parse_args()


def add_import_paths(workspace):
    candidates = (
        workspace / '工具' / 'pylibs',
        workspace / '工具' / 'lucifen' / 'Lucifen-Tools',
        workspace / '工程' / '我们没有翅膀R' / '工具',
    )
    for candidate in reversed(candidates):
        if candidate.is_dir():
            text = str(candidate)
            if text not in sys.path:
                sys.path.insert(0, text)


def check_dependencies(workspace):
    required = (
        workspace / '工程' / '我们没有翅膀R' / '工具' / 'lpk_media.py',
        workspace / '工程' / '我们没有翅膀R' / '工具' / 'lucifen_lzss.py',
        workspace / '工具' / 'lucifen' / 'Lucifen-Tools' / 'elg2png.py',
        workspace / '工具' / 'lucifen' / 'Lucifen-Tools' / 'lpk_extractor.py',
        workspace / '工具' / 'lucifen' / 'Lucifen-Tools' / 'LPK-Keys.json',
    )
    for path in required:
        if not path.is_file():
            fail('dependency missing: ' + str(path))


def load_dependencies():
    try:
        import lpk_media
        from elg2png import Reader
        from PIL import Image
    except Exception as exc:
        fail('dependency import failed: ' + str(exc))
    return lpk_media, Reader, Image


def normalize_original_name(raw, source_label):
    text = raw.strip().replace(BACKSLASH, '/')
    parts = [part for part in text.split('/') if part not in ('', '.')]
    if not parts:
        fail(source_label + ': empty asset name')
    if any(part == '..' for part in parts):
        fail(source_label + ': parent traversal is not allowed')
    if len(parts) < 2:
        fail(source_label + ': archive directory is required')
    for part in parts:
        if any(char in part for char in INVALID_COMPONENT_CHARS):
            fail(source_label + ': invalid path component: ' + part)
    if not parts[-1].lower().endswith('.elg'):
        fail(source_label + ': only ELG assets are accepted: ' + raw)
    return '/'.join(part.upper() for part in parts)


def load_names(path):
    try:
        text = path.read_text(encoding='utf-8-sig')
        data = json.loads(text)
    except (OSError, json.JSONDecodeError) as exc:
        fail('names-json read failed: ' + str(exc))
    if not isinstance(data, list):
        fail('names-json must be a JSON array of strings')
    result = []
    seen = set()
    for index, item in enumerate(data):
        if not isinstance(item, str):
            fail('names-json[%d] must be a string' % index)
        name = normalize_original_name(item, 'names-json[%d]' % index)
        key = name.lower()
        if key in seen:
            continue
        seen.add(key)
        result.append(name)
    return result


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        while True:
            chunk = handle.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def write_text_utf8(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8', newline='\n') as handle:
        handle.write(text)


def write_json_payload(path, payload):
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    write_text_utf8(path, text + chr(10))


def find_ci_file(parent, name):
    if not parent.is_dir():
        return None
    exact = parent / name
    if exact.is_file():
        return exact
    wanted = name.lower()
    hits = []
    with os.scandir(parent) as entries:
        for entry in entries:
            if entry.is_file() and entry.name.lower() == wanted:
                hits.append(Path(entry.path))
    hits.sort(key=lambda item: str(item).lower())
    return hits[0] if hits else None


def find_ci_dir(parent, name):
    if not parent.is_dir():
        return None
    exact = parent / name
    if exact.is_dir():
        return exact
    wanted = name.lower()
    hits = []
    with os.scandir(parent) as entries:
        for entry in entries:
            if entry.is_dir() and entry.name.lower() == wanted:
                hits.append(Path(entry.path))
    hits.sort(key=lambda item: str(item).lower())
    return hits[0] if hits else None


def find_archive_path(archive_root, archive_name):
    direct = find_ci_file(archive_root, archive_name)
    if direct is not None:
        return direct
    wanted = archive_name.lower()
    hits = []
    for dirpath, dirnames, filenames in os.walk(archive_root):
        dirnames.sort(key=str.lower)
        filenames.sort(key=str.lower)
        for filename in filenames:
            if filename.lower() == wanted:
                hits.append(Path(dirpath) / filename)
    if not hits:
        raise AssetExportError(
            'ARCHIVE_NOT_FOUND',
            'archive not found: ' + archive_name + ' under ' + str(archive_root),
        )
    hits.sort(key=lambda item: (
        0 if item.parent.name.lower() == 'set_up' else 1,
        len(item.parts),
        str(item).lower(),
    ))
    return hits[0]


def find_reference_file(reference_root, category, stem):
    if reference_root is None:
        return None
    filename = 'otr_' + stem + '.png'
    bases = []
    if reference_root.name.lower() == 'original_otr':
        bases.append(reference_root)
    else:
        bases.append(reference_root)
        child = find_ci_dir(reference_root, 'original_otr')
        if child is not None:
            bases.append(child)
    seen = set()
    for base in bases:
        marker = str(base).lower()
        if marker in seen:
            continue
        seen.add(marker)
        category_dir = find_ci_dir(base, category)
        if category_dir is not None:
            hit = find_ci_file(category_dir, filename)
            if hit is not None:
                return hit
        hit = find_ci_file(base, filename)
        if hit is not None:
            return hit
    return None


def normalize_storage_prefix(raw):
    text = raw.strip().replace(BACKSLASH, '/')
    if text.startswith('/'):
        fail('storage prefix must be relative')
    parts = [part for part in text.split('/') if part not in ('', '.')]
    if not parts:
        fail('storage prefix is empty')
    if any(part == '..' for part in parts):
        fail('storage prefix parent traversal is not allowed')
    if ':' in parts[0]:
        fail('storage prefix must be storage-relative')
    return '/'.join(parts)


def prepare_out(workspace, out):
    out = out.resolve()
    try:
        out.relative_to(workspace)
    except ValueError:
        fail('--out must stay inside --workspace')
    if out == workspace:
        fail('--out must not be the workspace root')
    if out.exists():
        if not out.is_dir():
            fail('--out exists and is not a directory: ' + str(out))
        if any(out.iterdir()):
            fail('--out must be fresh or empty: ' + str(out))
    else:
        out.mkdir(parents=True)
    return out


def tjs_quote(value):
    text = str(value)
    text = text.replace(BACKSLASH, BACKSLASH + BACKSLASH)
    quote = chr(39)
    text = text.replace(quote, BACKSLASH + quote)
    text = text.replace(chr(13), BACKSLASH + 'r')
    text = text.replace(chr(10), BACKSLASH + 'n')
    text = text.replace(chr(9), BACKSLASH + 't')
    return quote + text + quote


def write_catalog_json(path, storage_prefix, rows):
    payload = {'storage_prefix': storage_prefix, 'assets': rows}
    write_json_payload(path, payload)


def write_catalog_tjs(path, storage_prefix, rows):
    lines = [
        '// Generated by r_scene_elg_assets.py. Do not edit by hand.',
        '// storage_prefix: ' + storage_prefix,
        '// content_hash is SHA-256 of the stored PNG; source_hash is SHA-256 of the ELG entry.',
        'var RSceneELGAssetCatalog = [',
    ]
    for index, row in enumerate(rows):
        fields = (
            'key:' + tjs_quote(row['key']),
            'original_name:' + tjs_quote(row['original_name']),
            'archive:' + tjs_quote(row['archive']),
            'entry:' + tjs_quote(row['entry']),
            'png_rel:' + tjs_quote(row['png_rel']),
            'path:' + tjs_quote(row['path']),
            'w:' + str(int(row['w'])),
            'h:' + str(int(row['h'])),
            'offset_x:' + str(int(row['offset_x'])),
            'offset_y:' + str(int(row['offset_y'])),
            'content_hash:' + tjs_quote(row['content_hash']),
            'source_hash:' + tjs_quote(row['source_hash']),
            'origin:' + tjs_quote(row['origin']),
            'mode:' + tjs_quote(row['mode']),
            'png_bytes:' + str(int(row['png_bytes'])),
            'source_bytes:' + str(int(row['source_bytes'])),
        )
        ending = ',' if index + 1 < len(rows) else ''
        lines.append('    %[' + ', '.join(fields) + ']' + ending)
    lines.append('];')
    lines.append('')
    write_text_utf8(path, chr(10).join(lines))


def _json_scalar(value):
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    return None


def classify_reference_text(text):
    candidate = text.strip()
    match = ELG_LIKE_RE.fullmatch(candidate)
    if match is None:
        return 'ignored', None, None
    prefix = match.group('prefix').upper()
    if prefix not in ELG_ARCHIVE_PREFIXES:
        return 'unsupported_prefix', None, prefix
    try:
        name = normalize_original_name(candidate, 'record reference')
    except SystemExit:
        return 'invalid', None, prefix
    return 'asset', name, prefix


def add_asset_source(assets, original_name, source):
    key = original_name.lower()
    asset = assets.get(key)
    if asset is None:
        asset = {
            'key': key,
            'original_name': original_name,
            'sources': [],
        }
        assets[key] = asset
    asset['sources'].append(source)
    return key


def source_id_for_path(path, root):
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.name


def load_names_assets(names_path, workspace):
    names = load_names(names_path)
    assets = {}
    source_id = source_id_for_path(names_path, workspace)
    for index, name in enumerate(names):
        add_asset_source(assets, name, {
            'source_file_id': source_id,
            'record_index': index,
            'record_offset': None,
            'opcode': None,
            'item_index': None,
        })
    meta = {
        'bundle_count': 0,
        'record_count': 0,
        'string_item_count': 0,
        'elg_like_reference_count': len(names),
        'accepted_reference_count': len(names),
        'unsupported_elg_prefix_reference_count': 0,
        'unsupported_elg_prefix_counts': {},
        'invalid_elg_reference_count': 0,
    }
    return assets, meta


def _records_walk_error(exc):
    fail('records-root walk failed: ' + str(exc))


def find_records_files(records_root):
    hits = []
    for dirpath, dirnames, filenames in os.walk(
        str(records_root), onerror=_records_walk_error
    ):
        dirnames.sort(key=str.lower)
        filenames.sort(key=str.lower)
        for filename in filenames:
            if filename.lower() == 'records.json':
                hits.append(Path(dirpath) / filename)
    hits.sort(key=lambda item: item.relative_to(records_root).as_posix().lower())
    return hits


def records_array_from_json(data, source_id):
    if isinstance(data, dict):
        records = data.get('records')
        if isinstance(records, list):
            return records
        wrapped = data.get('object')
        if isinstance(wrapped, dict):
            records = wrapped.get('records')
            if isinstance(records, list):
                return records
    fail('records-json missing records array: ' + source_id)


def load_records_assets(records_root):
    files = find_records_files(records_root)
    if not files:
        fail('records-root contains no records.json: ' + str(records_root))
    assets = {}
    meta = {
        'bundle_count': 0,
        'record_count': 0,
        'string_item_count': 0,
        'elg_like_reference_count': 0,
        'accepted_reference_count': 0,
        'unsupported_elg_prefix_reference_count': 0,
        'unsupported_elg_prefix_counts': {},
        'invalid_elg_reference_count': 0,
    }
    for path in files:
        source_id = path.relative_to(records_root).as_posix()
        try:
            text = path.read_text(encoding='utf-8-sig')
        except OSError as exc:
            fail('records-json read failed: ' + source_id + ': ' + str(exc))
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            fail('records-json parse failed: ' + source_id + ': ' + str(exc))
        records = records_array_from_json(data, source_id)
        meta['bundle_count'] += 1
        meta['record_count'] += len(records)
        for record_index, record in enumerate(records):
            if not isinstance(record, dict):
                fail('records-json record is not an object: %s[%d]' % (
                    source_id, record_index
                ))
            opcode = _json_scalar(record.get('opcode'))
            record_offset = _json_scalar(record.get('start'))
            items = record.get('items')
            if not isinstance(items, list):
                fail('records-json items is not an array: %s[%d]' % (
                    source_id, record_index
                ))
            for item_index, item in enumerate(items):
                if not isinstance(item, dict):
                    fail('records-json item is not an object: %s[%d].items[%d]' % (
                        source_id, record_index, item_index
                    ))
                if item.get('kind') != 'string':
                    continue
                meta['string_item_count'] += 1
                text_value = item.get('text')
                if not isinstance(text_value, str):
                    continue
                status, normalized_name, prefix = classify_reference_text(text_value)
                if status == 'ignored':
                    continue
                meta['elg_like_reference_count'] += 1
                if status == 'unsupported_prefix':
                    meta['unsupported_elg_prefix_reference_count'] += 1
                    counts = meta['unsupported_elg_prefix_counts']
                    counts[prefix] = counts.get(prefix, 0) + 1
                    continue
                if status == 'invalid':
                    meta['invalid_elg_reference_count'] += 1
                    continue
                meta['accepted_reference_count'] += 1
                add_asset_source(assets, normalized_name, {
                    'source_file_id': source_id,
                    'record_index': record_index,
                    'record_offset': record_offset,
                    'opcode': opcode,
                    'item_index': item_index,
                })
    return assets, meta


def build_source_manifest(source_mode, meta, assets):
    entries = []
    for key in sorted(assets):
        asset = assets[key]
        entries.append({
            'key': asset['key'],
            'original_name': asset['original_name'],
            'source_count': len(asset['sources']),
            'sources': asset['sources'],
        })
    return {
        'source_mode': source_mode,
        'bundle_count': meta['bundle_count'],
        'record_count': meta['record_count'],
        'asset_count': len(entries),
        'reference_count': sum(item['source_count'] for item in entries),
        'assets': entries,
    }


def make_asset_error(key, original_name, code, detail):
    return {
        'key': key,
        'original_name': original_name,
        'code': code,
        'detail': detail,
    }


def build_export_plan(assets, out):
    tasks = []
    errors = []
    used_png = {}
    images_root = out / 'images'
    for key in sorted(assets):
        asset = assets[key]
        original_name = asset['original_name']
        parts = original_name.split('/')
        if len(parts) < 2:
            errors.append(make_asset_error(
                key, original_name, 'INVALID_ASSET_PATH',
                'archive directory is missing',
            ))
            continue
        category = parts[0].lower()
        basename = parts[-1]
        stem = Path(basename).stem.lower()
        if not stem:
            errors.append(make_asset_error(
                key, original_name, 'INVALID_ASSET_PATH',
                'empty image stem',
            ))
            continue
        png_rel = category + '/otr_' + stem + '.png'
        png_key = png_rel.lower()
        if png_key in used_png:
            errors.append(make_asset_error(
                key, original_name, 'OUTPUT_PATH_CONFLICT',
                'image path already used by ' + used_png[png_key] + ': ' + png_rel,
            ))
            continue
        used_png[png_key] = key
        destination = images_root / Path(*png_rel.split('/'))
        tasks.append({
            'key': key,
            'original_name': original_name,
            'archive_name': parts[0].upper() + '.LPK',
            'entry': basename,
            'category': category,
            'stem': stem,
            'png_rel': png_rel,
            'destination': str(destination),
        })
    return tasks, errors


def _task_error(task, code, detail):
    return {
        'ok': False,
        'error': make_asset_error(
            task.get('key'), task.get('original_name'), code, detail
        ),
    }


def _worker_configure(workspace_text, archive_root_text, reference_root_text, storage_prefix):
    global _WORKER_STATE, _ATEXIT_REGISTERED
    if _WORKER_STATE is not None:
        _close_worker_archives()
    workspace = Path(workspace_text)
    add_import_paths(workspace)
    media, Reader, Image = load_dependencies()
    _WORKER_STATE = {
        'workspace': workspace,
        'archive_root': Path(archive_root_text),
        'reference_root': Path(reference_root_text) if reference_root_text else None,
        'storage_prefix': storage_prefix,
        'media': media,
        'Reader': Reader,
        'Image': Image,
        'archives': {},
    }
    if not _ATEXIT_REGISTERED:
        atexit.register(_close_worker_archives)
        _ATEXIT_REGISTERED = True


def _worker_initializer(workspace_text, archive_root_text, reference_root_text, storage_prefix):
    _worker_configure(
        workspace_text, archive_root_text, reference_root_text, storage_prefix
    )


def _close_worker_archives():
    state = _WORKER_STATE
    if state is None:
        return
    for cached in list(state.get('archives', {}).values()):
        lp = cached.get('lp')
        if not isinstance(lp, dict):
            continue
        for field in ('mm', 'f'):
            handle = lp.get(field)
            if handle is not None:
                try:
                    handle.close()
                except Exception:
                    pass
    state['archives'].clear()


def _get_archive(archive_name):
    state = _WORKER_STATE
    if state is None:
        raise AssetExportError(
            'WORKER_NOT_READY', 'worker archive cache is not configured'
        )
    key = archive_name.lower()
    cached = state['archives'].get(key)
    if cached is None:
        try:
            archive_path = find_archive_path(state['archive_root'], archive_name)
        except AssetExportError as exc:
            state['archives'][key] = {'error': (exc.code, exc.message)}
            raise
        except Exception as exc:
            detail = 'archive lookup failed: ' + archive_name + ': ' + str(exc)
            state['archives'][key] = {'error': ('ARCHIVE_LOOKUP_FAILED', detail)}
            raise AssetExportError('ARCHIVE_LOOKUP_FAILED', detail)
        try:
            lp = state['media'].load(str(archive_path))
        except Exception as exc:
            detail = 'archive load failed: ' + str(archive_path) + ': ' + str(exc)
            state['archives'][key] = {'error': ('ARCHIVE_LOAD_FAILED', detail)}
            raise AssetExportError('ARCHIVE_LOAD_FAILED', detail)
        cached = {'path': archive_path, 'lp': lp}
        state['archives'][key] = cached
    error = cached.get('error')
    if error is not None:
        raise AssetExportError(error[0], error[1])
    return cached


def export_task(task):
    state = _WORKER_STATE
    if state is None:
        return _task_error(task, 'WORKER_NOT_READY', 'worker archive cache is not configured')
    try:
        cached = _get_archive(task['archive_name'])
        lp = cached['lp']
        archive_path = cached['path']
        archive_entry = task['entry']
        info = state['media'].info(lp, archive_entry)
        if info is None:
            raise AssetExportError(
                'ARCHIVE_ENTRY_NOT_FOUND',
                'archive entry not found: ' + archive_entry
                + ' in ' + archive_path.name,
            )
        entry_name = str(info.get('name', archive_entry)).replace(BACKSLASH, '/')
        try:
            data = state['media'].read(lp, entry_name)
        except Exception as exc:
            raise AssetExportError(
                'ARCHIVE_READ_FAILED',
                'archive read failed: ' + entry_name + ': ' + str(exc),
            )
        source_hash = hashlib.sha256(data).hexdigest()
        try:
            reader = state['Reader'](data)
            reader.read_header()
        except Exception as exc:
            raise AssetExportError(
                'ELG_HEADER_FAILED',
                'ELG header failed for ' + task['original_name'] + ': ' + str(exc),
            )
        width = int(reader.w)
        height = int(reader.h)
        offset_x = int(reader.offset_x)
        offset_y = int(reader.offset_y)
        if width <= 0 or height <= 0:
            raise AssetExportError(
                'ELG_INVALID_SIZE',
                'invalid ELG size for ' + task['original_name'],
            )
        destination = Path(task['destination'])
        try:
            destination.parent.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise AssetExportError(
                'IMAGE_DIRECTORY_FAILED',
                'image directory create failed: ' + str(exc),
            )
        reference = find_reference_file(
            state['reference_root'], task['category'], task['stem']
        )
        if reference is not None:
            try:
                with state['Image'].open(str(reference)) as image:
                    image_size = image.size
                    mode = str(image.mode)
            except Exception as exc:
                raise AssetExportError(
                    'REFERENCE_OPEN_FAILED',
                    'reference open failed for ' + task['original_name'] + ': ' + str(exc),
                )
            if image_size != (width, height):
                raise AssetExportError(
                    'REFERENCE_SIZE_MISMATCH',
                    'reference size mismatch for ' + task['original_name']
                    + ': ' + str(image_size),
                )
            try:
                shutil.copyfile(str(reference), str(destination))
            except OSError as exc:
                raise AssetExportError(
                    'REFERENCE_COPY_FAILED',
                    'reference copy failed for ' + task['original_name'] + ': ' + str(exc),
                )
            origin = 'reference'
        else:
            try:
                image = reader.decode()
            except Exception as exc:
                raise AssetExportError(
                    'ELG_DECODE_FAILED',
                    'ELG decode failed for ' + task['original_name'] + ': ' + str(exc),
                )
            try:
                mode = str(image.mode)
                if image.size != (width, height):
                    raise AssetExportError(
                        'ELG_DECODED_SIZE_MISMATCH',
                        'decoded size mismatch for ' + task['original_name'],
                    )
                try:
                    image.save(str(destination), format='PNG')
                except Exception as exc:
                    raise AssetExportError(
                        'PNG_WRITE_FAILED',
                        'PNG write failed for ' + task['original_name'] + ': ' + str(exc),
                    )
            finally:
                image.close()
            origin = 'decoded'
        try:
            content_hash = sha256_file(destination)
            png_bytes = destination.stat().st_size
        except OSError as exc:
            raise AssetExportError(
                'PNG_HASH_FAILED',
                'PNG hash failed for ' + task['original_name'] + ': ' + str(exc),
            )
        return {
            'ok': True,
            'row': {
                'key': task['key'],
                'original_name': task['original_name'],
                'archive': archive_path.name,
                'entry': entry_name,
                'png_rel': task['png_rel'],
                'path': state['storage_prefix'] + '/' + task['png_rel'],
                'w': width,
                'h': height,
                'offset_x': offset_x,
                'offset_y': offset_y,
                'content_hash': content_hash,
                'source_hash': source_hash,
                'origin': origin,
                'mode': mode,
                'png_bytes': png_bytes,
                'source_bytes': len(data),
            },
        }
    except AssetExportError as exc:
        return _task_error(task, exc.code, exc.message)
    except Exception as exc:
        return _task_error(
            task,
            'WORKER_EXPORT_FAILED',
            type(exc).__name__ + ': ' + str(exc),
        )


def execute_export_tasks(tasks, workers, workspace, archive_root, reference_root, storage_prefix):
    if not tasks:
        return []
    if workers <= 1:
        _worker_configure(
            str(workspace),
            str(archive_root),
            str(reference_root) if reference_root is not None else None,
            storage_prefix,
        )
        try:
            return [export_task(task) for task in tasks]
        finally:
            _close_worker_archives()
    initargs = (
        str(workspace),
        str(archive_root),
        str(reference_root) if reference_root is not None else None,
        storage_prefix,
    )
    with ProcessPoolExecutor(
        max_workers=workers,
        initializer=_worker_initializer,
        initargs=initargs,
    ) as executor:
        futures = []
        submit_error = None
        for task in tasks:
            try:
                futures.append(executor.submit(export_task, task))
            except Exception as exc:
                submit_error = type(exc).__name__ + ': ' + str(exc)
                break
        results = []
        for index, task in enumerate(tasks):
            if index >= len(futures):
                results.append(_task_error(
                    task,
                    'WORKER_SUBMIT_FAILED',
                    submit_error or 'task was not submitted to the worker pool',
                ))
                continue
            try:
                results.append(futures[index].result())
            except Exception as exc:
                results.append(_task_error(
                    task,
                    'WORKER_FAILED',
                    type(exc).__name__ + ': ' + str(exc),
                ))
        return results


def merge_export_results(tasks, results):
    rows = []
    errors = []
    for index, task in enumerate(tasks):
        result = results[index] if index < len(results) else None
        if not isinstance(result, dict):
            errors.append(make_asset_error(
                task['key'], task['original_name'], 'WORKER_RESULT_INVALID',
                'worker did not return a result object',
            ))
            continue
        if result.get('ok') is True and isinstance(result.get('row'), dict):
            destination = Path(task['destination'])
            try:
                exists = destination.is_file()
            except OSError as exc:
                errors.append(make_asset_error(
                    task['key'], task['original_name'], 'OUTPUT_VERIFY_FAILED',
                    'output image verify failed: ' + str(exc),
                ))
                continue
            if not exists:
                errors.append(make_asset_error(
                    task['key'], task['original_name'], 'OUTPUT_IMAGE_MISSING',
                    'worker returned success but image does not exist: ' + task['png_rel'],
                ))
                continue
            rows.append(result['row'])
            continue
        error = result.get('error')
        if not isinstance(error, dict):
            errors.append(make_asset_error(
                task['key'], task['original_name'], 'WORKER_RESULT_INVALID',
                'worker returned no error object',
            ))
            continue
        errors.append(make_asset_error(
            task['key'],
            task['original_name'],
            str(error.get('code') or 'WORKER_FAILED'),
            str(error.get('detail') or 'worker returned an error'),
        ))
    return rows, errors


def build_export_report(source_mode, meta, assets, catalog_rows, errors, storage_prefix, workers, timings):
    error_counts = {}
    failed_keys = set()
    missing_keys = set()
    for error in errors:
        code = str(error.get('code') or 'UNKNOWN')
        error_counts[code] = error_counts.get(code, 0) + 1
        key = error.get('key')
        if key is not None:
            failed_keys.add(key)
            if code in MISSING_ERROR_CODES:
                missing_keys.add(key)
    if catalog_rows and errors:
        status = 'partial'
    elif catalog_rows:
        status = 'ok'
    else:
        status = 'failed'
    referenced = sum(1 for row in catalog_rows if row['origin'] == 'reference')
    decoded = len(catalog_rows) - referenced
    unsupported_counts = meta['unsupported_elg_prefix_counts']
    if source_mode == 'records-root':
        scope = (
            'ELG references found under the supplied records-root and confirmed '
            'archive prefixes; not a full original-resource census.'
        )
    else:
        scope = (
            'Assets explicitly listed in names-json; not a full '
            'original-resource census.'
        )
    return {
        'tool': 'r_scene_elg_assets.py',
        'source_mode': source_mode,
        'scope': scope,
        'status': status,
        'archive_prefixes': sorted(ELG_ARCHIVE_PREFIXES),
        'bundle_count': meta['bundle_count'],
        'record_count': meta['record_count'],
        'string_item_count': meta['string_item_count'],
        'elg_like_reference_count': meta['elg_like_reference_count'],
        'accepted_reference_count': meta['accepted_reference_count'],
        'unsupported_elg_prefix_reference_count': meta[
            'unsupported_elg_prefix_reference_count'
        ],
        'unsupported_elg_prefix_counts': {
            key: unsupported_counts[key] for key in sorted(unsupported_counts)
        },
        'invalid_elg_reference_count': meta['invalid_elg_reference_count'],
        'unique_asset_count': len(assets),
        'catalog_asset_count': len(catalog_rows),
        'exported_asset_count': len(catalog_rows),
        'failed_asset_count': len(failed_keys),
        'missing_asset_count': len(missing_keys),
        'reference_reuse_count': referenced,
        'decoded_count': decoded,
        'error_count': len(errors),
        'error_counts': {
            key: error_counts[key] for key in sorted(error_counts)
        },
        'errors': errors,
        'storage_prefix': storage_prefix,
        'workers': workers,
        'timing_seconds': timings,
    }


def main():
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass
    args = parse_args()
    start_time = time.monotonic()
    workspace = Path(args.workspace).resolve()
    archive_root = Path(args.archive_root).resolve()
    out = Path(args.out).resolve()
    names_path = Path(args.names_json).resolve() if args.names_json else None
    records_root = Path(args.records_root).resolve() if args.records_root else None
    reference_root = Path(args.reference_root).resolve() if args.reference_root else None
    if not workspace.is_dir():
        fail('workspace is not a directory: ' + str(workspace))
    if not archive_root.is_dir():
        fail('archive root is not a directory: ' + str(archive_root))
    if args.workers < 1:
        fail('--workers must be at least 1')
    if names_path is not None and not names_path.is_file():
        fail('names-json is not a file: ' + str(names_path))
    if records_root is not None and not records_root.is_dir():
        fail('records-root is not a directory: ' + str(records_root))
    if reference_root is not None and not reference_root.is_dir():
        fail('reference root is not a directory: ' + str(reference_root))
    storage_prefix = normalize_storage_prefix(args.storage_prefix)
    add_import_paths(workspace)
    check_dependencies(workspace)
    load_dependencies()
    out = prepare_out(workspace, out)

    collect_start = time.monotonic()
    if names_path is not None:
        source_mode = 'names-json'
        assets, meta = load_names_assets(names_path, workspace)
    else:
        source_mode = 'records-root'
        assets, meta = load_records_assets(records_root)
    collect_seconds = time.monotonic() - collect_start

    tasks, plan_errors = build_export_plan(assets, out)
    images_dir = out / 'images'
    try:
        images_dir.mkdir()
    except OSError as exc:
        fail('images directory create failed: ' + str(exc))

    export_start = time.monotonic()
    results = execute_export_tasks(
        tasks,
        args.workers,
        workspace,
        archive_root,
        reference_root,
        storage_prefix,
    )
    export_seconds = time.monotonic() - export_start

    rows, result_errors = merge_export_results(tasks, results)
    errors = plan_errors + result_errors
    errors.sort(key=lambda item: (str(item.get('key')), str(item.get('code'))))
    if source_mode == 'names-json' and errors:
        first = errors[0]
        fail(str(first['code']) + ': ' + str(first['detail']))
    rows.sort(key=lambda row: row['key'])

    total_seconds = time.monotonic() - start_time
    timings = {
        'collect_seconds': round(collect_seconds, 3),
        'export_seconds': round(export_seconds, 3),
        'total_seconds': round(total_seconds, 3),
    }
    report = build_export_report(
        source_mode,
        meta,
        assets,
        rows,
        errors,
        storage_prefix,
        args.workers,
        timings,
    )

    catalog_json = out / 'asset_catalog.json'
    catalog_tjs = out / 'r_scene_elg_catalog.tjs'
    source_manifest_path = out / 'source_manifest.json'
    export_report_path = out / 'export_report.json'
    write_catalog_json(catalog_json, storage_prefix, rows)
    write_catalog_tjs(catalog_tjs, storage_prefix, rows)
    write_json_payload(
        source_manifest_path,
        build_source_manifest(source_mode, meta, assets),
    )
    write_json_payload(export_report_path, report)

    referenced = sum(1 for row in rows if row['origin'] == 'reference')
    decoded = len(rows) - referenced
    print('source_mode: ' + source_mode)
    print('bundles: %d records: %d string_items: %d' % (
        meta['bundle_count'], meta['record_count'], meta['string_item_count']
    ))
    print('references: accepted=%d unique_assets=%d elg_like=%d unsupported=%d invalid=%d' % (
        meta['accepted_reference_count'],
        len(assets),
        meta['elg_like_reference_count'],
        meta['unsupported_elg_prefix_reference_count'],
        meta['invalid_elg_reference_count'],
    ))
    print('asset_catalog: ' + str(catalog_json))
    print('tjs_catalog: ' + str(catalog_tjs))
    print('source_manifest: ' + str(source_manifest_path))
    print('export_report: ' + str(export_report_path))
    print('images: ' + str(images_dir))
    print('assets: %d (reference=%d decoded=%d)' % (len(rows), referenced, decoded))
    print('failures: %d (missing=%d) status=%s' % (
        report['failed_asset_count'], report['missing_asset_count'], report['status']
    ))
    print('elapsed_seconds: %.3f' % total_seconds)
    return 1 if report['status'] == 'failed' else 0


if __name__ == '__main__':
    sys.exit(main())
