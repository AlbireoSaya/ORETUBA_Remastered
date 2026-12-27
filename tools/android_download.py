"""Build the optional one-install Android client using a signed offline APK.

Only this client requests INTERNET. The content list and all range digests are
fixed at export. No APK, plugin, script, or native library is loaded from the
download cache. A different release must be signed and installed normally.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import zipfile

import android_apk
import android_catalogs
import android_delivery as delivery
import android_manifest
import android_part_install
import android_portraits
import android_single
import android_template as template
import android_video
import check_ports
import ports

BASE = Path(__file__).resolve().parent
ENTRY = 'ports/android_bundle.gd'
FETCH = 'ports/android_fetch.gd'
PERMISSION = 'android.permission.INTERNET'


def identity(path, aapt, download=False):
    data = subprocess.check_output([aapt, 'dump', 'badging', path]).decode('utf-8')
    match = re.match(r"package: name='([^']+)' versionCode='(\d+)' versionName='([^']+)'", data)
    permissions = [line for line in data.splitlines() if line.startswith('uses-permission')]
    if (not match or match[1] not in (template.PREVIEW_ID, template.APP_ID)
            or "sdkVersion:'24'" not in data or "targetSdkVersion:'36'" not in data
            or 'application-debuggable' in data
            or permissions != ([f"uses-permission: name='{PERMISSION}'"] if download else [])):
        raise ValueError('Unexpected app identity, SDK or Android permissions')
    return match[1], int(match[2]), match[3]


def certificate(path):
    jar = os.environ.get('WINGLESS_APKSIGNER_JAR')
    cli = ['java', '-jar', jar] if jar else ['apksigner']
    data = subprocess.check_output([*cli, 'verify', '--print-certs', path]).decode()
    pins = re.findall(r'^Signer #\d+ certificate SHA-256 digest: ([a-f0-9]{64})$', data, re.M)
    if len(pins) != 1:
        raise ValueError('Expected a single verified publisher')
    return pins[0]


def local_movie(bridge):
    # Bind the same video pins to the one app-private content directory.
    text = template.replace(bridge.decode(), 'const ROOT := "res://wingless-data/formal_data"',
                            'static func _root() -> String:\n'
                            '\treturn OS.get_user_data_dir().path_join("content/formal_data")')
    text = template.replace(text, 'Paths.root() == ROOT', 'Paths.root() == _root()')
    return template.replace(text, 'ROOT.path_join(', '_root().path_join(').encode()


def adapt(staged, source, plan):
    # Export a fresh Android manifest with the official Godot exporter. Only
    # copy the specific qualified index and reader changes made by the media
    # packer. Refuse another script version, even with the same package name.
    allowed = set(android_catalogs.MUTABLE) | set(android_catalogs.READERS) | {
        'fast/paint.gd', android_single.GUIDE, android_single.INSTALL, android_single.PLAN,
        android_video.BRIDGE, *android_video.PATCHES}
    with zipfile.ZipFile(source) as z:
        if (z.getinfo(android_apk.PLAN).file_size > 4 * delivery.MIB
                or z.read('assets/' + ENTRY) != staged[ENTRY]):
            raise ValueError('Unexpected offline launcher')
        for name, data in staged.items():
            item = z.getinfo('assets/' + name)
            if item.file_size > 64 * delivery.MIB:
                raise ValueError('Unexpected engine asset size ' + name)
            original = z.read(item)
            if data != original:
                if name not in allowed:
                    raise ValueError('Build inputs differ from offline engine: ' + name)
                staged[name] = original
    staged[android_single.PLAN] = delivery.encode(plan)
    staged[android_single.INSTALL] = android_part_install.patch(
        staged[android_single.INSTALL], content_sha256=plan['content_sha256'])
    staged[android_video.BRIDGE] = local_movie(staged[android_video.BRIDGE])
    entry = (BASE / 'ports/android_first_run.gd').read_text('utf-8')
    cache_ids = [part['sha256'] for part in plan['parts']]
    entry = template.replace(entry, 'const COMMITTED_PARTS := []',
                             'const COMMITTED_PARTS := ' + json.dumps(cache_ids))
    start = 'func _startup() -> void:\n'
    staged[ENTRY] = template.replace(entry, start, start +
        f'\tpreload("res://{android_portraits.LIMIT}").start()\n').encode()
    staged[FETCH] = (BASE / FETCH).read_bytes()


def build_project(project, args, plan):
    members = template.stage(project, args)
    adapt(members, args.offline, plan)
    preset = project / 'export_presets.cfg'
    config = template.replace(preset.read_text('utf-8'), 'permissions/internet=false',
                              'permissions/internet=true')
    preset.write_text(config, encoding='utf-8')
    folder = project / '.stage'
    for name, raw in members.items():
        (folder / 'data' / name).write_bytes(raw)
    index = folder / 'export.json'
    manifest = json.loads(index.read_bytes())
    manifest['files'] = sorted(members)
    index.write_bytes(delivery.encode(manifest))
    return members


def verify(path, args, staged, expected, cert):
    if identity(path, args.aapt, True) != expected or certificate(path) != cert:
        raise ValueError('Publisher or version does not match the offline APK')
    subprocess.run(['zipalign', '-c', '-P', '16', '4', path], check=True)
    check_ports.check(path, 'android', staged, expected[0])
    with zipfile.ZipFile(path) as z, zipfile.ZipFile(args.offline) as source:
        if any(n.startswith(android_apk.DATA) for n in z.namelist()):
            raise ValueError('Unexpected game content in download app')
        offsets = android_apk.asset_positions(z)
        index = android_apk.sparse_index(z.read(android_apk.SPARSE), offsets)
        if not set(staged).issubset(index):
            raise ValueError('Missing staged assets in installed sparse index')
        for name, (size, checksum) in index.items():
            raw = z.read('assets/' + name)
            if len(raw) != size or hashlib.md5(raw, usedforsecurity=False).digest() != checksum:
                raise ValueError('Stale Android resource metadata ' + name)
        for name in android_apk.SEEK_TABLES:
            if (z.getinfo(name).compress_type != zipfile.ZIP_STORED
                    or offsets[name[7:]] % 4 or z.read(name) != source.read(name)):
                raise ValueError('Invalid random-access table ' + name)
        if android_manifest.single_task(z.read('AndroidManifest.xml')) != z.read('AndroidManifest.xml'):
            raise ValueError('Invalid launcher mode')
        for name in source.namelist():
            if name.startswith('lib/') or re.fullmatch(r'classes[0-9]*.dex', name):
                if z.read(name) != source.read(name):
                    raise ValueError('Runtime differs from the offline APK: ' + name)
        if z.testzip() is not None:
            raise ValueError('Corrupt APK')


def build(args):
    destination = args.output.absolute()
    if destination.suffix.lower() != '.apk' or os.path.lexists(destination):
        raise ValueError('Choose a new .apk file')
    destination.parent.mkdir(exist_ok=True, parents=True)
    if args.debug_keystore and not args.debug_keystore.is_file():
        raise ValueError('Use the same existing keystore as the signed offline APK')
    expected = identity(args.offline, args.aapt)
    args.identifier, args.version_code, args.version_name = expected
    cert = certificate(args.offline)
    plan, report = delivery.make_delivery(args.offline, args.expected_sha256, args.tag)
    with tempfile.TemporaryDirectory(dir=destination.parent, prefix='.android-download-') as tmp:
        work = Path(tmp)
        project = work / 'project'
        staged = build_project(project, args, plan)
        original = work / 'export' / 'Wingless.apk'
        original.parent.mkdir()
        ports.export_godot(project, 'android', original, args.godot)
        raw, signed = work / 'base.apk', work / 'signed.apk'
        template.prepare_engine(original, raw, direct_reads=True)
        android_single.sign(raw, signed, args)
        verify(signed, args, staged, expected, cert)
        android_single.publish(signed, destination)
    return dict(package=args.identifier, version_code=args.version_code, version_name=args.version_name,
                bytes=destination.stat().st_size, sha256=android_single.digest(destination),
                parts=len(plan['parts']), data_download=report['data_download'], certificate=cert,
                data_files=report['data_files'], plan_sha256=report['plan_sha256'])


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--offline', required=True, type=Path)
    cli.add_argument('--expected-sha256', required=True)
    cli.add_argument('--tag', required=True)
    cli.add_argument('--output', required=True, type=Path)
    keys = cli.add_mutually_exclusive_group(required=True)
    keys.add_argument('--keystore', type=Path)
    keys.add_argument('--debug-keystore', type=Path, help='Reuse a local test key for preview builds only')
    cli.add_argument('--alias')
    cli.add_argument('--aapt', default='aapt')
    cli.add_argument('--zig', default=os.getenv('ZIG', 'zig'))
    cli.add_argument('--godot', default='godot')
    cli.add_argument('--video-libs', type=Path, required=True)
    cli.add_argument('--ffmpeg-zip', type=Path)
    cli.set_defaults(target='android', companions_manifest=None, optimize_scripts=False, qa=False)
    print(json.dumps(build(cli.parse_args()), indent=2))


if __name__ == '__main__':
    main()
