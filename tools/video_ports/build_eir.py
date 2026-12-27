"""Build the optional EIRTeam local MP4 decoder on Linux x86_64."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile

HERE = Path(__file__).resolve().parent
TARGETS = ('android-arm64', 'android-x86_64', 'linux-arm64', 'linux-x86_64')
# The extension, its exact godot-cpp submodule, and the same FFmpeg revision
# as the PC release. Verify archive bytes before running either generator.
SOURCES = {
    'EIRTeam.FFmpeg': ('EIRTeam', '84ea333cb6b836b3a8951a70830b836d18c893d1',
                       '6a43071c44c88a853a72d70e3f6ad546b0402080bda3f648726cee304070c849'),
    'godot-cpp': ('godotengine', '36847f6af0be548bae96429fa84d59f407b51582',
                  '7fe52a4813f277a812d2ae57987c826cfbf85a82240eec0a778d2611ac2c9db0'),
    'FFmpeg': ('FFmpeg', '5b11ee94299fe4e07d3921a3b8f29fff72e1daa1',
               '6278b13ea886aaa6f66b84de496d6378c2d30d291a0215adba6f3eb5e43e8405'),
}
LIBRARIES = {'avformat': 60, 'avcodec': 60, 'avutil': 58, 'swresample': 4, 'swscale': 7}
BINDINGS = """
file_access image_texture image mutex os rd_shader_file rd_shader_source rd_shader_spirv
rd_texture_format rd_texture_view rd_uniform ref_counted resource resource_format_loader
resource_loader semaphore texture texture2d texture2drd video_stream video_stream_playback
weak_ref object class_db_singleton rendering_device rendering_server
""".split()


def run(args, cwd, env=None):
    subprocess.run(args, cwd=cwd, env=env, check=True)


def sources(work, folder, fetch, licenses):
    for name, (owner, commit, digest) in SOURCES.items():
        archive = folder / (name + '.tgz')
        if not archive.exists() and fetch:
            folder.mkdir(parents=True, exist_ok=True)
            url = f'https://codeload.github.com/{owner}/{name}/tar.gz/{commit}'
            tmp = work / archive.name
            run(['curl', '-fsSL', '--proto', '=https', '--retry', '2', '--max-time', '180',
                 '--output', tmp, url], work)
            if sha256(tmp.read_bytes()).hexdigest() != digest:
                raise ValueError(f'Unexpected source archive for {name}')
            with archive.open('xb') as dst, tmp.open('rb') as src:
                shutil.copyfileobj(src, dst)
        raw = archive.read_bytes()
        if sha256(raw).hexdigest() != digest:
            raise ValueError(f'Unexpected SHA-256 for {archive}')
        copy = licenses / archive.name
        copy.write_bytes(raw)
        with tarfile.open(copy, 'r:gz') as tf:
            tf.extractall(work, filter='data')
        (work / f'{name}-{commit}').rename(work / name)

    # Apply only to the pinned, temporary EIR checkout. The source bundle
    # retains the unmodified archives and the exact local playback delta.
    run(['patch', '-p1', '--batch', '--fuzz=0', '-i', HERE / 'audio_tail.patch'],
        work / 'EIRTeam.FFmpeg')
    for path, title in (
        ('EIRTeam.FFmpeg/LICENSE', 'EIRTeam-MIT'),
        ('godot-cpp/LICENSE.md', 'godot-cpp-MIT'),
        ('FFmpeg/COPYING.LGPLv2.1', 'FFmpeg-LGPL-2.1'),
        ('FFmpeg/LICENSE.md', 'FFmpeg-license'),
    ):
        shutil.copyfile(work / path, licenses / (title + '.txt'))
    for filename in ('build_eir.py', 'README.md', 'test_video.gd', 'linux_arm64_fini.c', 'audio_tail.patch'):
        shutil.copyfile(HERE / filename, licenses / filename)


def generate_bindings(work):
    cpp = work / 'godot-cpp'
    plugin = work / 'EIRTeam.FFmpeg'
    sys.path[:0] = [str(cpp), str(plugin / 'gdextension_build')]
    from binding_generator import generate_bindings as generate
    from glsl_builders import build_raw_header

    # Keep the decoder independent of Node, Viewport and editor classes.
    # Only the generated wrapper set is reduced, never Godot's method hashes.
    api = json.loads((cpp / 'gdextension/extension_api.json').read_bytes())
    resource = next(c for c in api['classes'] if c['name'] == 'Resource')
    resource['methods'] = [m for m in resource['methods'] if m['name'] != 'get_local_scene']
    api_path = work / 'api.json'
    api_path.write_text(json.dumps(api), encoding='utf-8')
    generate(str(api_path), True, output_dir=str(cpp))
    build_raw_header(str(plugin / 'yuv_to_rgb.glsl'))


def compile_ffmpeg(work, build, arch, platform, zig, env, jobs):
    if platform == 'android':
        cc = arch + '-linux-android24-clang'
    else:
        cc = './cc'
        env['ZIG'] = zig
        # Keep temporary build paths out of the linker build-id input. Zig
        # emits DWARF by default even with FFmpeg's --disable-debug setting.
        (build / 'cc').write_text(f'#!/bin/sh\nexec "$ZIG" cc -g0 -target {arch}-linux-gnu.2.28 "$@"\n')
        (build / 'cc').chmod(0o755)
    args = [
        '--prefix=/usr', '--arch=' + arch, '--target-os=' + platform, '--enable-cross-compile',
        '--cc=' + cc, '--ar=llvm-ar', '--ranlib=llvm-ranlib', '--nm=llvm-nm', '--strip=llvm-strip',
        '--disable-everything', '--disable-autodetect', '--disable-network', '--disable-encoders',
        '--disable-muxers', '--disable-doc', '--disable-programs', '--disable-debug',
        '--disable-avdevice', '--disable-avfilter', '--disable-postproc', '--enable-shared',
        '--disable-static', '--enable-pic', '--enable-pthreads', '--disable-symver',
        '--enable-demuxer=mov', '--enable-parser=h264,hevc,mpeg4video,aac,mpegaudio',
        '--enable-decoder=h264,hevc,mpeg4,aac,mp3,mp3float,alac,pcm_s16le,pcm_s24le',
        '--extra-ldflags=-Wl,-z,max-page-size=16384', '--extra-ldflags=-Wl,--build-id=sha1',
    ]
    if arch == 'x86_64' and not shutil.which('nasm', path=env['PATH']):
        args.append('--disable-x86asm')
    run([work / 'FFmpeg/configure', *args], build, env)
    if platform == 'linux':
        # The glibc compatibility symbol exists, but Zig omits the obsolete header.
        config = build / 'config.h'
        config.write_text(config.read_text().replace('#define HAVE_SYSCTL 1', '#define HAVE_SYSCTL 0'))
    # ffbuild expands this recipe twice through GNU make's eval.
    with (build / 'ffbuild/config.mak').open('a') as f:
        f.write("LDFLAGS += -Wl,-rpath,'$$$$ORIGIN'\n")
    run(['make', '-j' + str(jobs)], build, env)
    run(['make', 'DESTDIR=' + str(build / 'install'), 'install-libs', 'install-headers'], build, env)


def compile_plugin(work, build, arch, platform, zig, env):
    cpp, eir = work / 'godot-cpp', work / 'EIRTeam.FFmpeg'
    ff = build / 'install/usr'
    if platform == 'android':
        compiler = [arch + '-linux-android24-clang++', '-DANDROID_ENABLED']
        link = ['-static-libstdc++']
    else:
        compiler = [zig, 'c++', '-target', arch + '-linux-gnu.2.28']
        link = []
    flags = ['-std=c++17', '-DUNIX_ENABLED', '-DGDEXTENSION', '-DNDEBUG', '-fvisibility=hidden',
             '-fvisibility-inlines-hidden', '-ffunction-sections', '-fdata-sections', '-fno-exceptions',
             '-fPIC', '-O2', '-ffile-prefix-map=' + str(work) + '=.']
    for path in [cpp / 'include', cpp / 'gen/include', cpp / 'gdextension', eir, ff / 'include']:
        flags += ['-I', str(path)]

    # Group the small binding files so the same headers are parsed only once.
    groups = {
        'core': [*cpp.glob('src/*.cpp'), *cpp.glob('src/core/*.cpp'), *cpp.glob('src/classes/*.cpp')],
        'variant': cpp.glob('src/variant/*.cpp'),
        'builtin': cpp.glob('gen/src/variant/*.cpp'),
        'classes': [cpp / 'gen/src/classes' / (key + '.cpp') for key in BINDINGS],
        'binding': [*eir.glob('*.cpp'), *eir.glob('gdextension_build/*.cpp')],
    }
    objects = []
    for name, files in groups.items():
        src = build / (name + '.cpp')
        obj = build / (name + '.o')
        src.write_text(''.join(f'#include "{f}"\n' for f in sorted(files)))
        run([*compiler, *flags, '-c', src, '-o', obj], build, env)
        objects.append(obj)
    if platform == 'linux':
        run([zig, 'cc', '-target', arch + '-linux-gnu.2.28', '-fPIC', '-fvisibility=hidden',
             '-O2', '-c', HERE / 'linux_arm64_fini.c', '-o', 'dso.o'], build, env)
        objects.append(build / 'dso.o')
    run([*compiler, *objects, *link, '-shared', '-s', '-Wl,-soname,libgdffmpeg.so', '-Wl,-z,defs',
         '-Wl,-z,max-page-size=16384', '-Wl,--gc-sections', '-Wl,-rpath,$ORIGIN', '-L' + str(ff / 'lib'),
         *['-l' + key for key in LIBRARIES], '-o', 'libgdffmpeg.so'], build, env)


def package(build, target, directory, licenses):
    platform, cpu = target.split('-')
    android = platform == 'android'
    directory.mkdir()
    libs = [build / 'libgdffmpeg.so']
    for key, major in LIBRARIES.items():
        filename = f'lib{key}.so' + ('' if android else f'.{major}')
        libs.append(build / 'install/usr/lib' / filename)
    machine = 183 if cpu == 'arm64' else 62
    checksums = {}
    for src in libs:
        data = src.read_bytes()
        if (data[:6] != b'\x7fELF\x02\x01' or int.from_bytes(data[18:20], 'little') != machine or
                data[16:18] != b'\x03\0'):
            raise ValueError(f'Unexpected ELF machine for {src}')
        dynamic = subprocess.check_output(['readelf', '-Wd', src], text=True)
        if f'[{src.name}]' not in dynamic or '[$ORIGIN]' not in dynamic:
            raise ValueError(f'Unexpected library name or search path for {src}')
        segments = subprocess.check_output(['readelf', '-Wl', src], text=True)
        loads = [line.split() for line in segments.splitlines() if line.strip().startswith('LOAD ')]
        if not loads or any(int(row[-1], 0) < 16384 for row in loads):
            raise ValueError(f'Expected 16 KiB ELF segment alignment for {src}')
        if src == libs[0]:
            if '(FINI_ARRAY)' not in dynamic:
                raise ValueError('Missing C++ module finalizer')
            syms = subprocess.check_output(['readelf', '-W', '--dyn-syms', src], text=True)
            if not any(line.endswith(' ffmpeg_init') and ' UND ' not in line for line in syms.splitlines()):
                raise ValueError('Missing ffmpeg_init export')
        (directory / src.name).write_bytes(data)
        checksums[src.name] = sha256(data).hexdigest()
    (licenses / (target + '.json')).write_text(json.dumps(checksums, indent=2) + '\n')
    print('Built', target, directory)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--target', action='append', choices=TARGETS, required=True)
    cli.add_argument('--output', type=Path, required=True, help='A new output folder')
    cli.add_argument('--sources', type=Path, default=HERE, help='Folder with the three verified .tgz files')
    cli.add_argument('--fetch', action='store_true', help='Fetch missing source archives from GitHub')
    cli.add_argument('--ndk', type=Path, default=os.getenv('ANDROID_NDK_ROOT'))
    cli.add_argument('--zig', default=os.getenv('ZIG', 'zig'))
    cli.add_argument('--jobs', type=int, default=2)
    args = cli.parse_args()
    if args.output.exists() or args.jobs < 1:
        cli.error('Select a new output folder and a positive job count')
    android = any(t.startswith('android-') for t in args.target)
    if android and not args.ndk:
        cli.error('Android targets need --ndk or ANDROID_NDK_ROOT')
    env = dict(os.environ, LC_ALL='C')
    if args.ndk:
        ndk = args.ndk.resolve()
        if '28.2.13676358' not in (ndk / 'source.properties').read_text():
            cli.error('Expected Android NDK r28c')
        env['PATH'] = str(ndk / 'toolchains/llvm/prebuilt/linux-x86_64/bin') + os.pathsep + env['PATH']
    zig = shutil.which(args.zig)
    linux = any(t.startswith('linux-') for t in args.target)
    if linux and (
            not zig or subprocess.check_output([zig, 'version'], text=True).strip() != '0.14.1'):
        cli.error('Linux cross-builds need Zig 0.14.1')
    for tool in ('readelf', 'llvm-ar', 'llvm-ranlib', 'llvm-nm', 'llvm-strip', 'make', 'patch'):
        if not shutil.which(tool, path=env['PATH']):
            cli.error(f'Missing {tool}. Install LLVM/binutils or pass --ndk')
    with tempfile.TemporaryDirectory(prefix='eir-build-') as tmp:
        work = Path(tmp)
        result = work / 'out'
        licenses = result / 'licenses/ffmpeg-ports'
        licenses.mkdir(parents=True)
        sources(work, args.sources, args.fetch, licenses)
        if android:
            for name in ('NOTICE', 'NOTICE.toolchain'):
                shutil.copyfile(ndk / name, licenses / ('NDK-' + name + '.txt'))
        if linux:
            info = json.loads(subprocess.check_output([zig, 'env']))
            shutil.copyfile(Path(info['zig_exe']).parent / 'LICENSE', licenses / 'Zig-MIT.txt')
            for component in ('libcxx', 'libcxxabi', 'libunwind'):
                shutil.copyfile(Path(info['lib_dir']) / component / 'LICENSE.TXT', licenses / (component + '.txt'))
        generate_bindings(work)
        for target in dict.fromkeys(args.target):
            platform, cpu = target.split('-')
            arch = 'aarch64' if cpu == 'arm64' else cpu
            build = work / target
            build.mkdir()
            compile_ffmpeg(work, build, arch, platform, zig, env, args.jobs)
            compile_plugin(work, build, arch, platform, zig, env)
            package(build, target, result / target, licenses)
        shutil.copytree(result, args.output)


if __name__ == '__main__':
    main()
