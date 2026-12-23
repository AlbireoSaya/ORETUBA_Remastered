"""Reuse the original transaction. Permit only index digest and verified atlas region changes."""
import sys, json, hashlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
source=HERE/'blink.py'
if source.resolve(strict=True)!=source or hashlib.sha256(source.read_bytes()).hexdigest()!='1717cb2a3bc283ebe6df799b58275f4eff76d4c48f83c213f7cc7409b9644461':
    raise SystemExit('builder drift')
import blink as v1
from blink import e,g,h,require,pinned,plain,sha,digest,canonical,OUT,PRE,PACK,BASELINE,BASE,PARENT,ROOT,GAME,E,archived
BUILDER=digest(HERE/'blink_v2.py')
def packed(obj):
    return (json.dumps(obj,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)+'\n').encode()
def inspect_panels(old,new):
    was=old[E+'iris.bin']
    now=new[E+'iris.bin']
    require(len(was)==len(now)==31489620,'atlas size or layout')
    changed={}; slices=set()
    for name in ('index.json','lids.json'):
        original=old[E+name]
        updated=new[E+name]
        a,b=json.loads(original),json.loads(updated)
        require(packed(a)==original and packed(b)==updated,'unexpected serialization')
        cards=a['items'] if name=='index.json' else a
        after=b['items'] if name=='index.json' else b
        require(after.keys()==cards.keys(),'card inventory')
        for key,card in cards.items():
            if 'iris_patch' not in card:continue
            x,y=card['iris_patch'],after[key]['iris_patch']
            pos=x['offset'];end=pos+x['bytes']
            require(0<=pos<end<=len(was) and x['region'][2]*x['region'][3]*4==x['bytes'],'invalid panel')
            slices.add((pos,end))
            prior,next_=was[pos:end],now[pos:end]
            require(sha(prior)==x['digest'] and sha(next_)==y['digest'],'panel digest '+key)
            if x['digest']!=y['digest']:
                fields=[i for i,(v,w) in enumerate(zip(prior,next_)) if v!=w]
                changed[key]=dict(slot=card['iris_slot'],old_digest=x['digest'],digest=y['digest'],offset=pos,
                    bytes=len(fields),pixels=len({i//4 for i in fields}))
                x['digest']=y['digest']
        require(packed(a)==updated,'unexpected card edit')
    cursor=0
    for start,end in sorted(slices):
        require(start==cursor,'unbound atlas data')
        cursor=end
    require(len(slices)==184 and cursor==len(now),'unbound atlas tail')
    return changed
previous_signatures=v1.signatures
previous_plan=v1.plan
def signatures(old,new):
    inspect_panels(old,new)
    contract=old[E+'contract.gd']
    for name in ('index.json','lids.json'):
        before=sha(old[E+name]).encode()
        require(contract.count(before)==1,'old registry hash')
        contract=contract.replace(before,sha(new[E+name]).encode())
    return previous_signatures(old|{E+'contract.gd':contract},new)
def plan(label,pin,old):
    require(label not in ('blink01','blink00'),'reserved first builder')
    spec,payload=previous_plan(label,pin,old)
    doc=json.loads(pinned(v1.B/'integration'/('r'+label[-2:])/'delta.json',spec['integration_delta']))
    panels=inspect_panels(old,old|payload)
    declared=doc.get('panels',{})
    require(panels.keys()==declared.keys(),'undeclared atlas edits')
    for key,data in panels.items():
        require(data['slot'] in doc['slots'] and key in doc['cards'] and
                all(declared[key][k]==v for k,v in data.items()),'panel manifest mismatch '+key)
    return spec|{'prior_builder':digest(source),'panels':panels},payload
v1.ALLOWED.update({E+'iris.bin',E+'index.json',E+'lids.json'})
v1.signatures=signatures
v1.plan=plan
v1.BUILDER=BUILDER
if __name__=='__main__':v1.main()

