"""Run from the repository root with a desktop OpenGL driver supporting 8192.
Only script dependencies, empty synthetic indexes and generated pixels are used.
"""
from compression import zstd
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile

import android_portraits as patch


def source(name):
    base = Path('tools') if name == 'ports/android_bundle.gd' else Path('game')
    return (base / name).read_bytes()


def fixture(out):
    original = {name: source(name) for name in patch.PATCHES}
    for key in original:
        broken = dict(original)
        broken[key] *= 2
        untouched = dict(broken)
        try:
            patch.apply(broken)
        except ValueError:
            if broken != untouched:
                raise AssertionError('Partial patch of ' + key)
        else:
            raise AssertionError('Duplicate anchor accepted in ' + key)
    members = dict(original)
    patch.apply(members)
    members['probe.gd'] = Path(__file__).with_suffix('.gd').read_bytes()
    done = set()

    def stage(name):
        if name in done:
            return
        done.add(name)
        raw = members[name] if name in members else source(name)
        file = out / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(raw)
        for child in re.findall(rb'(?:preload\(|extends )"res://([^"]+\.gd(?:shader)?)"', raw):
            stage(child.decode())

    stage('probe.gd')
    # Parse all altered scripts together and keep the fixture independent of the current install.
    roots = [name for name in patch.PATCHES if name != 'ports/android_bundle.gd']
    for name in roots:
        stage(name)
    (out / 'parse.gd').write_text('extends SceneTree\n' + ''.join(
        f'const Module{i} := preload("res://{name}")\n' for i, name in enumerate(roots)) +
        'func _initialize():\n\tquit()\n', encoding='utf-8')
    fast = out / 'fast'
    (fast / 'literals.gd').write_text('extends RefCounted\n'
        'static func read(_a,_b,_c,_d,_e)->Dictionary:return {}\n', encoding='utf-8')
    packet = zstd.compress(b'{}')
    tables = {}
    for key in ('art', 'paint', 'documents', 'archive', 'voices', 'waves'):
        tables[key] = [len(packet), hashlib.sha256(packet).hexdigest(), 2, 0]
        (fast / (key + '.idx')).write_bytes(packet)
    (fast / 'sound.idx').write_bytes(b'fixture')
    (fast / 'pins.gd').write_text('extends RefCounted\nconst TABLES := ' + json.dumps(tables) + '\n', encoding='utf-8')
    (out / 'project.godot').write_text('config_version=5\n[application]\nconfig/name="PortraitFixture"\n'
        '[rendering]\nrenderer/rendering_method="gl_compatibility"\n', encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--godot', default='godot')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='gpu-fixture-') as temp:
        fixture(Path(temp))
        for name, flags in [('parse.gd', ['--headless']), ('probe.gd', ['--resolution', '320x240'])]:
            result = subprocess.run([args.godot, '--audio-driver', 'Dummy', '--path', temp,
                                     *flags, '--script', name],
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=90)
            print(result.stdout.decode('utf-8', 'replace'))
            if result.returncode or b'ERROR:' in result.stdout or (name == 'probe.gd' and b'SUCCESS' not in result.stdout):
                raise RuntimeError('GPU fixture failed in ' + name)


if __name__ == '__main__':
    main()
