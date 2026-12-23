from pathlib import Path
import gzip, json, hashlib, re, sys, collections, itertools, os
from collections import Counter, defaultdict
FI = Path(__file__).resolve().parent
F = FI.parent
W = F.parents[3]
root = W.parents[1]
assert (root/'AGENTS.md').is_file() and root.drive.upper() == 'X:'
I = root / '临时/Wingless-FullMotion-20261219/formal'
II = I/'identity'
II.mkdir(exist_ok=True)
for key in ('TMP','TEMP','TMPDIR'):
    os.environ[key] = str(II)
os.environ['OPENBLAS_NUM_THREADS'] = '1'
B = I/'base/project'
S = W/'UI组/Godot界面开发实例/冬日回眸-明日香动态标题-r01'
P = S/'全量制作'
C = P/'catalog'
U = P/'speech'
G = root/'成品/我们没有翅膀 重制版'
D = G/'formal_data'
L = D/'image-library'
def load(p):
    return json.loads(p.read_bytes())
def lines(p):
    with (gzip.open(p,'rt',encoding='utf-8-sig') if p.name.endswith('.gz') else p.open('r',encoding='utf-8-sig')) as f:
        for s in f:
            if s.strip():
                yield json.loads(s)
def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()
def small(o):return json.dumps(o, ensure_ascii=False, separators=(',',':'), sort_keys=True, allow_nan=False)
def write(p, o):
    assert FI in p.resolve().parents or II in p.resolve().parents
    p.parent.mkdir(exist_ok=True, parents=True)
    s = (o if isinstance(o,str) else small(o))+'\n'
    p.write_bytes(s.encode())
def take(r, *keys):return {k:r[k] for k in keys if k in r}
pc=load(L/'pc-native-portraits-r16.json')
catalog={r['id']:r for r in load(S/'project/motion/catalog/index.json')['portraits']}
reg={r['id']:r for r in load(S/'project/motion/portraits/index.json')['portraits']}
aliases={r['id']:r['main_id'] for r in lines(C/'aliases.jsonl') if r['id'].startswith('portrait:')}
art={k['id']:k for file in ['portraits','portraits.extra','portraits.prelude'] for k in lines(C/(file+'.jsonl'))}
formal={v['id']:v for v in lines(C/'formal-assets.jsonl')}
pict={k:r for k,r in formal.items() if r["kind"]=="portrait" and not r["reason"] and r['operation']}
refs=defaultdict(list)
for r in lines(C/'references.jsonl.gz'):
 if r['id'] in pict:refs[r['id']].append(r)

def read_data(name):
    return load(U/('project/motion/faces/'+name+'.json'))
lids, speech, joins = map(read_data, ('lids','speech','joins'))
def dependencies(roots):
    links={}
    files={}
    for i in sorted(roots):
        assert i in catalog and catalog[i]['eligible'] is True
        deps={}
        if i in lids:
            deps['lids']=lids[i][0]
        j=joins.get(i)
        if isinstance(j,dict) and 'cover' in j:
            cover=j['cover']
            assert cover[3] == deps['lids']
            deps['cover']=cover[0]
        m=speech.get(i,{})
        if m.get('donor') and m['kind']!='cavity':
            assert speech[m['donor']]['kind']=='cavity' and not speech[m['donor']].get('turn')
            deps['speech']=m['donor']
        links[i] = deps
        for support in deps.values():
            row=catalog[support]
            assert row['eligible'] is True and row['actor_id']==catalog[i]['actor_id']
            for part in row.get('parts',[row]):
                assert part['eligible'] is True and part['file']=='res://motion/assets/'+part['sha256']+'.blob'
                files[part['file']]=take(part,'id','sha256','bytes','size','file')
    return dict(roots=sorted(roots), support=sorted({v for d in links.values() for v in d.values()}), links=links, files=[files[k] for k in sorted(files)])
if __name__=='__main__':
    dep=dependencies(set(aliases[i] for r in pict.values() for i in r['raw_membership']))
    write(II/'upper.json',dep)
    print({k:len(v) for k,v in dep.items()})
