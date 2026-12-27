"""Use only synthetic payloads and temporary, throwaway keys."""
import os
import shutil
import stat
import struct
import subprocess
import sys
import tempfile
import unittest
import warnings
import zipfile
from pathlib import Path
from concurrent.futures import CancelledError
from types import SimpleNamespace
from unittest.mock import patch

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

import update
import update_bundle as bundle


class UpdateTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.store = self.root / 'updates'
        self.save = self.root / 'formal-saves' / 'slot1'
        self.save.parent.mkdir()
        self.save.write_bytes(b'leave this alone')
        self.private = Ed25519PrivateKey.generate()
        self.public = self.private.public_key()
        self.first = self.root / 'one.zip'
        self.source = self.root / 'one'
        self.name = 'formal_data/text/测试.json'
        (self.source / self.name).parent.mkdir(parents=True)
        (self.source / self.name).write_bytes(b'{"text":"a"}')
        (self.source / 'WinglessStory.wdb').write_bytes(b'example only')
        self.m = bundle.pack(self.source, self.first, self.private, 'all', 1)

    def tearDown(self):
        self.assertEqual(self.save.read_bytes(), b'leave this alone')

    def install(self, archive):
        return update.install(archive, self.public, 'linux', self.store)

    def rollback(self):
        return update.rollback(self.public, 'linux', self.store)

    def state(self):
        return bundle.decode((self.store / 'state.json').read_bytes())

    def active(self):
        return self.store / 'versions' / self.state()['active']

    def delta(self):
        source, archive = self.root / 'two', self.root / 'two.zip'
        shutil.copytree(self.source, source)
        (source / self.name).write_bytes(b'{"text":"b"}')
        return archive, bundle.pack(source, archive, self.private, 'linux', 2, self.source, 1)

    def edited(self, transform, compression=zipfile.ZIP_STORED):
        path = self.root / 'invalid.zip'
        with zipfile.ZipFile(self.first) as src:
            rows = [(name, src.read(name)) for name in src.namelist()]
        with zipfile.ZipFile(path, 'w', compression=compression) as dst:
            for name, data in transform(rows):
                dst.writestr(name, data)
        return path

    def test_incremental_and_rollback(self):
        for platform in bundle.PLATFORMS:
            self.assertEqual(update.verify(self.first, self.public, platform, 0), self.m)
        self.install(self.first)
        old = self.active()
        pointer = self.store / update.STATE
        state = self.state()
        for change in ({'previous': None}, {'highest': 2}):
            invalid = bundle.encode(dict(state, **change))
            pointer.write_bytes(invalid)
            with self.assertRaisesRegex(ValueError, 'invalid version state'):
                update.get_state(self.public, 'linux', self.store)
            self.assertEqual(pointer.read_bytes(), invalid)
        pointer.write_bytes(bundle.encode(state))
        archive, m = self.delta()
        with zipfile.ZipFile(archive) as z:
            self.assertNotIn('data/WinglessStory.wdb', z.namelist())
        self.assertEqual(update.verify(archive, self.public, 'linux', 1, old), m)
        self.install(archive)
        self.assertEqual((self.active() / self.name).read_bytes(), b'{"text":"b"}')
        self.assertFalse((self.active() / 'WinglessStory.wdb').samefile(old / 'WinglessStory.wdb'))
        self.assertEqual(self.rollback(), 1)
        self.assertEqual(old, self.active())
        self.assertEqual(self.state()['highest'], 2)
        with self.assertRaises(ValueError):
            self.install(archive)
        with self.assertRaises(ValueError):
            self.rollback()

    def test_return_to_bundled_and_skip_versions(self):
        self.install(self.first)
        self.assertEqual(self.rollback(), 0)
        next_zip = self.root / 'five.zip'
        bundle.pack(self.source, next_zip, self.private, 'android', 5)
        update.install(next_zip, self.public, 'android', self.root / 'other')
        with self.assertRaises(ValueError):
            self.install(next_zip)
        with self.assertRaises(ValueError):
            update.install(next_zip, self.public, 'android', self.store)

    def test_base_version_and_base_bytes(self):
        archive, _ = self.delta()
        with self.assertRaises(ValueError):
            self.install(archive)
        self.install(self.first)
        old = self.active()
        (old / 'WinglessStory.wdb').write_bytes(b'wrong bytes!')
        with self.assertRaises(bundle.InvalidBaseFile):
            self.install(archive)
        (old / 'WinglessStory.wdb').unlink()
        with self.assertRaises(bundle.MissingBaseFile):
            self.install(archive)
        self.assertEqual(self.active(), old)
        self.assertEqual(list(old.parent.iterdir()), [old])

    def test_from_bundled_and_missing_copy(self):
        archive = self.root / 'bundled.zip'
        bundle.pack(self.source, archive, self.private, 'all', 3, self.source, 0)
        with self.assertRaises(ValueError):
            self.install(archive)
        update.install(archive, self.public, 'ios', self.root / 'ios', self.source)
        self.assertEqual(update.rollback(self.public, 'ios', self.root / 'ios'), 0)
        (self.source / 'WinglessStory.wdb').unlink()
        with self.assertRaises(FileNotFoundError):
            update.install(archive, self.public, 'linux', self.store, self.source)
        self.assertEqual(self.state()['active'], 'bundled')

    def test_rollback_authenticates_old_snapshot(self):
        self.install(self.first)
        old = self.active()
        self.install(self.delta()[0])
        current = self.state()
        (old / self.name).write_bytes(b'changed')
        with self.assertRaises(ValueError):
            self.rollback()
        self.assertEqual(self.state(), current)
        self.assertNotEqual(self.active(), old)

    def test_full_repair_keeps_last_intact_snapshot(self):
        self.install(self.first)
        good = self.active()
        self.install(self.delta()[0])
        broken = self.active()
        (broken / self.name).unlink()
        repair = self.root / 'repair.zip'
        bundle.pack(self.source, repair, self.private, 'linux', 3)
        self.install(repair)
        self.assertEqual(self.state()['previous'], good.name)
        self.assertTrue(broken.is_dir())
        self.assertEqual(self.rollback(), 1)
        self.assertEqual(self.active(), good)
        self.assertEqual(self.state()['highest'], 3)
        with self.assertRaisesRegex(bundle.VersionMismatch, 'highest accepted build is 3'):
            self.install(repair)

    def test_repair_keeps_bundled_if_both_recovery_trees_are_broken(self):
        self.install(self.first)
        prior = self.active()
        self.install(self.delta()[0])
        (prior / 'WinglessStory.wdb').write_bytes(b'bad')
        (self.active() / bundle.SIGNATURE).write_bytes(bytes(64))
        repair = self.root / 'repair.zip'
        bundle.pack(self.source, repair, self.private, 'all', 3)
        self.install(repair)
        self.assertEqual(self.state()['previous'], update.BUNDLED)
        self.assertEqual(self.rollback(), 0)
        self.assertEqual(self.state()['highest'], 3)

    def test_delta_checks_replaced_files_and_reuses_only_verified_base_hashes(self):
        self.install(self.first)
        archive, _ = self.delta()
        (self.active() / self.name).write_bytes(b'{"text":"x"}')
        with patch.object(bundle, 'fingerprint', wraps=bundle.fingerprint) as hashed:
            self.install(archive)
        checked = [c.args[0].name for c in hashed.call_args_list]
        self.assertEqual(checked, [Path(self.name).name])
        self.assertEqual(self.state()['previous'], update.BUNDLED)
        self.assertEqual((self.active() / self.name).read_bytes(), b'{"text":"b"}')

    def test_cancel_during_recovery_scan_and_transient_error_keep_state(self):
        self.install(self.first)
        old = self.state()
        second = self.root / 'repair.zip'
        bundle.pack(self.source, second, self.private, 'linux', 2)
        for exc in (CancelledError(), PermissionError('busy')):
            with self.subTest(exc=exc), patch.object(bundle, 'fingerprint', side_effect=exc):
                with self.assertRaises(type(exc)):
                    self.install(second)
            self.assertEqual(self.state(), old)
            self.assertEqual(list((self.store / 'versions').iterdir()), [self.active()])

    def test_distinguish_wrong_base_from_replay(self):
        archive, _ = self.delta()
        with self.assertRaises(bundle.VersionMismatch) as caught:
            self.install(archive)
        self.assertFalse(caught.exception.replay)
        self.assertEqual((caught.exception.current, caught.exception.required), (0, 1))
        self.install(self.first)
        with self.assertRaises(bundle.VersionMismatch) as caught:
            self.install(self.first)
        self.assertTrue(caught.exception.replay)
        self.assertEqual(caught.exception.highest, 1)

    def test_missing_wrong_and_forged_signatures(self):
        with self.assertRaises(InvalidSignature):
            update.verify(self.first, Ed25519PrivateKey.generate().public_key(), 'linux', 0)
        with self.assertRaises(ValueError):
            self.install(self.edited(lambda rows: rows[:1] + rows[2:]))
        with self.assertRaises(InvalidSignature):
            self.install(self.edited(lambda rows: [(rows[0][0], rows[0][1] + b' ')] + rows[1:]))
        self.assertEqual(self.state()['active'], 'bundled')

    def test_disallow_paths_and_code_even_when_signed(self):
        for bad in ('../file', '/tmp/file', 'C:/tmp/file', 'formal_data/../file.json',
                    'formal_data//bad.txt', 'formal_data/bad\\name.txt', 'formal_data/con.txt',
                    'formal_data/COM1 .json', 'formal_data/x:y.json', 'formal_data/x . /a.json',
                    'formal_data/.hidden.txt', 'formal-saves/file.json', 'formal_data/x.gd',
                    'prelude-source/a.gd', 'Wingless.pck', 'Wingless.exe', 'a.dll',
                    'formal_data/text/测试.JSON', 'formal_data/Text/other.json'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                m = dict(self.m, files={**self.m['files'], bad: self.m['files'][self.name]})
                raw = bundle.encode(m)
                bundle.authenticate(raw, self.private.sign(raw), self.public, 'linux')

    def test_schema_and_limits(self):
        for change in (dict(game='Other'), dict(schema=True), dict(abi=2), dict(build=True),
                       dict(from_build=2), dict(build=-1), dict(postinstall='ignored'),
                       dict(files={self.name: [bundle.MAX_FILE + 1, 'a' * 64, 'zip']})):
            with self.subTest(change=change), self.assertRaises(ValueError):
                bundle.validate(dict(self.m, **change))
        with self.assertRaises(ValueError):
            bundle.decode(b'{"game":"A","game":"B"}\n')
        with patch.object(bundle, 'MAX_TOTAL', 15), self.assertRaises(ValueError):
            bundle.validate(self.m)
        with patch.object(bundle, 'MAX_FILES', 1), self.assertRaises(ValueError):
            bundle.validate(self.m)

    def test_zip_directory_and_payload(self):
        link = zipfile.ZipInfo('data/' + self.name)
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        with warnings.catch_warnings():
            warnings.simplefilter('ignore', UserWarning)
            for change in (lambda rows: rows + [rows[0]], lambda rows: rows[:-1],
                           lambda rows: rows + [('../extra', b'x')],
                           lambda rows: rows[:-1] + [(link, rows[-1][1])],
                           lambda rows: rows[:-1] + [(rows[-1][0], b'x' * len(rows[-1][1]))]):
                with self.assertRaises(ValueError):
                    self.install(self.edited(change))
        with self.assertRaises(ValueError):
            self.install(self.edited(lambda rows: rows, zipfile.ZIP_DEFLATED))
        with self.assertRaises(ValueError):
            self.install(self.edited(lambda rows: rows + [('bomb', b'a' * 65536)], zipfile.ZIP_DEFLATED))
        self.assertEqual(self.state()['active'], 'bundled')

    def test_directory_read_is_capped(self):
        data = bytearray(self.first.read_bytes())
        struct.pack_into('<I', data, len(data) - 10, bundle.MAX_DIRECTORY + 1)
        self.first.write_bytes(data)
        with self.assertRaises((ValueError, zipfile.BadZipFile)):
            self.install(self.first)

    def test_preamble_and_nonstore_directory(self):
        self.first.write_bytes(b'unlisted prefix' + self.first.read_bytes())
        with self.assertRaises(ValueError):
            self.install(self.first)
        not_store = self.save.parent
        (not_store / 'state.json').write_bytes(b'{}\n')
        (not_store / 'versions').mkdir()
        before = set(not_store.iterdir())
        with self.assertRaises(ValueError):
            update.get_state(self.public, 'linux', not_store, initialize=True)
        self.assertEqual(set(not_store.iterdir()), before)

    def test_zip64_headers_on_small_data(self):
        (self.source / self.name).write_bytes(b'z' * 81)
        with patch.object(zipfile, 'ZIP64_LIMIT', 32):
            path = self.root / 'zip64.zip'
            bundle.pack(self.source, path, self.private, 'linux', 1)
            delta, _ = self.delta()
        self.assertIn(b'PK\x06\x06', path.read_bytes())
        self.assertIn(b'PK\x06\x06', delta.read_bytes())
        self.install(path)
        choice = update.preview(delta, self.public, 'linux', self.store)
        update.install(delta, self.public, 'linux', self.store, expected=choice)
        self.assertEqual(self.rollback(), 1)
        self.assertEqual((self.active() / self.name).read_bytes(), b'z' * 81)

    def test_symlinks(self):
        link = self.source / 'formal_data' / 'link.txt'
        try:
            link.symlink_to(self.save)
        except OSError:
            self.skipTest('symlink creation unavailable')
        if not os.path.lexists(link):
            self.skipTest('the platform reported success without creating the file link')
        with self.assertRaises(ValueError):
            bundle.pack(self.source, self.root / 'bad.zip', self.private, 'all', 2)
        self.store.symlink_to(self.save.parent, target_is_directory=True)
        if not os.path.lexists(self.store):
            self.skipTest('the platform reported success without creating the directory link')
        with self.assertRaises(ValueError):
            self.install(self.first)

    def test_windows_reparse_points(self):
        # Exercise both reparse checks even on hosts without Windows link privileges.
        real = Path.lstat
        self.store.mkdir()

        def reparse(path):
            attrs = stat.FILE_ATTRIBUTE_REPARSE_POINT
            if path == self.store:
                return SimpleNamespace(st_mode=stat.S_IFDIR, st_file_attributes=attrs)
            if path == self.source / self.name:
                return SimpleNamespace(st_mode=stat.S_IFREG, st_file_attributes=attrs)
            return real(path)

        with patch.object(Path, 'lstat', reparse):
            with self.assertRaisesRegex(ValueError, 'not an ordinary file'):
                bundle.pack(self.source, self.root / 'bad.zip', self.private, 'all', 2)
            with self.assertRaisesRegex(ValueError, 'not an ordinary directory'):
                self.install(self.first)
        self.assertFalse(list(self.store.iterdir()))

    def test_interruptions_and_lock(self):
        self.install(self.first)
        old = self.state()
        archive, _ = self.delta()
        with patch.object(os, 'replace', side_effect=OSError('commit')), self.assertRaises(OSError):
            self.install(archive)
        self.assertEqual(old, self.state())
        with patch.object(shutil, 'disk_usage', return_value=SimpleNamespace(free=0)):
            with self.assertRaises(ValueError):
                self.install(archive)
        with update.store_lock(self.store):
            with self.assertRaises(BlockingIOError):
                self.install(archive)
        self.assertEqual(self.state(), old)
        self.install(archive)

    def test_preview_pins_the_exact_manifest_and_active_build(self):
        args = (self.public, 'linux', self.store)
        choice = update.preview(self.first, *args)
        second = self.root / 'new.zip'
        bundle.pack(self.source, second, self.private, 'linux', 2)
        other = update.preview(second, *args)
        with self.assertRaisesRegex(ValueError, 'selection changed'):
            update.install(second, *args, expected=choice)
        update.install(self.first, *args, expected=choice)
        with self.assertRaisesRegex(ValueError, 'selection changed'):
            update.install(second, *args, expected=other)

    def test_cancel_and_failed_initialization(self):
        with patch.object(os, 'replace', side_effect=OSError('interrupted')), self.assertRaises(OSError):
            self.install(self.first)
        def cancel(_):
            raise CancelledError()
        with self.assertRaises(CancelledError):
            update.install(self.first, self.public, 'linux', self.store, advance=cancel)
        self.assertEqual(self.state()['active'], update.BUNDLED)
        self.assertFalse(list((self.store / 'versions').iterdir()))
        self.install(self.first)
        self.install(self.delta()[0])
        old = self.state()
        with self.assertRaises(CancelledError):
            update.rollback(self.public, 'linux', self.store, advance=cancel)
        self.assertEqual(self.state(), old)

    def test_process_exit_before_commit_releases_lock(self):
        self.install(self.first)
        old = self.state()
        archive, _ = self.delta()
        public = self.root / 'test.pem'
        public.write_bytes(self.public.public_bytes(Encoding.PEM, PublicFormat.SubjectPublicKeyInfo))
        script = """
import os, sys, update, update_bundle
from pathlib import Path
public, archive, store = map(Path, sys.argv[1:])
update.commit = lambda *args: os._exit(77)
update.install(archive, update_bundle.key(public), 'linux', store)
"""
        result = subprocess.run([sys.executable, '-B', '-c', script, public, archive, self.store],
                                cwd=Path(__file__).parent, timeout=10)
        self.assertEqual(result.returncode, 77)
        self.assertEqual(self.state(), old)
        self.install(archive)
        self.assertEqual(self.rollback(), 1)

    def test_commit_cleanup_interruption_preserves_success(self):
        original = os.rmdir
        blocked = []

        def cleanup(path, *args, **kwargs):
            if Path(path).name.startswith(update.PENDING):
                blocked.append(path)
                raise OSError('transient cleanup failure')
            return original(path, *args, **kwargs)

        with patch.object(os, 'rmdir', side_effect=cleanup):
            result = update.install(self.first, self.public, 'linux', self.store, return_state=True)
            self.assertEqual(result, self.state())
            self.assertEqual(update.build_of(result['active']), 1)
            self.assertEqual(self.rollback(), 0)
        self.assertTrue(blocked)
        self.assertEqual(self.state()['highest'], 1)

    def test_first_commit_hard_exit_is_recoverable(self):
        public = self.root / 'test.pem'
        public.write_bytes(self.public.public_bytes(Encoding.PEM, PublicFormat.SubjectPublicKeyInfo))
        script = """
import os, sys, update, update_bundle
from pathlib import Path
public, store = map(Path, sys.argv[1:])
os.replace = lambda *args: os._exit(78)
update.get_state(update_bundle.key(public), 'linux', store, initialize=True)
"""
        result = subprocess.run([sys.executable, '-B', '-c', script, public, self.store],
                                cwd=Path(__file__).parent, timeout=15)
        self.assertEqual(result.returncode, 78)
        self.assertFalse((self.store / update.STATE).exists())
        pending, = self.store.glob(update.PENDING + '*')
        raw = (pending / update.STATE).read_bytes()
        with self.assertRaises(ValueError):
            update.get_state(self.public, 'macos', self.store, initialize=True)
        self.install(self.first)
        self.assertEqual((pending / update.STATE).read_bytes(), raw)
        self.assertEqual(self.rollback(), 0)

    def test_initial_retry_never_adopts_unrelated_files_or_versions(self):
        (self.store / 'versions').mkdir(parents=True)
        (self.store / update.LOCK).touch()
        pending = self.store / 'tmp1234abcd'
        pending.mkdir()
        bad = pending / update.STATE
        for path in (pending / 'user.txt', bad, self.store / 'versions' / 'history'):
            path.write_bytes(b'keep me')
            with self.assertRaises(ValueError):
                self.install(self.first)
            self.assertFalse((self.store / update.STATE).exists())
            self.assertEqual(path.read_bytes(), b'keep me')
            path.unlink()
        bad.write_bytes(b'{"active":"bu')
        self.install(self.first)
        self.assertEqual(bad.read_bytes(), b'{"active":"bu')
        self.assertEqual(self.state()['highest'], 1)


if __name__ == '__main__':
    unittest.main()
