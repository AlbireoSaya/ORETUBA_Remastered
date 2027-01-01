"""Check both source representations used by the startup snapshots.

The editor sees a separate snow data file. Windows PCKs embed it in the
source. A passing editor-only check cannot detect a stale PCK identity.
After changing an input, requalify the full parsers in test_startup_catalogs.gd.
"""
import json
import re
import unittest

import build
import pack
import script_tokens


class StartupSources(unittest.TestCase):
    def check_dependencies(self, scripts, files):
        self.assertEqual(len(files), len(set(files)))
        for name in scripts:
            code = (build.GAME / name).read_text(encoding='utf-8')
            for dependency in re.findall(r'preload\(\s*["\']res://([^"\']+)["\']', code):
                self.assertIn(dependency, files, f'{name} preloads {dependency}')

    def check_catalog(self, reader):
        source = (build.GAME / reader).read_text(encoding='utf-8')

        def inputs(field):
            array = source.split('const ' + field + ' := [', 1)[1].split(']', 1)[0]
            return re.findall(r'"([^"]+)"', array)

        validators = inputs('VALIDATORS')
        original = json.loads(source.split('var original := ', 1)[1].splitlines()[0])
        self.assertEqual(set(validators), set(original))
        # The visual catalog uses both sibling names and absolute paths.
        # Both programs preload their own reader, outside the digest.
        files = [name.removeprefix('res://') if name.startswith('res://') else 'formal/' + name
                 for name in validators + inputs('A1_EXTRA')]
        self.check_dependencies(files, [reader, *files])
        members = {name: pack.payload(build.ROOT, 'game/' + name) for name in files}
        members.update({name: (build.GAME / name).read_bytes() for name in script_tokens.READERS})
        self.assertFalse(set(files).intersection(script_tokens.targets(members)))
        for name in files:
            self.assertEqual(pack.sha(members[name]), pack.sha((build.GAME / name).read_bytes()), name)
        digest = pack.sha('\n'.join(pack.sha(members[name]) for name in files).encode())
        self.assertEqual(source.split('const A1_RAW_SHA256 := "', 1)[1].split('"', 1)[0], digest, reader)

    def test_visual_catalog(self):
        self.check_catalog('formal/ot_approx_scene_catalog.gd')

    def test_cue_catalog(self):
        self.check_catalog('formal/session_cue_catalog.gd')

    def check_inventory(self, reader, scripts, resources, pin):
        source = (build.GAME / 'formal' / reader).read_text(encoding='utf-8')

        def paths(field):
            array = source.split('const ' + field + ' := [', 1)[1].split(']', 1)[0]
            result = re.findall(r'"res://([^"]+)"', array)
            self.assertTrue(result, field)
            return result

        validators = paths(scripts)
        files = validators + paths(resources)
        self.check_dependencies(validators, files)

        # Even a source-only checkout can check the editor inventory using
        # the immutable runtime input pins for missing, untracked data.
        inputs = build.manifest('runtime-inputs')
        snow = 'private_native/snow.json'
        editor = []
        for name in [*files, snow]:
            path = build.GAME / name
            editor.append(pack.sha(path.read_bytes()) if path.is_file() else inputs['game/' + name][-1])
        digest = pack.sha('\n'.join(editor).encode())
        self.assertEqual(source.split(f'const EDITOR_{pin}_SHA256 := "', 1)[1].split('"', 1)[0],
                         digest, reader + ' (editor)')
        if any(not (build.GAME / name).is_file() for name in [*files, snow]):
            return
        members = {name: pack.payload(build.ROOT, 'game/' + name) for name in files}
        members.update({name: (build.GAME / name).read_bytes() for name in script_tokens.READERS})
        self.assertFalse(set(files).intersection(script_tokens.targets(members)))
        digest = pack.sha('\n'.join(pack.sha(members[name]) for name in files).encode())
        self.assertEqual(source.split(f'const SOURCE_{pin}_SHA256 := "', 1)[1].split('"', 1)[0],
                         digest, reader + ' (PCK)')

    def test_stage(self):
        self.check_inventory('main_opening_stage_witness.gd', 'VALIDATORS', 'VALIDATOR_RESOURCES', 'VALIDATORS')

    def test_optional(self):
        self.check_inventory('presentation_optional_inputs.gd', 'CODE_SCRIPTS', 'CODE_RESOURCES', 'CODE')

    def test_capture_hooks(self):
        clock = (build.GAME / 'fast/clock.gd').read_text(encoding='utf-8')
        pins = json.loads(clock.split('const SCRIPTS := ', 1)[1].split('\nconst ', 1)[0])
        self.assertEqual(set(pins), {'formal/presentation.gd', 'formal/np_r10_audio.gd',
                                     'formal/age_intermission.gd', 'formal/ui/h12_reading_note.gd'})
        # Same ordered JSON as the offline clock's original integration tool.
        digest = pack.sha(json.dumps(pins, sort_keys=True).encode())
        self.assertIn(f'const OVERLAY_SHA256 := "{digest}"', clock)
        for name, item in pins.items():
            with self.subTest(hook=name):
                self.assertEqual(pack.sha((build.GAME / name).read_bytes()), item['patched_sha256'])


if __name__ == '__main__':
    unittest.main()
