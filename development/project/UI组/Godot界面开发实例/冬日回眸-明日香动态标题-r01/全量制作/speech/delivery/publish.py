"""Verify signed inputs, activate only after approval, and recover interrupted activation.

Command-line invocation is strictly read-only. An authorized update uses install()
with the four reviewed values, including when resuming an interrupted transaction.
"""
import sys
if sys.flags.optimize:
    raise RuntimeError('Run publication without -O or -OO')
from preserve import *
from handover import apply_update, encode, observed

def manifest(files):
    return ''.join(f'{h}  {k}\n' for k,h in sorted(files.items())).encode('utf8')

def verify_set(folder,document,expected):
    assert folder.resolve()==folder and document.resolve()==document and sha(document)==expected
    rows=manifest_rows(document)
    assert rows and document.read_bytes()==manifest(rows)
    for k,h in rows.items():
        item=folder/k
        assert item.resolve()==item and item.is_relative_to(folder) and physical(item) and sha(item)==h,k
    return rows

def bound(checked,review,*files):
    for f in files:
        assert f.resolve()==f and f.is_relative_to(checked) and review[f.relative_to(S).as_posix()]==sha(f),f

def signed(tag,candidate_sha,pack_sha,runtime_sha):
    assert re.fullmatch('r03[a-z0-9-]*',tag)
    assert all(re.fullmatch('[0-9a-f]{64}',val)for val in [candidate_sha,pack_sha,runtime_sha])
    assert pack_sha!=PACK_PIN and guard.app_idle()
    assert subprocess.check_output(['git','branch','--show-current'],cwd=R,creationflags=subprocess.CREATE_NO_WINDOW).decode().strip()=='issue/ISSUE-20261011-02-original-fidelity'
    assert subprocess.check_output(['git','rev-parse','--short=8','HEAD'],cwd=R,creationflags=subprocess.CREATE_NO_WINDOW).decode().strip()=='58438784'
    checked=M/('候选-'+tag)
    review=verify_set(S,checked/'验证清单.sha256',candidate_sha)
    required=['运行清单.sha256','实测.json','补充检查.json','staged.json','inventory.json','当前版本.md.txt','画面清单.json','影片.json']
    bound(checked,review,*(checked/k for k in required))
    bound(SD,review,*(file for name in ['delivery','tests','project']for file in (SD/name).rglob('*') if file.is_file() and '__pycache__'not in file.parts))
    bound(OLD,review,SNAP,INDEX,*(OLD/k for k in supplements()))
    assert len(supplements())==4
    paths=manifest_rows(checked/'运行清单.sha256')
    assert hashlib.sha256(manifest(paths)).hexdigest()==runtime_sha==sha(checked/'运行清单.sha256')
    assert pack_sha==paths['Windows/AsukaMotion.pck']
    source={k[8:]:h for k,h in paths.items() if k.startswith('project/')}
    win={k[8:]:h for k,h in paths.items() if k.startswith('Windows/')}
    assert len(paths)==len(win)+len(source)==351 and len(win)==6
    old=read(U/'baseline.json')['inputs']
    official=manifest_rows(E/'冻结清单.sha256')
    assert all(sha(E/k)==v for k,v in SIG.items())
    assert old=={k[8:]:v for k,v in official.items()if k.startswith('project/')}
    assert win==({k[8:]:v for k,v in official.items()if k.startswith('Windows/')}|{'AsukaMotion.pck':pack_sha})
    overlay=read(U/'overlay.json')
    stage=read(checked/'staged.json')
    record=read(checked/'实测.json')
    inputs=project_source(SD/'project')
    assert 'trial' not in overlay and inputs==overlay['overlay'] and len(inputs)==20
    assert source==project_source(COMBO)==stage['source']
    assert (old|inputs).items()<=source.items() and source.keys()-(old|inputs).keys()==SIDE
    for k in SIDE:
        side=checked/'脚本标识'/k
        bound(checked,review,side)
        assert sha(side)==source[k]
    assert stage['pack']==pack_sha==record['pck'] and stage['prior']==PACK_PIN
    assert record['staged']==sha(checked/'staged.json')
    assert stage['tag']==record['version']==PACKAGE_GROUP and re.fullmatch('[a-z0-9_-]+',stage['tag'])
    for file in ['staged.json','inventory.json']:
        assert sha(checked/file)==sha(U/stage['tag']/file)
    assert stage['audio'] and len(stage['audio'])==34
    assert record['runs']
    import cohort
    equivalence=cohort.connect(stage)
    assert record['source_link']==equivalence
    if equivalence:
        for name in ['staged.json','inventory.json']:
            original=checked/'差量来源'/name
            bound(checked,review,original)
            assert sha(original)==sha(U/'build01'/name)
            if 'second_update' in equivalence:
                second=checked/'差量来源/build02'/name
                bound(checked,review,second)
                assert sha(second)==sha(U/'build02'/name)
    if equivalence and 'second_update' in equivalence:
        from eye_release import PLAN_PATH,approved_plan,extra_cases
        plan03=approved_plan()
        file03=checked/'差量来源'/PLAN_PATH.name
        bound(checked,review,file03)
        assert sha(file03)==equivalence['source_approval']
        for key,fp in plan03['evidence'].items():
            item=checked/'差量来源/范围'/(fp+Path(key).suffix)
            bound(checked,review,item)
            assert sha(item)==fp
        cases=extra_cases(equivalence)
        assert set(cases)<=record['runs'].keys()
        for label,flags in cases.items():
            parent_pack=equivalence['third_update']['parent_pack'] if 'third_update' in equivalence else pack_sha
            assert record['runs'][label]['cases']==flags and record['runs'][label]['tested_pack']==parent_pack
            target=checked/'测量'/label/'target.json'
            bound(checked,review,target)
            assert sha(target)==plan03['targets'][label]['sha256']
    if equivalence and 'third_update' in equivalence:
        from patch04 import check_archive
        check_archive(record['runs'],checked,lambda file:bound(checked,review,file),equivalence)
    for name in record['runs']:
        assert re.fullmatch('[a-z0-9_-]+',name)
        q=checked/'测量'/name
        for file in ['result.json','probe.json','actual.json','pack-read.json']:
            bound(checked,review,q/file)
            assert sha(q/file)==sha(U/name/file)
        result=read(q/'result.json')
        origin=cohort.origin(name,stage,equivalence)
        assert result['after']==origin['source'] and result['source_unchanged'] and not result['errors']
        assert result['terminal']['returncode']==0 and result['terminal']['cleanup_ok']
        assert read(q/'pack-read.json')['sha256']==record['runs'][name]['tested_pack']==origin['pack']
    changes={k:dict(before=old.get(k),after=v)for k,v in source.items()if old.get(k)!=v}
    assert record['changes']==changes and set(changes)==inputs.keys()|SIDE
    assert set(changes)<=ALLOWED|EXTRA|SIDE
    archive=verify()
    additions=sorted('project/'+k for k in changes if k not in old)
    assert additions==archive['additions'] and len(additions)==6
    expected={'当前版本.md':TEXT_PIN,'Windows/AsukaMotion.pck':PACK_PIN}
    expected.update({'project/'+k:old[k]for k in changes if k in old})
    assert len(expected)==18 and archive['files']==expected
    assert archive['sha256']==stage['backup'] and stage['supplements']==supplement_pins()
    assert all(sha(WIN/k)==h for k,h in win.items() if k!='AsukaMotion.pck')
    assert not list(NEXT.parent.glob('*.exe')) and guard.app_idle()
    return dict(inputs=source,windows=win,reviewed=len(review),candidate=candidate_sha,runtime=runtime_sha,
                tag=tag,package=pack_sha,changes=changes,previous=PACK_PIN,backup=archive['sha256'],
                additions=additions,supplements=stage['supplements'])

def original(receipt):
    assert project_source(SRC)==read(U/'baseline.json')['inputs']
    assert observed(BASE_PACK)==PACK_PIN and observed(NEXT)==receipt['package']
    assert verify()['files']==baseline() and guard.app_idle()

def active(receipt):
    assert guard.app_idle() and observed(NEXT) is None and observed(BASE_PACK)==receipt['package']
    assert observed(U/'installation.json')==hashlib.sha256(encode(receipt)).hexdigest()
    freeze=M/'冻结清单.sha256'
    assert observed(freeze)==receipt['runtime']
    assert project_source(SRC)==receipt['inputs']
    assert {p.name:sha(p) for p in WIN.iterdir()}==receipt['windows']
    verify_set(S,freeze,receipt['runtime'])

def phase(tag,candidate_sha,pack_sha,runtime_sha):
    receipt=signed(tag,candidate_sha,pack_sha,runtime_sha)
    if observed(NEXT) is None:
        active(receipt)
    else:
        original(receipt)
    return receipt

def install(tag,candidate_sha,pack_sha,runtime_sha):
    with guard.BASE['SLOT']['heavy_slot']() as acquired:
        guard.check(acquired,'Shared Windows seat busy')
        receipt=signed(tag,candidate_sha,pack_sha,runtime_sha)
        edits=[]
        source=receipt['inputs']
        with zipfile.ZipFile(SNAP) as archive:
            for key,row in sorted(receipt['changes'].items()):
                old=recover(archive,'project/'+key) if row['before'] is not None else None
                if old is not None:assert hashlib.sha256(old).hexdigest()==row['before']
                nxt=(COMBO/key).read_bytes()
                assert hashlib.sha256(nxt).hexdigest()==row['after']
                edits.append((SRC/key,old,nxt))
        activation=U/'installation.json'
        freeze=M/'冻结清单.sha256'
        edits.extend([(activation,None,encode(receipt)),(freeze,None,(M/('候选-'+tag)/'运行清单.sha256').read_bytes())])
        def ready():
            assert project_source(SRC)==source and read(activation)==receipt
            assert sha(freeze)==runtime_sha and guard.app_idle()
        def finish():
            active(receipt)
        status=apply_update(U/('publish-'+tag),[tag,candidate_sha,pack_sha,runtime_sha],edits,
            BASE_PACK,NEXT,PACK_PIN,pack_sha,lambda:original(receipt),ready,finish)
        print(status,pack_sha,runtime_sha,len(receipt['changes']))

if __name__=='__main__':
    print('Verified only',phase(*sys.argv[1:])['package'])

