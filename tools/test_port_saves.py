"""Start fresh Godot processes to test lease recovery without accessing a player's profile."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


def main():
    tools = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory(prefix='wingless-saves-') as work:
        folder = Path(work).resolve()
        project = folder / 'test'
        (project/'formal').mkdir(parents=True)
        for script in ['progress_domain.gd', 'profile_progress_receipt.gd']:
            shutil.copyfile(tools.parent/'game/formal'/script, project/'formal'/script)
        shutil.copyfile(tools / 'test_port_saves.gd', project / 'test.gd')
        (project/'project.godot').write_text(
            'config_version=5\n[application]\nconfig/name="Wingless storage test"\n', encoding='utf-8')
        env = dict(os.environ, HOME=work, XDG_DATA_HOME=work, APPDATA=work, LOCALAPPDATA=work)
        for stage in ('first', 'recover'):
            run = subprocess.run([os.environ.get('GODOT', 'godot'), '--headless', '--path', project,
                                  '--script', 'res://test.gd', '--', folder.as_posix(), stage],
                                 env=env, timeout=30, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            if run.returncode or 'ERROR:' in run.stdout or 'PASS isolated saves ' + stage not in run.stdout:
                raise ValueError(run.stdout[-1500:])
            print('PASS isolated saves', stage)


if __name__ == '__main__':
    main()
