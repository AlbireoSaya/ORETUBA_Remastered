"""Offline, X-only activation checks using toy bytes. No installer, real assets or engine."""
from contextlib import ExitStack, contextmanager
import os
from pathlib import Path
import struct
import tempfile
from unittest.mock import patch
import zipfile
import publish
import overlay, review, preserve, cohort, eye_release
from handover import digest, encode, apply_update, observed
from publish import manifest, sha, put, dump, guard, read, project_source

FACE='motion/faces/face.gd'
SHADER='motion/faces/portrait.gdshader'
EVENT='motion/cg/surface.gd'
TARGET='blinkwidefinal01'
NAME='AsukaMotion.pck'

def fake_pack(path,source):
    items={k+'c' if k.endswith('.gd') else k:v.encode() if k.endswith('.gd') else v
           for k,v in source.items()}
    items.update({f'x{i}':b'x' for i in range(322-len(items))})
    body=bytearray()
    index=bytearray(struct.pack('<I',len(items)))
    for k,v in items.items():
        name=k.encode()
        index+=struct.pack('<I',len(name))+name+struct.pack('<QQ16sI',len(body),len(v),bytes(16),0)
        body+=v
    put(path,struct.pack('<4sIIIIIQQ',b'GDPC',4,4,7,2,2,40,40+len(body))+body+index)
    return guard.inventory(path)

def zipped(path,contents):
    with zipfile.ZipFile(path,'x') as z:
        for k,v in sorted(contents.items()):z.writestr(k,v)
    return {k:digest(v) for k,v in sorted(contents.items())}

@contextmanager
def altered(path):
    old=path.read_bytes()
    put(path,old+b'!')
    try:yield
    finally:put(path,old)

def reject(call):
    try:call()
    except AssertionError:return
    raise AssertionError('unexpected acceptance')

def run(root,stack):
    def pins(module,**values):
        stack.enter_context(patch.multiple(module,**values))
    def common(**values):
        for module in (review,overlay,preserve,publish,cohort,eye_release):
            selected={k:v for k,v in values.items() if hasattr(module,k)}
            if selected:pins(module,**selected)
    s=root/'s'
    src,win,m,sd,e=s/'project',s/'Windows',s/'m',s/'p/speech',s/'e'
    u=root/'h/r'
    combo,installed,old=u/'combo',win/NAME,m/'更新前-r2'
    archive,index=old/'回退文件.zip',old/'原始清单.json'
    checked=m/'候选-r03toy'
    assert all(p.resolve()==p and p.is_relative_to(root) for p in [s,u,installed,checked])
    originals=sorted(publish.ALLOWED|publish.EXTRA)
    assert len(originals)==21
    originals.remove('motion/gateway/sheet.gd')
    added={'motion/faces/speech.gd','motion/faces/speech.gdshaderinc',
           'motion/faces/speech.json','motion/faces/joins.json'}
    prior={k:b'prior' for k in originals if k not in added}
    prior.update({f'raw{i}':b'r' for i in range(339-len(prior))})
    files={k:b'new' for k in originals}
    for k,v in prior.items():put(src/k,v)
    for k,v in files.items():put(sd/'project'/k,v)
    for k,v in (prior|files).items():put(combo/k,v)
    for k in publish.SIDE:
        put(combo/k,b'uid')
        put(checked/'脚本标识'/k,b'uid')
    for k in (NAME,'AsukaMotion.assets','AsukaMotion.exe','one','two','three'):
        put(win/k,k.encode())
    put(s/'当前版本.md',b'old')
    previous=project_source(src)
    original_win=project_source(win)
    base={'project/'+k:h for k,h in previous.items()}|{'Windows/'+k:h for k,h in original_win.items()}
    put(e/'冻结清单.sha256',manifest(base))
    sig={'冻结清单.sha256':sha(e/'冻结清单.sha256')}
    dump(u/'baseline.json',dict(inputs=previous))
    dump(u/'overlay.json',dict(overlay=project_source(sd/'project')))
    backups={'project/'+k:prior[k] for k in files if k not in added}
    backups.update({'当前版本.md':b'old','Windows/'+NAME:NAME.encode()})
    aux={k:(stem,digest(backups.pop(k))) for k,(stem,_) in preserve.ADDITIONAL.items()}
    old.mkdir(parents=True)
    main=zipped(archive,{k:(s/k).read_bytes() for k in backups})
    dump(index,dict(files=main,baseline=sig,sha256=sha(archive),
                    additions=sorted('project/'+k for k in added|publish.SIDE)))
    for k,(stem,_) in aux.items():
        z=old/(stem+'.zip')
        rows=zipped(z,{k:(s/k).read_bytes()})
        dump(old/(stem+'.json'),dict(primary=sha(archive),baseline=sig,bytes=z.stat().st_size,
                                    files=rows,sha256=sha(z)))
    common(S=s,SRC=src,WIN=win,P=sd.parent,SD=sd,E=e,U=u,M=m,COMBO=combo,
           OLD=old,INDEX=index,SNAP=archive,ADDITIONAL=aux,SIG=sig,TEXT_PIN=digest(b'old'),
           BASE_PACK=installed,PACK_PIN=sha(installed),BASE_ASSETS=win/'AsukaMotion.assets',
           ASSET_PIN=sha(win/'AsukaMotion.assets'))
    stages={}
    packs=[u/k/NAME for k in ['Windows','Windows-build02','Windows-build03']]
    source=project_source(combo)
    for n,path in enumerate(packs,1):
        group=f'build{n:02}'
        event='old' if n==1 else 'new'
        face='old' if n<3 else 'new'
        inv=fake_pack(path,{FACE:face,EVENT:event,SHADER:face.encode()})
        stage=dict(tag=group,test=f'lock{n:02}',pack=sha(path),prior=sha(installed),
                   assets=publish.ASSET_PIN,exe=sha(win/'AsukaMotion.exe'),
                   audio={str(k):'y' for k in range(34)},supplements=preserve.supplement_pins(),
                   scripts={k:inv[k+'c']['sha256'] for k in (FACE,EVENT)},
                   source=source|{EVENT:digest(event.encode()),FACE:digest(face.encode()),SHADER:digest(face.encode())},
                   backup=sha(archive))
        stages[group]=stage
        dump(u/group/'staged.json',stage)
        dump(u/group/'inventory.json',inv)
    d1,d2=u/'build01',u/'build02'
    pins(cohort,ROOT=d1,FIRST=sha(packs[0]),STAGE=sha(d1/'staged.json'),INVENTORY=sha(d1/'inventory.json'))
    target=u/'selections'/(TARGET+'.json')
    plan=u/'selections/build03.inputs.json'
    dump(target,['portrait:toy'])
    put(u.parent/'test',b'proof')
    dump(plan,dict(tag='build03',previous=sha(d2/'staged.json'),approved={k:source[k] for k in (SHADER,FACE)},
                   evidence={'test':sha(u.parent/'test')},targets={TARGET:dict(sha256=sha(target),count=1)}))
    pins(eye_release,D2=d2,P2=packs[1],B2=sha(packs[1]),S2=sha(d2/'staged.json'),I2=sha(d2/'inventory.json'),
         PLAN_PATH=plan,PLAN_PIN=sha(plan))
    pins(guard,PROJECT=combo)
    for n,p in enumerate(packs,1):
        group=f'build{n:02}'
        common(PACKAGE_GROUP=group,NEXT=p)
        stage=stages[group]
        proof=cohort.connect(stage)
        if n==3:break
        os.replace(p,installed)
        assert cohort.connect(stage)==proof
        installed.rename(p)
        put(installed,NAME.encode())
    delta={k:dict(before=previous.get(k),after=v) for k,v in source.items() if previous.get(k)!=v}
    for group,path in [('build01','差量来源'),('build02','差量来源/build02'),('build03','.')]:
        for f in ['staged.json','inventory.json']:put(checked/path/f,(u/group/f).read_bytes())
    put(checked/'差量来源'/plan.name,plan.read_bytes())
    put(checked/'差量来源/范围'/sha(u.parent/'test'),b'proof')
    for f in ['补充检查.json','当前版本.md.txt','画面清单.json','影片.json']:put(checked/f,b'fixture')
    dump(u/TARGET/'result.json',dict(after=source,source_unchanged=True,errors=[],
                                   terminal=dict(returncode=0,cleanup_ok=True)))
    dump(u/TARGET/'pack-read.json',dict(sha256=sha(p),receipt=sha(checked/'staged.json')))
    for f in ['probe.json','actual.json']:dump(u/TARGET/f,{'fixture':True})
    for f in (u/TARGET).iterdir():put(checked/'测量'/TARGET/f.name,f.read_bytes())
    put(checked/'测量'/TARGET/'target.json',target.read_bytes())
    runs={TARGET:dict(cases=eye_release.extra_cases(proof)[TARGET],tested_pack=sha(p))}
    dump(checked/'实测.json',dict(version='build03',runs=runs,pck=sha(p),changes=delta,
                                source_link=proof,staged=sha(checked/'staged.json')))
    rt=checked/'运行清单.sha256'
    put(rt,manifest({'project/'+k:v for k,v in source.items()}|
                    {'Windows/'+k:v for k,v in original_win.items()}|{'Windows/'+NAME:sha(p)}))
    full=checked/'验证清单.sha256'
    put(full,manifest({f.relative_to(s).as_posix():sha(f) for d in [checked,sd,old]
                       for f in d.rglob('*') if f.is_file()}))
    args=['r03toy',sha(full),sha(p),sha(rt)]
    receipt=publish.phase(*args)
    assert receipt['inputs']==source and len(receipt['changes'])==22
    activation,freeze=u/'installation.json',m/'冻结清单.sha256'
    edits=[(src/k,prior.get(k),(combo/k).read_bytes()) for k in delta]
    edits.extend([(activation,None,encode(receipt)),(freeze,None,rt.read_bytes())])
    def attempt(fault=None,desc=args):
        # The real signed entry must run before journal reconciliation, even on retry.
        assert publish.signed(*args)==receipt
        def interrupt(point):
            if point==fault:raise KeyboardInterrupt
        def ready():
            assert project_source(src)==source and read(activation)==receipt
            assert sha(freeze)==args[3] and guard.app_idle()
        return apply_update(u/'journal',desc,edits,installed,p,publish.PACK_PIN,args[2],
                            lambda:publish.original(receipt),ready,lambda:publish.active(receipt),interrupt)
    for point in ('validated','package'):
        try:attempt(point)
        except KeyboardInterrupt:pass
        else:raise AssertionError('fault not reached')
        assert publish.phase(*args)==receipt
        if point=='validated':
            assert observed(p)==args[2] and observed(installed)==publish.PACK_PIN
            assert project_source(src)==previous and not activation.exists() and not freeze.exists()
    assert not p.exists() and observed(installed)==args[2] and attempt()=='already-active'
    reject(lambda:attempt(desc=['other',*args[1:]]))
    reject(lambda:publish.phase(args[0],args[1],publish.PACK_PIN,args[3]))
    with patch.object(publish,'PACKAGE_GROUP','build02'):
        reject(lambda:publish.phase(*args))
    with patch.object(eye_release,'NEXT',packs[1]):reject(lambda:cohort.connect(stage))
    with patch.object(eye_release,'PLAN_PIN',None):reject(lambda:cohort.connect(stage))
    for f in (installed,packs[0],packs[1],plan,target,u/'build03/inventory.json',u.parent/'test',
              src/FACE,freeze,activation,combo/SHADER,old/'教室增补.zip'):
        with altered(f):reject(lambda:publish.phase(*args))
    put(p,installed.read_bytes())
    reject(lambda:publish.phase(*args))
    p.rename(root/'unexpected-copy')
    for file in (src/'motion/faces/speech.gd.uid',installed):
        saved=root/'saved'
        file.rename(saved)
        put(file,saved.read_bytes())
        reject(attempt)
        assert observed(file)==observed(saved)
        os.replace(saved,file)
    assert attempt()=='already-active'
    os.link(installed,root/'alias')
    reject(lambda:publish.phase(*args))
    assert not p.exists()
    print('3 package groups, signed pre/post commit, rollback, identical retry, 21 mismatches: OK')

def main():
    base=Path(os.environ['TEMP'])
    assert base.drive.upper()=='X:' and base==base.resolve()==publish.U/'exec-local'
    with tempfile.TemporaryDirectory(dir=base,prefix='toy-pck-') as name,ExitStack() as stack:
        root=Path(name)
        assert root.resolve()==root and root.parent==base
        run(root,stack)

if __name__=='__main__':main()

