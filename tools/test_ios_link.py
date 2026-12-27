"""Preflight both iOS links with Zig 0.14.1 and LLVM ld64.lld, without an Apple SDK.

Pass a Wingless-iOS project directory or its ZIP. --also-rebuild additionally
links fresh copies of both extensions against the same exported Godot host.

The host-only link measures the Godot template's existing external imports.
The full link permits only those imports and the declared Apple API surface.
It checks static resolution and registration after dead stripping. It does
not validate system exports, Swift, Xcode, provisioning or runtime behavior.
All output images are temporary, unsigned and never executed.
"""
import argparse
import mmap
import os
from pathlib import Path
import plistlib
import re
import shutil
import struct
import subprocess
import tempfile
from zipfile import ZipFile

import check_ports
import native_ports
from apple_video import build as apple

EXTENSIONS = {'libWinglessRaster': 'wingless_raster_init',
              'libWinglessAppleVideo': 'wingless_apple_video_init'}
CALLBACKS = {'__Z23register_dynamic_symbolPcPv', '__Z41add_apple_embedded_platform_init_callbackPFvvE'}
CTOR = '__GLOBAL__sub_I_dummy.cpp'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unpack(source, work):
    if source.is_dir():
        return source
    # Only the scheme and link inputs are needed. Leave PCK and resource bytes in the ZIP.
    with ZipFile(source) as z:
        for name in z.namelist():
            if name == 'Wingless-iOS/' + check_ports.IOS_SCHEME or re.fullmatch(
                    r'Wingless-iOS/(?:Wingless/dummy\.cpp|Wingless\.xcodeproj/project\.pbxproj|'
                    r'(?:Wingless|MoltenVK|Native/libWingless(?:Raster|AppleVideo))\.xcframework/'
                    r'(?:Info\.plist|ios-[\w-]+/lib\w+\.a))', name):
                z.extract(name, work)
    return work / 'Wingless-iOS'


def library(project, framework, cpu, simulator):
    folder = project / (framework + '.xcframework')
    info = plistlib.loads((folder / 'Info.plist').read_bytes())
    matches = [item for item in info['AvailableLibraries'] if item['SupportedPlatform'] == 'ios'
               and (item.get('SupportedPlatformVariant') == 'simulator') == simulator
               and cpu in item['SupportedArchitectures']]
    require(len(matches) == 1, f'Expected one {cpu} slice for {framework}, simulator={simulator}')
    entry = matches[0]
    path = (folder / entry['LibraryIdentifier'] / entry['LibraryPath']).resolve()
    require(path.is_relative_to(folder.resolve()) and path.suffix == '.a', f'Invalid archive {path}')
    return path


def project_flags(project):
    pbx = (project / 'Wingless.xcodeproj/project.pbxproj').read_text(encoding='utf-8')
    versions = set(re.findall(r'IPHONEOS_DEPLOYMENT_TARGET = ([^;]+);', pbx))
    require(versions == {'15.0'}, 'Expected iOS 15.0 deployment')
    lines = re.findall(r'OTHER_LDFLAGS = "([^"]+)";', pbx)
    require(len(lines) == 2 and lines[0] == lines[1], 'Debug and Release linker flags differ')
    # Read the linker directives from the project. Limit the accepted flags
    # to this exporter's contract, without executing Xcode substitutions.
    flags = lines[0].replace('$(LD_CLASSIC_$(XCODE_VERSION_ACTUAL))', '').split()
    options = []
    for entry in EXTENSIONS.values():
        flags.remove('-Wl,-u,_' + entry)
        options.extend(['-u', '_' + entry])
    flags.remove('-lobjc')
    options.append('-lobjc')
    require(len(flags) % 2 == 0 and all(f == '-framework' for f in flags[::2])
            and set(flags[1::2]) == set(apple.IMPORTS) - {'objc'}, 'Unexpected framework flags')
    lines = pbx.replace('"', '').splitlines()

    def linked(path, phase):
        files = pbx.partition(f'/* Begin PBX{phase}BuildPhase section */')[2].partition('/* End')[0]
        refs = [line.split()[0] for line in lines
                if 'isa = PBXFileReference;' in line and f'path = {path};' in line]
        return len(refs) == 1 and any(line.split()[0] in files for line in lines
                                      if 'isa = PBXBuildFile;' in line and f'fileRef = {refs[0]}' in line)

    require(linked('dummy.cpp', 'Sources'), 'Missing Xcode registration source')
    for base in ('Wingless', 'MoltenVK', *('Native/' + name for name in EXTENSIONS)):
        require(linked(base + '.xcframework', 'Frameworks'), 'Missing Xcode link phase entry for ' + base)
    return options + flags


def imports(work):
    """Emit link descriptions only, using the API declarations from the video build."""
    targets = '[ arm64-ios, x86_64-ios-simulator ]'
    exports, installs = set(), set()
    for name, names in {**apple.IMPORTS, 'System': 'ceil floor round'}.items():
        symbols = ['_' + symbol for symbol in names.split()]
        if name in ('objc', 'System'):
            path = work / f'lib{name}.tbd'
            install = '/usr/lib/libobjc.A.dylib' if name == 'objc' else '/usr/lib/libSystem.B.dylib'
            if name == 'System':
                symbols.append('dyld_stub_binder')
        else:
            path = work / f'{name}.framework' / f'{name}.tbd'
            path.parent.mkdir()
            install = f'/System/Library/Frameworks/{name}.framework/{name}'
        installs.add(install)
        exports.update(symbols)
        path.write_text(f"""--- !tapi-tbd
tbd-version: 4
targets: {targets}
install-name: '{install}'
exports:
  - targets: {targets}
    symbols: [ {', '.join(repr(s) for s in symbols)} ]
...
""", encoding='ascii')
    return exports, installs


def inspect(image, simulator, installs=None):
    """Read the final executable, including local symbols retained by the linker."""
    magic, cpu, _, kind, count = struct.unpack_from('<5I', image)
    require((magic, cpu, kind) == (0xfeedfacf, 0x1000007 if simulator else 0x100000c, 2),
            'Wrong executable CPU or type')
    pos = 32
    platform = entry = base = table = None
    initializers, libraries = set(), set()
    for _ in range(count):
        cmd, length = struct.unpack_from('<II', image, pos)
        if cmd == 0x19:  # LC_SEGMENT_64
            segment, vmaddr, _, fileoff = struct.unpack_from('<16sQQQ', image, pos + 8)
            if segment.rstrip(b'\0') == b'__TEXT':
                base = vmaddr - fileoff
            sections, = struct.unpack_from('<I', image, pos + 64)
            for j in range(sections):
                name, _, size, offset = struct.unpack_from('<16s16xQQI', image, pos + 72 + j * 80)
                if name.rstrip(b'\0') == b'__mod_init_func':
                    initializers.update(struct.unpack_from(f'<{size // 8}Q', image, offset))
        elif cmd == 2:  # LC_SYMTAB
            table = struct.unpack_from('<4I', image, pos + 8)
        elif cmd == 0xc:  # LC_LOAD_DYLIB
            off, = struct.unpack_from('<I', image, pos + 8)
            libraries.add(image[pos + off:pos + length].split(b'\0')[0].decode('utf-8'))
        elif cmd == 0x32:  # LC_BUILD_VERSION
            platform = struct.unpack_from('<II', image, pos + 8)
        elif cmd == 0x80000028:  # LC_MAIN
            entry, = struct.unpack_from('<Q', image, pos + 8)
        pos += length
    require(platform == (7 if simulator else 2, 0xf0000) and table and base and entry,
            'Unexpected platform, deployment, symbol table or executable entry point')
    wanted = {'_main', CTOR, *CALLBACKS, '_wl_open', '_wl_close', '_wl_video', '_wl_audio',
              '__Z39godot_apple_embedded_plugins_initializev', '__Z41godot_apple_embedded_plugins_deinitializev'}
    for symbol in EXTENSIONS.values():
        callback = 'register_' + symbol
        wanted.update({'_' + symbol, f'__ZL{len(callback)}{callback}v'})
    definitions, undefined = {}, set()
    offset, count, strings, size = table
    for i in range(count):
        index, ntype, _, _, value = struct.unpack_from('<IBBHQ', image, offset + i * 16)
        if not index or ntype & 0xe0:
            continue
        start = strings + index
        name = image[start:image.find(b'\0', start, strings + size)].decode('utf-8')
        if ntype & 0xe == 0:
            undefined.add(name)
        elif ntype & 0xe == 0xe and name in wanted:
            definitions[name] = value
    require(definitions.get('_main') == base + entry, 'Missing Godot main')
    if installs is not None:
        require(not wanted - definitions.keys(), f'Missing linked symbols: {wanted - definitions.keys()}')
        require(definitions[CTOR] in initializers, 'Registration constructor was stripped')
        require(installs <= libraries, f'Missing dynamic imports: {installs - libraries}')
    return undefined


def check(work, project, zig, linker, simulator, rebuild):
    arch, platform = ('x86_64', 'ios-simulator') if simulator else ('arm64', 'ios')
    target = 'ios-simulator' if simulator else 'ios-arm64'
    triple = 'x86_64-ios.15.0-simulator' if simulator else 'aarch64-ios.15.0'
    dummy = project / 'Wingless/dummy.cpp'
    marker, plugins = dummy.read_text(encoding='utf-8').partition('// Godot Plugins')[1:]
    require(marker and 'wingless_' not in plugins, 'Cannot isolate the host plugin stubs')
    (work / 'host.cpp').write_text(plugins, encoding='utf-8')
    for src in (work / 'host.cpp', dummy):
        subprocess.run([zig, 'c++', '-target', triple, '-std=gnu++11', '-ffreestanding', '-fPIC',
                        '-g0', '-O2', '-c', src, '-o', src.stem + '.o'], cwd=work, check=True)
    host = [library(project, name, arch, simulator) for name in ('Wingless', 'MoltenVK')]
    flags = project_flags(project)
    exports, installs = imports(work)
    common = [*linker, '-arch', arch, '-platform_version', platform, '15.0', '15.0', '-Z',
              '-fatal_warnings', '-arch_errors_fatal', '-dead_strip', '-ignore_auto_link',
              '-no_adhoc_codesign', '-no_fixup_chains', '-e', '_main', '-o', 'probe']

    def link(args, expected=None):
        # Keep the linker's own diagnostic without dumping the host import list.
        result = subprocess.run(common + args, cwd=work)
        if result.returncode:
            raise RuntimeError(f'{platform} {arch} link failed ({result.returncode})')
        with (work / 'probe').open('rb') as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as image:
            return inspect(image, simulator, expected)

    # No Apple libraries are present on a Linux builder. Measure only what
    # the unmodified host already imports, then close the set for the real link.
    baseline = link(['-undefined', 'dynamic_lookup', 'host.o', *host])
    require(not any('wingless_' in name or name in CALLBACKS for name in baseline),
            'Unexpected registration imports in the host baseline')
    allow = [arg for name in sorted(baseline - exports) for arg in ('-U', name)]
    for fresh in (False, True) if rebuild else (False,):
        if fresh:
            libs = [work / (name + '.a') for name in EXTENSIONS]
            native_ports.build(target, libs[0], zig)
            apple.build(target, libs[1], zig)
        else:
            libs = [library(project, 'Native/' + name, arch, simulator) for name in EXTENSIONS]
        external = link(['-undefined', 'error', 'dummy.o', *host, *libs, '-F', '.', '-L', '.',
                         *flags, '-lSystem', *allow], installs)
        extra = external - baseline
        require(extra <= exports, f'Unexpected new imports: {extra - exports}')
        print(platform, arch, 'rebuilt' if fresh else 'packaged', 'PASS',
              len(baseline), 'host imports,', len(extra), 'additional declared imports')


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('project', type=Path)
    cli.add_argument('--zig', default=os.environ.get('ZIG', 'zig'))
    cli.add_argument('--lld', help='LLVM ld64.lld or universal ld.lld with the Darwin flavor')
    cli.add_argument('--also-rebuild', action='store_true')
    args = cli.parse_args()
    zig = shutil.which(args.zig)
    lld = shutil.which(args.lld) if args.lld else shutil.which('ld64.lld') or shutil.which('ld.lld')
    if not zig or not lld:
        cli.error('Provide --zig and --lld or put both tools on PATH')
    if subprocess.check_output([zig, 'version'], text=True).strip() != '0.14.1':
        cli.error('Expected Zig 0.14.1')
    driver = [os.path.abspath(lld), '-flavor', 'darwin']
    with tempfile.TemporaryDirectory(prefix='wingless-ios-link-') as tmp:
        folder = Path(tmp)
        project = unpack(args.project.resolve(), folder)
        check_ports.check_ios_scheme((project / 'Wingless.xcodeproj/project.pbxproj').read_text('utf-8'),
                                     (project / check_ports.IOS_SCHEME).read_bytes())
        print('Xcode shared scheme PASS: build, test, launch, profile')
        for sim in (False, True):
            with tempfile.TemporaryDirectory(dir=folder) as scratch:
                check(Path(scratch), project, os.path.abspath(zig), driver, sim, args.also_rebuild)
    print('Static preflight only. Apple SDK symbols, signing and execution remain untested.')
