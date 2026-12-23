"""Verify isolated display evidence. Never query a source image."""
from __future__ import annotations
import argparse,json,sys
from evidence import U,H,RUNS,ASSET,GUARD,BASE,ORDER,PINS,MASTER,pack,read,records,sha,open_run,RUNS_N,load_images,delta,np,box_count,checked,dump


def trial(no,save=False):
    from evidence import guard_result
    rows,cards,_=pack()
    outfit=U/'revisions'/f'{no:02d}'
    base=RUNS/f'eventtrial{no:02d}'
    guard_result(base)
    assert 1<=no<100
    actual=read(base/'actual.json')
    probe=read(base/'probe.json')
    block=probe['details']['event']
    assert actual['baseline']==BASE and actual['assets']==ASSET and actual['guard']==GUARD
    include={k:v for k,v in actual['overlay']['overlay'].items() if k.startswith('motion/cg/')}
    required={'motion/cg/paper.gdshader':sha(U/f'trial{no:02d}.gdshader' if no<3 else outfit/'paper.gdshader')}
    if no>2: required['motion/cg/surface.gd']=sha(outfit/'surface.gd')
    assert required==include,(no,include,required)
    inspector=(U/'inspect.gd' if no==1 else U/'candidate.gd' if no==2 else outfit/'candidate.gd')
    assert sha(inspector) in actual['helpers'].values(),inspector
    assert probe['window']==[1440,1080] and block['ok'] and not block['failures'] and not probe['errors']
    assert block['manifest']==sha(base/'event.jsonl') and block['cards']==PINS[MASTER] and block['order']==ORDER
    shots=records(base/'event.jsonl')
    accepted=block.get('accepted',list(range(1,11)))
    assert [r['n'] for r in shots]==accepted and len(accepted)==len(set(accepted))==block['count']
    assert len(probe['records'])==block['shots']==len(list(base.glob('ev-*.png')))
    old={}
    for n in accepted:
        slot=next(key for key,(a,c) in RUNS_N.items() if a<=n<a+c)
        if slot not in old: old[slot]=open_run(slot)
    out=[]
    for actual_row in shots:
        n=actual_row['n']
        q=rows[n-1]
        slot=next(key for key,(a,c) in RUNS_N.items() if a<=n<a+c)
        old_base,_,old_probe,old_section,baseline=old[slot]
        expected=baseline[n-old_section['begin']]
        proof=dict(n=n,id=q['id'],eyes=q['eyes'],people=q['people'])
        assert not actual_row['failures'] and actual_row['exit_rgb']==expected['exit_rgb']==block['blank']
        for key in ['id','sha256','n','people','eyes','size']:
            assert q[key]==actual_row[key]==expected[key],(key,n)
        assert expected['natural']==actual_row['natural']
        assert actual_row['mode']==expected['mode']
        assert set(actual_row['frames'])==set(expected['frames'])
        for tag in actual_row['frames']:
            f1=actual_row['frames'][tag];f0=expected['frames'][tag]
            for key in ['state','original']: assert f1[key]==f0[key],(n,tag,key)
            if not f0['original']:
                assert f1['channels']==f0['channels'],(n,tag,'channels')
            elif f1['channels']!=f0['channels']:
                # Original mode shows the sprite and does not advance the
                # hidden mesh channels. The viewport signature must still match.
                proof.setdefault('hidden_channel_difference',[]).append(tag)
            if tag not in ('half','shut'):
                assert f1['rgb']==f0['rgb'],(n,tag)
        new_tags=[t for t,f in actual_row['frames'].items() if 'png' in f]
        assert set(new_tags)==(set(q['tags']) if no==1 else {'half','shut'})
        new,_=load_images(base,probe,actual_row,dict(q,tags=new_tags))
        if q['eyes']:
            assert len({actual_row['frames'][k]['rgb'] for k in ('high','half','shut')})==3
            first,_=load_images(old_base,old_probe,expected,dict(q,tags=['high','half','shut']))
            for tag in ['half','shut']:
                change=delta(first[tag],new[tag])
                motion=delta(first['high'],new[tag])
                mark=np.zeros((1080,1440),bool)
                count=[]
                for person in q['windows']:
                    for a,b,x,y in person['eyes']:
                        mark[b:y,a:x]=True
                        count.append(int((motion[b:y,a:x]>2).sum()))
                assert min(count)>0,(n,tag,'unobservable')
                proof[tag]=dict(changed=box_count(change>2),outside_diff=int((change[~mark]>0).sum()),outside=int((motion[~mark]>0).sum()),per_eye=count)
        out.append(proof)
    payload=dump(out)
    info=dict(trial=base.name,files=include,probe=sha(inspector),actual=sha(base/'actual.json'),capture=sha(base/'probe.json'),
              manifest=block['manifest'],frames=block['shots'],ids=accepted,
              spill=[r['n'] for r in out if any(r.get(t,{}).get('outside') or r.get(t,{}).get('outside_diff') for t in ('half','shut'))],
              changed=[r['n'] for r in out if any(r.get(t,{}).get('changed',[0])[0] for t in ('half','shut'))])
    if save:
        checked(H/f'{base.name}.jsonl',payload)
        checked(H/f'{base.name}.json',dump([info]))
    print(base.name,len(accepted),'changes',info['changed'],'spill',info['spill'],flush=True)
    return info


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('trials',type=int,nargs='+')
    cli.add_argument('--write',action='store_true')
    opt=cli.parse_args()
    for item in opt.trials: trial(item,opt.write)

