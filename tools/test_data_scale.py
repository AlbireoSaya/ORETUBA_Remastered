"""Opt-in Linux storage stress tests. Only names and lengths come from beta1."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile

import portable_data

TOOLS = Path(__file__).resolve().parent
GIB = 1024**3


def check(ok, message):
    if not ok:
        raise RuntimeError(message)


def space(root, needed):
    check(shutil.disk_usage(root).free >= needed + GIB, 'not enough spare disk space')


def fill(source):
    rows, _ = portable_data.inventory()
    total = sum(length for length, _ in rows.values())
    check(total > 2**32, 'expected ZIP64-scale data')
    space(source.parent, total)
    for name, row in rows.items():
        path = source / name
        path.parent.mkdir(parents=True, exist_ok=True)
        # Unique short markers distinguish same-sized files. No media is read.
        with path.open('xb') as f:
            f.write(hashlib.sha256(name.encode()).digest()[:row[0]])
            f.truncate(row[0])
        with path.open('rb') as f:
            row[1] = hashlib.file_digest(f, 'sha256').hexdigest()
    print('Synthetic source', len(rows), 'files,', total, 'bytes')
    space(source, total)
    return rows, total


def make_sparse(paths, total):
    # Reclaim zero extents in generated temporary archives only.
    for path in paths:
        if shutil.which('fallocate'):
            subprocess.run(['fallocate', '--dig-holes', path], check=True)
    space(paths[0].parent, total)


def wld(work, source, rows, total, godot):
    raw = portable_data.make_plan(rows)
    project = work / 'project'
    ports = project / 'ports'
    ports.mkdir(parents=True)
    (project / 'project.godot').write_text('config_version=5\n[application]\nconfig/name="Synthetic WLD scale"\n')
    (ports / 'portable_data.json').write_bytes(raw)
    shutil.copy(TOOLS.parent / 'game/ports/data_install.gd', ports)
    shutil.copy(TOOLS / 'test_data_scale.gd', project)
    volumes = work / 'volumes'
    portable_data.build_volumes(raw, source, volumes)
    paths = sorted(volumes.glob('*.wld'))
    check(len(paths) == len(json.loads(raw)['volumes']), 'wrong volume count')
    make_sparse(paths, total)
    subprocess.run([godot, '--headless', '--path', project, '--script', 'res://test_data_scale.gd',
                    '--', work, str(total)], check=True, timeout=3600, env=dict(os.environ,
                    HOME=str(work), XDG_DATA_HOME=str(work / 'data'), XDG_CONFIG_HOME=str(work / 'config')))
    installed, = (work / 'data').rglob('content/.wingless-ready')
    check(portable_data.verify_runtime(raw, installed.parent) == (len(rows), {}), 'data verification failed')
    print('PASS read-only check of all', len(rows), 'installed files')
    return installed.parent


def zip64(work, source, rows, total):
    sys.path.insert(0, str(TOOLS / 'updates'))
    import update
    import update_bundle as bundle
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    private = Ed25519PrivateKey.generate()
    public = private.public_key()
    archive, store = work / 'full.zip', work / 'store'
    bundle.pack(source, archive, private, 'all', 1)
    make_sparse([archive], total)
    with zipfile.ZipFile(archive) as z:
        check(z.start_dir > 2**32 and len(z.filelist) == len(rows) + 2, 'not a complete ZIP64')
        print('ZIP64', archive.stat().st_size, 'bytes, directory at', z.start_dir)
    expected = update.preview(archive, public, 'linux', store)
    update.install(archive, public, 'linux', store, expected=expected)
    state = update.get_state(public, 'linux', store)
    installed = store / 'versions' / state['active']
    check(update.rollback(public, 'linux', store) == 0, 'could not roll back')
    state = update.get_state(public, 'linux', store)
    check(state['highest'] == 1 and state['active'] == update.BUNDLED, 'incorrect state after rollback')
    print('PASS ZIP64 preview, complete installation, rollback')
    return installed


def run(args):
    with tempfile.TemporaryDirectory(prefix='wingless-scale-') as parent:
        work = Path(parent).resolve()
        source = work / 'synthetic'
        start = time.monotonic()
        rows, total = fill(source)
        installed = (wld(work, source, rows, total, args.godot) if args.mode == 'wld'
                     else zip64(work, source, rows, total))
        for name, (length, sha) in rows.items():
            path = installed / name
            with path.open('rb') as f:
                check(path.stat().st_size == length and hashlib.file_digest(f, 'sha256').hexdigest() == sha,
                      'incorrect installed bytes for ' + name)
        print(f'PASS {args.mode} {len(rows)} independently rechecked files in {time.monotonic() - start:.1f}s')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['wld', 'zip64'])
    parser.add_argument('--godot', default=os.environ.get('GODOT', 'godot'))
    run(parser.parse_args())
