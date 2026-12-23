"""Keep event metadata fixed while independent location checks finish.

Rows are digested as the exact UTF-8 output bytes including LF. The key stream
is key + LF in links order. No screen, audio or script contents are loaded.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

ROOT=next(p for p in Path(__file__).resolve().parents if (p/'Galgame.md').is_file())
C=Path(__file__).resolve().parent.relative_to(ROOT)
Q=C.parent
T=Path('临时/Wingless-Assets-20261219/cast')
LOCK=C/'cg-lock.json'

def require(ok,*why):
    if not ok:raise ValueError(why)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def read(data):
    for i,line in enumerate(data.splitlines(keepends=True),1):
        if line.strip():yield i,line,json.loads(line)

def selected(data,keys):
    chosen=[(i,line,x['key']) for i,line,x in read(data) if x['key'] in keys]
    key_list=[t[2] for t in chosen]
    require(len(key_list)==len(set(key_list)),'duplicate source row')
    return dict(count=len(chosen),records=sha(b''.join(r for _,r,_ in chosen)),
                locations=sha(''.join(str(i)+' '+key+'\n' for i,_,key in chosen).encode()))

def payload(cast):
    keys=[]
    rows=[]
    digests=[]
    counts=Counter()
    for i,line,x in read(cast):
        if x['kind']!='cg':continue
        require(line.endswith(b'\n') and not line.endswith(b'\r\n'),'unexpected line endings',i)
        keys.append(x['key'])
        counts[x['key'][0]]+=1
        rows.append(line)
        digests.append([i,sha(line)])
    keyset=set(keys)
    require(len(keys)==len(keyset)==2039 and counts=={'g':655,'h':681,'a':703},'CG scope',counts)
    refs={}
    for name in ('links/links.jsonl','kinds/kinds.jsonl','visual/visual.jsonl','personal_evidence/delta.jsonl'):
        data=(Q/name).read_bytes()
        refs[name]=selected(data,keyset)
        if not name.startswith('visual/'):
            require(refs[name]['count']==(35 if name.startswith('personal_evidence/') else len(keys)),'upstream scope',name)
    all_kind=[x['key'] for _,_,x in read((Q/'kinds/kinds.jsonl').read_bytes()) if x['kind']=='cg']
    all_link=[x['key'] for _,_,x in read((Q/'links/links.jsonl').read_bytes()) if x['key'] in keyset]
    require(set(all_kind)==keyset and len(all_kind)==len(keys) and all_link==keys,'source order')
    return dict(task='WINGS-ART-01/cast',version='cg-r01',count=len(keys),scope=dict(counts),
                format='sha256(UTF-8 line including LF), 1-based cast.jsonl line',
                keys_sha256=sha(''.join(k+'\n' for k in keys).encode()),
                records_sha256=sha(b''.join(rows)),source_rows=refs,lines=digests)

def ensure(cast):
    expected=json.loads(LOCK.read_bytes())
    observed=payload(cast)
    require(observed==expected,'sealed CG row changed',observed['records_sha256'])
    return observed

if __name__=='__main__':
    require(Path.cwd().resolve()==ROOT,'run in project root')
    parser=argparse.ArgumentParser()
    actions=parser.add_mutually_exclusive_group(required=True)
    for mode in ('record','check','draft'):actions.add_argument('--'+mode,action='store_true')
    args=parser.parse_args()
    folder=T if args.draft else C
    cast=(folder/'cast.jsonl').read_bytes()
    receipt=json.loads((folder/'verification.json').read_bytes())
    require(receipt['cast_sha256']==sha(cast) and receipt['result']=='pass' and
            receipt['supplemental_key_count']==35,'not the validated output')
    if args.record and not LOCK.exists():
        require(not (C/'freeze.sha256').exists(),'package is frozen')
        raw=(json.dumps(payload(cast),ensure_ascii=False,separators=(',',':'))+'\n').encode('utf-8')
        with LOCK.open('xb') as fp:fp.write(raw)
    view=payload(cast) if args.draft and not LOCK.exists() else ensure(cast)
    print(json.dumps({k:v for k,v in view.items() if k!='lines'},ensure_ascii=False,indent=2))
