"""Exercise a full signed Android data set on Linux without network or rendering.

Supply trusted signed APKs and their SHA-256 pins. Only the install and fetch
scripts matching the checkout are executed. Use at least 5 GB of scratch space.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

import android_apk
import android_delivery as delivery
import android_part_install
from test_android_first_run import stage_controls

HERE = Path(__file__).resolve().parent


def require(ok, message):
    if not ok:
        raise ValueError(message)


def pin(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def run(offline, client, expected_sha256, client_sha256, tag, work, godot):
    require(__debug__, 'Assertions must be enabled')
    require(pin(client) == client_sha256, 'Wrong client')
    plan, report = delivery.make_delivery(offline, expected_sha256, tag)
    entries = {row[0]: (row[1], row[2]) for group in plan['volumes'] for row in group}
    size = sum(n for n, _ in entries.values())
    require(shutil.disk_usage(work).free > size + max(x['bytes'] for x in plan['parts']) + 200 * delivery.MIB,
            'Insufficient scratch space')
    with tempfile.TemporaryDirectory(dir=work, prefix='android-replay-') as tmp:
        root = Path(tmp).resolve()
        project = root / 'project'
        (project / 'ports').mkdir(parents=True)
        (project / 'formal/ui').mkdir(parents=True)
        stage_controls(project)
        (project / 'project.godot').write_text(
            'config_version=5\n[application]\nconfig/name="WinglessDeliveryQA"\n'
            'config/use_custom_user_dir=true\nconfig/custom_user_dir_name="Delivery"\n', encoding='utf-8')
        shutil.copyfile(HERE / 'test_android_install_scale.gd', project / 'qa.gd')
        with zipfile.ZipFile(client) as app, zipfile.ZipFile(offline) as base:
            entry = (HERE / 'ports/android_first_run.gd').read_text('utf-8')
            ids = json.dumps([part['sha256'] for part in plan['parts']])
            entry = entry.replace('const COMMITTED_PARTS := []', 'const COMMITTED_PARTS := ' + ids)
            entry = entry.replace('func _startup() -> void:\n',
                                  'func _startup() -> void:\n\tpreload("res://ports/android_texture_limit.gd").start()\n')
            expected = {
                'ports/portable_data.json': delivery.encode(plan),
                'ports/android_bundle.gd': entry.encode(),
                'ports/android_texture_limit.gd': (HERE / 'ports/android_texture_limit.gd').read_bytes(),
                'ports/start.gd': (HERE.parent / 'game/ports/start.gd').read_bytes(),
                'formal/data_paths.gd.remap': base.read('assets/formal/data_paths.gd.remap'),
                'formal/data_paths.gdc': base.read('assets/formal/data_paths.gdc'),
                'ports/android_fetch.gd': (HERE / 'ports/android_fetch.gd').read_bytes(),
                'ports/data_install.gd': android_part_install.patch(
                    base.read('assets/ports/data_install.gd'), content_sha256=plan['content_sha256'])}
            require(not any(x.startswith(android_apk.DATA) for x in app.namelist()), 'Unexpected embedded media')
            for name, data in expected.items():
                require(app.read('assets/' + name) == data, 'Mismatched code or plan ' + name)
                (project / name).write_bytes(data)
        profile = root / 'data/Delivery'
        profile.mkdir(parents=True)
        sentinel = profile / 'unrelated-save'
        sentinel.write_bytes(b'preserve')
        cached = root / 'incoming'
        env = dict(os.environ, HOME=str(root), XDG_DATA_HOME=str(root / 'data'),
                   XDG_CACHE_HOME=str(root / 'cache'), XDG_CONFIG_HOME=str(root / 'config'))

        def launch(index):
            cmd = [godot, '--headless', '--audio-driver', 'Dummy', '--path', project,
                   '--script', 'res://qa.gd', '--', str(index), cached]
            result = subprocess.run(cmd, cwd=project, env=env, capture_output=True, text=True, timeout=1200)
            log = result.stdout + result.stderr
            require(result.returncode == 0 and 'PASS ' in log and 'ERROR:' not in log and 'leaked' not in log,
                    f'Failed on piece {index}, exit {result.returncode}\n{log[-900:]}')
            require(not cached.exists() and sentinel.read_bytes() == b'preserve', 'Cache or save handling')
            print('\n'.join(line for line in log.splitlines() if line.startswith('PASS ')), flush=True)

        with offline.open('rb') as f:
            whole = hashlib.sha256()
            for index, part in enumerate(report['parts']):
                if index:
                    with cached.open('xb') as dst:
                        digest = delivery._transfer(f, dst, part['bytes'], whole)
                else:
                    digest = delivery._transfer(f, None, part['bytes'], whole)
                require(digest == part['sha256'], 'Incorrect APK piece')
                if index:
                    launch(index - 1)
            require(whole.hexdigest() == expected_sha256 and not f.read(1), 'Changed offline APK')
        launch(-1)
        content = profile / 'content'
        require(len(entries) == report['data_files'], 'Duplicate data file')
        for key, (length, digest) in entries.items():
            file = content / key
            require(file.is_file() and not file.is_symlink() and file.stat().st_size == length
                    and pin(file) == digest, 'Unexpected installed bytes ' + key)
        require((content / '.wingless-ready').read_text('ascii') == plan['content_sha256'], 'Invalid receipt')
        require(not list(profile.glob('.wingless-download-*')), 'Downloaded part left behind')
        print('PASS replayed', len(entries), 'files,', size, 'bytes,', len(plan['parts']), 'parts')
        print('PASS', report['plan_sha256'], 'pinned plan, original and installed hashes')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ('offline', 'client', 'work'):
        parser.add_argument('--' + field, type=Path, required=True)
    for field in ('expected-sha256', 'client-sha256', 'tag'):
        parser.add_argument('--' + field, required=True)
    parser.add_argument('--godot', default='godot')
    run(**vars(parser.parse_args()))
