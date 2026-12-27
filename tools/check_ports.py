"""Inspect a portable ZIP or APK. Verify packaged bytes, CPU slices, links and resources."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import plistlib
import re
import struct
import xml.etree.ElementTree as ET
import zipfile

import pack
import native_ports
import script_tokens
import verify_macos

MACH_CPUS = (0x01000007, 0x0100000C)
APPLE_EXTENSIONS = {'libWinglessRaster': b'wingless_raster_init',
                    'libWinglessAppleVideo': b'wingless_apple_video_init'}
IOS_SCHEME = 'Wingless.xcodeproj/xcshareddata/xcschemes/Wingless.xcscheme'


def require(value, msg):
    if not value:
        raise ValueError(msg)


def slices(fat):
    require(struct.unpack_from('>II', fat) == (0xcafebabe, 2), 'not a two-slice Mach universal')
    for index, expected in enumerate(MACH_CPUS):
        cpu, _, offset, size, alignment = struct.unpack_from('>IIIII', fat, 8 + 20 * index)
        require(cpu == expected and 12 <= alignment <= 20 and offset % (1 << alignment) == 0
                and size > 0 and offset + size <= len(fat), 'misaligned or missing Apple slice')
        yield cpu, memoryview(fat)[offset:offset+size]


def signed_mach(data, name, symbol=None):
    for cpu, blob in slices(data):
        magic, arch, _, _, count, length = struct.unpack_from('<6I', blob)
        require((magic, arch) == (0xfeedfacf, cpu) and 32 + length <= len(blob), 'Mach header ' + name)
        off, sig, loads = 32, False, set()
        for _ in range(count):
            cmd, size = struct.unpack_from('<II', blob, off)
            require(size >= 8 and off + size <= 32 + length, 'Mach command ' + name)
            if cmd == 0x1d:
                start, n = struct.unpack_from('<II', blob, off + 8)
                require(start + n <= len(blob) and blob[start:start+4] == b'\xfa\xde\x0c\xc0',
                        'invalid code signature container ' + name)
                sig = True
            if cmd == 0xc:  # LC_LOAD_DYLIB, per architecture
                where, = struct.unpack_from('<I', blob, off + 8)
                require(24 <= where < size, 'bad Mach library name offset ' + name)
                loads.add(bytes(blob[off+where:off+size]).split(b'\0', 1)[0].decode('utf-8'))
            off += size
        require(sig and off == 32 + length, 'missing ad-hoc signature ' + name)
        if symbol:
            require(symbol in bytes(blob), 'missing Apple symbol ' + name)
        if symbol == APPLE_EXTENSIONS['libWinglessAppleVideo']:
            for framework in ('AVFoundation', 'Foundation', 'CoreMedia', 'CoreVideo', 'CoreFoundation'):
                version = 'C' if framework == 'Foundation' else 'A'
                require(f'/System/Library/Frameworks/{framework}.framework/Versions/{version}/{framework}'
                        in loads, 'incorrect Apple video dependency ' + framework)
            require('/usr/lib/libobjc.A.dylib' in loads, 'missing Objective-C runtime')


def macos(z, pck, identifier):
    root = pck[:pck.index('Resources/')]
    info = plistlib.loads(z.read(root + 'Info.plist'))
    require(info['CFBundleIdentifier'] == identifier, 'wrong macOS bundle identifier')
    app = root + 'MacOS/' + info['CFBundleExecutable']
    require((z.getinfo(app).external_attr >> 16) & 0o111, 'macOS host is not executable')
    signed_mach(z.read(app), app)
    for base, symbol in APPLE_EXTENSIONS.items():
        name = root + 'Frameworks/' + base + '.dylib'
        signed_mach(z.read(name), name, symbol)
    resources = plistlib.loads(z.read(root + '_CodeSignature/CodeResources'))
    record = resources['files2'][pck.removeprefix(root)]
    require(record['hash2'] == hashlib.sha256(z.read(pck)).digest(), 'PCK code resource seal')
    verify_macos.verify(z, root)


def ios_target(pbx):
    """Read the actual app target, not one of the PBXBuildFile or product IDs."""
    targets = re.findall(r'(?ms)^\t\t([0-9A-F]{24}) /\* Wingless \*/ = \{\s+'
                         r'isa = PBXNativeTarget;(.*?)^\t\t\};', pbx)
    require(len(targets) == 1, 'expected a single Wingless iOS target')
    target, body = targets[0]
    product = re.search(r'productReference = ([0-9A-F]{24}) ', body)
    require('name = "Wingless";' in body and 'productType = "com.apple.product-type.application";' in body
            and product and re.search(r'(?m)^\s*' + product[1] + r' /\* Wingless\.app \*/ = '
                                      r'\{isa = PBXFileReference;[^\n]+path = "Wingless\.app";', pbx)
            and re.search(r'targets = \(\s*' + target + r' /\* Wingless \*/,', pbx),
            'iOS app target must be a project member with a Wingless.app product')
    return target


def check_ios_scheme(pbx, raw):
    target = ios_target(pbx)
    scheme = ET.fromstring(raw)
    paths = ('BuildAction/BuildActionEntries/BuildActionEntry', 'TestAction/MacroExpansion',
             'LaunchAction/BuildableProductRunnable', 'ProfileAction/BuildableProductRunnable')
    require(scheme.tag == 'Scheme' and len(scheme.findall('.//BuildableReference')) == len(paths),
            'unexpected shared Xcode scheme')
    for path in paths:
        ref = scheme.find(path + '/BuildableReference')
        require(ref is not None and ref.get('BlueprintIdentifier') == target
                and ref.get('BuildableIdentifier') == 'primary' and ref.get('BlueprintName') == 'Wingless'
                and ref.get('BuildableName') == 'Wingless.app'
                and ref.get('ReferencedContainer') == 'container:Wingless.xcodeproj',
                'invalid iOS scheme reference in ' + path)


def ios(z, pck, identifier):
    root = pck.removesuffix('Wingless.pck')
    assets = root + 'Wingless/Images.xcassets/'
    for name, side, color in [('AppIcon.appiconset/Icon-1024.png', 1024, 2),
                              ('SplashImage.imageset/splash@2x.png', 288, 6),
                              ('SplashImage.imageset/splash@3x.png', 432, 6)]:
        png = z.read(assets + name)
        require(png.startswith(b'\x89PNG\r\n\x1a\n') and
                struct.unpack_from('>IIBB', png, 16) == (side, side, 8, color), 'iOS icon ' + name)
    info = plistlib.loads(z.read(root + 'Wingless/Wingless-Info.plist'))
    require(info['LSSupportsOpeningDocumentsInPlace'] and info['UIFileSharingEnabled'], 'iOS Files access')
    options = plistlib.loads(z.read(root + 'Wingless/export_options.plist'))
    require(not options.get('teamID'), 'unexpected iOS team')
    pbx = z.read(root + 'Wingless.xcodeproj/project.pbxproj').decode()
    check_ios_scheme(pbx, z.read(root + IOS_SCHEME))
    require(identifier in pbx and 'WINGLESST0' not in pbx and 'DEVELOPMENT_TEAM = ;' not in pbx,
            'iOS identity')
    archs = re.findall(r'^\s*ARCHS\s*=\s*(.+?);', pbx, re.MULTILINE)
    require(len(archs) == 4 and set(archs) == {'"$(ARCHS_STANDARD)"'}, 'iOS architectures')
    require('CODE_SIGN_IDENTITY = "Apple Distribution"' not in pbx, 'forced distribution identity')
    phase = pbx.split('/* Begin PBXFrameworksBuildPhase section */')[1].split('/* End PBXFrameworksBuildPhase')[0]
    for name in ['Wingless', 'MoltenVK']:
        prefix = root + name + '.xcframework/'
        libs = plistlib.loads(z.read(prefix + 'Info.plist'))['AvailableLibraries']
        thin = name == 'Wingless' and any(e['LibraryIdentifier'] == 'ios-x86_64-simulator' for e in libs)
        sim = 'ios-x86_64-simulator' if thin else 'ios-arm64_x86_64-simulator'
        require({item['LibraryIdentifier'] for item in libs} == {'ios-arm64', sim} and len(libs) == 2,
                name + ' incomplete platform list')
        if name == 'Wingless':
            require(pbx.count('"ARCHS[sdk=iphonesimulator*]" = x86_64;') == (4 if thin else 0),
                    'incompatible iOS simulator build settings')
        for item in libs:
            path = prefix + item['LibraryIdentifier'] + '/' + item['LibraryPath']
            require(z.getinfo(path).file_size > 0, name + ' empty archive')
            simulator = item.get('SupportedPlatformVariant') == 'simulator'
            cpus = (['x86_64'] if thin else ['x86_64', 'arm64']) if simulator else ['arm64']
            require(set(item['SupportedArchitectures']) == set(cpus), name + ' CPU declaration')
            if name == 'Wingless':
                data = z.read(path)
                if not simulator or thin:
                    cpu = MACH_CPUS[0] if simulator else MACH_CPUS[1]
                    native_ports.check_ios_archive(data, cpu, simulator, expected_min=0xe0000)
                else:
                    for cpu, part in slices(data):
                        native_ports.check_ios_archive(bytes(part), cpu, True, expected_min=0xe0000)
                del data
    init = z.read(root + 'Wingless/dummy.cpp')
    for framework in ('AVFoundation', 'CoreMedia', 'CoreVideo', 'CoreFoundation', 'Foundation'):
        require('-framework ' + framework in pbx, 'missing Apple dependency ' + framework)
    for base, symbol in APPLE_EXTENSIONS.items():
        match = re.search(r'path = "([^"]*/' + base + r'\.xcframework)"', pbx)
        require(match, 'missing iOS framework ' + base)
        ref = re.search(r'(?m)^\s*([0-9A-F]{24}) = \{isa = PBXFileReference;[^\n]+path = "'
                        + re.escape(match[1]) + '"', pbx)
        require(ref, 'missing iOS reference ' + base)
        builds = re.findall(r'(?m)^\s*([0-9A-F]{24}) = \{isa = PBXBuildFile; fileRef = ' + ref[1] + ';', pbx)
        require(len(builds) == 1 and builds[0] in phase, 'static library must be linked only ' + base)
        prefix = root + match[1] + '/'
        meta = plistlib.loads(z.read(prefix + 'Info.plist'))['AvailableLibraries']
        require(len(meta) == 2 and symbol in init and '-Wl,-u,_' + symbol.decode() in pbx,
                'iOS registry ' + base)
        kinds = set()
        for entry in meta:
            binary = z.read(prefix + entry['LibraryIdentifier'] + '/' + entry['LibraryPath'])
            kind = entry.get('SupportedPlatformVariant', 'device')
            kinds.add(kind)
            require(entry['SupportedPlatform'] == 'ios', 'bad platform for ' + base)
            if kind == 'device':
                require(entry['SupportedArchitectures'] == ['arm64'] and binary.startswith(b'!<arch>\n')
                        and symbol in binary, 'iOS hardware slice ' + base)
            else:
                require(set(entry['SupportedArchitectures']) == {'arm64', 'x86_64'}, 'simulator arch')
                for _, part in slices(binary):
                    require(part[:8] == b'!<arch>\n' and symbol in bytes(part), 'simulator slice ' + base)
        require(kinds == {'device', 'simulator'}, 'iOS framework variants ' + base)


def elf(data, machine, name, android=False):
    require(len(data) >= 64 and data.startswith(b'\x7fELF\2\1') and struct.unpack_from('<H', data, 18)[0] == machine,
            'wrong ELF CPU ' + name)
    offset, = struct.unpack_from('<Q', data, 32)
    step, count = struct.unpack_from('<HH', data, 54)
    require(step == 56 and offset >= 64 and offset + count * step <= len(data), 'ELF segments ' + name)
    loads = 0
    for i in range(count):
        typ, _, file_offset, addr, _, size, memory, align = struct.unpack_from('<II6Q', data, offset + step * i)
        if typ != 1:
            continue
        require(file_offset + size <= len(data) and memory >= size, 'truncated ELF segment ' + name)
        loads += int(size > 0)
        if android:
            require(align >= 16384 and file_offset % 16384 == addr % 16384, 'not 16 KiB aligned ' + name)
    require(loads, 'no file-backed loadable ELF segments ' + name)


def library_set(names, prefix, tag, members):
    # Check the runtime dependencies too. A host-installed FFmpeg could
    # otherwise hide an incomplete Linux distribution during a smoke test.
    android = tag.startswith('android.')
    codec = 'libgdffmpeg.so'
    if tag == 'linux.x86_64' and b'linux.x86_64 = "res://libgdffmpeg.linux.template_release.x86_64.so"' in \
            members.get('addons/ffmpeg/ffmpeg.gdextension', b''):
        codec = 'libgdffmpeg.linux.template_release.x86_64.so'
    for descriptor, symbol, library in (
        ('fast/raster.gdextension', 'wingless_raster_init', 'libWinglessRaster.so'),
        ('addons/ffmpeg/ffmpeg.gdextension', 'ffmpeg_init', codec),
    ):
        lines = members.get(descriptor, b'').decode().splitlines()
        require(f'entry_symbol = "{symbol}"' in lines and f'{tag} = "res://{library}"' in lines,
                f'incorrect {tag} extension {descriptor}')
        require(prefix + library in names, 'missing ' + prefix + library)
    for base, major in [('avcodec', 60), ('avformat', 60), ('avutil', 58), ('swresample', 4), ('swscale', 7)]:
        lib = prefix + f'lib{base}.so' + ('' if android else f'.{major}')
        require(lib in names, 'missing ' + lib)
    if android:
        for name in ('libgodot_android.so', 'libc++_shared.so'):
            require(prefix + name in names, 'missing ' + prefix + name)


def android(z):
    libs = {name for name in z.namelist() if name.startswith('lib/') and name.endswith('.so')}
    require({n.split('/')[1] for n in libs} == {'arm64-v8a', 'x86_64'}, 'unexpected Android ABIs')
    members = {k.removeprefix('assets/'): z.read(k) for k in z.namelist() if k.startswith('assets/')}
    for abi, machine in [('arm64-v8a', 183), ('x86_64', 62)]:
        prefix = 'lib/' + abi + '/'
        library_set(libs, prefix, 'android.' + abi.removesuffix('-v8a'), members)
        for name in sorted(libs):
            if name.startswith(prefix):
                elf(z.read(name), machine, name, android=True)
    return members


def check(path, target, originals=None, identifier='org.wingless.remastered'):
    with zipfile.ZipFile(path) as z:
        require(max(Counter(z.namelist()).values()) == 1, 'duplicate archive member')
        require(not any(k.endswith(('.jks', '.keystore', '.pem', '.key')) for k in z.namelist()),
                'unexpected signing material')
        if target == 'android':
            members = android(z)
        else:
            pck, = [name for name in z.namelist() if name.endswith('.pck')]
            members = pack.read(z.read(pck))
            if target == 'macos':
                macos(z, pck, identifier)
            elif target == 'ios-arm64':
                ios(z, pck, identifier)
            else:
                prefix = pck.removesuffix('Wingless.pck')
                require(z.getinfo(prefix + 'Wingless').external_attr >> 16 & 0o111, 'Linux host mode')
                for name in z.namelist():
                    if name.startswith(prefix + 'lib') or name == prefix + 'Wingless':
                        elf(z.read(name), 62 if target == 'linux-x86_64' else 183, name)
                library_set(set(z.namelist()), prefix, target.replace('-', '.'), members)
        extensions = {k for k in members if k.endswith('.gdextension')}
        listed = {item.removeprefix('res://') for item in members['.godot/extension_list.cfg'].decode().splitlines()}
        require(len(extensions) == 2 and extensions == listed and 'fast/raster.gdextension' in listed,
                'invalid extension registry')
        require(all(b'windows.' not in members[k] and b'.dll' not in members[k] for k in listed),
                'Windows-only descriptor')
        token_count = script_tokens.validate(members)
        for name in ('project.binary', 'portable.gd', 'ports/start.gd', 'ports/touch.gd',
                     'ports/portable_data.json', 'ports/base_uids.bin', 'formal/title_startup.tscn.remap',
                     'formal/player.gdc' if token_count else 'formal/player.gd', 'fast/boot.gd'):
            require(members.get(name), 'missing ' + name)
        require(len([k for k in members if k.startswith('ports/receipts/')]) == 11, 'Prelude receipts')
        require(not any(k.endswith(('.wdb', '.wld')) or k.startswith('formal-saves/') for k in members),
                'unexpected game data or save')
        if originals:
            for name, data in originals.items():
                require(members.get(name) == data, 'repacked content changed ' + name)
        plan = json.loads(members['ports/portable_data.json'])
        print(f'PASS {target}: {len(members)} members, {len(plan["volumes"])} volumes, '
              f'{len(originals or {})} payload files compared, {token_count} compressed scripts, '
              f'platform structure OK')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target', choices=['linux-x86_64', 'linux-arm64', 'ios-arm64', 'macos', 'android'])
    parser.add_argument('path', type=Path)
    parser.add_argument('--identifier', default='org.wingless.remastered')
    args = parser.parse_args()
    check(args.path, args.target, identifier=args.identifier)
