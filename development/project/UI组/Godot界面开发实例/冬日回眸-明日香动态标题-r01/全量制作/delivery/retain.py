"""Pin the tested predecessor. The sole PCK backup is zipped, never executable."""
from compose import *
from seat import guard
import zipfile

OLD_LIST=BASE.parent/'配套清单.sha256'
ORIGINAL='3477480a58e354d17bcd1116dd071787b580830529d6ac6c125c538afa43d093'
TEXTS=['当前版本.md','project/main.tscn','project/export_presets.cfg']
PACKAGE='Windows/AsukaMotion.pck'
SNAPSHOT=E/'更新前文本'
ROLLBACK=E/'替换前数据包.zip'

def old_context():
    assert sha(OLD_LIST)=='3ef7539a78483ee16699758f224279678ab2eb52e5fbeed03fd568279d6d0204'
    hashes={p:h for file in (BASE,OLD_LIST) for h,p in (line.split('  ',1) for line in file.read_text('utf8').splitlines())}
    assert hashes['当前版本.md']==ORIGINAL and sha(S/'工具/十四景运行.py')==hashes['工具/十四景运行.py']
    return hashes

def verify():
    hashes=old_context()
    receipt=read(E/'更新前摘要.json')
    assert receipt['sha256']==sha(ROLLBACK)
    with zipfile.ZipFile(ROLLBACK,'r') as old:
        assert old.namelist()==[PACKAGE]
        with old.open(PACKAGE) as src:assert hashlib.file_digest(src,'sha256').hexdigest()==hashes[PACKAGE]
    for k in TEXTS:assert sha(SNAPSHOT/(k+'.txt'))==hashes[k]
    assert receipt['original']=={k:hashes[k] for k in TEXTS+[PACKAGE]}
    return receipt

def retain():
    verify_base()
    assert guard.app_idle() and E.resolve()==E and not ROLLBACK.exists()
    h=old_context()
    assert all(sha(S/q)==h[q] for q in TEXTS+[PACKAGE])
    assert not (SRC/'motion').exists()
    for k in TEXTS:
        f=SNAPSHOT/(k+'.txt')
        assert not f.exists()
        put(f,(S/k).read_bytes())
    with zipfile.ZipFile(ROLLBACK,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=3) as archive:
        archive.write(S/PACKAGE,PACKAGE)
    dump(E/'更新前摘要.json',dict(original={k:h[k] for k in TEXTS+[PACKAGE]},sha256=sha(ROLLBACK),bytes=ROLLBACK.stat().st_size,
        exe=h['Windows/AsukaMotion.exe'],inputs=sha(BASE),prior=sha(OLD_LIST)))
    print(verify())
if __name__=='__main__':retain()

