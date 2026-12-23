"""One-time source registration for actors r07, with a non-writing reproduction mode."""
from pathlib import Path
import io,json,sys,zipfile
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE/'staging/r07'))
import prepare73 as q
import assemble as m
from build import ROOT,S,A,H,D,I,content,digest,PRIOR,CHANGED,GUIDES
assert __debug__ and A.resolve().drive=='X:' and A==HERE
REVIEW='3ea3b9d63597d883fcaa90450045ee5cacdcd0d20cd186d36f260b3359c790c7'
SIGHT='617fa3313bacf00d63a83eb24f8c2d7a80b4c803c281d4241fdfde991a3c31f8'
DOMAIN='239e0c85a305aafa1604932d9d3cd88a39fbe4194b4d28740736e5904f042031'
REPORT='fe917ea0eb9a5a847759407ee11e0cb6b69dc6146d570dfba8390648a27b8b8d'
HISTORY=A/'history/r06'
SOURCE=A/'history/eyes-r07/trial73.zip'
TARGET='portrait:kan01b'
def prereq():
    content(Path(q.__file__),'448fbb40ae47dc800fa39f5b8ac96677eb84164f967d7975395738df9174add0')
    data=q.OUTPUT/'report.json'
    report=json.loads(content(data,REPORT))
    source=q.E/'blinkwide73-scope.json'
    proof=q.E/'blinkwide73-branches.json'
    extra=q.E/'wide78/extra.json'
    lookup=q.E/'blinkwide73-formal-domain.json'
    result=S/'证据/口型修订-r03/独审/立绘眼睑-c4aec4ba.md'
    watch=H/'eye_natural_sight/fix/trial73.json'
    pins={source:q.SIGNED73,proof:q.BRANCHES,lookup:DOMAIN,extra:q.MARKS72,result:REVIEW,watch:SIGHT,data:REPORT}
    scope=json.loads(content(source,pins[source]))
    branches=json.loads(content(proof,pins[proof]))
    domain=json.loads(content(lookup,DOMAIN))
    assert scope['candidate']==branches['candidate']==domain['candidate']
    assert domain['scope']==branches['scope']==q.SIGNED73
    assert domain['branch_proof']==q.BRANCHES and domain['identity']==report['identity']
    assert sorted(domain['eligible'])==report['remaining_cases']['never_resolved']
    assert set(domain['roots'])==set(json.loads(content(I/'identity/dependencies-r02.json',domain['roots_input']))['roots'])
    assert len(domain['roots'])==1310 and all(not row['reaches_socket24_25'] for row in domain['roots'].values())
    assert all(not r['overlap']for r in domain['access'].values())
    assert len(domain['sites'])==6 and all(not r['hiy_hits'] for r in domain['sites'].values())
    assert sum(len(r['kan01b_sites'])for r in domain['sites'].values())==13
    review=content(result,REVIEW).decode()
    assert review.splitlines()[2].startswith('**通过。**') and q.SIGNED73 in review and '351.75' in review
    for key,entry in scope['candidate'].items():
        pins[H/entry['source']]=entry['after']
        assert report['members'][key]['trial']==entry['after'] and entry['after'] in review
    sight=json.loads(content(watch,SIGHT))
    assert sight['confirmed'] is True and sight['report']=='scope-trial73' and sight['group']=='fix'
    frames=set()
    for page in sight['pages']:
        p=page['proof']
        assert p['pin']==sight['pin'] and p['report']==sight['report']
        for i,w in enumerate(p['windows'],1):
            if w['id']==TARGET:
                assert i in page['seen'] and w['source']=='blinkwide73'
                frames.add(w['frame'])
        assert not any(n['id']==TARGET and n['severity']=='fix'for n in page['findings'])
    assert frames=={50,51,66,67,68,70},frames
    assert sum(len(p['seen'])for p in sight['pages'])==16
    assert {n['id']for p in sight['pages']for n in p['findings']if n['severity']=='fix'}=={'portrait:hiy_c05x','portrait:hiy_c08x'}
    merged=H/'eyes_audit/trial73-views'
    pins[merged/'manifest.json']='bf9b201cf34a53aad967560094c7d741f6f8bf0deb7e5228a69b8d5a85849b46'
    combine=json.loads(content(merged/'manifest.json',pins[merged/'manifest.json']))
    assert combine['inputs'][watch.relative_to(ROOT).as_posix()]==SIGHT
    for key in ('summary.json','open.jsonl'):pins[merged/key]=combine['outputs'][key]
    tally=json.loads(content(merged/'summary.json',pins[merged/'summary.json']))
    assert tally['plan_sha256']==sight['pin'] and tally['human_unique']==tally['whole_lossless']==16
    left=[json.loads(row) for row in content(merged/'open.jsonl',pins[merged/'open.jsonl']).splitlines()]
    assert len(left)==4 and all(item['severity']=='fix' and item['id'] not in domain['roots'] for item in left)
    assert {(r['id'],r['frame']) for r in left}=={(key,n) for key in ('portrait:hiy_c05x','portrait:hiy_c08x') for n in (51,67)}
    files,r=q.prepare()
    assert json.loads(json.dumps(r))==report
    for k in sorted(CHANGED):
        part=D/('r07dev63' if k==GUIDES else 'r07dev73')/'project'/k
        assert content(part,report['members'][k]['new'])==files[k]
    manifest=q.plan(files,scope)
    assert digest(manifest)==report['source_preview']
    raw={p.relative_to(ROOT).as_posix():content(p,sha) for p,sha in pins.items()}
    return files,manifest,raw,sorted(frames)
def exclusive(path,raw):
    assert path.resolve().is_relative_to(A.resolve()) and not path.is_symlink()
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb')as stream:stream.write(raw)
    assert path.read_bytes()==raw
def archive(raw):
    # Relative source names make the source side of the projection recoverable independently of any mutable trial checkout.
    dst=io.BytesIO()
    with zipfile.ZipFile(dst,'w')as z:
        for name,value in sorted(raw.items()):
            item=zipfile.ZipInfo(name,(2026,12,20,0,0,0))
            z.writestr(item,value,compress_type=zipfile.ZIP_DEFLATED,compresslevel=7)
    return dst.getvalue()
def check_source(raw):
    with zipfile.ZipFile(SOURCE)as z:
        assert set(z.namelist())==set(raw) and len(z.namelist())==len(raw)
        for name,val in raw.items():assert z.read(name)==val
def promote():
    files,manifest,raw,frames=prereq()
    active=A/'project'
    names=['project/'+k for k in sorted(CHANGED)]+['inputs.json','production.txt','seals/r06.json']
    assert not (A/'seals/r07.json').exists() and not SOURCE.exists() and not HISTORY.exists()
    assert {p.relative_to(active).as_posix()for p in active.rglob('*')if p.is_file()}==set(files)
    with zipfile.ZipFile(D/'versions/r06.zip')as old:
        assert len(old.namelist())==122 and all((A/n).read_bytes()==old.read(n) for n in old.namelist())
        assert {k for k,v in files.items()if v!=old.read('project/'+k)}==CHANGED
        for n in names:
            assert (A/n).resolve().is_relative_to(A.resolve()) and not (A/n).is_symlink()
        # All historical copies are complete and checked before touching the release sources.
        for n in names:exclusive(HISTORY/n,old.read(n))
        exclusive(SOURCE,archive(raw))
        check_source(raw)
        assert all((HISTORY/n).read_bytes()==old.read(n)==(A/n).read_bytes() for n in names)
        for k in sorted(CHANGED):
            path=active/k
            path.write_bytes(files[k])
            assert path.read_bytes()==files[k]
        (A/'inputs.json').write_bytes(manifest)
    assert all((active/n).read_bytes()==v for n,v in files.items())
    assert (A/'inputs.json').read_bytes()==manifest
    print('active',len(files),'iris',frames,'inputs',digest(manifest),'source',digest(SOURCE.read_bytes()))
def verify():
    files,manifest,raw,frames=prereq()
    check_source(raw)
    current=(A/'seals/r07.json').read_bytes()
    seal=json.loads(current)
    assert set(files)==set(seal['files']) and len(files)==42
    assert all(content(A/'project'/k,seal['files'][k]['sha256'])==raw for k,raw in files.items())
    assert (A/'inputs.json').read_bytes()==manifest
    assert content(HISTORY/'seals/r06.json',PRIOR)==(A/'seals/r06.json').read_bytes()
    with zipfile.ZipFile(D/'versions/r06.zip')as old:
        for n in ['project/'+k for k in sorted(CHANGED)]+['inputs.json','production.txt','seals/r06.json']:
            assert (HISTORY/n).read_bytes()==old.read(n)
        assert {n for n,v in files.items()if old.read('project/'+n)!=v}==CHANGED
    print('actors:r07:'+digest(current),'unchanged',len(files)-len(CHANGED),'windows',frames,
          'inputs',digest(manifest),'source',digest(SOURCE.read_bytes()))
if __name__=='__main__':
    if sys.argv[1:]==['--promote']:promote()
    elif sys.argv[1:]==['--verify']:verify()
    else:raise SystemExit('select --verify or --promote')
