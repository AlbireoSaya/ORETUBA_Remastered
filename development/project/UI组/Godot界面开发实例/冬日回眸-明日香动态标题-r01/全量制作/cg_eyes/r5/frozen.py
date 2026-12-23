"""Read-only validation of the immutable r3 tables. No engine or media reads."""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile
import json
import math

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
P=BASE.parent
ROOT=next(p for p in P.parents if (p/'Galgame.md').is_file())
TEMP=ROOT/'临时/Wingless-FullMotion-20261219'
R3='39298831f1de7682cdff5e933c02be6d521ce392bd4acb5cfe29aefc4e9f172f'
OVERLAY='06298b222130b97c4524830333fea1bc29fe4f130a62201dec6906237a37d19a'
ZIPS={3:'d3ec1ce20327ddc05a2f907dbfcf1fc41c452e8a02484bc9ea4e76cbaa6868cc',
      4:'45ceeeb2274ee4dd411dbda3d6cb2d856f7ea89695b3daf25d6a7a04f59d74a5'}
INDEX='project/motion/cg/index.json'
COVER='cg/coverage.jsonl'
ALLOW='cg/approved_visual.json'
CHANGED={'cg:mis72','cg:asu68','cg:hiy71','cg:yy_10'}


def require(condition,context):
    if not condition:
        raise ValueError(context)


def digest(data):
    return sha256(data).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def records(data,field='id'):
    result={}
    for line in data.decode('utf-8-sig').splitlines():
        if not line.strip():
            continue
        r=json.loads(line)
        k=r[field]
        require(k not in result,('duplicate',k))
        result[k]=r
    return result


def table(path,field='id'):
    return records(path.read_bytes(),field)


def frozen():
    manifest=(BASE/'freeze.sha256').read_bytes()
    require(digest(manifest)==R3,'r3 manifest')
    names=set()
    for line in manifest.decode().splitlines():
        h,name=line.split('  ')
        require(name not in names and digest((BASE/name).read_bytes())==h,name)
        names.add(name)
    require(len(names)==14,'r3 file count')
    locked=dict(z.split('\t') for z in (BASE/'sources.tsv').read_text('utf8').splitlines()[1:])
    eyes,notes,audit=[table(BASE/n) for n in ('eyes.jsonl','coverage.jsonl','alignment.jsonl')]
    require(eyes.keys()==notes.keys()==audit.keys()==locked.keys() and len(eyes)==223,'r3 ids')
    seen={}
    for k,row in eyes.items():
        marks=row['eyes']
        count=Counter(e['actor'] for e in marks)
        actors=notes[k]['actors']
        require(row['sha256']==locked[k]==notes[k]['sha256'],k)
        require(seen.setdefault(locked[k],marks)==marks,k)
        require(len(marks)==len(audit[k]['alignments'])==notes[k]['eyes']<=8,k)
        require(marks or notes[k]['reason'],k)
        require(all(0<=n<len(actors) and 1<=c<=2 for n,c in count.items()),k)
        for i,a in enumerate(actors):
            require(a['actor']==i and count[i]==a['eyes'] and bool(a['reason'])==(count[i]<2),k)
        for e,q in zip(marks,audit[k]['alignments'],strict=True):
            require(len(e['line'])==17 and e['actor']==q['actor'] and 0<e['weight']<100,k)
            require(q['ink']>=.70 and q['rim']>=.70 and q['pupil']>=.42,k)
            require(e['iris'][2]>0 and e['iris'][3]>0 and abs(e['angle'])<math.pi,k)
            prev=-math.inf
            for x,t,m,b,c in e['line']:
                require(prev<x and t<=m<=b and t<=c<=b and math.isfinite(x+t+m+b+c),k)
                prev=x
    require(len(seen)==208 and sum(len(r['eyes']) for r in eyes.values())==392,'frozen totals')
    for k in 'hiy13b hiy13c ai_61a asu10a ai_33b mis75a ore06a hiy71a'.split():
        require(not eyes['cg:'+k]['eyes'],k)
    for k in 'hiy13 hiy13a ai_61 asu10 ai_33 mis75 ore06b hiy71'.split():
        require(len(eyes['cg:'+k]['eyes'])>=2,k)
    require([e['actor'] for e in eyes['cg:mis72']['eyes']]==[0,1],'profile')
    require([e['actor'] for e in eyes['cg:mis72a']['eyes']]==[1],'profile variant')
    require(len(eyes['cg:cg_asu05']['eyes'])==8,'ensemble')
    print('r3 frozen data only: 14 files, 223 IDs, 208 unique, 392 eyes, 6664 knots')
    return eyes,notes,audit


def overlay(eyes):
    from curves import fixes
    raw=(HERE/'eyes.jsonl').read_bytes()
    delta=records(raw)
    require(digest(raw)==OVERLAY and delta.keys()==CHANGED,'r5 delta')
    expected=dict(eyes)
    for k,d in delta.items():
        src=eyes[k]
        test=deepcopy(src)
        fixes(k[3:],test['eyes'])
        require(test==d and test!=src and src['sha256']==d['sha256'],k)
        require([e['actor'] for e in d['eyes']]==[e['actor'] for e in src['eyes']],k)
        expected[k]=d
    return expected


def archive(version):
    bundle=TEMP/'cg'/f'cg-r{version}-source-review.zip'
    require(digest(bundle.read_bytes())==ZIPS[version],bundle.name)
    with ZipFile(bundle) as z:
        files={p:z.read(p) for p in (INDEX,COVER,ALLOW)}
    require(set(json.loads(files[ALLOW]))==set(json.loads(files[INDEX])['items']),'archive ids')
    return files


def bridge(k,row,notes,card,report):
    marks=row['eyes']
    require(row['sha256']==card['sha256']==report['sha256'],k)
    require(report['eye_note']==notes['reason'] and report['eyes']==len(marks),k)
    require(len(notes['actors'])==len(card['people'])==len(report['eyes_by_actor']),k)
    fringe=0
    for n,p in enumerate(card['people']):
        src=[e for e in marks if e['actor']==n]
        require(len(p['eyes'])==len(src)==report['eyes_by_actor'][n],(k,n))
        for e,v in zip(src,p['eyes'],strict=True):
            require(v['factor']==1 and all(v[a]==e[a] for a in ('angle','iris','weight')),k)
            require([v['lo'],v['hi']]==[e['line'][0][0],e['line'][-1][0]],k)
            require([[x]+p for x,p in zip(v['knots'],v['line'],strict=True)]==e['line'],(k,'knots'))
            rect=card['rect']
            for i in (0,1):
                scale=card['size'][i]/rect[i+2]
                require(abs(v['metric'][i]-scale)<1e-6,(k,'scale'))
                require(abs((v['origin'][i]-rect[i])*scale-e['origin'][i])<1e-5,(k,'origin'))
            fringe+=len(v['fringe'])
            require(len(v['fringe'])<=5 and all(0<=a<=1 for a in v['skin']),k)
    return fringe


def archived_r3(eyes,notes):
    files=archive(3)
    items=json.loads(files[INDEX])['items']
    coverage=records(files[COVER])
    n=sum(bridge(k,e,notes[k],items[k],coverage[k]) for k,e in eyes.items())
    print('r3 numerical archive only:',digest(files[INDEX]),'fringes',n)
