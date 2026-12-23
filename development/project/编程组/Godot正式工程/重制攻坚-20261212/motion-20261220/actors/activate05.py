"""Promote only six named #43 face entries; preserve all superseded bytes."""
from stage05 import *
def promote():
    assert __debug__
    overlay=staged()
    source=A/'project'
    history=A/'history/r04'
    assert A.resolve().drive.upper()=='X:' and source.resolve().is_relative_to(A.resolve())
    assert history.resolve().is_relative_to(A.resolve())
    assert digest(m.manifest())=='e3422ab02e9ae122b70c8ea7c9eda1edbfd12dd30a86e8f90037683fb2c8136b'
    assert {p.relative_to(overlay/'project').as_posix() for p in (overlay/'project').rglob('*') if p.is_file()}==CHANGED
    assert {p.relative_to(source).as_posix() for p in source.rglob('*') if p.is_file()}==set(files)
    archive=D/'versions/r04.zip'
    names=['project/'+k for k in sorted(CHANGED)] + ['inputs.json','production.txt','seals/r04.json']
    with zipfile.ZipFile(archive) as old:
        assert all((A/n).read_bytes()==old.read(n) for n in old.namelist())
        for n in names:
            target=history/n
            assert target.resolve().is_relative_to(history.resolve()) and not target.exists() and not target.is_symlink()
            assert (A/n).resolve().is_relative_to(A.resolve()) and not (A/n).is_symlink()
        for n in names:
            target=history/n
            target.parent.mkdir(parents=True,exist_ok=True)
            with target.open('xb') as f:f.write(old.read(n))
            assert target.read_bytes()==old.read(n)
    for k in sorted(CHANGED):
        path=source/k
        data=files[k]
        assert (overlay/'project'/k).read_bytes()==data and (history/'project'/k).read_bytes()==path.read_bytes()
        path.write_bytes(data)
        assert path.read_bytes()==data
    (A/'inputs.json').write_bytes(m.manifest())
    assert all((source/k).read_bytes()==v for k,v in files.items())
    print('active',len(files),'changes',len(CHANGED),'prior',R04)
if __name__=='__main__':
    promote()
