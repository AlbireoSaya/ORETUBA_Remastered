"""The same isolated 653 witness as blink05, bound to the selected package."""
import sys,json,re
from pathlib import Path
Q=Path(__file__).resolve().parent
sys.path.insert(0,str(Q))
from spec import W,T,D,read,sha,checked,P0
from baseline import publish
def prepare(label,version):
    assert re.fullmatch('quality[0-9]{2}[a-z]?',label) and label[7:9]==version
    release=T/'release'/('sweep'+version)
    meta=read(release/'delta.json')
    assert meta['base']==P0 and meta['pck']==sha(release/'Wingless.pck') and 'motion/events.gd' not in meta['overlay']
    case=read(D/'eyelids-20261222/qa/quality05.json','1bdacbcb93e23a44d249c4a5301c03df4fdd26938e66fcca661bb3ab28f5d212')
    assert list(case['tags'].values())==['NAR01A'] and case['pck']==P0
    case['pck']=meta['pck']
    pin=publish(W/'spec'/(label+'.json'),json.dumps(case,ensure_ascii=False,indent=1).encode('utf8'))
    print(label,pin)
if __name__=='__main__':prepare(*sys.argv[1:])
