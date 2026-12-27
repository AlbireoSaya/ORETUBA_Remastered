"""Signed data snapshots. Never load code, preserve ZIP permissions or extract ZIP paths."""
import hashlib
import json
import os
import re
import stat
import zipfile
from contextlib import contextmanager, nullcontext
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import load_pem_private_key, load_pem_public_key

GAME = 'ORETUBA_Remastered'
ABI = 1
PLATFORMS = ('windows', 'linux', 'macos', 'android', 'ios')
MIB = 1024 * 1024
MAX_FILES, MAX_FILE, MAX_TOTAL = 12000, 512 * MIB, 12 * 1024 * MIB
MAX_MANIFEST, MAX_DIRECTORY = 4 * MIB, 4 * MIB
MANIFEST, SIGNATURE = 'manifest.json', 'manifest.sig'
ROOT_FILE = re.compile(r'Navel\.mp4|Wingless(?:Motion\.assets|(?:Motion|Sound[0-9]+|Story)\.wdb)')
DATA_TYPES = set('json jsonl png webp jpg wfi wfc zst sob tob txt bin mp4 dat'.split())
RESERVED = re.compile(r'con|prn|aux|nul|(?:lpt|com)[0-9]', re.ASCII | re.IGNORECASE)


def require(condition, message):
    if not condition:
        raise ValueError(message)


class VersionMismatch(ValueError):
    def __init__(self, manifest, current, highest):
        self.current, self.highest = current, highest
        self.required = manifest['from_build']
        self.replay = manifest['build'] <= highest
        if self.replay:
            super().__init__(f'replay or downgrade, highest accepted build is {highest}')
        else:
            super().__init__(f'wrong base, expected build {self.required}, current build is {current}')


class MissingBaseFile(FileNotFoundError):
    """The selected incremental package needs a local file that no longer exists."""


class InvalidBaseFile(ValueError):
    """The bytes required by the incremental package differ on disk."""


def encode(obj):
    return (json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(',', ':'),
                       allow_nan=False) + '\n').encode('utf-8')


def decode(data):
    obj = json.loads(data.decode('utf-8'))
    require(isinstance(obj, dict) and encode(obj) == data, 'noncanonical or duplicate JSON')
    return obj


def check_file(path, directory=False):
    info = path.lstat()
    ordinary = stat.S_ISDIR if directory else stat.S_ISREG
    require(ordinary(info.st_mode) and not (
        getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    ), f'not an ordinary {"directory" if directory else "file"}: {path}')
    return info.st_size


def read_small(path, limit):
    require(check_file(path) <= limit, 'oversized metadata')
    with path.open('rb') as fp:
        data = fp.read(limit + 1)
    require(len(data) <= limit, 'metadata changed')
    return data


def key(path, private=False):
    pem = read_small(path, 16384)
    obj = load_pem_private_key(pem, None) if private else load_pem_public_key(pem)
    require(isinstance(obj, Ed25519PrivateKey if private else Ed25519PublicKey), 'expected Ed25519')
    return obj


def data_path(name, seen):
    # Restricted alphabet covers the current inventory and avoids normalization aliases.
    parts = name.split('/')
    require(len(parts) <= 12 and len(name.encode()) <= 240, 'path too long')
    require(ROOT_FILE.fullmatch(name) or (
        parts[0] in ('formal_data', 'np-media', 'prelude-source')
        and Path(name).suffix[1:] in DATA_TYPES
    ), 'outside the data allowlist')
    for i, part in enumerate(parts):
        require(re.fullmatch(r'[A-Za-z0-9_\u4e00-\u9fff][A-Za-z0-9_. \u4e00-\u9fff—-]*', part)
                and not part.endswith(('.', ' '))
                and not RESERVED.fullmatch(part.partition('.')[0].rstrip())
                and (i == len(parts) - 1 or '.' not in part), 'unsafe data path')
        prefix = '/'.join(parts[:i + 1])
        require(seen.setdefault(prefix.lower(), prefix) == prefix, 'case collision')


def build_number(value):
    return type(value) is int and 0 <= value <= 2**31 - 1


def validate(m):
    require(set(m) == {'game', 'schema', 'abi', 'platform', 'build', 'from_build', 'files'}
            and m['game'] == GAME and type(m['schema']) is int and m['schema'] == 1
            and type(m['abi']) is int and m['abi'] == ABI
            and m['platform'] in (*PLATFORMS, 'all'), 'incompatible package')
    base = m['from_build']
    require(build_number(m['build']) and m['build'] > 0
            and (base is None or build_number(base) and base < m['build']), 'invalid build')
    files = m['files']
    require(isinstance(files, dict) and 0 < len(files) <= MAX_FILES, 'invalid file count')
    seen, total = {}, 0
    for name, row in files.items():
        data_path(name, seen)
        require(isinstance(row, list) and len(row) == 3, 'invalid file record')
        size, digest, origin = row
        require(type(size) is int and 0 < size <= MAX_FILE and isinstance(digest, str)
                and re.fullmatch('[0-9a-f]{64}', digest)
                and (origin == 'zip' or (origin == 'base' and base is not None)), 'invalid file metadata')
        total += size
    require(total <= MAX_TOTAL, 'snapshot too large')
    return total


def authenticate(raw, signature, public, platform):
    require(len(signature) == 64, 'invalid signature length')
    public.verify(signature, raw)
    m = decode(raw)
    validate(m)
    require(platform in PLATFORMS and m['platform'] in ('all', platform), 'wrong platform')
    return m


def children(root, prefix=''):
    check_file(root, directory=True)
    require(prefix.count('/') <= 12, 'directory too deep')
    for path in root.iterdir():
        if path.is_dir(follow_symlinks=False):
            yield from children(path, prefix + path.name + '/')
        else:
            check_file(path)
            yield prefix + path.name


def local(root, name):
    require(root is not None, 'base directory required')
    check_file(root, directory=True)
    for part in name.split('/')[:-1]:
        root = root / part
        check_file(root, directory=True)
    path = root / name.split('/')[-1]
    check_file(path)
    return path


def stream(src, size, dst=None, advance=None):
    digest = hashlib.sha256()
    remaining = size
    while remaining:
        chunk = src.read(min(MIB, remaining))
        require(chunk, 'truncated data')
        remaining -= len(chunk)
        digest.update(chunk)
        if dst is not None:
            dst.write(chunk)
        if advance is not None:
            advance(len(chunk))
    require(not src.read(1), 'unexpected trailing data')
    return digest.hexdigest()


def fingerprint(path, advance=None):
    size = check_file(path)
    require(0 < size <= MAX_FILE, 'invalid data size')
    with path.open('rb') as fp:
        return size, stream(fp, size, advance=advance)


def pack(source, output, private, platform, build, base=None, from_build=None):
    require((base is None) == (from_build is None), 'use --base and --from-build together')
    require(not output.resolve().is_relative_to(source.resolve()), 'keep the ZIP outside the data tree')
    if base is not None:
        check_file(base, directory=True)
    files, seen, total = {}, {}, 0
    for name in children(source):
        require(len(files) < MAX_FILES, 'too many files')
        data_path(name, seen)
        size, digest = fingerprint(source / name)
        total += size
        require(total <= MAX_TOTAL, 'snapshot too large')
        origin = 'zip'
        if base is not None:
            try:
                if fingerprint(local(base, name)) == (size, digest):
                    origin = 'base'
            except FileNotFoundError:
                pass
        files[name] = [size, digest, origin]
    m = dict(game=GAME, schema=1, abi=ABI, platform=platform, build=build, from_build=from_build, files=files)
    validate(m)
    raw = encode(m)
    require(len(raw) <= MAX_MANIFEST, 'manifest too large')
    with output.open('xb') as fp:
        with zipfile.ZipFile(fp, 'w', compression=zipfile.ZIP_STORED) as z:
            z.writestr(MANIFEST, raw)
            z.writestr(SIGNATURE, private.sign(raw))
            for name, (size, digest, origin) in sorted(files.items()):
                if origin == 'zip':
                    entry = zipfile.ZipInfo('data/' + name)
                    entry.file_size = size
                    with local(source, name).open('rb') as src, z.open(entry, 'w') as dst:
                        require(stream(src, size, dst) == digest, 'source changed during packing')
    return m


class BoundedZipReader:
    """Bound the central directory read before ZipFile allocates it, including ZIP64."""
    def __init__(self, fp):
        self.fp = fp
        self.seek, self.tell, self.seekable = fp.seek, fp.tell, fp.seekable
        self.size = os.fstat(fp.fileno()).st_size
        require(self.size <= MAX_TOTAL + 16 * MIB, 'ZIP too large')

    def read(self, n=-1):
        if n < 0:
            n = self.size - self.tell()
        require(0 <= n <= MAX_DIRECTORY, 'oversized ZIP read')
        return self.fp.read(n)


@contextmanager
def opened(archive, public, platform, current, highest):
    check_file(archive)
    with archive.open('rb') as fp, zipfile.ZipFile(BoundedZipReader(fp)) as z:
        items = z.infolist()
        require(2 <= len(items) <= MAX_FILES + 2 and not z.comment
                and min(i.header_offset for i in items) == 0, 'invalid ZIP directory')
        names = set()
        for item in items:
            name = item.filename
            mode = stat.S_IFMT(item.external_attr >> 16)
            require(name == item.orig_filename and name not in names and not item.is_dir()
                    and mode in (0, stat.S_IFREG) and not item.external_attr & 0x410
                    and item.compress_type == zipfile.ZIP_STORED and not item.flag_bits & ~0x800
                    and item.compress_size == item.file_size <= MAX_FILE, 'unsafe ZIP entry')
            names.add(name)
        require({MANIFEST, SIGNATURE} <= names and z.getinfo(MANIFEST).file_size <= MAX_MANIFEST
                and z.getinfo(SIGNATURE).file_size == 64, 'missing or oversized metadata')
        raw, signature = z.read(MANIFEST), z.read(SIGNATURE)
        m = authenticate(raw, signature, public, platform)
        require(build_number(current) and build_number(highest) and current <= highest, 'invalid build state')
        if m['build'] <= highest or m['from_build'] not in (None, current):
            raise VersionMismatch(m, current, highest)
        expected = {MANIFEST, SIGNATURE}
        for name, (size, _, origin) in m['files'].items():
            if origin == 'zip':
                member = 'data/' + name
                require(member in names and z.getinfo(member).file_size == size, 'payload mismatch')
                expected.add(member)
        require(names == expected, 'unlisted ZIP entries')
        yield z, m, raw, signature


def materialize(z, m, base, stage=None, advance=None):
    for name, (size, digest, origin) in m['files'].items():
        if stage is not None:
            path = stage / name
            path.parent.mkdir(parents=True, exist_ok=True)
        if origin == 'zip':
            source = z.open('data/' + name)
        else:
            try:
                source = local(base, name).open('rb')
            except (FileNotFoundError, NotADirectoryError) as error:
                raise MissingBaseFile('missing base file: ' + name) from error
        with source as src, (path.open('xb') if stage is not None else nullcontext()) as dst:
            try:
                require(stream(src, size, dst, advance) == digest, 'data digest mismatch: ' + name)
            except ValueError as error:
                if origin == 'base':
                    raise InvalidBaseFile('damaged base file: ' + name) from error
                raise
            if dst is not None:
                dst.flush()
                os.fsync(dst.fileno())
