"""Freeze B1 r02, changing only the two signed members relative to preview01."""
from pathlib import Path
import hashlib, sys, json
HERE=Path(__file__).resolve().parent
if (HERE/'breath.py').resolve(strict=True)!=HERE/'breath.py' or hashlib.sha256((HERE/'breath.py').read_bytes()).hexdigest()!='ab7779118989bbb7fcd4c22b7d1333dc14199392c62681322dbb88a97d3d9911':
    raise SystemExit('base builder drift')
sys.path.insert(0,str(HERE))
import breath as m
from breath import require,pinned,digest,sha
ADAPTER=digest(HERE/'breath_r02.py')
SEAL='24327d44505517e2cc774be3be73ee4142ead0220d4318be182be54521737071'
FIRST=m.plan
def create(label,old):
    require(label!='preview01','reserved preview')
    spec,changes=FIRST(label,old)
    first=json.loads(pinned(m.OUT/'preview01.plan.json','3d71a01c4cc8de7e319c89e86ae15e0a51f268d7191ab3da106d5b08bf44665e'))
    require(first['overlay']==spec['overlay'],'r01 drift')
    root=m.B/'motion/r02'
    target=json.loads(pinned(root/'r02.json',SEAL))['hashes']
    folder=m.plain(root/'project',directory=True)
    edits={'motion/events/contract.gd','motion/events/surface.gd'}
    require(set(target)==m.FILES and {p.relative_to(folder).as_posix() for p in folder.rglob('*') if p.is_file()}==edits,'r02 scope')
    for k in edits:
        raw=pinned(folder/k,target[k])
        require(changes[k]!=raw and raw!=old[k],'unchanged r02 source')
        changes[k]=raw
        spec['overlay'][k]={'before':sha(old[k]),'sha256':sha(raw),'bytes':len(raw)}
    require({k:sha(v) for k,v in changes.items()}==target,'combined source mismatch')
    m.signatures(old|changes)
    return spec,changes
m.plan=create
m.BUILDER=ADAPTER
if __name__=='__main__':m.main()
