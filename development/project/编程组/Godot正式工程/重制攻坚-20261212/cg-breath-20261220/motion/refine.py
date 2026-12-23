"""One isolated placement correction for the full-width OTA request."""
from pathlib import Path
import math,sys,hashlib,json,runpy
here=Path(__file__).resolve().parent
fingerprint='825afbcd5d38d2bc5dab05a6c8858b4ec84ce77241c60908b7b2c017381aa7ca'
assert hashlib.sha256((here/'r01.json').read_bytes()).hexdigest()==fingerprint
# validate r01 before composing the two-file increment
request_write='--emit' in sys.argv
assert '--write' not in sys.argv
globals().update(runpy.run_path(str(here/'verify.py')))
version=here/'r02'
id_ota='cg:e_ai_02'
assert [k for k,e in links['story'].items() if e['id']==id_ota]==['67451']
assert not any(e['id']==id_ota for e in links['gallery'].values())
entry=links['story']['67451']
assert entry['rect']==[0,0,800,600] and entry['request']['source']=='OTA' and entry['mode']=='motion'
assert all(e['sha']==entry['sha'] and e['rect']==[100,0,600,600] for e in links['story'].values() if e['id']=='cg:cg_ai_02')
d=idx[id_ota]['sha256']
old=[[550,390,15],[0,0,0]]
new=[[568,380,15],[0,0,0]]
assert poses[id_ota]==old
before=surface
surface=swap(surface,compact(d)+':'+compact(old),compact(d)+':'+compact(new))
after=json.loads(surface.split('const REST := ')[1].splitlines()[0])
poses[id_ota]=new
assert {idx[k]['sha256']:a for k,a in poses.items()}==after
assert surface.split('var _cores:')[1]==before.split('var _cores:')[1]
assert surface.split('const REST :=')[0]==before.split('const REST :=')[0]
contract=swap(contract,sha(before.encode()),sha(surface.encode()))
disc=new[0];x,y,r=disc
people=idx[id_ota]['people']
coat=max(distance(disc,z,True) for z in people[0]['coat'])
blocked=min(distance(disc,z,False) for a in people for part in ['head','lock','arm','pin'] for z in a[part])
assert min(coat,blocked)>r+9 and not any(a['cuts']for a in people)
assert min(math.hypot(u['origin'][0]-x,u['origin'][1]-y)-1.45*u['factor']*max(abs(u['lo']),abs(u['hi'])) for a in people for u in a['eyes'])>r+9
active={(i,j) for i in range(0,801,5) for j in range(0,601,5) if (i-x)**2+(j-y)**2<r*r}
region={(i+u,j+v)for i,j in active for u,v in [(0,0),(5,0),(0,5),(5,5),(-5,0),(0,-5),(-5,-5)]}
assert len(active)==26 and len(region)==48
assert all(550<=i<=585 and 365<=j<=395 and math.hypot(i-x,j-y)<r+8 for i,j in region)
replacements={'motion/events/surface.gd':surface.encode(),'motion/events/contract.gd':contract.encode()}
def emit(path,data):
    if request_write and not path.exists():
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('xb') as f:f.write(data)
    assert path.read_bytes()==data
for n,b in replacements.items():
    emit(version/'project'/n,b)
    hashes[n]=sha(b)
audit=dict(source=sha(pack),previous=fingerprint,hashes=hashes,override=sorted(replacements),request=entry['request'],sha=entry['sha'],old=old,new=new,active=len(active),vertices=len(region),bounds=[550,365,585,395],coat_clearance=coat-r-9,protected_clearance=blocked-r-9,story=report['story'],gallery=report['gallery'],builder=sha((here/'refine.py').read_bytes()),coverage=sha((here/'coverage-r01.json').read_bytes()))
result=json.dumps(audit,ensure_ascii=False,sort_keys=True,indent=2).encode('utf8')
emit(version/'r02.json',result)
print('r02',sha(result),compact(audit))
