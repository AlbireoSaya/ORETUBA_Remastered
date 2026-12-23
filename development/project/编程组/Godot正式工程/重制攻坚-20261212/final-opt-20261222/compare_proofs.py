"""Compare exact inventories and non-timing qualification output, including script drift."""
from paths import *
from qualify import trace
from take_evidence import load
import re
def result(tag,mode):
    assert re.fullmatch('[a-z0-9_-]+',tag)
    q=QA/'runs'/tag
    x=load(q/'result.json')
    y=load(q/'qualified.json')
    assert x['ok'] and x['mode']==mode and not x['errors'] and not y['errors']
    assert set(x['keys'])==y.keys()
    return y,x['delta']
def check(tag,inv,write):
    pk,h,src=pck()
    full=pk.parse((GAME/PCK).read_bytes())
    a,pack_a=result('qref01','regular')
    b,pack_b=result(tag,'qualify')
    raw=(QA/'runtime.delta.pck').read_bytes()
    assert sha(raw)==pack_b and 'fast/qa_access.gd' not in full
    delta=pk.parse(raw)
    assert set(delta)==load(QA/'assembly.json')['inputs'].keys()
    assert all(full[k]==v for k,v in delta.items())
    old=a['index'].pop('validators')
    new=b['index'].pop('validators')
    assert set(old)==set(new) and len(old)==12
    changed=[]
    for k,v in old.items():
        file='formal/'+k
        assert v==sha(src[file]) and new[k]==sha(full[file]),k
        if v!=new[k]:changed.append(k)
    timings={k:[a.pop(k),b.pop(k)] for k in ('owner_ms','visual_ms','cue_ms')}
    assert a==b and b['stage_identity'] and b['optional_identity'] and b['stage_inputs']==199 and b['optional_inputs']==19
    old_i,p0=result('qinv01','inventory')
    new_i,p1=result(inv,'inventory')
    assert pack_a==p0 and sha(pk.encode(h,delta|trace(full)))==p1
    report={'pack':digest(GAME/PCK),'source':PIN,'old':pack_a,'current':pack_b,
            'inventory':p1,'validators':len(old),'changed':changed,'comparable':list(b),
            'stage_inputs':b['stage_inputs'],'optional_inputs':b['optional_inputs'],'ms':timings}
    for name,n in [('stage_paths',199),('optional_paths',76)]:
        assert len(old_i[name])==n
        prior=old_i[name];now=new_i[name]
        def logical(files):
            keys=set()
            for target in files:
                if target.startswith('res://fast/'):continue
                if Path(target)==GAME/'WinglessStory.wdb':continue
                if target.endswith('.wfc'):
                    assert Path(target).is_file()
                    target=target[:-4]
                assert Path(target).is_relative_to(GAME),target
                keys.add(target)
            return keys
        x,y=map(logical,(prior,now))
        print(name,len(x),len(y),len(x-y),len(y-x),list(x-y)[:2],list(y-x)[:2])
        assert x==y
        report[name]={'logical':len(x),'before':len(prior),'after':len(now),'reads':[sum(prior.values()),sum(now.values())]}
    assert re.fullmatch('[a-z0-9_-]+',write)
    save_json(QA/'audit'/write/'qualification.json',report)
    print('Passed',len(b),'exact fields,',len(changed),'validator identities refreshed.')
if __name__=='__main__':check(*sys.argv[1:])
