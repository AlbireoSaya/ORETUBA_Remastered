"""Alternate two unpacked Linux release builds using disposable profiles and PCKs."""
import argparse
import json
import os
from pathlib import Path
import shutil
from statistics import median
import subprocess
import tempfile

import pack


# --script is unavailable in the export template. Enter the same benchmark
# after restoring the UID table, keeping the distributed program intact.
ENTRY = '''
	var tree := get_tree()
	ProjectSettings.set_setting("application/run/main_scene", "res://formal/title_startup.tscn")
	if not ClassDB.class_exists("WinglessRaster") or not ClassDB.class_exists("FFmpegVideoStream"):
		tree.quit(7)
		return
	var test := load("res://qa/bench_startup.gd") as Script
	if not test or not test.can_instantiate():
		tree.quit(8)
		return
	tree.set_script(test)
	tree.call_deferred("_initialize")

'''


def stage(source, folder, baseline=None, *, probe='bench_startup.gd'):
    folder.mkdir()
    for file in (source / 'Wingless', *source.glob('lib*.so*')):
        shutil.copy2(file, folder / file.name)
    members = pack.read((source / 'Wingless.pck').read_bytes())
    if baseline:
        # The earlier Windows build had no Linux launcher. Keep the same
        # template, UID table and native libraries, changing only game code.
        old = pack.read(baseline.read_bytes())
        scripts = {name: data for name, data in old.items() if name.endswith('.gd')}
        if ('formal/title_startup.gd' not in scripts or 'portable.gd' in scripts
                or any(name.endswith(('.gd.remap', '.gdc')) for name in old)):
            raise ValueError('Expected a trusted Windows PCK with plain beta1 scripts')
        for name in list(members):
            if name != 'portable.gd' and name.endswith(('.gd', '.gd.remap', '.gdc')):
                del members[name]
        members.update(scripts)
    entry = members['portable.gd'].decode()
    members['portable.gd'] = (entry[:entry.index('\tvar startup')] + ENTRY +
                              entry[entry.index('func _bind_uids'):]).encode()
    members['qa/bench_startup.gd'] = Path(__file__).with_name(probe).read_bytes()
    (folder / 'Wingless.pck').write_bytes(pack.encode(members))


def sample(folder, data, profile):
    profile.mkdir()
    env = dict(os.environ, HOME=str(profile), XDG_DATA_HOME=str(profile / 'data'),
               XDG_CONFIG_HOME=str(profile / 'config'), XDG_CACHE_HOME=str(profile / 'cache'))
    args = ['./Wingless', '--headless', '--audio-driver', 'Dummy', '--', '--formal-data-root=' + str(data)]
    with tempfile.TemporaryFile() as output, subprocess.Popen(
            args, cwd=folder, env=env, stdout=output, stderr=subprocess.STDOUT) as child:
        _, status, usage = os.wait4(child.pid, 0)
        child.returncode = os.waitstatus_to_exitcode(status)
        output.seek(0)
        log = output.read().decode('utf-8', errors='replace')
    if child.returncode or any(s in log for s in ('ERROR:', 'invalid UID', 'leaked')):
        raise RuntimeError(f'Player exit {child.returncode}\n{log[-2000:]}')
    rows = [json.loads(line[8:]) for line in log.splitlines() if line.startswith('STARTUP ')]
    if len(rows) != 1 or rows[0]['ready_ms'] <= 0:
        raise RuntimeError('Missing startup measurement\n' + log[-2000:])
    return dict(ready_ms=rows[0]['ready_ms'], menu_ms=rows[0]['menu_ms'],
                max_frame_gap_ms=rows[0]['max_frame_gap_ms'], peak_rss_kib=usage.ru_maxrss,
                cpu_s=usage.ru_utime + usage.ru_stime)


def run(args):
    data = args.runtime.resolve() / 'formal_data'
    if not data.is_dir() or args.rounds < 1:
        raise ValueError('Specify an extracted game root and positive round count')
    results = {'a': [], 'b': []}
    with tempfile.TemporaryDirectory(prefix='wingless-bench-') as tmp:
        work = Path(tmp).resolve()
        stage(args.a, work / 'a', args.baseline_pck)
        stage(args.b, work / 'b')
        for i in range(args.rounds):
            for label in ('ab' if i % 2 == 0 else 'ba'):
                values = sample(work / label, data, work / f'{label}-{i}')
                results[label].append(values)
                print(json.dumps(dict(build=label, run=i + 1, **values)), flush=True)
    for label, samples in results.items():
        print(json.dumps(dict(build=label, median={k: median(s[k] for s in samples) for k in samples[0]})))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('a', type=Path, help='First unpacked Wingless directory')
    parser.add_argument('b', type=Path, help='Second unpacked Wingless directory')
    parser.add_argument('--runtime', required=True, type=Path, help='Game root containing formal_data')
    parser.add_argument('--baseline-pck', type=Path,
                        help='Replace game scripts in the temporary A copy with a trusted plain beta1 Windows PCK')
    parser.add_argument('--rounds', type=int, default=6)
    run(parser.parse_args())
