"""Re-read the authorized Windows receipt; no game or desktop launched."""
from __future__ import annotations
import json,re,sys
from diagnose import F, HERE, I, sha
from rolling_recheck import get
from check_rolling05 import PACKAGE, MASK, INPUTS, RESOURCE, RESOURCE_PIN, suite, labels, verify_inputs
from rolling05c import PARENT_PIN, DELTA, encode, fixed

QA='d4d3ebc530e9588653d5b8a73f7b6bafa6c649c1c7dc9e87b6b5768bf9581aca'
RUNNER='2e4ef8c6c59353eff192ed4310f9a1db0581d7157af72a588ef70477c631c6b9'
SEAT='38af6836a85d95f4fe63be8756d1265444a0aed0d1c646bbce2a08360a2829ae'

def verify(label):
    assert __debug__ and re.fullmatch('logic-e[0-9]+',label)
    verify_inputs()
    root=HERE/label
    a,g,v,hashes=get(label,MASK)
    old=json.loads((HERE/'logic-e04/launch.json').read_bytes())
    assert a['fixture']==old['fixture'] and a['audio']=='Dummy' and a['desktop']=='private'
    assert a['runner']==RUNNER==sha((F/'check_rolling05.py').read_bytes())
    assert a['seat']==SEAT
    assert v['total']==75 and not v['failed'] and v['returncode']==0 and v['ok'] and g['ok']
    assert len(g['checks'])==75 and all(x is True for x in g['checks'].values())
    assert a['expected']==labels(suite())
    assert a['inputs']['qa_logic.gd']==QA==sha(suite().encode('utf8'))
    assert a['inputs'][RESOURCE.name]==RESOURCE_PIN
    assert (root/'host'/RESOURCE.name).samefile(RESOURCE)
    assert (root/'host/Wingless.pck').samefile(PACKAGE)
    for key,val in old['inputs'].items():
        if key not in ('qa_logic.gd','Wingless.pck'):
            assert a['inputs'][key]==val
    details=g['release_detail']
    assert all(details[m][k] for m in ('cancel','return') for k in ('requested','worker_entered','borrower_gone_mid_task'))
    assert all(details['cancel'][key] for key in ('ids_gone_in_callback','queue_gone_in_callback','result_in_callback',
                    'window_gone_in_callback','permission_gone_in_callback'))
    hardware=details['hardware']
    assert hardware['pool_one_direct']
    reported=hardware['reported']
    assert hardware['workers']==(0 if reported<3 or hardware['configured'] in (0,1) else min(2,reported-2))
    return {'qa':QA,'inputs':INPUTS,'pck':MASK,'sidecar':RESOURCE_PIN,'parent':PARENT_PIN,'delta_parent':DELTA,
        'runner':RUNNER,'seat':SEAT,'label':label,'files':hashes,'actual_report':details,'test_count':v['total'],
        'limited_cpu':'policy on injected 1/2 and real catalog dispatch under a private process pool limit',
        'all_checks':g['checks']}

if __name__=='__main__':
    name,label=sys.argv[1:]
    assert re.fullmatch('rollingcheck[0-9]+',name)
    proof=verify(label)
    raw=encode(proof)
    with (HERE/(name+'.json')).open('xb') as out: out.write(raw)
    print(name,sha(raw),proof['test_count'],proof['actual_report']['hardware'])
