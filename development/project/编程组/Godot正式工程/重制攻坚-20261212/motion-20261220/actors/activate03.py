"""Preserve the signed r02 overlay, then promote precisely the tested overlay."""
from assemble import *
import zipfile, step03

def promote():
    assert __debug__
    actual=step03.staged()
    archive=D/'versions/r02.zip'
    assert digest(archive.read_bytes())=='6b1dcd92102ff6197c554c11cb763a185e671b9ba886373b6cb7444764c23109'
    history=A/'history/r02'
    source=A/'project'
    assert A.resolve().drive.upper()=='X:' and (A/'project').resolve().is_relative_to(A.resolve())
    assert history.resolve().is_relative_to(A.resolve())
    with zipfile.ZipFile(archive) as old:
        assert len(old.namelist())==73 and old.testzip() is None
        assert all((A/f).read_bytes()==old.read(f) for f in old.namelist())
        sig=old.read('seals/r02.json')
        assert digest(sig)=='cd46d4b88ca8c34061c5a716f4aed1c417d18f53e488d3507dc127a3b3933519'
        prev=json.loads(sig)['files']
        retired=sorted(set(prev)-set(files))
        assert not retired and len(files)==42
        changed=[p for p in files if p in prev and files[p]!=old.read('project/'+p)]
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
        for p in [*('project/'+f for f in changed),'inputs.json','production.txt','seals/r02.json']:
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
