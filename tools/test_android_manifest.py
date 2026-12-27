"""Synthetic binary Android XML. No APK, Android SDK or game data needed."""
from struct import pack
import unittest

import android_manifest


def manifest(mode=4, *, activities=1, launches=1, alias_target=9, resource=0x0101001d,
             value_type=0x10, raw=0xffffffff, uri=4, stride=20, copied_padding=None):
    none = 0xffffffff
    strings = ['name', 'launchMode', 'targetActivity', 'android', 'http://schemas.android.com/apk/res/android',
               'manifest', 'application', 'activity', 'activity-alias', 'com.godot.game.GodotApp',
               'com.godot.game.GodotAppLauncher', 'org.godotengine.godot.utils.ProcessPhoenix']

    if copied_padding is not None:
        strings.append('x')

    def chunk(kind, header, body):
        return pack('<HHI', kind, header, 8 + len(body)) + body

    data = offsets = b''
    for text in strings:
        offsets += pack('<I', len(data))
        data += pack('<H', len(text)) + text.encode('utf-16-le') + b'\0\0'
    data += copied_padding or b''
    pool = chunk(1, 28, pack('<5I', len(strings), 0, 0, 28 + len(offsets), 0) + offsets
                 + data + bytes(-len(data) % 4))
    resources = chunk(0x180, 8, pack('<III', 0x01010003, resource, 0x01010202))

    def attr(key, data, kind=3, raw=None, ns=4):
        return pack('<IIIHBBI', ns, key, data if raw is None else raw, 8, 0, kind, data)

    def node(kind, ns, name, extra=b''):
        return chunk(kind, 16, pack('<4I', 1, none, ns, name) + extra)

    def element(name, attrs=b'', children=b''):
        extra = pack('<6H', 20, stride, len(attrs) // 20, 0, 0, 0) + attrs
        return node(0x102, none, name, extra) + children + node(0x103, none, name)

    # A matching enum on an unrelated activity must survive byte for byte.
    other = element(7, attr(0, 11) + attr(1, 4, 0x10, none))
    app = element(7, attr(0, 9) + attr(1, mode, value_type, raw, uri) * launches)
    alias = element(8, attr(0, 10) + attr(2, alias_target))
    tree = element(5, children=element(6, children=other + app * activities + alias))
    return chunk(3, 8, pool + resources + node(0x100, 3, 4) + tree + node(0x101, 3, 4))


class AndroidManifest(unittest.TestCase):
    def test_exporter_aligns_string_pool_after_copying_terminator(self):
        # Different package and version lengths can require a second alignment.
        for tail in (bytes(2), bytes(4)):
            self.assertEqual(android_manifest.single_task(manifest(copied_padding=tail)),
                             manifest(2, copied_padding=tail))
        for tail in (bytes(8), b'\0\0\1\0'):
            with self.assertRaises(ValueError):
                android_manifest.single_task(manifest(copied_padding=tail))

    def test_changes_only_godot_and_is_idempotent(self):
        fixed = manifest(2)
        self.assertEqual(android_manifest.single_task(manifest()), fixed)
        self.assertEqual(android_manifest.single_task(fixed), fixed)

    def test_rejects_ambiguous_or_unexpected_launcher(self):
        for options in (dict(activities=0), dict(activities=2), dict(launches=0), dict(launches=2),
                        dict(mode=1), dict(mode=3), dict(alias_target=11), dict(alias_target=99),
                        dict(raw=9), dict(value_type=0x11), dict(resource=0x0101001e), dict(uri=3)):
            with self.subTest(**options), self.assertRaises(ValueError):
                android_manifest.single_task(manifest(**options))

    def test_invalid_chunk_sizes_and_references(self):
        original = manifest()
        for value in (b'', original[:-1], original + b'junk', manifest(stride=16),
                      original[:12] + bytes(4) + original[16:],
                      original[:36] + b'\xff' * 4 + original[40:],
                      original[:-4] + bytes(4)):
            with self.subTest(length=len(value)), self.assertRaises(ValueError):
                android_manifest.single_task(value)


if __name__ == '__main__':
    unittest.main()
