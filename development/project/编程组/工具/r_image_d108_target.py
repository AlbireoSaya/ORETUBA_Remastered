#!/usr/bin/env python3
# -*- coding: utf-8 -*-
'''D108 private-desktop krkrZ Layer.loadImages + universal(rule) target.

Executable command (run from the workspace root; replace <workspace> with the
absolute workspace path if needed):

  python 子代理工作区/ISSUE-20261011-02/r-local-return-and-conditional-20261019/assembled/r_image_d108_target.py --out <workspace>/w/d108-image-20261023 --image <workspace>/path/to/actual.png --rule <workspace>/path/to/actual_rule.png

The --image and --rule options are optional. Without them the tool generates
32x32 RGB old/new images and a 32x32 horizontal 0..255 grayscale rule with
Pillow. This tool starts only the self-made target fixture on a private
desktop, never the original game GUI.
'''

import argparse
import ctypes
import importlib.util
import json
import math
import os
import re
import shutil
import sys
import time
import traceback
import uuid
from ctypes import wintypes
from pathlib import Path

U32 = 0xFFFFFFFF
EXIT_OK = 0
EXIT_FAIL = 1
EXIT_INPUT = 2
EXECUTE_TIMEOUT = 60
SEM_FAILCRITICALERRORS = 0x0001
SEM_NOGPFAULTERRORBOX = 0x0002
SEM_NOOPENFILEERRORBOX = 0x8000

PROJECT = '我们没有翅膀——格雷塔迦露德与柳木原'
PROGRAM_GROUP = ('工程', PROJECT, '编程组')
BASE_TOOL_REL = PROGRAM_GROUP + ('工具', 'r_lpk_reader_verify.py')
PRIVATE_REL = PROGRAM_GROUP + ('工具', 'r_private_desktop_process.py')
UI_REL = ('工程', PROJECT, 'UI组', 'krkr', 'game', 'ui_transition.tjs')
KRRKZ_REL = ('工具', 'krkrz', 'krkrz_20171225')
ENGINE_FMT = 'tvpwin%d.exe'
FIXTURE_NAME = 'r_image_d108_fixture.tjs'
CANONICAL_FIXTURE_REL = PROGRAM_GROUP + ('演出链路', 'R_资源演出接续_20261024', 'fixtures', FIXTURE_NAME)
OLD_NAME = 'd108_old.png'
NEW_NAME = 'd108_new.png'
RULE_NAME = 'd108_rule.png'
WIDTH = 32
HEIGHT = 32
NATIVE_STAGE_W = 800
NATIVE_STAGE_H = 600
FULL_NAME = 'd108_full.png'
COMPOSITE_BEFORE_NAME = 'd108_composite_before.png'
COMPOSITE_AFTER_NAME = 'd108_composite_after.png'
COMPOSITE_MID_PREFIX = 'd108_composite_mid_'
CAPTURE_SOURCE = 'piledCopy_root_completed'

EXPECTED_CASE_IDS = [
    'loadimages_api',
    'loadimages_pixels',
    'universal_start_inflight',
    'universal_event',
    'exchange_visibility_position',
    'final_visible_pixels',
    'screenshots_saved',
    'rule_intermediate_probe',
]
EXPECTED_CASES = len(EXPECTED_CASE_IDS)

BASE = None
Image = None
run_private = None
_RUN_PRIVATE_IMPORT_ERROR = None


def _load_pillow():
    global Image
    try:
        from PIL import Image as _Image
        Image = _Image
    except Exception as exc:
        raise RuntimeError('Pillow is required: %s' % exc)


def _load_run_private(root):
    path = Path(root).joinpath(*PRIVATE_REL)
    if not path.is_file():
        raise RuntimeError('missing canonical private desktop helper: %s' % path)
    spec = importlib.util.spec_from_file_location('_r_image_d108_private_desktop_process', str(path))
    if spec is None or spec.loader is None:
        raise RuntimeError('cannot import canonical private desktop helper: %s' % path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    fn = getattr(module, 'run_private', None)
    if not callable(fn):
        raise RuntimeError('canonical private desktop helper has no callable run_private: %s' % path)
    return fn


def _load_ui_transition(root):
    path = Path(root).joinpath(*UI_REL)
    if not path.is_file():
        raise RuntimeError('missing exact UI transition source: %s' % path)
    data = path.read_bytes()
    if b'function uiTransStart' not in data:
        raise RuntimeError('UI transition source does not contain uiTransStart: %s' % path)
    return path, data, BASE.sha256_bytes(data)


def _tjs_quote(value):
    if BASE is None:
        raise RuntimeError('base harness is not initialized')
    return BASE.tjs(str(value))


def find_workspace():
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / 'AGENTS.md').is_file() and (parent / 'Galgame.md').is_file():
            return parent
    raise RuntimeError('workspace root (AGENTS.md + Galgame.md) not found above %s' % here)


def resolve_fixture(root, raw):
    if raw:
        path = Path(raw)
        if not path.is_absolute():
            path = Path.cwd() / path
        path = path.resolve()
        if not path.is_file():
            raise BASE.InputError('missing fixture: %s' % path)
        if not BASE.is_inside(path, root):
            raise BASE.BoundaryError('fixture outside workspace: %s' % path)
        return path
    canonical = root.joinpath(*CANONICAL_FIXTURE_REL)
    if canonical.is_file():
        return canonical.resolve()
    sibling = Path(__file__).resolve().with_name(FIXTURE_NAME)
    if not sibling.is_file():
        raise BASE.InputError('missing fixture: %s' % sibling)
    if not BASE.is_inside(sibling.resolve(), root):
        raise BASE.BoundaryError('fixture outside workspace: %s' % sibling)
    return sibling.resolve()


def load_base(root):
    path = root.joinpath(*BASE_TOOL_REL)
    if not path.is_file():
        raise RuntimeError('missing base harness: %s' % path)
    spec = importlib.util.spec_from_file_location('_r_image_d108_base_harness', str(path))
    if spec is None or spec.loader is None:
        raise RuntimeError('cannot load base harness: %s' % path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write_text(path, text):
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with open(str(target), 'w', encoding='utf-8', newline='') as handle:
        handle.write(text)


def strip_timestamp(line):
    if (len(line) >= 9 and line[0:2].isdigit() and line[2] == ':'
            and line[3:5].isdigit() and line[5] == ':' and line[6:8].isdigit()
            and line[8] == ' '):
        return line[9:]
    return line


def decode_console(raw):
    if raw[:2] == bytes((0xFF, 0xFE)) or raw[:2] == bytes((0xFE, 0xFF)):
        return raw.decode('utf-16', errors='replace')
    if raw[:3] == bytes((0xEF, 0xBB, 0xBF)):
        return raw.decode('utf-8-sig', errors='replace')
    if raw.count(bytes((0,))) > max(1, len(raw) // 4):
        return raw.decode('utf-16-le', errors='replace')
    return raw.decode('utf-8', errors='replace')


def set_error_mode(mode):
    kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
    fn = kernel32.SetErrorMode
    fn.argtypes = [wintypes.UINT]
    fn.restype = wintypes.UINT
    return int(fn(mode))


def build_startup(nonce, inputs):
    native = 1 if inputs.get('native_size') else 0
    template = '''Debug.startLogToFile();
try {
  global.D108Nonce = %s;
  global.D108Config = %%[];
  global.D108Config.native = %d;
  global.D108Config.stage_w = %d;
  global.D108Config.stage_h = %d;
  global.D108Config.full_w = %d;
  global.D108Config.full_h = %d;
  Scripts.execStorage('ui_transition.tjs');
  Scripts.execStorage('r_image_d108_fixture.tjs');
  D108Main();
} catch(e) {
  Debug.message('C0_FAIL ' + global.D108Nonce + ' ' + ((typeof e == 'Object') ? e.message : ('' + e)));
  System.exit();
}
'''
    return template % (
        _tjs_quote(nonce), native,
        int(inputs['stage_w']), int(inputs['stage_h']),
        int(inputs['full_w']), int(inputs['full_h']))


def _resolve_workspace_input(root, path_text, label):
    path = Path(path_text)
    if not path.is_absolute():
        path = Path.cwd() / path
    path = path.resolve()
    if not path.is_file():
        raise BASE.InputError('missing %s: %s' % (label, path))
    if not BASE.is_inside(path, root):
        raise BASE.BoundaryError('%s outside workspace: %s' % (label, path))
    return path


def _resample_lanczos():
    resampling = getattr(Image, 'Resampling', Image)
    return resampling.LANCZOS


def _open_rgb_32(path_text, root, label):
    path = _resolve_workspace_input(root, path_text, label)
    original = {
        'path': BASE.rel_posix(path, root),
        'sha256': BASE.sha256_file(path),
        'size_bytes': path.stat().st_size,
    }
    with Image.open(str(path)) as im:
        im.load()
        original['width'] = int(im.size[0])
        original['height'] = int(im.size[1])
        original['mode'] = str(im.mode)
        original['has_transparency'] = bool('transparency' in im.info or im.mode in ('RGBA', 'LA', 'P'))
        rgb = im.convert('RGB')
        if rgb.size != (WIDTH, HEIGHT):
            rgb = rgb.resize((WIDTH, HEIGHT), _resample_lanczos())
    return rgb, original


def _open_gray_32(path_text, root, label):
    path = _resolve_workspace_input(root, path_text, label)
    original = {
        'path': BASE.rel_posix(path, root),
        'sha256': BASE.sha256_file(path),
        'size_bytes': path.stat().st_size,
    }
    with Image.open(str(path)) as im:
        im.load()
        original['width'] = int(im.size[0])
        original['height'] = int(im.size[1])
        original['mode'] = str(im.mode)
        gray = im.convert('L')
        if gray.size != (WIDTH, HEIGHT):
            gray = gray.resize((WIDTH, HEIGHT), _resample_lanczos())
    return gray, original


def _open_rgb_full(path_text, root, label):
    path = _resolve_workspace_input(root, path_text, label)
    original = {
        'path': BASE.rel_posix(path, root),
        'sha256': BASE.sha256_file(path),
        'size_bytes': path.stat().st_size,
    }
    with Image.open(str(path)) as im:
        im.load()
        original['width'] = int(im.size[0])
        original['height'] = int(im.size[1])
        original['mode'] = str(im.mode)
        original['has_transparency'] = bool('transparency' in im.info or im.mode in ('RGBA', 'LA', 'P'))
        rgb = im.convert('RGB')
    return rgb, original


def _open_gray_full(path_text, root, label):
    path = _resolve_workspace_input(root, path_text, label)
    original = {
        'path': BASE.rel_posix(path, root),
        'sha256': BASE.sha256_file(path),
        'size_bytes': path.stat().st_size,
    }
    with Image.open(str(path)) as im:
        im.load()
        original['width'] = int(im.size[0])
        original['height'] = int(im.size[1])
        original['mode'] = str(im.mode)
        original['has_transparency'] = bool('transparency' in im.info or im.mode in ('RGBA', 'LA', 'P'))
        gray = im.convert('L')
    return gray, original


def _rgb_bytes(img):
    return img.convert('RGB').tobytes()


def _gray_bytes(img):
    return img.convert('L').tobytes()


def _probe_points(width, height):
    xs = sorted(set((0, max(0, width // 2), max(0, width - 1))))
    ys = sorted(set((0, max(0, height // 2), max(0, height - 1))))
    return [(x, y) for y in ys for x in xs]


def _rgb_at(expected_bytes, x, y, width):
    idx = (y * width + x) * 3
    return (expected_bytes[idx], expected_bytes[idx + 1], expected_bytes[idx + 2])


def _save_png_info(img, path, mode):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    img = img.convert(mode)
    img.save(str(path), format='PNG')
    data = path.read_bytes()
    pixels = img.tobytes()
    return {
        'path': path.name,
        'sha256': BASE.sha256_bytes(data),
        'size_bytes': len(data),
        'width': int(img.size[0]),
        'height': int(img.size[1]),
        'mode': str(img.mode),
        'pixel_sha256': BASE.sha256_bytes(pixels),
        'pixel_order': 'row-major-rgb' if mode == 'RGB' else 'row-major-gray',
    }


def _default_images(width=WIDTH, height=HEIGHT):
    old = Image.new('RGB', (width, height))
    new = Image.new('RGB', (width, height))
    old_pixels = []
    new_pixels = []
    for y in range(height):
        for x in range(width):
            old_pixels.append(((x * 8 + y * 3) % 256, (x * 3 + y * 9) % 256, (x * 5 + y * 7) % 256))
            new_pixels.append(((255 - x * 7) % 256, (x * 11 + y * 5) % 256, (y * 13 + x * 2) % 256))
    old.putdata(old_pixels)
    new.putdata(new_pixels)
    rule = Image.new('L', (width, height))
    rule_pixels = []
    for y in range(height):
        for x in range(width):
            rule_pixels.append((x * 255) // max(1, width - 1))
    rule.putdata(rule_pixels)
    return old, new, rule


def prepare_inputs(root, run_dir, image_arg, rule_arg, native_size=False):
    inputs_dir = run_dir / 'inputs'
    inputs_dir.mkdir(parents=True, exist_ok=True)
    notes = []
    image_original = None
    rule_original = None
    full = None
    if native_size:
        stage_w = NATIVE_STAGE_W
        stage_h = NATIVE_STAGE_H
        old, _, rule = _default_images(stage_w, stage_h)
        if image_arg:
            full, image_original = _open_rgb_full(image_arg, root, '--image')
            if full.size[0] < stage_w or full.size[1] < stage_h:
                raise BASE.InputError(
                    '--native-size --image must be at least %dx%d; got %dx%d'
                    % (stage_w, stage_h, full.size[0], full.size[1]))
            notes.append('actual --image is kept at its original size for the full background Layer.loadImages proof')
            notes.append(
                'transition viewport is the explicit top-left %dx%d crop of --image for the %dx%d stage; this is a test viewport, not a claim about original game placement'
                % (stage_w, stage_h, stage_w, stage_h))
            if image_original.get('has_transparency'):
                notes.append('actual --image alpha/palette transparency was discarded by RGB conversion for the RGB full-asset proof')
        else:
            full = Image.new('RGB', (1200, 600))
            full_pixels = []
            for y in range(600):
                for x in range(1200):
                    full_pixels.append(((x * 3 + y * 5) % 256, (x * 7 + y * 11) % 256, (x * 13 + y * 17) % 256))
            full.putdata(full_pixels)
            notes.append('no --image; synthetic 1200x600 full asset used')
        new = full.crop((0, 0, stage_w, stage_h))
        if rule_arg:
            rule, rule_original = _open_gray_full(rule_arg, root, '--rule')
            if rule.size != (stage_w, stage_h):
                raise BASE.InputError(
                    '--native-size --rule must be exactly %dx%d to preserve 8bpp rule pixels without scaling; got %dx%d'
                    % (stage_w, stage_h, rule.size[0], rule.size[1]))
            notes.append('actual --rule is used as an 8bpp grayscale threshold image at exactly %dx%d; no resize' % (stage_w, stage_h))
        else:
            notes.append('no --rule; synthetic %dx%d 8bpp horizontal rule used' % (stage_w, stage_h))
    else:
        stage_w = WIDTH
        stage_h = HEIGHT
        old, new, rule = _default_images(stage_w, stage_h)
        if image_arg:
            new, image_original = _open_rgb_32(image_arg, root, '--image')
            notes.append('actual --image is used as the new image; old background remains synthetic')
            if image_original.get('has_transparency'):
                notes.append('actual --image alpha/palette transparency was discarded by RGB conversion')
            if image_original.get('width') != WIDTH or image_original.get('height') != HEIGHT:
                notes.append('actual --image was resized to 32x32 with Pillow LANCZOS')
        if rule_arg:
            rule, rule_original = _open_gray_32(rule_arg, root, '--rule')
            notes.append('actual --rule is used as an 8bpp grayscale threshold image')
            if rule_original.get('width') != WIDTH or rule_original.get('height') != HEIGHT:
                notes.append('actual --rule was resized to 32x32 with Pillow LANCZOS')
    old_info = _save_png_info(old, inputs_dir / OLD_NAME, 'RGB')
    new_info = _save_png_info(new, inputs_dir / NEW_NAME, 'RGB')
    rule_info = _save_png_info(rule, inputs_dir / RULE_NAME, 'L')
    full_info = None
    if native_size:
        full_info = _save_png_info(full, inputs_dir / FULL_NAME, 'RGB')
    staged = {
        'old': old_info,
        'new': new_info,
        'rule': rule_info,
    }
    if full_info is not None:
        staged['full'] = full_info
    return {
        'native_size': bool(native_size),
        'stage_w': stage_w,
        'stage_h': stage_h,
        'full_w': int(full.size[0]) if full is not None else stage_w,
        'full_h': int(full.size[1]) if full is not None else stage_h,
        'full_name': FULL_NAME if native_size else None,
        'dir': inputs_dir,
        'old_path': inputs_dir / OLD_NAME,
        'new_path': inputs_dir / NEW_NAME,
        'rule_path': inputs_dir / RULE_NAME,
        'full_path': inputs_dir / FULL_NAME if native_size else None,
        'old': old,
        'new': new,
        'rule': rule,
        'full': full,
        'old_rgb_bytes': _rgb_bytes(old),
        'new_rgb_bytes': _rgb_bytes(new),
        'rule_gray_bytes': _gray_bytes(rule),
        'full_rgb_bytes': _rgb_bytes(full) if full is not None else None,
        'staged': staged,
        'original': {
            'image': image_original,
            'rule': rule_original,
        },
        'notes': notes,
        'pixel_compare': 'ARGB source; compare R,G,B low 24 bits only, high byte alpha ignored explicitly',
        'rule_semantics': (
            '8bpp grayscale input; staged PNG mode L; native-size requires exact %dx%d and performs no resize'
            % (stage_w, stage_h) if native_size else
            '8bpp grayscale input; non-native mode may resize actual --rule to 32x32'),
    }


def parse_case_ids(text, nonce):
    prefix = 'C0_CASE ' + nonce + ' '
    ids = []
    for raw in text.replace(chr(0), '').splitlines():
        line = strip_timestamp(raw.strip())
        if line.startswith(prefix):
            parts = line.split()
            if len(parts) >= 4:
                ids.append(parts[2])
    return ids


def parse_facts(text, nonce):
    facts = {}
    prefix = 'C0_FACT ' + nonce + ' '
    for raw in text.replace(chr(0), '').splitlines():
        line = strip_timestamp(raw.strip())
        if not line.startswith(prefix):
            continue
        body = line[len(prefix):]
        for token in body.split():
            if '=' in token:
                key, value = token.split('=', 1)
                facts[key] = value
    return facts


def parse_mid_lines(text, nonce):
    items = []
    prefix = 'C0_MID ' + nonce + ' '
    for raw in text.replace(chr(0), '').splitlines():
        line = strip_timestamp(raw.strip())
        if not line.startswith(prefix):
            continue
        rec = {'raw': line}
        body = line[len(prefix):]
        for token in body.split():
            if '=' in token:
                key, value = token.split('=', 1)
                rec[key] = value
        items.append(rec)
    return items


def _parse_pix_int(token, low, high):
    signless = token[1:] if token[:1] in ('+', '-') else token
    if not signless or signless.count('.') > 1:
        return None
    if not signless.replace('.', '', 1).isdigit():
        return None
    try:
        value = float(token)
    except Exception:
        return None
    if not math.isfinite(value) or not value.is_integer():
        return None
    value = int(value)
    if value < low or value > high:
        return None
    return value


def parse_pixels(text, nonce, bounds):
    result = {}
    prefix = 'C0_PIX ' + nonce + ' '
    for raw in text.replace(chr(0), '').splitlines():
        line = strip_timestamp(raw.strip())
        if not line.startswith(prefix):
            continue
        parts = line.split()
        if len(parts) < 9:
            continue
        tag = parts[2]
        limit = bounds.get(tag)
        if limit is None:
            continue
        try:
            x = _parse_pix_int(parts[3], 0, int(limit[0]) - 1)
            y = _parse_pix_int(parts[4], 0, int(limit[1]) - 1)
            r = _parse_pix_int(parts[5], 0, 255)
            g = _parse_pix_int(parts[6], 0, 255)
            b = _parse_pix_int(parts[7], 0, 255)
            a = _parse_pix_int(parts[8], 0, 255)
        except Exception:
            continue
        if None in (x, y, r, g, b, a):
            continue
        result.setdefault(tag, {})[(x, y)] = (r, g, b, a)
    return result


def compare_pixel_map(actual_map, expected_rgb_bytes, width, height, tag, require_full=True):
    if require_full:
        points = [(x, y) for y in range(height) for x in range(width)]
        proof = 'tjs_full_matrix'
    else:
        points = _probe_points(width, height)
        proof = 'tjs_limited_9_point_probe'
    expected_count = len(points)
    if actual_map is None:
        return {
            'tag': tag,
            'proof': proof,
            'ok': False,
            'expected_count': expected_count,
            'compared': 0,
            'mismatch_count': expected_count,
            'missing_count': expected_count,
            'first_mismatches': [],
            'alpha_non_255_count': 0,
            'alpha_policy': 'ignored_high_byte',
        }
    mismatches = []
    missing = 0
    bad = 0
    alpha_bad = 0
    for (x, y) in points:
        key = (x, y)
        expected = _rgb_at(expected_rgb_bytes, x, y, width)
        if key not in actual_map:
            missing += 1
            if len(mismatches) < 12:
                mismatches.append({'x': x, 'y': y, 'actual': None, 'expected': list(expected)})
            continue
        ar, ag, ab, aa = actual_map[key]
        if aa != 255:
            alpha_bad += 1
        if (ar, ag, ab) != expected:
            bad += 1
            if len(mismatches) < 12:
                mismatches.append({'x': x, 'y': y, 'actual': [ar, ag, ab], 'expected': list(expected)})
    return {
        'tag': tag,
        'proof': proof,
        'ok': bool(missing == 0 and bad == 0),
        'expected_count': expected_count,
        'compared': expected_count - missing,
        'mismatch_count': bad,
        'missing_count': missing,
        'first_mismatches': mismatches,
        'alpha_non_255_count': alpha_bad,
        'alpha_policy': 'ignored_high_byte',
    }


def _compare_png_to_rgb_bytes(path, expected_bytes, width, height, tag):
    path = Path(path)
    base = {
        'tag': tag,
        'proof': 'host_full_rgb_pixel_exact',
        'ok': False,
        'expected_width': width,
        'expected_height': height,
    }
    if not path.is_file():
        base['error'] = 'missing PNG: %s' % path.name
        return base
    try:
        with Image.open(str(path)) as im:
            im.load()
            base['actual_width'] = int(im.size[0])
            base['actual_height'] = int(im.size[1])
            base['actual_mode'] = str(im.mode)
            data = im.convert('RGB').tobytes()
    except Exception as exc:
        base['error'] = '%s: %s' % (type(exc).__name__, exc)
        return base
    if (base['actual_width'], base['actual_height']) != (width, height):
        base['error'] = 'PNG dimensions differ from expected full/asset dimensions'
        return base
    if len(expected_bytes) != width * height * 3:
        base['error'] = 'expected RGB byte length mismatch'
        return base
    if data == expected_bytes:
        base['ok'] = True
        base['mismatch_count'] = 0
        base['pixel_count'] = width * height
        return base
    mismatches = []
    bad = 0
    for idx in range(width * height):
        start = idx * 3
        actual = data[start:start + 3]
        expected = expected_bytes[start:start + 3]
        if actual != expected:
            bad += 1
            if len(mismatches) < 12:
                mismatches.append({
                    'x': idx % width,
                    'y': idx // width,
                    'actual': list(actual),
                    'expected': list(expected),
                })
    base['ok'] = False
    base['mismatch_count'] = bad
    base['pixel_count'] = width * height
    base['first_mismatches'] = mismatches
    return base


def run_engine_private(engine, game, savedata, nonce, arch_dir, expected_cases):
    evidence = Path(arch_dir) / 'evidence'
    evidence.mkdir(parents=True, exist_ok=True)
    tmp = Path(arch_dir) / 'tmp'
    tmp.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env['TMP'] = str(tmp)
    env['TEMP'] = str(tmp)
    env['TMPDIR'] = str(tmp)
    argv = [
        str(engine),
        str(game),
        '-datapath=' + str(savedata) + os.sep,
        '-readencoding=UTF-8',
        '-startup=startup.tjs',
        '-userconf=no',
    ]
    started_ns = time.time_ns()
    process = None
    process_error = None
    if run_private is None:
        process_error = 'canonical run_private unavailable: %s' % _RUN_PRIVATE_IMPORT_ERROR
    else:
        try:
            process = run_private(argv, str(game), env, timeout=EXECUTE_TIMEOUT)
        except Exception as exc:
            process_error = '%s: %s' % (type(exc).__name__, exc)
    finished_ns = time.time_ns()
    log_path = Path(savedata) / 'krkr.console.log'
    raw = b''
    if log_path.is_file():
        raw = log_path.read_bytes()
    (evidence / 'krkr.console.log').write_bytes(raw)
    text = decode_console(raw)
    (evidence / 'console.utf8.txt').write_text(text, encoding='utf-8')
    fresh = bool(log_path.is_file() and log_path.stat().st_mtime_ns >= started_ns)
    judged = BASE.judge_log(text, nonce, expected_cases)
    ids = parse_case_ids(text, nonce)
    id_ok = bool(ids == EXPECTED_CASE_IDS)
    receipt = process if isinstance(process, dict) else None
    returncode = receipt.get('returncode') if receipt is not None else None
    timed_out = bool(receipt.get('timed_out')) if receipt is not None else False
    cleanup_ok = bool(receipt.get('cleanup_ok')) if receipt is not None else False
    launch_error = receipt.get('launch_error') if receipt is not None else None
    desktop_name = receipt.get('desktop_name') if receipt is not None else None
    desktop_closed = bool(receipt.get('desktop_closed')) if receipt is not None else False
    process_ok = bool(
        process_error is None
        and receipt is not None
        and cleanup_ok
        and desktop_closed
        and isinstance(desktop_name, str)
        and bool(desktop_name.strip())
        and not launch_error
        and not timed_out
        and returncode == 0
    )
    return {
        'ok': bool(judged.get('ok') and id_ok and fresh and process_ok),
        'judged': judged,
        'case_ids': ids,
        'id_ok': id_ok,
        'fresh': fresh,
        'console_sha256': BASE.sha256_bytes(raw),
        'console_text': text,
        'start_ns': started_ns,
        'finish_ns': finished_ns,
        'nonce': nonce,
        'process_error': process_error,
        'process': process,
    }


def _copy_and_check_png(src, dst):
    src = Path(src)
    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    if not src.is_file():
        return {'present': False, 'valid': False, 'source': src.name}
    shutil.copyfile(str(src), str(dst))
    info = {
        'present': True,
        'source': src.name,
        'path': dst.name,
        'sha256': BASE.sha256_file(dst),
        'size_bytes': dst.stat().st_size,
    }
    try:
        with Image.open(str(dst)) as im:
            im.load()
            info['valid'] = True
            info['width'] = int(im.size[0])
            info['height'] = int(im.size[1])
            info['mode'] = str(im.mode)
    except Exception as exc:
        info['valid'] = False
        info['error'] = '%s: %s' % (type(exc).__name__, exc)
    return info


def _analyze_mid_frames(paths, old_bytes, new_bytes, width, height):
    frames = []
    order = 0
    for path in sorted(paths):
        rec = _copy_and_check_png(path, path.parent.parent / 'evidence' / 'screenshots' / path.name)
        rec['source'] = path.name
        rec['order'] = order
        rec['dimensions_ok'] = bool(rec.get('valid') and rec.get('width') == width and rec.get('height') == height)
        order += 1
        if rec.get('valid'):
            try:
                with Image.open(str(path.parent.parent / 'evidence' / 'screenshots' / path.name)) as im:
                    rgb = im.convert('RGB')
                    if rgb.size[0] < width or rgb.size[1] < height:
                        rec['analyzed'] = False
                    else:
                        crop = rgb.crop((0, 0, width, height))
                        data = crop.tobytes()
                        exact_old = 0
                        exact_new = 0
                        other = 0
                        for idx in range(width * height):
                            start = idx * 3
                            px = data[start:start + 3]
                            if px == old_bytes[start:start + 3]:
                                exact_old += 1
                            elif px == new_bytes[start:start + 3]:
                                exact_new += 1
                            else:
                                other += 1
                        rec['analyzed'] = True
                        rec['exact_old'] = exact_old
                        rec['exact_new'] = exact_new
                        rec['other'] = other
                        rec['threshold_pattern'] = bool(exact_old > 0 and exact_new > 0)
                        rec['rgb_sha256'] = BASE.sha256_bytes(data)
                        rec['_rgb'] = data
            except Exception as exc:
                rec['analyzed'] = False
                rec['analysis_error'] = '%s: %s' % (type(exc).__name__, exc)
        frames.append(rec)
    return frames


def _to_int(value):
    if value is None:
        return None
    try:
        return int(value)
    except Exception:
        return None


def _read_png_rgb_exact(path, width, height):
    with Image.open(str(path)) as im:
        im.load()
        rgb = im.convert('RGB')
        if rgb.size != (width, height):
            return None
        return rgb.tobytes()


def _rgb_changed_count(actual, expected, width, height):
    if actual is None or expected is None:
        return None
    if len(actual) != width * height * 3 or len(expected) != width * height * 3:
        return None
    changed = 0
    for idx in range(0, len(actual), 3):
        if actual[idx:idx + 3] != expected[idx:idx + 3]:
            changed += 1
    return changed


def _composite_endpoint(path, screenshots_dir, width, height, tick, kind):
    rec = _copy_and_check_png(path, Path(screenshots_dir) / Path(path).name)
    rec['source'] = Path(path).name
    rec['tick'] = tick
    rec['kind'] = kind
    rec['dimensions_ok'] = False
    rec['_rgb'] = None
    if rec.get('valid'):
        try:
            data = _read_png_rgb_exact(Path(screenshots_dir) / Path(path).name, width, height)
            if data is not None:
                rec['_rgb'] = data
                rec['rgb_sha256'] = BASE.sha256_bytes(data)
                rec['dimensions_ok'] = True
        except Exception as exc:
            rec['analysis_error'] = '%s: %s' % (type(exc).__name__, exc)
    return rec


def build_job(context):
    root = context['root']
    run_dir = context['run_dir']
    job_dir = run_dir / 'jobs' / 'd108'
    job_dir.mkdir(parents=True, exist_ok=True)
    fixture = context['fixture']
    ui_path = context['ui_path']
    ui_data = context['ui_data']
    ui_source_sha = context['ui_source_sha']
    inputs = context['inputs']
    native = bool(inputs.get('native_size'))
    stage_w = int(inputs['stage_w'])
    stage_h = int(inputs['stage_h'])
    full_w = int(inputs['full_w'])
    full_h = int(inputs['full_h'])
    verdict = {
        'schema': 'r_image_d108_target_verify/2',
        'scope': 'self-made %dx%d stage Layer.loadImages and universal(rule) ttExchange target on real krkrZ Win32/Win64; native_size=%s'
                 % (stage_w, stage_h, '1' if native else '0'),
        'native_size': native,
        'stage': {'width': stage_w, 'height': stage_h},
        'full_asset': {'width': full_w, 'height': full_h, 'name': FULL_NAME if native else None},
        'viewport': {
            'source': '--image' if native and (inputs.get('original') or {}).get('image') else ('synthetic' if native else None),
            'rect': [0, 0, stage_w, stage_h] if native else None,
            'note': 'test viewport only; not a claim about original game placement' if native else '32x32 self-made target',
        },
        'source_ui': {
            'path': BASE.rel_posix(ui_path, root),
            'sha256': ui_source_sha,
            'size_bytes': len(ui_data),
        },
        'inputs': {
            'staged': inputs['staged'],
            'original': inputs['original'],
            'notes': inputs['notes'],
            'pixel_compare': inputs['pixel_compare'],
            'rule_semantics': inputs.get('rule_semantics'),
        },
        'expected_case_ids': list(EXPECTED_CASE_IDS),
        'expected_cases': EXPECTED_CASES,
        'arches': {},
        'tested_facts': [],
        'evidence_classes': [
            'loadImages_all_1024_getMainPixel_RGB_vs_Pillow' if not native else 'native_full_layer_loadImages_saved_png_host_full_rgb_pixel_compare',
            'universal_async_event_visible_position_exchange_final_pixels',
            'rule_intermediate_probe_or_explicit_limitation',
            'piledCopy_root_composite_before_mid_after_progression',
        ],
        'capture_source': CAPTURE_SOURCE,
        'golden': False,
        'original_gui_started': False,
        'input_actions': 'none; private desktop only',
        'passed': False,
    }
    try:
        for arch, engine in (('32', context['engine32']), ('64', context['engine64'])):
            arch_dir = job_dir / ('engine' + arch)
            game = arch_dir / 'game'
            savedata = arch_dir / 'savedata'
            game.mkdir(parents=True, exist_ok=True)
            savedata.mkdir(parents=True, exist_ok=True)
            (game / 'ui_transition.tjs').write_bytes(ui_data)
            shutil.copyfile(str(fixture), str(game / FIXTURE_NAME))
            shutil.copyfile(str(inputs['old_path']), str(game / OLD_NAME))
            shutil.copyfile(str(inputs['new_path']), str(game / NEW_NAME))
            shutil.copyfile(str(inputs['rule_path']), str(game / RULE_NAME))
            if native:
                if not inputs.get('full_path'):
                    raise BASE.InputError('native-size run missing staged full asset')
                shutil.copyfile(str(inputs['full_path']), str(game / FULL_NAME))
            nonce = uuid.uuid4().hex
            write_text(game / 'startup.tjs', build_startup(nonce, inputs))
            staged = {
                'ui_transition.tjs': BASE.sha256_file(game / 'ui_transition.tjs'),
                FIXTURE_NAME: BASE.sha256_file(game / FIXTURE_NAME),
                OLD_NAME: BASE.sha256_file(game / OLD_NAME),
                NEW_NAME: BASE.sha256_file(game / NEW_NAME),
                RULE_NAME: BASE.sha256_file(game / RULE_NAME),
                'startup.tjs': BASE.sha256_file(game / 'startup.tjs'),
            }
            if native:
                staged[FULL_NAME] = BASE.sha256_file(game / FULL_NAME)
            outcome = run_engine_private(engine, game, savedata, nonce, arch_dir, EXPECTED_CASES)
            text = outcome.get('console_text', '')
            pixels = parse_pixels(text, nonce, {
                'loadimages': (full_w if native else stage_w, full_h if native else stage_h),
                'final_new': (stage_w, stage_h),
            })
            facts = parse_facts(text, nonce)
            mids = parse_mid_lines(text, nonce)
            config_alignment = {
                'expected': {
                    'native_size': '1' if native else '0',
                    'stage_width': str(stage_w),
                    'stage_height': str(stage_h),
                    'full_width': str(full_w),
                    'full_height': str(full_h),
                },
                'fixture_facts': {
                    'config_present': facts.get('config_present'),
                    'native_size': facts.get('native_size'),
                    'stage_width': facts.get('stage_width'),
                    'stage_height': facts.get('stage_height'),
                    'full_width': facts.get('full_width'),
                    'full_height': facts.get('full_height'),
                    'full_layer_width': facts.get('full_layer_width'),
                    'full_layer_height': facts.get('full_layer_height'),
                    'stage_layer_width': facts.get('stage_layer_width'),
                    'stage_layer_height': facts.get('stage_layer_height'),
                },
                'ok': False,
            }
            config_alignment['ok'] = bool(
                config_alignment['fixture_facts']['config_present'] == '1'
                and config_alignment['fixture_facts']['native_size'] == config_alignment['expected']['native_size']
                and config_alignment['fixture_facts']['stage_width'] == config_alignment['expected']['stage_width']
                and config_alignment['fixture_facts']['stage_height'] == config_alignment['expected']['stage_height']
                and config_alignment['fixture_facts']['full_width'] == config_alignment['expected']['full_width']
                and config_alignment['fixture_facts']['full_height'] == config_alignment['expected']['full_height'])
            load_w = full_w if native else stage_w
            load_h = full_h if native else stage_h
            load_expected = inputs['full_rgb_bytes'] if native else inputs['new_rgb_bytes']
            load_check = compare_pixel_map(
                pixels.get('loadimages'), load_expected, load_w, load_h,
                'loadimages', require_full=not native)
            final_check = compare_pixel_map(
                pixels.get('final_new'), inputs['new_rgb_bytes'], stage_w, stage_h,
                'final_new', require_full=not native)
            screenshots_dir = arch_dir / 'evidence' / 'screenshots'
            screenshots_dir.mkdir(parents=True, exist_ok=True)
            final_shot = _copy_and_check_png(game / 'd108_final_new.png', screenshots_dir / 'd108_final_new.png')
            load_shot = _copy_and_check_png(game / 'd108_loadimages.png', screenshots_dir / 'd108_loadimages.png')
            root_shot = _copy_and_check_png(game / 'd108_final_root.png', screenshots_dir / 'd108_final_root.png')
            load_host = _compare_png_to_rgb_bytes(
                screenshots_dir / 'd108_loadimages.png', load_expected, load_w, load_h,
                'native_full_load_host' if native else 'loadimages_host')
            final_host = _compare_png_to_rgb_bytes(
                screenshots_dir / 'd108_final_new.png', inputs['new_rgb_bytes'], stage_w, stage_h,
                'final_new_host')
            native_full_host = load_host if native else None
            mid_paths = sorted([p for p in game.glob(COMPOSITE_MID_PREFIX + '*.png')])
            mid_frames = _analyze_mid_frames(
                mid_paths, inputs['old_rgb_bytes'], inputs['new_rgb_bytes'], stage_w, stage_h)
            mid_log_by_file = {}
            for rec in mids:
                fname = rec.get('file')
                if fname:
                    mid_log_by_file[fname] = rec
            for rec in mid_frames:
                log = mid_log_by_file.get(rec.get('source'))
                if log:
                    rec['tick'] = _to_int(log.get('tick'))
                    rec['elapsed_tick'] = _to_int(log.get('elapsed'))
                    rec['kind'] = log.get('kind')
                    rec['by'] = log.get('by')
                    rec['log_index'] = _to_int(log.get('index'))
                    rec['log_ok'] = (log.get('ok') == '1')
            before_sample = _composite_endpoint(
                game / COMPOSITE_BEFORE_NAME, screenshots_dir, stage_w, stage_h,
                _to_int(facts.get('composite_before_tick')), facts.get('composite_before_kind'))
            after_sample = _composite_endpoint(
                game / COMPOSITE_AFTER_NAME, screenshots_dir, stage_w, stage_h,
                _to_int(facts.get('composite_after_tick')), facts.get('composite_after_kind'))
            before_rgb = before_sample.get('_rgb')
            after_rgb = after_sample.get('_rgb')
            for rec in mid_frames:
                rec['before_to_mid_changed_pixels'] = _rgb_changed_count(
                    before_rgb, rec.get('_rgb'), stage_w, stage_h)
                rec['mid_to_after_changed_pixels'] = _rgb_changed_count(
                    rec.get('_rgb'), after_rgb, stage_w, stage_h)
            progress = False
            for rec in mid_frames:
                b2 = rec.get('before_to_mid_changed_pixels')
                m2 = rec.get('mid_to_after_changed_pixels')
                if b2 is not None and m2 is not None and b2 > 0 and m2 > 0:
                    progress = True
            unique_mid_hashes = []
            for rec in mid_frames:
                h = rec.get('rgb_sha256')
                if h and h not in unique_mid_hashes:
                    unique_mid_hashes.append(h)
            after_mismatch = _rgb_changed_count(after_rgb, inputs['new_rgb_bytes'], stage_w, stage_h)
            mid_dimensions_ok = bool(
                len(mid_frames) > 0 and all(m.get('dimensions_ok') for m in mid_frames))
            capture_ok = bool(before_sample.get('dimensions_ok') and after_sample.get('dimensions_ok'))
            if not capture_ok:
                composite_limitation = 'composite_before/composite_after missing or invalid dimensions; no transition progression proven'
            elif not mid_dimensions_ok:
                composite_limitation = 'no valid composite_mid files; no transition progression proven'
            elif not progress:
                composite_limitation = 'composite samples present but no intermediate differs from both endpoints; no transition progression proven (UNKNOWN)'
            else:
                composite_limitation = 'piledCopy of target root layers only; not original rendered framebuffer/timing/route equivalence'
            before_public = dict(before_sample)
            before_public.pop('_rgb', None)
            after_public = dict(after_sample)
            after_public.pop('_rgb', None)
            mid_public = []
            for rec in mid_frames:
                item = dict(rec)
                item.pop('_rgb', None)
                mid_public.append(item)
            for rec in mid_frames:
                rec.pop('_rgb', None)
            threshold_frames = [m for m in mid_frames if m.get('analyzed') and m.get('threshold_pattern')]
            composite = {
                'capture_source': CAPTURE_SOURCE,
                'capture_path': CAPTURE_SOURCE,
                'hypothesis': True,
                'original_framebuffer_equivalence': False,
                'semantics': 'target root layer pile only; not original game rendered framebuffer equivalence',
                'stage_width': stage_w,
                'stage_height': stage_h,
                'before': before_public,
                'mids': mid_public,
                'after': after_public,
                'missing': (
                    ([COMPOSITE_BEFORE_NAME] if not before_public.get('dimensions_ok') else [])
                    + ([COMPOSITE_AFTER_NAME] if not after_public.get('dimensions_ok') else [])
                    + (['composite_mid'] if not mid_dimensions_ok else [])
                ),
                'capture_ok': capture_ok,
                'mids_dimensions_ok': mid_dimensions_ok,
                'unique_mid_count': len(unique_mid_hashes),
                'unique_mid_pixel_sha256': unique_mid_hashes,
                'before_to_mid_changed_pixels': [m.get('before_to_mid_changed_pixels') for m in mid_public],
                'mid_to_after_changed_pixels': [m.get('mid_to_after_changed_pixels') for m in mid_public],
                'intermediate_differs_from_both_endpoints': bool(progress),
                'transition_progress_observed': bool(progress),
                'progression_status': 'observed' if progress else 'UNKNOWN',
                'final_composite_mismatch_rgb': after_mismatch,
                'final_composite_expected': 'visible new image viewport from D108Snap',
                'limitation': composite_limitation,
            }
            intermediate = {
                'stage_width': stage_w,
                'stage_height': stage_h,
                'full_asset_width': full_w if native else None,
                'full_asset_height': full_h if native else None,
                'viewport_rect': [0, 0, stage_w, stage_h] if native else None,
                'viewport_note': (
                    'test viewport only; not a claim about original game placement'
                    if native else '32x32 self-made target'),
                'captured_count': len([m for m in mid_frames if m.get('valid')]),
                'attempted_count': len(mid_paths),
                'frames': mid_frames,
                'rule_pattern_observed': bool(len(threshold_frames) > 0),
                'rule_affects_intermediate': bool(len(threshold_frames) > 0),
                'full_rule_semantics_proven': False,
                'crossfade_control_run': False,
                'limitation': '',
            }
            if not mid_frames:
                intermediate['limitation'] = 'no readable intermediate frames were captured; only native interface acceptance, async event, final exchange, and final pixels are proven'
            elif not threshold_frames:
                intermediate['limitation'] = 'intermediate frames were readable but no simultaneous exact-old/exact-new threshold split was observed; full rule pixel semantics are not claimed'
            else:
                intermediate['limitation'] = 'actual intermediate frames show simultaneous exact-old/exact-new pixels consistent with a rule threshold; no crossfade control was run, so full rule semantics are not claimed'
            if facts.get('ui_trans_inflight_start') != '1':
                intermediate['limitation'] += '; start inflight flag was not 1'
            if facts.get('ui_trans_degrade') != '0':
                intermediate['limitation'] += '; UI degraded away from universal+rule'
            blocked = []
            if not outcome.get('ok'):
                blocked.append('console_judge')
            if not (load_check.get('ok') and load_host.get('ok')):
                blocked.append('loadimages_pixels')
            if not (final_check.get('ok') and final_host.get('ok')):
                blocked.append('final_visible_pixels')
            if not final_shot.get('valid'):
                blocked.append('readable_final_screenshot')
            if not load_shot.get('valid'):
                blocked.append('readable_load_screenshot')
            if facts.get('ui_trans_degrade') != '0':
                blocked.append('universal_rule_not_degraded')
            if facts.get('ui_trans_inflight_start') != '1':
                blocked.append('ui_trans_inflight_start')
            if native and (load_shot.get('width') != full_w or load_shot.get('height') != full_h):
                blocked.append('native_full_asset_dimensions')
            if not config_alignment['ok']:
                blocked.append('config_alignment')
            if not composite.get('capture_ok'):
                blocked.append('composite_capture')
            if not composite.get('transition_progress_observed'):
                blocked.append('composite_progression')
            if composite.get('final_composite_mismatch_rgb') is not None and composite.get('final_composite_mismatch_rgb') != 0:
                blocked.append('composite_after_pixels')
            arch_ok = bool(not blocked)
            receipt = outcome.get('process') if isinstance(outcome.get('process'), dict) else {}
            desktop_name = receipt.get('desktop_name')
            desktop_closed = receipt.get('desktop_closed')
            proof_classes = []
            for item in (load_check, final_check, load_host, final_host):
                proof = item.get('proof')
                if proof and proof not in proof_classes:
                    proof_classes.append(proof)
            arch_result = {
                'ok': arch_ok,
                'blocked': blocked,
                'nonce': nonce,
                'native_size': native,
                'stage_size': {'width': stage_w, 'height': stage_h},
                'full_asset_size': {'width': full_w, 'height': full_h} if native else None,
                'viewport': {
                    'rect': [0, 0, stage_w, stage_h] if native else None,
                    'note': 'test viewport only; not a claim about original game placement' if native else '32x32 self-made target',
                },
                'engine': BASE.rel_posix(engine, root),
                'engine_sha256': BASE.sha256_file(engine),
                'source_ui_sha256': ui_source_sha,
                'staged_sha256': staged,
                'staged_ui_sha256': staged.get('ui_transition.tjs'),
                'staged_fixture_sha256': staged.get(FIXTURE_NAME),
                'staged_image_sha256': {
                    OLD_NAME: staged.get(OLD_NAME),
                    NEW_NAME: staged.get(NEW_NAME),
                    RULE_NAME: staged.get(RULE_NAME),
                    FULL_NAME: staged.get(FULL_NAME),
                },
                'process': outcome.get('process'),
                'process_error': outcome.get('process_error'),
                'cleanup_ok': bool(receipt.get('cleanup_ok')),
                'desktop_closed': bool(receipt.get('desktop_closed')),
                'desktop': {
                    'name': desktop_name if isinstance(desktop_name, str) and desktop_name.strip() else None,
                    'closed': desktop_closed if isinstance(desktop_closed, bool) else None,
                    'source': 'process_receipt',
                },
                'fresh': outcome.get('fresh'),
                'console_sha256': outcome.get('console_sha256'),
                'judged': outcome.get('judged'),
                'case_ids': outcome.get('case_ids'),
                'id_ok': outcome.get('id_ok'),
                'facts': facts,
                'config_alignment': config_alignment,
                'pixel_checks': {
                    'loadimages': load_check,
                    'final_new': final_check,
                    'loadimages_host': load_host,
                    'final_new_host': final_host,
                    'native_full_host': native_full_host,
                    'proof_classes': proof_classes,
                    'alpha_policy': 'compare R,G,B only; high byte alpha ignored',
                },
                'rule_semantics': inputs.get('rule_semantics'),
                'screenshots': {
                    'golden': False,
                    'final_new': final_shot,
                    'loadimages': load_shot,
                    'final_root': root_shot,
                    'final_root_semantics': 'single_layer_backing_only_not_composite',
                    'mid': mid_frames,
                    'composite_before': before_public,
                    'composite_after': after_public,
                },
                'composite': composite,
                'intermediate': intermediate,
                'capture_source': CAPTURE_SOURCE,
            }
            verdict['arches'][arch] = arch_result
            load_pixels_ok = bool(load_check.get('ok') and load_host.get('ok'))
            final_pixels_ok = bool(final_check.get('ok') and final_host.get('ok'))
            case_facts = [
                {'arch': arch, 'case': 'loadimages_api', 'passed': facts.get('loadimages_signature') is not None, 'facts': {'signature': facts.get('loadimages_signature'), 'native_full_signature': facts.get('native_full_load_signature')}},
                {'arch': arch, 'case': 'loadimages_pixels', 'passed': load_pixels_ok, 'facts': {'tjs': load_check, 'host': load_host, 'asset_scope': 'full_background' if native else 'stage'}},
                {'arch': arch, 'case': 'universal_start_inflight', 'passed': facts.get('ui_trans_inflight_start') == '1', 'facts': {'inflight': facts.get('ui_trans_inflight_start'), 'degrade': facts.get('ui_trans_degrade')}},
                {'arch': arch, 'case': 'universal_event', 'passed': outcome.get('id_ok') and 'universal_event' in (outcome.get('case_ids') or []), 'facts': {'callback_count': facts.get('callback_count'), 'callback_inflight': facts.get('callback_inflight')}},
                {'arch': arch, 'case': 'exchange_visibility_position', 'passed': 'exchange_visibility_position' in (outcome.get('case_ids') or []), 'facts': {'after_stage_visible': facts.get('after_stage_visible'), 'after_snap_visible': facts.get('after_snap_visible'), 'after_stage_left': facts.get('after_stage_left'), 'after_snap_left': facts.get('after_snap_left')}},
                {'arch': arch, 'case': 'final_visible_pixels', 'passed': final_pixels_ok, 'facts': {'tjs': final_check, 'host': final_host, 'stage_size': {'width': stage_w, 'height': stage_h}}},
                {'arch': arch, 'case': 'screenshots_saved', 'passed': bool(final_shot.get('valid') and load_shot.get('valid')), 'facts': {'final_new': final_shot, 'loadimages': load_shot, 'final_root': root_shot, 'native_full': native_full_host}},
                {'arch': arch, 'case': 'rule_intermediate_probe', 'passed': 'rule_intermediate_probe' in (outcome.get('case_ids') or []), 'facts': {'captured_count': intermediate.get('captured_count'), 'rule_pattern_observed': intermediate.get('rule_pattern_observed'), 'full_rule_semantics_proven': intermediate.get('full_rule_semantics_proven'), 'limitation': intermediate.get('limitation')}},
            ]
            verdict['tested_facts'].extend(case_facts)
        verdict['passed'] = bool(len(verdict['arches']) == 2 and all(item.get('ok') for item in verdict['arches'].values()))
    except Exception as exc:
        verdict['passed'] = False
        verdict['error'] = '%s: %s' % (type(exc).__name__, exc)
        verdict['traceback'] = traceback.format_exc()[-4000:]
    verdict_path = run_dir / 'evidence' / 'r_image_d108.verdict.json'
    verdict_path.parent.mkdir(parents=True, exist_ok=True)
    write_text(verdict_path, json.dumps(verdict, ensure_ascii=False, indent=2))
    return verdict


def parse_args(argv):
    parser = argparse.ArgumentParser(
        prog='r_image_d108_target.py',
        description='Private-desktop krkrZ Layer.loadImages + universal(rule) target verifier')
    parser.add_argument('--out', required=True, help='fresh absolute d108-* directory below the workspace')
    parser.add_argument('--image', default=None, help='optional actual PNG; with --native-size it is kept full-size as the background asset')
    parser.add_argument('--rule', default=None, help='optional actual PNG; with --native-size it must be exactly 800x600 and stays 8bpp grayscale')
    parser.add_argument('--native-size', action='store_true', help='preserve actual --image full pixels and actual --rule 8bpp pixels; stage is fixed 800x600')
    parser.add_argument('--fixture', default=None,
                        help='optional canonical r_image_d108_fixture.tjs path inside the workspace')
    parser.add_argument('--engine32', default=None)
    parser.add_argument('--engine64', default=None)
    return parser.parse_args(argv)


def main(argv=None):
    global BASE, run_private, _RUN_PRIVATE_IMPORT_ERROR
    args = parse_args(sys.argv[1:] if argv is None else argv)
    summary = {
        'schema': 'r_image_d108_target/1',
        'scope': 'self-made target fixture on private desktop; no original GUI and no original data copy',
        'capture_source': CAPTURE_SOURCE,
        'passed': False,
        'failures': [],
        'expected_case_ids': list(EXPECTED_CASE_IDS),
        'expected_cases': EXPECTED_CASES,
        'golden': False,
        'input_actions': 'none; private desktop only',
        'pixel_alpha_policy': 'ARGB high byte alpha ignored; RGB low 24 bits compared',
    }
    run_dir = None
    old_mode = None
    try:
        if os.name != 'nt':
            raise RuntimeError('Windows required')
        if not Path(args.out).is_absolute():
            raise RuntimeError('--out must be absolute')
        if not Path(args.out).name.startswith('d108-'):
            raise RuntimeError('--out basename must start with d108-')
        root = find_workspace()
        BASE = load_base(root)
        _load_pillow()
        guard_root, guard = BASE.resolve_workspace()
        if Path(guard_root).resolve() != root:
            raise BASE.BoundaryError('workspace guard mismatch: %s vs %s' % (guard_root, root))
        BASE.bootstrap_paths(root)
        run_private = _load_run_private(root)
        _RUN_PRIVATE_IMPORT_ERROR = None
        run_dir = BASE.prepare_run_dir(root, guard, args.out)
        summary['run_dir'] = BASE.rel_posix(run_dir, root)
        summary['tool_sha256'] = BASE.sha256_file(Path(__file__).resolve())
        ui_path, ui_data, ui_sha = _load_ui_transition(root)
        summary['source_ui'] = {
            'path': BASE.rel_posix(ui_path, root),
            'sha256': ui_sha,
            'size_bytes': len(ui_data),
        }
        fixture = resolve_fixture(root, args.fixture)
        inputs = prepare_inputs(root, run_dir, args.image, args.rule, args.native_size)
        summary['native_size'] = bool(args.native_size)
        summary['stage'] = {'width': inputs['stage_w'], 'height': inputs['stage_h']}
        summary['full_asset'] = {
            'width': inputs['full_w'],
            'height': inputs['full_h'],
            'name': inputs['full_name'],
        }
        summary['inputs'] = {
            'staged': inputs['staged'],
            'original': inputs['original'],
            'notes': inputs['notes'],
            'pixel_compare': inputs['pixel_compare'],
            'rule_semantics': inputs.get('rule_semantics'),
            'native_size': inputs['native_size'],
            'stage': {'width': inputs['stage_w'], 'height': inputs['stage_h']},
            'full_asset': {'width': inputs['full_w'], 'height': inputs['full_h']},
        }
        engine32 = Path(args.engine32) if args.engine32 else root.joinpath(*KRRKZ_REL) / (ENGINE_FMT % 32)
        engine64 = Path(args.engine64) if args.engine64 else root.joinpath(*KRRKZ_REL) / (ENGINE_FMT % 64)
        for path in (engine32, engine64, fixture, ui_path):
            if not path.is_file():
                raise BASE.InputError('missing required file: %s' % path)
            if not BASE.is_inside(path.resolve(), root):
                raise BASE.BoundaryError('input outside workspace: %s' % path)
        old_mode = set_error_mode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX | SEM_NOOPENFILEERRORBOX)
        context = {
            'root': root,
            'run_dir': run_dir,
            'fixture': fixture,
            'ui_path': ui_path,
            'ui_data': ui_data,
            'ui_source_sha': ui_sha,
            'inputs': inputs,
            'engine32': engine32,
            'engine64': engine64,
        }
        verdict = build_job(context)
        summary['engines'] = {
            '32': BASE.rel_posix(engine32, root),
            '64': BASE.rel_posix(engine64, root),
        }
        summary['arches'] = verdict.get('arches', {})
        summary['composite_progression'] = dict(
            (arch, {
                'capture_source': ((item or {}).get('composite') or {}).get('capture_source'),
                'transition_progress_observed': ((item or {}).get('composite') or {}).get('transition_progress_observed'),
                'progression_status': ((item or {}).get('composite') or {}).get('progression_status'),
                'unique_mid_count': ((item or {}).get('composite') or {}).get('unique_mid_count'),
                'limitation': ((item or {}).get('composite') or {}).get('limitation'),
            })
            for arch, item in verdict.get('arches', {}).items())
        summary['tested_facts'] = verdict.get('tested_facts', [])
        summary['config_alignment'] = dict(
            (arch, (item or {}).get('config_alignment'))
            for arch, item in verdict.get('arches', {}).items())
        summary['evidence_classes'] = verdict.get('evidence_classes', [])
        summary['verdict_path'] = BASE.rel_posix(run_dir / 'evidence' / 'r_image_d108.verdict.json', root)
        failures = []
        if not verdict.get('passed'):
            failures.append({'key': 'verdict', 'error': verdict.get('error'), 'blocked': dict((a, item.get('blocked')) for a, item in verdict.get('arches', {}).items())})
        for arch in ('32', '64'):
            item = verdict.get('arches', {}).get(arch)
            if item is None:
                failures.append({'key': 'arch-' + arch, 'error': 'missing arch'})
                continue
            if not item.get('ok'):
                failures.append({'key': 'arch-' + arch, 'error': 'arch verification failed', 'blocked': item.get('blocked')})
            if item.get('staged_ui_sha256') != ui_sha:
                failures.append({'key': 'arch-' + arch, 'error': 'staged UI SHA mismatch'})
            if not item.get('desktop_closed'):
                failures.append({'key': 'arch-' + arch, 'error': 'desktop not closed'})
            if not item.get('cleanup_ok'):
                failures.append({'key': 'arch-' + arch, 'error': 'cleanup_ok false'})
            comp = item.get('composite') or {}
            if not comp.get('transition_progress_observed'):
                failures.append({
                    'key': 'arch-' + arch + '-composite-progression',
                    'error': 'no transition progression proven',
                    'status': comp.get('progression_status'),
                    'limitation': comp.get('limitation'),
                })
        summary['failures'] = failures
        summary['passed'] = bool(verdict.get('passed') and not failures)
        summary['finished_unix'] = int(time.time())
        BASE._write_receipt(run_dir, summary)
        write_text(run_dir / 'evidence' / 'r_image_d108.receipt.json', json.dumps(summary, ensure_ascii=False, indent=2))
        if summary['passed']:
            return EXIT_OK
        return EXIT_FAIL
    except Exception as exc:
        code = EXIT_FAIL
        kind = 'internal'
        if BASE is not None:
            if isinstance(exc, BASE.BoundaryError):
                kind = 'boundary'
                code = EXIT_INPUT
            elif isinstance(exc, BASE.InputError):
                kind = 'input'
                code = EXIT_INPUT
            elif isinstance(exc, BASE.VerificationError):
                kind = 'verification'
                code = EXIT_FAIL
        summary['failures'].append({
            'kind': kind,
            'detail': '%s: %s' % (type(exc).__name__, exc),
            'traceback': traceback.format_exc()[-4000:],
        })
        summary['passed'] = False
        summary['finished_unix'] = int(time.time())
        if BASE is not None and run_dir is not None:
            try:
                BASE._write_receipt(run_dir, summary)
                write_text(run_dir / 'evidence' / 'r_image_d108.receipt.json', json.dumps(summary, ensure_ascii=False, indent=2))
            except Exception:
                print(json.dumps({'passed': False, 'failures': summary['failures']}, ensure_ascii=False))
        else:
            print(json.dumps({'passed': False, 'failures': summary['failures']}, ensure_ascii=False))
        return code
    finally:
        if old_mode is not None:
            try:
                set_error_mode(old_mode)
            except Exception:
                pass


if __name__ == '__main__':
    sys.exit(main())
