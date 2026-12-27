"""Cross-build WinglessRaster and exercise native and fallback paths in isolation."""
import argparse
import os
from pathlib import Path
import platform
import shutil
import struct
import subprocess
import tempfile

from native_ports import build, check_ios_archive

ROOT = Path(__file__).resolve().parents[1]
TARGETS = ('linux-x86_64', 'linux-arm64', 'macos', 'android-arm64', 'android-x86_64',
           'ios-arm64', 'ios-simulator')


def check_binary(target: str, path: Path):
    data = path.read_bytes()
    if b'wingless_raster_init\0' not in data:
        raise ValueError(f'Missing entry point: {target}')
    if target in ('macos', 'ios-simulator'):
        if struct.unpack_from('>II', data) != (0xcafebabe, 2):
            raise ValueError('Expected a universal Mach-O library')
        for i, cpu in enumerate((0x1000007, 0x100000c)):
            arch, _, offset, size, align = struct.unpack_from('>IIIII', data, 8 + 20 * i)
            lib = data[offset:offset + size]
            if (arch != cpu or align != 14 or offset % (1 << align) or len(lib) != size or
                    b'_wingless_raster_init\0' not in lib):
                raise ValueError(f'Invalid {target} architecture {arch}')
            if target == 'ios-simulator':
                check_ios_archive(lib, cpu, True)
            elif (struct.unpack_from('<II', lib) != (0xfeedfacf, cpu) or
                  b'@rpath/libWinglessRaster.dylib\0' not in lib):
                raise ValueError(f'Invalid macOS dylib for {arch}')
    elif target == 'ios-arm64':
        check_ios_archive(data, 0x100000c, False)
    else:
        cpu = 183 if target.endswith('arm64') else 62
        if data[:6] != b'\x7fELF\x02\x01' or struct.unpack_from('<HH', data, 16) != (3, cpu):
            raise ValueError(f'Unexpected ELF type or architecture: {target}')
        phoff, = struct.unpack_from('<Q', data, 32)
        stride, count = struct.unpack_from('<HH', data, 54)
        loads = 0
        for i in range(count):
            kind, _, offset, address, _, _, _, alignment = struct.unpack_from(
                '<IIQQQQQQ', data, phoff + i * stride)
            if kind == 1:
                loads += 1
                if alignment < 16384 or (address - offset) % 16384:
                    raise ValueError(f'Misaligned PT_LOAD for 16 KiB pages: {target}')
        if not loads:
            raise ValueError(f'No loadable segments: {target}')


def exercise(godot: str, work: Path, host: str, bench: bool):
    project = work / 'project'
    fast = project / 'fast'
    fast.mkdir(parents=True)
    for name in ('boot', 'integrity', 'mask', 'pressure', 'scale', 'seal'):
        shutil.copyfile(ROOT / 'game/fast' / (name + '.gd'), fast / (name + '.gd'))
    (project / 'project.godot').write_text(
        'config_version=5\n[autoload]\nWinglessBoot="*res://fast/boot.gd"\n', encoding='ascii')
    (project / '.godot').mkdir()
    env = dict(os.environ, XDG_CACHE_HOME=str(work / 'cache'), XDG_DATA_HOME=str(work / 'data'),
               XDG_CONFIG_HOME=str(work / 'config'), WINGLESS_CAPTURE_MANAGED='0')
    command = [godot, '--headless', '--path', str(project), '--script',
               str(ROOT / 'tools/test_native_ports.gd'), '--']
    for mode in ('fallback', 'native'):
        args = ['--fallback']
        if mode == 'native':
            target = host.replace('-', '.')
            lib = 'libWinglessRaster.dylib' if host == 'macos' else 'libWinglessRaster.so'
            shutil.copyfile(work / host, project / lib)
            (fast / 'raster.gdextension').write_text(
                '[configuration]\nentry_symbol="wingless_raster_init"\ncompatibility_minimum="4.7"\n'
                f'[libraries]\n{target}="res://{lib}"\n', encoding='ascii')
            (project / '.godot/extension_list.cfg').write_text('res://fast/raster.gdextension\n', encoding='ascii')
            args = ['--bench'] if bench else []
        result = subprocess.run(command + args, env=env, text=True, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, timeout=120)
        print(result.stdout, end='')
        if (result.returncode or f'WinglessRaster {mode} PASS' not in result.stdout or
                'ERROR:' in result.stdout):
            raise RuntimeError(f'Godot {mode} check failed')


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--zig', default=os.getenv('ZIG', 'zig'))
    cli.add_argument('--godot', default=os.getenv('GODOT', 'godot'))
    cli.add_argument('--all-targets', action='store_true', help='Also check cross-compiled binary formats')
    cli.add_argument('--bench', action='store_true')
    args = cli.parse_args()
    host = {'Darwin': 'macos', 'Linux': 'linux-' + platform.machine().replace('aarch64', 'arm64')}.get(platform.system())
    if host not in TARGETS:
        cli.error('Runtime tests require Linux x86_64/ARM64 or macOS')
    with tempfile.TemporaryDirectory(prefix='wingless-test-') as tmp:
        work = Path(tmp)
        for target in TARGETS if args.all_targets else (host,):
            build(target, work / target, args.zig)
            check_binary(target, work / target)
        exercise(args.godot, work, host, args.bench)


if __name__ == '__main__':
    main()
