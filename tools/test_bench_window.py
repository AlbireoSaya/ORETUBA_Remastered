"""Synthetic data, PCKs and logs only. No player launches or desktop access."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import bench_window as bench
import pack


def measurement(intro=True, **extra):
    row = dict(menu_ms=100, ready_ms=12000, frames_between=120, uncovered_ms=15000 if intro else 100,
               maker_seen=intro, menu_covered=intro, ready_covered=intro, maker_enter_ms=500 if intro else None,
               maker_release_ms=15000 if intro else None, trace_ms={'player': 10000, 'initialized': 12000},
               max_frame_gap_ms=70, frame_gap_end_ms=80, max_draw_gap_ms=100, draw_gap_end_ms=500,
               settle_ms=3000, idle_ms=3001, draws=180, low=0, next_ms=3001, next_draws=180, next_low=0,
               inputs=0, resizes=0, width=800, height=600, cap=60, static=True, renderer='Test GPU',
               driver='Windows' if bench.WINDOWS else 'X11')
    row.update(extra)
    return row


class WindowTest(unittest.TestCase):
    def test_timings(self):
        for row, expected in [(measurement(), 15000), (measurement(ready_covered=False, ready_ms=16000), 16000),
                              (measurement(False), 12000)]:
            self.assertEqual(bench.validate(row, True, row['maker_seen'])['both_ms'], expected)
        with self.assertRaisesRegex(RuntimeError, '13 seconds'):
            bench.validate(measurement(maker_enter_ms=2100), True, True)
        for extra in [dict(maker_seen=False), dict(menu_covered=False), dict(ready_covered=False),
                      dict(maker_release_ms=None), dict(maker_release_ms=15500), dict(driver='headless'),
                      dict(static=False), dict(ready_ms=100), dict(cap=0), dict(menu_ms=float('nan')),
                      dict(settle_ms=2999), dict(next_ms=0), dict(low=1), dict(next_draws=174),
                      dict(frames_between=0), dict(draws=True), dict(inputs=-1)]:
            with self.subTest(extra=extra), self.assertRaises(RuntimeError):
                bench.validate(measurement(**extra), True, True)
        with self.assertRaises(RuntimeError):
            bench.validate(measurement(), True, False)
        with self.assertRaises(RuntimeError):
            bench.validate(measurement(False, uncovered_ms=101), True, False)

    def test_logs(self):
        log = 'PROFILE OK tmp\n' + bench.PREFIX + json.dumps(measurement()) + '\n'
        for streams in [(log, ''), ('', log), (log, log)]:
            self.assertEqual(bench.parse_result(*streams, 'tmp', 0, True, True)['draws'], 180)
        for args in [(log, '', 't', 0), (log, '', 'tmp', 1), (log + log, '', 'tmp', 0),
                     (log, 'SCRIPT ERROR: bad', 'tmp', 0), (log, log.replace('12000', '13000'), 'tmp', 0),
                     ('PROFILE OK tmp', '', 'tmp', 0)]:
            with self.assertRaises(RuntimeError):
                bench.parse_result(*args, True, True)

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.game = self.root / 'beta1'
        self.client = self.root / 'client'
        self.out = self.root / 'report.jsonl'
        self.a = self.root / 'old.pck'
        self.b = self.root / 'new.pck'
        tools = self.root / 'tools'
        tools.mkdir()
        (tools / 'bench_startup.gd').write_bytes(b'stub')
        inventory = self.root / 'assets/install.json'
        inventory.parent.mkdir()
        files = {}
        for key in (*bench.portable_data.CORE, 'Wingless.exe', 'stub.dll', 'override.cfg'):
            path = self.game / key
            path.parent.mkdir(parents=True, exist_ok=True)
            data = key.encode()
            path.write_bytes(data)
            files[key] = [len(data), pack.sha(data)]
        inventory.write_text(json.dumps(files))
        self.enterContext(mock.patch.object(bench.portable_data, 'INVENTORY', inventory))
        self.enterContext(mock.patch.object(bench.win, 'HERE', tools))
        self.enterContext(mock.patch.dict(os.environ, APPDATA=str(self.root)))
        self.enterContext(mock.patch('sys.stdout'))
        self.run_child = self.enterContext(mock.patch.object(bench.subprocess, 'run'))
        base = {'formal/title_startup.tscn.remap': b'scene', 'formal/title_startup.gd': b'a'}
        self.a.write_bytes(pack.encode(base))
        base['formal/title_startup.gd'] = b'b'
        self.b.write_bytes(pack.encode(base))
        self.client.mkdir()
        (self.client / 'Wingless').write_bytes(b'launcher')
        (self.client / 'libstub.so').write_bytes(b'library')
        base['portable.gd'] = b'func _ready():\n\tvar startup\nfunc _bind_uids():\n\tpass'
        (self.client / 'Wingless.pck').write_bytes(pack.encode(base))

    def exercise(self, windows):
        self.enterContext(mock.patch.object(bench, 'WINDOWS', windows))
        self.enterContext(mock.patch('sys.platform', 'win32' if windows else 'linux'))
        profiles = set()

        def child(cmd, cwd, env, **kwargs):
            self.assertEqual(env['WINGLESS_WINDOW_BENCH'], '1')
            self.assertEqual(cmd[1:7], ['--rendering-method', 'gl_compatibility', '--audio-driver', 'Dummy',
                                        '--max-fps', '60'])
            args = ['--formal-data-root=' + (self.game / 'formal_data').as_posix()]
            if not windows:
                args.append('--without-intro')
            self.assertEqual(cmd[cmd.index('--') + 1:], args)
            self.assertEqual((cwd / 'Navel.mp4').read_bytes(), b'Navel.mp4')
            members = pack.read((cwd / 'Wingless.pck').read_bytes())
            self.assertEqual(members['qa/bench_startup.gd'], bench.PROBE.read_bytes())
            self.assertEqual(members['formal/title_startup.gd'], cwd.name.encode())
            row = measurement(windows, private=str(self.root))
            if cwd.name == 'b':
                row.update(draws=0, next_draws=0, low=180, next_low=180, ready_ms=11000)
            log = bench.PREFIX + json.dumps(row)
            if windows:
                profile = self.root / env['WINGLESS_BENCH_PROFILE']
                self.assertIn(profile.name, (cwd / 'override.cfg').read_text())
                self.assertEqual(Path(cmd[0]).read_bytes(), b'Wingless.exe')
                Path(cmd[cmd.index('--log-file') + 1]).write_text('PROFILE OK ' + profile.name + '\n' + log)
                log = ''
            else:
                profile = Path(env['HOME'])
                self.assertEqual(Path(cmd[0]).read_bytes(), b'launcher')
                for key in ('XDG_DATA_HOME', 'XDG_CONFIG_HOME', 'XDG_CACHE_HOME'):
                    self.assertEqual(Path(env[key]).parent, profile)
            self.assertTrue(profile.is_dir())
            self.assertNotIn(profile, profiles)
            profiles.add(profile)
            return mock.Mock(returncode=0, stdout=log.encode())

        self.run_child.side_effect = child
        candidate = self.b if windows else self.client
        original = [bench.digest(p) for p in (self.a, self.b, self.client / 'Wingless.pck')]
        data = bench.portable_data
        with mock.patch.object(data, 'verify_runtime', wraps=data.verify_runtime) as verify:
            bench.benchmark(self.game, self.a, candidate, 2, self.out, without_intro=not windows)
            verify.assert_called_once()
        self.assertEqual(original, [bench.digest(p) for p in (self.a, self.b, self.client / 'Wingless.pck')])
        self.assertEqual(len(profiles), 4)
        self.assertFalse(any(p.exists() for p in profiles))
        lines = self.out.read_text().splitlines()
        self.assertNotIn(str(self.root), '\n'.join(lines))
        header, *rows, footer = map(json.loads, lines)
        self.assertFalse(any('private' in r for r in rows))
        self.assertEqual(header['sha256']['a'], original[0])
        self.assertEqual(header['sha256']['b'], original[1 if windows else 2])
        self.assertEqual(header['intro'], windows)
        self.assertEqual([r['run'] for r in rows], [1, 1, 2, 2])
        self.assertEqual(''.join(r['build'] for r in rows), 'abba')
        self.assertEqual(footer['median']['ready_ms'], dict(a=12000, b=11000, b_lower=2))
        self.assertEqual(footer['median']['both_ms']['b_lower'], 0 if windows else 2)

    def test_windows_full_intro(self):
        self.exercise(True)

    def test_linux_without_intro(self):
        self.exercise(False)

    def test_interrupted_launch(self):
        candidate = self.b if bench.WINDOWS else self.client
        self.run_child.side_effect = bench.subprocess.TimeoutExpired('stub', 180)
        with self.assertRaises(bench.subprocess.TimeoutExpired):
            bench.benchmark(self.game, self.a, candidate, 1, self.out)
        self.assertEqual(len(self.out.read_text().splitlines()), 1)
        self.assertFalse(self.run_child.call_args.kwargs['cwd'].exists())
        self.assertFalse(list(self.root.glob('WinglessBench-*')))

    def test_changed_display(self):
        candidate = self.b if bench.WINDOWS else self.client
        with mock.patch.object(bench, 'sample', side_effect=[measurement(), measurement(renderer='Other')]):
            with self.assertRaisesRegex(RuntimeError, 'adapter changed'):
                bench.benchmark(self.game, self.a, candidate, 1, self.out)
        self.assertNotIn('median', self.out.read_text())

    def test_paired_wins(self):
        a = [dict(ready_ms=t) for t in (7, 1, 6, 4)]
        b = [dict(ready_ms=t) for t in (2, 4, 3, 4)]
        self.assertEqual(bench.compare(dict(a=a, b=b))['ready_ms'], dict(a=5, b=3.5, b_lower=2))
        with self.assertRaises(ValueError):
            bench.compare(dict(a=a, b=b[:-1]))

    def test_guards(self):
        candidate = self.b if bench.WINDOWS else self.client
        self.out.write_text('existing')
        for path in (self.out, self.game / 'new.jsonl', self.root / 'test.json'):
            with self.assertRaises(ValueError):
                bench.benchmark(self.game, self.a, candidate, 1, path)
        self.assertEqual(self.out.read_text(), 'existing')
        for name in ('Navel.mp4', 'WinglessStory.wdb'):
            path = self.game / name
            path.write_bytes(b'x' * len(name))
            with self.assertRaisesRegex(ValueError, 'beta1 data'):
                bench.benchmark(self.game, self.a, candidate, 1, self.root / 'new.jsonl')
            path.write_bytes(name.encode())
        self.run_child.assert_not_called()


if __name__ == '__main__':
    unittest.main()
