"""Check both source representations used by the startup snapshots.

The editor sees a separate snow data file. Windows PCKs embed it in the
source. A passing editor-only check cannot detect a stale PCK identity.
After changing an input, requalify the full parsers in test_startup_catalogs.gd.
"""
import re
import unittest

import build
import pack
import script_tokens


class StartupSources(unittest.TestCase):
    def check_inventory(self, reader, scripts, resources, pin):
        source = (build.GAME / 'formal' / reader).read_text(encoding='utf-8')

        def paths(field):
            array = source.split('const ' + field + ' := [', 1)[1].split(']', 1)[0]
            result = re.findall(r'"res://([^"]+)"', array)
            self.assertTrue(result, field)
            return result

        validators = paths(scripts)
        files = validators + paths(resources)
        self.assertEqual(len(files), len(set(files)))
        for name in validators:
            code = (build.GAME / name).read_text(encoding='utf-8')
            for dependency in re.findall(r'preload\(\s*["\']res://([^"\']+)["\']', code):
                self.assertIn(dependency, files, f'{name} preloads {dependency}')

        # Even a source-only checkout can check the editor inventory using
        # the immutable runtime input pins for missing, untracked data.
        inputs = build.manifest('runtime-inputs')
        snow = 'private_native/snow.json'
        editor = []
        for name in [*files, snow]:
            path = build.GAME / name
            editor.append(pack.sha(path.read_bytes()) if path.is_file() else inputs['game/' + name][-1])
        digest = pack.sha('\n'.join(editor).encode())
        self.assertIn(f'const EDITOR_{pin}_SHA256 := "{digest}"', source)
        if any(not (build.GAME / name).is_file() for name in [*files, snow]):
            return
        members = {name: pack.payload(build.ROOT, 'game/' + name) for name in files}
        members.update({name: (build.GAME / name).read_bytes() for name in script_tokens.READERS})
        self.assertFalse(set(files).intersection(script_tokens.targets(members)))
        digest = pack.sha('\n'.join(pack.sha(members[name]) for name in files).encode())
        self.assertIn(f'const SOURCE_{pin}_SHA256 := "{digest}"', source)

    def test_stage(self):
        self.check_inventory('main_opening_stage_witness.gd', 'VALIDATORS', 'VALIDATOR_RESOURCES', 'VALIDATORS')

    def test_optional(self):
        self.check_inventory('presentation_optional_inputs.gd', 'CODE_SCRIPTS', 'CODE_RESOURCES', 'CODE')


if __name__ == '__main__':
    unittest.main()
