"""Read-only reconciliation of the five dual-phase sight tickets, captures and notes."""
import argparse
from collections import Counter
import json
from measure import HERE,T,ROOT,read,roster,sha,receipt,lines
from sight_plan import key,layout

PLANS = ['bea998b347cc428cddee836d26da5ad89b609b4cdb5ca0586ce03bdfb7d4648d',
         '0a2f7c21f55d4de928fb419299b85e63f3731f8db55fc50a154fc22f8fd1e0c4',
         '805f4af4f50d4a87824c877bbc913ba6243cdec29f44431440a6245b62cb4635',
         '4df02379558c8a0db6e7fe77a0bc5b76c6d1c3cd9cf798ce0f6a580db0247bad',
         'b4039f753ea134b2c47bb8a7c56c731b8bb27283f029a6de2b4d2f1cb30d9bee']


def run(mode):
    rows,profiles,manifest=roster()
    source_root='临时/Wingless-FullMotion-20261219/speech/release'
    assert ROOT.samefile(T.parents[1]/source_root)
    all_entries=layout()
    plans={}
    members=set()
    nav={}
    seen=set()
    files={}
    results={}
    flags=[]
    for number,digest in enumerate(PLANS,1):
        ticket=f'{number:02d}'
        f=HERE/'sight'/(ticket+'.json')
        assert sha(f)==digest
        data=read(f)
        assert data['part']==ticket and data['root']==source_root
        batch=data['rows']
        assert len(batch)==(69 if number==1 else 68)
        for item in batch:
            k=item['id']; n=item['n']
            assert n==len(nav)+1 and item==all_entries[n-1] and k in item['members']
            assert key(rows[k]) not in seen
            seen.add(key(rows[k]))
            nav[n]=k
            for sibling in item['members']:
                assert key(rows[sibling])==key(rows[k]) and sibling not in members
                members.add(sibling)
            assert len(item['frames'])==2
            for t,frame in zip([850,3700],item['frames']):
                label,name=frame.split('/')
                assert frame not in files and name=='body-'+k[9:]+f'-{t}.png'
                assert label in ('peaks01','parts02','edges01','parts03')
                files[frame]=[n,k,t]
        plans[ticket]=dict(hash=digest,start=batch[0]['n'],end=batch[-1]['n'],count=len(batch))
        if mode!='notes':continue
        notes=T/'speech/inspection/body_sight'/ticket/'observations.jsonl'
        recs=list(lines(notes))
        assert len(recs)==len(batch),ticket
        expected={r['n']:r['id']for r in batch}
        counts=Counter()
        values=set()
        for r in recs:
            assert isinstance(r['n'],int) and expected.pop(r['n'])==r['id'],r
            verdict=r['result']; note=r['note'].strip()
            assert verdict in ('ok','watch','defect','missing') and note and note not in values,r
            if verdict!='ok':flags.append(dict(ticket=ticket,**r))
            values.add(note);counts[verdict]+=1
        assert not expected
        results[ticket]=dict(sha256=sha(notes),counts=counts)
    assert len(nav)==len(seen)==341 and len(members)==1667 and members==rows.keys()
    assert len(files)==682 and sum(1 for k in files if k.startswith('parts03/'))==580
    receipts={}
    for label,helper in {'peaks01':'peaks','edges01':'edges','parts02':'inspector','parts03':'inspector'}.items():
        if mode=='plan' and label=='parts03':continue
        path,report=receipt(label,helper,manifest)
        assert report['window']==[1440,1080]
        actual=read(path/'actual.json')
        assert actual['assets']=='71d82b586f758500b7b6f02e4d8e7ba9fc157e43a30020e8b9df0c9e876dcd84'
        if label=='parts03':
            assert actual['helpers']['inspection/body/coverage.gd']==sha(HERE/'coverage.gd')
        key_name='landmarks' if helper=='inspector' else helper
        bundle=report['details'][key_name]
        assert bundle['ok'] and not bundle.get('errors') and not bundle.get('failures')
        if helper=='inspector':
            assert bundle['marks']==sha(path/'landmarks.jsonl')
        selected={}
        for frame,(n,k,t) in files.items():
            run_name,f=frame.split('/')
            if run_name!=label:continue
            assert sha(path/f)==bundle['saved'][f]
            selected[f]=bundle['saved'][f]
        for f in selected:
            assert (path/f).stat().st_size>16384
        receipts[label]=dict(count=len(selected),sha256=sha(path/'probe.json'),
                             files=selected)
    return dict(mode=mode,plan=plans,actors=len({r['actor_id'] for r in rows.values()}),
                groups=len(nav),variants=len(members),frames=len(files),verified=sum(d['count']for d in receipts.values()),
                evidence=receipts,notes=results,follow_up=flags)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode',choices=['plan','images','notes'])
    if not __debug__:raise ValueError('Assertions required')
    print(json.dumps(run(p.parse_args().mode),ensure_ascii=False))
