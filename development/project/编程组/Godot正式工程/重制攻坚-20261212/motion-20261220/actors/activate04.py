"""Preserve the signed r03 overlay, then promote precisely the tested overlay."""
from assemble import *
import zipfile, stage04

def promote():
    assert __debug__
    actual=stage04.staged()
    archive=D/'versions/r03.zip'
    assert digest(archive.read_bytes())=='150906fc65cdd58e4db48acc322697270ce2c5d4de531b0bfa698a774744583f'
    history=A/'history/r03'
    source=A/'project'
    assert A.resolve().drive.upper()=='X:' and (A/'project').resolve().is_relative_to(A.resolve())
    assert history.resolve().is_relative_to(A.resolve())
    with zipfile.ZipFile(archive) as old:
        assert len(old.namelist())==85 and old.testzip() is None
        assert all((A/f).read_bytes()==old.read(f) for f in old.namelist())
        sig=old.read('seals/r03.json')
        assert digest(sig)=='508963997d5bcda8e6c9d264c44ad9a29b9b5d5ec5e0e0bc89a2e2f12b8db660'
        prev=json.loads(sig)['files']
        retired=sorted(set(prev)-set(files))
        assert not retired and len(files)==42
        changed=[p for p in files if p in prev and files[p]!=old.read('project/'+p)]
        assert sorted(changed)==['formal/np_r10_presentation.gd', 'formal/ota_original_stage.gd',
            'formal/otv_character_stage.gd','motion/actors.gd','motion/actors/hooks.gd','motion/actors/pages.gd']
        assert digest((actual/'inputs.json').read_bytes())=='14078ed5a4c7febc7ca6b6b665a74a74f8cc3133bc95ad3b9290377482de0174'
        for p in retired+changed:
            item=source/p
            assert item.resolve().parent.is_relative_to(source.resolve())
            assert not item.is_symlink() and item.read_bytes()==old.read('project/'+p)
            assert digest(item.read_bytes())==prev[p]['sha256']
            dst=history/'project'/p
            assert dst.resolve().is_relative_to(history.resolve()) and not dst.exists() and not dst.is_symlink()
        for p in files:
            assert (actual/'project'/p).read_bytes()==files[p]
            if p not in prev: assert not (source/p).exists()
            if p.startswith('candidate_stage'): assert files[p].startswith((B/p).read_bytes()) and b'\t' not in files[p]
        for p in [*('project/'+f for f in changed),'inputs.json','production.txt','seals/r03.json']:
            path=history/p
            path.parent.mkdir(parents=True,exist_ok=True)
            with path.open('xb') as f: f.write(old.read(p))
            assert path.read_bytes()==old.read(p)
        for p,b in files.items():
            path=source/p
            path.parent.mkdir(parents=True,exist_ok=True)
            if path.exists() and path.read_bytes()==b:continue
            path.write_bytes(b)
            assert path.read_bytes()==b
        for name in ['inputs.json','production.txt']:
            (A/name).write_bytes((actual/name).read_bytes())
        assert set(files)=={p.relative_to(source).as_posix() for p in source.rglob('*') if p.is_file()}
        print('archived',len(retired),len(changed),'ready',len(files))
if __name__=='__main__':
    promote()
