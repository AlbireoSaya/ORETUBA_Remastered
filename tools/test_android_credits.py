"""Render synthetic, full-resolution mobile credit strips in isolation."""
import argparse
from pathlib import Path
import subprocess
import tempfile

def run(game: Path, godot: str, render: bool) -> None:
    with tempfile.TemporaryDirectory(prefix='android-credits-') as folder:
        root = Path(folder)
        (root / 'ports').mkdir()
        script = Path('ports/credit_strip.gd')
        (root / script).write_bytes((game / script).read_bytes())
        (root / 'test.gd').write_bytes(Path(__file__).with_suffix('.gd').read_bytes())
        (root / 'project.godot').write_text(
            'config_version=5\n[application]\nconfig/name="Mobile credits test"\n'
            '[display]\nwindow/size/viewport_width=256\nwindow/size/viewport_height=112\n'
            '[rendering]\nrenderer/rendering_method="gl_compatibility"\n', encoding='utf-8')
        mode = [] if render else ['--headless']
        result = subprocess.run([godot, *mode, '--audio-driver', 'Dummy', '--path', root, '--script', 'test.gd'],
                                timeout=45, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        print(result.stdout, end='')
        if (result.returncode or 'ERROR:' in result.stdout or '7 uploads' not in result.stdout
                or (render and '90 GPU comparisons' not in result.stdout)):
            raise RuntimeError('Mobile credit roll test failed')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, default=Path(__file__).resolve().parents[1] / 'game')
    parser.add_argument('--godot', default='godot')
    parser.add_argument('--render', action='store_true', help='Compare each join with an unbroken GL reference')
    args = parser.parse_args()
    run(args.game, args.godot, args.render)
