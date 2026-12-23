"""Sample additional real clock phases inside one eyelid transition. Distinct from the standard grid."""
import sys,json,re,hashlib
from pathlib import Path
Q=Path(__file__).resolve().parent
sys.path.insert(0,str(Q))
from win_e import checked,need
def close_time(v):
    if v in (0,.17,.32,.5,1):return {0:0,.17:.0330160679,.32:.0475715653,.5:.063,1:.15}[v]
    lo,hi=0.,1.
    for _ in range(50):
        t=(lo+hi)/2
        if t*t*(3-2*t)<v:lo=t
        else:hi=t
    return round(.126*(lo+hi)/2,10)
def dense(body,spec):
    need(1<=len(spec['cards'])<=7 and {r[0] for r in spec['cards'].values()}<={'KOB04B','KOB02','KOB02A','KOB04','KOB13','KOB13A'},'authorized KOB diagnostics only')
    names=['open','p14','p17','p20','p23','p26','p29','p32','p35','half','closed','r17','return']
    values=[0,.14,.17,.20,.23,.26,.29,.32,.35,.50,1,.17,0]
    times=[close_time(x) for x in values[:-2]]+[.3576363163,.46]
    targets={'var slot:int=':json.dumps(names[:-1])+'.find(where)','details.phases_expected=':json.dumps(list(zip(names,values))),
             'for step:Array in ':json.dumps(list(zip(names,times)))+':'}
    for start,rest in targets.items():
        assert body.count(start)==1
        pos=body.index(start)+len(start)
        body=body[:pos]+rest+body[body.index('\n',pos):]
    assert body.count('.sha[9')==2
    return body.replace('.sha[9','.sha[10')
if __name__=='__main__':
    code=checked(Q/'observe.py','a204ee48aa436527033da2778d37f4e88347bfe5c7612ee5b221d04d2e1a2e8c').read_text('utf8')
    token='    # A group may start'
    assert code.count(token)==1
    code=code.replace(token,"    need(a.kind=='gallery','gallery only')\n    body=dense(body,spec)\n"+token)
    exec(compile(code,str(Q/'observe.py'),'exec'),globals())
