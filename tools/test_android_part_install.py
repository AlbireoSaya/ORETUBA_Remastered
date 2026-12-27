"""Run the Android range importer in a fresh Godot project using invented files."""
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
import zipfile

import android_part_install

TOOLS = Path(__file__).resolve().parent
INSTALLER = TOOLS.parent / 'game/ports/data_install.gd'
MIB = 1024 * 1024


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encode(rows):
    return (json.dumps(rows, ensure_ascii=False, sort_keys=True, separators=(',', ':')) + '\n').encode()


def fixture(entries, headers=True):
    """Give two equal-sized parts misleading ZIP paths. The last starts at offset 0."""
    rows = []
    stream = io.BytesIO()
    if headers:
        stream.write(b'prefix')
        with zipfile.ZipFile(stream, 'w') as archive:
            for i, (name, payload) in enumerate(entries):
                archive.writestr(zipfile.ZipInfo('../save' + str(i)), payload)
                rows.append([name, len(payload), sha(payload), stream.tell() - len(payload)])
        stream.write(b'opaque trailer')
    else:
        for name, payload in entries:
            rows.append([name, len(payload), sha(payload), stream.tell()])
            stream.write(payload)
    return rows, stream.getvalue()


class AndroidPartInstallTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.content = self.base / 'content'
        self.project = self.base / 'project'
        ports = self.project / 'ports'
        ports.mkdir(parents=True)
        (self.project / 'project.godot').write_text('config_version=5\n[application]\nconfig/name="Parts"\n')
        shutil.copy(TOOLS / 'test_android_part_install.gd', self.project / 'test.gd')
        self.data = [
            [('text/一.txt', b'one'), ('first.bin', b'a' * (MIB + 9))],
            [('text/二.txt', b'two'), ('second.bin', b'b' * (MIB + 9))],
            [('last.bin', b'last'), ('text/三.txt', b'three')],
        ]
        self.files = dict(row for group in self.data for row in group)
        checks = {name: len(payload) for name, payload in self.files.items()
                  if name.endswith('.bin') or name == 'text/三.txt'}
        self.plan = dict(format='wingless-data/1', release='beta1', checks=checks)
        self.manifest = ports / 'portable_data.json'
        self.group(self.data)

        # As in android_single.checks(), the offline APK already has its own size table.
        source = INSTALLER.read_text(encoding='utf-8')
        begin = source.index('{', source.index('const BETA_CHECKS := '))
        self.raw = (source[:begin] + json.dumps(checks) + source[source.index('\n}', begin)+2:]).encode()
        self.script = ports / 'data_install.gd'
        self.script.write_bytes(android_part_install.patch(self.raw))

    def group(self, groups):
        self.plan.update(parts=[], volumes=[])
        for i, entries in enumerate(groups):
            rows, data = fixture(entries, headers=i != len(groups)-1)
            (self.base / str(i)).write_bytes(data)
            self.plan['volumes'].append(rows)
            self.plan['parts'].append(dict(url=f'https://example.invalid/data.{i+1:03}?id=1',
                                           bytes=len(data), sha256=sha(data)))
        return self.write_plan()

    def write_plan(self):
        groups = self.plan['volumes']
        rows = sorted(row[:3] for group in groups for row in group)
        self.plan.update(content_sha256=sha(encode(rows)), layout_sha256=sha(encode(groups)))
        self.manifest.write_bytes(encode(self.plan))
        return self.base / ('.content-install-' + self.plan['layout_sha256'][:16])

    def install(self, part, completed, ok=True, pause='', total=3, private=False, issue=''):
        env = dict(os.environ, XDG_DATA_HOME=str(self.base), HOME=str(self.base),
                   APPDATA=str(self.base), LOCALAPPDATA=str(self.base))
        result = subprocess.run([
            os.environ.get('GODOT', 'godot'), '--headless', '--path', self.project,
            '--script', 'res://test.gd', '--', self.base.as_posix(), self.base / str(part), pause,
            'private' if private else 'local',
        ], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=30, env=env)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertNotIn('ERROR:', result.stdout)
        report = json.loads(result.stdout.strip().splitlines()[-1])
        if private:
            self.user = Path(report['user'])
            self.assertIn(self.base.resolve(), self.user.resolve().parents)
        ready = ok and completed == total
        expected = f'data.{completed+1:03}' if completed < total else ''
        self.assertEqual(report['result'], dict(ok=ok, completed=completed, ready=ready, total=total,
                         next_file=expected, error=report['result']['error']))
        self.assertEqual(bool(report['result']['error']), not ok)
        self.assertIn(issue, report['result']['error'])
        self.assertEqual(report['status']['completed'], completed)
        self.assertEqual(report['installed'], ready)
        self.assertEqual(report['status']['ready'], ready)
        return report['progress']

    def test_template(self):
        patched = android_part_install.patch(self.raw)
        self.assertNotIn(b'DirAccess.rename_absolute(', patched)
        self.assertIn(b'parent.rename(stage.get_file(), "content")', patched)
        for bad in (b'', patched, self.raw.replace(b'var header:', b'var old:')):
            with self.assertRaises(ValueError):
                android_part_install.patch(bad)
        for pin in ('', 'A' * 64, 'a' * 63, 'a' * 64 + '\n', b'0' * 64):
            with self.assertRaises(ValueError):
                android_part_install.patch(self.raw, pin)

    def test_receipt_survives_new_urls_and_regrouping_only(self):
        digest = self.plan['content_sha256']
        self.script.write_bytes(android_part_install.patch(self.raw, digest))
        for i in range(3):
            self.install(i, i + 1)
        receipt = self.content / '.wingless-ready'
        self.assertEqual(receipt.read_text(), digest)
        self.plan['parts'][0]['url'] = 'https://mirror.invalid/data.001'
        self.write_plan()
        self.assertFalse(self.install('missing', 3))
        self.group([self.data[0] + self.data[1], self.data[2]])
        self.assertEqual(self.plan['content_sha256'], digest)
        self.assertFalse(self.install('missing', 2, total=2))
        self.script.write_bytes(android_part_install.patch(self.raw))
        self.assertFalse(self.install('missing', 2, total=2))
        # Same filenames and sizes, different data. Neither fast launch nor
        # setup may accept, delete, or overwrite the previous installation.
        self.data[0][0] = ('text/一.txt', b'new')
        stage = self.group(self.data)
        self.assertNotEqual(self.plan['content_sha256'], digest)
        for pin in (None, self.plan['content_sha256']):
            self.script.write_bytes(android_part_install.patch(self.raw, pin))
            self.assertFalse(self.install(0, 0, False, issue='完整离线版覆盖安装'))
        self.assertEqual(receipt.read_text(), digest)
        self.assertEqual((self.content / 'text/一.txt').read_bytes(), b'one')
        self.assertFalse(stage.exists())

    def test_partial_progress_follows_layout(self):
        stage = self.write_plan()
        self.install(0, 1)
        self.plan['parts'][1]['url'] = 'https://mirror.invalid/data.002'
        self.assertEqual(self.write_plan(), stage)
        self.install(1, 2)
        for i in range(3):
            self.assertEqual((stage / f'.volume-{i:03}').read_text(), self.plan['layout_sha256'])
        before = {p: sha(p.read_bytes()) for p in stage.rglob('*') if p.is_file()}
        replacement = self.group([self.data[0] + self.data[1], self.data[2]])
        self.assertNotEqual(replacement, stage)
        self.install(0, 1, total=2)
        self.assertTrue(replacement.is_dir())
        self.install(1, 2, total=2)
        self.assertEqual(before, {p: sha(p.read_bytes()) for p in stage.rglob('*') if p.is_file()})

    def test_private_storage(self):
        for part in range(3):
            self.install(part, part + 1, private=True)
        self.assertFalse(self.content.exists())
        for name, data in self.files.items():
            self.assertEqual((self.user / 'content' / name).read_bytes(), data)

    @unittest.skipUnless(os.name == 'posix', 'requires symlinks')
    def test_private_links(self):
        self.script.write_bytes(android_part_install.patch(self.raw, self.plan['content_sha256']))
        self.install(0, 1, private=True)
        stage = self.user / self.write_plan().name
        cache = self.user / ('.wingless-download-' + self.plan['parts'][1]['sha256'] + '.part')
        cache.symlink_to(self.base / '1')
        self.assertFalse(self.install(1, 1, False, private=True, issue='下载文件缺失'))
        self.assertTrue(cache.is_symlink())
        self.assertEqual(sha(cache.read_bytes()), self.plan['parts'][1]['sha256'])
        cache.unlink()

        def reject_link(path):
            # Every target is genuine. Only the link makes this install unsafe.
            with self.subTest(link=path.name):
                target = path.rename(self.base / 'protected')
                path.symlink_to(target, target_is_directory=target.is_dir())
                self.assertFalse(self.install(1, 0, False, private=True))
                self.assertTrue(path.is_symlink())
                path.unlink()
                target.rename(path)

        reject_link(stage)
        reject_link(stage / '.volume-000')
        self.install(1, 2, private=True)
        self.install(2, 3, private=True)
        content = self.user / 'content'
        for path in (content, content / '.wingless-ready', content / 'first.bin', content / 'text'):
            reject_link(path)
        self.assertFalse(self.install(1, 3, private=True))

    def test_order_pause_and_publish(self):
        stage = self.write_plan()
        first = (self.base / '0').read_bytes()
        self.assertEqual(len(first), (self.base / '1').stat().st_size)
        self.install(1, 0, False)
        for data in (first[:-1], first + b'x'):
            (self.base / 'wrong').write_bytes(data)
            self.assertFalse(self.install('wrong', 0, False))
        self.assertFalse(self.content.exists())
        paused = self.install(0, 0, False, 'copy')
        self.assertEqual(paused['copy'], [MIB + 3, MIB + 12])
        self.assertEqual((stage / 'text/一.txt').read_bytes(), b'one')
        self.assertFalse((stage / '.writing').exists())

        # The input filename and bytes beyond the signed ranges do not drive extraction.
        (self.base / 'download').write_bytes(first[:-1] + b'x')
        self.assertEqual(self.install('download', 1)['copy'], [MIB + 12] * 2)
        self.install(0, 1, False)
        self.install(1, 2)
        self.assertIn('verify', self.install(2, 2, False, 'verify'))
        self.assertFalse(self.content.exists())
        extra = stage / '.untracked'
        extra.write_bytes(b'keep')
        self.install(2, 2, False)
        self.assertEqual(extra.read_bytes(), b'keep')
        extra.unlink()
        done = self.install(2, 3)
        self.assertEqual(done['verify'], [sum(map(len, self.files.values()))] * 2)
        self.assertFalse(stage.exists())
        for name, data in self.files.items():
            self.assertEqual((self.content / name).read_bytes(), data)
        self.assertFalse(list(self.base.glob('save*')))
        self.assertFalse(self.install('missing', 3))

    def test_damage_rolls_back_only_to_first_bad_part(self):
        stage = self.write_plan()
        stage.mkdir()
        (stage / '.writing').write_text(self.plan['layout_sha256'][:13])
        self.install(0, 1)
        self.install(1, 2)
        (stage / 'text/二.txt').write_bytes(b'bad')
        self.install(2, 1, False)
        self.assertFalse(self.content.exists())
        # A verified staged file cannot mask damage to the incoming part on a retry.
        good = stage / 'second.bin'
        os.utime(good, (946684800, 946684800))
        stamp = good.stat().st_mtime_ns
        data = bytearray((self.base / '1').read_bytes())
        data[self.plan['volumes'][1][1][3]] ^= 1
        (self.base / 'bad').write_bytes(data)
        self.install('bad', 1, False)
        self.install(1, 2)
        (stage / 'first.bin').unlink()
        self.install(2, 0, False)
        self.install(0, 1)
        self.install(1, 2)
        self.install(2, 3)
        self.assertEqual((self.content / 'second.bin').stat().st_mtime_ns, stamp)
        self.assertEqual((self.content / 'text/二.txt').read_bytes(), b'two')

    def test_reject_malformed_plan(self):
        for field in ('content_sha256', 'layout_sha256'):
            self.manifest.write_bytes(encode(self.plan | {field: '0' * 63}))
            self.install(0, 0, False, total=0)
        self.write_plan()
        self.script.write_bytes(android_part_install.patch(self.raw, '0' * 64))
        self.install(0, 0, False, total=0)
        self.script.write_bytes(android_part_install.patch(self.raw))
        for field, value in [(3, -1), (3, 0.25), (3, 2**63), (3, 0), (3, MIB), (1, 0), (1, 2 * MIB),
                             (2, '0' * 63), (2, 'z' * 64), (0, 'text/一.txt')]:
            with self.subTest(field=field, value=value):
                row = self.plan['volumes'][0][1]
                saved, row[field] = row[field], value
                stage = self.write_plan()
                self.install(0, 0, False, total=0)
                self.assertFalse(stage.exists())
                row[field] = saved
        self.plan['parts'].pop()
        self.write_plan()
        self.install(0, 0, False, total=0)

    def test_protected_paths(self):
        save = self.base / 'save'
        save.write_bytes(b'keep')
        for path in ('../save', 'text/.private', 'text\\save', str(save)):
            self.plan['volumes'][0][0][0] = path
            self.write_plan()
            self.install(0, 0, False)
        self.plan['volumes'][0][0][0] = 'text/一.txt'
        stage = self.write_plan()
        if os.name == 'posix':
            stage.mkdir()
            (stage / '.volume-000').write_text(self.plan['layout_sha256'])
            (stage / 'text').symlink_to(self.base, target_is_directory=True)
            self.install(0, 0, False)
            self.assertFalse((self.base / '一.txt').exists())
            (stage / 'text').unlink()
            self.install(0, 1)
        self.content.mkdir()
        self.install(0, 0, False)
        self.assertEqual(save.read_bytes(), b'keep')


if __name__ == '__main__':
    unittest.main()
