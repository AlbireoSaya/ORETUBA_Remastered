"""Export a media-free Android engine. Ship its .wba only with the PC builder."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import zipfile

import android_apk
import android_manifest
import android_portraits
import android_video
import check_ports
import portable_data as data
import ports
import script_tokens

BASE = Path(__file__).resolve().parent
APP_ID = 'org.wingless.remastered.offline'
PREVIEW_ID = APP_ID + '.preview'
QA_ID = 'org.wingless.testing.offline'
QA_NAME = 'Wingless QA'
GUIDE = 'flowchart/flow_guide_voice_source.gd'
# In the offline app these are raw data objects, not imported Godot resources.
# Patch the staging copy only and fail on any unexpected source change.
LOCAL = 'not path.begins_with("res://wingless-data/")'
PATCHES = {
    # OpeningBackgrounds.start() can't adopt the file-system preload for a
    # packaged data root. Skip just its worker, keeping the later reservation.
    'fast/title_buffer.gd': (
        '\t_worker=Thread.new()',
        '\tif _root.begins_with("res://wingless-data/"):return\n\t_worker=Thread.new()'),
    'ports/movie_stream.gd': (
        'if path.begins_with("res://") else path',
        'if path.begins_with("res://") and ' + LOCAL + ' else path'),
    'formal/presentation_catalog.gd': (
        'if local.begins_with("res://"):\n\t\treturn ResourceLoader.load(local)',
        'if local.begins_with("res://") and not local.begins_with("res://wingless-data/"):\n'
        '\t\treturn ResourceLoader.load(local)'),
    **{name: ('if path.begins_with("res://") and ResourceLoader.exists(path):',
              'if path.begins_with("res://") and ' + LOCAL + ' and ResourceLoader.exists(path):')
       for name in ('formal/np_r10_media_access.gd', 'formal/unified_picture_store.gd')},
}
# Godot 4.7.2 FileAccessAndroid::_get_size() reads the current AAsset handle.
# A miss in the sparse directory would call it on an unopened FileAccess.
# Probe optional assets first, including external files that can be packed
# as .wfc, .zst or bank entries instead of existing under their nominal URI.
OPTIONAL_SIZES = {
    'fast/archive.gd': ('path', 'path+".wfc"'),
    'fast/sound.gd': ('path',),
    'fast/stage_program.gd': ('path',),
    'fast/treatments.gd': ('path',),
    'fast/sound_checks.gd': ('record.path+".zst"',),
    'formal/prelude_audio_admitted_catalog.gd': ('path',),
}


def replace(text, old, new):
    if text.count(old) != 1:
        raise ValueError('Unexpected template contents: ' + old)
    return text.replace(old, new, 1)


def guard_sizes(members):
    for name, arguments in OPTIONAL_SIZES.items():
        text = members[name].decode()
        for path in arguments:
            call = f'FileAccess.get_size({path})'
            text = replace(text, call, f'({call} if FileAccess.file_exists({path}) else -1)')
        members[name] = text.encode()


def qa_script():
    text = (BASE / 'test_device_kit.gd').read_text(encoding='utf-8')
    # Share the save, touch, pixel and decoder checks with the other platforms.
    begin = text.index('\tvar volumes := ""')
    end = text.index('\n\nfunc _launch()', begin)
    text = text[:begin] + '\tsuper._startup()\n' + text[end:]
    for old, new in (
        ('extends "res://ports/start.gd"', 'extends "res://ports/android_bundle.gd"'),
        ('if not Install.installed(_content) or not Install.is_ready(_content):',
         'if _content != BUNDLED_ROOT or not Install.existing_beta(_content) \\\n'
         '\t\t\tor DirAccess.dir_exists_absolute("user://content") \\\n'
         '\t\t\tor not DirAccess.dir_exists_absolute(Paths.text_root()):'),
        ('if FileAccess.get_sha256(_content.path_join(row[0])) != row[2]:',
         'var path := _content.path_join(row[0])\n'
         '\t\t\tif FileAccess.get_size(path) != int(row[1]) or FileAccess.get_sha256(path) != row[2]:\n'
         '\t\t\t\treturn false\n'
         '\t\t\tvar f := FileAccess.open(path, FileAccess.READ)\n'
         '\t\t\tif f == null:\n\t\t\t\treturn false\n'
         '\t\t\tf.seek(int(row[1]) - 1)\n'
         '\t\t\tvar tail := f.get_buffer(1)\n'
         '\t\t\tf.seek(0)\n'
         '\t\t\tif tail.size() != 1 or f.get_buffer(int(row[1])).slice(-1) != tail:'),
        ('return count == 17', 'return count == 18'),
        ('Wingless QA   /   设备自检', 'Wingless QA   /   单 APK 自检'),
        ('导入校验', '内置数据'),
        ('3 份分卷，17 个测试文件', '18 个内置测试文件，无需导入'),
    ):
        text = replace(text, old, new)
    return text.encode()


def versioned(config, code, name):
    if not 1 <= code <= 2_100_000_000 or not re.fullmatch(r'[0-9][A-Za-z0-9.+_-]{0,63}', name):
        raise ValueError('Invalid Android version code or name')
    config = replace(config, '\nversion/code=1\n', f'\nversion/code={code}\n')
    return replace(config, '\nversion/name="1.0.0-beta1"\n', f'\nversion/name="{name}"\n')


def check_manifest(base, args):
    info = subprocess.check_output([args.aapt, 'dump', 'badging', base]).decode('utf-8')
    expected = (f"package: name='{args.identifier}' versionCode='{args.version_code}' "
                f"versionName='{args.version_name}'")
    if (not info.startswith(expected) or "sdkVersion:'24'" not in info
            or "targetSdkVersion:'36'" not in info or 'uses-permission' in info
            or 'application-debuggable' in info):
        raise ValueError('Android package, version, SDK or permissions differ from the offline profile')


def prepare_engine(export, destination, *, direct_reads=False):
    """Repack the unsigned, media-free engine before checking or distributing it."""
    manifest = 'AndroidManifest.xml'
    with zipfile.ZipFile(export) as source:
        names = source.namelist()
        if (len(set(names)) != len(names) or manifest not in names
                or any(n.upper().startswith('META-INF/') and n.upper().endswith(('.SF', '.RSA', '.DSA', '.EC'))
                       for n in names)):
            raise ValueError('Expected a fresh unsigned Android export')
        patched = android_manifest.single_task(source.read(manifest))
        sparse = android_apk.SPARSE
        index = android_apk.sparse_index(source.read(sparse)) if direct_reads else None
        # Changing a deflated member can shift every later ZIP offset. Reuse
        # the offline packer's alignment rules, including 16 KiB native libs.
        with android_apk.zip32(destination) as output:
            for info in source.infolist():
                name = info.filename
                if index is not None and name == sparse:
                    continue
                # The small client is already the final engine. It does not
                # go through android_apk.build(), which normally stores these
                # random-access tables without a second layer of compression.
                method = zipfile.ZIP_STORED if direct_reads and name in android_apk.SEEK_TABLES else info.compress_type
                with android_apk.open_entry(output, name, info.file_size, method) as out:
                    if name == manifest:
                        out.write(patched)
                    else:
                        with source.open(info) as entry:
                            shutil.copyfileobj(entry, out, data.MIB)
            if index is not None:
                # Zero offsets from the stock template cannot service static
                # size lookups in this version of the Android resource pack.
                raw = android_apk.encode_index(index, android_apk.asset_positions(output))
                with android_apk.open_entry(output, sparse, len(raw)) as out:
                    out.write(raw)


def stage(project, args):
    members = ports.stage(project, args)
    guard_sizes(members)
    for name, (old, new) in PATCHES.items():
        members[name] = replace(members[name].decode(), old, new).encode()
    members['ports/android_bundle.gd'] = (BASE / 'ports/android_bundle.gd').read_bytes()
    entry = 'res://ports/android_bundle.gd'
    preset = project / 'export_presets.cfg'
    config = versioned(preset.read_text(encoding='utf-8'), args.version_code, args.version_name)
    features = 'wingless_portable,wingless_apk'
    if args.qa:
        features += ',wingless_device_qa'
        entry = 'res://ports/device_qa.gd'
        members['ports/device_qa.gd'] = qa_script()
        settings = project / 'project.godot'
        title = '我们没有翅膀 重制版'
        config = replace(config, f'package/name="{title}"', f'package/name="{QA_NAME}"')
        text = replace(settings.read_text(encoding='utf-8'), f'config/name="{title}"',
                       f'config/name="{QA_NAME}"')
        text = replace(text, 'config/custom_user_dir_name="Wingless/Candidate-20261212-RC02"',
                       'config/custom_user_dir_name="Wingless/DeviceQA"')
        settings.write_text(text, encoding='utf-8')
    else:
        android_portraits.apply(members)
        # A real installation will fill the physical movie checksums at pack time.
        android_video._patch(members)
        members[android_video.BRIDGE] = android_video.TEMPLATE.read_bytes()
    config = replace(config, 'custom_features="wingless_portable"', f'custom_features="{features}"')
    preset.write_text(config, encoding='utf-8')
    launch = project / 'portable.gd'
    launch.write_text(replace(launch.read_text('utf-8'), 'res://ports/start.gd', entry), encoding='utf-8')

    # The PC packer only needs these few scripts in source form. No Godot, Zig
    # or Android project is needed when rebuilding with another media quality.
    ready = script_tokens.optimize(members, args.godot)
    for name in (GUIDE, *android_video.PATCHES):
        if name not in ready:
            del ready[name + '.remap'], ready[name + 'c']
            ready[name] = members[name]
    script_tokens.validate(ready)
    stage_dir = project / '.stage'
    for name, content in ready.items():
        target = stage_dir / 'data' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
    index = stage_dir / 'export.json'
    manifest = json.loads(index.read_bytes())
    manifest['files'] = sorted(ready)
    index.write_text(json.dumps(manifest, ensure_ascii=False), encoding='utf-8')
    return ready


def export(args):
    dest = args.output.absolute()
    if os.path.lexists(dest) or dest.suffix != '.wba':
        raise ValueError('Choose a new .wba file')
    dest.parent.mkdir(parents=True, exist_ok=True)
    args.identifier = QA_ID if args.qa else PREVIEW_ID if args.preview else APP_ID
    with tempfile.TemporaryDirectory(dir=dest.parent, prefix='.android-engine-') as tmp:
        work = Path(tmp)
        project = work / 'project'
        members = stage(project, args)
        export = work / 'Wingless'
        export.mkdir()
        original = export / 'Wingless.apk'
        ports.export_godot(project, 'android', original, args.godot)
        base = work / 'Wingless.apk'
        prepare_engine(original, base)
        check_ports.check(base, 'android', members, args.identifier)
        check_manifest(base, args)
        if os.path.lexists(dest):
            raise FileExistsError(dest)
        os.link(base, dest)
    print('PASS engine', args.identifier, dest)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--output', type=Path, required=True)
    variants = cli.add_mutually_exclusive_group()
    variants.add_argument('--qa', action='store_true', help='Separate diagnostic app without game launch')
    variants.add_argument('--preview', action='store_true', help='Keep test installs separate from release installs')
    cli.add_argument('--version-code', type=int, default=1, help='Increase for each update on the same channel')
    cli.add_argument('--version-name', default='1.0.0-beta1')
    cli.add_argument('--aapt', default='aapt', help='Check the exported manifest with Android Build Tools')
    cli.add_argument('--zig', default=os.getenv('ZIG', 'zig'))
    cli.add_argument('--godot', default='godot')
    cli.add_argument('--video-libs', type=Path, required=True)
    cli.add_argument('--ffmpeg-zip', type=Path)
    cli.set_defaults(target='android', companions_manifest=None, optimize_scripts=False)
    export(cli.parse_args())


if __name__ == '__main__':
    main()
