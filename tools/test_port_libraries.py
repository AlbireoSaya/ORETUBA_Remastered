"""Exercise native dependency checks on in-memory copies of the shipped files."""
import argparse
from pathlib import Path
from zipfile import ZipFile

import check_ports
import pack


def rejects(message, check, *args):
    try:
        check(*args)
    except ValueError as error:
        if message not in str(error):
            raise
    else:
        raise AssertionError('Expected rejection: ' + message)


def exercise(archive, tag, prefix, members):
    names = {name for name in archive.namelist() if name.startswith(prefix + 'lib')}
    check_ports.library_set(names, prefix, tag, members)
    for name in sorted(names):
        rejects('missing ' + name, check_ports.library_set, names - {name}, prefix, tag, members)
    for key in ('fast/raster.gdextension', 'addons/ffmpeg/ffmpeg.gdextension'):
        changed = members[key].replace(tag.encode(), b'unsupported', 1)
        rejects('incorrect ' + tag, check_ports.library_set, names, prefix, tag, {**members, key: changed})
    data = archive.read(prefix + 'libWinglessRaster.so')
    cpu = 183 if tag.endswith('.arm64') else 62
    mobile = tag.startswith('android.')
    check_ports.elf(data, cpu, tag, mobile)
    rejects('wrong ELF CPU', check_ports.elf, data, 62 if cpu == 183 else 183, tag, mobile)
    rejects('ELF segments', check_ports.elf, data[:64], cpu, tag, mobile)
    print('PASS', tag, len(names), 'required libraries, two descriptors, CPU and truncated header')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('linux_x64', type=Path)
    parser.add_argument('linux_arm64', type=Path)
    parser.add_argument('android', type=Path)
    args = parser.parse_args()
    for arch, path in [('x86_64', args.linux_x64), ('arm64', args.linux_arm64)]:
        with ZipFile(path) as archive:
            pck, = [name for name in archive.namelist() if name.endswith('Wingless.pck')]
            exercise(archive, 'linux.' + arch, pck.removesuffix('Wingless.pck'), pack.read(archive.read(pck)))
    with ZipFile(args.android) as archive:
        members = check_ports.android(archive)
        for arch, abi in [('x86_64', 'x86_64'), ('arm64', 'arm64-v8a')]:
            exercise(archive, 'android.' + arch, f'lib/{abi}/', members)


if __name__ == '__main__':
    main()
