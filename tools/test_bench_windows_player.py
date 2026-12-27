"""No game launch or platform dependency. Exercise the Windows benchmark guards."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import bench_windows_player as bench
import pack


class BenchTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.runtime = self.base / 'beta1'
        self.runtime.mkdir()
        (self.runtime / 'formal_data').mkdir()
        self.out = self.base / 'result.jsonl'
        self.log = 'PROFILE OK abc\nSTARTUP {"menu_ms":10,"ready_ms":100,"player_ms":70,"max_frame_gap_ms":30}\n'

    def test_consistent_results(self):
        for args in ((self.log, ''), ('', self.log), (self.log, self.log)):
            row = bench.parse_result(*args, 'abc', 0, 1024)
            self.assertEqual(row['ready_ms'], 100)
            self.assertEqual(row['peak_working_set_kib'], 1024)
        self.assertNotIn('peak_working_set_kib', bench.parse_result('', self.log, 'abc', 0, 0))

    def test_bad_run(self):
        for text, profile, status in [
                (self.log, 'ab', 0), (self.log, 'abc', 1), (self.log + self.log, 'abc', 0),
                (self.log.replace('70', '170'), 'abc', 0), (self.log.replace('PROFILE', 'X'), 'abc', 0),
                (self.log.replace('STARTUP', 'X'), 'abc', 0)]:
            with self.assertRaises(RuntimeError):
                bench.parse_result(text, '', profile, status, 0)
        with self.assertRaises(RuntimeError):
            bench.parse_result('SCRIPT ERROR: bad', self.log, 'abc', 0, 1)

    def test_balanced_summary(self):
        a = [{'ready_ms': t, 'peak_working_set_kib': 20} for t in [14, 6, 9, 10]]
        b = [{'ready_ms': t} for t in [10, 8, 5, 10]]
        self.assertEqual(bench.compare({'a': a, 'b': b}), {'ready_ms': {'a': 9.5, 'b': 9, 'b_lower': 2}})
        with self.assertRaises(ValueError):
            bench.compare({'a': a, 'b': b[:-1]})

    def test_staging(self):
        for i, extra in enumerate(({}, {'portable.gd': b''}, {'qa/runner.gd': b'x'})):
            src = self.runtime / 'game.pck'
            raw = pack.encode({'formal/title_startup.tscn.remap': b'scene', **extra})
            src.write_bytes(raw)
            folder = self.base / f'copy-{i}'
            with mock.patch.object(bench, 'copy_runtime', return_value='original'):
                if extra:
                    with self.assertRaises(ValueError):
                        bench.stage(self.runtime, folder, src)
                else:
                    config, digest = bench.stage(self.runtime, folder, src)
                    self.assertEqual(config, 'original')
                    self.assertEqual(digest, pack.sha(raw))
                    self.assertIn('qa/bench_startup.gd', pack.read((folder / 'Wingless.pck').read_bytes()))
            self.assertEqual(src.read_bytes(), raw)

    def test_wrong_runtime(self):
        dest = self.base / 'copy'
        dest.mkdir()
        (self.runtime / 'Wingless.exe').write_bytes(b'wrong')
        with self.assertRaises(ValueError):
            bench.copy_runtime(self.runtime, dest)
        self.assertEqual(list(dest.iterdir()), [])

    def test_no_overwrite(self):
        self.out.write_bytes(b'original')
        with mock.patch.object(bench, 'os', name='windows') as env:
            env.name = 'nt'
            for path in (self.out, self.runtime / 'new.jsonl', self.base / 'result.pck'):
                with self.assertRaises(ValueError):
                    bench.benchmark(self.runtime, None, None, 1, path)
            with mock.patch.object(bench, 'stage', return_value=('config', 'identical')):
                with self.assertRaises(ValueError):
                    bench.benchmark(self.runtime, None, None, 1, self.base / 'identical.jsonl')
        self.assertEqual(self.out.read_bytes(), b'original')
        self.assertFalse((self.base / 'identical.jsonl').exists())

    def test_order_and_isolation(self):
        profiles = set()

        def sample(folder, data, config, profile):
            self.assertEqual(folder.name, config)
            self.assertEqual(data, self.runtime.resolve() / 'formal_data')
            self.assertTrue((self.base / profile).is_dir())
            self.assertNotIn(profile, profiles)
            profiles.add(profile)
            return {'ready_ms': 100}

        with mock.patch.object(bench, 'os') as env, mock.patch.object(bench, 'stage') as stage, \
                mock.patch.object(bench, 'sample', side_effect=sample), mock.patch('sys.stdout'):
            env.name = 'nt'
            env.environ = {'APPDATA': str(self.base)}
            stage.side_effect = [('a', 'a1'), ('b', 'b1')]
            bench.benchmark(self.runtime, None, None, 2, self.out)
        rows = [json.loads(s) for s in self.out.read_text().splitlines()]
        self.assertEqual(''.join(r['build'] for r in rows[1:-1]), 'abba')
        self.assertEqual(len(profiles), 4)
        self.assertFalse(any((self.base / p).exists() for p in profiles))
        self.assertIn('median', rows[-1])


if __name__ == '__main__':
    unittest.main()
