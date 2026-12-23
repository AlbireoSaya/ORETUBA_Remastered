"""Archive the exact prior user entry, overwritten sources and PCK. No second executable."""
from overlay import *
import zipfile
OLD=M/'更新前-r2'
SNAP=OLD/'回退文件.zip'
INDEX=OLD/'原始清单.json'
ADDITIONAL={'project/motion/portraits/index.json':('标定增补','36dce44be302f613d7c499f788b68580ea20f0bdb06d945ca576267683951b98'),
            'project/actor/face/portrait.gdshader':('教室增补','f54c9f9f25a89e895413ceb959b78b149bff4472408e5ddee7a43c381ff49845')}
def supplements():
    names=[]
    for _,(stem,_) in ADDITIONAL.items():
        paths=[OLD/(stem+ext)for ext in ('.json','.zip')]
        assert paths[0].exists()==paths[1].exists()
        if paths[0].exists():
            assert all(p.is_file() and p.resolve()==p for p in paths)
            names.extend(p.name for p in paths)
    return names
def supplement_pins():
    return {k:sha(OLD/k) for k in supplements()}
def recover(primary,key):
    if key in primary.namelist():return primary.read(key)
    stem,pin=ADDITIONAL[key]
    with zipfile.ZipFile(OLD/(stem+'.zip'))as secondary:
        assert secondary.namelist()==[key]
        data=secondary.read(key)
        assert hashlib.sha256(data).hexdigest()==pin
        return data
def baseline():
    current=base(True)
    assert current==read(U/'baseline.json')['inputs']==project_source(SRC)
    new=project_source(COMBO)
    affected={'project/'+k:current[k] for k in current if current[k]!=new[k]}
    assert 6<=len(affected)<=6+len(EXTRA)
    assert all(k[8:] in ALLOWED|EXTRA for k in affected)
    expected={'当前版本.md':TEXT_PIN,'Windows/AsukaMotion.pck':PACK_PIN}|affected
    assert all(physical(S/k) and (S/k).resolve().is_relative_to(S) and sha(S/k)==h for k,h in expected.items())
    return expected
def verify():
    assert OLD.resolve()==OLD and SNAP.resolve()==SNAP and INDEX.resolve()==INDEX
    data=read(INDEX)
    assert sha(SNAP)==data['sha256'] and data['baseline']==SIG
    with zipfile.ZipFile(SNAP)as z:
        assert [i.filename for i in z.infolist()]==list(data['files'])
        for k,h in data['files'].items():
            with z.open(k)as f:assert hashlib.file_digest(f,'sha256').hexdigest()==h,k
    present=supplements()
    for k,(stem,h) in ADDITIONAL.items():
        if stem+'.json' not in present:continue
        zpath=OLD/(stem+'.zip')
        assert k not in data['files']
        assert read(OLD/(stem+'.json'))==dict(baseline=SIG,primary=sha(SNAP),files={k:h},sha256=sha(zpath),bytes=zpath.stat().st_size)
        with zipfile.ZipFile(zpath)as z:
            assert z.namelist()==[k] and hashlib.sha256(z.read(k)).hexdigest()==h
        assert manifest_rows(E/'冻结清单.sha256')[k]==h
        # A spare archive can precede an approved runtime change.
        # All spares are sealed, but only changed files enter the install plan.
        path=COMBO/k.removeprefix('project/')
        assert physical(path)
        if sha(path)!=h:data['files'][k]=h
    assert data['files']['当前版本.md']==TEXT_PIN and data['files']['Windows/AsukaMotion.pck']==PACK_PIN
    assert data['files'].items()<= (manifest_rows(E/'冻结清单.sha256')|{'当前版本.md':TEXT_PIN}).items()
    return data
def reserve(keys):
    assert guard.app_idle()
    prior=verify()
    assert sha(SNAP)=='2ca47048d80f1ead3e675916ce850e73c520bb4318b222283bec2fd369b82738'
    for k in sorted(keys):
        stem,h=ADDITIONAL[k]
        zpath=OLD/(stem+'.zip')
        jpath=OLD/(stem+'.json')
        assert physical(S/k) and sha(S/k)==manifest_rows(E/'冻结清单.sha256')[k]==h
        if zpath.exists():
            assert jpath.exists() and sha(zpath)==read(jpath)['sha256']
            continue
        assert not jpath.exists() and zpath.resolve()==zpath and jpath.resolve()==jpath
        with zipfile.ZipFile(zpath,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=3)as z:z.write(S/k,k)
        with zipfile.ZipFile(zpath)as z:assert z.namelist()==[k] and hashlib.sha256(z.read(k)).hexdigest()==h
        dump(jpath,dict(baseline=SIG,primary=sha(SNAP),files={k:h},sha256=sha(zpath),bytes=zpath.stat().st_size))
    verify()
def preserve():
    assert guard.app_idle()
    current=baseline()
    if INDEX.exists():
        prior=verify()['files']
        assert prior.items()<=current.items() and (current.keys()-prior.keys())<=ADDITIONAL.keys()
        reserve(current.keys()-prior.keys())
        assert verify()['files']==current
        return
    assert not OLD.exists() and OLD.resolve()==OLD
    OLD.mkdir(parents=True)
    assert shutil.disk_usage(OLD).free>1024**3
    with zipfile.ZipFile(SNAP,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=3)as z:
        for k in sorted(current):
            assert sha(S/k)==current[k]
            z.write(S/k,k)
    dump(INDEX,dict(sha256=sha(SNAP),bytes=SNAP.stat().st_size,baseline=SIG,files=dict(sorted(current.items())), 
        additions=sorted('project/'+k for k in project_source(COMBO).keys()-read(U/'baseline.json')['inputs'].keys())))
    assert verify()['files']==current
    print('Preserved',sha(SNAP),SNAP.stat().st_size,len(current),'files')
if __name__=='__main__':preserve()

