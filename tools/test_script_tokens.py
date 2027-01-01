"""Regenerate tokens and check every script path against an optimized Linux build."""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile
from zipfile import ZipFile

import build
import pack
import script_tokens


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def corruptions(members):
    def rejected(modified):
        try:
            script_tokens.validate(modified)
        except ValueError:
            return
        raise AssertionError('unexpected token mapping accepted')

    path = next(p for p in members if p.endswith('.gd.remap'))
    script = path.removesuffix('.remap')
    code = members[script + 'c']
    rejected(members | {path: b'[remap]\n\npath="res://different.gdc"\n'})
    rejected(members | {script: b'extends Node\n'})
    rejected(members | {script + 'c': code[:8]})
    missing = members.copy()
    del missing[path]
    rejected(missing)
    for validator in ('formal/session_cues.gd', 'formal/ot_picture_calls.gd',
                      'fast/clock.gd', 'motion/events.gd', 'ports/start.gd'):
        altered = members.copy()
        del altered[validator]
        altered[validator + 'c'] = code
        altered[validator + '.remap'] = f'[remap]\n\npath="res://{validator}c"\n'.encode()
        rejected(altered)
    print('PASS nine invalid script layouts rejected')


def payload(path):
    if path.suffix == '.pck':
        return pack.read(path.read_bytes())
    with ZipFile(path) as z:
        if path.suffix == '.apk':
            return {k.removeprefix('assets/'): z.read(k) for k in z.namelist()
                    if k.startswith('assets/') and k.endswith(('.gd', '.gdc', '.gd.remap'))}
        member, = (k for k in z.namelist() if k.endswith('.pck'))
        return pack.read(z.read(member))


def run(linux, godot, others):
    baseline = argparse.Namespace(modified=True, compile_check=False, godot=godot, runtime=None, output=None)
    original = pack.read(build.assemble(baseline))
    names = script_tokens.targets(original)
    optimized = script_tokens.optimize(original, godot)
    expected = {k: v for k, v in optimized.items() if k.endswith(('.gd', '.gdc', '.gd.remap'))}
    for path in [linux / 'Wingless.pck', *others]:
        packed = payload(path)
        require(script_tokens.validate(packed) == len(names), 'different script count')
        for key, data in expected.items():
            require(packed.get(key) == data, 'changed ' + key + ' in ' + path.name)
        print('PASS', path.name, len(expected), 'player scripts and mappings')
    for key, data in original.items():
        if key.endswith('.gd') and key not in names:
            require(optimized.get(key) == data, 'source validator changed ' + key)
    print('PASS regenerated all script bytes and verified retained sources')
    corruptions(packed)
    test = Path(__file__).resolve().with_suffix('.gd')
    with tempfile.TemporaryDirectory(prefix='wingless-script-check-') as directory:
        temp = Path(directory)
        paths = temp / 'names.txt'
        paths.write_text('\n'.join(names), encoding='utf-8')
        env = dict(os.environ, HOME=directory, XDG_DATA_HOME=str(temp / 'data'),
                   XDG_CONFIG_HOME=str(temp / 'config'), XDG_CACHE_HOME=str(temp / 'cache'))
        result = subprocess.run([godot, '--headless', '--audio-driver', 'Dummy',
                                 '--main-pack', linux / 'Wingless.pck', '--script', test, '--', paths],
                                cwd=linux, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        expected = f'PASS loaded scripts {len(names)}'
        require(not result.returncode and expected in result.stdout and not any(
            token in result.stdout for token in ('ERROR:', 'invalid UID', 'leaked')), result.stdout[-3000:])
        print(expected)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--linux', required=True, type=Path, help='Unpacked Linux Wingless directory')
    parser.add_argument('--godot', default=os.environ.get('GODOT') or 'godot')
    parser.add_argument('--also', type=Path, nargs='*', default=[],
                        help='Compare the same player scripts with other optimized PCKs, APKs or ZIPs')
    args = parser.parse_args()
    run(args.linux.resolve(), args.godot, args.also)
