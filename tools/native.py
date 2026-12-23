"""Build WinglessRaster with an existing Zig 0.14.1 and the Godot 4.7.2 header."""
import argparse, hashlib, json, os, subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
def digest(p):
    with p.open('rb') as fp:
        return hashlib.file_digest(fp, 'sha256').hexdigest()

def main():
    cli = argparse.ArgumentParser()
    cli.add_argument('--zig', required=True, type=Path)
    cli.add_argument('--include', required=True, type=Path)
    cli.add_argument('--cache', type=Path, default=ROOT/'private/zig')
    cli.add_argument('--output', type=Path, default=ROOT/'game/WinglessRaster.dll')
    cli.add_argument('--verify', action='store_true')
    a = cli.parse_args()
    pins = json.loads((ROOT/'native/inputs.json').read_bytes())
    src = ROOT/'native'
    files = [a.zig, a.include/'gdextension_interface.h',src/'raster.c',*src.glob('*.inc')]
    if a.verify:
        for p in files:
            if pins[p.name] != digest(p):
                raise ValueError(p)
    cache = a.cache.resolve()
    cache.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, ZIG_GLOBAL_CACHE_DIR=str(cache/'global'), ZIG_LOCAL_CACHE_DIR=str(cache/'local'),
               TEMP=str(cache), TMP=str(cache), TMPDIR=str(cache))
    dst = a.output.resolve()
    if dst.exists():
        raise FileExistsError(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    cmd = [a.zig.resolve(),'cc','-target','x86_64-windows-gnu','-march=x86_64','-O3','-fno-fast-math',
           '-ffp-contract=off','-s','-Wall','-Wextra','-Werror','-shared','-I',a.include.resolve(),
           src/'raster.c','-o',dst,'-lbcrypt']
    subprocess.run(cmd, cwd=cache, env=env, check=True)
    print(dst.name,digest(dst))
    if a.verify and digest(dst) != pins['WinglessRaster.dll']:
        raise ValueError('native binary differs from the release')
if __name__ == '__main__':
    main()
