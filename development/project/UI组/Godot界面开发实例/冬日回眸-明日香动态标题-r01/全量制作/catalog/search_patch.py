"""Add only verified person-name search spellings. Historical catalog and permissions stay unchanged."""
from inventory import *
from unicodedata import normalize
from menu_check import UI,SCENES,constant
from check_r6 import FOLDER,STAMP,verify as eye_check
from actor_labels import EVIDENCE
import argparse
OUT=HERE/'phase03-search'
INDEX=OUT/'index.json'
DELTA=OUT/'delta.json'
SIGN=OUT/'assembly.json'
CHANGES={'cg:ai_37':['LR2001','巴尼D'],'cg:ai_39':['巴尼D'],'cg:asu62':['巴尼D']}
def extend(data):
    original=read(FOLDER/'index.json')
    assert original==data
    known=read(EVIDENCE)['accepted']
    sources={r['id']:r['library']['key'] for r in lines(FOLDER/'aliases.jsonl')if r['id'].startswith('cg:')}
    assert len(sources)==len(known)==254 and set(sources.values())==set(known)
    added={};should=defaultdict(list)
    for row in data['cg']:
        names=set()
        for code in [row['id'],*row['alias_ids']]:
            proof=known[sources[code]]
            assert proof['review']is False and proof['basis']=='direct' and proof['sha256']==row['sha256']
            names.update(proof['people'])
        assert names<=set(row['aliases'])
        for name in names:should[name].append(row['id'])
        extra=sorted({normalize('NFKC',name) for name in names}-set(row['aliases']))
        if extra:
            assert all(x.isascii()or x.startswith('巴尼') for x in extra)
            added[row['id']]=extra
            row['aliases'].extend(extra)
    assert added==CHANGES and len(should)==32
    assert data['portraits']==original['portraits']
    for a,b in zip(original['cg'],data['cg'],strict=True):
        assert b=={**a,'aliases':a['aliases']+added.get(a['id'],[])}
    titles=dict(zip(constant(UI,'TITLE_GROUPS'),constant(SCENES,'SCENES'),strict=True))
    lookup={r['sha256']:titles[r['group']]for r in data['cg']if r['group'] in titles}
    def find(store,term):
        out=[]
        for r in store['cg']:
            fields=[str(r.get(k,''))for k in ('actor','group','variant','id','asset_key','source','sources','actor_id','aliases','alias_ids')]
            fields.append(titles.get(r['group'],lookup.get(r['sha256'],r['group'])))
            if term.lower() in ' '.join(fields).lower():out.append(r['id'])
        return out
    tests=[];new=[]
    for name,wanted in sorted(should.items()):
        narrow=normalize('NFKC',name)
        before=find(original,narrow)
        full=find(data,name)
        actual=find(data,narrow)
        assert full==actual==wanted and find(original,name)==full,(name,full,actual,wanted)
        if full!=before:new.append(dict(term=narrow,previous=before,now=actual))
        tests.append(dict(name=name,narrow=narrow,matches=actual))
    assert len(new)==2 and sum(len(r['now'])-len(r['previous'])for r in new)==4
    for case in read(HERE/'phase01-checks.json')['blocked_same_bytes']:
        assert not find(data,case['id']) and not find(data,case['id'][3:])
    return dict(schema='wings-name-spellings/1',added=added,unchanged_cg=len(data['cg'])-len(added),changed_queries=new,checked=tests)
def verify(write=False,release=False):
    eyes=eye_check(False)
    assert digest(STAMP)=='74094e9712ef126a5e60349b5da862268e2e0245ccfb65269e677322bee655a1'
    prior=read(FOLDER/'assembly.json')
    assert prior['pins'][rel(EVIDENCE)]==digest(EVIDENCE)
    current=read(FOLDER/'index.json')
    delta=extend(current)
    make=lambda x:(js(x)+'\n').encode()
    buffers={INDEX:make(current),DELTA:make(delta)}
    keep=[FOLDER/'assembly.json',FOLDER/'index.json',FOLDER/'aliases.jsonl',FOLDER/'pack.jsonl',STAMP,EVIDENCE,
          HERE/'search_patch.py',HERE/'check_r6.py',ROOT/eyes['source'],UI,SCENES]
    pins={rel(k):digest(k) for k in keep}|{rel(k):sha(v)for k,v in buffers.items()}
    buffers[SIGN]=make(dict(schema='wings-approved-search/1',stage='phase03-search',sample=True,base=rel(FOLDER/'assembly.json'),
             eyes=rel(STAMP),approved=prior['approved'],index=rel(INDEX),pack=rel(FOLDER/'pack.jsonl'),aliases=rel(FOLDER/'aliases.jsonl'),pins=pins))
    if write:
        assert not OUT.exists()
        OUT.mkdir()
        for f,b in buffers.items():save(f,b)
    for f,b in buffers.items():assert f.read_bytes()==b,f.name
    if release:assert (P/'project/motion/catalog/index.json').read_bytes()==buffers[INDEX]
    return delta
if __name__=='__main__':
    assert __debug__
    ap=argparse.ArgumentParser()
    flags=ap.add_mutually_exclusive_group()
    flags.add_argument('--write',action='store_true');flags.add_argument('--release',action='store_true')
    args=ap.parse_args()
    proof=verify(args.write,args.release)
    print(js(proof['changed_queries']),'verified',len(proof['checked']),'names')
    for f in (INDEX,DELTA,SIGN):print(f.name,digest(f))
