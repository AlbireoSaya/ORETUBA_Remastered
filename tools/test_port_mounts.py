"""Linux export test for directory selection and startup. Only sparse placeholders are used."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

import pack

# Test the release template with a disposable PCK. Stop immediately before
# entering the title, so a media decoder never sees the sparse fixtures.
PROBE = """
	var expected := OS.get_environment("MOUNT_EXPECT")
	if Paths.content_dir() != expected or not get_window().has_node("WinglessBoot"):
		push_error("Incorrect content root or missing boot node")
		get_tree().quit(3)
		return
	print("MOUNTED")
	get_tree().quit(0)


func _test_setup() -> void:
	var selection := OS.get_environment("MOUNT_PICK")
	if selection.is_empty():
		print("SETUP")
		get_tree().quit(0)
		return
	_picked(false, PackedStringArray([selection]), 0, true)
	if not Paths._selected.is_empty():
		get_tree().quit(4)
		return
	if OS.get_environment("MOUNT_DROP") == "yes":
		get_window().files_dropped.emit(PackedStringArray([selection]))
	else:
		_picked(true, PackedStringArray([selection]), 0, true)
	if Paths._selected.is_empty():
		get_tree().quit(5)
"""


def test(base, root):
    run = root / 'run'
    run.mkdir()
    for f in [base / 'Wingless', *base.glob('lib*.so*')]:
        shutil.copy2(f, run / f.name)
    members = pack.read((base / 'Wingless.pck').read_bytes())
    raw = members['ports/portable_data.json']
    checks = json.loads(raw)['checks']
    assert len(checks) == 16
    src = members['ports/start.gd'].decode()
    # The view exists only on the setup path. Keep the probe independent
    # of the status arguments, including Android's interrupted picker flag.
    injection = '\tadd_child(_view)\n'
    assert src.count(injection) == 1
    src = src.replace(injection, injection + '\t_test_setup.call_deferred()\n', 1)
    src = src[:src.index('\tvar result := get_tree().change_scene_to_file(TITLE)')] + PROBE + src[src.index('\nfunc _choose_folder'):]
    members['ports/start.gd'] = src.encode()
    (run / 'Wingless.pck').write_bytes(pack.encode(members))

    def fixture(folder):
        for name, length in checks.items():
            file = folder / name
            file.parent.mkdir(parents=True, exist_ok=True)
            with file.open('xb') as fp:
                fp.truncate(length)
        return folder

    def launch(name, expected=None, selection=None, drop=False, args=()):
        env = dict(os.environ, HOME=str(root), XDG_DATA_HOME=str(root / 'data'),
                   XDG_CONFIG_HOME=str(root / 'config'), XDG_CACHE_HOME=str(root / 'cache'),
                   MOUNT_EXPECT=str(expected or ''), MOUNT_PICK=str(selection or ''), MOUNT_DROP='yes' if drop else '')
        result = subprocess.run([run / 'Wingless', '--headless', '--audio-driver', 'Dummy', '--', *args],
                                cwd=run, env=env, timeout=45, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        wanted = 'MOUNTED' if expected else 'SETUP'
        if result.returncode or wanted not in result.stdout.splitlines() or 'ERROR:' in result.stdout:
            raise RuntimeError(name + '\n' + result.stdout[-1800:])
        print('PASS', name)

    launch('empty profile')
    data = fixture(root / '新 目录' / 'A')
    alt = fixture(root / '新 目录' / 'B')
    launch('drop formal_data', data, data / 'formal_data', True)
    config, = (root / 'data').rglob('portable.cfg')
    original = config.read_bytes()
    launch('remember after restart', data)
    launch('choose again', args=['--choose-content'])
    assert config.read_bytes() == original
    launch('choose different directory', alt, alt, args=['--choose-content'])
    launch('explicit override', data, args=['--formal-data-root=' + str(data / 'formal_data')])
    fixture(run)
    launch('prefer saved directory over sibling data', alt)
    (alt / 'Navel.mp4').write_bytes(b'wrong size')
    launch('sibling fallback after missing data', run)
    (run / 'WinglessStory.wdb').unlink()
    launch('all incomplete')
    managed = fixture(config.parent / 'content')
    receipt = managed / '.wingless-ready'
    receipt.write_bytes(b'0' * 64)
    launch('reject stale private receipt')
    receipt.write_bytes(hashlib.sha256(raw).hexdigest().encode())
    launch('recognize completed private install', managed)
    (managed / 'WinglessSound3.wdb').unlink()
    launch('private receipt with missing core file')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--linux', type=Path, required=True, help='unpacked x86_64 player directory')
    with tempfile.TemporaryDirectory(prefix='wingless-mounts-') as tmp:
        test(parser.parse_args().linux.resolve(), Path(tmp).resolve())
