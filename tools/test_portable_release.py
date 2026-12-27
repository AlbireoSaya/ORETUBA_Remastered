"""Run with python -B tools/test_portable_release.py -v. All payloads are synthetic."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import patch
from zipfile import BadZipFile, ZipFile, ZipInfo, ZIP_STORED

if __package__:
    from . import portable_release as release
else:
    import portable_release as release


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return [len(data), hashlib.sha256(data).hexdigest()]


class ReleaseTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.runtime = root / 'beta1'
        self.clients = root / 'clients'
        self.output = root / 'public'
        inv = root / 'assets/install.json'
        baseline = json.loads(release.portable_data.INVENTORY.read_bytes())
        self.windows = release.windows_files(baseline)
        self.data = {k: hashlib.sha256(k.encode()).digest()[:16] for k in release.portable_data.CORE}
        rows = {k: write(self.runtime / k, data) for k, data in self.data.items()}
        for k in self.windows:
            rows[k] = write(self.runtime / k, k.encode())
            if k.startswith('licenses/'):
                write(root / k, k.encode())
        for k in release.NOTICES:
            write(root / k, k.encode())
        rows['Wingless.pck'] = write(self.runtime / 'Wingless.pck', b'old')
        write(self.clients / 'Wingless.pck', b'new')
        write(inv, json.dumps(rows).encode())
        self.enterContext(patch.object(release, 'ROOT', root))
        self.enterContext(patch.object(release.portable_data, 'INVENTORY', inv))
        self.enterContext(patch.object(release, 'VOLUME_LIMIT', 64))
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        for kind in ('linux-x86_64', 'linux-arm64', 'macos'):
            self.client(kind)

    def client(self, kind, extra=None, no_exec=False):
        mac = kind == 'macos'
        prefix = f'{release.APP}.app/Contents/' if mac else 'Wingless/'
        names = (release.MAC_FILES if mac else release.LINUX | release.NOTICES
                 | {k for k in self.windows if k.startswith('licenses/')})
        with ZipFile(self.clients / release.NAMES[kind], 'w') as archive:
            for k in sorted(names | ({extra} if extra else set())):
                info = ZipInfo(prefix + k)
                executable = k in (release.MAC_EXEC if mac else {'Wingless'})
                mode = 0o755 if executable and not no_exec else 0o644
                info.create_system = 3
                info.external_attr = (stat.S_IFREG | mode) << 16
                archive.writestr(info, (kind + '/' + k).encode())

    def build(self, kind=None):
        release.build(self.runtime, self.clients, self.output, kind)

    def test_all_and_individual_are_identical(self):
        self.build()
        self.assertEqual({p.name for p in self.output.iterdir()}, set(release.NAMES.values()))
        other = self.output.parent / 'individual'
        found = {}
        for kind, name in release.NAMES.items():
            release.main(['--runtime', str(self.runtime), '--clients', str(self.clients),
                          '--output', str(other), '--only', kind])
            self.assertEqual((other / name).read_bytes(), (self.output / name).read_bytes())
            with ZipFile(other / name) as archive:
                self.assertIsNone(archive.testzip())
                for info in archive.infolist():
                    self.assertTrue(info.filename.startswith('Wingless/'))
                    self.assertLessEqual(info.extract_version, 20)
                    self.assertFalse(info.extra)
                    if kind.startswith('data'):
                        k = info.filename.removeprefix('Wingless/')
                        self.assertEqual(info.compress_type, ZIP_STORED)
                        self.assertNotIn(k, found)
                        found[k] = archive.read(info)
                if kind == 'windows':
                    self.assertEqual(archive.read('Wingless/Wingless.pck'), b'new')
                    self.assertEqual({k.removeprefix('Wingless/') for k in archive.namelist()},
                                     self.windows | release.NOTICES | {'Wingless.pck'})
                elif kind == 'macos':
                    with ZipFile(self.clients / name) as original:
                        for entry in original.infolist():
                            copy = archive.getinfo('Wingless/' + entry.filename)
                            self.assertEqual(archive.read(copy), original.read(entry))
                            self.assertEqual(copy.external_attr, entry.external_attr)
                    self.assertIn('Wingless/LICENSE', archive.namelist())
                elif kind.startswith('linux'):
                    self.assertEqual(archive.getinfo('Wingless/Wingless').external_attr >> 16, 0o100755)
                    self.assertEqual(archive.read('Wingless/Wingless.pck'), (kind + '/Wingless.pck').encode())
        self.assertEqual(found, self.data)

    def test_no_overwrite_even_on_late_collision(self):
        target = self.output / release.NAMES['macos']
        write(target, b'existing')
        for kind in (None, 'macos'):
            with self.assertRaises(FileExistsError):
                self.build(kind)
        self.assertEqual(target.read_bytes(), b'existing')
        self.assertEqual(list(self.output.iterdir()), [target])

    def test_only_touches_its_sources_and_rejects_wrong_hash(self):
        data = release.groups()
        victim = self.runtime / data[3][0][0]
        victim.write_bytes(b'x' * 16)
        (self.clients / 'Wingless.pck').unlink()
        self.build('data1')
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            self.build('data4')
        self.assertEqual(list(self.output.iterdir()), [self.output / release.NAMES['data1']])

    def test_missing_windows_receipt_aborts_whole_batch(self):
        (self.runtime / next(k for k in self.windows if k.endswith('.gd'))).unlink()
        with self.assertRaises(FileNotFoundError):
            self.build()
        self.assertEqual(list(self.output.iterdir()), [])

    def test_reject_client_path_or_permission_error(self):
        self.client('linux-x86_64', extra='licenses/../../outside')
        self.client('linux-arm64', extra='licenses/zig-mit.txt')
        self.client('macos', no_exec=True)
        for kind in ('linux-x86_64', 'linux-arm64', 'macos'):
            with self.assertRaises(ValueError):
                self.build(kind)
        self.assertEqual(list(self.output.iterdir()), [])

    def test_verify_checks_archive_bytes_and_size_limit(self):
        with patch.object(release, 'ASSET_LIMIT', 100):
            with self.assertRaisesRegex(ValueError, 'too large'):
                self.build('data1')
        self.assertEqual(list(self.output.iterdir()), [])
        self.build('data1')
        path = self.output / release.NAMES['data1']
        group = release.groups()[0]
        records = {'Wingless/' + k: (n, sha, 0o644) for k, n, sha in group}
        k = group[0][0]
        raw = bytearray(path.read_bytes())
        raw[raw.index(self.data[k])] ^= 1
        path.write_bytes(raw)
        with self.assertRaises(BadZipFile):
            release.verify(path, records, ZIP_STORED)


if __name__ == '__main__':
    unittest.main()
