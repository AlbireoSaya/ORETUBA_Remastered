"""Exercise the prior-batch locator on deliberately non-game QA inputs.
No fabricated item may pass full verification, let alone start a recording.
"""
from common_jobs import previous_results,receipt
from paths import *
import re

def run(tag):
    assert re.fullmatch('[a-z0-9_-]+',tag)
    root=QA/'discovery'/tag
    assert not root.exists()
    ident={'fixture':'not executable'}
    keys={'x','y','z'}
    x=root/'start/001'
    y=root/'middle/002'
    z=root/'end/003'
    def fake(out):
        save_json(out/'master.json',{'sha256':sha(out.name.encode()),'frames':60})
        save_json(out/'receipt.json',{'fixture':True})
    def plan(batch,mapping,inherited=None,edition=ident):
        save_json(root/batch/'plan.json',dict(package=edition,folders=mapping,reused=inherited or {}))
    def ref(out):
        return {'status':'recorded','reused':str(out),'master':sha(out.name.encode()),'frames':60}
    plan('start',{'x':'001','unused':'002'})
    plan('middle',{'x':'001','y':'002'},{'x':ref(x)})
    plan('end',{'x':'001','y':'002','z':'003'},{'x':ref(x),'y':ref(y)})
    for out in [x,x.parent/'002',y,z]:fake(out)
    def pull(*names,only=keys):return previous_results(names,only,ident,root)
    assert pull('end')==pull('start','middle','end')=={'x':x,'y':y,'z':z}
    assert pull('end',only={'y'})=={'y':y}
    assert pull('middle',only={'x','unused'})=={'x':x}
    assert pull('start','start')=={'x':x}
    assert pull('middle')=={'x':x,'y':y}
    bad=0
    def deny(action):
        nonlocal bad
        try:action()
        except (AssertionError,ValueError,FileNotFoundError,KeyError):
            bad+=1
        else:raise AssertionError('unsafe handoff')
    deny(lambda:receipt(x,ident,{},True))
    plan('dup',{'x':'001'})
    fake(root/'dup/001')
    deny(lambda:pull('dup','middle'))
    plan('old',{'x':'001'},edition={'fixture':'changed'})
    deny(lambda:pull('old'))
    for n,link in enumerate([ref(root/'middle/001'),ref(root/'attack1/001'),ref(y),ref(root/'start/foo'),
                     ref(root/'start/../start/001'),ref(root.parent/'start/001'),ref(root/'old/001'),
                     dict(ref(x),frames=61),dict(ref(x),master='0'*64),dict(ref(x),status='stopped'),
                     {'status':'recorded'},'bad']):
        name=f'attack{n}'
        plan(name,{'x':'001'},{'x':link})
        deny(lambda:pull(name))
    for t in ['..','start/../middle','y/001',str(x),'NUL']:deny(lambda:pull(t))
    save_json(y/'failure.json',{'fixture':True})
    assert pull('middle')=={'x':x}
    deny(lambda:pull('end'))
    assert bad==21
    save_json(root/'verified.json',dict(test='discovery only',invalid=bad,valid=6))
    print('Prior batch discovery: 6 cases OK and',bad,'invalid inputs rejected')
if __name__=='__main__':run(sys.argv[1])
