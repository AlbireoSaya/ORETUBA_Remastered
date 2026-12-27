"""Check Godot 4.7's built-in ad-hoc signatures inside a macOS export ZIP.

This checks byte integrity, including the hashes of nested code. Developer ID
trust, notarization and launch policy still require testing on macOS.
"""
import argparse
import hashlib
import plistlib
import struct
from xml.parsers.expat import ExpatError
from zipfile import BadZipFile, ZipFile


def require(ok, message):
    if not ok:
        raise ValueError(message)


def _images(data):
    """Yield the two thin Mach-O files, excluding universal binary padding."""
    require(struct.unpack_from('>II', data) == (0xcafebabe, 2), 'expected a universal binary')
    end = 48
    for i, expected in enumerate((0x1000007, 0x100000C)):
        cpu, _, offset, size, alignment = struct.unpack_from('>5I', data, 8 + i * 20)
        require(cpu == expected and 12 <= alignment <= 20 and not offset % (1 << alignment)
                and offset >= end and size >= 32 and offset + size <= len(data), 'bad CPU slice')
        end = offset + size
        image = memoryview(data)[offset:end]
        magic, arch, _, _, count, length = struct.unpack_from('<6I', image)
        require(magic == 0xfeedfacf and arch == cpu and length <= size - 32, 'bad Mach-O header')
        pos, start = 32, None
        for _ in range(count):
            cmd, n = struct.unpack_from('<II', image, pos)
            require(n >= 8 and pos + n <= 32 + length, 'invalid load command')
            if cmd == 0x1d:  # LC_CODE_SIGNATURE
                require(start is None and n == 16, 'invalid code signature command')
                start, span = struct.unpack_from('<II', image, pos + 8)
                require(start >= 32 + length and start + span == size, 'signature extent')
            pos += n
        require(start is not None and pos == 32 + length, 'missing code signature')
        yield image[:start], image[start:]


def _signature(raw):
    """Read the embedded SuperBlob and retain both Godot CodeDirectories.

    Godot emits SHA-256 and SHA-1 under the same slot number (zero).
    Indexing these by slot alone would silently drop the SHA-256 directory.
    """
    magic, size, count = struct.unpack_from('>III', raw)
    end = 12 + count * 8
    require(magic == 0xfade0cc0 and end <= size <= len(raw) and not any(raw[size:]),
            'bad embedded signature')
    directories, slots = [], {}
    expected = {2: 0xfade0c01, 5: 0xfade7171, 7: 0xfade7172, 0x10000: 0xfade0b01}
    for i in range(count):
        slot, offset = struct.unpack_from('>II', raw, 12 + i * 8)
        kind, length = struct.unpack_from('>II', raw, offset)
        require(offset == end and length >= 8 and length <= size - offset, 'bad signature component')
        end = offset + length
        if slot == 0 and kind == 0xfade0c02:
            directories.append(raw[offset:end])
        else:
            require(expected.get(slot) == kind and slot not in slots, 'unexpected signature component')
            slots[slot] = raw[offset:end]
    require(end == size and len(directories) == 2 and 2 in slots and len(slots.pop(0x10000, b'')) == 8,
            'incomplete ad-hoc signature')
    return directories, slots


def _directory(cd, code, special, identifier):
    fields = struct.unpack_from('>9I4B', cd)
    _, _, version, flags, off, name, n_special, pages, limit, size, method, _, shift = fields
    require(version == 0x20500 and flags & 2 and shift == 12 and limit == len(code),
            'unexpected ad-hoc CodeDirectory')
    digest = {1: hashlib.sha1, 2: hashlib.sha256}.get(method)
    page = 1 << shift
    require(digest and digest().digest_size == size and pages == (limit + page - 1) // page
            and n_special == 7 and off + size * pages == len(cd)
            and 96 <= name < off - n_special * size, 'invalid CodeDirectory layout')
    if identifier:
        require(bytes(cd[name:off - n_special * size]).split(b'\0', 1)[0] == identifier.encode('utf-8'),
                'CodeDirectory bundle identifier')
    for i in range(1, n_special + 1):
        expected = digest(special[i]).digest() if i in special else bytes(size)
        pos = off - i * size
        require(cd[pos:pos + size] == expected, f'bad special slot {i} ({digest().name})')
    for i in range(pages):
        pos = off + i * size
        if cd[pos:pos + size] != digest(code[i * page:(i + 1) * page]).digest():
            raise ValueError(f'bad executable page {i} ({digest().name})')
    return method, digest(cd).digest()[:20], pages


def _verify_code(data, metadata, identifier, counts):
    hashes = set()
    for code, signature in _images(data):
        directories, slots = _signature(signature)
        if identifier:
            require(5 in slots and 7 in slots, 'missing main executable entitlements')
            slots.update(metadata)
        methods = set()
        for cd in directories:
            method, cdhash, pages = _directory(cd, code, slots, identifier)
            methods.add(method)
            counts['directories'] += 1
            if method == 2:
                hashes.add(cdhash)
                counts['pages'] += pages
        require(methods == {1, 2}, 'missing SHA-1 or SHA-256 CodeDirectory')
        counts['slices'] += 1
    return hashes


def _resource(z, name):
    sha1, sha256 = hashlib.sha1(), hashlib.sha256()
    with z.open(name) as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            sha1.update(block)
            sha256.update(block)
    return sha1.digest(), sha256.digest()


def verify(z: ZipFile, root: str) -> dict[str, int]:
    """Verify one exported .app/Contents/ tree in an open ZIP, raising ValueError on mismatch."""
    require(root.endswith('.app/Contents/'), 'expected the app Contents/ prefix')
    counts = dict(slices=0, directories=0, pages=0, resources=0)
    name = root
    try:
        info = z.read(root + 'Info.plist')
        resources = z.read(root + '_CodeSignature/CodeResources')
        plist = plistlib.loads(info)
        identifier = plist['CFBundleIdentifier']
        host = 'MacOS/' + plist['CFBundleExecutable']
        seal = plistlib.loads(resources)
        legacy, records = seal['files'], seal['files2']
        require(isinstance(legacy, dict) and isinstance(records, dict), 'invalid resource inventories')
        paths = [n[len(root):] for n in z.namelist() if n.startswith(root) and not n.endswith('/')]
        excluded = {host, 'PkgInfo', 'Info.plist', '_CodeSignature/CodeResources'}
        require(len(paths) == len(set(paths)) and set(paths) - excluded == set(records),
                'resource inventory mismatch')
        require(set(legacy) == {path for path in records if path.startswith('Resources/')},
                'inconsistent resource inventories')
        name = root + host
        require(isinstance(identifier, str) and identifier, 'empty app identifier')
        _verify_code(z.read(name), {1: info, 3: resources}, identifier, counts)
        for path, entry in records.items():
            name = root + path
            require(isinstance(entry, dict), 'invalid resource record')
            if path in legacy:
                sha1, sha256 = _resource(z, name)
                require(legacy[path] == entry['hash'] == sha1 and entry['hash2'] == sha256,
                        'resource hash mismatch')
                counts['resources'] += 1
            else:
                require(path.startswith('Frameworks/') and path.endswith('.dylib'), 'unexpected nested code')
                hashes = _verify_code(z.read(name), {}, None, counts)
                terms = {f'cdhash H"{h.hex()}"' for h in hashes}
                require(entry['cdhash'] in hashes and isinstance(entry['requirement'], str)
                        and set(entry['requirement'].split(' or ')) == terms,
                        'nested code requirement mismatch')
    except (BadZipFile, ExpatError, KeyError, TypeError, ValueError, struct.error, plistlib.InvalidFileException) as exc:
        raise ValueError(f'{name}: {exc}') from exc
    return counts


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('archive')
    with ZipFile(cli.parse_args().archive) as archive:
        prefix, = [n.removesuffix('Info.plist') for n in archive.namelist()
                   if n.endswith('.app/Contents/Info.plist')]
        print('macOS ad-hoc signature integrity OK', verify(archive, prefix))
