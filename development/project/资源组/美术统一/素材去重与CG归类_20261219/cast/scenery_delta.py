"""Compare the published CG milestone to the final location-only update without copying the index."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT=next(p for p in Path(__file__).resolve().parents if (p/'Galgame.md').is_file())
C=Path(__file__).resolve().parent.relative_to(ROOT)
T=Path('临时/Wingless-Assets-20261219/cast')
BASE='a76e9f5b666b7f342c9e43a7b1256213a21bec5de9ff686fb9017c019d7b896d'
BASE_LINES='875893454d39d8f77db38b49fc5efa54fe66f3cf2836baca30f82c4807b1f0b7'
STABLE='e7b519228e5e00b57d50c59d0145b7e336015863f9ad12ca26858167b3f42b9f'
REPORT=C/'background-changes.json'
ALLOWED={'evidence','observed_key','person_count','count_source','unidentified_count',
         'basis','reason','observation_type','person_count_is_lower_bound'}

def require(ok,*why):
    if not ok:raise ValueError(why)

def sha(b):
    return hashlib.sha256(b).hexdigest()

def chain(lines):
    return sha(''.join(item+'\n' for item in lines).encode('utf-8'))

def read(folder):
    raw=(folder/'cast.jsonl').read_bytes()
    receipt=json.loads((folder/'verification.json').read_bytes())
    require(receipt['cast_sha256']==sha(raw) and receipt['result']=='pass','missing receipt',folder)
    lines=raw.splitlines(keepends=True)
    data=[json.loads(line) for line in lines]
    require(len(data)==3542 and len(set(x['key'] for x in data))==3542,'key count')
    digests=[sha(line) for line in lines]
    fixed=[]
    for row in data:
        clean={k:v for k,v in row.items() if row['kind']!='background' or k not in ALLOWED}
        fixed.append(sha(json.dumps(clean,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()))
    return sha(raw),data,digests,chain(fixed),receipt['visual_rows']

def compare():
    before,old,hashes,fixed,n=read(C)
    after,new,latest,new_fixed,m=read(T)
    require(before==BASE and n==931,'no longer at the initial milestone')
    require(chain(hashes)==BASE_LINES and fixed==new_fixed==STABLE and m>=n,'change outside location evidence')
    changes=[]
    for i,(first,last) in enumerate(zip(old,new)):
        if hashes[i]==latest[i]:continue
        fields=sorted(k for k in first.keys()|last.keys() if first.get(k)!=last.get(k))
        require(first['key']==last['key'] and last['kind']=='background' and fields
                and set(fields)<=ALLOWED,'non-location difference',i+1)
        changes.append(dict(line=i+1,key=last['key'],before=hashes[i],after=latest[i],fields=fields))
    return dict(task='WINGS-ART-01/cast',from_sha256=before,to_sha256=after,old_visual=n,new_visual=m,
                old_line_digests=chain(hashes),new_line_digests=chain(latest),unchanged_fields_sha256=fixed,
                changed_backgrounds=len(changes),evidence_only=sum(c['fields']==['evidence'] for c in changes),
                changed_non_backgrounds=0,changes=changes)

def check():
    receipt=json.loads(REPORT.read_bytes())
    current,rows,digests,fixed,m=read(C)
    require(receipt['from_sha256']==BASE and receipt['to_sha256']==current and receipt['new_visual']==m
            and receipt['unchanged_fields_sha256']==fixed==STABLE and receipt['new_line_digests']==chain(digests),
            'final table differs from location receipt')
    old=list(digests)
    require(len(receipt['changes'])==receipt['changed_backgrounds'] and receipt['changed_non_backgrounds']==0,
            'invalid delta metric')
    seen=set()
    for change in receipt['changes']:
        idx=change['line']-1
        require(0<=idx<len(rows) and idx not in seen and rows[idx]['key']==change['key'] and
                rows[idx]['kind']=='background' and change['after']==digests[idx] and
                change['after']!=change['before'] and set(change['fields'])<=ALLOWED,'bad delta',idx+1)
        seen.add(idx)
        old[idx]=change['before']
    require(chain(old)==receipt['old_line_digests']==BASE_LINES,'initial line sequence mismatch')
    return receipt

if __name__=='__main__':
    require(Path.cwd().resolve()==ROOT,'run from project root')
    parser=argparse.ArgumentParser()
    options=parser.add_mutually_exclusive_group(required=True)
    for mode in ('draft','record','check'):options.add_argument('--'+mode,action='store_true')
    args=parser.parse_args()
    result=check() if args.check else compare()
    if args.record:
        require(not (C/'freeze.sha256').exists(),'frozen output')
        with REPORT.open('xb') as fp:
            fp.write((json.dumps(result,ensure_ascii=False,separators=(',',':'))+'\n').encode('utf-8'))
    print(json.dumps({k:v for k,v in result.items() if k!='changes'},ensure_ascii=False,indent=2))
