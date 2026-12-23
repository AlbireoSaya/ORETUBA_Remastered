"""Recheck isolated run artifacts and original tool/policy bindings. Does not launch a game."""
import hashlib,json,sys,os
from pathlib import Path
assert __debug__ and sys.flags.isolated and sys.dont_write_bytecode
Q=Path(__file__).resolve().parent
R=next(q for q in Q.parents if q.name=='Galgame')
U=R/'临时/Wingless-Jump211-20261220'
W=U/'qa'
def exact(p):
    assert p.resolve(strict=True)==p and p.is_file() and (p.is_relative_to(Q) or p.is_relative_to(U))
    return p
def sha(p):return hashlib.sha256(exact(p).read_bytes()).hexdigest()
def check(k):
    target=W/k
    run=json.loads(exact(target/'run.json').read_bytes())
    summary=json.loads(exact(target/'complete.json').read_bytes())
    assert summary['exit']==0 and summary['run']==sha(target/'run.json')
    assert run['probe']==sha(target/'probe.gd') and run['label']==k
    assert run['policy']=='550d61a1c743da42509667893687a393e270c3f4b994c6d8942c223d32ca6bcf'
    assert run['guard']=='38af6836a85d95f4fe63be8756d1265444a0aed0d1c646bbce2a08360a2829ae'
    assert run['side']=='be9773230dd7cf4c7793a2a893de18d3e3d90daccc5f090e9bb1c73673c24e57'
    root=target/run['case']
    assert set(summary['receipt'])=={'result.json','seed.json','game.log','seat.json'}
    assert all(sha(root/n)==h for n,h in summary['receipt'].items())
    data=json.loads(exact(root/'result.json').read_bytes())
    assert data['ok'] and not data['errors'] and data['checks'] and all(data['checks'].values()) and data['pin']==run['pack']
    assert not list(root.glob("*.png"))
    return run,data,sha(target/'complete.json')
stock='0f5996d164ab80943573959dece47dbe8762ad03c327dfc7ee7d73c300ec09eb'
live='ab4caa62f2e08166f6b57152d7abea72d6a90f2615fbc41f129547adf6c2b8a9'
def bundle(tag):
    dr=U/'release'/tag
    obj=json.loads(exact(dr/'delta.json').read_bytes())
    assert obj['pck']==sha(dr/'Wingless.pck') and obj['base']==stock and obj['label']==tag
    return obj
ref=bundle('jump02')
assert ref['pck']==live and len(ref['overlay'])==7
def collect(sources):
    all_runs={}
    for tag,names in sources.items():
        selected=bundle(tag) if tag!='stage01' else None
        shared=[key for key,value in ref['overlay'].items() if selected and selected['overlay'].get(key)==value]
        for name in names.split(' '):
            assert name and name not in all_runs
            run,data,seal=check(name)
            assert run['pack']==(stock if selected is None else selected['pck'])
            if selected:assert run['delta']==sha(U/'release'/tag/'delta.json')
            all_runs[name]={'ticket':run['ticket'],'case':run['case'],'sha256':seal,'pin':run['pack'],'version':tag,'shared':sorted(shared),'checks':len(data['checks'])}
    return all_runs
def confirm(artifacts):
    def result(name):
        return json.loads(exact(W/name/artifacts[name]['case']/'result.json').read_bytes())
    for name in ('origin02','oldfast01'):
        r=result(name)['records']['settled']
        assert r['solid']==0 and not r['whole_live'] and not r['player_age'] and not r['session_age'] and r['fade']==0
    for name in ('origin01','direct02','final01','final02','jump02'):
        r=result(name)['records']['settled']
        assert r['whole_live'] and r['bg_file']=='9c6fefa2a378' and r['bg_tex'] and r['host'] and not r['player_age'] and not r['session_age']
    old=result('oldfast02')
    assert old['snap']['valid'] and old['snap']['fade']>0 and abs(old['initial_bookmark']['immediate']['fade']-old['snap']['fade'])<1e-4
    assert len(old['reject'])==6 and all(old['reject'].values())
    for tag,file in zip(['initial_bookmark','saved_104','saved_161','saved_296','saved_374'],['9c6fefa2a378','b27753ff7334','3f16c5b5689f','e30275d51021','9bfe056ef1cf']):
        r=old['records'][tag+'_restored']
        assert r['bg_file']==file and r['fade']==0
    story=result('jump02')
    assert story['records']['last']['solid']==0 and story['records']['later']['bg_file']=='ae30ec30a69c'
    assert story['records']['later']['rule_hits']>0
    assert not any(r['reply']['status'].endswith('_fallback') for r in story['receipts'] if r['scene']=='OT:s01_14k.sob')
    assert [r['flag'] for r in story['writes'] if r.get('signal')=='changed']==[35,36,37,38]
    user=result('personal03')
    assert user['disk']['old']==[0]*4 and user['disk']['loaded']==user['disk']['saved']==[1]*4
    assert [(v['pass'],v['key']) for v in user['awards'] if v['type']=='first']==[(1,i) for i in range(35,39)]
    for name in ('age02','personal03'):
        r=result(name)['records']
        assert not r['direct']['confirmed'] and r['direct']['chapter_locked'] and r['edge']['kind']=='age_intermission' and r['resumed']['loc']==['OT','s01_14l.sob','line-8']
    ending=result('film03')
    assert ending['summary']['state']=='ended' and ending['summary']['control_frames']==0 and ending['summary']['texture_submissions']>2000
    assert result('film02')['summary']['cancel_input']=='player_skip'
    assert result('gallery01')['records']['retry_exit']['cancel_input']=='player_skip'
    assert result('naru01')['records']['settled']['bg_file']=='9d1ed2ed5e1d'
    assert any(x['key']=='d93c1eaab1af' for x in result('naru01')['requests'])
if __name__=='__main__':
    rows=collect({'stage01':'origin01 origin02 oldbook01 oldfast01 direct02 age02 common01',
        'preview02':'film02 film03','preview03':'jump02','preview04':'gallery01',
        'preview05':'oldbook04 personal02','jump02':'oldfast02 final01 final02 personal03 naru01'})
    confirm(rows)
    value={'source':stock,'release':live,'tool':sha(Path(__file__)),'runs':rows}
    dest=W/'jump02-qa.json'
    if dest.exists():
        assert json.loads(exact(dest).read_bytes())==value
    else:
        with dest.open('x',encoding='utf8',newline='\n') as out:json.dump(value,out,indent=2,sort_keys=True)
    print(len(rows),'receipts',sha(dest))
