"""Replace the approved PCK and player notes, one atomic rename per file."""
from datetime import datetime
import argparse, ctypes, json, os, runpy, shutil, tempfile
from pathlib import Path
from r40paths import BASE, ENGINE, GAME, HERE, PACK, PIN, R10, ROOT, RUNS, candidate, digest, emit, name

backend=runpy.run_path(str(ENGINE/'backend-20261218/release.py'))
assert GAME==backend['GAME']
DOC='成品说明.md'
ARCHIVE=ROOT/'备份/我们没有翅膀 重制版/ui-r40-r10'
DOC_SOURCE=HERE/DOC
DOC_BACKUP=ARCHIVE/DOC

def copy_fresh(source,dest):
    with source.open('rb') as f, dest.open('xb') as out:
        shutil.copyfileobj(f,out,1<<20)
        out.flush()
        os.fsync(out.fileno())
    assert digest(source)==digest(dest) and not source.samefile(dest)

def stage_file(source,expected):
    with tempfile.NamedTemporaryFile(prefix='Wingless-',suffix='.pending',dir=RUNS,delete=False) as stream:
        path=Path(stream.name)
        with source.open('rb') as f:
            shutil.copyfileobj(f,stream,1<<20)
        stream.flush()
        os.fsync(stream.fileno())
    assert path.parent==RUNS and path.drive==GAME.drive and digest(path)==expected
    return path

def allocation(file):
    import msvcrt
    class StandardInfo(ctypes.Structure):
        _fields_=[('allocated',ctypes.c_longlong),('eof',ctypes.c_longlong),
                  ('links',ctypes.c_uint32),('pending',ctypes.c_ubyte),('directory',ctypes.c_ubyte)]
    fn=ctypes.WinDLL('kernel32',use_last_error=True).GetFileInformationByHandleEx
    fn.argtypes=[ctypes.c_void_p,ctypes.c_int,ctypes.c_void_p,ctypes.c_uint32]
    fn.restype=ctypes.c_int
    info=StandardInfo()
    with file.open('rb') as f:
        if not fn(msvcrt.get_osfhandle(f.fileno()),1,ctypes.byref(info),ctypes.sizeof(info)):
            raise ctypes.WinError(ctypes.get_last_error())
    assert info.eof==file.stat().st_size and not info.directory
    return info.allocated

def facts(file):
    assert file.resolve(strict=True)==file
    stat=file.stat()
    return {'bytes':stat.st_size,'allocated':allocation(file),'links':stat.st_nlink,'sha256':digest(file)}

def apply(action,label,approved,doc_sha):
    source,pin=candidate(label)
    assert label!='r10' and approved==pin
    assert digest(DOC_SOURCE)==doc_sha and BASE[DOC]!=doc_sha
    delta=json.loads((source.parent/'delta.json').read_bytes())
    assert delta['base']==PIN and delta['removed'] and not delta['excludes'] and not delta['includes']
    target=GAME/PACK
    assert digest(R10)==PIN and not target.samefile(R10)
    assert not target.samefile(source) and GAME.resolve(strict=True)==GAME
    undo=action=='rollback'
    doc_before,doc_after=(doc_sha,BASE[DOC]) if undo else (BASE[DOC],doc_sha)
    doc_donor=DOC_BACKUP if undo else DOC_SOURCE
    prior_doc=DOC_SOURCE if undo else DOC_BACKUP
    doc_target=GAME/DOC
    assert digest(doc_donor)==doc_after and digest(doc_target)==doc_before
    before,after=(pin,PIN) if undo else (PIN,pin)
    donor=R10 if undo else source
    assert digest(donor)==after
    sidecars={k:digest(GAME/k) for k in BASE if k not in (PACK,'成品说明.md')}
    assert all(BASE[k]==v for k,v in sidecars.items())
    backend['verify'](before)
    backend['closed']()
    initial=facts(target)
    doc_initial=facts(doc_target)
    assert doc_initial['links']==1
    assert initial['sha256']==before and initial['links']==1
    predicted=facts(donor)
    if action=='check':
        print(json.dumps({'before':initial,'candidate':predicted,'rollback':str(R10.relative_to(ROOT)),
                          'document_before':doc_initial,'document_candidate':facts(doc_donor)},ensure_ascii=False))
        return
    if not undo and not DOC_BACKUP.exists():
        assert ARCHIVE.resolve()==ARCHIVE
        ARCHIVE.mkdir(parents=True,exist_ok=True)
        copy_fresh(doc_target,DOC_BACKUP)
    assert digest(DOC_BACKUP)==BASE[DOC] and not DOC_BACKUP.samefile(doc_target)
    stage=stage_file(donor,after)
    staged_doc=stage_file(doc_donor,doc_after)
    backend['closed']()
    assert facts(target)==initial and digest(R10)==PIN and digest(donor)==after
    backend['verify'](before)
    assert facts(doc_target)==doc_initial and digest(prior_doc)==doc_before
    os.replace(staged_doc,doc_target)
    try:
        os.replace(stage,target)
    except BaseException:
        if digest(doc_target)==doc_after:
            os.replace(stage_file(prior_doc,doc_before),doc_target)
        raise
    backend['verify'](after)
    final=facts(target)
    doc_final=facts(doc_target)
    assert doc_final['sha256']==doc_after and doc_final['links']==1
    assert final['sha256']==after and final['links']==1 and not target.samefile(donor)
    assert all(digest(GAME/k)==v for k,v in sidecars.items())
    result={'action':action,'time':datetime.now().astimezone().isoformat(),'before':initial,'after':final,
            'installed_bytes_saved':initial['bytes']-final['bytes'],
            'installed_allocation_saved':initial['allocated']-final['allocated'],
            'doc_before':doc_initial,'doc_after':doc_final,'doc_backup':str(DOC_BACKUP.relative_to(ROOT)),
            'total_bytes_saved':initial['bytes']+doc_initial['bytes']-final['bytes']-doc_final['bytes'],
            'total_allocation_saved':initial['allocated']+doc_initial['allocated']-final['allocated']-doc_final['allocated'],
            'rollback':str(R10.relative_to(ROOT)),'rollback_sha256':digest(R10),'sidecars':sidecars}
    emit(source.parent/(action+'-'+datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'.json'),result)
    print(json.dumps(result,ensure_ascii=False))

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['check','publish','rollback'])
    parser.add_argument('label')
    parser.add_argument('approved_sha')
    parser.add_argument('approved_document_sha')
    args=parser.parse_args()
    apply(args.action,args.label,args.approved_sha,args.approved_document_sha)
