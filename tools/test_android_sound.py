"""Synthetic Vorbis fixtures only. No installation, sound playback or network."""
from compression import zstd
from concurrent.futures import Future
from contextlib import redirect_stderr
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import time
import tempfile
import unittest
from unittest.mock import patch

import android_catalogs
import android_sound as sound

ROOT = Path(os.environ.get('WINGLESS_REPO', Path(__file__).resolve().parents[1]))
FFMPEG = os.environ.get('WINGLESS_FFMPEG', 'ffmpeg')
GODOT = os.environ.get('GODOT', 'godot')


def synthetic(seed, hz, channels, loop=False, *, seconds=0.42, quality=8):
    audio = (f'anullsrc=channel_layout=mono:duration={seconds}:sample_rate={hz}' if seed is None
             else f'anoisesrc=color=white:duration={seconds}:sample_rate={hz}:seed={seed}')
    return subprocess.check_output([
        FFMPEG, '-nostdin', '-v', 'error', '-threads', '1', '-filter_threads', '1',
        '-f', 'lavfi', '-i', audio, '-ac', str(channels), '-c:a', 'libvorbis', '-q:a', str(quality),
        *(['-metadata', 'LOOPSTART=11'] if loop else []), '-fflags', '+bitexact', '-f', 'ogg', 'pipe:1'],
        creationflags=sound.NO_WINDOW)


def fixture(source, clips):
    records, voices, fixed = {}, {}, b''
    for kind, data, keep in clips:
        digest = sha256(data).digest()
        key = sha256(b'logical wav').digest() if kind == 2 else digest
        records[key] = (kind, data)
        if kind == 2:
            _, rate, count = sound._inspect(data)
            voices[key.hex()] = [len(data), digest.hex(), count, rate]
        if keep:
            fixed += f'"sha256": "{key.hex()}"'.encode()
    total = len(records)
    idx = bytearray(sound.BASE + total * sound.ROW.size)
    idx[:16] = sound.MAGIC + struct.pack('<I', total)
    banks = [bytearray(sound.MAGIC + struct.pack('<I', i)) for i in range(8)]
    starts = [0] * 65537
    for i, (key, (kind, raw)) in enumerate(sorted(records.items())):
        starts[1 + int.from_bytes(key[:2], 'big')] += 1
        bank = banks[key[0] >> 5]
        head, second, fields, body = sound._split(raw)
        sound.ROW.pack_into(idx, sound.BASE + i * sound.ROW.size, key, len(bank), len(raw),
                            len(idx) | kind << 24, len(head), second, fields)
        bank.extend(body)
        idx.extend(head)
    for i in range(1, len(starts)):
        starts[i] += starts[i-1]
    struct.pack_into('<65537H', idx, 64, *starts)
    struct.pack_into('<8I', idx, 16, *map(len, banks))
    members = {
        'fast/sound.idx': bytes(idx),
        'fast/sound_identity.gd': (f'extends RefCounted\nconst SIZE := {len(idx)}\n'
            f'const COUNT := {total}\nconst SHA := "{sha256(idx).hexdigest()}"\n').encode(),
        'fast/sound.gd': (ROOT / 'game/fast/sound.gd').read_bytes(),
        'fast/voices.idx': zstd.compress(json.dumps(voices).encode()),
        'flowchart/flow_guide_voice_source.gd': fixed,
        'fast/pins.gd': b'do not edit',
    }
    source.mkdir()
    files = {}
    for name, blob in zip(sound.BANKS, banks):
        (source / name).write_bytes(blob)
        files[name] = [len(blob), sha256(blob).hexdigest()]
    return members, files, records


class AndroidSoundTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mono = synthetic(41, 44100, 1)
        cls.stereo = synthetic(67, 48000, 2)
        cls.converted = synthetic(21, 22050, 1)
        cls.loop = synthetic(34, 44100, 2, loop=True)
        cls.guide = synthetic(7, 44100, 1)

    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.root = Path(td.name)
        self.src, self.out = self.root / 'source', self.root / 'out'
        self.members, self.files, self.records = fixture(self.src, [
            (0, self.mono, False), (1, self.stereo, False), (2, self.converted, False),
            (0, self.loop, False), (0, self.guide, True)])
        self.orig_members = self.members.copy()
        self.orig_files = self.files.copy()

    def convert(self, workers=2):
        with redirect_stderr(io.StringIO()):
            return sound.convert(self.src, self.out, self.members, self.files, workers=workers)

    def test_preserve_stereo(self):
        with redirect_stderr(io.StringIO()):
            report = sound.convert(self.src, self.out, self.members, self.files, stereo_kbps=0)
        self.assertEqual(report['converted'], 2)
        self.assertEqual(report['reasons'], {'metadata': 1, 'flow_guide': 1, 'stereo_passthrough': 1})
        idx = self.members['fast/sound.idx']
        for i, (key, (_, original)) in enumerate(sorted(self.records.items())):
            if original not in (self.stereo, self.loop, self.guide):
                continue
            _, off, size, h, n, second, fields, logical, digest = sound.MOBILE.unpack_from(
                idx, sound.BASE + i * sound.MOBILE.size)
            bank = sound.BANKS[key[0] >> 5]
            folder = self.out if (self.out / bank).exists() else self.src
            pos = h & 0xffffff
            actual = sound._restore(idx[pos:pos+n], second, fields,
                                    (folder / bank).read_bytes()[off:off+size-n])
            self.assertEqual((actual, logical, digest), (original, len(original), sha256(original).digest()))

    def test_conversion(self):
        report = self.convert()
        self.assertEqual(report['converted'], 3)
        self.assertEqual(report['reasons'], {'metadata': 1, 'flow_guide': 1})
        self.assertGreater(report['saved'], 0)
        self.assertEqual(report['saved'], report['before'] - report['after'])
        self.assertEqual(self.members['fast/pins.gd'], b'do not edit')
        idx = self.members['fast/sound.idx']
        self.assertIn(sha256(idx).hexdigest().encode(), self.members['fast/sound_identity.gd'])
        voices = json.loads(zstd.decompress(self.members['fast/voices.idx']))
        android_catalogs._check_sound(self.orig_members, self.members, self.files, voices)
        for name, (size, pin) in self.files.items():
            p = self.out / name
            self.assertEqual(p.exists(), self.orig_files[name] != self.files[name])
            body = (p if p.exists() else self.src / name).read_bytes()
            self.assertEqual((len(body), sha256(body).hexdigest()), (size, pin))
        for i, (key, (kind, original)) in enumerate(sorted(self.records.items())):
            row = sound.MOBILE.unpack_from(idx, sound.BASE + i * sound.MOBILE.size)
            ident, off, size, h, n, second, fields, logical, digest = row
            self.assertEqual((ident, h >> 24, logical), (key, kind, len(original)))
            pos = h & 0xffffff
            bank = sound.BANKS[key[0] >> 5]
            folder = self.out if (self.out / bank).exists() else self.src
            raw = sound._restore(idx[pos:pos+n], second, fields,
                                 (folder / bank).read_bytes()[off:off+size-n])
            self.assertEqual(sha256(raw).digest(), digest)
            if original in (self.guide, self.loop):
                self.assertEqual(raw, original)
            else:
                self.assertLess(len(raw), len(original))
                self.assertEqual(sound._inspect(raw), sound._inspect(original))
            if kind == 2:
                _, rate, count = sound._inspect(original)
                self.assertEqual(voices[key.hex()], [size, digest.hex(), count, rate])

    def test_silence_and_shared_header_pool(self):
        silent = synthetic(None, 44100, 1)
        self.assertEqual(sound._inspect(silent), (1, 44100, 18522))
        head, second, fields, body = sound._split(silent)
        self.assertEqual(sound._restore(head, second, fields, body), silent)
        self.src = self.root / 'other'
        self.members, self.files, self.records = fixture(
            self.src, [(0, self.mono, False), (2, self.mono, False), (0, silent, False)])
        self.convert()
        idx = self.members['fast/sound.idx']
        pointers = []
        for i, (key, (_, data)) in enumerate(sorted(self.records.items())):
            row = sound.MOBILE.unpack_from(idx, sound.BASE + i * sound.MOBILE.size)
            if data == self.mono:
                pointers.append(row[3] & 0xffffff)
            else:
                name = sound.BANKS[key[0] >> 5]
                p = self.out / name
                blob = (p if p.exists() else self.src / name).read_bytes()
                _, off, n, h, hn, second, fields, _, _ = row
                pos = h & 0xffffff
                raw = sound._restore(idx[pos:pos+hn], second, fields, blob[off:off+n-hn])
                self.assertEqual(sound._inspect(raw), sound._inspect(silent))
        self.assertEqual(len(set(pointers)), 1)

    def test_all_retained(self):
        with patch.object(sound, '_encode', side_effect=lambda exe, data, n, kbps: data):
            report = self.convert()
        self.assertEqual(report['reasons']['not_smaller'], 3)
        self.assertEqual(report['converted'], 0)
        self.assertEqual(self.orig_members, self.members)
        self.assertEqual(self.orig_files, self.files)
        self.assertFalse(list(self.out.iterdir()))

    def test_unsupported_or_damaged_candidate(self):
        head, second, fields, body = sound._split(self.mono)
        self.assertEqual(sound._restore(head, second, fields, body), self.mono)
        for alt, reason in [(self.stereo, 'timing_or_format'), (self.mono[:-1], 'opaque_layout'),
                            (self.mono[:-1] + bytes([self.mono[-1] ^ 1]), 'page_checksum')]:
            with patch.object(sound, '_encode', return_value=alt):
                with self.assertRaisesRegex(sound.KeepOriginal, reason):
                    sound._candidate(FFMPEG, self.mono, body, None, (40, 128))
        with self.assertRaisesRegex(sound.KeepOriginal, 'opaque_tail'):
            sound._inspect(self.mono + b'trailing')

    def test_source_corruption_is_fatal_and_unpublished(self):
        bank = sound.BANKS[sha256(self.mono).digest()[0] >> 5]
        p = self.src / bank
        data = bytearray(p.read_bytes())
        data[17] ^= 1
        p.write_bytes(data)
        self.files[bank] = [len(data), sha256(data).hexdigest()]
        with self.assertRaisesRegex(ValueError, 'original SHA'):
            self.convert()
        self.assertFalse(list(self.out.iterdir()))
        self.assertEqual(self.orig_members, self.members)

    def test_worker_limits_and_repeatability(self):
        for workers in (0, 5, True, 2.5):
            with self.assertRaisesRegex(ValueError, 'workers'):
                self.convert(workers)
        results = []
        for workers in (1, 2, 4):
            self.out = self.root / f'out{workers}'
            self.files, self.members = self.orig_files.copy(), self.orig_members.copy()
            report = self.convert(workers)
            results.append((report, self.files, self.members))
        self.assertEqual(results[0], results[1])
        self.assertEqual(results[0], results[2])

    def test_interrupt_reaps_process_and_cleans_partial_output(self):
        children = []
        run = sound._Encoders.run
        wait = Future.result

        def monitor(encoders, args, src):
            active.append(encoders)
            encoders.exe = sys.executable
            return run(encoders, ['-c', 'import sys,time;sys.stdin.buffer.read();time.sleep(15)'], src)

        def interrupt(future, *args, **kwargs):
            deadline = time.monotonic() + 5
            while not future.done() and time.monotonic() < deadline:
                if active:
                    with active[0].lock:
                        children.extend(active[0].live)
                    if children:
                        raise KeyboardInterrupt()
                time.sleep(.01)
            return wait(future, *args, **kwargs)

        active = []
        with (patch.object(sound._Encoders, 'run', monitor),
              patch.object(Future, 'result', interrupt), self.assertRaises(KeyboardInterrupt)):
            self.convert(4)
        self.assertTrue(children)
        for child in children:
            self.assertIsNotNone(child.poll())
            self.assertTrue(all(p.closed for p in (child.stdin, child.stdout, child.stderr)))
        self.assertFalse(list(self.out.iterdir()))
        self.assertEqual(self.orig_members, self.members)
        self.assertEqual(self.orig_files, self.files)

    def test_sample_clock(self):
        original = synthetic(734, 44100, 1, seconds=.55, quality=6)
        expected = sound._inspect(original)
        self.assertEqual(expected, (1, 44100, 24255))
        with sound._Encoders(FFMPEG) as encoders:
            encoded = sound._encode(encoders, original, expected[2], 40)
        self.assertEqual(sound._inspect(encoded), expected)

    def test_unsupported_sample_rate_stays_original(self):
        other = synthetic(132, 32000, 1)
        self.src = self.root / 'unusual'
        self.members, self.files, self.records = fixture(self.src, [(0, other, False)])
        report = self.convert(4)
        self.assertEqual(report['reasons'], {'audio_format': 1})
        self.assertEqual(report['saved'], 0)
        self.assertFalse(list(self.out.iterdir()))

    def test_pending_byte_limit(self):
        class Pool:
            reserved = 0

            def submit(inner, fn, i, row, buf):
                if inner.reserved:
                    self.assertLessEqual(inner.reserved + len(buf), sound.PENDING_BYTES)
                inner.reserved += len(buf)
                f = Future()
                f.result = lambda: inner.completed(i, len(buf))
                return f

            def completed(inner, i, size):
                inner.reserved -= size
                return i

        stream, digest = io.BytesIO(bytes(32)), sha256()
        sizes = [4, 5, 3, 1, 16, 3]
        group = [(i, (None, sum(sizes[:i]), n, None, 0)) for i, n in enumerate(sizes)]
        pool = Pool()
        with patch.object(sound, 'PENDING_BYTES', 10):
            results = list(sound._ordered(pool, 4, group, stream, digest, None))
        self.assertEqual(results, list(range(len(group))))
        self.assertEqual(pool.reserved, 0)

    def test_index_and_destination(self):
        self.members['fast/sound.idx'] += b'X'
        with self.assertRaisesRegex(ValueError, 'index SIZE'):
            self.convert()
        self.members = self.orig_members.copy()
        self.out.mkdir()
        p = self.out / sound.BANKS[2]
        p.write_bytes(b'existing')
        with self.assertRaisesRegex(ValueError, 'existing output'):
            self.convert()
        self.assertEqual(p.read_bytes(), b'existing')

    @unittest.skipUnless(shutil.which(GODOT), 'set GODOT for the headless loading test')
    def test_godot_resource_root(self):
        self.convert()
        project = self.root / 'project'
        fast, data = project / 'fast', project / 'wingless-data'
        fast.mkdir(parents=True)
        data.mkdir()
        (project / 'project.godot').write_text('config_version=5\n[application]\nconfig/name="VorbisTest"\n')
        for name in ('sound.idx', 'sound.gd', 'sound_identity.gd'):
            (fast / name).write_bytes(self.members['fast/' + name])
        shutil.copy(ROOT / 'game/fast/integrity.gd', fast)
        for name in sound.BANKS:
            p = self.out / name
            shutil.copy(p if p.exists() else self.src / name, data / name)
        voices = json.loads(zstd.decompress(self.members['fast/voices.idx']))
        cases = []
        for key, (kind, raw) in self.records.items():
            k = key.hex()
            prefix = 'r05/objects/' if kind == 1 else ''
            path = f'res://wingless-data/formal_data/media/{prefix}{k[:2]}/{k}.ogg'
            pin = voices[k][1] if kind == 2 else ''
            if raw == self.loop:
                samples, hz = 0, 0
            else:
                _, hz, samples = sound._inspect(raw)
            cases.append([path, k, pin, len(raw), samples, hz])
        script = """extends SceneTree
const Sound = preload("res://fast/sound.gd")
func _initialize():
    var rows = CASES
    for row in rows:
        var path = row[0]
        var packet = Sound.packet(path, row[2])
        if packet.is_empty(): return quit(11)
        if row[2] == "":
            if Sound.hash_file(path) != row[1] or Sound.length(path) != row[3]:
                return quit(12)
            if Sound.stream(path) == null: return quit(13)
        else:
            if not Sound.packet(path, row[1]).is_empty(): return quit(14)
            if not Sound.packet(path).is_empty(): return quit(15)
        var clip = AudioStreamOggVorbis.load_from_buffer(packet)
        if clip == null or abs(clip.get_length()*row[5]-row[4]) > 1.01:
            return quit(16)
    Sound.close()
    print("BANKS_OK")
    quit(0)
"""
        (project / 'read.gd').write_text(script.replace('CASES', json.dumps(cases)))
        env = dict(os.environ, HOME=str(self.root), XDG_CACHE_HOME=str(self.root),
                   XDG_CONFIG_HOME=str(self.root), XDG_DATA_HOME=str(self.root))
        cmd = [GODOT, '--headless', '--audio-driver', 'Dummy', '--path', project,
               '--log-file', self.root / 'engine.log', '--script', 'read.gd']
        run = subprocess.run(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=20)
        self.assertEqual(run.returncode, 0, run.stdout)
        self.assertIn(b'BANKS_OK', run.stdout)
        self.assertNotIn(b'ERROR:', run.stdout)

        # Break the physical bytes, leaving the logical ID and length unchanged.
        key = sha256(self.mono).digest()
        p = data / sound.BANKS[key[0] >> 5]
        idx = self.members['fast/sound.idx']
        row = sound.MOBILE.unpack_from(idx, sound.BASE + sound.MOBILE.size * sorted(self.records).index(key))
        blob = bytearray(p.read_bytes())
        blob[row[1]] ^= 1
        p.write_bytes(blob)
        run = subprocess.run(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=20)
        self.assertEqual(run.returncode, 11, run.stdout)


if __name__ == '__main__':
    unittest.main()
