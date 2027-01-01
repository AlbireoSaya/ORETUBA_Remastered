"""Regenerate tokens and check every script path against an optimized desktop build."""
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
                      'fast/clock.gd', 'motion/events.gd', 'ports/start.gd',
                      'prelude_full_flow_shell.gd', 'prelude_stage_p01.gd'):
        altered = members.copy()
        del altered[validator]
        altered[validator + 'c'] = code
        altered[validator + '.remap'] = f'[remap]\n\npath="res://{validator}c"\n'.encode()
        rejected(altered)
    print('PASS eleven invalid script layouts rejected')


def payload(path):
    if path.suffix == '.pck':
        return pack.read(path.read_bytes())
    with ZipFile(path) as z:
        if path.suffix == '.apk':
            return {k.removeprefix('assets/'): z.read(k) for k in z.namelist()
                    if k.startswith('assets/') and k.endswith(('.gd', '.gdc', '.gd.remap'))}
        member, = (k for k in z.namelist() if k.endswith('.pck'))
        return pack.read(z.read(member))


def windows_pack(client, temp):
    # An isolated script build has no Windows DLLs. Keep this probe
    # independent of native libraries even on a Windows build machine.
    # The UID cache and all other members must survive unchanged.
    filename = client / 'Wingless.pck'
    members = payload(filename)
    registry = members.pop('.godot/extension_list.cfg')
    require(set(registry.splitlines()) == {b'res://addons/ffmpeg/ffmpeg.gdextension',
                                          b'res://fast/raster.gdextension'}, 'unexpected extensions')
    check = temp / 'scripts.pck'
    check.write_bytes(pack.encode(members))
    require(payload(check) == members, 'script probe pack changed')
    print('Script probe excludes only the Windows native extension registry')
    return check


def run(client, godot, others, *, windows=False):
    baseline = argparse.Namespace(modified=True, compile_check=False, godot=None, runtime=None, output=None)
    original = pack.read(build.assemble(baseline))
    names = script_tokens.targets(original)
    optimized = script_tokens.optimize(original, godot)
    expected = {k: v for k, v in optimized.items() if k.endswith(('.gd', '.gdc', '.gd.remap'))}
    for path in [client / 'Wingless.pck', *others]:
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
        main_pack = windows_pack(client, temp) if windows else client / 'Wingless.pck'
        if windows:
            names = sorted(k for k in original if k.endswith('.gd'))
        paths = temp / 'names.txt'
        paths.write_text('\n'.join(names), encoding='utf-8')
        env = dict(os.environ, HOME=directory, APPDATA=str(temp / 'appdata'), XDG_DATA_HOME=str(temp / 'data'),
                   XDG_CONFIG_HOME=str(temp / 'config'), XDG_CACHE_HOME=str(temp / 'cache'))
        result = subprocess.run([godot, '--headless', '--audio-driver', 'Dummy',
                                 '--main-pack', main_pack, '--script', test, '--', paths,
                                 *(['--windows'] if windows else [])],
                                cwd=client, env=env, text=True, encoding='utf-8', errors='replace',
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        expected = f'PASS loaded scripts {len(names)}'
        require(not result.returncode and expected in result.stdout and not any(
            token in result.stdout for token in ('ERROR:', 'invalid UID', 'leaked')), result.stdout[-3000:])
        print(expected)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument('--linux', type=Path, help='Unpacked Linux Wingless directory')
    target.add_argument('--windows', type=Path, help='Directory with the Windows Wingless.pck')
    parser.add_argument('--godot', default='godot')
    parser.add_argument('--also', type=Path, nargs='*', default=[],
                        help='Compare the same player scripts with other optimized PCKs, APKs or ZIPs')
    args = parser.parse_args()
    run((args.linux or args.windows).resolve(), args.godot, args.also, windows=args.windows is not None)
