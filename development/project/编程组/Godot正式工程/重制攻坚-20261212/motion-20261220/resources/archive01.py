"""Reopen the original r01 production inputs without displacing the signed sidecar."""
import argparse
import zipfile
import json
from pack import HERE, TEMP, ROOT, BUNDLE, STAGE, ensure, read, digest, encode
from verify import sha_file

SEAL='f86057175848b98ffcaa3ad97c33c1d199b8fccfd5cecd833636ebd25b29d107'
ARCHIVE=TEMP/'versions/r01.zip'
SIDECAR=TEMP/BUNDLE
EYES=TEMP.parents[1]/'speech/renderer/eyes'
INPUT='38a48f4b769a5a4f7651b1b9e26a29942fb94d1b40e9986f5c9a020071493a8d'
PINS={'pack.json':INPUT,'windows.json':'79da3ca76aea45eff6802131d114f69f2186d655d673d88a07e97e7d1b43c4d6',
      'selftest.json':'26c12a54782e3c937894286a33022961a4e95519d7ec7555255d20af28c4ab02'}
def sidecar(s):
    r=s["sidecars"][BUNDLE]
    ensure(r['source']=='I/'+BUNDLE and SIDECAR.resolve(strict=True)==SIDECAR
           and SIDECAR.stat().st_size==r['bytes'] and sha_file(SIDECAR)==r['sha256'],'archive sidecar')
    return {'original':SIDECAR.relative_to(ROOT).as_posix(),**r}

def create():
    files={n:(HERE/n).read_bytes() for n in ['production.txt','pack.py','verify.py','seals/r01.json','资源接入与验收.md']}
    files.update({'proof/'+n:(TEMP/n).read_bytes() for n in PINS})
    s=json.loads(files['seals/r01.json'])
    files.update({'project/'+k:(HERE/'project'/k).read_bytes() for k in s['files']})
    d=read(TEMP/'pack.json')
    files['proof/dependencies.json']=(TEMP.parent/'identity/dependencies.json').read_bytes()
    for path,h in d['inputs'].items():
        original=STAGE/path
        if sha_file(original)!=h:
            original=EYES/'before-full01'/original.name
            files['baseline/'+path]=original.read_bytes()
        ensure(sha_file(original)==h,'legacy input '+path)
    files['proof/sidecar.json']=encode(sidecar(s))
    check(files)
    ARCHIVE.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(ARCHIVE,'x',compression=zipfile.ZIP_DEFLATED) as z:
        for name,body in sorted(files.items()):
            z.writestr(zipfile.ZipInfo(name),body,compress_type=zipfile.ZIP_DEFLATED)

def check(files):
    ensure(digest(files['seals/r01.json'])==SEAL,'old seal')
    s=json.loads(files['seals/r01.json'])
    for key,h in PINS.items():
        ensure(digest(files['proof/'+key])==h,'r01 proof '+key)
    old=json.loads(files['proof/pack.json'])
    ensure(digest(files['proof/dependencies.json'])==old['dependency_sha256'],'r01 roster')
    for k,spec in s['files'].items():
        b=files['project/'+k]
        ensure(digest(b)==spec['sha256'] and len(b)==spec['bytes'],k)
    for k,h in old['inputs'].items():
        saved=files.get('baseline/'+k)
        ensure((digest(saved) if saved else sha_file(STAGE/k))==h,'legacy pin '+k)
    ensure(json.loads(files['proof/sidecar.json'])==sidecar(s),'r01 sidecar location')
    ensure(old['bundle_sha256']==s['sidecars'][BUNDLE]['sha256'],'archive pairing')
    return files

def reopen():
    with zipfile.ZipFile(ARCHIVE) as z:
        ensure(len(z.namelist())==len(set(z.namelist())),'duplicates')
        return check({k:z.read(k) for k in z.namelist()})

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--create',action='store_true')
    if parser.parse_args().create:
        create()
    f=reopen()
    print('r01',len(f),sha_file(ARCHIVE),json.loads(f['proof/sidecar.json'])['sha256'])
