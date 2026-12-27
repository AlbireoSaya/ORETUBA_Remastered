"""Exercise the offline Android MP4 overlay using synthetic colors and silence only."""
import copy
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest
from unittest import mock

import android_video as video


GAME = Path(__file__).resolve().parents[1] / 'game'


def _movie(dest, *, small=False):
    pattern = ('color=blue:size=96x64:rate=12:duration=1' if small else
               'testsrc2=size=1600x900:rate=12:duration=0.5')
    sound = ['-an'] if small else [
        '-f', 'lavfi', '-i', 'anullsrc=r=48000:cl=stereo:d=0.5', '-c:a', 'aac']
    subprocess.run([
        'ffmpeg', '-v', 'error', '-nostdin', '-f', 'lavfi', '-i', pattern, *sound,
        '-threads', '1', '-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '47' if small else '10',
        '-pix_fmt', 'yuv420p', str(dest)], check=True)


class AndroidVideo(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = self.root / 'synthetic'
        self.source.mkdir()
        self.output = self.root / 'app' / 'wingless-data'
        self.members = {name: (GAME / name).read_bytes() for name in video.PATCHES}
        self.members['fast/maker.gd'] = (GAME / 'fast/maker.gd').read_bytes()
        self.files = {video.LOGO: [4, hashlib.sha256(b'logo').hexdigest()]}
        (self.source / video.LOGO).write_bytes(b'logo')

    def _add(self, data):
        digest = hashlib.sha256(data).hexdigest()
        name = f'formal_data/media/{digest[:2]}/{digest}.mp4'
        path = self.source / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        self.files[name] = [len(data), digest]
        return name

    def _convert(self, **kwargs):
        return video.convert(self.source, self.output, self.members, self.files, **kwargs)

    def test_inventory_and_patch_guards(self):
        with self.assertRaisesRegex(ValueError, 'Incomplete'):
            self._convert()
        for invalid in (0, -1, True, 3.5):
            with self.assertRaisesRegex(ValueError, 'bitrate'):
                self._convert(video_kbps=invalid)
        for invalid in (True, 1080.0, 0, 2160, '720'):
            with self.assertRaisesRegex(ValueError, 'height'):
                self._convert(max_height=invalid)
        for invalid in (1, 0, None, 'yes'):
            with self.assertRaisesRegex(ValueError, 'copy_audio'):
                self._convert(copy_audio=invalid)
        for i in range(13):
            name = self._add(bytes([i]))
        with self.assertRaisesRegex(ValueError, 'outside'):
            video.convert(self.source, self.source / 'output', self.members, self.files)
        self.files['../x.mp4'] = self.files.pop(name)
        with self.assertRaisesRegex(ValueError, 'inventory entry'):
            self._convert()
        self.files[name] = self.files.pop('../x.mp4')
        (self.source / name).write_bytes(b'x')
        with self.assertRaisesRegex(ValueError, 'source movie'):
            self._convert()
        self.members['formal/presentation_movie.gd'] *= 2
        with self.assertRaisesRegex(ValueError, 'script'):
            self._convert()
        self.assertFalse(self.output.exists())
        self.assertNotIn(video.BRIDGE, self.members)

    def test_validation(self):
        self.assertEqual(video._geometry(dict(width=1920, height=1080)), (1280, 720))
        self.assertEqual(video._geometry(dict(width=1600, height=1200)), (960, 720))
        self.assertEqual(video._geometry(dict(width=96, height=64)), (96, 64))
        for w, h, expected in ((3840, 2160, (1920, 1080)), (1600, 900, (1600, 900)),
                               (1920, 1200, (1728, 1080)), (2560, 1080, (1920, 810))):
            self.assertEqual(video._geometry(dict(width=w, height=h), max_height=1080), expected)
        stream = dict(codec_type='video', codec_name='h264', width=96, height=64,
                      pix_fmt='yuv420p', nb_frames='12', start_time='0', duration='1')
        audio = dict(codec_type='audio', codec_name='aac', sample_rate='44100',
                     channels=2, start_time='0', duration='1')
        original = (1.0, [stream, audio], stream)
        video._validate(original, original)
        for bad in ((1.2, [stream, audio], stream), (1.0, [stream], stream),
                    (1.0, [stream, dict(audio, start_time='0.3')], stream),
                    (1.0, [stream, dict(audio, duration='0.85')], stream),
                    (1.0, [stream, dict(audio, channels=1)], stream),
                    (1.0, [stream, audio], dict(stream, nb_frames='11')),
                    (1.0, [stream, audio], dict(stream, width=48))):
            with self.assertRaises(ValueError):
                video._validate(original, bad)

    def test_failed_conversion_stays_private(self):
        for index in range(13):
            self._add(bytes([index]) * 32)
        original = copy.deepcopy(self.files)
        calls = 0

        def fail_later(source, output, meta, rate, *, max_height, copy_audio):
            nonlocal calls
            self.assertEqual(max_height, 720)
            self.assertFalse(copy_audio)
            calls += 1
            output.write_bytes(b'staged')
            if calls == 2:
                raise ValueError('duration mismatch')
            return dict(width=32, height=32)

        with mock.patch.object(video, '_probe', return_value=None), mock.patch.object(video, '_encode', fail_later):
            with self.assertRaisesRegex(ValueError, 'duration mismatch'):
                self._convert()
        self.assertEqual(self.files, original)
        self.assertNotIn(video.BRIDGE, self.members)
        self.assertEqual(list(self.output.iterdir()), [])

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'needs FFmpeg')
    def test_windows_staging_and_audio_first(self):
        # Run real FFmpeg in the Windows path branch on every build host.
        movie = self.root / 'audio-first.mp4'
        subprocess.run([
            'ffmpeg', '-v', 'error', '-nostdin', '-f', 'lavfi', '-i', 'testsrc2=size=192x108:rate=24:duration=0.5',
            '-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=stereo:d=0.49', '-map', '1', '-map', '0',
            '-c:v', 'libx264', '-threads', '1', '-preset', 'ultrafast', '-crf', '5',
            '-c:a', 'aac', '-pix_fmt', 'yuv420p', movie], check=True)
        expected = video._pin(movie)
        with mock.patch.object(video, 'WINDOWS', True):
            self.assertFalse(video._long_path('x' * 259))
            self.assertTrue(video._long_path('x' * 260))
            for base in (self.root / '合成 目录 & 文件', self.root / ('a' * 126) / ('b' * 126)):
                base.mkdir(parents=True)
                original = base / 'source.mp4'
                staged = base / 'staged.mp4'
                shutil.copyfile(movie, original)
                with mock.patch.object(subprocess, 'run', wraps=subprocess.run) as runner:
                    replacement, _ = video._convert_clip(original, staged, expected, 200)
                self.assertEqual(replacement, video._pin(staged))
                self.assertEqual(expected, video._pin(original))
                # The encoder uses a short private cwd. A separate probe must
                # also avoid handing Win32 an overlong current directory.
                verify = self.root / 'verify.mp4'
                shutil.copyfile(staged, verify)
                self.assertEqual(video._pin(verify), replacement)
                self.assertEqual([s['codec_type'] for s in video._probe(verify)[1]], ['audio', 'video'])
                self.assertEqual(len(runner.call_args_list), 6)
                for call in runner.call_args_list:
                    command = call.args[0]
                    self.assertFalse(video._long_path(call.kwargs['cwd']))
                    self.assertTrue(all(str(arg).isascii() and len(str(arg)) < 260 for arg in command))
                    self.assertNotIn(str(original), command)
                    self.assertNotIn(str(staged), command)

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'needs FFmpeg')
    def test_full_hd_audio_copy(self):
        source, small = self.root / 'hd.mp4', self.root / 'tiny.mp4'
        subprocess.run([
            'ffmpeg', '-v', 'error', '-nostdin', '-f', 'lavfi', '-i', 'testsrc2=size=1920x1080:rate=24:duration=0.25',
            '-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=stereo:d=0.29',
            '-f', 'lavfi', '-i', 'anullsrc=r=48000:cl=mono:d=0.26',
            '-map', '1', '-map', '0', '-map', '2', '-threads:v', '1', '-c:v', 'libx264', '-preset', 'ultrafast',
            '-crf', '10', '-c:a', 'aac', '-pix_fmt', 'yuv420p', source], check=True)
        _movie(small, small=True)
        large = self._add(source.read_bytes())
        kept = self._add(small.read_bytes())
        with mock.patch.object(video, 'MOVIE_COUNT', 2), mock.patch.object(
                subprocess, 'run', wraps=subprocess.run) as runner:
            summary = self._convert(video_kbps=2500, max_height=1080, copy_audio=True)
        passes = [call.args[0] for call in runner.call_args_list if '-pass:v' in call.args[0]]
        self.assertEqual([cmd[cmd.index('-pass:v') + 1] for cmd in passes], ['1', '2'])
        for cmd in passes:
            self.assertEqual(cmd[cmd.index('-preset') + 1], 'slow')
            self.assertEqual(cmd[cmd.index('-c:a') + 1], 'copy')
        self.assertTrue(summary['copy_audio'])
        self.assertIsNone(summary['audio_kbps'])
        self.assertEqual((summary['max_height'], summary['converted'], summary['kept']), (1080, 1, 1))
        self.assertFalse((self.output / kept).exists())
        self.assertEqual(self.files[kept], video._pin(small))
        target = self.output / large
        self.assertEqual(self.files[large], video._pin(target))
        _, tracks, picture = video._probe(target)
        self.assertEqual([track['codec_type'] for track in tracks], ['audio', 'video', 'audio'])
        self.assertEqual((picture['width'], picture['height']), (1920, 1080))
        self.assertEqual(video._timestamps(source), video._timestamps(target))
        for index in (0, 1):
            self.assertEqual(video._audio_digest(source, index), video._audio_digest(target, index))

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'needs FFmpeg')
    def test_tampered_aac_stays_private(self):
        movie = self.root / 'source.mp4'
        subprocess.run([
            'ffmpeg', '-v', 'error', '-nostdin', '-f', 'lavfi', '-i', 'testsrc2=size=192x108:rate=24:duration=0.5',
            '-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=stereo:d=0.49',
            '-c:v', 'libx264', '-threads', '1', '-preset', 'ultrafast', '-crf', '5',
            '-c:a', 'aac', '-pix_fmt', 'yuv420p', movie], check=True)
        name = self._add(movie.read_bytes())
        probe = video._probe

        def corrupt_output(path):
            meta = probe(path)
            if path.name == 'output.mp4':
                # Flip one byte in a packet without changing the track metadata,
                # frame count, timestamps, or the size of the MP4.
                packets = json.loads(subprocess.check_output([
                    'ffprobe', '-v', 'error', '-select_streams', 'a:0', '-show_entries',
                    'packet=pos,size', '-of', 'json', path]))['packets']
                packet = packets[len(packets) // 2]
                offset = int(packet['pos']) + int(packet['size']) // 2
                with path.open('r+b') as f:
                    f.seek(offset)
                    byte = f.read(1)[0]
                    f.seek(offset)
                    f.write(bytes([byte ^ 1]))
            return meta

        with mock.patch.object(video, 'MOVIE_COUNT', 1), mock.patch.object(video, '_probe', corrupt_output):
            with self.assertRaisesRegex(ValueError, 'AAC packet sequence changed'):
                self._convert(video_kbps=200, max_height=1080, copy_audio=True)
        self.assertEqual(self.files[name], video._pin(movie))
        self.assertEqual(list(self.output.iterdir()), [])
        self.assertNotIn(video.BRIDGE, self.members)

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'needs FFmpeg')
    def test_variable_timing(self):
        source, target = self.root / 'vfr.mp4', self.root / 'out.mp4'
        subprocess.run([
            'ffmpeg', '-v', 'error', '-nostdin', '-f', 'lavfi', '-i', 'testsrc2=size=96x64:rate=12:duration=1',
            '-vf', r'select=mod(n+1\,4)', '-fps_mode', 'passthrough', '-threads', '1',
            '-an', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', str(source)], check=True)
        video._encode(source, target, video._probe(source), 500)
        times = video._timestamps(target)
        self.assertEqual(times, video._timestamps(source))
        self.assertEqual(len(times), 9)
        self.assertGreater(times[3] - times[2], 1.5 * (times[2] - times[1]))

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'needs FFmpeg')
    def test_overlay(self):
        _movie(self.root / 'big.mp4')
        _movie(self.root / 'small.mp4', small=True)
        large = self._add((self.root / 'big.mp4').read_bytes())
        small = (self.root / 'small.mp4').read_bytes()
        # Twelve distinct valid MP4s. A tiny free box varies the content ID.
        for index in range(12):
            kept = self._add(small + struct.pack('>I4sI', 12, b'free', index))
        original = copy.deepcopy(self.files)
        maker = self.members['fast/maker.gd']
        summary = self._convert(video_kbps=1500)
        self.assertEqual((summary['count'], summary['converted'], summary['kept']), (13, 1, 12))
        self.assertEqual(summary['before'], sum(row[0] for row in original.values()))
        self.assertEqual(summary['after'], sum(row[0] for row in self.files.values()))
        self.assertEqual(summary['saved'], original[large][0] - self.files[large][0])
        self.assertEqual([p.relative_to(self.output).as_posix() for p in self.output.rglob('*.mp4')], [large])
        self.assertEqual(video._pin(self.output / large), self.files[large])
        for name, row in original.items():
            self.assertEqual(video._pin(self.source / name), row)
            if name != large:
                self.assertEqual(self.files[name], row)
        self.assertEqual(self.members['fast/maker.gd'], maker)
        duration, streams, picture = video._probe(self.output / large)
        self.assertAlmostEqual(duration, 0.5, delta=1024 / 48000)
        self.assertEqual((picture['width'], picture['height']), (1280, 720))
        self.assertEqual([s['codec_name'] for s in streams], ['h264', 'aac'])
        bridge = self.members[video.BRIDGE].decode()
        mapping = json.loads(bridge.split('const FILMS := ', 1)[1].splitlines()[0])
        self.assertEqual(mapping[original[large][1]], [original[large][0], *self.files[large], 1280, 720])
        self.assertEqual(mapping[original[kept][1]], [original[kept][0], *self.files[kept], 96, 64])
        if shutil.which('godot'):
            self._verify_game(large, original[large])

    def _verify_game(self, large, source_pin):
        project = self.output.parent
        deps = ('formal/data_paths.gd', 'formal/prelude_chapter_routes.gd',
                'ports/movie_stream.gd', 'system/visual_options.gd')
        for name in deps:
            self.members[name] = (GAME / name).read_bytes()
        for name in (*deps, video.BRIDGE, 'formal/prelude_main_movieplay.gd', 'formal/presentation_movie.gd'):
            path = project / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(self.members[name])
        # The unrelated credit renderer normally pulls in all artwork indices.
        (project / 'formal/otr_sr05_credits.gd').write_text(
            'extends RefCounted\nfunc _init(_owner): pass\nfunc play(_p, _a, _c, _l): return {}\n',
            encoding='utf-8')
        # Count digest reads in the isolated test bridge, without caching one.
        bridge = project / video.BRIDGE
        original = bridge.read_text(encoding='utf-8')
        self.assertEqual(original.count('FileAccess.get_sha256(path)'), 1)
        bridge.write_text(original.replace('FileAccess.get_sha256(path)', '_counted(path)') +
                          '\nstatic var reads := 0\nstatic func _counted(path: String) -> String:\n'
                          '\treads += 1\n\treturn FileAccess.get_sha256(path)\n', encoding='utf-8')
        # Supply the synthetic film's logical identity to the real Prelude gate.
        helper = project / 'formal/prelude_main_movieplay.gd'
        text = helper.read_text(encoding='utf-8')
        self.assertIn('const VIDEO_BYTES := 103595899', text)
        self.assertIn('value[0] == 1920 and value[1] == 1080', text)
        text = text.replace('103595899', str(source_pin[0])).replace(
            '3a2a07cc71b45979870813d1d747f92f298f6e393523318586dde785aa5a7444', source_pin[1])
        helper.write_text(text, encoding='utf-8')
        (project / 'test.gd').write_text(GODOT_TEST.replace('@movie@', large), encoding='utf-8')
        env = dict(os.environ, HOME=str(self.root), XDG_CONFIG_HOME=str(self.root / 'config'),
                   XDG_DATA_HOME=str(self.root / 'data'), XDG_CACHE_HOME=str(self.root / 'cache'))
        for feature in ('', 'android', 'android,wingless_apk'):
            (project / 'project.godot').write_text(
                'config_version=5\n_custom_features="' + feature + '"\n[application]\nconfig/name="Synthetic test"\n',
                encoding='utf-8')
            result = subprocess.run(['godot', '--headless', '--audio-driver', 'Dummy', '--path', project,
                                     '--quit-after', '30', '--script', 'res://test.gd'], cwd=project, env=env, timeout=20,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertNotIn('ERROR:', result.stdout)
            self.assertIn('PASS ' + ('android' if 'wingless_apk' in feature else 'denied'), result.stdout)


GODOT_TEST = '''extends SceneTree
const Movie := preload("res://formal/prelude_main_movieplay.gd")
const Bridge := preload("res://ports/android_movie.gd")
const Player := preload("res://formal/presentation_movie.gd")

func _initialize() -> void:
    var path := "res://wingless-data/@movie@"
    Bridge.Paths._selected = "res://wingless-data/formal_data"
    if not OS.has_feature("android") or not OS.has_feature("wingless_apk"):
        assert(not Movie.verified_file(path))
        assert(not Bridge.verified_file(path, Movie.VIDEO_SHA))
        print("PASS denied")
        quit()
        return
    Bridge.Paths._selected = "res://other/formal_data"
    assert(not Movie.verified_file(path))
    Bridge.Paths._selected = Bridge.ROOT
    assert(Movie.verified_file(path))
    assert(Movie.verified_file(path))
    assert(Bridge.preflight(path, Movie.VIDEO_SHA))
    assert(not Bridge.verified_file(path, "wrong"))
    assert(not Bridge.verified_file(path, Movie.VIDEO_SHA, Movie.VIDEO_BYTES + 1))
    assert(not Bridge.verified_file(path.replace("/media/", "/media/../media/"), Movie.VIDEO_SHA))
    assert(Bridge.reads == 0)
    var player := Player.new()
    player.hide()
    # Only a fully verified clip can reach the missing decoder in this fixture.
    var opened: Dictionary = await player.play_file(path, {}, {})
    assert(opened.status == "movie_decoder_unavailable" and Bridge.reads == 1)
    var request := {"owner":{"old_G0":0, "epoch":"e", "visit_id":"v", "generation":1}, "operation_id":"o"}
    var reply := {"ok":true, "released":true, "input_released":true, "did_start":true, "did_attempt_open":true,
        "verified_video_sha256":Movie.VIDEO_SHA, "shared_decoder_inactive":true,
        "cinema_released_by_same_operation":true, "asset_key":Movie.VIDEO_KEY, "decoder":"FFmpegVideoStream",
        "raster_width":1280, "raster_height":720, "old_G0_movie_seen":false, "texture_submissions":1,
        "operation_id":"o", "epoch":"e", "visit_id":"v", "generation":1, "state":"ended"}
    assert(Movie._accepted_decoder_status(reply, request) == "natural")
    reply.raster_width = 1920
    reply.raster_height = 1080
    assert(Movie._accepted_decoder_status(reply, request).is_empty())
    var data := FileAccess.get_file_as_bytes(path)
    data[0] ^= 1
    var file := FileAccess.open(path, FileAccess.WRITE)
    file.store_buffer(data)
    file.close()
    var corrupt: Dictionary = await player.play_file(path, {}, {})
    assert(corrupt.status == "wrong_movie" and not corrupt.did_start and Bridge.reads == 2)
    file = FileAccess.open(path, FileAccess.WRITE)
    file.store_8(0)
    file.close()
    assert(not Movie.verified_file(path))
    var truncated: Dictionary = await player.play_file(path, {}, {})
    assert(truncated.status == "wrong_movie" and Bridge.reads == 2)
    player.free()
    print("PASS android")
    quit()
'''


if __name__ == '__main__':
    unittest.main()
