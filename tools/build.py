"""Reconstruct the final Godot PCK without a previous PCK or installation."""
from pathlib import Path
import argparse, hashlib, json, os, re, shutil, subprocess, tempfile
from pack import payload as source_bytes, PIN, check, sha, encode, read

ROOT = Path(__file__).resolve().parents[1]
GAME = ROOT / 'game'
def manifest(name):
    return json.loads((ROOT / 'assets' / (name+'.json')).read_bytes())

def compile_edits(engine, edits, members):
    stage = ROOT / 'private' / 'edited'
    stage.mkdir(parents=True,exist_ok=True)
    if os.name == 'nt' or not (GAME / 'fast/raster.gdextension').is_file():
        return _compile_project(GAME, stage, engine, edits, members)

    # Godot automatically registers the Windows-only DLL during import. A
    # subsequent Linux editor run then fails before it can check any scenes.
    # Keep the editor's extension list and the actual PCK inputs untouched.
    def omit(directory, entries):
        directory = Path(directory)
        if directory == GAME / '.godot':
            return set(entries) - {'imported'}
        if directory == GAME / 'fast':
            return {'raster.gdextension'}
        return set()

    with tempfile.TemporaryDirectory(prefix='scenes-', dir=stage) as temp:
        project = Path(temp) / 'game'
        shutil.copytree(GAME, project, ignore=omit)
        _compile_project(project, stage, engine, edits, members)


def _compile_project(project, stage, engine, edits, members):
    env = dict(os.environ, APPDATA=str(stage), LOCALAPPDATA=str(stage), TMP=str(stage), TEMP=str(stage))
    common = [engine, '--headless', '--audio-driver','Dummy','--path',project]
    for name, args in [('import',['--import']),('compile',['--script', ROOT/'tools/scenes.gd','--',
                             ROOT/'assets/editable.json',stage])]:
        log = stage/(name+'.log')
        subprocess.run(common+['--log-file', log]+args,env=env,check=True)
        if 'ERROR:' in log.read_text('utf8',errors='replace'):
            raise ValueError(log)
    for logical, target in edits.items():
        if logical.endswith(('.tscn','.tres','.godot')):
            file = stage / target
        else:
            text = (project / (logical+'.import')).read_text('utf8')
            file = project / check(re.search(r'path="res://([^"]+)"',text)[1])
        members[target] = file.read_bytes()

def runtime_check(path, result):
    # Hash the existing runtime inputs as a prospective installation. No output tree is written.
    rows=manifest('install')
    for name,(size,pin) in rows.items():
        if name == 'Wingless.pck':
            if len(result)!=size or sha(result)!=pin:
                raise ValueError(name)
            continue
        target = GAME/name if name in ('override.cfg','WinglessRaster.dll') else path/check(name)
        with target.open('rb') as fp:
            if target.stat().st_size!=size or hashlib.file_digest(fp,'sha256').hexdigest()!=pin:
                raise ValueError(name)
    print('Verified virtual installation',len(rows),'files',sum(row[0] for row in rows.values()),'bytes')

def assemble(cli):
    optimize = getattr(cli, 'optimize_scripts', False)
    if optimize and not cli.modified:
        raise ValueError('--optimize-scripts requires --modified')
    members = {}
    changed = []
    for k,(relative,pin) in manifest('members').items():
        payload = source_bytes(ROOT,relative)
        if sha(payload) != pin:
            changed.append(k)
        members[k] = payload
    editable = manifest('editable')
    editable['project.godot'] = ['project.binary',manifest('config')['project.godot']]
    edits = {k:target for k,(target,pin) in editable.items() if sha((GAME/check(k)).read_bytes()) != pin}
    changed.extend(edits)
    for path in GAME.rglob('*'):
        if path.suffix not in ('.gd','.gdshader','.gdshaderinc','.tscn','.tres'): continue
        key = path.relative_to(GAME).as_posix()
        if key.startswith('.godot/') or key in members or key in editable: continue
        if path.suffix in ('.tscn','.tres'):
            raise ValueError('Register new scene in assets/editable.json before export: '+key)
        members[key] = path.read_bytes()
        changed.append(key)
    if changed and not cli.modified:
        raise ValueError('Edits detected. Use --modified: '+repr(changed[:10]))
    engine = cli.godot or os.environ.get('GODOT')
    if edits or cli.compile_check:
        if not engine:
            raise ValueError('Specify --godot or set GODOT for scene, configuration or import changes')
        compile_edits(engine, edits, members)
    if optimize:
        import script_tokens
        members = script_tokens.optimize(members, engine or 'godot')
    result = encode(members)
    if read(result) != members:
        raise ValueError('PCK round trip failed')
    if not cli.modified and sha(result) != PIN:
        raise ValueError('PCK digest mismatch')
    print('PCK',len(members),'members',len(result),'bytes',sha(result),'edits',len(changed))
    if cli.runtime:
        runtime_check(cli.runtime,result)
    if cli.output:
        with cli.output.open('xb') as out:
            out.write(result)
    return result

if __name__ == '__main__':
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument('--runtime',type=Path,help='Hash external inputs against the final release inventory')
    arg.add_argument('--modified',action='store_true')
    arg.add_argument('--optimize-scripts', action='store_true',
                     help='Compress eligible scripts with Godot 4.7.2, preserving source validators')
    arg.add_argument('--compile-check',action='store_true')
    arg.add_argument('--godot',type=Path)
    arg.add_argument('--output',type=Path,help='New PCK path. Default verifies in memory.')
    assemble(arg.parse_args())
