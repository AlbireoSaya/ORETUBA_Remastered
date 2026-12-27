"""Make a single offline Android APK from an exported engine and a local beta1."""
import argparse
from collections import Counter
from compression import zstd
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

import android_apk as apk
import android_art
import android_catalogs
import android_input
import android_manifest
import android_sound
import android_video
import portable_data as data

PLAN = apk.PLAN[7:]
INSTALL = 'ports/data_install.gd'
GUIDE = 'flowchart/flow_guide_voice_source.gd'
PINS = 'fast/pins.gd'
SOURCES = (PINS, 'fast/art.idx', 'fast/paint.gd', 'fast/voices.idx', 'fast/sound.idx', 'fast/sound.gd',
           'fast/sound_identity.gd', GUIDE, *android_video.PATCHES)
QA = 'assets/ports/device_qa.gd'
SAMPLE_VIDEO = 'formal_data/设备测试.mp4'
SAMPLE_TEXT = 'formal_data/text/目录测试.txt'


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def log(message):
    print(message, file=sys.stderr, flush=True)


def verify_runtime(root):
    files, _ = data.inventory()
    visited = 0

    def progress(_stage, checked, done, total):
        nonlocal visited
        percent = int(done * 100 / total)
        # During a file the callback reports how many *earlier* files passed.
        # Reserve the final progress line for the callback after the last hash.
        if (visited + 10 <= percent < 100) or (checked == len(files) and visited < 100):
            log(f'校验 beta1 文件 {checked:,}/{len(files):,}   {percent}%')
            visited = percent

    count, errors = data.verify_runtime(data.make_plan(files), root, progress)
    if errors:
        counts = dict(Counter(errors.values()))
        first = ', '.join(list(errors)[:3])
        raise ValueError(f'beta1 已通过 {count-len(errors):,}/{count:,}，异常 {counts}。'
                         f'请检查 {first} 等文件。没有输出 APK。')
    return files


def load_engine(base, sample, sha256=None):
    if sha256 and digest(base) != sha256:
        raise ValueError('引擎模板校验失败')
    with zipfile.ZipFile(base) as z:
        names = set(z.namelist())
        if (len(z.infolist()) != len(names) or (QA in names) != sample
                or 'assets/ports/android_bundle.gd' not in names
                or ('assets/' + android_video.BRIDGE in names) == sample
                or any(n.startswith(apk.DATA) for n in names)):
            raise ValueError('引擎模板与所选模式不符，请区分正式版与自检版')
        # Reject a stale Godot export before encoding gigabytes of game data.
        # Re-exporting also keeps the pinned template identical to what we ship.
        if 'AndroidManifest.xml' not in names or not 0 < z.getinfo('AndroidManifest.xml').file_size <= data.MIB:
            raise ValueError('无效的 AndroidManifest.xml')
        manifest = z.read('AndroidManifest.xml')
        if android_manifest.single_task(manifest) != manifest:
            raise ValueError('此模板从桌面重新打开可能丢失游戏进度，请用新版 android_template.py 重新导出')
        expected = data.make_plan(data.inventory()[0])
        if z.read(apk.PLAN) != expected:
            raise ValueError('引擎与 beta1 清单不匹配')
        keys = (INSTALL,) if sample else (INSTALL, *SOURCES)
        entries = {}
        for name in keys:
            info = z.getinfo('assets/' + name)
            if not 0 < info.file_size < 16 * data.MIB:
                raise ValueError('Invalid engine entry ' + name)
            entries[name] = z.read(info)
        if not sample:
            android_video._patch(entries)
            android_sound._reader(entries['fast/sound.gd'])
            if len(set(re.findall(rb'"sha256"\s*:\s*"([a-f0-9]{64})"', entries[GUIDE]))) != 7:
                raise ValueError('Expected seven flowchart voice clips')
            # Reject unsupported engine snapshots before any expensive encoding.
            android_catalogs._read_engine(base)
        return entries


def checks(members, files):
    # One game path for both the source and its Android representation.
    raw = data.make_plan(files)
    expected = json.loads(raw)['checks']
    installer = members[INSTALL].decode()
    prefix = 'const BETA_CHECKS := '
    if installer.count(prefix) != 1:
        raise ValueError('Unexpected beta1 launcher')
    table = installer.split(prefix)[1].split('\n}', 1)[0] + '\n}'
    source = data.inventory()[0]
    if json.loads(table.replace(',\n}', '\n}')) != {k: source[k][0] for k in data.CORE}:
        raise ValueError('Unexpected engine size table')
    members[INSTALL] = installer.replace(table, json.dumps(expected, ensure_ascii=False, sort_keys=True), 1).encode()
    members[PLAN] = raw


def refresh_pins(members):
    prefix = b'extends RefCounted\nconst TABLES := '
    raw = members[PINS]
    if not raw.startswith(prefix):
        raise ValueError('Unrecognized fast/pins.gd')
    tables = json.loads(raw[len(prefix):])
    for key in ('art', 'voices'):
        packed = members['fast/' + key + '.idx']
        decoder = zstd.ZstdDecompressor()
        body = decoder.decompress(packed, max_length=8388608)
        if not decoder.eof or decoder.unused_data or len(body) >= 8388608:
            raise ValueError('Malformed compressed index ' + key)
        values = json.loads(body)
        if not isinstance(values, dict) or len(values) != tables[key][3]:
            raise ValueError('Index lost objects ' + key)
        tables[key] = [len(packed), hashlib.sha256(packed).hexdigest(), len(body), len(values)]
    members[PINS] = prefix + json.dumps(tables, separators=(',', ':')).encode() + b'\n'


def sample_files(root):
    """A small independent app. Deliberately no story, original media, or installer UI."""
    files = {}
    for index, name in enumerate((*data.CORE, SAMPLE_TEXT)):
        size = (data.MIB + 17, 900000, 850000)[index] if index < 3 else index + 1
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(bytes([index + 1]) * size)
        files[name] = [size, digest(path)]
    video = root / SAMPLE_VIDEO
    subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=size=160x96:rate=12',
                    '-t', '4', '-an', '-c:v', 'libx264', '-threads', '1', '-pix_fmt', 'yuv420p',
                    '-movflags', '+faststart', video], check=True)
    files[SAMPLE_VIDEO] = [video.stat().st_size, digest(video)]
    return files


def prepare(source, overlay, members, files, args):
    before = sum(v[0] for v in files.values())
    size = len(files)
    results = {}
    for key, converter, options in (
            ('art', android_art.convert, dict(quality=args.quality)),
            ('audio', android_sound.convert, dict(mono_kbps=args.mono_kbps, stereo_kbps=args.stereo_kbps,
                                                 workers=args.workers)),
            ('video', android_video.convert, dict(video_kbps=args.video_kbps,
                                                 max_height=args.video_height,
                                                 copy_audio=not args.compress_movie_audio))):
        log(f'正在处理 {key} …')
        results[key] = converter(source, overlay, members, files, **options)
        log(json.dumps(results[key], ensure_ascii=False))
    after = sum(v[0] for v in files.values())
    if len(files) != size or sum(v['saved'] for v in results.values()) != before - after:
        raise ValueError('Media inventory size mismatch')
    refresh_pins(members)
    return dict(media=results, original_bytes=before, saved=before-after)


def signer(*args):
    jar = os.environ.get('WINGLESS_APKSIGNER_JAR')
    command = ['java', '-jar', jar] if jar else ['apksigner']
    subprocess.run([*command, *args], check=True)


def sign(raw, output, args):
    options = []
    if args.debug_keystore:
        key = args.debug_keystore
        if not key.exists():
            key.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(['keytool', '-genkeypair', '-keystore', key, '-storepass', 'android',
                            '-alias', 'androiddebugkey', '-keypass', 'android', '-keyalg', 'RSA',
                            '-keysize', '3072', '-validity', '10000', '-dname', 'CN=Android Debug,O=Android,C=US'],
                           check=True)
            key.chmod(0o600)
        options = ['--ks-pass', 'pass:android', '--key-pass', 'pass:android', '--ks-key-alias', 'androiddebugkey']
    else:
        key = args.keystore
        if args.alias:
            options = ['--ks-key-alias', args.alias]
    # API 24+ reads v2. Avoid v1 entries and any .idsig sidecar.
    signer('sign', '--ks', key, *options, '--alignment-preserved', 'true', '--v1-signing-enabled', 'false',
           '--v2-signing-enabled', 'true', '--v3-signing-enabled', 'true', '--v4-signing-enabled', 'false',
           '--out', output, raw)
    signer('verify', '--verbose', output)


def publish(source, destination):
    # Usually a single same-volume link. Fall back to an exclusive copy for
    # exFAT and other filesystems without hard links.
    try:
        os.link(source, destination)
    except FileExistsError:
        raise
    except OSError:
        # Create exclusively before taking responsibility for cleanup. Close
        # can surface a delayed write error even after a successful flush.
        target = destination.open('xb')
        try:
            with target as out, source.open('rb') as f:
                shutil.copyfileobj(f, out, 4 * data.MIB)
                out.flush()
                os.fsync(out.fileno())
        except BaseException:
            destination.unlink(missing_ok=True)
            raise


def build(args):
    base = args.template.resolve(strict=True)
    dest = args.output.absolute()
    if os.path.lexists(dest) or dest.suffix.lower() != '.apk':
        raise ValueError('请选择不存在的 .apk 文件')
    members = load_engine(base, args.sample, args.template_sha256)
    source = None
    if args.runtime:
        source = android_input.select(args.runtime.resolve(strict=True))
        protected = source if source.is_dir() else source.parent
        if (dest.resolve().is_relative_to(protected)
                or (args.debug_keystore and args.debug_keystore.resolve().is_relative_to(protected))):
            raise ValueError('请把输出与测试密钥保存在 beta1 安装目录之外')
        if source.is_dir():
            files = verify_runtime(source)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent, prefix='.wingless-android-') as tmp:
        work = Path(tmp)
        overlay = work / 'converted'
        overlay.mkdir()
        if args.sample:
            source = work / 'fixtures'
            files = sample_files(source)
            report = dict(sample=True)
        else:
            if source.is_file():
                original = work / 'beta1'
                files = android_input.extract(source, original, log)
                source = original
            report = prepare(source, overlay, members, files, args)
            report['catalogs'] = android_catalogs.qualify(base, members, files)
        checks(members, files)
        raw = work / 'aligned.apk'
        log('正在写入单个 APK …')
        expected = apk.build(base, source, overlay, files, raw, args.budget, updates=members)
        if args.unsigned:
            final = raw
            report['signing'] = 'unsigned'
        else:
            final = work / 'signed.apk'
            sign(raw, final, args)
            report['signing'] = 'debug' if args.debug_keystore else 'keystore'
        report.update(apk.verify(final, args.budget, expected))
        report['template_sha256'] = digest(base)
        report['plan_sha256'] = hashlib.sha256(members[PLAN]).hexdigest()
        report['sha256'] = digest(final)
        publish(final, dest)
    return report


def parser():
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument('--runtime', type=Path, help='Full beta1 installation or Wingless-beta1.zip.001')
    mode.add_argument('--sample', action='store_true', help='Use a QA engine and synthetic test data')
    mode.add_argument('--audit', type=Path, help='Check all beta1 inputs only')
    mode.add_argument('--verify', type=Path, help='Verify a signed offline APK')
    cli.add_argument('--template', type=Path, help='Prebuilt .wba from android_template.py')
    cli.add_argument('--template-sha256', help='Expected SHA-256 of the selected engine')
    cli.add_argument('--expected-sha256', help='Require this trusted APK digest with --verify')
    cli.add_argument('--output', type=Path, help='New .apk file')
    cli.add_argument('--budget', type=int, default=apk.TARGET, help='Maximum bytes, up to 3800000000')
    cli.add_argument('--quality', type=int, default=91, help='Full-resolution WebP quality (default 91)')
    cli.add_argument('--mono-kbps', type=int, default=40)
    cli.add_argument('--stereo-kbps', type=int, default=0, help='0 keeps stereo streams byte-for-byte')
    cli.add_argument('--video-kbps', type=int, default=2500)
    cli.add_argument('--video-height', type=int, choices=(720, 1080), default=1080)
    cli.add_argument('--compress-movie-audio', action='store_true',
                     help='Re-encode movie soundtracks to AAC 128k instead of copying the source packets')
    cli.add_argument('--workers', type=int, choices=range(1, 5), default=2, help='Vorbis encoders')
    keys = cli.add_mutually_exclusive_group()
    keys.add_argument('--keystore', type=Path, help='Existing signing keystore. apksigner prompts for passwords.')
    keys.add_argument('--debug-keystore', type=Path, help='Create/reuse a debug key. Never distribute it.')
    keys.add_argument('--unsigned', action='store_true', help='Developer-only: sign and verify separately')
    cli.add_argument('--alias', help='Key alias for --keystore')
    return cli


def main():
    cli = parser()
    args = cli.parse_args()
    if not 0 < args.budget <= apk.TARGET:
        cli.error('budget must be 1 to 3800000000 bytes')
    if args.expected_sha256 is not None and not args.verify:
        cli.error('--expected-sha256 requires --verify')
    if args.verify:
        sha256 = digest(args.verify)
        if args.expected_sha256 is not None and sha256 != args.expected_sha256.lower():
            raise ValueError('APK 与指定的发行版 SHA-256 不符')
        signer('verify', '--verbose', args.verify)
        result = apk.verify(args.verify, args.budget)
        result['sha256'] = sha256
        with zipfile.ZipFile(args.verify) as archive:
            result['sample'] = QA in archive.namelist()
            result['plan_sha256'] = hashlib.sha256(archive.read(apk.PLAN)).hexdigest()
    elif args.audit:
        source = android_input.select(args.audit.resolve(strict=True))
        files = android_input.extract(source, progress=log) if source.is_file() else verify_runtime(source)
        result = dict(files=len(files), bytes=sum(v[0] for v in files.values()))
    else:
        if not args.template or not args.output or not (args.debug_keystore or args.keystore or args.unsigned):
            cli.error('please specify --template, --output and a signing option')
        if args.keystore and not args.keystore.is_file():
            cli.error('missing signing keystore')
        if args.alias and not args.keystore:
            cli.error('--alias requires --keystore')
        result = build(args)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, zipfile.BadZipFile, subprocess.CalledProcessError) as error:
        log(str(error))
        raise SystemExit(1)
