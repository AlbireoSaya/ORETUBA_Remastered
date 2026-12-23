"""Withdraw only ten groups from r59's live dispatch. Use -B -I -X utf8.
An existing candidate is always verified byte for byte and never overwritten.
"""
from collections import Counter
from copy import deepcopy
from pathlib import Path
import hashlib, json, re, sys
if not __debug__ or not sys.dont_write_bytecode:
    raise SystemExit('Run python -B -I -X utf8 without -O.')
HERE=Path(__file__).resolve().parent
D=HERE.parents[1]
OLD=D/'lid-follow-20261222/integration/r59'
RELEASE=Path('E:/Wingless-LidFollow-20261222/release/rev59')
OUT=Path('E:/Wingless-Static10-20261222/integration')
PIN='f134c23329af59293c735a63660fc35bdba6604e16351d29e6df3ef5fb83b5eb'
MAN='597c4362097eb1e222fa730f07d04f09c05d7379c366eba699d1f06a4fadc00f'
BASE=D/'eyelids-20261222/integration'
PARSER=D/'ui-r40/release'
assert hashlib.sha256((BASE/'baseline.py').read_bytes()).hexdigest()=='9366f3c7dd4cf688777a4edb2e8ee7ce95f32db2bfc86681d132c89c5fede8ba'
assert hashlib.sha256((PARSER/'pck40.py').read_bytes()).hexdigest()=='398bdb9f9579b18543d70cc0665560bf6f5d0fd3fbc840b9bbc58c3bb5ac74b7'
sys.path[:0]=[str(BASE),str(PARSER)]
from baseline import sha,pack,load,save,tsv,mapping,eyes,GAME,DATA,PREFIX
from pck40 import parse

def original():
    for path in [GAME/'Wingless.pck',RELEASE/'Wingless.pck']:
        if path.is_file():
            data=path.read_bytes()
            if sha(data)==PIN:
                return parse(data)
    raise ValueError('r59 missing')
F=original()
assert len(F)==897 and sha((OLD/'manifest.json').read_bytes())==MAN
meta=load(OLD/'manifest.json')
assert meta['delta_sha256']==sha((OLD/'delta.json').read_bytes())
assert all(sha(F[n])==v for n,v in meta['files'].items())
prior=load(OLD/'delta.json')
L,C=PREFIX+'links.json',PREFIX+'contract.gd'
links=json.loads(F[L])
assert pack(links)==F[L] and set(links)=={'v','gallery','gallery_scope','story','prelude'}
catalog=load(DATA/'gallery-catalog/index.json')
pics={i:r for i,r in enumerate(catalog['pictures'],1)}
names=['背景-233','京-15','明日香-44','明日香-32','明日香-31','鸣-2','鸣-3','鸣-1','小鸠-4','明日香-6']
# Rebuild the actual categories before the user's filters are applied.
short=json.loads(re.search(rb'(?m)^const SHORT=(.*)$',F['formal/ui/ending/paper.gd'])[1])
suffix=re.compile(r'^([A-Z]+_?[0-9]+)([A-Z]{1,2})?$')
assert suffix.pattern.encode() in F['gallery/gallery.gd']
ordinary=set(load(DATA/'age-rating-r01.json')['all_ages_gallery_entries'])
assert len(ordinary)==940
def numbered(full):
    order=[s for s,r in pics.items()if full or r['id']in ordinary]
    ids=[j for j,s in enumerate(order)if pics[s]['kind']=='cg']
    sorted_cg=sorted((order[j]for j in ids),key=lambda s:pics[s]['id']not in ordinary)
    for j,s in zip(ids,sorted_cg):order[j]=s
    counts=Counter()
    titles={}
    labels={}
    for i in order:
        r=pics[i]
        part=suffix.fullmatch(r['label'].upper())
        key=r['id']
        if part and r['kind'] in ('cg','background','cutin'):
            key=(r['kind'],part[1],tuple(r['sources']),tuple(r['image']['size']),tuple(r['routes']))
        if key not in labels:
            family={'background':'背景','cutin':'切入图'}.get(r['kind'])
            family=family or '·'.join(short[k] for k in r['routes'] if k in short)
            family=family or ('共通' if not r['routes'] or 'common'in r['routes'] else '其他')
            counts[family]+=1
            labels[key]=f'{family}-{counts[family]}'
        titles[i]=labels[key]
    return titles
titles=numbered(True)
allages=numbered(False)
assert {s for s in titles if titles[s]in names}=={s for s in allages if allages[s]in names}
slots=sorted(i for i in pics if titles[i] in names)
assert slots==[18,19,20,21,550,551,552,553,652,653,654,655,656,797,798,799,984,1111,1143],slots
assert set(slots)=={s for s,r in mapping.items() if r['title']in names}
assert {titles[s] for s in slots}==set(names) and all(pics[s]==mapping[s]['row'] for s in slots)
assert pics[728]['label']==pics[984]['label']=='YY_01' and titles[728]=='其他-20'
assert pics[728]['image']['sha256']!=pics[984]['image']['sha256']
fields={'gallery':'picture_id','story':'use_id','prelude':'site'}
drop={k:[r for r in prior[k] if r['slot']in slots] for k in fields}
kept={k:[r for r in prior[k] if r['slot']not in slots] for k in fields}
removals={k:[r[f] for r in drop[k]] for k,f in fields.items()}
assert {k:len(v) for k,v in removals.items()}=={'gallery':19,'story':25,'prelude':8}
assert removals['gallery']==[pics[s]['id'] for s in slots]
assert links['gallery'].keys()==links['gallery_scope'].keys()
cards={links['gallery'][k]['id'] for k in removals['gallery']}
assert len(cards)==19
for kind,field in fields.items():
    assert {str(r[field])for r in prior[kind]}==links[kind].keys()
    for r in prior[kind]:
        entry=links[kind][str(r[field])]
        assert entry['id']==r['card'] and entry['mode']==r['mode'] and entry['rect']==r['rect']
        assert (entry['id']in cards)==(r['slot']in slots)
        if kind=='gallery':
            row=pics[r['slot']]
            assert titles[r['slot']]==mapping[r['slot']]['title']
            assert row['id']==r[field] and row['image']==entry['image']
        else:
            assert entry['sha']==r['sha'] and entry['size']==r['size']
            assert entry['request']['use_id']==(r[field] if kind=='story' else None)
        if r['slot']in slots and kind=='gallery':
            assert sha((DATA/row['image']['file']).read_bytes())==row['image']['sha256']
# An inactive alias can name the same picture. It must stay inactive.
calls={}
for s in slots:
    for c in mapping[s]['calls']:
        req=c['request'].copy()
        key=req['use_id']
        kind='story'
        if key is None:
            kind='prelude'
            key=req['scene']+':'+str(req['site']['pc'])
            assert req['role']=='shot_named'
            req['role']='named_picture'
        assert (kind,key) not in calls
        calls[kind,key]=(s,req)
        if str(key)in links[kind]:
            entry=links[kind][str(key)]
            assert req==entry['request'] and key in removals[kind]
            assert next(r['slot']for r in drop[kind]if r[fields[kind]]==key)==s
inactive={k for k in calls if str(k[1])not in links[k[0]]}
assert inactive=={('story',81818),*(('prelude',k) for k in ['03_03b.sob:352','03_03i.sob:6736','03_03i.sob:7688','03_03i.sob:7996','03_03i.sob:8304','staff.sob:1300'])}
assert set(calls)-inactive=={(k,p)for k in ['story','prelude']for p in removals[k]}
assert not {(r['source'],r['scene'])for r in catalog['recalls']}&{(req['source'],req['scene'])for _,req in calls.values()}
assert not {r['image']['sha256'] for r in catalog['recalls']}&{pics[s]['image']['sha256'] for s in slots}

def guards(obj):
    return [sha(pack(obj)).encode(),
        ('const USES := {'+','.join(f'{u}:true' for u in sorted(map(int,obj['story'])))+'}').encode(),
        b'const PRELUDE := '+pack({key:e['request']['asset_key'] for key,e in obj['prelude'].items()}).strip()]
def candidate():
    new=deepcopy(links)
    for k,f in fields.items():
        for key in removals[k]:
            del new[k][str(key)]
            if k=='gallery':del new['gallery_scope'][key]
        assert new[k].keys()=={str(r[f])for r in kept[k]}
    assert new['gallery'].keys()==new['gallery_scope'].keys()
    assert [len(new[k]) for k in fields]==[206,356,2]
    assert [sum(bool(r['eyes'])for r in kept[k])for k in fields]==[154,278,2]
    assert len({titles[r['slot']]for r in kept['gallery']})==117
    assert set(new['prelude'])=={'p03_01d.sob:16908','p04_01c.sob:11092'}
    assert pics[728]['id']in new['gallery']
    code=F[C]
    for before,after in zip(guards(links),guards(new)):
        assert code.count(before)==1
        code=code.replace(before,after)
    assert all(code.count(z)==1 for z in guards(new))
    assert not {str(x)for x in removals['story']} & {s.decode()for s in re.findall(rb'([0-9]+):true',code)}
    assert not any(k.encode()in code for k in removals['prelude'])
    return {C:code,L:pack(new)}

def build(emit):
    dest=OUT/'r01/project'
    assert dest.resolve()==dest and OUT.drive.upper()=='E:'
    overlay=candidate()
    for key,raw in overlay.items():
        path=dest/key
        assert path.resolve()==path and path.is_relative_to(dest)
        save(path,raw,emit)
    assert {p.relative_to(dest).as_posix()for p in dest.rglob('*')if p.is_file()}==overlay.keys()
    delta=pack(dict(base=PIN,version='r01',previous='rev59',previous_manifest=MAN,groups=117,
                    group_names=names,slots=slots,static_slots=slots,incremental=dict(slots=slots),
                    removed_uses=removals['story'],removals=dict(groups=names,**removals),
                    already_static={k:sorted(x for a,x in inactive if k==a)for k in ['story','prelude']},
                    **kept))
    manifest=pack(dict(base=PIN,base_manifest=MAN,version='r01',groups=117,gallery=206,story=356,prelude=2,
                        files={k:sha(v)for k,v in overlay.items()},delta_sha256=sha(delta),
                        sources={'integration/build.py':sha(Path(__file__).read_bytes())}))
    save(HERE/'r01/delta.json',delta,emit)
    save(HERE/'r01/manifest.json',manifest,emit)
    print('r01 manifest',sha(manifest),'delta',sha(delta))
    print('removed',slots,{k:len(v) for k,v in drop.items()})
    print('retained', {k:len(v)for k,v in kept.items()})
    print({k:(sha(v),len(v))for k,v in overlay.items()})
if __name__=='__main__':build('--emit'in sys.argv)
