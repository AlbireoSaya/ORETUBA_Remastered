"""Build WinglessRaster for Godot 4.7.2 on 64-bit non-Windows targets.

Zig 0.14.1 supplies the cross compiler, compiler runtime and SHA-256.
The Windows release stays reproducible via tools/native.py --verify.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile

NATIVE = Path(__file__).resolve().parents[1] / 'native'
PORT = NATIVE / 'portable'
TRIPLES = {
    'linux-x86_64': 'x86_64-linux-gnu',
    'linux-arm64': 'aarch64-linux-gnu',
    'android-arm64': 'aarch64-linux-android',
    'android-x86_64': 'x86_64-linux-android',
    'macos-arm64': 'aarch64-macos.11.0',
    'macos-x86_64': 'x86_64-macos.11.0',
    'ios-arm64': 'aarch64-ios.14.0',
    'ios-simulator-x86_64': 'x86_64-ios.15.0-simulator',
    'ios-simulator-arm64': 'aarch64-ios.15.0-simulator',
}
APPLE_CPUS = ((0x1000007, 3), (0x100000c, 0))  # x86_64, arm64


def prepare(work: Path, arm: bool):
    """Use the verified kernels without editing any Windows release inputs."""
    pins = json.loads((NATIVE / 'inputs.json').read_bytes())
    for path in [NATIVE / 'include/gdextension_interface.h', NATIVE / 'raster.c',
                 *NATIVE.glob('*.inc')]:
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != pins[path.name]:
            raise ValueError(f'Unexpected native source digest: {path}')
        (work / path.name).write_bytes(data)

    # Only the binding and two SSE2 kernels depend on the target. Keep the
    # argument validation, alpha math, coordinate mapping and buffer handling.
    c = (work / 'raster.c').read_text(encoding='utf-8')
    common = c[c.index('#define BYTE_ARRAY'):c.index('#define WIN32_LEAN_AND_MEAN')]
    (work / 'raster_common.inc').write_text(common, encoding='utf-8')
    if arm:
        wave = (work / 'wave.inc').read_text(encoding='utf-8')
        scale = (work / 'scale.inc').read_text(encoding='utf-8')
        (work / 'wave.inc').write_text(
            wave[:wave.index('#include <emmintrin.h>')] + '#include "wave_neon.h"\n' +
            wave[wave.index('static void wave_call'):], encoding='utf-8')
        (work / 'scale.inc').write_text(
            scale[scale.index('typedef struct'):scale.index('static inline __m128i x_pair')] +
            scale[scale.index('typedef struct {\n'):scale.index('static const uint8_t *sampler_line')] +
            '#include "scale_neon.h"\n' + scale[scale.index('static void scale_call'):], encoding='utf-8')


def bionic(target: str, work: Path) -> list[str]:
    """Request a real libc dependency for the Android loader's local namespace."""
    root = os.environ.get('ANDROID_NDK_ROOT') or os.environ.get('ANDROID_NDK_HOME')
    sdk = os.environ.get('ANDROID_HOME') or os.environ.get('ANDROID_SDK_ROOT')
    if not root and sdk:
        candidate = Path(sdk) / 'ndk/28.2.13676358'
        if candidate.is_dir():
            root = str(candidate)
    if not root:
        # Keep the stand-alone Zig build usable. Weak imports may remain
        # unresolved, in which case guarded features fall back at runtime.
        return []
    base = Path(root) / 'toolchains/llvm/prebuilt'
    stubs = list(base.glob('*/sysroot/usr/lib/' + TRIPLES[target] + '/24/libc.so'))
    if len(stubs) != 1:
        raise ValueError(f'Expected an Android API 24 libc import library for {target} under {base}')
    # Zig treats -lc specially. Use an alias for the link-time NDK stub.
    # Its SONAME stays libc.so. Only WinglessRaster is packaged.
    shutil.copyfile(stubs[0], work / 'libbionic.so')
    return ['-fno-each-lib-rpath', '-L', str(work), '-needed-lbionic']


def compile_one(zig: str, target: str, work: Path) -> Path:
    work.mkdir()
    arm = target.endswith('-arm64')
    prepare(work, arm)
    out = work / 'WinglessRaster'
    cmd = [zig, 'build-lib', '-target', TRIPLES[target], '-OReleaseFast', '-fstrip',
           '-fPIC', '-femit-bin=' + str(out), '--name', 'WinglessRaster']
    if not arm or target.startswith(('linux-', 'android-')):
        tuned = work / ('sha_arm.o' if arm else 'sha_ni.o')
        cpu = 'baseline+sha2' if arm else 'baseline+avx2+sha'
        subprocess.run([zig, 'build-obj', '-target', TRIPLES[target], '-OReleaseFast',
                        '-mcpu', cpu, '-fstrip', '-fPIC', '-femit-bin=' + str(tuned),
                        str(PORT / 'digest.zig')], cwd=work, check=True)
        cmd += [str(tuned)]
    if target.startswith('android-'):
        cmd += bionic(target, work)
    if target.startswith('macos-'):
        cmd += ['-dynamic', '-lc', '-install_name', '@rpath/libWinglessRaster.dylib',
                '-headerpad_max_install_names']
    elif target.startswith('ios-'):
        cmd += ['-static', '-fno-compiler-rt']
        if target == 'ios-simulator-arm64':
            # Match Clang's target features for the Apple Silicon simulator.
            cmd += ['-mcpu', 'apple_m1']
    else:
        # Hide compiler runtime symbols. Fail at link time if any symbols
        # remain unresolved. Android 15+ needs 16 KiB aligned PT_LOADs.
        exports = work / 'exports.map'
        exports.write_text('{ global: wingless_raster_init; local: *; };\n', encoding='ascii')
        cmd += ['-dynamic', '-fcompiler-rt', '-fsoname=libWinglessRaster.so',
                '--version-script', str(exports), '-z', 'defs', '-z', 'max-page-size=16384']
    cmd += [str(PORT / 'digest.zig'), '-I', str(work), '-I', str(PORT), '-cflags',
            '-std=c11', '-ffreestanding', '-fno-fast-math', '-ffp-contract=off',
            '-Wall', '-Wextra', '-Werror', '--', str(PORT / 'raster.c')]
    subprocess.run(cmd, cwd=work, check=True)
    return out


def check_ios_archive(lib: bytes, cpu: int, simulator: bool, *, expected_min=None):
    """Verify every object in a Darwin ar archive, including LC_BUILD_VERSION."""
    if not lib.startswith(b'!<arch>\n'):
        raise ValueError('Expected a static library')
    offset = 8
    objects = 0
    while offset < len(lib):
        header = lib[offset:offset + 60]
        if len(header) != 60 or header[58:] != b'`\n':
            raise ValueError('Invalid archive member header')
        size, name = int(header[48:58]), header[:16].strip()
        offset += 60
        obj = lib[offset:offset + size]
        offset += size + (size & 1)
        if len(obj) != size:
            raise ValueError('Truncated archive member')
        if name.startswith(b'#1/'):  # BSD extended file name
            n = int(name[3:])
            name, obj = obj[:n].rstrip(b'\0'), obj[n:]
        if name.startswith(b'__.SYMDEF'):
            continue
        magic, arch, _, kind, count, length = struct.unpack_from('<6I', obj)
        if (magic, arch, kind) != (0xfeedfacf, cpu, 1) or length + 32 > len(obj):
            raise ValueError(f'Unexpected iOS object type or CPU: {name!r}')
        pos = 32
        platform = version = None
        for _ in range(count):
            cmd, length_cmd = struct.unpack_from('<II', obj, pos)
            if length_cmd < 8 or pos + length_cmd > 32 + length:
                raise ValueError(f'Invalid Mach-O load command: {name!r}')
            if cmd == 0x32 and length_cmd >= 24:
                platform, version = struct.unpack_from('<II', obj, pos + 8)
            pos += length_cmd
        minimum = expected_min if expected_min is not None else (0xF0000 if simulator else None)
        if platform != (7 if simulator else 2) or (minimum is not None and version != minimum):
            raise ValueError(f'Unexpected iOS deployment target: {name!r}')
        objects += 1
    if not objects:
        raise ValueError('No iOS objects found')


def universal(slices: list[Path], *, simulator=False, expected_min=None) -> bytes:
    """Wrap unmodified x86_64 and arm64 slices in a 16 KiB-aligned fat header."""
    if len(slices) != 2:
        raise ValueError('Expected x86_64 and arm64 slices')
    data = bytearray(struct.pack('>II', 0xcafebabe, len(slices)))
    payload = bytearray()
    offset = 16384
    for path, (cpu, subtype) in zip(slices, APPLE_CPUS):
        lib = path.read_bytes()
        if simulator:
            check_ios_archive(lib, cpu, True, expected_min=expected_min)
        elif struct.unpack_from('<IIII', lib) != (0xfeedfacf, cpu, subtype, 6):
            raise ValueError(f'Expected a 64-bit dylib: {path}')
        data.extend(struct.pack('>IIIII', cpu, subtype, offset, len(lib), 14))
        payload.extend(lib)
        payload.extend(bytes(-len(lib) % 16384))
        offset = 16384 + len(payload)
    return bytes(data.ljust(16384, b'\0') + payload)


def universal_static(slices: list[Path]) -> bytes:
    return universal(slices, simulator=True)


def build(target: str, output: Path, zig: str):
    if os.path.dirname(zig):
        zig = str(Path(zig).resolve())
    if subprocess.check_output([zig, 'version'], text=True).strip() != '0.14.1':
        raise ValueError('Expected Zig 0.14.1')
    with tempfile.TemporaryDirectory(prefix='wingless-raster-') as tmp:
        root = Path(tmp)
        if target == 'macos':
            data = universal([compile_one(zig, t, root / t)
                              for t in ('macos-x86_64', 'macos-arm64')])
        elif target == 'ios-simulator':
            data = universal_static([compile_one(zig, t, root / t)
                                     for t in ('ios-simulator-x86_64', 'ios-simulator-arm64')])
        else:
            data = compile_one(zig, target, root / target).read_bytes()
            if target.startswith('ios-'):
                cpu = 0x100000c if target.endswith('-arm64') else 0x1000007
                check_ios_archive(data, cpu, target.startswith('ios-simulator-'))
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('xb') as fp:
        fp.write(data)
    print(output, hashlib.sha256(data).hexdigest())


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--zig', default=os.environ.get('ZIG', 'zig'))
    cli.add_argument('--target', choices=[*TRIPLES, 'macos', 'ios-simulator'], required=True)
    cli.add_argument('--output', type=Path, required=True)
    args = cli.parse_args()
    build(args.target, args.output, args.zig)


if __name__ == '__main__':
    main()
