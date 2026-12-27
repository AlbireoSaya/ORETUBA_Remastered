"""Check the Prelude registry in the actual Linux release template, without external scripts."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

import pack

# Release templates do not accept --script. In a temporary copy of the pack
# keep the real UID binding and replace just the hand-off to the title.
TEST = """
	var paths := load("res://formal/data_paths.gd")
	var folder: String = paths.content_dir().path_join("prelude-source")
	var registry := folder.path_join("resource-review/full-flow-shell-next/registry.json")
	var shell: RefCounted = load("res://prelude_full_flow_shell.gd").new()
	if not OS.has_feature("template") or not OS.has_feature("wingless_portable"):
		get_tree().quit(3)
		return
	var configured: bool = shell.configure(folder, registry)
	var count: int = shell.scene_index.size()
	print("REGISTRY ", configured, " / ", count)
	get_tree().quit(0 if configured and count == 55 else 4)
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--linux', type=Path, required=True, help='unpacked x86_64 player')
    parser.add_argument('--runtime', type=Path, required=True, help='beta1 directory containing prelude-source')
    args = parser.parse_args()
    base = args.linux.resolve()
    with tempfile.TemporaryDirectory(prefix='wingless-prelude-') as tmp:
        root = Path(tmp)
        data = root / 'source'
        prelude = data / 'prelude-source'
        shutil.copytree(args.runtime / 'prelude-source', prelude, ignore=shutil.ignore_patterns('*.gd'))
        if list(prelude.rglob('*.gd')):
            raise ValueError('The test project must not contain loose scripts')
        for name in ('formal_data', 'WinglessStory.wdb', 'WinglessMotion.wdb'):
            (data / name).symlink_to((args.runtime / name).resolve(strict=True))
        for file in [base / 'Wingless', *base.glob('lib*.so*')]:
            shutil.copy2(file, root / file.name)
        members = pack.read((base / 'Wingless.pck').read_bytes())
        src = members['portable.gd'].decode()
        members['portable.gd'] = (src[:src.index('\tvar startup')] + TEST + '\n' + src[src.index('func _bind_uids'):]).encode()
        receipt = [k for k in members if k.startswith('ports/receipts/') and k.endswith('.gd.bin')]
        if len(receipt) != 11:
            raise ValueError('Expected 11 pinned source receipts')
        env = dict(os.environ, HOME=tmp, XDG_DATA_HOME=str(root / 'data'), XDG_CONFIG_HOME=str(root / 'config'),
                   XDG_CACHE_HOME=str(root / 'cache'))
        for bad in [False, True]:
            if bad:
                members[receipt[0]] += b'!'
            (root / 'Wingless.pck').write_bytes(pack.encode(members))
            result = subprocess.run([root / 'Wingless', '--headless', '--audio-driver', 'Dummy',
                                     '--', '--formal-data-root=' + str(data / 'formal_data')],
                                    cwd=root, env=env, timeout=60, text=True, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT)
            signature = 'REGISTRY false / 0' if bad else 'REGISTRY true / 55'
            if result.returncode != (4 if bad else 0) or signature not in result.stdout or 'ERROR:' in result.stdout:
                raise ValueError(result.stdout[-1600:])
            print('PASS', signature, '(damaged receipt)' if bad else '(11 intact receipts)')


if __name__ == '__main__':
    main()
