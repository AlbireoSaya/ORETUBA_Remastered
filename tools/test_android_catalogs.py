"""Exercise a release engine using only scripts and metadata.

Set WINGLESS_ANDROID_ENGINE to the unmodified .wba. No SDK or game data needed.
The wide-index fixture relocates the original shared header pool while retaining
every original physical offset, packet size and bank digest.
"""
from compression import zstd
import hashlib
import json
import os
from pathlib import Path
import struct
import sys
import unittest
import zipfile

import android_apk as apk
import android_art as art
import android_catalogs as catalogs
import android_single as single
import android_sound as sound


def _install_index(members, directory):
    count = struct.unpack_from('<I', directory, 12)[0]
    digest = hashlib.sha256(directory).hexdigest()
    members[catalogs.INDEX] = bytes(directory)
    members[catalogs.IDENTITY] = (
        f'extends RefCounted\nconst SIZE := {len(directory)}\nconst COUNT := {count}\n'
        f'const SHA := "{digest}"\n').encode()


def _wide_index(members):
    original, count, groups = sound._directory(members)
    voices = json.loads(zstd.decompress(members[catalogs.VOICES]))
    shift = count * (sound.MOBILE.size - sound.ROW.size)
    start = sound.BASE + count * sound.ROW.size
    directory = bytearray(original[:sound.BASE]) + bytearray(count * sound.MOBILE.size)
    directory.extend(original[start:])
    for group in groups:
        for i, row in group:
            key, offset, length, flag, size, second, patch = row
            kind = flag >> 24
            head = (flag & 0xffffff) + shift
            digest = bytes.fromhex(voices[key.hex()][1]) if kind == 2 else key
            sound.MOBILE.pack_into(directory, sound.BASE + sound.MOBILE.size * i,
                                   key, offset, length, head | kind << 24, size, second,
                                   patch, length, digest)
    members[catalogs.SOUND] = sound._reader(members[catalogs.SOUND])
    _install_index(members, directory)


class AndroidCatalogTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = os.getenv('WINGLESS_ANDROID_ENGINE')
        if not path:
            raise unittest.SkipTest('Set WINGLESS_ANDROID_ENGINE to a release .wba')
        cls.engine = Path(path)
        with zipfile.ZipFile(cls.engine) as z:
            cls.files = apk.data_files(z.read(apk.PLAN))
            cls.original = {key: z.read('assets/' + key) for key in single.SOURCES}
        single.refresh_pins(cls.original)
        cls.mobile = cls.original.copy()
        _wide_index(cls.mobile)
        # Change only serialization, exercising the final table and script pins.
        rows = json.loads(zstd.decompress(cls.mobile[catalogs.ART]))
        art._update_index(cls.mobile, dict(reversed(rows.items())))
        single.refresh_pins(cls.mobile)

    def test_closures(self):
        source, groups = catalogs._read_engine(self.engine)
        for label, fixture in [('original', self.original), ('mobile', self.mobile)]:
            with self.subTest(label=label):
                members = fixture.copy()
                result = catalogs.qualify(self.engine, members, self.files)
                self.assertEqual(result.keys(), catalogs.READERS.keys())
                merged = source | members
                for name, paths in groups.items():
                    chain = '\n'.join(hashlib.sha256(merged[n]).hexdigest() for n in paths)
                    digest = hashlib.sha256(chain.encode()).hexdigest()
                    self.assertEqual(result[name], digest)
                    field = catalogs.READERS[name][-1]
                    self.assertIn(f'const {field} := "{digest}"'.encode(), members[name])
                self.assertIn(b'path == "res://wingless-data/formal_data"', members[catalogs.STAGE])

    def test_unexpected_rewrites(self):
        for name in (catalogs.SOUND, catalogs.IDENTITY, catalogs.PINS, 'fast/archive.gd', catalogs.SCENES):
            with self.subTest(name=name):
                members = self.mobile.copy()
                members[name] = members.get(name, b'') + b' '
                before = members.copy()
                with self.assertRaises(ValueError):
                    catalogs.qualify(self.engine, members, self.files)
                self.assertEqual(members, before)

    def test_wrong_inputs(self):
        files = self.files.copy()
        files['formal_data/执行稿/r07/manifest.json'] = [115287, '0' * 64]
        with self.assertRaisesRegex(ValueError, 'TABLES_SHA256'):
            catalogs.qualify(self.engine, self.mobile.copy(), files)

    def test_repinned_directory(self):
        voices = json.loads(zstd.decompress(self.mobile[catalogs.VOICES]))
        original = self.mobile[catalogs.INDEX]
        count = struct.unpack_from('<I', original, 12)[0]
        pool = sound.BASE + count * sound.MOBILE.size
        first = sound.BASE
        cases = [
            ('sound prefix directory', 64, 1),
            ('inventory', 16, 0),
            ('sound offset', first + 32, 17),
            ('sound header', first + 40, pool - 1),
            ('sound header', first + 40, len(original) - 1),
            ('logical sound identity', first + 64, 0),
        ]
        for error, at, value in cases:
            with self.subTest(error=error, at=at, value=value):
                directory = bytearray(original)
                if at == first + 40:
                    value |= original[first + 43] << 24
                struct.pack_into('<I', directory, at, value)
                members = self.mobile.copy()
                _install_index(members, directory)
                with self.assertRaisesRegex(ValueError, error):
                    catalogs._check_sound(self.original, members, self.files, voices)


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1].endswith('.wba'):
        os.environ['WINGLESS_ANDROID_ENGINE'] = sys.argv.pop(1)
    unittest.main()
