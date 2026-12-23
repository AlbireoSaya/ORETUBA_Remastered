"""Preserve the signed r01 previews, then promote precisely the tested overlay."""
from assemble import *
import zipfile, revision

def promote():
    assert __debug__
    actual=revision.staged()
    archive=D/'versions/r01.zip'
    assert digest(archive.read_bytes())=='561590ce1bc183a5fd94848e961f04cf81657c892721ddf812116ee7e8a9241d'
    history=A/'history/r01'
    source=A/'project'
    assert A.resolve().drive.upper()=='X:' and (A/'project').resolve().is_relative_to(A.resolve())
    assert history.resolve().is_relative_to(A.resolve())
    with zipfile.ZipFile(archive) as old:
        assert len(old.namelist())==54 and old.testzip() is None
        assert all((A/f).read_bytes()==old.read(f) for f in old.namelist())
        sig=old.read('seals/r01.json')
        assert digest(sig)=='b614e6da1f2e25e2e8da40ac7a3c765874ed6fac5fca946c6d8ddae893aab21c'
        prev=json.loads(sig)['files']
        retired=sorted(set(prev)-set(files))
        assert len(retired)==10 and all(re.fullmatch(r'prelude_stage\w*\.gd',p) for p in retired)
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
            if p.startswith('candidate_stage'): assert files[p].startswith((B/p).read_bytes())
        for p in [*('project/'+f for f in changed),'inputs.json','production.txt','seals/r01.json']:
            path=history/p
            path.parent.mkdir(parents=True,exist_ok=True)
            with path.open('xb') as f: f.write(old.read(p))
            assert path.read_bytes()==old.read(p)
        for p in retired:
            path=history/'project'/p
            assert not path.exists() and digest((source/p).read_bytes())==prev[p]['sha256']
            (source/p).rename(path)
            assert digest(path.read_bytes())==prev[p]['sha256'] and path.read_bytes()==old.read('project/'+p)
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
