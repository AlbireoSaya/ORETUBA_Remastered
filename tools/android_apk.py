"""Stream the offline data tree into a Godot 4.7.2 Android export.

Android APKs require ZIP32. The Godot sparse index describes files that
Android's AssetManager reads in place. Only the game code and the index
are held in memory. All in-game data identities come from the build plan.
"""
from contextlib import contextmanager
import hashlib
import io
import json
import os
from pathlib import Path
import struct
import zipfile

import portable_data as data

DATA = 'assets/wingless-data/'
SPARSE = 'assets/assets.sparsepck'
PLAN = 'assets/ports/portable_data.json'
# These readers reopen a separate AAsset for each short range. Avoid a
# second, whole-file DEFLATE pass before each seek to a Zstd page.
SEEK_TABLES = frozenset({
    'assets/fast/extra.bin', 'assets/fast/joins.bin', 'assets/fast/ledger.bin',
    'assets/fast/portraits.bin', 'assets/fast/projection.dat', 'assets/fast/treatments.bin',
    'assets/fast/values.bin', 'assets/motion/events/folds.bin', 'assets/motion/events/iris.bin',
    'assets/motion/events/lids.bin',
})
# Keep signing overhead and the central directory inside the 32-bit offset range.
MAX_APK = (1 << 32) - 1
TARGET = 3_800_000_000
HEADER = struct.Struct('<4s5I2Q')
ENTRY = struct.Struct('<QQ16sI')
PREFIX = (b'GDPC', 4, 4, 7, 2, 6, 0, 104)


def require(truth, message):
    if not truth:
        raise ValueError(message)


def sparse_index(raw, positions=None):
    """Stock exports use zero offsets. Our installed APK must use actual ZIP positions."""
    require(len(raw) >= 108 and HEADER.unpack_from(raw) == PREFIX and not any(raw[40:104]),
            'Expected Godot 4.7.2 sparse index')
    count, = struct.unpack_from('<I', raw, 104)
    require(0 < count < 65535, 'Invalid sparse index count')
    result = {}
    pos = 108
    for _ in range(count):
        require(pos + 4 <= len(raw), 'Truncated sparse index')
        n, = struct.unpack_from('<I', raw, pos)
        pos += 4
        require(0 < n <= 4096 and not n % 4 and pos + n + ENTRY.size <= len(raw), 'Invalid sparse path')
        name = raw[pos:pos+n].rstrip(b'\0').decode('utf-8')
        pos += n
        offset, size, md5, flags = ENTRY.unpack_from(raw, pos)
        pos += ENTRY.size
        require(offset == (0 if positions is None else positions.get(name, -1))
                and not flags and name not in result and '\0' not in name
                and '\\' not in name and not set(name.split('/')) & {'', '.', '..'}, 'Bad sparse record ' + name)
        result[name] = (size, md5)
    require(pos == len(raw), 'Trailing bytes in sparse index')
    return result


def encode_index(rows, positions=None):
    buf = bytearray(HEADER.pack(*PREFIX) + bytes(64))
    buf += struct.pack('<I', len(rows))
    for name, (size, md5) in sorted(rows.items()):
        encoded = name.encode('utf-8')
        encoded += bytes(-len(encoded) % 4)
        offset = positions[name] if positions is not None else 0
        buf += struct.pack('<I', len(encoded)) + encoded + ENTRY.pack(offset, size, md5, 0)
    require(sparse_index(buf, positions) == rows, 'Sparse index did not round trip')
    return buf


def asset_positions(archive):
    # In 4.7.2 PackedData::get_size treats offset 0 as a deleted file, even
    # for sparse assets. FileAccessPack opens the individual AssetManager
    # object at 0. Record its nonzero ZIP payload location in the directory
    # so both static get_size and actual seek/read work on Android.
    positions = {}
    resume = archive.fp.tell()
    try:
        for info in archive.infolist():
            if info.filename.startswith('assets/'):
                archive.fp.seek(info.header_offset + 26)
                n, extra = struct.unpack('<HH', archive.fp.read(4))
                positions[info.filename[7:]] = info.header_offset + 30 + n + extra
    finally:
        archive.fp.seek(resume)
    return positions


def check_size(size, budget):
    require(0 < budget <= MAX_APK, 'Invalid APK budget')
    if size > budget:
        raise ValueError(f'APK 体积 {size:,} 字节，超出目标 {size - budget:,} 字节。请调整转码参数。')


@contextmanager
def zip32(path):
    # Python conservatively starts ZIP64 at 2 GiB. ZIP32 offsets are unsigned,
    # so the interval from 2 GiB to 4 GiB is representable without extensions.
    # The builder runs serially, after all subprocesses writing files have exited.
    previous = zipfile.ZIP64_LIMIT
    try:
        zipfile.ZIP64_LIMIT = MAX_APK - 1
        with zipfile.ZipFile(path, 'x', allowZip64=False) as output:
            yield output
    finally:
        zipfile.ZIP64_LIMIT = previous


def open_entry(archive, name, size, method=zipfile.ZIP_STORED):
    info = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
    info.file_size = size
    info.compress_type = method
    info.external_attr = 0o100644 << 16
    if method == zipfile.ZIP_STORED:
        alignment = 16384 if name.startswith('lib/') and name.endswith('.so') else 4
        start = archive.fp.tell() + 30 + len(name.encode('utf-8'))
        if start % alignment:
            # Android's resource alignment extra field, including its 6 byte header.
            zeros = (-(start + 6)) % alignment
            info.extra = struct.pack('<HHH', 0xD935, 2 + zeros, alignment) + bytes(zeros)
    return archive.open(info, 'w')


def transfer(source, dest, name, size, digest=None):
    sha = hashlib.sha256()
    md5 = hashlib.md5(usedforsecurity=False)  # Godot sparse directory field.
    left = size
    while left:
        buf = source.read(min(data.MIB, left))
        require(buf, 'Truncated file ' + name)
        if dest is not None:
            dest.write(buf)
        left -= len(buf)
        sha.update(buf)
        md5.update(buf)
    require(not source.read(1), 'File grew during build ' + name)
    if digest is not None:
        require(sha.hexdigest() == digest, 'Mismatched SHA-256 ' + name)
    return sha.hexdigest(), md5.digest()


def check_name(name):
    require(isinstance(name, str) and '\\' not in name and '\0' not in name
            and not any(x in ('', '.', '..') for x in name.split('/')), 'Unsafe APK path')
    require(not name.lower().endswith(('.jks', '.keystore', '.pem', '.key', '.p12')),
            'Unexpected key material in export')


def data_files(plan):
    info = json.loads(plan)
    require(info['format'] == 'wingless-data/1' and info['release'] == 'beta1', 'Invalid data plan')
    rows = {}
    for volume in info['volumes']:
        for name, size, digest in volume:
            check_name(name)
            require(name not in rows and (name in data.CORE or (
                name.startswith(('formal_data/', 'np-media/', 'prelude-source/'))
                and Path(name).suffix[1:] in data.DATA_TYPES)), 'Unexpected game data ' + name)
            rows[name] = [size, digest]
    # Enforce all name, type and size rules also on the independent check path.
    data.make_plan(rows)
    require(info['checks'] == {k: rows[k][0] for k in data.CORE}, 'Invalid data core checks')
    return rows


def build(base, source, overlay, files, destination, budget=TARGET, *, updates=None):
    """Append only catalogued assets. Stream from the original or a verified replacement."""
    data.make_plan(files)
    paths = {}
    for name, (size, digest) in files.items():
        root = overlay if os.path.lexists(overlay / name) else source
        paths[name] = data.checked_source(root, name, size)
    check_size(sum(v[0] for v in files.values()), budget)
    updates = {} if updates is None else {'assets/' + key: value for key, value in updates.items()}
    with zipfile.ZipFile(base) as original:
        require(data_files(updates.get(PLAN, original.read(PLAN))) == files, 'Export plan differs from prepared data')
        names = original.namelist()
        require(len(names) == len(set(names)) and not any(n.startswith(DATA) for n in names),
                'Expected a fresh export without embedded data')
        require(not any(n.upper().startswith('META-INF/') and n.upper().endswith(('.SF', '.RSA', '.DSA', '.EC'))
                        for n in names), 'Expected an unsigned Android export')
        require(len(names) + len(files) < 65535, 'Too many APK entries')
        rows = sparse_index(original.read(SPARSE))
        require(not any(k.startswith('wingless-data/') for k in rows), 'Data already indexed')
        require(set(updates) <= set(names) & {'assets/' + k for k in rows}, 'Unknown replacement in template')
        checks = {}
        with zip32(destination) as out:
            for info in original.infolist():
                name = info.filename
                if name == SPARSE:
                    continue
                check_name(name)
                require(info.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED),
                        'Unexpected method ' + name)
                changed = name in updates
                size = len(updates[name]) if changed else info.file_size
                stream = io.BytesIO(updates[name]) if changed else original.open(info)
                method = zipfile.ZIP_STORED if name in SEEK_TABLES else info.compress_type
                with stream as src, open_entry(out, name, size, method) as dst:
                    sha, md5 = transfer(src, dst, name, size)
                if name.startswith('assets/') and name[7:] in rows:
                    if changed:
                        rows[name[7:]] = (size, md5)
                    else:
                        require(rows[name[7:]] == (size, md5), 'Base index mismatch ' + name)
                checks[name] = (size, sha)
            check_size(out.fp.tell() + sum(v[0] for v in files.values()), budget)
            for name, (size, digest) in sorted(files.items()):
                asset = DATA + name
                with paths[name].open('rb') as src, open_entry(out, asset, size) as dst:
                    _, md5 = transfer(src, dst, name, size, digest)
                rows[asset[7:]] = (size, md5)
                checks[asset] = (size, digest)
            raw = encode_index(rows, asset_positions(out))
            with open_entry(out, SPARSE, len(raw)) as dst:
                dst.write(raw)
            checks[SPARSE] = (len(raw), hashlib.sha256(raw).hexdigest())
    check_size(destination.stat().st_size, budget)
    return checks


def verify(apk, budget=TARGET, expected=None):
    """Check every data byte and the engine's path, length, and checksum metadata."""
    size = apk.stat().st_size
    check_size(size, budget)
    with apk.open('rb') as f:
        require(size >= 22, 'Truncated APK')
        f.seek(-22, 2)
        magic, disk, start, local, count, length, offset, comment = struct.unpack('<4s4H2IH', f.read(22))
        require(magic == b'PK\x05\x06' and not disk and not start and not comment and local == count
                and count < 65535 and offset + length == size - 22, 'Expected a single ZIP32 archive')
    with zipfile.ZipFile(apk) as z:
        names = z.namelist()
        require(len(names) == len(set(names)) == count, 'Duplicate APK entries')
        require(z.getinfo(PLAN).file_size <= 4 * data.MIB and z.getinfo(SPARSE).file_size <= 8 * data.MIB,
                'Oversized embedded index')
        files = data_files(z.read(PLAN))
        rows = sparse_index(z.read(SPARSE), asset_positions(z))
        wanted = {DATA + name for name in files}
        require(wanted == {k for k in names if k.startswith(DATA)}, 'Missing or unexpected embedded data')
        require(set(rows) <= {k[7:] for k in names if k.startswith('assets/')}, 'Missing indexed game file')
        if expected is not None:
            require(set(names) == set(expected), 'Signing changed the APK member list')
        for info in z.infolist():
            name = info.filename
            check_name(name)
            if name in SEEK_TABLES:
                require(info.compress_type == zipfile.ZIP_STORED, 'Compressed seek table ' + name)
            if info.compress_type == zipfile.ZIP_STORED:
                alignment = 16384 if name.startswith('lib/') and name.endswith('.so') else 4
                z.fp.seek(info.header_offset + 26)
                n, extra = struct.unpack('<HH', z.fp.read(4))
                require((info.header_offset + 30 + n + extra) % alignment == 0, 'Unaligned file ' + name)
            require(info.extract_version < 45 and info.file_size <= data.VOLUME_LIMIT
                    and info.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED),
                    'Invalid APK file ' + name)
            if name in wanted:
                length, digest = files[name[len(DATA):]]
                require(info.compress_type == zipfile.ZIP_STORED and info.file_size == length
                        and name[7:] in rows, 'Invalid embedded asset ' + name)
            else:
                digest = None
            with z.open(info) as stream:
                sha, md5 = transfer(stream, None, name, info.file_size, digest)
            if expected is not None:
                require(expected[name] == (info.file_size, sha), 'Signed file mismatch ' + name)
            if name.startswith('assets/') and name[7:] in rows:
                require(rows[name[7:]] == (info.file_size, md5), 'Engine index mismatch ' + name)
    return dict(bytes=size, embedded_files=len(files), embedded_bytes=sum(size for size, _ in files.values()))
