"""Verify exactly which views and measurements changed from the prior admitted run.
No preview or source texture is opened. The source is closed Godot captures only.
"""
from __future__ import annotations
import argparse
from collections import defaultdict
from recheck import U,H,sha,pack,signed,read,records,native,checked,dump,np,box_count

def validate_version(version):
    path,doc,_,shots,_=signed(version)
    state=read(H/f'eventtrial{version:02d}.json')
    assert state['accepted']==[r['n'] for r in shots] and state['shots']==len(doc['records'])
    assert state['manifest']==sha(path/'event.jsonl')
    assert state['review_sha256']==sha(H/f'eventtrial{version:02d}.jsonl')
    assert not state['unexpected'] and not state['outside']
    return path,doc,{s['n']:s for s in shots}

def compare(current,previous=9,write=False):
    assert previous>=9 and current>previous
    first,receipt,old=validate_version(previous)
    second,confirm,new=validate_version(current)
    rows=pack()[0]
    spec=read(U/f'revisions/{current:02d}/corrections.json')
    active=defaultdict(lambda:defaultdict(set))
    for n,person,eye in spec['target_eyes']:
        active[n][person].add(eye)
    assert set(active)==set(spec['target_cards'])
    if len(new)==242 and previous==9: assert set(active)<=new.keys()
    proof=[]
    for n in sorted(set(old)&set(new)):
        q=rows[n-1]
        before=old[n]; after=new[n]
        assert before['id']==after['id']==q['id']
        assert before['sha256']==after['sha256']==q['sha256']
        assert all(before[k]==after[k] for k in ('mode','eyes','failures','people','size','exit_rgb','lid_reference'))
        person_map={p['person']:p for p in q['windows']}
        record=dict(n=n,id=q['id'],target=n in active,phases=[],natural_changes=[],pixels=0)
        for phase,frame in after['frames'].items():
            orig=before['frames'][phase]
            assert all(orig[k]==frame[k] for k in ('original','state'))
            if orig['channels']!=frame['channels']:
                # The first selection may still have a different dormant
                # controller state when raw art is selected, before tick.
                # No active channel, full-frame RGB or motion may differ.
                assert phase=='art' and frame['original'] and orig['rgb']==frame['rgb'] and n in {min(old),min(new)}
                assert all(v['closure']==0 for f in [frame,orig] for v in f['channels'])
                record['inactive_art_clock']=True
            if orig['rgb']==frame['rgb']:continue
            assert n in active and phase in ('half','shut'),(n,phase)
            assert orig['outside']==frame['outside']
            observed={}
            for a,b in zip(orig['windows'],frame['windows'],strict=True):
                assert all(a[k]==b[k] for k in ('id','n','person','rect','tag'))
                if a['rgb']==b['rgb']:continue
                who=b['person']
                x,y,w,h=b['rect']
                target=np.zeros((h,w),bool)
                for who0,eyes in active[n].items():
                    for i in eyes:
                        x0,y0,x1,y1=person_map[who0]['eyes'][i]
                        target[max(0,y0-y):max(0,y1-y),max(0,x0-x):max(0,x1-x)]=True
                key=f'ev-{n:03d}-{phase}-p{who}'
                p=native(first,receipt,a,key,(w,h))
                r=native(second,confirm,b,key,(w,h))
                changed=np.any(p!=r,axis=-1)
                pixels,box=box_count(changed)
                extra=box_count(changed&~target)
                assert not extra[0],(n,phase,who,extra)
                observed[who]=dict(pixels=pixels,viewport=[x+box[0],y+box[1],*box[2:]])
                record['pixels']+=pixels
            assert observed
            record['phases'].append(phase)
            record[phase]=observed
        for p,r in zip(before['natural'],after['natural'],strict=True):
            assert p['person']==r['person']
            for j,(a,b) in enumerate(zip(p['peaks'],r['peaks'],strict=True)):
                assert all(a[k]==b[k] for k in ('t','window','control_rgb','closure')),(n,p['person'],j)
                if a['peak_rgb']!=b['peak_rgb']:
                    assert n in active
                    record['natural_changes'].append([p['person'],j])
        proof.append(record)
    status=dict(base=first.name,active=second.name,
        manifests=[sha(z/'event.jsonl') for z in (first,second)],
        results=[sha(z/'result.json') for z in (first,second)],
        size=len(proof),common=[r['n'] for r in proof],
        identical=[r['n'] for r in proof if not r['phases'] and not r['natural_changes']],
        eyes=[r['n'] for r in proof if r['phases']],peaks=[r['n'] for r in proof if r['natural_changes']],
        time_or_outside_changed=0)
    assert set(status['common'])==set(old)&set(new)
    if write:
        stem=H/f'compare-{previous:02d}-{current:02d}'
        status['rows']=checked(stem.with_suffix('.jsonl'),dump(proof))
        print(checked(stem.with_suffix('.json'),dump([status])))
    print(status['base'],status['active'],'common',len(proof),'identical',len(status['identical']),
          'changed',len(status['eyes']),'at peak',len(status['peaks']),'static & other phases identical')
    for r in proof:
        if r['target'] and not r['phases']:print('no forced change',r['n'],r['natural_changes'])
    return proof,status

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('current',type=int)
    cli.add_argument('--base',type=int,default=9)
    cli.add_argument('--write',action='store_true')
    args=cli.parse_args()
    compare(args.current,args.base,args.write)

