#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Fresh batch-58 OTA normal assembly for op113 fade/stop + completion wait.

This is a build-only entry.  It layers the frozen op113 provider/adapter on the
verified 55 (op119) + 53 (op99/100) normal candidate, preserving the 39E two
scenes, 49 audio tracks, 51 catalog, 55 and 53 wrappers.  It never starts TVP,
a desktop, a window, a scene or an audio device and has no run target.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from typing import Any, Dict, Optional, Sequence

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_ota_scene_candidate as scene  # noqa: E402

H = os.path.join(scene.ROOT, '子代理工作区', 'ISSUE-20261011-02',
                 'dispatch-20261101-node6-ota-audio-completion')
CONTRACT = os.path.join(scene.ROOT, '子代理工作区', 'ISSUE-20261011-02',
                        'ota-audio-completion58', 'contract.json')

SOURCE_HASHES = {
    'ota_audio_completion_native.tjs':
        '329679785943c33535fceaf6f7994f3287632341e6ce7e5076c0801ef36a54eb',
    'ota_audio_completion_adapter.tjs':
        '012d18268c2d6e7002c8e61173c4bde05404a7b0656c1ace0edfe06d1b827120',
    'verification.json':
        '49b899f6fbcd1ba6d8a56999c564add8a7ab90a1ef7e3f2778cb5ff868a27b55',
    'evidence/audio_completion_contract.json':
        'a37eadc9b2c5558d14dc26427834663d6b1694e47d4c29221dc14b8ebbe3e86d',
}

# Batch 60 public families, layered after the existing 58 completion adapter.
SHARED60_ANCHOR = "Scripts.execStorage('ota_audio_completion_adapter.tjs');"
SHARED60_INSTALL = [
    'ota_remaining_presentation_native.tjs',
    'ota_remaining_presentation_adapter.tjs',
    'ota_bitmap_layer_install.tjs',
]
SHARED60_ORDER = [
    SHARED60_ANCHOR,
    "Scripts.execStorage('ota_remaining_presentation_native.tjs');",
    "Scripts.execStorage('ota_remaining_presentation_adapter.tjs');",
    "Scripts.execStorage('ota_bitmap_layer_install.tjs');",
    "Scripts.execStorage('ota_cold_declaration_bank_data.tjs');",
]


def _sha(path: str) -> str:
    return scene.sha256_file(path)


def verify_frozen_source() -> Dict[str, Any]:
    seen = {}
    for rel, expected in SOURCE_HASHES.items():
        path = os.path.join(H, rel.replace('/', os.sep))
        if not os.path.isfile(path):
            raise RuntimeError('frozen source missing: ' + path)
        actual = _sha(path)
        if actual != expected:
            raise RuntimeError('frozen source sha mismatch: %s %s != %s' %
                               (rel, actual, expected))
        seen[rel] = {'bytes': os.path.getsize(path), 'sha256': actual}
    return seen


def install_shared_family(game: str, config_path: str) -> Dict[str, Any]:
    """Copy the batch-60 public families into the existing 58 normal tree.

    The owner manager is the current G source with the 9-hunk layer patch; the
    object action adapter carries the idempotent family re-check.  No new game,
    runtime, candidate or asset tree is created by this helper.
    """
    copies = [
        ('ota_object_manager_native.tjs',
         os.path.join(scene.OTA, 'ota_object_manager_native.tjs')),
        ('ota_object_action_adapter.tjs',
         os.path.join(scene.OTA, 'ota_object_action_adapter.tjs')),
    ] + list(scene.SHARED60_TJS)
    modules: Dict[str, Any] = {}
    for name, src in copies:
        if not os.path.isfile(src):
            raise RuntimeError('batch-60 source missing: ' + src)
        dst = os.path.join(game, name)
        shutil.copy2(src, dst)
        modules[name] = {
            'source': src,
            'bytes': os.path.getsize(dst),
            'sha256': scene.sha256_file(dst),
        }
    for name, expected in scene.SHARED60_EXPECTED.items():
        actual = modules[name]['sha256']
        if actual != expected:
            raise RuntimeError('batch-60 module sha mismatch: %s %s != %s' %
                               (name, actual, expected))

    with open(config_path, 'r', encoding='utf-8', newline='') as f:
        text = f.read()
    if 'ota_remaining_presentation_native.tjs' in text:
        raise RuntimeError('config already contains batch-60 shared family')
    anchor = SHARED60_ANCHOR
    if anchor not in text:
        anchor = anchor.replace("'", '"')
    if text.count(anchor) != 1:
        raise RuntimeError('batch-60 anchor count != 1: %d' % text.count(anchor))
    idx = text.find(anchor)
    line_start = text.rfind('\n', 0, idx) + 1
    line_end = text.find('\n', idx)
    if line_end < 0:
        raise RuntimeError('batch-60 anchor line has no newline')
    indent = text[line_start:idx]
    if indent.strip() != '':
        raise RuntimeError('unexpected batch-60 anchor indent')
    newline = '\r\n' if '\r\n' in text else '\n'
    insert = ''.join(indent + "Scripts.execStorage('%s');" % name + newline
                     for name in SHARED60_INSTALL)
    new_text = text[:line_end + 1] + insert + text[line_end + 1:]

    positions = []
    for token in SHARED60_ORDER:
        at = new_text.find(token)
        if at < 0:
            raise RuntimeError('batch-60 install-order token missing: ' + token)
        positions.append(at)
    if positions != sorted(positions):
        raise RuntimeError('batch-60 install order is not increasing')
    if new_text.count('ota_remaining_presentation_native.tjs') != 1:
        raise RuntimeError('batch-60 native appears more than once')

    before = scene.sha256_file(config_path)
    with open(config_path, 'w', encoding='utf-8', newline='') as f:
        f.write(new_text)
    return {
        'modules': modules,
        'config': {
            'path': config_path,
            'sha256_before': before,
            'sha256_after': scene.sha256_file(config_path),
            'inserted_after': anchor,
            'inserted': SHARED60_INSTALL,
            'install_order': SHARED60_ORDER,
        },
    }


def build() -> Dict[str, Any]:
    frozen = verify_frozen_source()
    info = scene.build_audio_completion_from_55()
    shared = install_shared_family(info['game'],
                                   os.path.join(info['game'], 'ota_config.tjs'))
    build_json_path = os.path.join(info['root'], 'metadata', 'build.json')
    build_json = json.load(open(build_json_path, encoding='utf-8'))
    build_json['shared_family60'] = shared
    scene.write_json(build_json_path, build_json)
    batch = {
        'schema': 'ota-audio-completion-batch58/1',
        'batch': 58,
        'issue': 'ISSUE-20261011-02',
        'generated_at': scene._utc_now(),
        'source_h': H,
        'frozen_source': frozen,
        'contract_target': CONTRACT,
        'build': {
            'candidate': info['candidate'],
            'normal_entry': info['normal_entry'],
            'config_sha256': info['config']['sha256_after'],
            'completion_modules': info['completion']['modules'],
            'install_order': info['config']['install_order'],
            'shared_family60': shared,
            'junction_count': info['junction_count'],
            'disk_words': info['disk'],
        },
        'build_only': True,
        'runtime_launched': False,
        'sound_launched': False,
        'gui_launched': False,
        'notes': [
            'The 55/53 wrappers and 49 audio tracks are preserved; the owner manager/action adapter are replaced by the current G sources with the batch-60 hooks.',
            'The op113 provider/adapter are copied from the frozen 08 source.',
            'Batch-60 op39 + op42 bitmap/layer families are copied and inserted after the completion adapter.',
            'No normal/test candidate was launched in this batch.',
        ],
    }
    scene.write_json(os.path.join(info['root'], 'metadata', 'batch58.json'),
                     batch)
    return batch


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description='Build the batch-58 OTA op113 normal assembly (no run)')
    ap.add_argument('--build-only', action='store_true',
                    help='accepted for symmetry; this tool never runs')
    args = ap.parse_args(argv)
    try:
        batch = build()
    except Exception as exc:
        print('[completion58][FATAL] %s: %s' %
              (type(exc).__name__, str(exc)[:800]), file=sys.stderr)
        return 2
    print(json.dumps({
        'batch': batch['batch'],
        'candidate': batch['build']['candidate'],
        'normal_entry': batch['build']['normal_entry'],
        'config_sha256': batch['build']['config_sha256'],
        'junction_count': batch['build']['junction_count'],
        'disk_bytes': batch['build']['disk_words']['bytes'],
        'runtime_launched': batch['runtime_launched'],
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
