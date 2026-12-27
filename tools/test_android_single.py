"""Offline packer tests. All inputs generated locally, no SDK or beta1 media needed."""
import hashlib
import io
import json
from contextlib import contextmanager, redirect_stdout
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import android_apk as apk
import android_input as parts
import android_single as single
import portable_data as data


def pin(blob):
    return [len(blob), hashlib.sha256(blob).hexdigest()]


def row(blob):
    return len(blob), hashlib.md5(blob, usedforsecurity=False).digest()


class Base(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.files = {k: bytes([i + 3]) * (i + 1)
                      for i, k in enumerate((*data.CORE, single.SAMPLE_TEXT))}
        self.index = {k: pin(v) for k, v in self.files.items()}


class TemplateCompatibility(Base):
    def test_reject_old_launch_mode_before_packing(self):
        from test_android_manifest import manifest

        for mode in (4, 2):
            engine = io.BytesIO()
            with zipfile.ZipFile(engine, 'w') as z:
                z.writestr('AndroidManifest.xml', manifest(mode))
                z.writestr(single.QA, b'')
                z.writestr('assets/ports/android_bundle.gd', b'')
                z.writestr('assets/' + single.INSTALL, b'installer')
                z.writestr(apk.PLAN, data.make_plan(self.index))
            with patch.object(data, 'inventory', return_value=(self.index, None)):
                if mode == 4:
                    with self.assertRaisesRegex(ValueError, 'android_template.py'):
                        single.load_engine(engine, True)
                else:
                    self.assertEqual(single.load_engine(engine, True), {single.INSTALL: b'installer'})


class SplitZip(Base):
    def setUp(self):
        super().setUp()
        self.first = self.root / parts.FIRST
        inventory = {**self.index, 'Windows.exe': pin(b'ignored')}
        f = self.enterContext(patch.object(data, 'INVENTORY', self.root / 'install.json'))
        f.write_text(json.dumps(inventory), encoding='utf-8')
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w', compression=zipfile.ZIP_DEFLATED) as z:
            for key, blob in [*self.files.items(), ('Windows.exe', b'ignored')]:
                z.writestr(parts.PREFIX + key, blob)
        self.raw = buf.getvalue()
        # Include boundaries inside a local header and end-of-directory record.
        edges = [0, 11, len(self.raw) // 3, len(self.raw) - 4, len(self.raw)]
        pins = []
        for i, (left, right) in enumerate(zip(edges, edges[1:]), 1):
            part = self.raw[left:right]
            self.first.with_suffix(f'.{i:03d}').write_bytes(part)
            pins.append(pin(part))
        self.enterContext(patch.object(parts, 'VOLUMES', pins))
        self.enterContext(patch.object(parts, 'DIRECTORY', pin(self.raw[-200:])))

    def test_cross_boundaries(self):
        self.assertEqual(parts.select(self.root), self.first)
        with parts.Volumes(self.first) as stream:
            self.assertEqual(stream.read(14), self.raw[:14])
            self.assertEqual(stream.seek(-6, 1), 8)
            self.assertEqual(stream.read(), self.raw[8:])
            stream.seek(-13, 2)
            self.assertEqual(stream.read(27), self.raw[-13:])
            self.assertEqual(stream.read(4), b'')
            with self.assertRaises(OSError):
                stream.seek(-1)
        self.assertTrue(all(f.closed for f in stream.streams))

    def test_extract_only_data(self):
        dest = self.root / 'full'
        self.assertEqual(parts.extract(self.first), self.index)
        self.assertEqual(parts.extract(self.first, dest), self.index)
        copied = {p.relative_to(dest).as_posix(): p.read_bytes() for p in dest.rglob('*') if p.is_file()}
        self.assertEqual(copied, self.files)
        self.assertEqual(single.verify_runtime(dest), self.index)
        self.assertEqual(parts.select(dest), dest)
        with self.assertRaises(FileExistsError):
            parts.extract(self.first, dest)
        (dest / single.SAMPLE_TEXT).write_bytes(bytes(len(self.files[single.SAMPLE_TEXT])))
        with self.assertRaises(ValueError):
            single.verify_runtime(dest)

    def test_damaged_and_incomplete_sets(self):
        with patch.object(parts, 'DIRECTORY', pin(b'not a directory')):
            with self.assertRaisesRegex(ValueError, 'central directory'):
                parts.extract(self.first)
        with self.assertRaisesRegex(ValueError, '请选择'):
            parts.extract(self.first.with_suffix('.002'))
        last = self.first.with_suffix('.004')
        last.write_bytes(b'abcd')
        with self.assertRaisesRegex(ValueError, '004'):
            parts.extract(self.first)
        last.unlink()
        with self.assertRaises(FileNotFoundError):
            parts.extract(self.first)

    def test_unexpected_entry(self):
        contents = json.loads(data.INVENTORY.read_bytes())
        del contents['Windows.exe']
        data.INVENTORY.write_text(json.dumps(contents), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'Unexpected beta1'):
            parts.extract(self.first)


class AndroidPackage(Base):
    def setUp(self):
        super().setUp()
        self.base = self.root / 'engine.wba'
        self.output = self.root / 'game.apk'
        self.src = self.root / 'src'
        self.layer = self.root / 'layer'
        self.layer.mkdir()
        for key, blob in self.files.items():
            path = self.src / key
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(blob)
        self.plan = data.make_plan(self.index)
        self.lib = 'lib/arm64-v8a/libsample.so'
        self.script = 'ports/example.gd'
        self.assets = {single.PLAN: self.plan, self.script: b'extends Node\n'}
        self.tables = {'fast/projection.dat': b'example ' * 1024,
                       'motion/events/iris.bin': bytes(range(256)) * 10}
        self.assets.update(self.tables)
        with zipfile.ZipFile(self.base, 'w') as z:
            z.writestr('AndroidManifest.xml', b'example', zipfile.ZIP_DEFLATED)
            z.writestr(self.lib, bytes(257))
            for name, blob in self.assets.items():
                z.writestr('assets/' + name, blob, zipfile.ZIP_DEFLATED)
            z.writestr(apk.SPARSE, apk.encode_index({k: row(v) for k, v in self.assets.items()}))

    def build(self, **kwargs):
        return apk.build(self.base, self.src, self.layer, self.index, self.output, **kwargs)

    def test_installed_paths_offsets_and_alignment(self):
        expected = self.build()
        result = apk.verify(self.output, expected=expected)
        self.assertEqual(result['embedded_files'], len(self.files))
        self.assertEqual(result['embedded_bytes'], sum(map(len, self.files.values())))
        with zipfile.ZipFile(self.output) as z:
            pos = apk.asset_positions(z)
            rows = apk.sparse_index(z.read(apk.SPARSE), pos)
            self.assertEqual(set(rows), set(pos) - {apk.SPARSE[7:]})
            self.assertTrue(all(0 < start < self.output.stat().st_size for start in pos.values()))
            for name, blob in self.files.items():
                key = apk.DATA + name
                z.fp.seek(pos[key[7:]])
                self.assertEqual(z.fp.read(len(blob)), blob)
                self.assertEqual(rows[key[7:]], row(blob))
            lib = z.getinfo(self.lib)
            z.fp.seek(lib.header_offset + 26)
            n, extra = struct.unpack('<HH', z.fp.read(4))
            self.assertEqual((lib.header_offset + 30 + n + extra) % 16384, 0)
            self.assertTrue(all(i.extract_version < 45 for i in z.infolist()))

    def test_seek_tables_remain_byte_addressable(self):
        expected = self.build()
        apk.verify(self.output, expected=expected)
        with zipfile.ZipFile(self.output) as z:
            positions = apk.asset_positions(z)
            for name, blob in self.tables.items():
                self.assertEqual(z.getinfo('assets/' + name).compress_type, zipfile.ZIP_STORED)
                self.assertEqual(positions[name] % 4, 0)
                z.fp.seek(positions[name] + 1234)
                self.assertEqual(z.fp.read(32), blob[1234:1266])
            self.assertEqual(z.getinfo('assets/' + self.script).compress_type, zipfile.ZIP_DEFLATED)
        # A packer that kept the template methods must fail independent verification.
        self.output.unlink()
        with patch.object(apk, 'SEEK_TABLES', frozenset()):
            self.build()
        with self.assertRaisesRegex(ValueError, 'Compressed seek table'):
            apk.verify(self.output)

    def test_overlay_and_index_replacement(self):
        name, blob = data.CORE[0], b'new payload'
        (self.layer / name).write_bytes(blob)
        self.index[name] = pin(blob)
        with self.assertRaisesRegex(ValueError, 'plan differs'):
            self.build()
        updated = {single.PLAN: data.make_plan(self.index), self.script: b'extends Control\n'}
        expected = self.build(updates=updated)
        apk.verify(self.output, expected=expected)
        with zipfile.ZipFile(self.output) as z:
            self.assertEqual(z.read(apk.DATA + name), blob)
            self.assertEqual(z.read('assets/' + self.script), updated[self.script])
        self.assertEqual((self.src / name).read_bytes(), self.files[name])
        expected[self.lib] = (2, '')
        with self.assertRaisesRegex(ValueError, 'Signed file mismatch'):
            apk.verify(self.output, expected=expected)

    def test_truncated_and_corrupt_inputs(self):
        path = self.src / single.SAMPLE_TEXT
        path.write_bytes(b'')
        with self.assertRaises(ValueError):
            self.build()
        path.write_bytes(bytes(len(self.files[single.SAMPLE_TEXT])))
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            self.build()
        with self.assertRaisesRegex(ValueError, 'Truncated'):
            apk.transfer(io.BytesIO(b'a'), None, 'example', 2)
        with self.assertRaisesRegex(ValueError, 'grew'):
            apk.transfer(io.BytesIO(b'ab'), None, 'example', 1)

    def test_budget_and_no_overwrite(self):
        old_limit = zipfile.ZIP64_LIMIT
        with self.assertRaisesRegex(ValueError, '超出目标'):
            self.build(budget=1024)
        self.assertEqual(old_limit, zipfile.ZIP64_LIMIT)
        dest = self.root / 'existing.apk'
        dest.write_bytes(b'original')
        with self.assertRaises(FileExistsError):
            single.publish(self.base, dest)
        self.assertEqual(dest.read_bytes(), b'original')
        fallback = self.root / 'copy.apk'
        with patch('os.link', side_effect=OSError('different volume')):
            single.publish(self.base, fallback)
        self.assertEqual(fallback.read_bytes(), self.base.read_bytes())

    def test_failed_publish_removes_only_its_own_copy(self):
        dest = self.root / 'copy.apk'
        original_open = Path.open

        @contextmanager
        def late_error(path):
            with original_open(path, 'xb') as target:
                yield target
            raise OSError('delayed write error')

        def open_file(path, mode):
            return late_error(path) if path == dest else original_open(path, mode)

        with patch('os.link', side_effect=OSError('different volume')):
            with patch.object(Path, 'open', open_file), self.assertRaisesRegex(OSError, 'delayed'):
                single.publish(self.base, dest)
            self.assertFalse(dest.exists())
            with patch('os.fsync', side_effect=OSError('disk full')), self.assertRaisesRegex(OSError, 'disk full'):
                single.publish(self.base, dest)
            self.assertFalse(dest.exists())
            dest.write_bytes(b'previous')
            with self.assertRaises(FileExistsError):
                single.publish(self.base, dest)
            self.assertEqual(dest.read_bytes(), b'previous')

    def test_missing_signed_payload_and_bad_paths(self):
        with self.assertRaisesRegex(ValueError, 'Unknown replacement'):
            self.build(updates={'secrets.gd': b'unexpected'})
        for path in ('a/../b', '/absolute', 'private.P12', 'secret.jks', 'a\\b'):
            with self.subTest(path=path), self.assertRaises(ValueError):
                apk.check_name(path)
        self.build()
        with self.output.open('ab') as target:
            target.write(b'junk')
        with self.assertRaisesRegex(ValueError, 'ZIP32'):
            apk.verify(self.output)

    def test_unsigned_offsets_above_two_gib(self):
        rows = {'目录/尾部.dat': row(b'foo')}
        pos = {next(iter(rows)): 3_795_000_000}
        raw = apk.encode_index(rows, pos)
        self.assertEqual(apk.sparse_index(raw, pos), rows)
        for malformed in (raw[:45], raw[:-1], raw + b'X', apk.encode_index(rows)):
            with self.subTest(length=len(malformed)), self.assertRaises(ValueError):
                apk.sparse_index(malformed, pos)
        with self.assertRaises(ValueError):
            apk.encode_index({'../bad': row(b'abc')})

    def test_synthetic_signed_pipeline(self):
        args = single.parser().parse_args(['--sample', '--template', str(self.base),
                                          '--output', str(self.output), '--debug-keystore', 'unused'])
        # Keep the real aligner and verifier, substitute just SDK and media generation.
        def fixtures(root):
            root.mkdir()
            for name, blob in self.files.items():
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(blob)
            return self.index

        def signer(src, path, _args):
            path.write_bytes(src.read_bytes())

        with (patch.object(single, 'load_engine', return_value=self.assets.copy()),
              patch.object(single, 'sample_files', side_effect=fixtures),
              patch.object(single, 'checks'), patch.object(single, 'sign', side_effect=signer)):
            report = single.build(args)
            self.assertEqual(report['sha256'], single.digest(self.output))
            self.assertEqual(report['template_sha256'], single.digest(self.base))
            self.assertEqual(report['plan_sha256'], hashlib.sha256(self.plan).hexdigest())
            self.assertEqual(report['embedded_files'], len(self.index))
            with self.assertRaisesRegex(ValueError, '不存在'):
                single.build(args)
        self.assertFalse(list(self.root.glob('.wingless-android-*')))

    def test_verify_trusted_release(self):
        self.build()
        actual = single.digest(self.output)
        opts = ['android_single.py', '--verify', str(self.output), '--expected-sha256']
        with patch.object(single, 'signer') as signer:
            with patch('sys.argv', [*opts, '0' * 64]), self.assertRaisesRegex(ValueError, 'SHA-256'):
                single.main()
            signer.assert_not_called()
            out = io.StringIO()
            with patch('sys.argv', [*opts, actual.upper()]), redirect_stdout(out):
                single.main()
            signer.assert_called_once()
        result = json.loads(out.getvalue())
        self.assertFalse(result['sample'])
        self.assertEqual(result['plan_sha256'], hashlib.sha256(self.plan).hexdigest())

    def test_runtime_progress_waits_for_the_final_hash(self):
        with (patch.object(data, 'inventory', return_value=(self.index, None)),
              patch.object(single, 'log') as emit):
            self.assertEqual(single.verify_runtime(self.src), self.index)
        completed = [entry.args[0] for entry in emit.call_args_list if '100%' in entry.args[0]]
        self.assertEqual(completed, [f'校验 beta1 文件 {len(self.index)}/{len(self.index)}   100%'])


if __name__ == '__main__':
    unittest.main()
