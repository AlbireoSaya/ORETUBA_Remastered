"""Stage and export the beta1 player without modifying game/ or the media installation."""
import argparse
import hashlib
import json
import os
import plistlib
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile

import build
import native_ports
import pack
import portable_data
import check_ports
from apple_video import build as apple_build

BASE = Path(__file__).resolve().parent
ROOT = BASE.parent
FILES = BASE / 'ports'
FFMPEG_SHA = '4bfa0e6220e92a0a229ff77701195a89fbb22dc56b8766ae40467a1a31e5fe6f'
TARGETS = {'linux-x86_64': 'Linux', 'linux-arm64': 'Linux', 'macos': 'macOS',
           'android': 'Android', 'ios-arm64': 'iOS'}
EXPORTS = {'Linux': 'Wingless', 'macOS': 'Wingless.zip', 'Android': 'Wingless.apk', 'iOS': 'Wingless.xcodeproj'}
METADATA = ('.godot/extension_list.cfg', 'project.binary', 'fast/raster.gdextension',
            'addons/ffmpeg/ffmpeg.gdextension')
TEAM_TOKEN = 'WINGLESST0'


def project(target=None):
    # Keep the existing progress domain and viewport. The launcher mounts the
    # original autoloads once the user has selected a verified data directory.
    cfg = (ROOT / 'game/project.godot').read_text('utf-8')
    cfg = cfg.replace('res://formal/title_startup.tscn', 'res://portable.tscn')
    cfg = cfg.replace('我们没有翅膀 重制版 / 测试中', '我们没有翅膀 重制版')
    cfg = cfg[:cfg.index('[autoload]')] + '''config/version="1.0.0"
config/quit_on_go_back=false
config/icon="res://icon.svg"
boot_splash/show_image=false
boot_splash/bg_color=Color(0.937, 0.969, 0.98, 1)
run/max_fps=60

[editor_plugins]

enabled=PackedStringArray("res://addons/wingless_export/plugin.cfg")

[input_devices]

pointing/emulate_mouse_from_touch=true

''' + cfg[cfg.index('[display]'):]
    # The 4.7.2 Linux release templates retain Popup's parent signal
    # connections after an embedded dropdown closes. Use separate popup
    # windows on supported Linux displays. Godot still handles --single-window
    # and backends with no subwindow support.
    if target in ('linux-x86_64', 'linux-arm64'):
        cfg = cfg.replace('[display]', '[display]\nwindow/subwindows/embed_subwindows=false')
    return cfg.replace('[rendering]', '''window/stretch/aspect="keep"
window/handheld/orientation=4

[rendering]
; The title and player only draw 2D canvases.
limits/opengl/max_lights_per_object=2
limits/opengl/max_renderable_lights=8
limits/global_shader_variables/buffer_size=256
textures/vram_compression/import_etc2_astc=true''')


def preset(target, identifier):
    platform = TARGETS[target]
    options = {
        'Linux': {'binary_format/architecture': target.partition('-')[2], 'binary_format/embed_pck': False},
        'macOS': {'binary_format/architecture': 'universal', 'application/bundle_identifier': identifier,
                  'application/name': 'Wingless', 'codesign/codesign': 1, 'notarization/notarization': 0},
        'Android': {'gradle_build/use_gradle_build': False, 'package/unique_name': identifier,
                    'package/name': '我们没有翅膀 重制版', 'package/signed': False,
                    'architectures/armeabi-v7a': False, 'architectures/arm64-v8a': True,
                    'architectures/x86': False, 'architectures/x86_64': True,
                    'version/code': 1, 'version/name': '1.0.0-beta1', 'screen/immersive_mode': True,
                    'launcher_icons/adaptive_foreground_432x432': 'res://.stage/foreground.png',
                    'launcher_icons/adaptive_background_432x432': 'res://.stage/background.png',
                    'launcher_icons/adaptive_monochrome_432x432': 'res://.stage/mono.png',
                    'splash_screen/icon': 'res://.stage/launch.png',
                    'permissions/internet': False, 'permissions/read_external_storage': False,
                    'permissions/write_external_storage': False, 'permissions/manage_external_storage': False},
        'iOS': {'application/bundle_identifier': identifier, 'application/app_store_team_id': TEAM_TOKEN,
                'application/export_project_only': True, 'application/min_ios_version': '15.0',
                'storyboard/image_scale_mode': 1,
                'icons/icon_1024x1024': 'res://.stage/ios.png',
                'storyboard/custom_image@2x': 'res://.stage/launch2.png',
                'storyboard/custom_image@3x': 'res://.stage/launch3.png',
                'user_data/accessible_from_files_app': True, 'user_data/accessible_from_itunes_sharing': True},
    }[platform]
    header = f'''[preset.0]
name="Wingless"
platform="{platform}"
runnable=true
custom_features="wingless_portable"
export_filter="all_resources"
include_filter=""
exclude_filter="addons/wingless_export/*"
script_export_mode=0

[preset.0.options]
'''
    return header + ''.join(f'{name}={json.dumps(value, ensure_ascii=False)}\n' for name, value in options.items())


def extension(symbol, libraries):
    lines = ['[configuration]', f'entry_symbol = "{symbol}"', 'compatibility_minimum = "4.7"', '', '[libraries]']
    return ('\n'.join(lines + [f'{tag} = "res://{file}"' for tag, file in libraries.items()]) + '\n').encode()


def xcframework(lib, stem, compile_slice):
    """Assemble the two static slices just like the official Godot host."""
    folder = lib / (stem + '.xcframework')
    entries = []
    for kind, ident, cpus in [('ios-arm64', 'ios-arm64', ['arm64']),
                              ('ios-simulator', 'ios-arm64_x86_64-simulator', ['arm64', 'x86_64'])]:
        output = folder / ident / (stem + '.a')
        output.parent.mkdir(parents=True)
        compile_slice(kind, output)
        record = dict(LibraryIdentifier=ident, LibraryPath=output.name,
                      SupportedArchitectures=cpus, SupportedPlatform='ios')
        if kind == 'ios-simulator':
            record['SupportedPlatformVariant'] = 'simulator'
        entries.append(record)
    (folder / 'Info.plist').write_bytes(plistlib.dumps(dict(AvailableLibraries=entries,
        CFBundlePackageType='XFWK', XCFrameworkFormatVersion='1.0')))
    return folder.name


def add_raster(target, lib, members, plan, zig):
    if target == 'ios-arm64':
        symbol = 'wingless_raster_init'
        name = xcframework(lib, 'libWinglessRaster', lambda t, out: native_ports.build(t, out, zig))
        plan['libs'].append([name, ['ios'], ''])
        members['fast/raster.gdextension'] = extension(symbol, {'ios': name})
        plan['static'].append(symbol)
        return
    tags = {'android': ('android-arm64', 'android-x86_64')}.get(target, (target,))
    suffix = '.dylib' if target == 'macos' else '.so'
    libs = {}
    for kind in tags:
        platform, _, arch = kind.partition('-')
        path = Path(kind, 'libWinglessRaster' + suffix)
        native_ports.build(kind, lib / path, zig)
        tag = [platform] + ([arch] if arch else [])
        plan['libs'].append([path.as_posix(), tag, ''])
        libs['.'.join(tag)] = path.name
    members['fast/raster.gdextension'] = extension('wingless_raster_init', libs)


def built_video(target, options):
    return target in ('linux-arm64', 'android') or (
        target == 'linux-x86_64' and options.video_libs and (options.video_libs / target).is_dir())


def add_ffmpeg(target, lib, members, plan, options):
    if built_video(target, options):
        if not options.video_libs:
            raise ValueError('Provide the cross-compiled FFmpeg library directories via --video-libs')
        kinds = ['android-arm64', 'android-x86_64'] if target == 'android' else [target]
        tags = {}
        for kind in kinds:
            arch = kind.split('-')[1]
            platform = kind.split('-')[0]
            source = options.video_libs / kind
            notices = options.video_libs / 'licenses' / 'ffmpeg-ports'
            hashes = json.loads((notices / (kind + '.json')).read_bytes())
            suffixes = [''] * 5 if platform == 'android' else ['.60', '.60', '.58', '.4', '.7']
            libs = ['lib' + base + '.so' + ext for base, ext in zip(
                ['avcodec', 'avformat', 'avutil', 'swresample', 'swscale'], suffixes)]
            for name in ['libgdffmpeg.so', *libs]:
                if pack.sha((source / name).read_bytes()) != hashes[name]:
                    raise ValueError('Mismatched FFmpeg library ' + name)
                shutil.copyfile(source / name, lib / kind / name)
                plan['libs'].append([kind + '/' + name, [platform, arch], ''])
            tags[platform + '.' + arch] = 'libgdffmpeg.so'
        members['addons/ffmpeg/ffmpeg.gdextension'] = extension('ffmpeg_init', tags)
        for path in notices.iterdir():
            if path.is_file() and path.suffix not in ('.tgz', '.gd', '.py', '.c', '.patch'):
                members['licenses/ffmpeg-ports/' + path.name] = path.read_bytes()
        return
    if target != 'linux-x86_64':
        return
    archive = options.ffmpeg_zip
    if not archive or hashlib.sha256(archive.read_bytes()).hexdigest() != FFMPEG_SHA:
        raise ValueError('Provide the pinned EIRTeam.FFmpeg 84ea333 Linux archive via --ffmpeg-zip')
    name = 'libgdffmpeg.linux.template_release.x86_64.so'
    with ZipFile(archive) as source:
        for item in (name, 'libavcodec.so.60', 'libavformat.so.60', 'libavutil.so.58',
                     'libswresample.so.4', 'libswscale.so.7'):
            (lib / item).write_bytes(source.read('addons/ffmpeg/linux64/' + item))
            plan['libs'].append([item, ['linux', 'x86_64'], ''])
    members['addons/ffmpeg/ffmpeg.gdextension'] = extension('ffmpeg_init', {'linux.x86_64': name})


def add_apple_video(target, lib, members, plan, options):
    if target not in ('macos', 'ios-arm64'):
        return
    symbol = 'wingless_apple_video_init'
    def compile_slice(kind, path):
        apple_build.build(kind, path, options.zig, xcode=options.apple_sdk)
    if target == 'ios-arm64':
        name = xcframework(lib, 'libWinglessAppleVideo', compile_slice)
        plan['static'].append(symbol)
    else:
        name = 'libWinglessAppleVideo.dylib'
        compile_slice(target, lib / name)
    platform = target.partition('-')[0]
    plan['libs'].append([name, [platform], ''])
    members['ports/apple_video.gdextension'] = extension(symbol, {platform: name})


def stage(directory, options):
    target = options.target
    directory.mkdir(parents=True, exist_ok=False)
    plugin = directory / 'addons' / 'wingless_export'
    plugin.mkdir(parents=True)
    for name in ('plugin.gd', 'plugin.cfg'):
        shutil.copyfile(FILES / name, plugin / name)
    for name in ('portable.gd', 'portable.tscn', 'icon.svg'):
        shutil.copyfile(FILES / name, directory / name)
    (directory / 'project.godot').write_text(project(target), encoding='utf-8')
    (directory / 'export_presets.cfg').write_text(preset(target, options.identifier), encoding='utf-8')
    args = argparse.Namespace(modified=True, compile_check=False, godot=None, runtime=None, output=None)
    members = pack.read(build.assemble(args))
    if getattr(options, 'optimize_scripts', False):
        import script_tokens
        members = script_tokens.optimize(members, options.godot)
    for key in METADATA:
        del members[key]
    # Godot emits both caches for the launcher unconditionally. Restore the
    # original scene/resource bindings before loading the player scripts.
    members['ports/base_uids.bin'] = members.pop('.godot/uid_cache.bin')
    del members['.godot/global_script_class_cache.cfg']
    data, extras = portable_data.inventory(options.companions_manifest)
    members['ports/portable_data.json'] = portable_data.make_plan(data | extras)
    if extras:
        members['ports/portable_movies.json'] = json.dumps(extras, sort_keys=True).encode()
    # The original Prelude registry attests to eleven historical adapter
    # sources as well as the live scripts. Keep these inert receipts in the
    # app, so the content installer never has to accept loose scripts.
    for name, (length, digest) in build.manifest('install').items():
        if name.startswith('prelude-source/') and name.endswith('.gd'):
            receipt = (ROOT / 'external' / pack.check(name)).read_bytes()
            if len(receipt) != length or pack.sha(receipt) != digest:
                raise ValueError('Mismatched Prelude input ' + name)
            members['ports/receipts/' + name + '.bin'] = receipt
    files = directory / '.stage'
    lib = files / 'lib'
    lib.mkdir(parents=True)
    plan = {'libs': [], 'static': []}
    add_raster(target, lib, members, plan, options.zig)
    add_ffmpeg(target, lib, members, plan, options)
    add_apple_video(target, lib, members, plan, options)
    members['.godot/extension_list.cfg'] = ''.join(
        'res://' + key + '\n' for key in sorted(members) if key.endswith('.gdextension')).encode()
    # Include notices in the app as well as next to the distributable.
    for name in ('LICENSE', 'ASSETS_LICENSE.md', 'THIRD_PARTY_NOTICES.md'):
        members['licenses/' + name] = (ROOT / name).read_bytes()
    for path in (ROOT / 'licenses').rglob('*'):
        if path.is_file() and not path.name.endswith('.tar.gz'):
            members[path.relative_to(ROOT).as_posix()] = path.read_bytes()
    for name, content in members.items():
        path = files / 'data' / pack.check(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    plan['files'] = sorted(members)
    (files / 'export.json').write_text(json.dumps(plan, ensure_ascii=False), encoding='utf-8')
    return members


def run(*command):
    subprocess.run(command, check=True)


def export_godot(directory, target, destination, godot):
    cli = [godot, '--headless', '--audio-driver', 'Dummy', '--path', directory]
    if TARGETS[target] in ('iOS', 'Android'):
        run(*cli, '--script', FILES / 'icons.gd', '--', TARGETS[target])
    for label, extra in [('import', ['--import']), ('export', ['--export-release', 'Wingless', destination])]:
        result = subprocess.run([*cli, *extra], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        log = result.stdout.decode('utf-8', errors='replace')
        (directory.parent / (label + '.log')).write_text(log, encoding='utf-8')
        if result.returncode or 'ERROR:' in log or (label == 'export' and 'Wingless export ' not in log):
            print(log[-4000:])
            raise RuntimeError('failed ' + label + ' for ' + target)


def sign_debug(apk, keystore, destination):
    # Test signatures only. A publishing key never belongs in this build.
    keystore.parent.mkdir(parents=True, exist_ok=True)
    if not keystore.exists():
        run('keytool', '-genkeypair', '-keystore', keystore, '-storepass', 'android',
            '-alias', 'androiddebugkey', '-keypass', 'android', '-keyalg', 'RSA',
            '-keysize', '3072', '-validity', '10000', '-dname', 'CN=Android Debug,O=Android,C=US')
        keystore.chmod(0o600)
    aligned = apk.with_name('aligned.apk')
    run('zipalign', '-P', '16', '-f', '4', apk, aligned)
    run('apksigner', 'sign', '--ks', keystore, '--ks-pass', 'pass:android', '--key-pass', 'pass:android',
        '--ks-key-alias', 'androiddebugkey', '--v4-signing-enabled', 'false', '--out', destination, aligned)
    run('zipalign', '-c', '-P', '16', '4', destination)
    run('apksigner', 'verify', '--verbose', destination)


def zip_tree(folder, path):
    with ZipFile(path, 'x', compression=ZIP_DEFLATED, compresslevel=6) as archive:
        for file in sorted(folder.rglob('*')):
            if file.is_file() and not file.relative_to(folder).parts[0].startswith('libgodot_camera.visionos.'):
                archive.write(file, file.relative_to(folder.parent).as_posix())


def fix_simulator(folder, extra_arm64):
    # Official Godot 4.7.2 declares two simulator CPUs in Info.plist,
    # although its libgodot.a contains only x86_64 Mach-O objects.
    framework = folder / 'Wingless.xcframework'
    manifest = framework / 'Info.plist'
    info = plistlib.loads(manifest.read_bytes())
    entry, = (e for e in info['AvailableLibraries'] if e.get('SupportedPlatformVariant') == 'simulator')
    directory = framework / entry['LibraryIdentifier']
    library = directory / entry['LibraryPath']
    with library.open('rb') as stream:
        if stream.read(8) != b'!<arch>\n':
            if extra_arm64:
                raise ValueError('A universal simulator library is already present')
            return False
    if extra_arm64:
        # Check every object and LC_BUILD_VERSION before combining the two.
        library.write_bytes(native_ports.universal([library, extra_arm64], simulator=True, expected_min=0xe0000))
        return False
    native_ports.check_ios_archive(library.read_bytes(), 0x01000007, True, expected_min=0xe0000)
    entry['SupportedArchitectures'] = ['x86_64']
    entry['LibraryIdentifier'] = 'ios-x86_64-simulator'
    if directory.name != entry['LibraryIdentifier']:
        directory.rename(framework / entry['LibraryIdentifier'])
    manifest.write_bytes(plistlib.dumps(info))
    return True


def prepare_ios(folder, extra_arm64=None):
    """Correct Godot 4.7's device-only defaults for a simulator-capable Xcode project."""
    config = folder / 'Wingless.xcodeproj/project.pbxproj'
    text = config.read_text('utf-8').replace(TEAM_TOKEN, '""')
    # The official 4.7.2 shared scheme refers to a stale template target.
    # Keep its actions intact and bind each one to this project's app.
    scheme = folder / check_ports.IOS_SCHEME
    target = check_ports.ios_target(text)
    xml = re.sub(r'BlueprintIdentifier\s*=\s*"[0-9A-F]{24}"',
                 f'BlueprintIdentifier = "{target}"', scheme.read_text('utf-8'))
    check_ports.check_ios_scheme(text, xml)
    scheme.write_text(xml, encoding='utf-8')
    architectures = 'ARCHS = "$(ARCHS_STANDARD)";'
    if fix_simulator(folder, extra_arm64):
        architectures += '\n\t\t\t\t"ARCHS[sdk=iphonesimulator*]" = x86_64;'
    text = text.replace('ARCHS = "arm64";', architectures)
    text = re.sub(r'(?m)^\s*CODE_SIGN_IDENTITY = "Apple (?:Development|Distribution)";\n', '', text)
    # Godot treats all third-party XCFrameworks as dynamic. These two
    # contain static archives and must only appear in the link phase.
    native = folder / 'Native'
    native.mkdir()
    for base in check_ports.APPLE_EXTENSIONS:
        name = base + '.xcframework'
        source = folder / 'Wingless/dylibs/.stage/lib' / name
        path = source.relative_to(folder).as_posix()
        ref = re.search(r'(?m)^\s*([0-9A-F]{24}) = \{isa = PBXFileReference;[^\n]+path = "'
                        + re.escape(path) + '"', text)
        if not ref:
            raise ValueError('Missing Xcode file reference for ' + name)
        copy = re.search(r'(?m)^[ \t]*([0-9A-F]{24}) = \{isa = PBXBuildFile; fileRef = '
                         + ref[1] + r';[^\n]*CodeSignOnCopy[^\n]*\n', text)
        if copy:
            text = text[:copy.start()] + text[copy.end():]
            text = re.sub(r'(?m)^[ \t]*' + copy[1] + r',?[ \t]*\n', '', text)
        source.rename(native / name)
        text = text.replace('"' + path + '"', '"Native/' + name + '"')
    config.write_text(text, encoding='utf-8')
    # Ignore unused visionOS camera placeholders from the stock template.
    for stub in folder.glob('libgodot_camera.visionos.*.xcframework'):
        if stub.name not in text and all(p.name in ('Info.plist', 'empty') for p in stub.rglob('*') if p.is_file()):
            shutil.rmtree(stub)
    # The template ships only iOS archives but MoltenVK lists additional
    # Apple platforms. Do not leave references to missing slices in its plist.
    meta = folder / 'MoltenVK.xcframework/Info.plist'
    vk = plistlib.loads(meta.read_bytes())
    vk['AvailableLibraries'] = [e for e in vk['AvailableLibraries'] if e['SupportedPlatform'] == 'ios']
    meta.write_bytes(plistlib.dumps(vk))
    app = folder / 'Wingless/Wingless-Info.plist'
    info = plistlib.loads(app.read_bytes())
    for name in ('NSCameraUsageDescription', 'NSMicrophoneUsageDescription', 'NSPhotoLibraryUsageDescription'):
        if info.get(name) == '':
            del info[name]
    app.write_bytes(plistlib.dumps(info))
    options = folder / 'Wingless/export_options.plist'
    settings = plistlib.loads(options.read_bytes())
    settings.pop('teamID', None)
    settings.pop('provisioningProfiles', None)
    settings['signingStyle'] = 'automatic'
    options.write_bytes(plistlib.dumps(settings))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--target', choices=TARGETS, required=True)
    parser.add_argument('--godot', default='godot')
    parser.add_argument('--optimize-scripts', action='store_true',
                        help='Compress eligible scripts while retaining source validators')
    parser.add_argument('--zig', default=os.environ.get('ZIG', 'zig'))
    parser.add_argument('--identifier', default='org.wingless.remastered')
    parser.add_argument('--ffmpeg-zip', type=Path)
    parser.add_argument('--video-libs', type=Path)
    parser.add_argument('--companions-manifest', type=Path)
    parser.add_argument('--debug-keystore', type=Path)
    parser.add_argument('--apple-sdk', action='store_true', help='Compile the AVFoundation reader using Xcode')
    parser.add_argument('--ios-simulator-arm64', type=Path,
                        help='Matching Godot 4.7.2 ARM64 simulator libgodot.a, deployed to iOS 14')
    parser.add_argument('--output', required=True, type=Path, help='A new .zip or .apk')
    parser.add_argument('--work', type=Path, help='Keep generated project and logs in this new directory')
    args = parser.parse_args()
    if args.ios_simulator_arm64 and args.target != 'ios-arm64':
        parser.error('--ios-simulator-arm64 requires --target ios-arm64')
    if not re.fullmatch(r'[A-Za-z][A-Za-z0-9]*(?:\.[A-Za-z][A-Za-z0-9]*)+', args.identifier):
        parser.error('invalid bundle identifier')
    dest = args.output.resolve()
    if dest.exists() or dest.suffix != ('.apk' if args.target == 'android' else '.zip'):
        parser.error('expected a new file with the correct suffix')
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='wingless-export-') as tmp:
        work = args.work.resolve() if args.work else Path(tmp) / 'work'
        work.mkdir(parents=True)
        project_dir = work / 'project'
        originals = stage(project_dir, args)
        platform = TARGETS[args.target]
        folder = work / ('Wingless-iOS' if platform == 'iOS' else 'Wingless')
        folder.mkdir()
        path = folder / EXPORTS[platform]
        export_godot(project_dir, args.target, path, args.godot)
        checked = work / ('checked' + dest.suffix)
        if platform == 'Android':
            if args.debug_keystore:
                sign_debug(path, args.debug_keystore.resolve(), checked)
            else:
                checked = path
                print('Unsigned APK. Sign before installing.')
        elif platform == 'macOS':
            checked = path
        else:
            if platform == 'iOS':
                prepare_ios(folder, args.ios_simulator_arm64)
            if platform == 'Linux':
                path.chmod(0o755)
                shutil.copytree(ROOT / 'licenses', folder / 'licenses')
                for name in ('THIRD_PARTY_NOTICES.md', 'LICENSE', 'ASSETS_LICENSE.md'):
                    shutil.copyfile(ROOT / name, folder / name)
                if built_video(args.target, args):
                    shutil.copytree(args.video_libs / 'licenses' / 'ffmpeg-ports',
                                    folder / 'licenses' / 'ffmpeg-ports')
            zip_tree(folder, checked)
        check_ports.check(checked, args.target, originals, args.identifier)
        with checked.open('rb') as source, dest.open('xb') as output:
            shutil.copyfileobj(source, output, 1024 * 1024)
        with dest.open('rb') as output:
            print(dest, dest.stat().st_size, hashlib.file_digest(output, 'sha256').hexdigest())


if __name__ == '__main__':
    main()
