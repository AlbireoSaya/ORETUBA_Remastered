"""Developer-only offline data updater. Use a dedicated disposable --store."""
import argparse
import os
import re
import shutil
import sys
import tempfile
import uuid
import zipfile
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from cryptography.exceptions import InvalidSignature, UnsupportedAlgorithm

import update_bundle as bundle
from update_bundle import MANIFEST, SIGNATURE, check_file, read_small, require

BUNDLED = 'bundled'
STATE = 'state.json'
LOCK = '.update-lock'
PENDING = '.wingless-commit-'


@dataclass(frozen=True)
class Preview:
    state: dict
    manifest: dict
    required: int


def build_of(version):
    if version == BUNDLED:
        return 0
    require(isinstance(version, str) and re.fullmatch(r'v[1-9][0-9]{0,9}-[0-9a-f]{32}', version),
            'invalid version identifier')
    return int(version.split('-')[0][1:])


def write_file(path, data):
    with path.open('xb') as fp:
        fp.write(data)
        fp.flush()
        os.fsync(fp.fileno())


def commit(store, state):
    # Only the pointer changes. The selected tree has already been closed and published.
    # A failure to remove the empty folder after the atomic replacement
    # cannot undo a commit. Write, fsync and replacement errors still propagate.
    with tempfile.TemporaryDirectory(prefix=PENDING, dir=store, ignore_cleanup_errors=True) as temp:
        pending = Path(temp) / STATE
        write_file(pending, bundle.encode(state))
        os.replace(pending, store / STATE)


def check_initial_store(store, initial):
    """Retry an interrupted first commit without ever promoting or deleting its residue."""
    names = {p.name for p in store.iterdir()}
    extra = names - {LOCK, 'versions'}
    if extra:
        require({LOCK, 'versions'} <= names, 'not an update store')
        check_file(store / LOCK)
        encoded = bundle.encode(initial)
        for name in extra:
            # Older demos used the standard tempfile prefix. Only accept an
            # initial state (or its incomplete write) for this exact identity.
            require(re.fullmatch(rf'(?:{re.escape(PENDING)}|tmp)[a-z0-9_]{{8}}', name),
                    'not an update store')
            folder = store / name
            check_file(folder, directory=True)
            files = {p.name for p in folder.iterdir()}
            require(files <= {STATE}, 'not an update store')
            if STATE in files:
                require(encoded.startswith(read_small(folder / STATE, len(encoded))), 'not an update store')
    if 'versions' in names:
        versions = store / 'versions'
        check_file(versions, directory=True)
        require(not any(versions.iterdir()), 'missing state for existing versions')


@contextmanager
def store_lock(store):
    # The file stays in place. The OS releases the actual lock even after a crash.
    path = store / LOCK
    if os.path.lexists(path):
        check_file(path)
    fd = os.open(path, os.O_RDWR | os.O_CREAT | getattr(os, 'O_NOFOLLOW', 0), 0o600)
    try:
        try:
            if os.name == 'nt':
                import msvcrt
                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise BlockingIOError('another update is running') from exc
        yield
    finally:
        os.close(fd)


@contextmanager
def locked(store, public, platform, initialize=False):
    if initialize:
        store.mkdir(mode=0o700, exist_ok=True)
    check_file(store, directory=True)
    names = {p.name for p in store.iterdir()}
    versions = store / 'versions'
    identity = dict(game=bundle.GAME, platform=platform, key=public.public_bytes_raw().hex())
    initial = dict(**identity, active=BUNDLED, previous=None, highest=0)
    require('.busy' not in names, 'legacy lock detected')
    if STATE in names:
        check_file(versions, directory=True)
        prior = bundle.decode(read_small(store / STATE, 4096))
        require(all(prior.get(k) == v for k, v in identity.items()), 'wrong store, key or platform')
    else:
        require(initialize, 'not an update store')
        check_initial_store(store, initial)
    with store_lock(store):
        if initialize and not os.path.lexists(store / STATE):
            check_initial_store(store, initial)
            versions.mkdir(exist_ok=True)
            check_file(versions, directory=True)
            commit(store, initial)
        check_file(versions, directory=True)
        state = bundle.decode(read_small(store / STATE, 4096))
        require(set(state) == {*identity, 'active', 'previous', 'highest'}
                and all(state[k] == v for k, v in identity.items()), 'wrong store, key or platform')
        current = build_of(state['active'])
        highest, previous = state['highest'], state['previous']
        # A fresh install records one recovery point. A manual rollback
        # consumes it and leaves the highest accepted build unchanged.
        require(bundle.build_number(highest) and current <= highest
                and (previous is not None) == (current > 0 and current == highest)
                and (previous is None or build_of(previous) < current), 'invalid version state')
        yield state


def get_state(public, platform, store, initialize=False):
    with locked(store, public, platform, initialize) as state:
        return state


def verify(archive, public, platform, current, base=None):
    with bundle.opened(archive, public, platform, current, current) as (z, m, _, _):
        bundle.materialize(z, m, base)
    return m


@contextmanager
def candidate(archive, public, platform, store, base):
    with locked(store, public, platform, initialize=True) as state:
        versions = store / 'versions'
        current = build_of(state['active'])
        if current:
            require(base is None, 'base is selected by the active version')
            base = versions / state['active']
        with bundle.opened(archive, public, platform, current, state['highest']) as package:
            z, m, raw, signature = package
            required = bundle.validate(m) + 32 * bundle.MIB + len(m['files']) * 8192
            require(shutil.disk_usage(store).free >= required, 'insufficient space')
            yield Preview(state, m, required), base, z, raw, signature


def preview(archive, public, platform, store, base=None, advance=None):
    with candidate(archive, public, platform, store, base) as (choice, source, z, _, _):
        bundle.materialize(z, choice.manifest, source, advance=advance)
        return choice


def check_snapshot(versions, name, public, platform, advance, copied=None):
    """Authenticate a rollback candidate. Reuse only bytes just hashed from this same tree."""
    root = versions / name
    check_file(root, directory=True)
    m = bundle.authenticate(read_small(root / MANIFEST, bundle.MAX_MANIFEST),
                            read_small(root / SIGNATURE, 64), public, platform)
    require(m['build'] == build_of(name) and
            set(bundle.children(root)) == {*m['files'], MANIFEST, SIGNATURE},
            'unexpected rollback contents')
    for path, (size, digest, _) in m['files'].items():
        if copied is not None and copied.get(path) == [size, digest, 'base']:
            continue
        require(bundle.fingerprint(bundle.local(root, path), advance) == (size, digest),
                'rollback digest mismatch')


def recovery_version(versions, state, public, platform, advance, copied):
    # A full repair may replace a corrupt active tree. Keep the last intact
    # rollback point if possible. Never use it to supply an incremental update.
    for entry in ('active', 'previous'):
        name = state[entry]
        if name is None or name == BUNDLED:
            return BUNDLED
        try:
            check_snapshot(versions, name, public, platform, advance,
                           copied if entry == 'active' else None)
        except (FileNotFoundError, NotADirectoryError, InvalidSignature, ValueError):
            continue
        return name
    return BUNDLED


def install(archive, public, platform, store, base=None, *, expected=None, advance=None, return_state=False):
    with candidate(archive, public, platform, store, base) as (choice, source, z, raw, signature):
        require(expected is None or expected == choice, 'selection changed')
        m, state = choice.manifest, choice.state
        versions = store / 'versions'
        name = f"v{m['build']}-{uuid.uuid4().hex}"
        with tempfile.TemporaryDirectory(dir=versions) as temp:
            stage = Path(temp)
            bundle.materialize(z, m, source, stage, advance)
            write_file(stage / MANIFEST, raw)
            write_file(stage / SIGNATURE, signature)
            previous = recovery_version(versions, state, public, platform, advance, m['files'])
            if advance:
                advance(0)
            stage.rename(versions / name)
        committed = dict(state, active=name, previous=previous, highest=m['build'])
        commit(store, committed)
        return committed if return_state else m


def rollback(public, platform, store, *, expected=None, advance=None, return_state=False):
    with locked(store, public, platform) as state:
        require(expected is None or expected == state, 'selection changed')
        previous = state['previous']
        require(previous is not None, 'no previous version')
        if previous != BUNDLED:
            check_snapshot(store / 'versions', previous, public, platform, advance)
        if advance:
            advance(0)
        committed = dict(state, active=previous, previous=None)
        commit(store, committed)
        return committed if return_state else build_of(previous)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='cmd', required=True)
    for name in ('pack', 'verify', 'install', 'rollback'):
        child = commands.add_parser(name)
        if name != 'rollback':
            child.add_argument('archive', type=Path)
            child.add_argument('--base', type=Path, help='base data directory for an incremental ZIP')
        if name == 'pack':
            child.add_argument('--source', type=Path, required=True)
            child.add_argument('--private-key', type=Path, required=True)
            child.add_argument('--build', type=int, required=True)
            child.add_argument('--from-build', type=int)
            child.add_argument('--platform', choices=(*bundle.PLATFORMS, 'all'), required=True)
        else:
            child.add_argument('--public-key', type=Path, required=True)
            child.add_argument('--platform', choices=bundle.PLATFORMS, required=True)
            if name == 'verify':
                child.add_argument('--current', type=int, required=True)
            else:
                child.add_argument('--store', type=Path, required=True)
    args = parser.parse_args()
    if args.cmd == 'pack':
        m = bundle.pack(args.source, args.archive, bundle.key(args.private_key, private=True),
                        args.platform, args.build, args.base, args.from_build)
    else:
        public = bundle.key(args.public_key)
        if args.cmd == 'rollback':
            print('rollback OK, build', rollback(public, args.platform, args.store))
            return
        if args.cmd == 'verify':
            m = verify(args.archive, public, args.platform, args.current, args.base)
        else:
            m = install(args.archive, public, args.platform, args.store, args.base)
    print(args.cmd, 'OK, build', m['build'], 'files', len(m['files']), 'bytes', bundle.validate(m))


if __name__ == '__main__':
    try:
        main()
    except InvalidSignature:
        sys.exit('Rejected: signature verification failed')
    except (OSError, ValueError, RecursionError, UnsupportedAlgorithm, zipfile.BadZipFile,
            NotImplementedError, EOFError, TypeError) as error:
        sys.exit('Rejected: ' + str(error))
