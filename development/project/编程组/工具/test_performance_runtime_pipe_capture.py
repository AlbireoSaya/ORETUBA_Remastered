import json
import os
from pathlib import Path
import sys
import tempfile
import textwrap
import threading
import time
import unittest
from unittest import mock

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import performance_runtime as runtime


STAGING_ROOT = HERE / '_runs'
STAGING_ROOT.mkdir(parents=True, exist_ok=True)
_RUN_ROOT = Path(tempfile.mkdtemp(prefix='pipe-capture-test-owned_', dir=str(STAGING_ROOT)))


def _pid_alive(pid):
    if os.name == 'nt':
        import ctypes
        from ctypes import wintypes
        kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel32.OpenProcess.restype = wintypes.HANDLE
        kernel32.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        handle = kernel32.OpenProcess(0x1000, False, int(pid))
        if not handle:
            return False
        try:
            code = wintypes.DWORD()
            if not kernel32.GetExitCodeProcess(handle, ctypes.byref(code)):
                return False
            return code.value == 259
        finally:
            kernel32.CloseHandle(handle)
    try:
        fields = (Path('/proc') / str(pid) / 'stat').read_bytes().split()
    except FileNotFoundError:
        if Path('/proc').is_dir():
            return False
    except OSError:
        pass
    else:
        if len(fields) > 2 and fields[2] == b'Z':
            return False
    try:
        os.kill(int(pid), 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


class PerformanceRuntimePipeCaptureTests(unittest.TestCase):
    def setUp(self):
        self.case_dir = Path(tempfile.mkdtemp(prefix=self._testMethodName + '_', dir=str(_RUN_ROOT)))
        self.cwd = self.case_dir / 'cwd'
        self.evidence = self.case_dir / 'evidence'
        self.cwd.mkdir()
        self.evidence.mkdir()

    def _script(self, name, source):
        path = self.case_dir / name
        path.write_text(textwrap.dedent(source).lstrip(), encoding='utf-8')
        return path

    def _execute(self, argv, timeout, join_timeout=30.0):
        box = {}
        def target():
            try:
                box['result'] = runtime.execute(argv, self.cwd, timeout, self.evidence)
            except BaseException as exc:
                box['error'] = exc
        thread = threading.Thread(target=target, name='runtime-execute-watchdog', daemon=True)
        thread.start()
        thread.join(join_timeout)
        if thread.is_alive():
            self.fail('runtime.execute did not return within %.1fs' % join_timeout)
        if 'error' in box:
            raise box['error']
        return box['result']

    def _assert_success(self, result):
        self.assertEqual(result.get('returncode'), 0)
        self.assertFalse(result.get('timed_out'))
        self.assertIs(result.get('cleanup_ok'), True)
        self.assertFalse(result.get('launch_error'))
        self.assertFalse(result.get('capture_error'))
        self.assertIsInstance(result.get('pid'), int)
        self.assertGreater(result['pid'], 0)

    def test_public_capture_limit_contract(self):
        self.assertTrue(hasattr(runtime, 'MAX_CAPTURE_BYTES'))
        self.assertEqual(runtime.MAX_CAPTURE_BYTES, 64 * 1024 * 1024)

    def test_simultaneous_streams_beyond_pipe_buffer_are_exact(self):
        script = self._script('both_streams.py', '''
            import os
            import stat
            import sys
            import threading

            mode1 = os.fstat(1).st_mode
            mode2 = os.fstat(2).st_mode
            if stat.S_ISREG(mode1) or stat.S_ISREG(mode2):
                os.write(2, b'child standard handles are regular files' + bytes([10]))
                raise SystemExit(3)
            if os.name != 'nt' and (not stat.S_ISFIFO(mode1) or not stat.S_ISFIFO(mode2)):
                os.write(2, b'child standard handles are not pipes' + bytes([10]))
                raise SystemExit(4)

            total = int(sys.argv[1])

            def pump(fd, byte):
                block = byte * 8192
                left = total
                while left:
                    count = min(left, len(block))
                    os.write(fd, block[:count])
                    left -= count

            threads = [
                threading.Thread(target=pump, args=(1, b'O')),
                threading.Thread(target=pump, args=(2, b'E')),
            ]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
        ''')
        total = 2 * 1024 * 1024
        result = self._execute([sys.executable, '-B', str(script), str(total)], 30.0)
        self._assert_success(result)
        stdout_bytes = (self.evidence / 'stdout.bin').read_bytes()
        stderr_bytes = (self.evidence / 'stderr.bin').read_bytes()
        self.assertEqual(len(stdout_bytes), total)
        self.assertEqual(len(stderr_bytes), total)
        self.assertEqual(stdout_bytes, b'O' * total)
        self.assertEqual(stderr_bytes, b'E' * total)

    def test_environment_and_small_exact_capture(self):
        script = self._script('env_probe.py', '''
            import json
            import os
            import sys

            payload = {
                'cwd': os.getcwd(),
                'TEMP': os.environ.get('TEMP'),
                'TMP': os.environ.get('TMP'),
                'TMPDIR': os.environ.get('TMPDIR'),
                'PYTHONDONTWRITEBYTECODE': os.environ.get('PYTHONDONTWRITEBYTECODE'),
            }
            os.write(1, json.dumps(payload, sort_keys=True).encode('utf-8'))
            os.write(2, b'env-ok')
        ''')
        result = self._execute([sys.executable, '-B', str(script)], 20.0)
        self._assert_success(result)
        stderr_bytes = (self.evidence / 'stderr.bin').read_bytes()
        self.assertEqual(stderr_bytes, b'env-ok')
        payload = json.loads((self.evidence / 'stdout.bin').read_text(encoding='utf-8'))
        self.assertEqual(os.path.normcase(os.path.abspath(payload['cwd'])),
                         os.path.normcase(os.path.abspath(str(self.cwd))))
        for key in ('TEMP', 'TMP', 'TMPDIR'):
            self.assertIsNotNone(payload[key])
            self.assertEqual(os.path.normcase(os.path.abspath(payload[key])),
                             os.path.normcase(os.path.abspath(str(self.cwd))))
        self.assertEqual(payload['PYTHONDONTWRITEBYTECODE'], '1')

    def test_launch_failure_is_reported_without_hang(self):
        missing = self.case_dir / 'missing-executable.exe'
        result = self._execute([str(missing)], 5.0, join_timeout=15.0)
        self.assertTrue(result.get('launch_error'))
        self.assertFalse(result.get('timed_out'))
        self.assertIsNone(result.get('returncode'))

    def test_timeout_cleans_child_and_descendant(self):
        script = self._script('timeout_tree.py', '''
            import os
            import subprocess
            import sys
            import time

            grandchild = subprocess.Popen([sys.executable, '-B', '-c', 'import time; time.sleep(60)'])
            os.write(1, (str(grandchild.pid) + chr(10)).encode('ascii'))
            time.sleep(60)
        ''')
        result = self._execute([sys.executable, '-B', str(script)], 2.0, join_timeout=20.0)
        self.assertTrue(result.get('timed_out'))
        self.assertIs(result.get('cleanup_ok'), True)
        raw = (self.evidence / 'stdout.bin').read_text(encoding='ascii', errors='replace').strip()
        lines = [line for line in raw.splitlines() if line.strip().isdigit()]
        self.assertTrue(lines, 'child did not report the descendant pid')
        pid = int(lines[-1])
        deadline = time.monotonic() + 10.0
        while _pid_alive(pid) and time.monotonic() < deadline:
            time.sleep(0.05)
        self.assertFalse(_pid_alive(pid), 'descendant pid %d survived cleanup' % pid)

    def test_capture_overflow_is_bounded_and_fail_closed(self):
        script = self._script('overflow.py', '''
            import os
            import sys
            import threading

            total = int(sys.argv[1])

            def pump(fd, byte):
                block = byte * 8192
                left = total
                while left:
                    try:
                        count = os.write(fd, block[:min(left, len(block))])
                    except (BrokenPipeError, OSError):
                        return
                    left -= count

            threads = [
                threading.Thread(target=pump, args=(1, b'O')),
                threading.Thread(target=pump, args=(2, b'E')),
            ]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
        ''')
        cap = 4096
        with mock.patch.object(runtime, 'MAX_CAPTURE_BYTES', cap):
            result = self._execute([sys.executable, '-B', str(script), str(1024 * 1024)], 30.0)
        self.assertTrue(result.get('capture_error'))
        self.assertIs(result.get('cleanup_ok'), True)
        self.assertLessEqual((self.evidence / 'stdout.bin').stat().st_size, cap)
        self.assertLessEqual((self.evidence / 'stderr.bin').stat().st_size, cap)
        self.assertFalse(result.get('timed_out'))


if __name__ == '__main__':
    unittest.main(verbosity=2)
