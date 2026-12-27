"""Split an authenticated offline APK at asset boundaries, or reassemble it on a PC.

The authorized publisher supplies the SHA-256 of the signed APK. The mobile
client receives a trusted manifest *inside its own signed APK*. It imports
only the catalogued data ranges, never code, native libraries or ZIP paths.
"""
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
import zipfile

import android_apk as apk
from portable_data import MIB

NAME = 'Wingless-Android-offline.apk'
RELEASES = 'https://github.com/AlbireoSaya/ORETUBA_Remastered/releases/download/'
LIMIT = 320 * MIB


def check_digest(pin):
    if not isinstance(pin, str) or not re.fullmatch('[0-9a-f]{64}', pin):
        raise ValueError('Expected the trusted lowercase SHA-256 of the signed APK')


def encode(info):
    return (json.dumps(info, ensure_ascii=False, sort_keys=True, separators=(',', ':')) + '\n').encode()


def _groups(archive, length, limit):
    # The first piece contains the client. Every later piece starts at
    # a local header and has only complete, uncompressed game files.
    files = apk.data_files(archive.read(apk.PLAN))
    positions = apk.asset_positions(archive)
    rows = sorted((i for i in archive.infolist() if i.filename.startswith(apk.DATA)),
                  key=lambda i: i.header_offset)
    if ([i.filename for i in rows] != [apk.DATA + name for name in sorted(files)]
            or not 0 < rows[0].header_offset <= limit):
        raise ValueError('Expected an ordered, complete offline game APK')
    starts = [0, rows[0].header_offset]
    groups = [[]]
    end = starts[-1]
    for item in rows:
        name = item.filename[len(apk.DATA):]
        size, pin = files[name]
        offset = positions[item.filename[7:]]
        if (item.compress_type != zipfile.ZIP_STORED or item.flag_bits & 1
                or item.file_size != size or item.compress_size != size
                or not end <= item.header_offset < offset < offset + size <= length):
            raise ValueError('Invalid game data range for ' + name)
        end = offset + size
        if end - starts[-1] > limit:
            if not groups[-1] or end - item.header_offset > limit:
                raise ValueError('An individual game asset exceeds the part limit')
            starts.append(item.header_offset)
            groups.append([])
        groups[-1].append([name, size, pin, offset - starts[-1]])
    # Include the sparse index, APK signatures and ZIP directory in the last
    # part for exact PC reassembly. The game never imports those byte ranges.
    starts.append(length)
    sizes = [b - a for a, b in zip(starts, starts[1:])]
    if len(sizes) > 999 or max(sizes) > limit:
        raise ValueError('Too many parts or insufficient room for the APK directory')
    return groups, sizes


def _transfer(src, dst, size, whole):
    piece = hashlib.sha256()
    while size:
        block = src.read(min(MIB, size))
        if not block:
            raise ValueError('Truncated input')
        if dst is not None and dst.write(block) != len(block):
            raise OSError('Short write')
        whole.update(block)
        piece.update(block)
        size -= len(block)
    return piece.hexdigest()


@contextmanager
def _new_output(target):
    if target is None:
        yield None
        return
    with target.open('xb') as output:
        yield output


def make_delivery(source, expected, tag, directory=None, *, limit=LIMIT):
    check_digest(expected)
    if (not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,79}', tag)
            or not 0 < limit <= 360 * MIB):
        raise ValueError('Invalid release tag or part limit')
    apk.check_size(source.stat().st_size, apk.TARGET)
    with source.open('rb') as fp:
        with zipfile.ZipFile(fp) as archive:
            volumes, sizes = _groups(archive, os.fstat(fp.fileno()).st_size, limit)
            plan = json.loads(archive.read(apk.PLAN))
        if directory is not None:
            directory.mkdir(mode=0o755)
        fp.seek(0)
        whole = hashlib.sha256()
        parts = []
        for number, size in enumerate(sizes, 1):
            filename = f'{NAME}.{number:03d}'
            with _new_output(None if directory is None else directory / filename) as output:
                digest = _transfer(fp, output, size, whole)
            parts.append(dict(url=f'{RELEASES}{tag}/{filename}', bytes=size, sha256=digest))
        if fp.read(1) or whole.hexdigest() != expected:
            raise ValueError('APK does not match the trusted digest. Do not publish the output.')
    # A new download address or a different slice boundary must not
    # invalidate a completed, identical installation. Partial progress
    # can be reused only with the same ordering and range layout.
    rows = sorted(row[:3] for group in volumes for row in group)
    plan.update(volumes=volumes, parts=parts[1:],
                content_sha256=hashlib.sha256(encode(rows)).hexdigest(),
                layout_sha256=hashlib.sha256(encode(volumes)).hexdigest())
    if len(encode(plan)) > 4 * MIB:
        raise ValueError('Oversized client data plan')
    report = dict(format='wingless-delivery/1', name=NAME, bytes=sum(sizes),
                  sha256=expected, parts=parts, data_files=sum(map(len, volumes)),
                  data_download=sum(sizes[1:]), plan_sha256=hashlib.sha256(encode(plan)).hexdigest())
    if directory is not None:
        (directory / 'Wingless-Android-parts.json').write_bytes(encode(report))
    return plan, report


def join(folder, expected, destination):
    check_digest(expected)
    if destination.suffix.lower() != '.apk' or os.path.lexists(destination):
        raise ValueError('Choose a new .apk destination')
    pieces = sorted(p for p in folder.iterdir()
                    if re.fullmatch(re.escape(NAME) + r'\.[0-9]{3}', p.name))
    if len(pieces) < 2 or any(p.name != f'{NAME}.{n:03d}' for n, p in enumerate(pieces, 1)):
        raise ValueError('Use a complete set of consecutive parts starting at .001')
    if any(p.is_symlink() or not p.is_file() or not 0 < p.stat().st_size <= 360 * MIB for p in pieces):
        raise ValueError('Invalid part type or length')
    total = sum(p.stat().st_size for p in pieces)
    apk.check_size(total, apk.TARGET)
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        staged = Path(temp) / NAME
        whole = hashlib.sha256()
        with staged.open('xb') as out:
            for part in pieces:
                with part.open('rb') as src:
                    _transfer(src, out, part.stat().st_size, whole)
                    if src.read(1):
                        raise ValueError('Part changed while joining')
        if whole.hexdigest() != expected:
            raise ValueError('Reassembled APK failed verification')
        # Publish only after the complete APK matches the trusted digest.
        from portable_data import _publish_new
        _publish_new(staged, destination)
    return dict(bytes=total, sha256=expected)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--split', type=Path, help='Verified, signed offline APK')
    group.add_argument('--join', type=Path, help='Folder containing all APK parts')
    parser.add_argument('--tag', help='GitHub release tag for the mobile client')
    parser.add_argument('--expected-sha256', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.split:
        if not args.tag:
            parser.error('--split requires --tag')
        result = make_delivery(args.split, args.expected_sha256, args.tag, args.output)[1]
    else:
        result = join(args.join, args.expected_sha256, args.output)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
