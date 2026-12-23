"""Revalidate the #83 actor overlay. Promote only after the r07 archive is read back."""
import io,sys,json,zipfile,hashlib
from collections import Counter
from pathlib import Path
A=Path(__file__).resolve().parent
ROOT=A.parents[6]
I=ROOT/'临时/Wingless-FullMotion-20261219/formal'
D=I/'actors'
H=I.parent/'speech'
E=H/'renderer/eyes'
DEV=D/'r09dev83'
HISTORY=A/'history/r07'
ZIP=D/'versions/r07.zip'
ORIGINAL='6b6a6647bb978c2c8fd7b251bce84118510dbd5ac24734ef79c79647eefeb7b2'
GOAL='3bfacb49b3ceb6a4de72168393a78df9517800095805ee828a3eb454095903b1'
REPLAY='5e070e75d044314a4b795666042619f57c2a843492f9807ef51ad65bfbcbbb5d'
DOC='3d41cd8b612416c8c9f677e2e052368ccd20001fbc76ac86b075efd66d1a69fe'
SIGHT='95ef96019c6c7af3399dbeda31168e8bb550ddb435068e99ae679cd55f22aff0'
BEFORE='b477711d365e7d5eadd991baa1a924da53ce988f5933c2906d2136fad940a389'
LIST='0ebc7f959f07b8963832466a6c318bd3f15cc73ece640a44cc39412226f3f40e'
SEAL='seals/r07.json'
NEW='seals/r09.json'
SOURCE=A/'history/eyes-r09/projection.zip'
assert __debug__ and ROOT.drive=='X:' and ROOT==Path.cwd().resolve()
def sha(raw):return hashlib.sha256(raw).hexdigest()
def read(path,h):
    raw=path.read_bytes()
    assert sha(raw)==h,path
    return raw
read(DEV/'replay83.py',REPLAY)
sys.path.insert(0,str(DEV))
import replay83 as x
assert Path(x.__file__).resolve()==DEV/'replay83.py'
from replay83 import FACE,SHADER,p,b,z,w
NAMES=['project/'+FACE,'project/'+SHADER,'inputs.json','production.txt',SEAL]
assert set(x.RESULT)=={FACE,SHADER}
def pack(entries):
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w')as f:
        for key,value in sorted(entries.items()):
            f.writestr(zipfile.ZipInfo(key,(2026,12,20,0,0,0)),value,compress_type=zipfile.ZIP_DEFLATED,compresslevel=7)
    return buf.getvalue()
def fresh(path,raw):
    assert path.resolve().is_relative_to(A)or path==ZIP and path.resolve().is_relative_to(D)
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb')as f:f.write(raw)
    assert path.read_bytes()==raw
def source_inputs():
    pins={DEV/'replay83.py':REPLAY,DEV/'candidate.json':DOC,H/'eye_natural_sight/check/trial83.json':SIGHT,
          p.VERT/'blinkwide83-receipt.json':'3390e44e3d3d916769b018e9c7a827172f74b3d3de47f723a3667e2077d321f3',
          D/'r09dev82/candidate.json':x.BASE,D/'r09dev80/candidate.json':z.BASE,D/'r09dev80/domain.json':b.SCOPE,
          E/'wide88/formal-patch.json':x.PATCH,E/'wide87/formal-patch.json':z.PATCH,E/'wide85/formal-patch.json':b.PATCH,
          E/'wide88/preflight.json':x.NOTE,E/'wide87/preflight.json':z.NOTE,E/'wide85/preflight.json':b.NOTE,
          E/'wide83/face.gd':b.r8.PLATE,E/'wide83/preflight.json':b.r8.PREFLIGHT,E/'wide82/face.gd':p.SOURCE,
          E/'wide82/preflight.json':p.PROOF,D/'r08dev78/candidate.json':'474ca7720e86d42bd40ae70c5fa7cbb4a75b43d56c674b820e93f1051f28b805',
          D/'r08dev78/project'/FACE:b.r8.FINAL}
    view=json.loads(read(H/'eye_natural_sight/check/trial83.json',SIGHT))
    assert view['confirmed']and view['report']=='scope-ink83'
    seen=Counter()
    for page in view['pages']:
        assert page['proof']['pin']==view['pin']
        wins=page['proof']['windows']
        assert set(page['seen'])==set(range(1,len(wins)+1)) and all(i['severity']=='info' for i in page['findings'])
        seen.update(w['id']for w in wins)
    assert set(seen)==w.FOUR|{'portrait:hiy_c16l'} and sum(seen.values())==26 and seen['portrait:hiy_c16l']==4
    return {path.relative_to(ROOT).as_posix():read(path,h)for path,h in pins.items()}
def prepare():
    assert p.encode(x.audit())==read(DEV/'candidate.json',DOC)
    active=A/'project'
    orig=json.loads(read(A/SEAL,ORIGINAL))
    base=gather()
    assert len(orig['files'])==len(base)==42
    assert {a.relative_to(active).as_posix() for a in active.rglob('*')if a.is_file()}==set(base)
    assert set(read(A/'production.txt',LIST).decode().splitlines())==set(base)
    expected={**base,**{key:read(DEV/'project'/key,pin)for key,pin in x.RESULT.items()}}
    assert {k for k,v in expected.items()if base[k]!=v}==set(x.RESULT)
    orig['version']='r09'
    for k,v in expected.items():orig['files'][k].update(bytes=len(v),sha256=sha(v))
    assert sha(p.encode(orig))==GOAL
    cited=source_inputs()
    prior=read((HISTORY if HISTORY.exists()else A)/'inputs.json',BEFORE)
    manifest=json.loads(prior)
    assert manifest['project']=={k:sha(v)for k,v in base.items()}
    manifest['project']={k:sha(v)for k,v in expected.items()}
    for name,val in cited.items():
        assert name not in manifest['sources']
        manifest['sources'][name]=sha(val)
    return base,expected,cited,p.encode(manifest)
def gather():
    stamp,data=p.pin('actors','r07')
    assert stamp==ORIGINAL
    return data
def promote():
    assert not any(path.exists()for path in (A/NEW,ZIP,HISTORY,SOURCE))
    old,new,src,manifest=prepare()
    items={q.relative_to(A).as_posix():q.read_bytes() for q in A.rglob('*')if q.is_file()
           and q.relative_to(A).parts[0]!='history' and q.name!='activate09.py'
           and (q.relative_to(A).parts[0]!='staging' or q.relative_to(A).parts[1]=='r07')}
    assert all(items['project/'+k]==v for k,v in old.items())
    for path in [A/'inputs.json',*(A/'project'/k for k in x.RESULT)]:
        assert path.resolve().is_relative_to(A) and path.stat().st_nlink==1 and not path.is_symlink()
    fresh(ZIP,pack(items))
    for name in NAMES:fresh(HISTORY/name,items[name])
    fresh(SOURCE,pack(src))
    with zipfile.ZipFile(ZIP)as f:
        assert set(f.namelist())==set(items) and all(f.read(k)==v==(A/k).read_bytes()for k,v in items.items())
        assert all(f.read(k)==(HISTORY/k).read_bytes()for k in NAMES)
    with zipfile.ZipFile(SOURCE)as f:assert set(f.namelist())==set(src)and all(f.read(k)==v for k,v in src.items())
    for k in sorted(x.RESULT):
        model=A/'project'/k
        assert model.read_bytes()==old[k]
        model.write_bytes(new[k])
    assert sha((A/'inputs.json').read_bytes())==BEFORE
    (A/'inputs.json').write_bytes(manifest)
    assert all((A/'project'/k).read_bytes()==v for k,v in new.items())
    assert (A/'inputs.json').read_bytes()==manifest and gather()==old
    print('r07 archive',len(items),sha(ZIP.read_bytes()),'sources',len(src),sha(SOURCE.read_bytes()),'inputs',sha(manifest))
def verify():
    old,new,src,manifest=prepare()
    assert read(A/NEW,GOAL)and manifest==(A/'inputs.json').read_bytes()
    assert all((A/'project'/k).read_bytes()==v for k,v in new.items())
    with zipfile.ZipFile(ZIP)as f:
        assert f.testzip()is None and all(f.read(k)==(HISTORY/k).read_bytes()for k in NAMES)
        assert all(f.read('project/'+k)==v for k,v in old.items())
    with zipfile.ZipFile(SOURCE)as f:assert set(f.namelist())==set(src)and all(f.read(k)==v for k,v in src.items())
    print('actors:r09:'+GOAL,'unchanged',len(new)-len(x.RESULT),'inputs',sha(manifest),'r07',sha(ZIP.read_bytes()),'source',sha(SOURCE.read_bytes()))
if __name__=='__main__':
    if sys.argv[1:]==['--promote']:promote()
    elif sys.argv[1:]==['--verify']:verify()
    elif sys.argv[1:]==['--dry']:print('preflight',GOAL,sha(prepare()[-1]))
    else:raise SystemExit('--dry, --promote, --verify')
