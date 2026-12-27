"""Build a separate QA app and three small WLDs. Never change a release or the game data."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

import check_ports
import portable_data as data
import ports

IDENTIFIER = 'org.wingless.testing.devicekit'
QA_NAME = 'Wingless QA'
SCRIPT = Path(__file__).with_suffix('.gd')
MOVIE = 'formal_data/设备测试.mp4'


def synthetic_plan(scratch, output):
    """Use the normal packer and split a read across its 1 MiB buffer boundary."""
    payload = scratch / 'fixtures'
    rows = {}
    for index, name in enumerate(data.CORE):
        size = (data.MIB + 17, 900000, 850000)[index] if index < 3 else index + 1
        path = payload / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(bytes([index + 1]) * size)
    movie = payload / MOVIE
    subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=size=160x96:rate=12',
                    '-t', '4', '-an', '-c:v', 'libx264', '-threads', '1', '-pix_fmt', 'yuv420p',
                    '-movflags', '+faststart', movie], check=True)
    for name in (*data.CORE, MOVIE):
        body = (payload / name).read_bytes()
        rows[name] = [len(body), hashlib.sha256(body).hexdigest()]
    raw = data.make_plan(rows, data.MIB + 64)
    if len(json.loads(raw)['volumes']) != 3:
        raise ValueError('Unexpected synthetic layout')
    data.build_volumes(raw, payload, output)
    # Keep these easy to distinguish from genuine volumes in the system file picker.
    for volume in output.glob('Wingless-*.wld'):
        volume.rename(volume.with_name('QA-' + volume.name))
    return raw


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError('Staging template changed: ' + old)
    return text.replace(old, new, 1)


def stage_kit(project, args, raw):
    members = ports.stage(project, args)
    # The QA app has its own sandbox, display name and user directory on every OS.
    cfg = project / 'project.godot'
    text = replace_once(cfg.read_text('utf-8'), 'config/name="我们没有翅膀 重制版"',
                        f'config/name="{QA_NAME}"')
    text = replace_once(text, 'config/custom_user_dir_name="Wingless/Candidate-20261212-RC02"',
                        'config/custom_user_dir_name="Wingless/DeviceQA"')
    cfg.write_text(text, encoding='utf-8')
    preset = project / 'export_presets.cfg'
    text = replace_once(preset.read_text('utf-8'), 'custom_features="wingless_portable"',
                        'custom_features="wingless_portable,wingless_device_qa"')
    if args.target == 'android':
        text = replace_once(text, 'package/name="我们没有翅膀 重制版"', f'package/name="{QA_NAME}"')
    preset.write_text(text, encoding='utf-8')
    launch = project / 'portable.gd'
    launch.write_text(replace_once(launch.read_text('utf-8'), 'res://ports/start.gd',
                                   'res://ports/device_qa.gd'), encoding='utf-8')
    # Use the real install worker and the real launcher. Only the size table in the
    # isolated staging copy is different, so cold launches also verify this fixture.
    installer = members['ports/data_install.gd'].decode()
    table = installer.split('const BETA_CHECKS := ', 1)[1].split('\n}', 1)[0] + '\n}'
    if set(json.loads(table.replace(',\n}', '\n}'))) != set(data.CORE):
        raise ValueError('Unexpected fast checks in beta1')
    setup = members['ports/setup_view.gd'].decode()
    setup = replace_once(setup, '我们没有翅膀', QA_NAME)
    setup = replace_once(setup, '重制版   /   beta 1', '设备自检   /   仅供测试')
    setup = replace_once(setup, '准备游戏数据', '导入自检分卷')
    setup = replace_once(setup, '逐卷预留 9 GB，全套预留 16 GB。请保持前台运行。',
                         '仅使用配套的 3 份 QA 分卷，约 3 MB。')
    setup = replace_once(setup, 'var _native := OS.has_feature("mobile")', 'var _native := true')
    installer = installer.replace('Wingless-%03d.wld', 'QA-Wingless-%03d.wld')
    changed = {
        'ports/portable_data.json': raw,
        'ports/device_qa.gd': SCRIPT.read_bytes(),
        'ports/setup_view.gd': setup.encode(),
        'ports/data_install.gd': replace_once(installer, table, json.dumps(
            json.loads(raw)['checks'], ensure_ascii=False)).encode(),
    }
    stage = project / '.stage'
    for name, content in changed.items():
        (stage / 'data' / name).write_bytes(content)
    members.update(changed)
    index = stage / 'export.json'
    plan = json.loads(index.read_bytes())
    plan['files'] = sorted(members)
    index.write_text(json.dumps(plan, ensure_ascii=False), encoding='utf-8')
    return members


def build(args):
    destination = args.output.resolve()
    if destination.exists():
        raise FileExistsError('Choose a new output directory')
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent, prefix='.device-kit-') as temp:
        work = Path(temp)
        release = work / 'kit'
        release.mkdir()
        raw = synthetic_plan(work, release / 'volumes')
        project = work / 'project'
        members = stage_kit(project, args, raw)
        platform = ports.TARGETS[args.target]
        folder = work / ('Wingless-iOS' if platform == 'iOS' else 'Wingless')
        folder.mkdir()
        path = folder / ports.EXPORTS[platform]
        ports.export_godot(project, args.target, path, args.godot)
        result = release / ('DeviceQA.apk' if platform == 'Android' else 'DeviceQA.zip')
        if platform == 'Android':
            ports.sign_debug(path, args.debug_keystore.resolve() if args.debug_keystore else work / 'qa.jks', result)
        elif platform == 'macOS':
            shutil.move(path, result)
        else:
            if platform == 'iOS':
                ports.prepare_ios(folder, args.ios_simulator_arm64)
            else:
                path.chmod(0o755)
            ports.zip_tree(folder, result)
        check_ports.check(result, args.target, members, IDENTIFIER)
        if destination.exists():
            raise FileExistsError('Output appeared during export')
        release.rename(destination)
    print('PASS QA only:', destination, '3 synthetic volumes', hashlib.sha256(raw).hexdigest())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--target', choices=ports.TARGETS, required=True)
    parser.add_argument('--output', type=Path, required=True, help='A new QA folder')
    parser.add_argument('--zig', default=os.getenv('ZIG', 'zig'))
    parser.add_argument('--godot', default='godot')
    parser.add_argument('--ffmpeg-zip', type=Path)
    parser.add_argument('--video-libs', type=Path)
    parser.add_argument('--debug-keystore', type=Path, help='Optional reusable debug key for QA only')
    parser.add_argument('--apple-sdk', action='store_true')
    parser.add_argument('--ios-simulator-arm64', type=Path)
    parser.set_defaults(identifier=IDENTIFIER, companions_manifest=None, optimize_scripts=True)
    build(parser.parse_args())


if __name__ == '__main__':
    main()
