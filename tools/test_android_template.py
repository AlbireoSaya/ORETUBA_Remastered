"""Offline app identity and upgrade checks without exporting a game."""
from argparse import Namespace
import io
from pathlib import Path
import unittest
from unittest.mock import patch
import zipfile

import android_template as template
import ports


class AndroidEngine(unittest.TestCase):
    def test_repack_manifest_and_align_native_libraries(self):
        source, dest = io.BytesIO(), io.BytesIO()
        manifest = 'AndroidManifest.xml'
        lib = 'lib/arm64-v8a/libgodot_android.so'
        with zipfile.ZipFile(source, 'w') as z:
            z.writestr(manifest, b'original', zipfile.ZIP_DEFLATED)
            z.writestr(lib, b'native')
            z.writestr('assets/script', b'script', zipfile.ZIP_DEFLATED)
        with patch.object(template.android_manifest, 'single_task', return_value=b'adjusted') as adjust:
            template.prepare_engine(source, dest)
            adjust.assert_called_once_with(b'original')
        with zipfile.ZipFile(dest) as z:
            self.assertEqual(z.namelist(), [manifest, lib, 'assets/script'])
            self.assertEqual(z.read(manifest), b'adjusted')
            self.assertEqual(z.read(lib), b'native')
            self.assertEqual(z.read('assets/script'), b'script')
            self.assertEqual(z.getinfo('assets/script').compress_type, zipfile.ZIP_DEFLATED)
            info = z.getinfo(lib)
            self.assertEqual(info.compress_type, zipfile.ZIP_STORED)
            self.assertEqual((info.header_offset + 30 + len(lib) + len(info.extra)) % 16384, 0)

    def test_invalid_manifest_stops_before_output(self):
        source, dest = io.BytesIO(), io.BytesIO()
        with zipfile.ZipFile(source, 'w') as z:
            z.writestr('AndroidManifest.xml', b'invalid')
        with self.assertRaises(ValueError):
            template.prepare_engine(source, dest)
        self.assertEqual(dest.getvalue(), b'')


class AndroidVersions(unittest.TestCase):
    def test_bundled_title_avoids_filesystem_preload(self):
        name = 'fast/title_buffer.gd'
        original = (template.BASE.parent / 'game' / name).read_text(encoding='utf-8')
        text = template.replace(original, *template.PATCHES[name])
        self.assertLess(text.index('_expires=Time.get_ticks_msec()'),
                        text.index('if _root.begins_with("res://wingless-data/"):return'))
        self.assertIn('return\n\t_worker=Thread.new()', text)
        self.assertEqual(text[text.index('func _process('):], original[original.index('func _process('):])

    def test_channels_and_versions(self):
        packages = {template.APP_ID, template.PREVIEW_ID, template.QA_ID, 'org.wingless.remastered'}
        self.assertEqual(len(packages), 4)
        for package in packages:
            preset = ports.preset('android', package)
            config = template.versioned(preset, 212, '1.0.1-preview.2')
            self.assertEqual(config.count('version/code=212\n'), 1)
            self.assertIn('version/name="1.0.1-preview.2"\n', config)
            self.assertIn('package/unique_name="' + package + '"', config)
            self.assertIn('permissions/internet=false', config)

    def test_invalid_versions(self):
        preset = ports.preset('android', template.APP_ID)
        for code, name in [(0, '1.0'), (2100000001, '1'), (1, ''), (1, '1"\nfoo="x'), (1, '2/3')]:
            with self.subTest(code=code, name=name), self.assertRaises(ValueError):
                template.versioned(preset, code, name)

    def test_check_manifest(self):
        args = Namespace(identifier=template.PREVIEW_ID, version_code=2,
                         version_name='1.0-b2', aapt='aapt')
        info = (f"package: name='{args.identifier}' versionCode='2' versionName='1.0-b2'\n"
                "sdkVersion:'24'\ntargetSdkVersion:'36'\n")
        with patch.object(template.subprocess, 'check_output', return_value=info.encode()):
            template.check_manifest(Path('example'), args)
        for invalid in (info.replace(args.identifier, template.APP_ID),
                        info.replace("Code='2'", "Code='3'"),
                        info.replace("targetSdkVersion:'36'", "targetSdkVersion:'35'"),
                        info + 'application-debuggable', info + "uses-permission: name='android.permission.INTERNET'"):
            with (patch.object(template.subprocess, 'check_output', return_value=invalid.encode()),
                  self.assertRaises(ValueError)):
                template.check_manifest(Path('example'), args)


if __name__ == '__main__':
    unittest.main()
