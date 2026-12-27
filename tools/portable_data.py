"""Build the trusted beta1 data plan, optionally stream a local runtime into WLD volumes."""
import argparse
import errno
import hashlib
import json
import os
import re
import shutil
import stat
import tempfile
from pathlib import Path

INVENTORY = Path(__file__).resolve().parents[1] / 'assets' / 'install.json'
MIB = 1024 * 1024
VOLUME_LIMIT = 600 * MIB
MAGIC = b'WINGLESS-DATA/1\n'
CORE = (
    'WinglessMotion.assets', 'WinglessMotion.wdb', 'WinglessStory.wdb', 'Navel.mp4',
    *(f'WinglessSound{i}.wdb' for i in range(8)),
    'formal_data/执行稿/r07/manifest.json', 'formal_data/prelude-opening.json',
    'np-media/index.json', 'prelude-source/resource-review/full-flow-shell-next/registry.json',
)
DATA_TYPES = set('json jsonl png webp jpg wfi wfc zst sob tob txt bin mp4 dat'.split())


def inventory(companions=None):
    rows = json.loads(INVENTORY.read_bytes())
    data = {k: v for k, v in rows.items() if k in CORE or (
        k.startswith(('formal_data/', 'prelude-source/', 'np-media/'))
        and Path(k).suffix[1:] in DATA_TYPES
    )}
    extra = {}
    if companions is not None:
        extra = json.loads(companions.read_bytes())
        allowed = {k[:-4] + '.ogv' for k in data if k.endswith('.mp4')}
        if not isinstance(extra, dict) or not set(extra) <= allowed:
            raise ValueError('companions must be .ogv siblings of tracked .mp4 files')
    return data, extra


def make_plan(files, limit=VOLUME_LIMIT):
    """Assign the largest remaining file to the lightest volume, with stable tie breaking."""
    seen = set()
    for name, (size, digest) in files.items():
        if (not re.fullmatch(r'[A-Za-z0-9_. /\u4e00-\u9fff—-]+', name)
                or any(not part or part.startswith('.') or part.endswith(('.', ' ')) for part in name.split('/'))
                or name.lower() in seen or type(size) is not int or not 0 < size <= limit
                or not re.fullmatch('[0-9a-f]{64}', digest)):
            raise ValueError('invalid trusted inventory entry: ' + name)
        seen.add(name.lower())
    checks = {key: files[key][0] for key in CORE}
    ordered = sorted(files, key=lambda k: (-files[k][0], k))
    total = sum(files[key][0] for key in ordered)
    count = (total + limit - 1) // limit
    while count <= 999:
        volumes = [[] for _ in range(count)]
        sizes = [0] * count
        for key in ordered:
            index = sizes.index(min(sizes))
            sizes[index] += files[key][0]
            volumes[index].append([key, *files[key]])
        if max(sizes) <= limit:
            break
        count += 1
    else:
        raise ValueError('too many volumes')
    plan = dict(format='wingless-data/1', release='beta1', checks=checks, volumes=volumes)
    raw = (json.dumps(plan, ensure_ascii=False, sort_keys=True, separators=(',', ':')) + '\n').encode()
    if len(raw) > 4 * MIB:
        raise ValueError('oversized plan')
    return raw


class LinkedSource(ValueError):
    pass


def checked_source(root, name, size):
    path = root
    for part in ('', *name.split('/')):
        path /= part
        info = path.lstat()
        if (stat.S_ISLNK(info.st_mode)
                or getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
            raise LinkedSource('linked data path: ' + str(path))
    if not stat.S_ISREG(info.st_mode) or info.st_size != size:
        raise ValueError('wrong type or length: ' + name)
    return path


def _inputs(volumes, runtime, extras=None, companions_root=None, progress=None):
    paths = {}
    count = sum(len(volume) for volume in volumes)
    for volume in volumes:
        for name, size, _ in volume:
            root = companions_root if extras and name in extras else runtime
            paths[name] = checked_source(root, name, size)
            if progress:
                progress('check', 0, len(paths), count)
    return paths


def _header(sha, index):
    return MAGIC + f'{sha}\n{index:03d}\n'.encode('ascii')


def _stream(src, name, size, expected, dst=None, advance=None):
    digest = hashlib.sha256()
    while size:
        chunk = src.read(min(size, MIB))
        if not chunk:
            raise ValueError('truncated input: ' + name)
        digest.update(chunk)
        if dst is not None:
            dst.write(chunk)
        size -= len(chunk)
        if advance:
            advance(len(chunk))
    if digest.hexdigest() != expected or (dst is not None and src.read(1)):
        raise ValueError('incorrect input SHA-256 or size: ' + name)


def verify_runtime(plan, root, progress=None):
    """Read the trusted data set only. No output tree, executable, PCK or saves."""
    entries = [row for volume in json.loads(plan)['volumes'] for row in volume]
    total = sum(size for _, size, _ in entries)
    done = 0
    issues = {}

    def advance(amount):
        nonlocal done
        done += amount
        if progress:
            progress('audit', checked, done, total)

    for checked, (name, size, expected) in enumerate(entries):
        advance(0)
        end = done + size
        try:
            path = checked_source(root, name, size)
        except FileNotFoundError:
            issues[name] = 'missing'
        except LinkedSource:
            issues[name] = 'link'
        except (NotADirectoryError, ValueError):
            issues[name] = 'type-or-size'
        except OSError:
            issues[name] = 'unreadable'
        else:
            try:
                with path.open('rb') as src:
                    _stream(src, name, size, expected, advance=advance)
                    if src.read(1):
                        issues[name] = 'type-or-size'
            except ValueError:
                issues[name] = 'content'
            except OSError:
                issues[name] = 'unreadable'
        done = end
    if progress:
        progress('audit', len(entries), total, total)
    return len(entries), issues


def _write(pending, header, volume, paths, advance=None):
    with pending.open('xb') as dst:
        dst.write(header)
        for name, size, expected in volume:
            with paths[name].open('rb') as src:
                _stream(src, name, size, expected, dst, advance)
        dst.flush()
        os.fsync(dst.fileno())


def build_volumes(raw, runtime, output, extras=None, companions_root=None):
    _build(raw, runtime, output, None, extras, companions_root, resume=False)


class InvalidVolume(ValueError):
    """An existing file must be kept but cannot count towards the result."""


def _verify_existing(dest, header, volume, advance):
    try:
        checked_source(dest.parent, dest.name, len(header) + sum(row[1] for row in volume))
        with dest.open('rb') as src:
            if src.read(len(header)) != header:
                raise ValueError('wrong plan or volume number')
            for name, size, expected in volume:
                _stream(src, name, size, expected, advance=advance)
            if src.read(1):
                raise ValueError('trailing content')
    except ValueError as error:
        raise InvalidVolume(dest.name) from error


def _publish_new(temp, dest):
    if os.name == 'nt':
        temp.rename(dest)  # On Windows rename fails if the destination exists.
        return
    try:
        os.link(temp, dest)  # Atomic, never replaces a file. Both paths are on the same volume.
    except OSError as error:
        if error.errno not in (errno.EPERM, errno.ENOSYS, errno.EOPNOTSUPP):
            raise
        # FAT/exFAT may lack hard links. Reserve the new name exclusively before moving.
        with dest.open('xb') as marker:
            try:
                os.replace(temp, dest)
            except OSError:
                if os.path.samestat(os.fstat(marker.fileno()), dest.lstat()):
                    dest.unlink()
                raise


def build_resumable(raw, runtime, output, progress):
    """Desktop workflow. Report (phase, volume, done, total), let the caller cancel by raising."""
    return _build(raw, runtime, output, progress, resume=True)


def _build(raw, runtime, output, progress, extras=None, companions_root=None, *, resume):
    volumes = json.loads(raw)['volumes']
    sha = hashlib.sha256(raw).hexdigest()
    resolved = output.resolve()
    if any(root and resolved.is_relative_to(root.resolve()) for root in (runtime, companions_root)):
        raise ValueError('output inside source directory')
    paths = _inputs(volumes, runtime, extras, companions_root, progress)
    output.mkdir(parents=True, exist_ok=True)
    info = output.lstat()
    if not stat.S_ISDIR(info.st_mode) or getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError('linked output directory')
    total = sum(row[1] for volume in volumes for row in volume)
    done = 0
    missing = []

    def advance(amount):
        nonlocal done
        done += amount
        if progress:
            progress(phase, index, done, total)

    # A filename or matching length alone never makes a volume reusable.
    phase = 'verify'
    for index, volume in enumerate(volumes, 1):
        dest = output / f'Wingless-{index:03d}.wld'
        header = _header(sha, index)
        if os.path.lexists(dest):
            if not resume:
                raise FileExistsError(dest)
            _verify_existing(dest, header, volume, advance)
        else:
            missing.append((index, dest, header, volume))
    if not missing:
        return 0
    required = total - done + sum(len(item[2]) for item in missing)
    if shutil.disk_usage(output).free < required:
        raise OSError(errno.ENOSPC, 'insufficient space')
    phase = 'write'
    with tempfile.TemporaryDirectory(dir=output, prefix='.wingless-') as work:
        for index, dest, header, volume in missing:
            advance(0)
            temp = Path(work) / (dest.name + '.part')
            _write(temp, header, volume, paths, advance)
            advance(0)
            _publish_new(temp, dest)
            temp.unlink(missing_ok=True)
            if not resume:
                print(dest.name, dest.stat().st_size, 'bytes')
    return len(missing)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, help='emit this trusted plan into the game build')
    parser.add_argument('--runtime', type=Path, help='extracted local beta1 installation')
    parser.add_argument('--verify', action='store_true',
                        help='read-only size and SHA-256 check of beta1 game data, list all mismatches')
    parser.add_argument('--output', type=Path, help='directory for new WLD files')
    parser.add_argument('--companions-manifest', type=Path, help='trusted build-time .ogv inventory')
    parser.add_argument('--companions-root', type=Path)
    args = parser.parse_args()
    if args.verify:
        if not args.runtime or args.output or args.manifest or args.companions_manifest or args.companions_root:
            parser.error('use --verify with --runtime only')
        files, _ = inventory()
        count, issues = verify_runtime(make_plan(files), args.runtime)
        for name, reason in sorted(issues.items()):
            print(reason, name, sep='\t')
        print('Verified', count - len(issues), 'of', count, 'game data files, issues', len(issues))
        raise SystemExit(1 if issues else 0)
    if bool(args.runtime) != bool(args.output) or not (args.runtime or args.manifest):
        parser.error('provide --manifest and/or both --runtime and --output')
    if bool(args.companions_root) != bool(args.runtime and args.companions_manifest):
        parser.error('provide --companions-root when writing volumes with --companions-manifest')
    data, extras = inventory(args.companions_manifest)
    raw = make_plan(data | extras)
    if args.manifest:
        args.manifest.parent.mkdir(parents=True, exist_ok=True)
        if not (args.manifest.is_file() and args.manifest.read_bytes() == raw):
            with args.manifest.open('xb') as fp:
                fp.write(raw)
    print('beta1', len(data) + len(extras), 'files,', len(json.loads(raw)['volumes']),
          'volumes, plan SHA-256', hashlib.sha256(raw).hexdigest())
    if args.runtime:
        build_volumes(raw, args.runtime, args.output, extras, args.companions_root)


if __name__ == '__main__':
    main()
