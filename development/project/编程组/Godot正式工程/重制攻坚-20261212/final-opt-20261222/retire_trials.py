"""Retire only generated lab streams. No directory walk decides what to remove."""
from paths import *
from take_evidence import regular,load
from cut import stream_hash
QA_AVI={'t02':'A','t03':'A','t04':'AB','t05':'A'}
QA_PIPE={'t06':'A','t07':'AB','t08':'AB'}
INCOMPLETE=['opening03/001','j1full01/002','j1full02/001']+['multitest04/00'+str(i)for i in range(1,5)]
ROOT_RECORD=LAB/'并发录制'
def sample():
    from capture_trial import ORIGINALS
    result={}
    for name,source,sec,n in ORIGINALS:
        clip=QA/'codec/c01'/(name+'-veryfast-0.mkv')
        assert n==240
        def rgb(path,t):
            return stream_hash('-ss',str(t),'-threads','2','-i',path,'-map','0:v:0','-frames:v','240',
                        '-threads','1','-pix_fmt','rgb24','-c:v','rawvideo',timeout=120)
        pin=rgb(regular(clip,QA),0)
        assert rgb(regular(source,ROOT_RECORD),sec)==pin
        result[name]={'source':str(source),'start_sec':sec,'sha256_rgb24':pin,'clip':str(clip),'sha256_clip':digest(clip),'frames':n}
    save_json(QA/'codec/reference.json',result)
    return result

def candidates():
    for key,ids in QA_AVI.items():
        for i in ids:yield QA/'movies'/key/i/'record.avi'
    for key,ids in QA_PIPE.items():
        for i in ids:
            path=QA/'movies'/key/i
            for file in ('frames.mkv','mix.s32'):yield path/file
    for name in INCOMPLETE:
        base=ROOT_RECORD/name
        assert regular(base/'failure.json',ROOT_RECORD) and not (base/'receipt.json').exists()
        for f in ('frames.mkv','mix.s32','master.building.mkv'):
            p=base/f
            if p.is_file():yield p

def verified(p):
    base=QA/'movies' if p.is_relative_to(QA) else ROOT_RECORD
    assert base.resolve(True)==base and p.parent.resolve(True)==p.parent
    assert regular(p,base) and p.name in ('frames.mkv','mix.s32','master.building.mkv','record.avi')
    assert not p.is_relative_to(GAME) and p.is_relative_to(LAB)
    return p

def retire():
    lower_priority()
    check_root()
    assert not (QA/'retired-trials.json').exists()
    sample()
    paths=list(candidates())
    assert len(paths)==len(set(paths)) and len(paths)>=29
    rows=[]
    for path in paths:
        file=verified(path)
        stat_=file.stat()
        rows.append({'file':file.relative_to(LAB).as_posix(),'bytes':stat_.st_size,
                     'sha256':digest(file),'ino':stat_.st_ino,'mtime':stat_.st_mtime_ns})
    save_json(QA/'retiring-trials.json',rows)
    for path,row in zip(paths,rows):
        file=verified(path)
        m=file.stat()
        assert (m.st_size,m.st_ino,m.st_mtime_ns)==(row['bytes'],row['ino'],row['mtime'])
        file.unlink()
    assert not any(p.exists() for p in paths)
    report={'files':len(rows),'bytes':sum(r['bytes'] for r in rows),'schedule':digest(QA/'retiring-trials.json')}
    save_json(QA/'retired-trials.json',report)
    print(report)
if __name__=='__main__':retire()
