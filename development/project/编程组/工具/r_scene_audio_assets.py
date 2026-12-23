#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Build a generic BGM/SE/VOICE catalog from R records, LPK indexes and
# the existing original_otr audio directory. Archives are read only.
# Audio is copied byte-for-byte; no OGG/WAV decoding or transcoding occurs.

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path

TOOL_NAME = 'r_scene_audio_assets.py'
CATALOG_FORMAT = 'r-scene-audio-catalog/1'
DEFAULT_STORAGE_PREFIX = 'audio_assets'
MERGE_SCOPE = (
    'H19 text-path SE references plus VOICE.LPK full audio census; '
    'decoded/reused bytes only'
)
MERGE_SELECTION_MODE = 'referenced-se+voice-census'
BACKSLASH = chr(92)
SLASH_CLASS = '[' + BACKSLASH + BACKSLASH + '/]'
INVALID_COMPONENT_CHARS = '<>:' + chr(34) + '|?*'
CATEGORIES = ('bgm', 'se', 'voice')
AUDIO_EXTENSIONS = frozenset((
    '.ogg', '.wav', '.opus', '.mp3', '.m4a', '.aac', '.flac',
    '.wma', '.oga', '.aif', '.aiff',
))
EXPLICIT_AUDIO_RE = re.compile(
    '^(BGM|SE|VOICE)' + SLASH_CLASS + '(.+)$', re.IGNORECASE
)
BGM_ENTRY_RE = re.compile('^bgm([0-9]+)([a-z]?)$', re.IGNORECASE)
# Same admission shape as extract_ai_route_assets.py. The final admission is
# always an exact VOICE.LPK <id>.ogg hit.
VOICE_RAW_RE = re.compile(
    bytes((1, 1)) + b'[' + bytes(range(3, 33)) + b']' + bytes((0,))
    + b'([A-Za-z][_0-9A-Za-z]{2,12})' + bytes((0,))
)
BARE_VOICE_TEXT_RE = re.compile('^[A-Za-z][_0-9A-Za-z]{2,12}$')
MISSING_ERROR_CODES = frozenset((
    'EXPLICIT_REFERENCE_NOT_IN_ARCHIVE',
    'ARCHIVE_ENTRY_NOT_FOUND',
    'ARCHIVE_READ_FAILED',
    'OUTPUT_FILE_MISSING',
))


class ToolError(Exception):
    pass


def fail(message):
    raise ToolError(message)


def parse_args():
    parser = argparse.ArgumentParser(
        description='Export R scene BGM/SE/VOICE audio and emit a TJS catalog.'
    )
    parser.add_argument('--workspace', required=True)
    parser.add_argument('--archive-root', required=True)
    parser.add_argument('--records-root')
    parser.add_argument('--reference-root')
    parser.add_argument('--out', required=True)
    parser.add_argument('--inventory-only', action='store_true')
    parser.add_argument('--all-audio', action='store_true')
    parser.add_argument(
        '--merge-base-catalog',
        help='merge mode: existing catalog TJS whose asset rows are reused verbatim',
    )
    parser.add_argument(
        '--voice-cache-root',
        help='merge mode: directory holding byte-identical VOICE.LPK cache copies',
    )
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
    )
    for path in required:
        if not path.is_file():
            fail('dependency missing: ' + str(path))


def load_media_module(workspace):
    add_import_paths(workspace)
    check_dependencies(workspace)
    try:
        import lpk_media
    except Exception as exc:
        fail('lpk_media import failed: ' + str(exc))
    return lpk_media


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


def locate_archive(archive_root, archive_name):
    direct = find_ci_file(archive_root, archive_name)
    if direct is not None:
        return direct
    wanted = archive_name.lower()
    hits = []
    for dirpath, dirnames, filenames in os.walk(str(archive_root)):
        dirnames.sort(key=str.lower)
        filenames.sort(key=str.lower)
        for filename in filenames:
            if filename.lower() == wanted:
                hits.append(Path(dirpath) / filename)
    if not hits:
        fail('archive not found: ' + archive_name + ' under ' + str(archive_root))
    hits.sort(key=lambda item: (
        0 if item.parent.name.lower() == 'set_up' else 1,
        len(item.parts),
        str(item).lower(),
    ))
    return hits[0]


def clean_relative(value):
    text = str(value).replace(BACKSLASH, '/').strip()
    parts = []
    for part in text.split('/'):
        if part in ('', '.'):
            continue
        if part == '..':
            raise ValueError('parent traversal is not allowed')
        for char in part:
            if char in INVALID_COMPONENT_CHARS or ord(char) < 32:
                raise ValueError('invalid path component')
        parts.append(part)
    if not parts:
        raise ValueError('empty path')
    return '/'.join(parts)


def entry_key(value):
    return clean_relative(value).lower()


def file_basename(value):
    text = str(value).replace(BACKSLASH, '/')
    index = text.rfind('/')
    return text[index + 1:] if index >= 0 else text


def file_stem(value):
    base = file_basename(value)
    index = base.rfind('.')
    return base[:index] if index > 0 else base


def file_ext(value):
    base = file_basename(value)
    index = base.rfind('.')
    return base[index:].lower() if index > 0 else ''


def is_audio_name(value):
    return file_ext(value) in AUDIO_EXTENSIONS


def load_archive(media, archive_root, archive_name):
    path = locate_archive(archive_root, archive_name)
    try:
        lp = media.load(str(path))
    except Exception as exc:
        fail('archive load failed: ' + archive_name + ': ' + str(exc))
    entries = {}
    base_map = {}
    all_count = 0
    all_bytes = 0
    audio_count = 0
    audio_bytes = 0
    for name in media.names(lp):
        info = media.info(lp, name)
        if info is None:
            fail('archive index returned no info for ' + name)
        actual = str(info.get('name', name))
        size = int(info.get('so') or info.get('sc') or 0)
        key = entry_key(actual)
        if key in entries:
            fail('archive duplicate normalized entry in ' + archive_name + ': ' + actual)
        record = {
            'name': actual,
            'size': size,
            'info': info,
            'is_audio': is_audio_name(actual),
        }
        entries[key] = record
        base = key.rsplit('/', 1)[-1]
        base_map.setdefault(base, []).append(record)
        all_count += 1
        all_bytes += size
        if record['is_audio']:
            audio_count += 1
            audio_bytes += size
    return {
        'name': archive_name,
        'path': path,
        'lp': lp,
        'entries': entries,
        'base_map': base_map,
        'all_count': all_count,
        'all_bytes': all_bytes,
        'audio_count': audio_count,
        'audio_bytes': audio_bytes,
    }


def close_archives(archives):
    for archive in archives.values():
        lp = archive.get('lp')
        if not isinstance(lp, dict):
            continue
        for field in ('mm', 'f'):
            handle = lp.get(field)
            if handle is not None:
                try:
                    handle.close()
                except Exception:
                    pass


def load_archives(media, archive_root):
    archives = {}
    try:
        for category, filename in (
            ('bgm', 'BGM.LPK'),
            ('se', 'SE.LPK'),
            ('voice', 'VOICE.LPK'),
        ):
            archives[category] = load_archive(media, archive_root, filename)
    except Exception:
        close_archives(archives)
        raise
    return archives


def resolve_archive_entry(archive, tail):
    try:
        key = entry_key(tail)
    except ValueError:
        return None
    record = archive['entries'].get(key)
    if record is not None:
        return record
    base = key.rsplit('/', 1)[-1]
    hits = archive['base_map'].get(base, [])
    if len(hits) == 1:
        return hits[0]
    return None


def effective_reference_root(reference_root):
    if reference_root.name.lower() == 'original_otr':
        return reference_root
    child = find_ci_dir(reference_root, 'original_otr')
    return child if child is not None else reference_root


def scan_reference_root(reference_root):
    root = effective_reference_root(reference_root)
    categories = {}
    for category in CATEGORIES:
        category_dir = find_ci_dir(root, category)
        files = {}
        file_count = 0
        byte_count = 0
        duplicate_count = 0
        if category_dir is not None:
            for dirpath, dirnames, filenames in os.walk(str(category_dir)):
                dirnames.sort(key=str.lower)
                filenames.sort(key=str.lower)
                for filename in filenames:
                    path = Path(dirpath) / filename
                    try:
                        size = path.stat().st_size
                    except OSError:
                        continue
                    file_count += 1
                    byte_count += size
                    key = filename.lower()
                    record = files.get(key)
                    if record is None:
                        files[key] = {
                            'path': path,
                            'size': size,
                            'duplicate_count': 0,
                        }
                    else:
                        record['duplicate_count'] = record['duplicate_count'] + 1
                        duplicate_count += 1
        categories[category] = {
            'dir': category_dir,
            'files': files,
            'file_count': file_count,
            'bytes': byte_count,
            'duplicate_count': duplicate_count,
        }
    return {'root': root, 'categories': categories}


def find_reference(reference, category, entry):
    category_info = reference['categories'].get(category)
    if category_info is None:
        return None
    ref_name = ('otr_' + file_stem(entry) + file_ext(entry)).lower()
    record = category_info['files'].get(ref_name)
    if record is None:
        return None
    return {
        'name': ref_name,
        'path': record['path'],
        'size': record['size'],
        'duplicate_count': record['duplicate_count'],
    }


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        while True:
            chunk = handle.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def remove_file_quiet(path):
    try:
        if path.is_file():
            path.unlink()
    except OSError:
        pass


def make_error(asset_id, code, detail):
    return {
        'asset_id': str(asset_id),
        'code': str(code),
        'detail': str(detail),
    }


def ensure_asset(assets, archive, category, entry, origin):
    entry_name = str(entry['name']).replace(BACKSLASH, '/')
    asset_id = category.upper() + '/' + entry_name
    key = asset_id.lower()
    asset = assets.get(key)
    if asset is None:
        asset = {
            'key': key,
            'asset_id': asset_id,
            'category': category,
            'archive': archive['name'],
            'entry': entry['name'],
            'source_bytes': int(entry['size']),
            'sources': [],
            'origin_tags': [],
        }
        assets[key] = asset
    if origin not in asset['origin_tags']:
        asset['origin_tags'].append(origin)
    return asset


def add_asset_source(asset, source):
    marker = (
        str(source['file_id']),
        str(source['offset']),
        str(source['opcode']),
        str(source['asset_id']),
    )
    for existing in asset['sources']:
        old = (
            str(existing['file_id']),
            str(existing['offset']),
            str(existing['opcode']),
            str(existing['asset_id']),
        )
        if old == marker:
            return False
    asset['sources'].append(source)
    return True


def classify_explicit(value):
    candidate = str(value).strip()
    match = EXPLICIT_AUDIO_RE.fullmatch(candidate)
    if match is None:
        return None
    category = match.group(1).lower()
    tail = match.group(2).strip()
    try:
        tail = clean_relative(tail)
    except ValueError as exc:
        return {
            'status': 'invalid',
            'category': category,
            'reason': str(exc),
        }
    return {
        'status': 'ok',
        'category': category,
        'tail': tail,
        'asset_id': category.upper() + '/' + tail,
    }


def records_array_from_json(data, source_id):
    if isinstance(data, dict):
        obj = data.get('object')
        if isinstance(obj, dict) and isinstance(obj.get('records'), list):
            return obj['records']
        if isinstance(data.get('records'), list):
            return data['records']
    fail('records-json missing object.records: ' + source_id)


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


def read_records(records_root, archives):
    files = find_records_files(records_root)
    if not files:
        fail('records-root contains no records.json: ' + str(records_root))
    assets = {}
    errors = []
    meta = {
        'bundle_count': 0,
        'record_count': 0,
        'string_item_count': 0,
        'explicit_candidate_count': 0,
        'explicit_archive_hit_count': 0,
        'explicit_archive_missing_count': 0,
        'explicit_invalid_count': 0,
        'bare_voice_candidate_count': 0,
        'bare_voice_text_candidate_count': 0,
        'bare_voice_legacy_candidate_count': 0,
        'bare_voice_archive_hit_count': 0,
        'bare_voice_not_in_archive_count': 0,
        'source_reference_count': 0,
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
                fail('records-json record is not an object: %s[%d]' % (source_id, record_index))
            offset = record.get('start')
            if not isinstance(offset, (str, int, float, bool)) and offset is not None:
                offset = None
            opcode = record.get('opcode')
            if not isinstance(opcode, (str, int, float, bool)) and opcode is not None:
                opcode = None
            items = record.get('items')
            if not isinstance(items, list):
                fail('records-json items is not an array: %s[%d]' % (source_id, record_index))
            for item in items:
                if not isinstance(item, dict):
                    fail('records-json item is not an object: %s[%d]' % (source_id, record_index))
                if item.get('kind') != 'string':
                    continue
                text_value = item.get('text')
                if not isinstance(text_value, str):
                    continue
                meta['string_item_count'] += 1
                explicit = classify_explicit(text_value)
                if explicit is not None:
                    meta['explicit_candidate_count'] += 1
                    if explicit['status'] == 'invalid':
                        meta['explicit_invalid_count'] += 1
                        errors.append(make_error(
                            explicit['category'].upper() + ':invalid',
                            'INVALID_AUDIO_REFERENCE',
                            explicit['reason'],
                        ))
                        continue
                    category = explicit['category']
                    entry = resolve_archive_entry(archives[category], explicit['tail'])
                    if entry is None:
                        meta['explicit_archive_missing_count'] += 1
                        errors.append(make_error(
                            explicit['asset_id'],
                            'EXPLICIT_REFERENCE_NOT_IN_ARCHIVE',
                            category.upper() + '.LPK index has no matching entry',
                        ))
                        continue
                    asset = ensure_asset(assets, archives[category], category, entry, 'records')
                    source = {
                        'file_id': source_id,
                        'offset': offset,
                        'opcode': opcode,
                        'asset_id': asset['asset_id'],
                    }
                    if add_asset_source(asset, source):
                        meta['source_reference_count'] += 1
                    meta['explicit_archive_hit_count'] += 1
                    continue
                voice_candidates = []
                stripped = text_value.strip()
                if BARE_VOICE_TEXT_RE.fullmatch(stripped) is not None:
                    voice_candidates.append(stripped)
                    meta['bare_voice_text_candidate_count'] += 1
                else:
                    try:
                        raw = text_value.encode('utf-8', 'surrogatepass')
                    except Exception:
                        raw = b''
                    for match in VOICE_RAW_RE.finditer(raw):
                        candidate = match.group(1).decode('ascii', 'ignore')
                        if candidate != '':
                            voice_candidates.append(candidate)
                            meta['bare_voice_legacy_candidate_count'] += 1
                for candidate_text in voice_candidates:
                    candidate = candidate_text.lower()
                    if candidate == '':
                        continue
                    meta['bare_voice_candidate_count'] += 1
                    entry = resolve_archive_entry(archives['voice'], candidate + '.ogg')
                    if entry is None:
                        meta['bare_voice_not_in_archive_count'] += 1
                        continue
                    asset = ensure_asset(assets, archives['voice'], 'voice', entry, 'records')
                    source = {
                        'file_id': source_id,
                        'offset': offset,
                        'opcode': opcode,
                        'asset_id': asset['asset_id'],
                    }
                    if add_asset_source(asset, source):
                        meta['source_reference_count'] += 1
                    meta['bare_voice_archive_hit_count'] += 1
    return assets, meta, errors


def merge_bgm_assets(assets, archives, meta, audio_only=False):
    archive = archives['bgm']
    meta['bgm_archive_entry_count'] = 0
    meta['bgm_archive_audio_like_count'] = 0
    for entry in sorted(archive['entries'].values(), key=lambda item: item['name'].lower()):
        meta['bgm_archive_entry_count'] += 1
        if entry['is_audio']:
            meta['bgm_archive_audio_like_count'] += 1
        if audio_only and not entry['is_audio']:
            continue
        ensure_asset(assets, archive, 'bgm', entry, 'archive_catalog')
    if meta['bgm_archive_entry_count'] == 0:
        fail('BGM.LPK contains no entries')


def merge_all_audio_assets(assets, archives, meta):
    selected_count = 0
    archive_entry_count = 0
    audio_entry_count = 0
    category_counts = {}
    for category in CATEGORIES:
        archive = archives[category]
        category_entries = sorted(
            archive['entries'].values(), key=lambda item: item['name'].lower()
        )
        category_selected = 0
        for entry in category_entries:
            if not entry['is_audio']:
                continue
            ensure_asset(assets, archive, category, entry, 'archive_catalog')
            category_selected += 1
        category_counts[category] = {
            'archive_entry_count': len(category_entries),
            'audio_entry_count': category_selected,
        }
        archive_entry_count += len(category_entries)
        audio_entry_count += category_selected
        selected_count += category_selected
    meta['all_audio_archive_entry_count'] = archive_entry_count
    meta['all_audio_audio_entry_count'] = audio_entry_count
    meta['all_audio_selected_count'] = selected_count
    meta['all_audio_category_counts'] = category_counts


def build_asset_rel(category, entry_name):
    parts = clean_relative(entry_name).split('/')
    if parts and parts[0].lower() == category:
        parts = parts[1:]
    if not parts:
        raise ValueError('empty entry path')
    return category + '/' + '/'.join(part.lower() for part in parts)


def build_plan(assets, archives, reference, storage_prefix):
    plans = []
    errors = []
    used = {}
    for key in sorted(assets):
        asset = assets[key]
        try:
            rel = build_asset_rel(asset['category'], asset['entry'])
        except ValueError as exc:
            errors.append(make_error(asset['asset_id'], 'OUTPUT_PATH_INVALID', str(exc)))
            continue
        marker = rel.lower()
        if marker in used:
            errors.append(make_error(
                asset['asset_id'],
                'OUTPUT_PATH_CONFLICT',
                'already used by ' + used[marker],
            ))
            continue
        used[marker] = asset['asset_id']
        row = {
            'key': asset['key'],
            'asset_id': asset['asset_id'],
            'category': asset['category'],
            'archive': asset['archive'],
            'entry': asset['entry'],
            'rel': rel,
            'path': storage_prefix + '/' + rel,
            'source_bytes': int(asset['source_bytes']),
            'bare_key': file_stem(asset['entry']).lower() if asset['category'] == 'voice' else '',
        }
        ref = find_reference(reference, asset['category'], asset['entry'])
        action = 'archive'
        ref_path = None
        reference_fallback = None
        reference_fallback_detail = None
        if ref is not None and ref['duplicate_count'] > 0:
            errors.append(make_error(
                asset['asset_id'],
                'REFERENCE_DUPLICATE_NAME',
                'multiple reference files named ' + ref['name'],
            ))
            reference_fallback = 'duplicate_name'
            reference_fallback_detail = ref['name']
            ref = None
        if ref is not None:
            expected = int(asset['source_bytes'])
            try:
                actual = ref['path'].stat().st_size
            except OSError as exc:
                reference_fallback = 'stat_failed'
                reference_fallback_detail = ref['name'] + ': ' + str(exc)
                ref = None
            else:
                if actual != expected:
                    reference_fallback = 'size_mismatch'
                    reference_fallback_detail = (
                        ref['name'] + ': expected ' + str(expected)
                        + ' bytes, got ' + str(actual)
                    )
                    ref = None
        if ref is not None:
            action = 'reference'
            ref_path = ref['path']
        plans.append({
            'asset': asset,
            'row': row,
            'action': action,
            'reference_path': ref_path,
            'reference_fallback': reference_fallback,
            'reference_fallback_detail': reference_fallback_detail,
        })
    return plans, errors


def build_bgm_numbers(plans):
    errors = []
    groups = {}
    for plan in plans:
        row = plan['row']
        if row['category'] != 'bgm':
            continue
        stem = file_stem(row['entry'])
        match = BGM_ENTRY_RE.fullmatch(stem)
        if match is None:
            continue
        number = int(match.group(1))
        digits = match.group(1)
        variant = match.group(2).lower()
        group = groups.setdefault(number, {'variants': {}, 'digits': {}})
        group['variants'].setdefault(variant, []).append(plan)
        group['digits'].setdefault(variant, digits)
    numbers = []
    missing_initial = 0
    zero_numbers_skipped = 0
    for number in sorted(groups):
        if number == 0:
            zero_numbers_skipped += 1
            continue
        group = groups[number]
        selected = {}
        for variant in ('', 'a', 'b'):
            candidates = group['variants'].get(variant, [])
            if not candidates:
                selected[variant] = None
                continue
            candidates = sorted(candidates, key=lambda item: item['row']['path'].lower())
            if len(candidates) > 1:
                errors.append(make_error(
                    'BGM/' + str(number),
                    'BGM_VARIANT_DUPLICATE',
                    'variant ' + (variant if variant else 'initial') + ' has multiple entries',
                ))
            selected[variant] = candidates[0]
        widths = {}
        preferred = None
        for variant in ('', 'a', 'b'):
            plan = selected.get(variant)
            if plan is None:
                continue
            digits = group['digits'].get(variant, '')
            if digits == '':
                continue
            widths[variant] = len(digits)
            if preferred is None:
                preferred = plan
        if preferred is None:
            continue
        width = widths.get('', widths.get('a', widths.get('b', len(str(number)))))
        if len(set(widths.values())) > 1:
            errors.append(make_error(
                'BGM/' + str(number),
                'BGM_NUMBER_WIDTH_CONFLICT',
                'variant digit widths differ',
            ))
        ext = file_ext(preferred['row']['entry'])
        if selected[''] is not None:
            initial = selected['']['row']['path']
            has_initial = 1
            initial_entry = file_basename(selected['']['row']['entry'])
        else:
            base_rel = preferred['row']['rel'].rsplit('/', 1)[0]
            initial_entry = 'bgm' + str(number).zfill(width) + ext
            initial = (base_rel + '/' + initial_entry).lower()
            has_initial = 0
            missing_initial += 1
        first = selected['a']['row']['path'] if selected['a'] is not None else ''
        second = selected['b']['row']['path'] if selected['b'] is not None else ''
        numbers.append({
            'number': number,
            'width': width,
            'has_initial': has_initial,
            'initial': initial,
            'initial_entry': initial_entry,
            'first': first,
            'second': second,
        })
    stats = {
        'number_count': len(numbers),
        'missing_initial_count': missing_initial,
        'zero_numbers_skipped': zero_numbers_skipped,
    }
    return numbers, stats, errors


def build_inventory(archives, reference, plans, bgm_numbers, bgm_stats, meta):
    selected = {}
    for category in CATEGORIES:
        selected[category] = {
            'asset_count': 0,
            'source_bytes': 0,
            'reference_reuse_planned': 0,
            'archive_read_planned': 0,
            'reference_reuse_miss': 0,
            'reference_reextract_planned': 0,
        }
    for plan in plans:
        category = plan['row']['category']
        item = selected[category]
        item['asset_count'] += 1
        item['source_bytes'] += int(plan['row']['source_bytes'])
        if plan['action'] == 'reference':
            item['reference_reuse_planned'] += 1
        else:
            item['archive_read_planned'] += 1
        fallback = plan.get('reference_fallback')
        if fallback is not None:
            item['reference_reuse_miss'] += 1
            if plan['action'] == 'archive':
                item['reference_reextract_planned'] += 1
    archive_stats = {}
    for category in CATEGORIES:
        archive = archives[category]
        archive_stats[category] = {
            'archive': archive['name'],
            'entry_count': archive['all_count'],
            'entry_bytes': archive['all_bytes'],
            'audio_like_count': archive['audio_count'],
            'audio_like_bytes': archive['audio_bytes'],
        }
    reference_stats = {}
    for category in CATEGORIES:
        info = reference['categories'][category]
        reference_stats[category] = {
            'file_count': info['file_count'],
            'bytes': info['bytes'],
            'duplicate_name_count': info['duplicate_count'],
        }
    reference_fallback_counts = {}
    for plan in plans:
        fallback = plan.get('reference_fallback')
        if fallback is not None:
            reference_fallback_counts[fallback] = (
                reference_fallback_counts.get(fallback, 0) + 1
            )
    return {
        'archives': archive_stats,
        'reference_root': reference_stats,
        'selected': selected,
        'planned_export_bytes': sum(int(item['source_bytes']) for item in selected.values()),
        'planned_reference_reuse_count': sum(item['reference_reuse_planned'] for item in selected.values()),
        'planned_archive_read_count': sum(item['archive_read_planned'] for item in selected.values()),
        'reference_reuse_miss_count': sum(
            item['reference_reuse_miss'] for item in selected.values()
        ),
        'reference_reextract_count': sum(
            item['reference_reextract_planned'] for item in selected.values()
        ),
        'reference_fallback_counts': reference_fallback_counts,
        'bgm': {
            'number_count': bgm_stats['number_count'],
            'missing_initial_count': bgm_stats['missing_initial_count'],
            'zero_numbers_skipped': bgm_stats['zero_numbers_skipped'],
        },
        'records': dict(meta),
    }


def build_report(mode, meta, plans, rows, errors, bgm_stats, inventory,
                 storage_prefix, timings, status_override=None,
                 selection_mode='selective', scope=None, scope_detail='',
                 source_mode=None):
    error_counts = {}
    failed_ids = set()
    missing_ids = set()
    for error in errors:
        code = str(error.get('code') or 'UNKNOWN')
        error_counts[code] = error_counts.get(code, 0) + 1
        asset_id = error.get('asset_id')
        if asset_id is not None:
            failed_ids.add(asset_id)
            if code in MISSING_ERROR_CODES:
                missing_ids.add(asset_id)
    if status_override is not None:
        status = status_override
    elif rows and errors:
        status = 'partial'
    elif rows:
        status = 'ok'
    else:
        status = 'failed'
    reference_reuse = sum(1 for row in rows if row.get('origin') == 'reference')
    archive_read = len(rows) - reference_reuse
    reference_reuse_miss = sum(
        1 for plan in plans if plan.get('reference_fallback') is not None
    )
    reference_reextract = sum(
        1 for plan in plans
        if plan.get('reference_fallback') is not None and plan['action'] == 'archive'
    )
    reference_fallback_counts = {}
    for plan in plans:
        fallback = plan.get('reference_fallback')
        if fallback is not None:
            reference_fallback_counts[fallback] = (
                reference_fallback_counts.get(fallback, 0) + 1
            )
    if source_mode is None:
        source_mode = 'records-root+full-bgm'
    if scope is None:
        scope = (
            'BGM.LPK all entries, SE/VOICE explicit R record references plus '
            'legacy bare voice candidates with exact VOICE.LPK hits; not a '
            'full original VOICE census.'
        )
    return {
        'tool': TOOL_NAME,
        'mode': mode,
        'selection_mode': selection_mode,
        'source_mode': source_mode,
        'scope': scope,
        'scope_detail': scope_detail,
        'acceptance': (
            'Archive coverage only; not a full-story acceptance. '
            'Record provenance is attached only where identifiable; '
            'missing provenance does not mean an asset is unused.'
            if selection_mode == 'all-audio'
            else 'Reference-based selection; not a full VOICE census.'
        ),
        'status': status,
        'storage_prefix': storage_prefix,
        'bundle_count': meta['bundle_count'],
        'record_count': meta['record_count'],
        'string_item_count': meta['string_item_count'],
        'explicit_candidate_count': meta['explicit_candidate_count'],
        'explicit_archive_hit_count': meta['explicit_archive_hit_count'],
        'explicit_archive_missing_count': meta['explicit_archive_missing_count'],
        'explicit_invalid_count': meta['explicit_invalid_count'],
        'bare_voice_candidate_count': meta['bare_voice_candidate_count'],
        'bare_voice_archive_hit_count': meta['bare_voice_archive_hit_count'],
        'bare_voice_not_in_archive_count': meta['bare_voice_not_in_archive_count'],
        'bare_voice_text_candidate_count': meta.get('bare_voice_text_candidate_count', 0),
        'bare_voice_legacy_candidate_count': meta.get('bare_voice_legacy_candidate_count', 0),
        'source_reference_count': meta['source_reference_count'],
        'bgm_archive_entry_count': meta.get('bgm_archive_entry_count', 0),
        'bgm_archive_audio_like_count': meta.get('bgm_archive_audio_like_count', 0),
        'all_audio_archive_entry_count': meta.get('all_audio_archive_entry_count', 0),
        'all_audio_audio_entry_count': meta.get('all_audio_audio_entry_count', 0),
        'all_audio_selected_count': meta.get('all_audio_selected_count', 0),
        'bgm_number_count': bgm_stats['number_count'],
        'bgm_missing_initial_count': bgm_stats['missing_initial_count'],
        'bgm_zero_numbers_skipped': bgm_stats['zero_numbers_skipped'],
        'unique_asset_count': len(plans),
        'planned_asset_count': len(plans),
        'catalog_asset_count': len(rows),
        'exported_asset_count': len(rows),
        'failed_asset_count': len(failed_ids),
        'missing_asset_count': len(missing_ids),
        'reference_reuse_count': reference_reuse,
        'archive_read_count': archive_read,
        'reference_reuse_miss_count': reference_reuse_miss,
        'reference_reextract_count': reference_reextract,
        'reference_size_mismatch_count': reference_fallback_counts.get('size_mismatch', 0),
        'reference_fallback_counts': reference_fallback_counts,
        'error_count': len(errors),
        'error_counts': {key: error_counts[key] for key in sorted(error_counts)},
        'inventory': inventory,
        'timing_seconds': timings,
        'errors': errors,
    }


def export_assets(plans, media, archives):
    rows = []
    errors = []
    for plan in plans:
        row = dict(plan['row'])
        asset_id = row['asset_id']
        destination = Path(plan['destination'])
        expected = int(row['source_bytes'])
        if plan['action'] == 'reference' and plan['reference_path'] is not None:
            try:
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(str(plan['reference_path']), str(destination))
                actual = destination.stat().st_size
                if actual != expected:
                    errors.append(make_error(
                        asset_id,
                        'OUTPUT_SIZE_MISMATCH',
                        'reference output expected ' + str(expected) + ' bytes, got ' + str(actual),
                    ))
                    remove_file_quiet(destination)
                else:
                    row['bytes'] = actual
                    row['content_hash'] = sha256_file(destination)
                    row['origin'] = 'reference'
                    rows.append(row)
                    continue
            except Exception as exc:
                errors.append(make_error(
                    asset_id,
                    'REFERENCE_COPY_FAILED',
                    type(exc).__name__ + ': ' + str(exc),
                ))
                remove_file_quiet(destination)
        try:
            archive = archives[row['category']]
            entry = archive['entries'].get(entry_key(row['entry']))
            if entry is None:
                errors.append(make_error(
                    asset_id,
                    'ARCHIVE_ENTRY_NOT_FOUND',
                    row['archive'] + ' has no matching entry',
                ))
                continue
            try:
                data = media.read(archive['lp'], entry['name'])
            except Exception as exc:
                errors.append(make_error(
                    asset_id,
                    'ARCHIVE_READ_FAILED',
                    type(exc).__name__ + ': ' + str(exc),
                ))
                continue
            if len(data) != expected:
                errors.append(make_error(
                    asset_id,
                    'ARCHIVE_SIZE_MISMATCH',
                    'archive read expected ' + str(expected) + ' bytes, got ' + str(len(data)),
                ))
                continue
            try:
                destination.parent.mkdir(parents=True, exist_ok=True)
                with destination.open('wb') as handle:
                    handle.write(data)
            except OSError as exc:
                errors.append(make_error(
                    asset_id,
                    'OUTPUT_WRITE_FAILED',
                    type(exc).__name__ + ': ' + str(exc),
                ))
                remove_file_quiet(destination)
                continue
            actual = destination.stat().st_size
            if actual != expected:
                errors.append(make_error(
                    asset_id,
                    'OUTPUT_VERIFY_FAILED',
                    'file expected ' + str(expected) + ' bytes, got ' + str(actual),
                ))
                remove_file_quiet(destination)
                continue
            row['bytes'] = actual
            row['content_hash'] = sha256_file(destination)
            row['origin'] = 'archive'
            rows.append(row)
        except Exception as exc:
            errors.append(make_error(
                asset_id,
                'EXPORT_UNEXPECTED',
                type(exc).__name__ + ': ' + str(exc),
            ))
            remove_file_quiet(destination)
    return rows, errors


def write_text_utf8(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8', newline=chr(10)) as handle:
        handle.write(text)


def write_json_payload(path, payload):
    write_text_utf8(path, json.dumps(payload, ensure_ascii=False, indent=2) + chr(10))


def tjs_quote(value):
    text = str(value)
    text = text.replace(BACKSLASH, BACKSLASH + BACKSLASH)
    quote = chr(39)
    text = text.replace(quote, BACKSLASH + quote)
    text = text.replace(chr(13), BACKSLASH + 'r')
    text = text.replace(chr(10), BACKSLASH + 'n')
    text = text.replace(chr(9), BACKSLASH + 't')
    return quote + text + quote


def write_catalog_json(path, storage_prefix, rows, numbers, bgm_stats, meta,
                       selection_mode='selective', scope=None, scope_detail=''):
    if scope is None:
        scope = 'BGM all entries; SE/VOICE record references; audio bytes unmodified.'
    payload = {
        'format': CATALOG_FORMAT,
        'storage_prefix': storage_prefix,
        'scope': scope,
        'scope_detail': scope_detail,
        'selection_mode': selection_mode,
        'assumptions': [
            'BGM numbers follow actual bgm<digits>[a|b] archive entries.',
            'A missing initial BGM file is represented by its computed path only.',
            'The backend exists/resolveInitial decision selects first/second.',
            'BGM number 0 is stop and has no file.',
            'Audio storage paths are relative to the game storage root.',
        ],
        'asset_count': len(rows),
        'bgm_number_count': len(numbers),
        'bgm_missing_initial_count': bgm_stats['missing_initial_count'],
        'assets': rows,
        'bgm_numbers': numbers,
    }
    write_json_payload(path, payload)


def catalog_row_fields(row):
    return (
        'key:' + tjs_quote(row['key']),
        'asset_id:' + tjs_quote(row['asset_id']),
        'category:' + tjs_quote(row['category']),
        'archive:' + tjs_quote(row['archive']),
        'entry:' + tjs_quote(row['entry']),
        'path:' + tjs_quote(row['path']),
        'bytes:' + str(int(row['bytes'])),
        'source_bytes:' + str(int(row['source_bytes'])),
        'content_hash:' + tjs_quote(row['content_hash']),
        'origin:' + tjs_quote(row['origin']),
        'bare_key:' + tjs_quote(row.get('bare_key', '')),
    )


def write_catalog_tjs(path, storage_prefix, rows, numbers,
                      selection_mode='selective', scope=None):
    if scope is None:
        scope = 'BGM all entries; SE/VOICE record references; audio bytes unmodified.'
    lines = [
        '// Generated by r_scene_audio_assets.py. Do not edit by hand.',
        '// Audio bytes are unmodified; no OGG/WAV decoder or transcoder is used.',
        '// A bgm_numbers initial path may have has_initial:0; that file is intentionally absent.',
        'var RSceneAudioAssetCatalog = %[',
        '    format:' + tjs_quote(CATALOG_FORMAT) + ',',
        '    storage_prefix:' + tjs_quote(storage_prefix) + ',',
        '    scope:' + tjs_quote(scope) + ',',
        '    selection_mode:' + tjs_quote(selection_mode) + ',',
        '    count:' + str(len(rows)) + ',',
        '    bgm_number_count:' + str(len(numbers)) + ',',
        '    assets:[',
    ]
    for index, row in enumerate(rows):
        ending = ',' if index + 1 < len(rows) else ''
        lines.append('        %[' + ', '.join(catalog_row_fields(row)) + ']' + ending)
    lines.append('    ],')
    lines.append('    bgm_numbers:[')
    for index, row in enumerate(numbers):
        fields = (
            'number:' + str(int(row['number'])),
            'width:' + str(int(row['width'])),
            'has_initial:' + str(int(row['has_initial'])),
            'initial:' + tjs_quote(row['initial']),
            'initial_entry:' + tjs_quote(row['initial_entry']),
            'first:' + tjs_quote(row['first']),
            'second:' + tjs_quote(row['second']),
        )
        ending = ',' if index + 1 < len(numbers) else ''
        lines.append('        %[' + ', '.join(fields) + ']' + ending)
    lines.append('    ]')
    lines.append('];')
    lines.append('')
    write_text_utf8(path, chr(10).join(lines))


def write_source_manifest(path, assets, source_mode='records-root+full-bgm',
                          scope=None):
    if scope is None:
        scope = 'BGM all entries; SE/VOICE record references; audio bytes unmodified.'
    entries = []
    source_count = 0
    for key in sorted(assets):
        asset = assets[key]
        sources = []
        for source in sorted(asset['sources'], key=lambda item: (
            str(item['file_id']), str(item['offset']), str(item['opcode']), str(item['asset_id'])
        )):
            sources.append({
                'file_id': source['file_id'],
                'offset': source['offset'],
                'opcode': source['opcode'],
                'asset_id': source['asset_id'],
            })
        source_count += len(sources)
        entries.append({
            'asset_id': asset['asset_id'],
            'source_count': len(sources),
            'sources': sources,
        })
    payload = {
        'source_mode': source_mode,
        'scope': scope,
        'asset_count': len(entries),
        'source_count': source_count,
        'assets': entries,
    }
    write_json_payload(path, payload)


def print_inventory(inventory, plans, errors):
    summary = {
        'planned_asset_count': len(plans),
        'planned_export_bytes': inventory['planned_export_bytes'],
        'planned_reference_reuse_count': inventory['planned_reference_reuse_count'],
        'planned_archive_read_count': inventory['planned_archive_read_count'],
        'reference_reuse_miss_count': inventory['reference_reuse_miss_count'],
        'reference_reextract_count': inventory['reference_reextract_count'],
        'selected': inventory['selected'],
        'archives': inventory['archives'],
        'reference_root': inventory['reference_root'],
        'bgm': inventory['bgm'],
        'error_count': len(errors),
    }
    print('inventory: ' + json.dumps(summary, ensure_ascii=False, sort_keys=True))


def read_catalog_base(path):
    raw = path.read_bytes()
    if raw.startswith(b'\xef\xbb\xbf'):
        fail('base catalog must be UTF-8 without BOM: ' + str(path))
    try:
        text = raw.decode('utf-8')
    except UnicodeDecodeError as exc:
        fail('base catalog is not UTF-8: ' + str(path) + ': ' + str(exc))
    if chr(13) in text:
        fail('base catalog must use LF line endings: ' + str(path))
    lines = text.split(chr(10))
    assets_start = None
    assets_end = None
    for index, line in enumerate(lines):
        stripped = line.strip()
        if assets_start is None and stripped == 'assets:[':
            assets_start = index
        elif assets_start is not None and stripped == ']':
            assets_end = index
            break
    if assets_start is None or assets_end is None:
        fail('base catalog assets block not found: ' + str(path))
    row_lines = []
    keys = set()
    for line in lines[assets_start + 1:assets_end]:
        if line.strip() == '':
            continue
        if not line.startswith('        %['):
            fail('base catalog asset block has a non-row line: ' + line[:80])
        match = re.search("key:'([^']*)'", line)
        if match is None:
            fail('base catalog row has no key: ' + line[:80])
        key = match.group(1)
        if key in keys:
            fail('base catalog duplicate key: ' + key)
        keys.add(key)
        if "category:'voice'" in line:
            fail('base catalog already contains voice rows; merge would duplicate')
        row_lines.append(line)
    count_match = re.search(r'^    count:(\d+),$', text, re.MULTILINE)
    if count_match is None:
        fail('base catalog count field not found')
    declared = int(count_match.group(1))
    if declared != len(row_lines):
        fail('base catalog declared count %d differs from %d rows' % (declared, len(row_lines)))
    prefix_match = re.search("storage_prefix:'([^']*)'", text)
    storage_prefix = prefix_match.group(1) if prefix_match else DEFAULT_STORAGE_PREFIX
    plan_line = None
    for line in lines[:assets_start]:
        if line.startswith('// plan_sha256:'):
            plan_line = line
            break
    return {
        'path': str(path),
        'sha256': hashlib.sha256(raw).hexdigest(),
        'bytes': len(raw),
        'declared_count': declared,
        'storage_prefix': storage_prefix,
        'plan_line': plan_line,
        'row_lines': row_lines,
        'keys': keys,
        'assets_start': assets_start,
        'assets_end': assets_end,
        'lines': lines,
    }


def voice_index_digest(archive):
    rows = []
    index_bytes = 0
    for entry in archive['entries'].values():
        name = str(entry['name']).replace(BACKSLASH, '/').lower()
        rows.append(name + chr(9) + str(int(entry['size'])))
        index_bytes += int(entry['size'])
    payload = chr(10).join(sorted(rows)) + chr(10)
    return hashlib.sha256(payload.encode('utf-8')).hexdigest(), index_bytes


def find_voice_cache(cache_root, entry_name):
    name = file_basename(entry_name).lower()
    direct = cache_root / name
    if direct.is_file():
        return direct
    nested = cache_root / 'voice' / name
    if nested.is_file():
        return nested
    return None


def build_voice_rows(archive, cache_root, storage_prefix):
    rows = []
    errors = []
    missing = []
    size_mismatch = []
    seen = set()
    entries = sorted(
        archive['entries'].values(),
        key=lambda item: ('voice/' + str(item['name']).replace(BACKSLASH, '/').lower()),
    )
    for entry in entries:
        if not entry['is_audio']:
            continue
        entry_name = str(entry['name']).replace(BACKSLASH, '/')
        rel = build_asset_rel('voice', entry_name)
        key = rel.lower()
        asset_id = 'VOICE/' + entry_name
        if key in seen:
            errors.append(make_error(asset_id, 'DUPLICATE_VOICE_KEY', key))
            continue
        seen.add(key)
        cache = find_voice_cache(cache_root, entry_name)
        if cache is None:
            missing.append(entry_name)
            errors.append(make_error(
                asset_id,
                'VOICE_CACHE_MISSING',
                'no byte copy under ' + str(cache_root),
            ))
            continue
        actual_size = cache.stat().st_size
        if actual_size != int(entry['size']):
            size_mismatch.append(entry_name)
            errors.append(make_error(
                asset_id,
                'VOICE_CACHE_SIZE_MISMATCH',
                'archive index %d bytes, cache %d bytes' % (int(entry['size']), actual_size),
            ))
            continue
        rows.append({
            'key': key,
            'asset_id': asset_id,
            'category': 'voice',
            'archive': archive['name'],
            'entry': entry_name,
            'path': storage_prefix + '/' + rel,
            'bytes': actual_size,
            'source_bytes': int(entry['size']),
            'content_hash': sha256_file(cache),
            'origin': 'archive',
            'bare_key': file_stem(entry_name).lower(),
        })
    return rows, errors, missing, size_mismatch


def merge_voice_catalog(workspace, archive_root, out, base_path, cache_root):
    """Merge the full VOICE.LPK audio census onto an existing catalog.

    Base rows are reused verbatim (the 436 SE rows keep their exact identity).
    Voice rows are built from the original archive index and existing
    byte-identical cache copies; no archive extraction or audio decode occurs.
    """
    prepare_out(workspace, out)
    media = load_media_module(workspace)
    base = read_catalog_base(base_path)
    archive = load_archive(media, archive_root, 'VOICE.LPK')
    try:
        voice_rows, errors, missing, size_mismatch = build_voice_rows(
            archive, cache_root, base['storage_prefix']
        )
    finally:
        close_archives({'voice': archive})
    keys = set(base['keys'])
    for row in voice_rows:
        if row['key'] in keys:
            errors.append(make_error(row['asset_id'], 'DUPLICATE_KEY', row['key']))
        keys.add(row['key'])
    index_sha, index_bytes = voice_index_digest(archive)
    total = len(base['row_lines']) + len(voice_rows)
    header = [
        '// r_scene_audio_catalog.tjs',
        '// Generated by r_scene_audio_assets.py merge mode. Do not edit by hand.',
        '// Base rows are reused verbatim from the base catalog; voice rows are the full VOICE.LPK audio census.',
        '// Voice content hashes are sha256 of existing byte-identical cache copies.',
        '// base_catalog_sha256:' + base['sha256'].upper(),
        '// voice_index_sha256:' + index_sha.upper(),
    ]
    if base['plan_line'] is not None:
        header.append(base['plan_line'])
    lines = header + [
        'var RSceneAudioAssetCatalog = %[',
        '    format:' + tjs_quote(CATALOG_FORMAT) + ',',
        '    storage_prefix:' + tjs_quote(base['storage_prefix']) + ',',
        '    scope:' + tjs_quote(MERGE_SCOPE) + ',',
        '    selection_mode:' + tjs_quote(MERGE_SELECTION_MODE) + ',',
        '    count:' + str(total) + ',',
        '    bgm_number_count:0,',
        '    assets:[',
    ]
    lines.extend(base['row_lines'])
    for index, row in enumerate(voice_rows):
        ending = ',' if index + 1 < len(voice_rows) else ''
        lines.append('        %[' + ', '.join(catalog_row_fields(row)) + ']' + ending)
    lines.extend(['    ]', '];'])
    catalog_text = chr(10).join(lines) + chr(10)
    catalog_path = out / 'r_scene_audio_catalog.tjs'
    report_path = out / 'merge_report.json'
    catalog_written = False
    if not errors:
        write_text_utf8(catalog_path, catalog_text)
        catalog_written = True
    report = {
        'schema': 'r-scene-audio-catalog-merge/1',
        'tool': TOOL_NAME,
        'mode': 'voice-census-merge',
        'status': 'ok' if not errors else 'failed',
        'base_catalog': {
            'path': base['path'],
            'sha256': base['sha256'].upper(),
            'bytes': base['bytes'],
            'rows': len(base['row_lines']),
            'declared_count': base['declared_count'],
            'storage_prefix': base['storage_prefix'],
        },
        'voice_archive': {
            'archive': archive['name'],
            'path': str(archive['path']),
            'entries': archive['all_count'],
            'index_bytes': index_bytes,
            'index_sha256': index_sha.upper(),
            'selected_audio_entries': len(voice_rows),
        },
        'voice_cache_root': str(cache_root),
        'output': ({
            'path': str(catalog_path),
            'sha256': hashlib.sha256(catalog_text.encode('utf-8')).hexdigest().upper(),
            'bytes': len(catalog_text.encode('utf-8')),
            'count': total,
            'by_category': {
                'se': len(base['row_lines']),
                'voice': len(voice_rows),
            },
            'written': catalog_written,
        } if catalog_written else None),
        'verification': {
            'voice_rows': len(voice_rows),
            'cache_missing': missing,
            'cache_size_mismatch': size_mismatch,
            'error_count': len(errors),
        },
        'errors': errors,
    }
    write_json_payload(report_path, report)
    print('mode: voice-census-merge')
    print('base: %s rows=%d sha256=%s' % (
        base['path'], len(base['row_lines']), base['sha256'].upper()))
    print('voice: entries=%d selected=%d bytes=%d index_sha256=%s' % (
        archive['all_count'], len(voice_rows), index_bytes, index_sha.upper()))
    print('merged: rows=%d (se=%d voice=%d)' % (
        total, len(base['row_lines']), len(voice_rows)))
    if catalog_written:
        print('catalog: ' + str(catalog_path))
        print('catalog_sha256: ' + report['output']['sha256'])
    print('merge_report: ' + str(report_path))
    print('errors: %d' % len(errors))
    return 0 if not errors else 1


def run(args):
    workspace = Path(args.workspace).resolve()
    archive_root = Path(args.archive_root).resolve()
    out = Path(args.out).resolve()
    if not workspace.is_dir():
        fail('workspace is not a directory: ' + str(workspace))
    if not archive_root.is_dir():
        fail('archive-root is not a directory: ' + str(archive_root))
    if args.merge_base_catalog:
        if not args.voice_cache_root:
            fail('--voice-cache-root is required with --merge-base-catalog')
        base_path = Path(args.merge_base_catalog).resolve()
        cache_root = Path(args.voice_cache_root).resolve()
        if not base_path.is_file():
            fail('merge base catalog is not a file: ' + str(base_path))
        if not cache_root.is_dir():
            fail('voice cache root is not a directory: ' + str(cache_root))
        return merge_voice_catalog(workspace, archive_root, out, base_path, cache_root)
    if not args.records_root or not args.reference_root:
        fail('--records-root and --reference-root are required except in merge mode')
    records_root = Path(args.records_root).resolve()
    reference_root = Path(args.reference_root).resolve()
    if not records_root.is_dir():
        fail('records-root is not a directory: ' + str(records_root))
    if not reference_root.is_dir():
        fail('reference-root is not a directory: ' + str(reference_root))
    storage_prefix = DEFAULT_STORAGE_PREFIX
    selection_mode = 'all-audio' if args.all_audio else 'selective'
    source_mode = (
        'records-root+all-audio' if args.all_audio else 'records-root+full-bgm'
    )
    if args.all_audio:
        scope = 'all audio archive entries'
        scope_detail = (
            'Archive-wide audio entries only; record provenance is attached '
            'where identifiable. Missing source references do not claim the '
            'asset is unused in the story, and this is not full-story acceptance.'
        )
    else:
        scope = (
            'BGM.LPK all entries, SE/VOICE explicit R record references plus '
            'legacy bare voice candidates with exact VOICE.LPK hits; not a '
            'full original VOICE census.'
        )
        scope_detail = ''
    out = prepare_out(workspace, out)
    media = load_media_module(workspace)
    start = time.monotonic()
    archives = {}
    try:
        archives = load_archives(media, archive_root)
        reference = scan_reference_root(reference_root)
        assets, meta, record_errors = read_records(records_root, archives)
        merge_bgm_assets(assets, archives, meta, audio_only=args.all_audio)
        if args.all_audio:
            merge_all_audio_assets(assets, archives, meta)
        plans, plan_errors = build_plan(assets, archives, reference, storage_prefix)
        for index, plan in enumerate(plans):
            plan['destination'] = str(out / storage_prefix / Path(*plan['row']['rel'].split('/')))
        provisional_numbers, provisional_bgm_stats, provisional_bgm_errors = build_bgm_numbers(plans)
        inventory = build_inventory(
            archives, reference, plans, provisional_numbers, provisional_bgm_stats, meta
        )
        errors = record_errors + plan_errors + provisional_bgm_errors
        errors.sort(key=lambda item: (str(item.get('asset_id')), str(item.get('code'))))
        if args.inventory_only:
            timings = {'total_seconds': round(time.monotonic() - start, 3)}
            report = build_report(
                'inventory-only', meta, plans, [], errors, provisional_bgm_stats,
                inventory, storage_prefix, timings,
                status_override='inventory_partial' if errors else 'inventory',
                selection_mode=selection_mode,
                scope=scope,
                scope_detail=scope_detail,
                source_mode=source_mode,
            )
            write_json_payload(out / 'export_report.json', report)
            print('mode: inventory-only')
            print_inventory(inventory, plans, errors)
            print('report: ' + str(out / 'export_report.json'))
            print('status: ' + report['status'])
            return 0 if plans else 1
        for category in CATEGORIES:
            (out / storage_prefix / category).mkdir(parents=True, exist_ok=True)
        export_start = time.monotonic()
        rows, export_errors = export_assets(plans, media, archives)
        export_seconds = time.monotonic() - export_start
        success_keys = set(row['key'] for row in rows)
        success_plans = [plan for plan in plans if plan['row']['key'] in success_keys]
        numbers, bgm_stats, bgm_errors = build_bgm_numbers(success_plans)
        errors = record_errors + plan_errors + export_errors + bgm_errors
        errors.sort(key=lambda item: (str(item.get('asset_id')), str(item.get('code'))))
        rows.sort(key=lambda item: (item['category'], item['key']))
        timings = {
            'export_seconds': round(export_seconds, 3),
            'total_seconds': round(time.monotonic() - start, 3),
        }
        report = build_report(
            'export', meta, plans, rows, errors, bgm_stats, inventory,
            storage_prefix, timings,
            selection_mode=selection_mode,
            scope=scope,
            scope_detail=scope_detail,
            source_mode=source_mode,
        )
        catalog_json = out / 'audio_catalog.json'
        catalog_tjs = out / 'r_scene_audio_catalog.tjs'
        source_manifest = out / 'source_manifest.json'
        report_path = out / 'export_report.json'
        write_catalog_json(
            catalog_json, storage_prefix, rows, numbers, bgm_stats, meta,
            selection_mode, scope, scope_detail,
        )
        write_catalog_tjs(
            catalog_tjs, storage_prefix, rows, numbers, selection_mode, scope
        )
        write_source_manifest(source_manifest, assets, source_mode, scope)
        write_json_payload(report_path, report)
        print('mode: export')
        print_inventory(inventory, plans, errors)
        print('audio_catalog: ' + str(catalog_json))
        print('tjs_catalog: ' + str(catalog_tjs))
        print('source_manifest: ' + str(source_manifest))
        print('export_report: ' + str(report_path))
        print('audio_assets: ' + str(out / storage_prefix))
        print('assets: %d (reference=%d archive=%d)' % (
            len(rows), report['reference_reuse_count'], report['archive_read_count']
        ))
        print('bgm_numbers: %d missing_initial=%d' % (
            bgm_stats['number_count'], bgm_stats['missing_initial_count']
        ))
        print('failures: %d (missing=%d) status=%s' % (
            report['failed_asset_count'], report['missing_asset_count'], report['status']
        ))
        print('elapsed_seconds: %.3f' % timings['total_seconds'])
        return 1 if report['status'] == 'failed' else 0
    finally:
        close_archives(archives)


def main():
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass
    try:
        return run(parse_args())
    except ToolError as exc:
        print('r_scene_audio_assets: ' + str(exc))
        return 1


if __name__ == '__main__':
    sys.exit(main())
