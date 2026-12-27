"""Exercise the beta1 manifest and launch an isolated Godot project with invented data."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import portable_data as data

TOOLS = Path(__file__).resolve().parent


class PortableDataTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.runtime = self.root / 'runtime'
        self.out = self.root / 'volumes'

    def fixture(self):
        rows = {}
        names = [*data.CORE, 'formal_data/text/样例.txt']
        lengths = [data.MIB + 17, 900000, 850000]
        for index, name in enumerate(names):
            payload = bytes([index + 1]) * (lengths[index] if index < 3 else index + 1)
            path = self.runtime / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(payload)
            rows[name] = [len(payload), hashlib.sha256(payload).hexdigest()]
        return data.make_plan(rows, data.MIB + 64)

    def test_plan_matches_inventory_without_opening_media(self):
        rows, _ = data.inventory()
        self.assertEqual(len(rows), 7436)
        self.assertEqual(sum(row[0] for row in rows.values()), 7095254797)
        self.assertFalse(any(k.endswith(('.gd', '.dll', '.pck', '.exe', '.cmd')) for k in rows))
        raw = data.make_plan(rows)
        self.assertEqual(raw, data.make_plan(dict(reversed(rows.items()))))
        volumes = json.loads(raw)['volumes']
        self.assertEqual(len(volumes), 12)
        self.assertTrue(all(sum(entry[1] for entry in v) <= data.VOLUME_LIMIT for v in volumes))
        self.assertEqual({k: [n, digest] for volume in volumes for k, n, digest in volume}, rows)
        extras = self.root / 'companions.json'
        extras.write_text(json.dumps({'Navel.ogv': [10, 'a' * 64]}))
        self.assertIn('Navel.ogv', data.inventory(extras)[1])
        extras.write_text(json.dumps({'../fake.ogv': [10, 'a' * 64]}))
        with self.assertRaises(ValueError):
            data.inventory(extras)

    def test_missing_and_wrong_source(self):
        plan = self.fixture()
        first = self.runtime / data.CORE[0]
        first.write_bytes(b'0' * first.stat().st_size)
        with self.assertRaises(ValueError):
            data.build_volumes(plan, self.runtime, self.out)
        self.assertFalse((self.out / 'Wingless-001.wld').exists())
        first.unlink()
        with self.assertRaises(FileNotFoundError):
            data.build_volumes(plan, self.runtime, self.root / 'missing')
        self.assertFalse((self.root / 'missing').exists())

    def test_godot(self):
        raw = self.fixture()
        data.build_volumes(raw, self.runtime, self.out)
        original = (self.out / 'Wingless-001.wld').read_bytes()
        (self.out / 'bad').write_bytes(original[:-1] + b'X')
        (self.out / 'bad_header').write_bytes(original[:15])
        (self.out / 'short').write_bytes(original[:-1])
        (self.out / 'long').write_bytes(original + b'X')
        (self.out / 'picked').write_bytes(original)
        second = (self.out / 'Wingless-002.wld').read_bytes()
        (self.out / 'retry-bad').write_bytes(second[:-1] + b'X')
        (self.out / 'retry-short').write_bytes(second[:-1])
        (self.out / 'retry-long').write_bytes(second + b'X')
        (self.root / 'formal-saves').mkdir()
        save = self.root / 'formal-saves' / 'test'
        save.write_bytes(b'untouched')
        project = self.root / 'project'
        ports = project / 'ports'
        ports.mkdir(parents=True)
        (project / 'project.godot').write_text('config_version=5\n[application]\nconfig/name="Test WLD"\n')
        (ports / 'portable_data.json').write_bytes(raw)
        shutil.copy(TOOLS.parent / 'game/ports/data_install.gd', ports)
        shutil.copy(TOOLS / 'test_portable_data.gd', project / 'test.gd')
        sha = hashlib.sha256(raw).hexdigest().encode('ascii')
        fixtures = self.root / 'interrupted'
        for name, pending in [('empty', None), ('zero', b''), ('partial', sha[:27]), ('written', sha),
                              ('foreign', b'other'), ('oversize', sha + b'!'), ('hidden', sha[:4]),
                              ('nested', None), ('bad-marker', None)]:
            folder = fixtures / name / ('.content-install-' + sha[:16].decode('ascii'))
            folder.mkdir(parents=True)
            if pending is not None:
                (folder / '.writing').write_bytes(pending)
            if name == 'hidden':
                (folder / '.unknown').write_bytes(b'keep')
            if name == 'nested':
                (folder / '.writing').mkdir()
            if name == 'bad-marker':
                (folder / '.volume-000').write_bytes(sha[:9])
        if os.name == 'posix':
            for name, leaf in [('linked-temp', '.writing'), ('linked-file', data.CORE[0])]:
                folder = fixtures / name / ('.content-install-' + sha[:16].decode('ascii'))
                folder.mkdir(parents=True)
                (folder / '.volume-000').write_bytes(sha)
                (folder / leaf).symlink_to(self.runtime / data.CORE[0])

        def protected():
            return {p: p.read_bytes() if p.is_file() else None for folder in fixtures.iterdir()
                    if folder.name not in ('empty', 'zero', 'partial', 'written') for p in folder.rglob('*')}

        before = protected()
        volumes = json.loads(raw)['volumes']
        unchanged = {}
        for phase in ('interrupted', 'first', 'damage-equal', 'damage-truncated', 'damage-missing',
                      'resume', 'finish', 'private'):
            if phase.startswith('damage-'):
                first = stage / volumes[0][0][0]
                damaged = first.read_bytes()
                if phase == 'damage-equal':
                    first.write_bytes(damaged[:-1] + b'X')
                elif phase == 'damage-truncated':
                    first.write_bytes(damaged[:-1])
                else:
                    first.unlink()
                    # Reuse both sides of a same-sized corrupt entry on the last volume.
                    repair, size, _ = volumes[2][1]
                    (stage / repair).write_bytes(b'X' * size)
                    del unchanged[repair]
            result = subprocess.run([
                os.environ.get('GODOT', 'godot'), '--headless', '--path', project,
                '--script', 'res://test.gd', '--', self.root, phase,
            ], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=30,
                env=dict(os.environ, XDG_DATA_HOME=str(self.root), HOME=str(self.root),
                         APPDATA=str(self.root), LOCALAPPDATA=str(self.root)))
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertNotIn('ERROR:', result.stdout)
            self.assertIn('Verified WLD ' + phase, result.stdout)
            if phase == 'interrupted':
                self.assertEqual(protected(), before)
            elif phase == 'first':
                stage, = self.root.glob('.content-install-*')
                (stage / '.untracked').write_bytes(b'reject me')
            elif phase.startswith('damage-'):
                self.assertFalse((self.root / 'content').exists())
                self.assertEqual(first.read_bytes(), damaged)
                self.assertEqual((stage / '.untracked').read_bytes(), b'reject me')
                if phase == 'damage-equal':
                    # Subsequent rollbacks and cancelled verification replay both volumes.
                    for volume in volumes[1:]:
                        for name, _, _ in volume:
                            os.utime(stage / name, (946684800, 946684800))
                            unchanged[name] = (stage / name).stat().st_mtime_ns
                    (stage / '.writing').write_bytes(b'interrupted write')
                else:
                    self.assertFalse((stage / '.writing').exists())
            elif phase == 'resume':
                self.assertFalse((self.root / 'content').exists())
                (stage / '.untracked').unlink()
        self.assertEqual(save.read_bytes(), b'untouched')
        for name, stamp in unchanged.items():
            self.assertEqual((self.root / 'content' / name).stat().st_mtime_ns, stamp, name)
        for path in self.runtime.rglob('*'):
            if path.is_file():
                self.assertEqual(path.read_bytes(), (self.root / 'content' / path.relative_to(self.runtime)).read_bytes())


if __name__ == '__main__':
    unittest.main()
