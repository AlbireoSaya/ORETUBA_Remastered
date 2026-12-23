"""Recheck the original capability tests and report a later strict-size retry separately."""
from assemble import A,F,I,D,digest
import json,sys
from pathlib import Path


def data(p):
    return json.loads(p.read_bytes())


def marker(q,script):
    record=data(q/'actors-qa.json')
    assert record['script']==digest((A/'tests'/script).read_bytes())
    assert record['all_ages'] and record['prior']==digest((q/'result.json').read_bytes())
    assert not data(q/'result.json')['errors']
    assert 'SCRIPT ERROR' not in (q/'game.log').read_text(encoding='utf8')
    seat=data(q/'seat.json')
    assert not seat['faults'] and seat['terminal']['cleanup_ok'] and not seat['terminal']['timed_out']
    return record,seat['terminal']['returncode']


def check(retry=None):
    first=I/'regression/handoff08/handoff'
    fixed='a47f783071e103438e35c16f7b236ac4b2be221152a264be338ed9add5c08040'
    assert digest((first/'actors-qa.json').read_bytes())==fixed
    record,status=marker(first,'turns06.gd')
    assert status==19 and not record['test']['ok'] and record['test']['errors']==['strict-view/coverage']
    assert record['script']=='a0e4e20e5b2666ab332a624e4b4e206d04623609e4ed3c7ae2b4a19bad83f1ae'
    report=record['test']['turns']
    assert report['native']==[{'pc':10972,'threshold':150,'pages':True},{'pc':8090,'threshold':250,'pages':True}]
    assert report['slots']=={'literal_keys':['0','0.0'],'non_target':9,'positions_and_motion':6}
    assert report['old_alias']=={'positive':2,'negative':36}
    old=I/'regression/post07/post/actors-qa.json'
    assert digest(old.read_bytes())=='5f474ec90294b7ee50bdd27a74d5981f981d88700ca844d049cb890d5ffce569'
    before=data(old)['test']
    assert set(before['errors'])=={'vita/'+str(i)+'/'+state for i in (45069,49281) for state in ('before-handoff','instant')}
    assert report['sizes']==before['turns']['sizes']
    assert report['sizes']['sum_first']==77 and report['sizes']['truncate_first']==182 and report['sizes']['vs_identity']==105
    measured={i:[w,h] for i,w,h in report['sizes']['observed']}
    path=F/'identity/project/motion/identity/source-OTV.json'
    assert digest(path.read_bytes())==report['strict']['sha']=='4ddb5e5d5191e307b3ce5592be50dc25acf71374c92edc1e204e14b5c0cbb4d0'
    source=data(path)
    assert measured=={i:r[2] for i,r in enumerate(source['views']) if r[6]=='vita_atlas'} and len(measured)==182
    requests=[(s,i[1],i[3]) for s,list_ in source['scenes'].items() for i in list_ if i[3] in measured]
    assert len(requests)==850 and len(set(requests))==850
    strict=report['strict']
    assert [strict[k] for k in ('sites','wrong_sizes','controls','registered')]==[850,3400,850,0]
    assert len(strict['mismatches'])==8
    for uid,view,id_ in strict['mismatches']:
        assert source['views'][view][0]==id_ and any((u,i)==(uid,view)for s,u,i in requests)
    expected={'45069':(False,103159,103162,'hiy01e','hiy01i'),'49281':(True,103172,103178,'hiy01d','hiy01e')}
    assert [r['pc'] for r in report['adoption']]==list(expected)
    maxdiff=0
    for case in report['adoption']:
        animated,left,right,id0,id1=expected[case['pc']]
        assert case['adopted'] and case['initial'] and case['dynamic']==case['cancelled']==animated
        assert case['scene']=='M08_01' and case['handoff']==250
        for side in ('old','new'):
            a=case[side+'_page']
            assert a['pair']=='pose' and a['target']==side and a['context']==case['scene']
            assert a['active']==a['live']==animated and a['stock_layers']==1
            assert all(a[k] for k in ['mesh','material','texture','echo','donor','transform_check'])
            assert not any(a[k] for k in ['passive_meta','passive_child','passive_hold','current_hold'])
            assert [a['left'],a['right']]==[left,right] and [a['old_id'],a['new_id']]==['portrait:'+id0,'portrait:'+id1]
            for who,uid in [('old',left),('new',right)]:
                [ordinal]=[i for s,u,i in requests if u==uid and s=='M08_01']
                assert measured[ordinal]==a[who+'_size']==a['texture-'+str(uid)]['wh']
            assert a['alpha']==[0.0 if animated else 1.0,0.0]
            if animated:
                assert a['id']==a[side+'_id'] and not a['pending'] and a['ready']
            maxdiff=max(maxdiff,a['max_corner'])
    result={'first':{'receipt':fixed,'returncode':status,'errors':record['test']['errors'],'script':record['script'],
            'assertions':{'M08_01':list(expected),'corner_error_px':maxdiff,'native':report['native'],
                          'old_alias':report['old_alias'],'slots':report['slots']},
            'sizes_match_current':len(measured),'request_rows':len(requests),'previous_mismatches_fixed':105,
            'old_negative_checks':strict['wrong_sizes']+strict['controls'],'matched_ids_in_recorded_failures':len(strict['mismatches'])},
            'strict_retry':None}
    if retry:
        q=I/'regression'/retry
        assert q.resolve().is_relative_to((I/'regression').resolve())
        got,status=marker(q,'turns06b.gd')
        assert got['script']=='148b1387755d2df750bced4f60f92c58c9119bae9f1be1203edd5a589a529b4e'
        assert status==0 and got['test']['ok'] and got['test']['errors']==[]
        after=got['test']['turns']; counted=after['strict']
        assert after['sizes']['observed']==report['sizes']['observed']
        assert all(counted[k]==850 for k in ['returned','id_ok','kind_ok','pair_count','registered','controls','sites'])
        assert counted['sha']==strict['sha'] and counted['wrong_sizes']==3400 and not counted['mismatches']
        assert after['probe']['exact_numbers'] and after['probe']['rejected']==10
        assert counted['old_registered']==0 and not after['probe']['json_array_eq']
        result['strict_retry']={'folder':retry,'receipt':digest((q/'actors-qa.json').read_bytes()),'script':got['script'],
                                'returncode':status,'control':after['probe'],'counted':counted}
    return result


if __name__=='__main__':
    assert __debug__
    args=[x for x in sys.argv[1:] if x!='--save']
    assert len(args)<2
    result=check(*args)
    contents=(json.dumps(result,sort_keys=True,ensure_ascii=False,indent=2)+'\n').encode()
    if '--save' in sys.argv:
        dest=D/('handoff08-verified.json' if args else 'handoff08-initial.json')
        if not dest.exists():
            with dest.open('xb') as stream:stream.write(contents)
        assert dest.read_bytes()==contents
    print(digest(contents))
