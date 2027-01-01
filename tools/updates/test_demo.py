"""Drive real Tk buttons and worker jobs. Only the OS picker and confirmation are stubbed."""
import shutil
import tempfile
import time
import tkinter as tk
import unittest
from pathlib import Path
from unittest.mock import patch

import demo
import demo_packages
import update
import update_bundle as bundle


def confirm_rollback(_title, _message, *, parent):
    # A recording mock retains parent in a cycle. A later worker can
    # then finalize the previous Tcl interpreter off the Tk thread.
    return bool(parent.winfo_exists())


class DemoTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)
        packages = self.path / 'packages'
        self.signing = demo_packages.Ed25519PrivateKey.generate()
        with patch.object(demo_packages, 'Ed25519PrivateKey') as keys:
            keys.generate.return_value = self.signing
            self.public = bundle.key(demo_packages.create(packages))
        self.assertEqual(list(packages.glob('*.pem')), [packages / 'demo-public.pem'])
        self.v1, self.v2 = sorted(packages.glob('*.zip'))
        self.save = self.path / 'formal-saves' / 'slot'
        self.save.parent.mkdir()
        self.save.write_bytes(b'unchanged')
        try:
            self.root = tk.Tk()
            self.ui = demo.Demo(self.root, self.public, 'linux', self.path / 'demo-store')
        except tk.TclError as error:
            if hasattr(self, 'root'):
                self.root.destroy()
            if 'display' in str(error).lower() or 'cannot render Chinese' in str(error):
                self.skipTest(str(error))
            raise
        self.addCleanup(self.ui.close)
        self.root.update()

    def tearDown(self):
        self.assertEqual(self.save.read_bytes(), b'unchanged')

    def wait(self):
        deadline = time.monotonic() + 10
        while self.ui.job is not None:
            self.root.update()
            self.assertLess(time.monotonic(), deadline, 'UI worker timed out')
            time.sleep(0.01)
        self.root.update()

    def choose(self, path):
        with patch.object(demo.filedialog, 'askopenfilename', return_value=str(path)):
            self.ui.select.invoke()
        self.assertTrue(self.ui.apply.instate(['disabled']))
        self.wait()

    def test_full_delta_and_rollback(self):
        self.assertEqual(self.ui.current.cget('text'), 'v0')
        self.assertEqual(self.ui.highest.cget('text'), 'v0')
        self.assertTrue(self.ui.restore.instate(['disabled']))
        self.choose(self.v2)
        self.assertTrue(self.ui.apply.instate(['disabled']))
        self.assertIn('需要 v1，当前是 v0', self.ui.details.cget('text'))
        for number, archive in enumerate((self.v1, self.v2), 1):
            self.choose(archive)
            self.assertEqual(self.ui.target.cget('text'), f'v{number}')
            self.assertTrue(self.ui.apply.instate(['!disabled']))
            self.ui.apply.invoke()
            self.wait()
            self.assertEqual(self.ui.current.cget('text'), f'v{number}')
            self.assertEqual(self.ui.status.cget('text'), '安装完成')
        with patch.object(demo.messagebox, 'askokcancel', confirm_rollback):
            self.ui.restore.invoke()
        self.wait()
        self.assertEqual(self.ui.current.cget('text'), 'v1')
        self.assertEqual(self.ui.highest.cget('text'), 'v2')
        self.assertEqual(update.get_state(*self.ui.params)['highest'], 2)
        self.choose(self.v2)
        self.assertTrue(self.ui.apply.instate(['disabled']))
        self.assertIn('版本不匹配', self.ui.details.cget('text'))
        self.assertIn('高于 v2', self.ui.details.cget('text'))

    def test_committed_state_needs_no_second_lock(self):
        self.choose(self.v1)
        with patch.object(update, 'get_state', side_effect=BlockingIOError()) as reread:
            self.ui.apply.invoke()
            self.wait()
            self.assertEqual(self.ui.status.cget('text'), '安装完成')
            self.assertEqual(self.ui.current.cget('text'), 'v1')
            with patch.object(demo.messagebox, 'askokcancel', confirm_rollback):
                self.ui.restore.invoke()
            self.wait()
            self.assertEqual(self.ui.status.cget('text'), '回退完成')
            self.assertEqual(self.ui.current.cget('text'), 'v0')
            self.assertEqual(self.ui.highest.cget('text'), 'v1')
            reread.assert_not_called()

    def test_refresh_after_external_change(self):
        update.install(self.v1, *self.ui.params)
        self.choose(self.v1)
        self.assertEqual(self.ui.current.cget('text'), 'v1')
        self.assertEqual(self.ui.highest.cget('text'), 'v1')
        self.assertTrue(self.ui.restore.instate(['!disabled']))
        update.rollback(*self.ui.params)
        with patch.object(demo.messagebox, 'askokcancel', confirm_rollback):
            self.ui.restore.invoke()
        self.wait()
        self.assertEqual(self.ui.current.cget('text'), 'v0')
        self.assertEqual(self.ui.highest.cget('text'), 'v1')
        self.assertTrue(self.ui.restore.instate(['disabled']))
        self.assertIn('变化', self.ui.details.cget('text'))

    def test_repair_preserves_intact_fallback(self):
        for path in (self.v1, self.v2):
            self.choose(path)
            self.ui.apply.invoke()
            self.wait()
        broken = self.ui.store / 'versions' / self.ui.state['active']
        (broken / 'formal_data/text/common.txt').unlink()
        delta = self.path / 'delta.zip'
        base = self.path / 'v2'
        (base / 'formal_data/text').mkdir(parents=True)
        (base / 'formal_data/text/common.txt').write_bytes(b'An unchanged sample file.\n')
        bundle.pack(base, delta, self.signing, 'all', 3, base, 2)
        self.choose(delta)
        self.assertTrue(self.ui.apply.instate(['disabled']))
        self.assertIn('全量包修复', self.ui.details.cget('text'))
        source = self.path / 'repair'
        source.mkdir()
        (source / 'WinglessStory.wdb').write_bytes(b'demo snapshot')
        path = self.path / 'repair.zip'
        bundle.pack(source, path, self.signing, 'all', 3)
        self.choose(path)
        self.ui.apply.invoke()
        self.wait()
        self.assertEqual(self.ui.current.cget('text'), 'v3')
        self.assertEqual(self.ui.restore.cget('text'), '恢复至 v1')
        self.assertIn('未通过完整性检查', self.ui.details.cget('text'))
        with patch.object(demo.messagebox, 'askokcancel', confirm_rollback):
            self.ui.restore.invoke()
        self.wait()
        self.assertEqual(self.ui.current.cget('text'), 'v1')
        self.assertEqual(self.ui.highest.cget('text'), 'v3')
        self.assertTrue(self.ui.restore.instate(['disabled']))

    def test_replaced_after_review_and_wrong_signer(self):
        self.choose(self.v1)
        foreign = self.path / 'other'
        demo_packages.create(foreign)
        shutil.copyfile(foreign / self.v1.name, self.v1)
        self.ui.apply.invoke()
        self.wait()
        self.assertIn('签名验证失败', self.ui.details.cget('text'))
        self.assertEqual(self.ui.current.cget('text'), 'v0')
        self.choose(self.v1)
        self.assertTrue(self.ui.apply.instate(['disabled']))
        self.assertIn('签名验证失败', self.ui.details.cget('text'))
        self.assertEqual(update.get_state(*self.ui.params)['highest'], 0)


if __name__ == '__main__':
    unittest.main()
