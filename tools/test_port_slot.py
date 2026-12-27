"""Check a real Continue slot in both directions between unpacked Linux players."""
import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile

from bench_linux_player import stage


def sample(folder, mode, home, data):
    profile = home / 'data/Wingless/Candidate-20261212-RC02'
    if mode == 'write':
        profile.mkdir(parents=True)
        (profile / '.temporary-profile').write_text('Temporary QA data', encoding='ascii')
    env = dict(os.environ, HOME=str(home), XDG_DATA_HOME=str(home / 'data'),
               XDG_CONFIG_HOME=str(home / 'config'), XDG_CACHE_HOME=str(home / 'cache'))
    args = ['./Wingless', '--headless', '--audio-driver', 'Dummy', '--',
            '--formal-data-root=' + str(data), '--qa-profile=' + str(profile)]
    if mode == 'write':
        args.append('--qa-write-slot')
    result = subprocess.run(args, cwd=folder, env=env, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, timeout=135)
    log = result.stdout.decode('utf-8', errors='replace')
    if (result.returncode or f'TITLE SLOT {mode} PASS' not in log
            or any(token in log for token in ('ERROR:', 'invalid UID', 'leaked'))):
        raise RuntimeError(f'{folder.name} {mode}, exit {result.returncode}\n{log[-2000:]}')
    for line in log.splitlines():
        if line.startswith('TITLE SLOT'):
            print(folder.name, line, flush=True)
    saves = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
             for p in (profile / 'formal-saves').glob('slot*.save')}
    if not saves:
        raise RuntimeError('No slot on disk')
    return saves


def run(args):
    data = args.runtime.resolve() / 'formal_data'
    if not data.is_dir():
        raise ValueError('Specify a game root containing formal_data')
    with tempfile.TemporaryDirectory(prefix='wingless-saves-') as tmp:
        root = Path(tmp).resolve()
        a, b = root / 'A', root / 'B'
        stage(args.compare or args.linux, a, args.baseline_pck, probe='test_port_slot.gd')
        stage(args.linux, b, probe='test_port_slot.gd')
        for writer, reader in ((a, b), (b, a)):
            home = root / ('written-by-' + writer.name)
            expected = sample(writer, 'write', home, data)
            if sample(reader, 'reload', home, data) != expected:
                raise RuntimeError('Reload changed the saved slot')
            print(f'PASS {writer.name} to {reader.name}, slot bytes preserved', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--linux', type=Path, required=True, help='Unpacked Wingless directory (B)')
    parser.add_argument('--runtime', type=Path, required=True, help='Game root containing formal_data')
    alternatives = parser.add_mutually_exclusive_group()
    alternatives.add_argument('--compare', type=Path, help='Unpacked Linux player to compare (A)')
    alternatives.add_argument('--baseline-pck', type=Path,
                              help='Use plain scripts from a trusted beta1 Windows PCK in A')
    run(parser.parse_args())
