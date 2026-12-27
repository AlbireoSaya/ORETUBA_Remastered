"""Exercise the Android art overlay with synthetic pixels and an isolated Godot reader."""
from compression import zstd
import ctypes as ct
import hashlib
import json
import os
from pathlib import Path
import random
import re
import shutil
import struct
import subprocess
import tempfile
import unittest
from unittest import mock

import android_art as art
import portable_data


def _pin(buf):
    return [len(buf), hashlib.sha256(buf).hexdigest()]


def _idx(obj):
    return zstd.compress(json.dumps(obj, separators=(',', ':')).encode())


def _lossless(codec, pixels, w, h, channels):
    encode = getattr(codec.lib, 'WebPEncodeLosslessRGBA' if channels == 4 else 'WebPEncodeLosslessRGB')
    encode.argtypes = [ct.c_char_p, ct.c_int, ct.c_int, ct.c_int, ct.POINTER(ct.c_void_p)]
    encode.restype = ct.c_size_t
    dst = ct.c_void_p()
    try:
        size = encode(pixels, w, h, w * channels, ct.byref(dst))
        if not size:
            raise ValueError('Could not encode synthetic fixture')
        return ct.string_at(dst, size)
    finally:
        codec.lib.WebPFree(dst)


def _packet(codec, pixels, w, h, channels, count):
    parts = []
    for i in range(count):
        a, b = h * i // count, h * (i + 1) // count
        data = pixels[w * a * channels:w * b * channels]
        parts.append(_lossless(codec, data, w, b - a, channels))
    return (struct.pack('<4s4H', b'WFB1', w, h, channels, count)
            + struct.pack(f'<{count}I', *map(len, parts)) + b''.join(parts))


class AndroidArtTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.codec = art._WebP()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.src = Path(tmp.name) / 'runtime'
        self.out = Path(tmp.name) / 'overlay'
        self.files = {}
        self.rows = {}
        self.members = {'fast/pins.gd': b'caller-owned'}

    def add_file(self, rel, blob):
        path = self.src / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(blob)
        self.files[rel] = _pin(blob)

    def add_picture(self, n, *, channels=3, dims=(97, 87), bands=6, donor='', slots=None,
                    pixels=None, folder=0):
        key = hashlib.sha256(str(n).encode()).hexdigest()
        w, h = dims
        pixels = pixels or random.Random(n).randbytes(w * h * channels)
        stem = f'formal_data/{art._FOLDERS[folder]}/objects/{key[:2]}/{key}'
        name = stem + ('.wfi' if bands else '.webp')
        data = (_packet(self.codec, pixels, w, h, channels, bands) if bands
                else _lossless(self.codec, pixels, w, h, channels))
        self.add_file(name, data)
        canvas = self.rows[donor][1:3] if donor else [w, h]
        row = [10000 + n, *canvas, channels - 3, *_pin(data), donor, slots or [], folder]
        if bands:
            row.append([w, h, bands])
        self.rows[key] = row
        return key, name, pixels

    def convert(self, quality=80):
        self.members['fast/art.idx'] = _idx(self.rows)
        return art.convert(self.src, self.out, self.members, self.files, quality=quality)

    def test_roundtrip(self):
        a, path, _ = self.add_picture(1)
        b, other, rgba = self.add_picture(2, channels=4, bands=8, folder=2)
        c, untouched, _ = self.add_picture(3, bands=0, folder=1)
        old = self.files.copy()
        stats = self.convert(72)
        self.assertEqual((stats['converted'], stats['kept'], stats['quality']), (2, 0, 72))
        self.assertEqual(stats['before'], old[path][0] + old[other][0])
        self.assertEqual(stats['saved'], stats['before'] - stats['after'])
        self.assertGreater(stats['saved'], 0)
        self.assertEqual(self.members['fast/pins.gd'], b'caller-owned')
        table, remaining = art._read_index(self.members['fast/art.idx'], self.files)
        self.assertFalse(remaining)
        self.assertEqual(table[c], self.rows[c])
        self.assertFalse((self.out / untouched).exists())
        self.assertEqual(self.files[untouched], old[untouched])
        for k, name in ((a, path), (b, other)):
            rel = name[:-4] + '.webp'
            self.assertNotIn(name, self.files)
            data = (self.out / rel).read_bytes()
            self.assertEqual(table[k][:4], self.rows[k][:4])
            self.assertEqual(table[k][4:6], _pin(data))
            self.assertEqual(self.files[rel], _pin(data))
            self.assertEqual(_pin((self.src / name).read_bytes()), old[name])
            self.assertFalse((self.src / rel).exists())
        decoded = bytearray(len(rgba))
        self.codec.decode((self.out / (other[:-4] + '.webp')).read_bytes(), decoded, 0, 97, 87, 4)
        self.assertEqual(decoded[3::4], rgba[3::4])
        repeated = art.convert(self.src, self.out, self.members, self.files)
        self.assertEqual(repeated['converted'], 0)

    def patch_fixture(self):
        base, path, pixels = self.add_picture(7, channels=4)
        slots = [0, 0, 21, 39, 3, 2, 21, 0, 22, 39, 28, 17]
        patch, other, color = self.add_picture(8, channels=4, dims=(43, 39),
                                               donor=base, slots=slots, bands=2)
        return base, path, pixels, patch, other, color

    def test_patch_and_donor(self):
        base, _, _, patch, _, alpha = self.patch_fixture()
        self.assertEqual(self.convert()['converted'], 2)
        table, _ = art._read_index(self.members['fast/art.idx'], self.files)
        self.assertEqual(table[patch][6], base)
        self.assertEqual(table[patch][6:9], self.rows[patch][6:9])
        self.assertEqual(table[patch][1:3], [97, 87])
        decoded = bytearray(len(alpha))
        rel = next(p for p in self.files if patch in p)
        self.codec.decode((self.out / rel).read_bytes(), decoded, 0, 43, 39, 4)
        self.assertEqual(decoded[3::4], alpha[3::4])

    def test_pixel_checks_keep_originals_and_donor(self):
        base, _, _, patch, _, _ = self.patch_fixture()
        key, _, _ = self.add_picture(9)
        self.add_file(art._TITLE, json.dumps({'bindings': {'item': {'part': {'sha256': patch}}}}).encode())
        alias = {'relation': 'pixel_equal', 'target_sha256': key}
        self.add_file(art._ALIASES, json.dumps({'aliases': [alias]}).encode())
        prior = self.files.copy()
        report = self.convert()
        self.assertEqual((report['protected'], report['kept'], report['saved']), (3, 3, 0))
        self.assertEqual(self.files, prior)
        self.assertEqual(self.members['fast/art.idx'], _idx(self.rows))
        self.assertFalse(self.out.exists())
        mask = {base: [0, 800, 600, 0, 0, '', '', [], 0], patch: [0, 800, 600, 0, 0, '', '', [], 1]}
        self.assertEqual(art._preserve(self.src, {}, mask), {base})

    def test_no_gain(self):
        checker = bytes(255 * ((x + y) % 2) for y in range(96) for x in range(96) for _ in range(3))
        self.add_picture(5, pixels=checker, dims=(96, 96), bands=2)
        prior = self.files.copy()
        report = self.convert(100)
        self.assertEqual((report['kept'], report['protected'], report['saved']), (1, 0, 0))
        self.assertEqual(self.files, prior)
        self.assertEqual(self.members['fast/art.idx'], _idx(self.rows))
        self.assertFalse(self.out.exists())

    def test_tampering_and_rollback(self):
        self.add_picture(10)
        key, name, _ = self.add_picture(11)
        data = (self.src / name).read_bytes()
        (self.src / name).write_bytes(b'!' + data[1:])
        with self.assertRaisesRegex(ValueError, 'Unexpected source'):
            self.convert()
        for bad in [b'x', b'?' + data[1:], data[:-1], data + b'x',
                    data[:8] + b'\x04' + data[9:], data[:36] + b'BAD!' + data[40:]]:
            self.add_file(name, bad)
            self.rows[key][4:6] = _pin(bad)
            prior = self.files.copy()
            with self.assertRaisesRegex(ValueError, 'WFI'):
                self.convert()
            self.assertEqual(self.files, prior)
            self.assertEqual(self.members['fast/art.idx'], _idx(self.rows))
            self.assertFalse(list(self.out.rglob('*.webp')))

    def test_reject_changed_alpha(self):
        self.add_picture(12, channels=4)
        encode = art._WebP.encode
        def break_alpha(codec, pixels, w, h, channels, quality):
            copy = pixels[:]
            copy[3] ^= 255
            return encode(codec, copy, w, h, channels, quality)

        with mock.patch.object(art._WebP, 'encode', break_alpha):
            with self.assertRaisesRegex(ValueError, 'changed alpha'):
                self.convert()

    def test_duplicate_bytes_keys_and_existing_output(self):
        _, first, pixels = self.add_picture(1)
        _, second, _ = self.add_picture(2, pixels=pixels)
        self.assertEqual(self.files[first], self.files[second])
        target = self.out / (second[:-4] + '.webp')
        target.parent.mkdir(parents=True)
        target.write_bytes(b'untouched')
        with self.assertRaises(FileExistsError):
            self.convert()
        self.assertEqual(target.read_bytes(), b'untouched')
        self.assertFalse((self.out / (first[:-4] + '.webp')).exists())
        target.unlink()
        self.assertEqual(self.convert()['converted'], 2)
        self.assertEqual((self.out / (first[:-4] + '.webp')).read_bytes(), target.read_bytes())
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            art._read_index(zstd.compress(b'{"a":[],"a":[]}'), {})

    def test_bad_layout_and_quality(self):
        _, _, _, patch, _, _ = self.patch_fixture()
        self.rows[patch][7][4] = 88
        with self.assertRaisesRegex(ValueError, 'patch rectangle'):
            self.convert()
        for quality in [False, 70.5, -1, 101]:
            with self.assertRaisesRegex(ValueError, 'quality'):
                self.convert(quality)
        with self.assertRaisesRegex(ValueError, 'disjoint'):
            art.convert(self.src, self.src / 'unsafe', self.members, self.files)

    @unittest.skipUnless(shutil.which('godot'), 'Godot is unavailable')
    def test_godot_reader(self):
        # Load the shipping GDScript against a tiny private fixture. No real
        # index, picture, story, sound or player data is read by this test.
        base, _, pixels, key, name, patch = self.patch_fixture()
        checker = bytes(255 * ((x + y) % 2) for y in range(96) for x in range(96) for _ in range(3))
        _, wfi, _ = self.add_picture(5, pixels=checker, dims=(96, 96), bands=2)
        self.assertEqual(self.convert(100)['converted'], 2)
        expected = bytearray(pixels[3::4])
        for u, v, w, h, x, y in art.batched(self.rows[key][7], 6):
            for i in range(h):
                at = (y + i) * 97 + x
                off = ((v + i) * 43 + u) * 4 + 3
                expected[at:at + w] = patch[off:off + 4 * w:4]

        fast = self.out / 'fast'
        fast.mkdir()
        game = Path(portable_data.__file__).resolve().parents[1] / 'game'
        for script in ('art', 'archive', 'sound', 'sound_identity', 'data', 'integrity', 'scale', 'pressure'):
            shutil.copyfile(game / 'fast' / (script + '.gd'), fast / (script + '.gd'))
        (fast / 'sound.idx').write_bytes(b'fixture')
        tables = {}
        for k in ('art', 'documents', 'archive', 'voices', 'waves'):
            data = self.members['fast/art.idx'] if k == 'art' else _idx({})
            raw = zstd.decompress(data)
            tables[k] = [*_pin(data), len(raw), len(json.loads(raw))]
            (fast / (k + '.idx')).write_bytes(data)
        (fast / 'pins.gd').write_text('extends RefCounted\nconst TABLES := ' + json.dumps(tables) + '\n')
        (self.out / wfi).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(self.src / wfi, self.out / wfi)
        (self.out / 'project.godot').write_text('config_version=5\n[threading]\nworker_pool/max_threads=2\n')
        (self.out / 'test.gd').write_text(f'''extends SceneTree
const Art := preload("res://fast/art.gd")
func _initialize():
    var path := "res://{name[:-4]}.png"
    var ok: bool = Art.source_sha(path) == "{key}" and Art.info(path)[6] == "{base}"
    var image := Art.decode(path)
    if not ok or image == null or image.get_size() != Vector2i(97, 87):
        quit(1)
        return
    var pixels := image.get_data()
    var alpha := PackedByteArray()
    for i in range(3, pixels.size(), 4):
        alpha.append(pixels[i])
    var original := Art.decode("res://{wfi[:-4]}.png")
    if Art.Data.sha(alpha) != "{_pin(expected)[1]}" or original == null or original.get_size() != Vector2i(96, 96):
        quit(2)
        return
    print("art overlay OK")
    quit()
''')
        env = dict(os.environ, HOME=str(self.out), APPDATA=str(self.out), XDG_DATA_HOME=str(self.out))
        proc = subprocess.run(['godot', '--headless', '--audio-driver', 'Dummy', '--path', self.out,
                               '--script', 'res://test.gd'], timeout=30, env=env, text=True,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertNotIn('ERROR:', proc.stdout)
        self.assertIn('art overlay OK', proc.stdout)


    def test_alpha_boundaries(self):
        for i, values in enumerate((b'\x00', b'\xff', bytes([0, 1, 127, 128, 254, 255]))):
            w, h = 65, 77
            pixels = bytearray(random.Random(i).randbytes(w * h * 4))
            pixels[3::4] = (values * (w * h))[:w * h]
            packet = _packet(self.codec, bytes(pixels), w, h, 4, 8)
            row = [100, w, h, 1, *_pin(packet), '', [], 0, [w, h, 8]]
            data = art._convert_packet(self.codec, packet, row, 80)
            if data is None:
                self.assertEqual(i, 0)
            else:
                result = bytearray(len(pixels))
                self.codec.decode(data, result, 0, w, h, 4)
                self.assertEqual(result[3::4], pixels[3::4])

    def test_mismatched_paint_pin_fails_without_partial_conversion(self):
        self.add_picture(4)
        self.members['fast/paint.gd'] = b'const TABLE:="wrong"'
        prior = self.files.copy()
        with self.assertRaisesRegex(ValueError, 'Paint reader'):
            self.convert()
        self.assertEqual(self.files, prior)
        self.assertFalse(list(self.out.rglob('*.webp')))
        self.assertEqual(self.members['fast/art.idx'], _idx(self.rows))

    def _godot(self, project, script):
        (project / 'test.gd').write_text(script)
        env = dict(os.environ, HOME=str(project), APPDATA=str(project), XDG_DATA_HOME=str(project))
        result = subprocess.run(['godot', '--headless', '--audio-driver', 'Dummy', '--path', project,
                                 '--script', 'res://test.gd'], timeout=30, env=env, text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertNotIn('ERROR:', result.stdout)
        self.assertIn('art overlay OK', result.stdout)

    @unittest.skipUnless(shutil.which('godot'), 'Godot is unavailable')
    def test_real_preflight_with_old_receipts(self):
        # Use production code for all verification, preflight and rendering.
        # The original and converted files are entirely synthetic.
        game = Path(portable_data.__file__).resolve().parents[1] / 'game'
        base, _, _ = self.add_picture(20, channels=4)
        child, _, _ = self.add_picture(21, channels=4, dims=(60, 55), donor=base,
                                       slots=[0, 0, 60, 55, 11, 22], bands=0)
        stable, _, _ = self.add_picture(22, channels=4, bands=0)
        indices = random.Random(23).randbytes(800 * 600)
        mask_rgb = bytearray(len(indices) * 3)
        for i in range(3):
            mask_rgb[i::3] = indices
        mask, _, _ = self.add_picture(23, dims=(800, 600), pixels=bytes(mask_rgb))
        source = _idx(self.rows)
        reader = (game / 'fast/paint.gd').read_bytes()
        self.members['fast/paint.gd'] = re.sub(rb'const TABLE:="[a-f0-9]{64}"',
                                               f'const TABLE:="{_pin(source)[1]}"'.encode(), reader)
        project = self.src.parent / 'project'
        shutil.copytree(self.src, project / 'wingless-data')
        (project / 'project.godot').write_text('config_version=5\n[threading]\nworker_pool/max_threads=2\n')
        scripts = ['formal/unified_picture_store.gd']
        for name in scripts:
            src = (game / name).read_bytes()
            if name == 'fast/literals.gd':
                # Unrelated static portrait tables have no role in this fixture.
                src = b'extends RefCounted\nstatic func read(_a,_b,_c,_d,_e)->Dictionary:return {}\n'
            for path in re.findall(rb'preload\("res://([^"]+\.gd)"', src):
                if path.decode() not in scripts:
                    scripts.append(path.decode())
            (project / name).parent.mkdir(parents=True, exist_ok=True)
            (project / name).write_bytes(src)
        fast = project / 'fast'
        (fast / 'sound.idx').write_bytes(b'fixture')

        def install_index(table, receipts):
            tables = {}
            for k in ('art', 'paint', 'documents', 'archive', 'voices', 'waves'):
                data = {'art': table, 'paint': receipts}.get(k, _idx({}))
                raw = zstd.decompress(data)
                tables[k] = [*_pin(data), len(raw), len(json.loads(raw))]
                (fast / (k + '.idx')).write_bytes(data)
            (fast / 'pins.gd').write_text('extends RefCounted\nconst TABLES := ' + json.dumps(tables) + '\n')
            (fast / 'paint.gd').write_bytes(self.members['fast/paint.gd'])

        install_index(source, _idx({}))
        common = '''extends SceneTree
const Art := preload("res://fast/art.gd")
const ROOT := "res://wingless-data/formal_data/image-library"
func path_for(k:String)->String:
    return ROOT.path_join("objects/%s/%s.png" % [k.left(2),k])
'''
        self._godot(project, common + '''func _initialize():
    var receipts := {}
    for k:String in Art._table:
        var path := path_for(k)
        var row := Art.info(path)
        var donor:Array = [] if row[6] == "" else Art.info(path_for(row[6]))
        var image := Art.decode(path)
        image.convert(Image.FORMAT_RGBA8)
        receipts[k] = [Art.Data.sha(var_to_bytes([row,donor])), Art.Data.sha(image.get_data())]
    var file := FileAccess.open("res://receipts.json", FileAccess.WRITE)
    file.store_string(JSON.stringify(receipts))
    file.close()
    print("art overlay OK")
    quit()
''')
        receipts = _idx(json.loads((project / 'receipts.json').read_bytes()))
        self.members['fast/paint.idx'] = receipts
        original = self.files.copy()
        self.assertEqual(self.convert()['converted'], 1)
        self.assertEqual(self.members['fast/paint.idx'], receipts)
        for removed in original.keys() - self.files.keys():
            (project / 'wingless-data' / removed).unlink()
        shutil.copytree(self.out, project / 'wingless-data', dirs_exist_ok=True)
        install_index(self.members['fast/art.idx'], receipts)
        self._godot(project, common + f'''const Store := preload("res://formal/unified_picture_store.gd")
const Paint := preload("res://fast/paint.gd")
const BASE := "{base}"
const CHILD := "{child}"
const STABLE := "{stable}"
const MASK := "{mask}"
func selection(k:String)->Dictionary:
    var r := Art.info(path_for(k))
    var item := {{"sha256":k, "path":path_for(k).trim_prefix(ROOT+"/"), "bytes":r[0],
                 "role":"main", "raster_size":[r[1],r[2]]}}
    return {{"request":{{"source":"OT"}}, "gate_policy":{{"kind":"exact_original_dispatch"}},
            "rendition":{{"binding_provider":"r09", "operation":"file", "parts":[item]}}}}

func _initialize():
    var store := Store.new()
    store._root = ROOT
    assert(store.preflight_workers() == 0)
    assert(Paint._match())
    for k:String in [STABLE, MASK]:
        assert(store.preflight_ot_selection(selection(k), {{}}))
    assert(Paint.uses.file == 2 and store._preflight_decoded.is_empty())
    var mask := Art.decode(path_for(MASK))
    mask.convert(Image.FORMAT_R8)
    assert(Art.Data.sha(mask.get_data()) == "{_pin(indices)[1]}")
    for k:String in [BASE, CHILD]:
        var verified := {{}}
        assert(store.preflight_ot_selection(selection(k), verified))
        assert(not Paint.approved(ROOT, selection(k), verified))
    assert(store._preflight_decoded.size() == 2 and Paint.uses.file == 2)
    var mix := selection(BASE)
    mix.rendition.operation = "replace_rgba"
    mix.rendition.parts[0].role = "base"
    var patch:Dictionary = selection(STABLE).rendition.parts[0]
    patch.role = "patch"
    mix.rendition.parts.append(patch)
    mix.composition = {{"patch_rect":[0,0,97,87]}}
    assert(store.preflight_ot_selection(mix, {{}}))
    assert(store._preflight_decoded.size() == 3 and Paint.uses.replace_rgba == 0)
    mix.composition.patch_rect[2] = 98
    assert(not store.preflight_ot_selection(mix, {{}}))
    var target := Art._packed(path_for(BASE))
    var bytes := FileAccess.get_file_as_bytes(target)
    bytes[10] ^= 1
    var out := FileAccess.open(target, FileAccess.WRITE)
    out.store_buffer(bytes)
    out.close()
    assert(not store.preflight_ot_selection(selection(CHILD), {{}}))
    print("art overlay OK")
    quit()
''')


if __name__ == '__main__':
    unittest.main()
