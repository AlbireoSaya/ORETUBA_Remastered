"""Build four independent beta1 data ZIPs and matching desktop program ZIPs.

python -B tools/portable_release.py --runtime /path/to/beta1 --clients /path/to/exports --output /new/release
Use --only data1 (etc.) to build one missing asset at a time. Extract the
four data archives and ONE client into the same empty parent directory.
The client inputs must be trusted, checked builds from build.py and ports.py.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import tempfile
import unicodedata
from zipfile import BadZipFile, LargeZipFile, ZipFile, ZipInfo, ZIP_DEFLATED, ZIP_STORED

if __package__:
    from . import portable_data
else:
    import portable_data

ROOT = portable_data.INVENTORY.parents[1]
VOLUME_LIMIT = 1900 * 1024**2
ASSET_LIMIT = 2 * 1024**3  # Strictly below GitHub's per-asset limit.
PREFIX = 'Wingless/'
NAMES = {
    **{f'data{i}': f'Wingless-Data-{i}.zip' for i in range(1, 5)},
    'windows': 'Wingless-Windows-x64.zip',
    'linux-x86_64': 'Wingless-linux-x86_64.zip',
    'linux-arm64': 'Wingless-linux-arm64.zip',
    'macos': 'Wingless-macOS-universal.zip',
}
NOTICES = {'LICENSE', 'ASSETS_LICENSE.md', 'THIRD_PARTY_NOTICES.md', 'licenses/Zig-MIT.txt'}
LINUX = {'Wingless', 'Wingless.pck', 'libWinglessRaster.so', 'libgdffmpeg.so',
         'libavcodec.so.60', 'libavformat.so.60', 'libavutil.so.58',
         'libswresample.so.4', 'libswscale.so.7'}
APP = '我们没有翅膀 重制版'
MAC_EXEC = {f'MacOS/{APP}', 'Frameworks/libWinglessAppleVideo.dylib',
            'Frameworks/libWinglessRaster.dylib'}
MAC_FILES = MAC_EXEC | {'Info.plist', 'PkgInfo', 'Resources/PrivacyInfo.xcprivacy',
                        'Resources/icon.icns', f'Resources/{APP}.pck', '_CodeSignature/CodeResources'}


def groups():
    files, _ = portable_data.inventory()
    result = json.loads(portable_data.make_plan(files, limit=VOLUME_LIMIT))['volumes']
    if len(result) != 4:
        raise ValueError('Expected four beta1 data archives')
    return result


def windows_files(rows):
    # Unlike ports.py exports, the Windows PCK checks 11 loose adapter receipts.
    required = {'Wingless.exe', 'WinglessRaster.dll', 'override.cfg',
                '成品说明.md', '从RC01导入个人进度.cmd'}
    keys = {name for name in rows if name in required
            or ('/' not in name and name.endswith('.dll')) or name.startswith('licenses/')
            or (name.startswith('prelude-source/') and name.endswith('.gd'))}
    if (len(keys) != 36 or sum(k.endswith('.dll') for k in keys) != 8
            or sum(k.endswith('.gd') for k in keys) != 11
            or not required <= keys):
        raise ValueError('Incomplete beta1 Windows inventory')
    return keys


def stream(source, name, size, target=None):
    digest = hashlib.sha256()
    while size:
        block = source.read(min(size, portable_data.MIB))
        if not block:
            raise ValueError('Short input: ' + name)
        digest.update(block)
        if target is not None:
            target.write(block)
        size -= len(block)
    if source.read(1):
        raise ValueError('Oversize input: ' + name)
    return digest.hexdigest()


class Writer:
    """Track hashes of exactly the bytes sent to zipfile, including client inputs."""

    def __init__(self, archive, method):
        self.archive = archive
        self.method = method
        self.records = {}
        self.seen = set()

    def add(self, name, source, size, expected=None, mode=0o644):
        key = unicodedata.normalize('NFD', name).casefold()
        if (size <= 0 or key in self.seen or any(c in name for c in '\\:\0')
                or any(not p or p.startswith('.') or p.endswith((' ', '.')) for p in name.split('/'))):
            raise ValueError('Invalid or duplicate path: ' + name)
        self.seen.add(key)
        info = ZipInfo(PREFIX + name, (2020, 1, 1, 0, 0, 0))
        info.create_system = 3
        info.external_attr = (stat.S_IFREG | mode) << 16
        info.compress_type = self.method
        info.file_size = size
        with self.archive.open(info, 'w') as output:
            actual = stream(source, name, size, output)
        if expected is not None and actual != expected:
            raise ValueError('Incorrect source SHA-256: ' + name)
        self.records[info.filename] = (size, actual, mode)

    def file(self, root, name, row=None):
        size, expected = row if row is not None else ((root / name).lstat().st_size, None)
        path = portable_data.checked_source(root, name, size)
        with path.open('rb') as source:
            self.add(name, source, size, expected)


def add_client(writer, clients, kind, rows):
    mac = kind == 'macos'
    prefix = f'{APP}.app/Contents/' if mac else PREFIX
    filename = NAMES[kind]
    path = portable_data.checked_source(clients, filename, (clients / filename).lstat().st_size)
    with ZipFile(path) as src:
        entries = src.infolist()
        names = {i.filename.removeprefix(prefix) for i in entries}
        licenses = {k for k in rows if k.startswith('licenses/')}
        if (len(entries) != len(names) or sum(i.file_size for i in entries) >= ASSET_LIMIT
                or any(not i.filename.startswith(prefix) or i.orig_filename != i.filename
                       or not stat.S_ISREG(i.external_attr >> 16) for i in entries)):
            raise ValueError('Invalid client layout: ' + filename)
        if mac:
            if names != MAC_FILES:
                raise ValueError('Unexpected macOS bundle layout')
        elif (not LINUX | NOTICES | licenses <= names
              or any(k not in LINUX | NOTICES and not k.startswith('licenses/') for k in names)):
            raise ValueError('Unexpected Linux client layout')
        for info in sorted(entries, key=lambda i: i.filename):
            key = info.filename.removeprefix(prefix)
            mode = 0o755 if (key in MAC_EXEC if mac else key == 'Wingless') else 0o644
            original = stat.S_IMODE(info.external_attr >> 16)
            if (mac or mode == 0o755) and original != mode:
                raise ValueError('Unexpected permissions: ' + info.filename)
            with src.open(info) as source:
                writer.add(info.filename if mac else key, source, info.file_size, mode=mode)
    if mac:
        for name in sorted(NOTICES | {k for k in licenses if not k.startswith('licenses/ffmpeg/')}):
            writer.file(ROOT, name, rows.get(name))


def verify(path, records, method):
    if path.stat().st_size >= ASSET_LIMIT:
        raise ValueError('Release asset too large: ' + path.name)
    with ZipFile(path) as archive:
        if archive.namelist() != list(records):
            raise ValueError('ZIP directory changed: ' + path.name)
        for info in archive.infolist():
            size, sha, mode = records[info.filename]
            if (info.file_size != size or info.compress_type != method or info.extract_version > 20
                    or info.extra or info.create_system != 3 or info.external_attr >> 16 != stat.S_IFREG | mode):
                raise ValueError('Incorrect ZIP metadata: ' + info.filename)
            with archive.open(info) as source:
                if stream(source, info.filename, size) != sha:
                    raise ValueError('Incorrect archived SHA-256: ' + info.filename)


def build(runtime, clients, output, only=None):
    kinds = [only] if only else list(NAMES)
    output.mkdir(parents=True, exist_ok=True)
    for kind in kinds:
        dest = output / NAMES[kind]
        if os.path.lexists(dest):
            raise FileExistsError('Refusing to overwrite ' + str(dest))
    rows = json.loads(portable_data.INVENTORY.read_bytes())
    volumes = groups() if any(k.startswith('data') for k in kinds) else []
    # Verify the entire requested batch before publishing any of its names.
    with tempfile.TemporaryDirectory(prefix='.portable-', dir=output) as tmp:
        for kind in kinds:
            path = Path(tmp) / NAMES[kind]
            method = ZIP_STORED if kind.startswith('data') else ZIP_DEFLATED
            with ZipFile(path, 'x', allowZip64=False) as archive:
                writer = Writer(archive, method)
                if kind.startswith('data'):
                    for name, size, sha in volumes[int(kind[-1]) - 1]:
                        writer.file(runtime, name, (size, sha))
                elif kind == 'windows':
                    for name in sorted(windows_files(rows)):
                        writer.file(runtime, name, rows[name])
                    writer.file(clients, 'Wingless.pck')
                    for name in sorted(NOTICES):
                        writer.file(ROOT, name)
                else:
                    add_client(writer, clients, kind, rows)
            verify(path, writer.records, method)
            print('Verified', path.name, len(writer.records), 'files,', path.stat().st_size, 'bytes', flush=True)
        for kind in kinds:
            name = NAMES[kind]
            portable_data._publish_new(Path(tmp) / name, output / name)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', required=True, type=Path, help='Extracted Windows beta1')
    parser.add_argument('--clients', required=True, type=Path, help='New Windows PCK and Linux/macOS ZIPs')
    parser.add_argument('--output', required=True, type=Path, help='Destination directory, never replaces assets')
    parser.add_argument('--only', choices=NAMES, help='Build just this asset')
    options = parser.parse_args(argv)
    try:
        build(**vars(options))
    except (OSError, ValueError, BadZipFile, LargeZipFile) as error:
        parser.exit(1, f'Build failed: {error}\n')


if __name__ == '__main__':
    main()
