"""Verify 24 pairs of eyelines and reproduce the earlier complete index without a second copy."""
from inventory import *
from lock_portraits import projection
from assemble import generate,inventory_paths,LEGACY,SELECTION,RUNTIME
OLD=HERE/'portrait-lock-r2.json'
LOCK=HERE/'portrait-lock-r3.json'
RIG=RUNTIME/'portraits/index.json'
DELTA=P/'portraits/eyelid_delta.json'
def serial(registry):
    return (json.dumps(registry,ensure_ascii=False,separators=(',',':'))+'\n').encode()
def rewind():
    assert digest(OLD)=='2370c529258f0f5f0d9a2fafaf3b8647ca66af546b11ead821c0bb0c76323afa'
    current=read(RIG)
    delta=read(DELTA)
    assert digest(RIG)==delta['candidate']==sha(serial(current))=='b1f8ac6def3bbf22bebe72c904e4edd64e4854be25d784630d3cd1407668e825'
    index={r['id']:r for r in current['portraits']}
    ids=[]
    for name,edit in sorted(delta['edits'].items()):
        key='portrait:'+name
        r=index[key]
        assert r['character_id']=='hiy' and set(edit)=={'before','after'} and edit['before']!=edit['after']
        assert len(edit['before'])==len(edit['after'])==len(r['facial']['eyes'])==2
        for eye,base,new in zip(r['facial']['eyes'],edit['before'],edit['after'],strict=True):
            assert base.keys()==new.keys()=={'upper','lower'}
            assert all(eye[k]==new[k] for k in ('upper','lower'))
            eye.update(base)
        ids.append(key)
    assert len(ids)==24
    assert sha(serial(current))==delta['base']==read(OLD)['inputs'][rel(RIG)]
    return ids,current
def build(write=False):
    changed,prior=rewind()
    old=read(OLD)
    pins=old['inputs'].copy()
    for p in (RIG,DELTA,OLD,HERE/'lock_portraits_r3.py'):
        pins[rel(p)]=digest(p)
    assert all(digest(ROOT/f)==h for f,h in pins.items())
    base={x['id']:x for path in inventory_paths()[:3] for x in lines(path)}
    def parts(data):return generate(data['portraits'],{},[],base,set(),{})
    old_parts=parts(prior)
    new_parts=parts(read(RIG))
    assert old_parts[0]==new_parts[0] and old_parts[1]==new_parts[1]
    assert projection(*old_parts)==old['projection']
    fresh=projection(*new_parts)
    assert {k:v for k,v in fresh.items()if k!='aliases_sha256'}=={k:v for k,v in old['projection'].items()if k!='aliases_sha256'}
    assert {n['id']for o,n in zip(old_parts[2],new_parts[2],strict=True)if o!=n}==set(changed)
    data=dict(schema='wings-portrait-projection/3',previous=rel(OLD),inputs=pins,projection=fresh,
              changed=changed,verified_rewind=read(DELTA)['base'],changed_fields=['facial.eyes[*].upper','facial.eyes[*].lower'])
    if write:
        assert not LOCK.exists() or read(LOCK)==data
        save(LOCK,(js(data)+'\n').encode())
    else:assert read(LOCK)==data
    print('portrait r3',len(changed),'registrations, identical display and pack',digest(LOCK))
    return fresh
if __name__=='__main__':
    assert __debug__
    build('--write' in sys.argv)
