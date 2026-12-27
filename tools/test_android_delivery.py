"""Use a synthetic ZIP, with no SDK, APK signing key or real game files."""
import hashlib
import io
import json
from pathlib import Path
from unittest.mock import patch
import tempfile
import unittest
import zipfile

import android_apk
import android_delivery as delivery
import portable_data


def digest(value):
    return hashlib.sha256(value).hexdigest()


class DeliveryTest(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.src = self.root / 'base.apk'
        self.dest = self.root / 'client.apk'
        self.pieces = self.root / 'parts'
        self.contents = {name: bytes([i + 7]) * (3521 + i)
                         for i, name in enumerate(portable_data.CORE + ('formal_data/目录/示例.txt',))}
        self.files = {k: [len(v), digest(v)] for k, v in self.contents.items()}
        self.create()

    def create(self, *, compressed=False, reverse=False):
        with zipfile.ZipFile(self.src, 'w') as z:
            z.writestr('AndroidManifest.xml', b'fake')
            z.writestr(android_apk.PLAN, portable_data.make_plan(self.files))
            method = zipfile.ZIP_DEFLATED if compressed else zipfile.ZIP_STORED
            for name in sorted(self.contents, reverse=reverse):
                z.writestr(android_apk.DATA + name, self.contents[name], method)
            z.writestr(android_apk.SPARSE, b'index')
        self.pin = digest(self.src.read_bytes())

    def publish(self):
        return delivery.make_delivery(self.src, self.pin, 'beta1-preview2', self.pieces, limit=14000)

    def test_same_bytes_on_phone_and_desktop(self):
        no_write = delivery.make_delivery(self.src, self.pin, 'beta1-preview2', limit=14000)
        plan, report = self.publish()
        self.assertEqual((plan, report), no_write)
        self.assertEqual(json.loads((self.pieces / 'Wingless-Android-parts.json').read_bytes()), report)
        self.assertEqual(report['data_files'], len(self.contents))
        self.assertEqual(report['plan_sha256'], digest(delivery.encode(plan)))
        self.assertEqual(plan['parts'], report['parts'][1:])
        self.assertGreater(len(plan['parts']), 3)
        self.assertEqual(len(plan['parts']), len(plan['volumes']))
        self.assertEqual(sum(p['bytes'] for p in plan['parts']), report['data_download'])
        seen = {}
        for n, (part, rows) in enumerate(zip(plan['parts'], plan['volumes']), 2):
            basename = f'{delivery.NAME}.{n:03d}'
            self.assertEqual(part['url'], delivery.RELEASES + 'beta1-preview2/' + basename)
            raw = (self.pieces / basename).read_bytes()
            self.assertEqual((len(raw), digest(raw)), (part['bytes'], part['sha256']))
            end = 0
            for key, size, pin, offset in rows:
                self.assertGreaterEqual(offset, end)
                end = offset + size
                self.assertLessEqual(end, len(raw))
                self.assertEqual(digest(raw[offset:end]), pin)
                self.assertNotIn(key, seen)
                seen[key] = raw[offset:end]
        self.assertEqual(seen, self.contents)
        self.assertEqual(delivery.join(self.pieces, self.pin, self.dest)['sha256'], self.pin)
        self.assertEqual(self.dest.read_bytes(), self.src.read_bytes())

    def test_preserve_existing(self):
        self.publish()
        with self.assertRaises(FileExistsError):
            self.publish()
        self.dest.write_bytes(b'existing')
        with self.assertRaises(ValueError):
            delivery.join(self.pieces, self.pin, self.dest)
        self.assertEqual(self.dest.read_bytes(), b'existing')

    def test_invalid_digest_and_address(self):
        for tag in ('', '../other', 'tag/asset', 'tag%0d', 'a?x', 'abc#test'):
            with self.assertRaises(ValueError):
                delivery.make_delivery(self.src, self.pin, tag)
        for pin in ('', '0' * 64, self.pin.upper(), '/path'):
            with self.assertRaises(ValueError):
                delivery.make_delivery(self.src, pin, 'v2')
        with self.assertRaises(ValueError):
            delivery.make_delivery(self.src, self.pin, 'v2', limit=1024)

    def test_missing_or_corrupt(self):
        self.publish()
        part = self.pieces / (delivery.NAME + '.003')
        before = part.read_bytes()
        part.write_bytes(b'X' + before[1:])
        with self.assertRaisesRegex(ValueError, 'verification'):
            delivery.join(self.pieces, self.pin, self.dest)
        part.unlink()
        with self.assertRaisesRegex(ValueError, 'consecutive'):
            delivery.join(self.pieces, self.pin, self.dest)
        self.assertFalse(self.dest.exists())

    def test_noncontiguous_and_deflated(self):
        for args in ({'compressed': True}, {'reverse': True}):
            self.create(**args)
            with self.assertRaises(ValueError):
                self.publish()
            self.assertFalse(self.pieces.exists())

    def test_distinguish_content_from_download_and_layout(self):
        first = delivery.make_delivery(self.src, self.pin, 'old', limit=14000)[0]
        mirror = delivery.make_delivery(self.src, self.pin, 'new', limit=14000)[0]
        moved = delivery.make_delivery(self.src, self.pin, 'new', limit=23500)[0]
        self.assertNotEqual(first['parts'], mirror['parts'])
        self.assertEqual(first['content_sha256'], mirror['content_sha256'])
        self.assertEqual(first['layout_sha256'], mirror['layout_sha256'])
        self.assertNotEqual(first['layout_sha256'], moved['layout_sha256'])
        self.assertEqual(first['content_sha256'], moved['content_sha256'])

    def test_light_app_direct_reads(self):
        import android_template
        source, dest = io.BytesIO(), io.BytesIO()
        with zipfile.ZipFile(source, 'w', compression=zipfile.ZIP_DEFLATED) as base:
            base.writestr('AndroidManifest.xml', b'original')
            base.writestr('assets/other.dat', b'keep me compressed')
            for name in sorted(android_apk.SEEK_TABLES):
                base.writestr(name, b'table')
            rows = {key[7:]: (5, hashlib.md5(b'table', usedforsecurity=False).digest())
                    for key in android_apk.SEEK_TABLES}
            base.writestr(android_apk.SPARSE, android_apk.encode_index(rows))
        with patch.object(android_template.android_manifest, 'single_task', return_value=b'adjusted'):
            android_template.prepare_engine(source, dest, direct_reads=True)
        with zipfile.ZipFile(dest) as actual:
            offsets = android_apk.asset_positions(actual)
            self.assertEqual(android_apk.sparse_index(actual.read(android_apk.SPARSE), offsets), rows)
            for name in android_apk.SEEK_TABLES:
                self.assertEqual(actual.getinfo(name).compress_type, zipfile.ZIP_STORED)
                self.assertEqual(offsets[name[7:]] % 4, 0)
                self.assertEqual(actual.read(name), b'table')
            self.assertEqual(actual.getinfo('assets/other.dat').compress_type, zipfile.ZIP_DEFLATED)


if __name__ == '__main__':
    unittest.main()
