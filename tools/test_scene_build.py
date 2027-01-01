"""Scene compilation tests using a disposable project and no native libraries."""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import build
import pack


class SceneBuild(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.game = self.root / 'game'
        (self.game / 'fast').mkdir(parents=True)
        (self.game / 'fast/raster.gdextension').write_bytes(b'Windows descriptor')
        (self.game / 'fast/controller.gd').write_bytes(b'extends Node\n')
        (self.game / '.godot/imported').mkdir(parents=True)
        (self.game / '.godot/imported/font').write_bytes(b'cache')
        (self.game / '.godot/extension_list.cfg').write_bytes(b'res://fast/raster.gdextension\n')
        (self.game / 'project.godot').write_bytes(b'config_version=5\n')
        (self.game / 'title.tscn').write_bytes(b'changed')
        (self.root / 'assets').mkdir()
        for name, records in {
            'members': {},
            'editable': {'title.tscn': ['title.scn', pack.sha(b'original')]},
            'config': {'project.godot': pack.sha((self.game / 'project.godot').read_bytes())},
        }.items():
            (self.root / 'assets' / (name + '.json')).write_text(json.dumps(records), encoding='utf8')
        self.cli = SimpleNamespace(modified=True, compile_check=False, godot=None, runtime=None, output=None)
        self.host = SimpleNamespace(name='posix', environ={})
        override = patch.multiple(build, ROOT=self.root, GAME=self.game, os=self.host)
        override.start()
        self.addCleanup(override.stop)

    def test_cross_build_keeps_local_extension_list_and_packs_compiled_data(self):
        self.host.environ['GODOT'] = 'editor from environment'
        paths = []

        def compile_scene(project, stage, engine, edits, members):
            paths.append(project)
            self.assertEqual(engine, self.host.environ['GODOT'])
            self.assertFalse((project / 'fast/raster.gdextension').exists())
            self.assertFalse((project / '.godot/extension_list.cfg').exists())
            self.assertTrue((project / 'fast/controller.gd').is_file())
            self.assertEqual((project / '.godot/imported/font').read_bytes(), b'cache')
            (project / '.godot/imported/font').write_bytes(b'new cache')
            members[edits['title.tscn']] = b'compiled scene'

        with patch.object(build, '_compile_project', compile_scene):
            result = pack.read(build.assemble(self.cli))
        self.assertEqual(result['title.scn'], b'compiled scene')
        self.assertFalse(paths[0].exists())
        self.assertEqual((self.game / '.godot/imported/font').read_bytes(), b'cache')
        self.assertEqual((self.game / '.godot/extension_list.cfg').read_bytes(), b'res://fast/raster.gdextension\n')

    def test_windows_uses_original_project_and_command_line_engine(self):
        self.host.name = 'nt'
        self.host.environ['GODOT'] = 'not the selected engine'
        self.cli.godot = Path('explicit editor')
        with patch.object(build, '_compile_project') as compile_scene:
            build.assemble(self.cli)
        project, _, engine, _, _ = compile_scene.call_args.args
        self.assertEqual((project, engine), (self.game, self.cli.godot))

    def test_missing_editor_for_changed_scene(self):
        with self.assertRaisesRegex(ValueError, '--godot'):
            build.assemble(self.cli)


if __name__ == '__main__':
    unittest.main()
