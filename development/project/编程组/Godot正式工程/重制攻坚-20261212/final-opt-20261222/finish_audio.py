"""Remove only this run's temporary loose Ogg files after verified repacking."""
from audiodb import *
from deploy import idle
from take_evidence import load
from pathlib import PurePosixPath
import re

def owned_parent(path):
    return (path.parent.is_relative_to(GAME/'formal_data/media') and path.parent.resolve(True)==path.parent and
        not path.is_symlink() and path.suffix=='.ogg' and
        re.fullmatch(r'(?:r05/objects/)?([a-f0-9]{2})/\1[a-f0-9]{62}\.ogg',path.relative_to(GAME/'formal_data/media').as_posix()) is not None)

def retire(label,voices):
    lower_priority()
    check_root()
    idle()
    proof=load(PIN_PATH)
    package=load(QA/'assembly.json')
    assert package['base']==PIN and package['pack']==digest(GAME/PCK)
    assert package['inputs']['fast/sound.idx']==proof['index']==digest(INDEX)
    assert package['inputs']['fast/sound.gd']==digest(HERE/'fast/sound.gd')
    current=digest(QA/'runtime.delta.pck')
    a=load(QA/'runs'/label/'result.json')
    w=load(QA/'runs'/voices/'result.json')
    assert a['ok'] and a['mode']=='sound' and w['ok'] and w['mode']=='audio' and a['delta']==w['delta']==current
    assert not a['ogg']['skipped'] and not a['ogg']['mismatches'] and a['ogg']['count']==37428
    assert not w['audio']['failed'] and w['audio']['count']==1386 and w['audio']['encoded']==944
    assert w['audio']['max_gap_samples']<=1.1 and proof['rows']==38372
    records=payloads()
    assert len(records)==proof['rows']
    decoded=verify(proof)
    status=QA/'retired-ogg.json'
    evidence={'base':PIN,'pck':package['pack'],'proof':digest(PIN_PATH),'test':[label,voices],
              'ogg':a['ogg'],'voices':w['audio'],'covered':dict(decoded),'taken_from_staging':proof['total']}
    paths=[]
    for key,k,n,pin,flag in records:
        assert PurePosixPath(k).as_posix()==k
        out=GAME/k
        assert owned_parent(out)
        if not flag==2:
            assert (SRC/k).stat().st_size==n and key==pin
        if not out.exists():
            assert status.is_file() and load(status)==evidence
            continue
        st=out.lstat()
        assert not st.st_file_attributes&stat.FILE_ATTRIBUTE_REPARSE_POINT
        assert stat.S_ISREG(st.st_mode) and st.st_nlink==1 and st.st_size==n and digest(out)==pin
        paths.append((out,st.st_ino,st.st_size,st.st_mtime_ns))
    idle()
    save_json(status,evidence)
    count=0
    for out,ino,n,ts in paths:
        assert owned_parent(out)
        st=out.lstat()
        assert (st.st_ino,st.st_size,st.st_mtime_ns,st.st_nlink)==(ino,n,ts,1)
        assert stat.S_ISREG(st.st_mode) and not st.st_file_attributes&stat.FILE_ATTRIBUTE_REPARSE_POINT
        out.unlink()
        count+=1
    print('Retired current-run intermediate streams',count,'net bytes saved',proof['savings'])
if __name__=='__main__':retire(sys.argv[1],sys.argv[2])
