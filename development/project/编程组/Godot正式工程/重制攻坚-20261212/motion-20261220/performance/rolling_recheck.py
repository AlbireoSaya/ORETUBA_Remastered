"""Verify both retained failures and the repaired ownership boundary.
Fixture and host identities must be unchanged except where explicitly listed.
"""
from __future__ import annotations
import json, re, sys
from diagnose import F, HERE, sha
from rolling_proof import PIN, PROBE, RUNNER, check_sources
from check_rolling03 import suite
import check_rolling04 as owned
from validator_chains import audit
from proof04 import method

SHA03='4ea282d4d3f6a9dc47b0e588a23e5dbd5f433f1569821e7b5b7d6c1bd84d91b2'
QA03='b91ef15f8caab72be65368735d1c0905e98759aca9e95a75d71eea5d6a759218'

def get(label,pin=PIN):
    assert re.fullmatch('logic-e[0-9]+',label)
    root=HERE/label
    docs={k:json.loads((root/(k+'.json')).read_bytes()) for k in ('launch','seat','logical','verdict')}
    a,s,g,v=[docs[k] for k in ('launch','seat','logical','verdict')]
    assert a['pack']==pin==sha((root/'host/Wingless.pck').read_bytes())
    assert not s['faults'] and not v['errors'] and set(a['expected'])==set(g['checks'])
    assert s['terminal']['pid']==g['pid'] and s['terminal']['returncode']==v['returncode']
    assert s['terminal']['cleanup_ok'] and not s['terminal']['timed_out']
    assert a['inputs']['qa_logic.gd']==sha((root/'host/qa_logic.gd').read_bytes())
    assert v['failed']==[k for k in a['expected'] if not g['checks'][k]]
    assert len(a['expected'])==v['total']
    paths=['launch.json','seat.json','logical.json','verdict.json','game.log']
    return a,g,v,{n:sha((root/n).read_bytes()) for n in paths}

def previous():
    witness=check_sources()
    a,logic,failure,one=get('logic-e02')
    b,current,verdict,two=get('logic-e03')
    assert a['inputs']['qa_logic.gd']==PROBE and a['runner']==RUNNER
    assert failure['failed']==['early_release'] and failure['returncode']==4 and failure['total']==65
    assert b['runner']==sha((F/'check_rolling03.py').read_bytes())==SHA03
    assert b['inputs']['qa_logic.gd']==sha(suite().encode('utf8'))==QA03
    assert a['fixture']==b['fixture']
    assert {k:x for k,x in a['inputs'].items() if k!='qa_logic.gd'}=={k:x for k,x in b['inputs'].items() if k!='qa_logic.gd'}
    assert set(current['checks'])==set(logic['checks'])|{'queue_cleared'}
    details=current['release_detail']
    assert not verdict['ok'] and not current['ok'] and verdict['returncode']==4
    assert set(verdict['failed'])=={'queue_cleared','early_release'}
    assert details['active'] and details['before_refs']==1
    assert details['same_frame_dead'] and details['after_frame_dead']
    assert not details['same_frame_joined'] and not details['after_frame_joined']
    return {'experiment':PIN,'validators':witness['validators'],'old':failure,'old_receipts':one,
            'new':verdict,'new_receipts':two,'detail':details,'qa':QA03,'runner':SHA03}


def verify_owner():
    source=HERE/'experiment05'
    trial=HERE/'experiment05b'
    data=trial/'diagnostic'
    delta=json.loads((data/'delta.json').read_bytes())
    before=json.loads((source/'diagnostic/delta.json').read_bytes())
    assert delta['pck']==owned.MASK==sha((data/'Wingless.pck').read_bytes()) and delta['diagnostic'] and not delta['publishable']
    assert delta['base']==before['base'] and set(delta['overlay'])==set(before['overlay'])
    for key,pin in delta['overlay'].items():
        assert sha((trial/'project'/key).read_bytes())==pin
    chains=audit({'experiment05b':delta['overlay']})
    assert chains==json.loads((trial/'witnesses.json').read_bytes())
    assert all(v['experiments']['experiment05b']['match'] for v in chains.values())
    stage='formal/presentation.gd'
    assert delta['overlay'][stage]==before['overlay'][stage]
    for rel,names in [('formal/unified_picture_store.gd',['preflight_workers','_preflight_worker_limit','preflight_job','preflight_ot_selection','_single','_verified','texture_for','_locate_object','_image','_existing']),
                      ('formal/presentation_catalog.gd',['_batch_order','preflight_ot_picture'])]:
        a=(source/'project'/rel).read_text('utf8')
        b=(trial/'project'/rel).read_text('utf8')
        for n in names:
            assert method(a,n)==method(b,n),n
    store=(trial/'project/formal/unified_picture_store.gd').read_text('utf8')
    assert 'NOTIFICATION_PREDELETE' not in store
    assert store.count('WorkerThreadPool.add_task(')==1
    assert store.index('if not _leased():')<store.index('WorkerThreadPool.add_task(')
    assert 'var pin: RasterOwner = self' in store and 'pin.cancel()' in store
    assert 'return _open and _windows.has(window)' in store
    assert 'if not _leased() or workers < 1' in store
    assert 'owner.cancel()' in b and 'owner.issue()' in b
    match=sha(owned.suite().encode('utf8'))
    assert match=='cbe86a5139f85c7b2ed948f29edccbe109507515b5ccdf1eb6a5767fccdd1194'
    assert sha((F/'check_rolling04.py').read_bytes())=='fda10a5ac9d136dd245505cd2f7ebd60c06e8bbff0cdf30b1b446d4cacdf85c8'
    return {'pck':owned.MASK,'overlay':delta['overlay'],'runner':sha((F/'check_rolling04.py').read_bytes()),
            'qa':match,'chain_sizes':{k:v['chain_size'] for k,v in chains.items()}}


def compare(label):
    result={'old_receipts':previous(),'candidate':verify_owner()}
    if label is None:
        return result
    old,checks,*_=get('logic-e03')
    a,g,v,hashes=get(label,owned.MASK)
    assert v['total']==72 and not v['failed'] and v['returncode']==0 and v['ok'] and g['ok']
    assert a['fixture']==old['fixture'] and set(checks['checks'])<=set(g['checks'])
    assert a['inputs']['qa_logic.gd']==result['candidate']['qa'] and a['runner']==result['candidate']['runner']
    for key,val in old['inputs'].items():
        if key not in ('qa_logic.gd','Wingless.pck'):
            assert a['inputs'][key]==val
    details=g['release_detail']
    assert all(details[mem][k] for mem in ('cancel','return') for k in ('requested','worker_entered','borrower_gone_mid_task'))
    assert all(details['cancel'][key] for key in ('ids_gone_in_callback','queue_gone_in_callback','result_in_callback',
                    'window_gone_in_callback','permission_gone_in_callback'))
    result['engine']={'label':label,'verdict':v,'detail':details,'files':hashes}
    return result

if __name__=='__main__':
    name,*tags=sys.argv[1:]
    assert __debug__ and re.fullmatch('early[0-9]+',name)
    assert len(tags)<=1
    result=compare(tags[0] if tags else None)
    raw=(json.dumps(result,ensure_ascii=False,indent=2)+'\n').encode('utf8')
    with (HERE/(name+'.json')).open('xb') as out:out.write(raw)
    print(sha(raw),result['candidate']['chain_sizes'],result.get('engine',{}).get('verdict'))
